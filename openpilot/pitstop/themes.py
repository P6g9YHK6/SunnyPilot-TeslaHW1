"""Themes: alternative PitStop screens supplied as a folder.

A theme is a folder with a theme.json. Included themes live in themes_builtin/ in the repo; the user's own go in
/data/pitstop/themes/<id>/ and are never part of the repo. Each theme is served at its own mount (/<mount>).

Two kinds:
- client: a page driven by the theme engine in static/theme-engine/ (live data, drive events, voice lines, media).
  The theme gives its own index.html, or uses the engine's stock layout, plus style.css, scripts and assets.
- server: script-free pages rendered here (theme_server.py), for old browsers such as the car's MCU1.

Themes are served from the same origin as PitStop and their scripts can call the whole API, so only the owner of
the comma installs them."""
import asyncio
import fnmatch
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
import zipfile

from aiohttp import web

from openpilot.pitstop.base import PitStopBase
from openpilot.pitstop.constants import PITSTOP_DATA_DIR, STATIC_DIR

logger = logging.getLogger("pitstop")

THEMES_DIR = os.path.join(PITSTOP_DATA_DIR, "themes")
THEMES_STATE = os.path.join(PITSTOP_DATA_DIR, "themes.json")
BUILTIN_THEMES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "themes_builtin")
ENGINE_DIR = os.path.join(STATIC_DIR, "theme-engine")

SCHEMA_VERSION = 1
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")
# first path segments PitStop itself uses; a theme can't take them
RESERVED_MOUNTS = {"api", "js", "vendor", "docs", "openapi.json", "online", "theme-engine", "themes", "index.html",
                   "style.css", "favicon.ico", "assets", "static"}
KINDS = ("client", "server")
TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
TOKEN_VALUE_BAD = re.compile(r"[;{}<>\\]")
MEDIA_EXT = {".webm", ".mp4", ".m4v", ".ogv", ".png", ".webp", ".jpg", ".jpeg", ".gif", ".svg", ".avif"}
AUDIO_EXT = {".ogg", ".opus", ".mp3", ".wav", ".m4a", ".aac", ".flac", ".webm"}
CONVERT_AUDIO_EXT = {".wav", ".flac", ".aiff", ".aif"}
CONVERT_VIDEO_EXT = {".mov", ".mkv", ".avi", ".m4v"}
MAX_GLOB_FILES = 20_000
UPLOAD_ONROAD_LIMIT = 50 * 1024 * 1024
UPLOAD_MAX = 4 * 1024 * 1024 * 1024
FREE_SPACE_MARGIN = 2 * 1024 * 1024 * 1024


def _safe_join(root: str, rel: str) -> str | None:
  """root/rel, or None when rel leaves root (.., absolute paths, links pointing out)."""
  if not rel or rel.startswith(("/", "\\")) or "\x00" in rel:
    return None
  path = os.path.realpath(os.path.join(root, rel))
  base = os.path.realpath(root)
  return path if path == base or path.startswith(base + os.sep) else None


def list_files(root: str) -> list[str]:
  """Every file under root, relative, with / separators, sorted; hidden files left out."""
  out = []
  for dirpath, dirs, files in os.walk(root):
    dirs[:] = sorted(d for d in dirs if not d.startswith("."))
    for f in sorted(files):
      if f.startswith("."):
        continue
      out.append(os.path.relpath(os.path.join(dirpath, f), root).replace(os.sep, "/"))
      if len(out) >= MAX_GLOB_FILES:
        return out
  return out


def expand(patterns, files: list[str]) -> list[str]:
  """Files matching one glob or a list of them, in order, each once."""
  if isinstance(patterns, str):
    patterns = [patterns]
  seen, out = set(), []
  for pat in patterns or []:
    if not isinstance(pat, str):
      continue
    hits = [f for f in files if fnmatch.fnmatchcase(f, pat)] if any(c in pat for c in "*?[") else ([pat] if pat in files else [])
    for f in hits:
      if f not in seen:
        seen.add(f)
        out.append(f)
  return out


class Theme:
  def __init__(self, theme_id: str, root: str, builtin: bool):
    self.id = theme_id
    self.root = root
    self.builtin = builtin
    self.manifest: dict = {}
    self.errors: list[str] = []
    self.warnings: list[str] = []
    self.files: list[str] = []
    self.resolved: dict = {}
    self.loaded_at = time.monotonic()

  @property
  def kind(self) -> str:
    return self.manifest.get("kind", "client")

  @property
  def mount(self) -> str:
    return self.manifest.get("mount") or self.id

  @property
  def ok(self) -> bool:
    return not self.errors

  def url(self, rel: str) -> str:
    return f"/{self.mount}/{rel}"

  def summary(self) -> dict:
    return {"id": self.id, "name": self.manifest.get("name") or self.id, "kind": self.kind, "mount": self.mount,
            "builtin": self.builtin, "ok": self.ok, "errors": self.errors, "warnings": self.warnings,
            "description": self.manifest.get("description") or "", "files": len(self.files)}


def load_theme(theme_id: str, root: str, builtin: bool) -> Theme:
  t = Theme(theme_id, root, builtin)
  path = os.path.join(root, "theme.json")
  try:
    with open(path, encoding="utf-8") as f:
      m = json.load(f)
  except FileNotFoundError:
    t.errors.append("theme.json is missing")
    return t
  except (OSError, ValueError) as e:
    t.errors.append(f"theme.json can't be read: {e}")
    return t
  if not isinstance(m, dict):
    t.errors.append("theme.json must hold an object")
    return t
  t.manifest = m
  t.files = list_files(root)
  validate(t)
  if t.ok:
    resolve(t)
  return t


def validate(t: Theme) -> None:
  m, err, warn = t.manifest, t.errors.append, t.warnings.append
  if not ID_RE.match(t.id):
    err(f"folder name {t.id!r}: use lower case letters, digits, - and _ (up to 40)")
  schema = m.get("schema", SCHEMA_VERSION)
  if schema != SCHEMA_VERSION:
    err(f"schema {schema!r} is not supported (this PitStop reads {SCHEMA_VERSION})")
  if m.get("kind", "client") not in KINDS:
    err(f"kind must be one of {', '.join(KINDS)}")
  mount = m.get("mount", t.id)
  if not isinstance(mount, str) or not ID_RE.match(mount):
    err("mount: use lower case letters, digits, - and _ (up to 40)")
  elif mount in RESERVED_MOUNTS or os.path.exists(os.path.join(STATIC_DIR, mount)):
    err(f"mount {mount!r} is used by PitStop itself")
  for key in ("name", "description"):
    if key in m and not isinstance(m[key], str):
      err(f"{key} must be text")
  tokens = m.get("tokens", {})
  if not isinstance(tokens, dict):
    err("tokens must be an object")
  else:
    for k, v in tokens.items():
      if not TOKEN_RE.match(str(k)) or not isinstance(v, (str, int, float)) or TOKEN_VALUE_BAD.search(str(v)):
        err(f"token {k!r}: names are letters, digits, - and _; values can't hold ; {{ }} < > or \\")
  for key in ("states", "media", "triggers", "widgets", "pages", "actions"):
    if key in m and not isinstance(m[key], dict):
      err(f"{key} must be an object")
  for key in ("rules", "scripts", "tabs"):
    if key in m and not isinstance(m[key], list):
      err(f"{key} must be a list")
  for sid, s in (m.get("states") or {}).items():
    if not isinstance(s, dict) or not isinstance(s.get("when", ""), str):
      err(f"state {sid!r}: needs an object with a when rule (text)")
  for tid, tr in (m.get("triggers") or {}).items():
    if not isinstance(tr, dict):
      err(f"trigger {tid!r} must be an object")
  for rel in [m.get("index"), m.get("style"), m.get("subtitles"), *(m.get("scripts") or [])]:
    if rel is not None and (not isinstance(rel, str) or _safe_join(t.root, rel) is None):
      err(f"path {rel!r} is outside the theme")
    elif rel and rel not in t.files:
      warn(f"{rel} is not in the theme")
  if t.kind == "server":
    pages = m.get("pages") or {}
    if "" not in pages:
      err("a server theme needs a page for \"\" (its front page)")
    for path, p in pages.items():
      if not isinstance(p, dict) or not (p.get("view") or p.get("template")):
        err(f"page {path!r}: give a view or a template")
      elif p.get("template") and p["template"] not in t.files:
        err(f"page {path!r}: template {p['template']} is not in the theme")


def resolve(t: Theme) -> None:
  """Expand every glob once, so the engine gets plain lists of URLs."""
  m, files = t.manifest, t.files
  media = {}
  for state, spec in (m.get("media") or {}).items():
    spec = spec if isinstance(spec, dict) else {"src": spec}
    srcs = expand(spec.get("src"), files)
    if spec.get("src") and not srcs:
      t.warnings.append(f"media {state}: no file matches {spec.get('src')}")
    media[state] = {**{k: v for k, v in spec.items() if k != "src"}, "srcs": [t.url(f) for f in srcs]}
  triggers, mapped = {}, set()
  for tid, spec in (m.get("triggers") or {}).items():
    clips = expand(spec.get("clips"), files)
    mapped.update(clips)
    triggers[tid] = {**{k: v for k, v in spec.items() if k != "clips"}, "clips": clips}
  for rule in m.get("rules") or []:
    if not isinstance(rule, dict) or not isinstance(rule.get("trigger"), str):
      t.warnings.append("a rule needs glob and trigger")
      continue
    clips = [f for f in expand(rule.get("glob"), files) if os.path.splitext(f)[1].lower() in AUDIO_EXT]
    tr = triggers.setdefault(rule["trigger"], {"clips": []})
    tr["clips"] += [c for c in clips if c not in tr["clips"]]
    mapped.update(clips)
  subtitles = {}
  if isinstance(m.get("subtitles"), str):
    path = _safe_join(t.root, m["subtitles"])
    try:
      with open(path, encoding="utf-8") as f:
        raw = json.load(f)
      subtitles = {t.url(k): str(v) for k, v in raw.items()} if isinstance(raw, dict) else {}
    except (OSError, ValueError, TypeError) as e:
      t.warnings.append(f"subtitles can't be read: {e}")
  for tr in triggers.values():
    tr["clips"] = [t.url(c) for c in tr["clips"]]
  audio = [f for f in files if os.path.splitext(f)[1].lower() in AUDIO_EXT and not f.endswith(".webm")]
  t.resolved = {
    "media": media, "triggers": triggers, "subtitles": subtitles,
    "unmapped": [t.url(f) for f in audio if f not in mapped][:2000],
    "counts": {"files": len(files), "audio": len(audio), "mapped": len(mapped)},
  }


def css_tokens(tokens: dict) -> str:
  return ":root{" + "".join(f"--ps-{k}:{v};" for k, v in (tokens or {}).items()) + "}"


class ThemesMixin(PitStopBase):
  _themes: dict
  _theme_mounts: dict

  # ---- discovery ----

  def themes_setup(self) -> None:
    self._themes, self._theme_mounts = {}, {}
    try:
      os.makedirs(THEMES_DIR, exist_ok=True)
    except OSError:
      logger.exception("[THEMES] can't create the themes folder")
    self.themes_reload()

  def themes_reload(self) -> None:
    found: dict[str, Theme] = {}
    for base, builtin in ((BUILTIN_THEMES_DIR, True), (THEMES_DIR, False)):
      try:
        names = sorted(os.listdir(base))
      except OSError:
        continue
      for name in names:
        root = os.path.join(base, name)
        if name.startswith(".") or not os.path.isdir(root):
          continue
        t = load_theme(name, root, builtin)
        if not builtin and name in found:
          t.warnings.append("replaces the included theme with the same name")
        found[name] = t  # the user's copy wins over the included one
    mounts: dict[str, Theme] = {}
    for t in found.values():
      if not t.ok:
        continue
      other = mounts.get(t.mount)
      if other is not None:
        t.errors.append(f"mount {t.mount!r} is already used by {other.id}")
        continue
      mounts[t.mount] = t
    self._themes, self._theme_mounts = found, mounts
    bad = [t.id for t in found.values() if not t.ok]
    logger.info(f"[THEMES] {len(mounts)} ready{f', with errors: {bad}' if bad else ''}")

  def _theme_state(self) -> dict:
    try:
      with open(THEMES_STATE) as f:
        state = json.load(f)
      return state if isinstance(state, dict) else {}
    except (OSError, ValueError):
      return {}

  def _theme_save_state(self, state: dict) -> None:
    tmp = THEMES_STATE + ".tmp"
    with open(tmp, "w") as f:
      json.dump(state, f)
    os.replace(tmp, THEMES_STATE)

  def theme_default(self) -> "Theme | None":
    """The theme "/" opens: the one picked in the manager, else one whose manifest asks for it."""
    picked = self._theme_state().get("default")
    if picked == "":
      return None  # PitStop itself, chosen on purpose
    t = self._themes.get(picked) if picked else None
    if t is not None and t.ok and self._theme_mounts.get(t.mount) is t:
      return t
    for t in self._theme_mounts.values():
      if t.manifest.get("default") is True and t.kind == "client":
        return t
    return None

  # ---- routes ----

  def theme_routes(self, app: web.Application) -> None:
    app.router.add_get("/api/themes", self.handle_themes_list)
    app.router.add_post("/api/themes/reload", self.handle_themes_reload)
    app.router.add_post("/api/themes/upload", self.handle_themes_upload)
    app.router.add_get("/api/themes/{id}", self.handle_theme_get)
    app.router.add_delete("/api/themes/{id}", self.handle_theme_delete)
    app.router.add_post("/api/themes/{id}/default", self.handle_theme_default)
    app.router.add_post("/api/themes/{id}/convert", self.handle_theme_convert)
    app.router.add_get("/themes", self.handle_themes_page)
    app.router.add_get("/themes/", self.handle_themes_page)

  def theme_catchall_routes(self, app: web.Application) -> None:
    """After every other route: POSTs to a server theme's actions."""
    app.router.add_post("/{mount}", self.handle_theme_post)
    app.router.add_post("/{mount}/{tail:.*}", self.handle_theme_post)

  async def theme_dispatch(self, request, filename: str):
    """Called by the static catch-all: a theme's page or file, or None when the path isn't a theme's."""
    mount, _, tail = filename.partition("/")
    t = self._theme_mounts.get(mount)
    if t is None:
      return None
    if t.kind == "server":
      return await self.server_theme_page(request, t, tail)
    if tail in ("", "index.html"):
      return self._client_theme_page(t)
    return self._theme_file(t, tail)

  def _theme_file(self, t: Theme, rel: str):
    if rel == "theme.json":
      raise web.HTTPNotFound()
    path = _safe_join(t.root, rel)
    if path is None:
      raise web.HTTPForbidden()
    if not os.path.isfile(path):
      raise web.HTTPNotFound()
    return web.FileResponse(path, headers={"Cache-Control": "no-cache"})

  def _client_theme_page(self, t: Theme) -> web.Response:
    m = t.manifest
    index = _safe_join(t.root, m.get("index") or "index.html")
    if index is None or not os.path.isfile(index):
      index = os.path.join(ENGINE_DIR, "stock.html")
    with open(index, encoding="utf-8") as f:
      html = f.read()
    style = m.get("style") or ("style.css" if "style.css" in t.files else None)
    head = ('<link rel="stylesheet" href="/theme-engine/engine.css">' +
            f'<style>{css_tokens(m.get("tokens"))}</style>' +
            (f'<link rel="stylesheet" href="{t.url(style)}">' if style else ""))
    boot = json.dumps({"id": t.id, "mount": t.mount, "name": m.get("name") or t.id}).replace("</", "<\\/")
    shared = ("core.js", "ui.js", "live.js", "nav_map.js")
    engine = ("expr.js", "events.js", "voice.js", "media.js", "engine.js")
    tail = (f"<script>window.PS_THEME={boot};</script>" +
            "".join(f'<script src="/js/{s}"></script>' for s in shared) +
            "".join(f'<script src="/theme-engine/{s}"></script>' for s in engine) +
            "".join(f'<script src="{t.url(s)}"></script>' for s in m.get("scripts") or [] if s in t.files))
    html = html.replace("</head>", head + "</head>", 1) if "</head>" in html else head + html
    html = html.replace("</body>", tail + "</body>", 1) if "</body>" in html else html + tail
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-cache"})

  async def handle_theme_post(self, request):
    t = self._theme_mounts.get(request.match_info["mount"])
    if t is None or t.kind != "server":
      raise web.HTTPNotFound()
    return await self.server_theme_action(request, t, request.match_info.get("tail", ""))

  async def handle_themes_page(self, request):
    return web.FileResponse(os.path.join(STATIC_DIR, "themes", "index.html"), headers={"Cache-Control": "no-cache"})

  # ---- API ----

  def _theme_or_404(self, request) -> Theme:
    t = self._themes.get(request.match_info["id"])
    if t is None:
      raise web.HTTPNotFound(text="No such theme")
    return t

  async def handle_themes_list(self, request):
    default = self.theme_default()
    return web.json_response({
      "themes": [{**t.summary(), "active": self._theme_mounts.get(t.mount) is t} for t in self._themes.values()],
      "default": default.id if default else None,
      "folder": THEMES_DIR,
      "ffmpeg": shutil.which("ffmpeg") is not None,
    })

  async def handle_theme_get(self, request):
    t = self._theme_or_404(request)
    public = {k: v for k, v in t.manifest.items() if k not in ("media", "triggers", "rules")}
    return web.json_response({**t.summary(), "manifest": public, **t.resolved})

  async def handle_themes_reload(self, request):
    await asyncio.get_running_loop().run_in_executor(None, self.themes_reload)
    return web.json_response({"status": "ok", "themes": len(self._themes)})

  async def handle_theme_default(self, request):
    body = await request.json() if request.can_read_body else {}
    on = bool(body.get("on", True)) if isinstance(body, dict) else True
    t = self._theme_or_404(request)
    if on and (not t.ok or t.kind != "client"):
      raise web.HTTPBadRequest(text="Only a working client theme can open at /")
    state = self._theme_state()
    state["default"] = t.id if on else ""
    self._theme_save_state(state)
    return web.json_response({"status": "ok", "default": state["default"] or None})

  async def handle_theme_delete(self, request):
    t = self._theme_or_404(request)
    if t.builtin:
      raise web.HTTPBadRequest(text="Included themes can't be deleted")
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, shutil.rmtree, t.root)
    state = self._theme_state()
    if state.get("default") == t.id:
      state.pop("default")
      self._theme_save_state(state)
    await loop.run_in_executor(None, self.themes_reload)
    return web.json_response({"status": "ok"})

  async def handle_themes_upload(self, request):
    """A zip holding one theme (theme.json at its root or in one top folder). Replaces a theme with the same id."""
    reader = await request.multipart()
    field = await reader.next()
    if field is None or field.name != "file":
      raise web.HTTPBadRequest(text="Send the zip in a field named file")
    offroad = self.params.get_bool("IsOffroad")
    os.makedirs(THEMES_DIR, exist_ok=True)
    fd, tmp_zip = tempfile.mkstemp(prefix=".upload-", suffix=".zip", dir=THEMES_DIR)
    size = 0
    try:
      with os.fdopen(fd, "wb") as out:
        while chunk := await field.read_chunk(1 << 20):
          size += len(chunk)
          if size > UPLOAD_MAX or (not offroad and size > UPLOAD_ONROAD_LIMIT):
            raise web.HTTPRequestEntityTooLarge(max_size=UPLOAD_MAX if offroad else UPLOAD_ONROAD_LIMIT, actual_size=size,
                                                text="Too large" + ("" if offroad else " while driving: park first"))
          out.write(chunk)
      wanted = (request.query.get("id") or "").strip().lower() or None
      theme_id = await asyncio.get_running_loop().run_in_executor(None, install_zip, tmp_zip, wanted)
    except ValueError as e:
      raise web.HTTPBadRequest(text=str(e)) from None
    finally:
      await asyncio.get_running_loop().run_in_executor(None, _remove_quietly, tmp_zip)
    await asyncio.get_running_loop().run_in_executor(None, self.themes_reload)
    t = self._themes.get(theme_id)
    logger.info(f"[THEMES] installed {theme_id} ({size} bytes)")
    return web.json_response({"status": "ok", "id": theme_id, "theme": t.summary() if t else None})

  async def handle_theme_convert(self, request):
    """Converts wav/flac to ogg and mov/mkv/avi to webm in place, with ffmpeg, when the comma has it."""
    t = self._theme_or_404(request)
    if t.builtin:
      raise web.HTTPBadRequest(text="Included themes are not converted")
    if shutil.which("ffmpeg") is None:
      raise web.HTTPBadRequest(text="ffmpeg is not on the comma: convert the files on a computer instead")
    if not self.params.get_bool("IsOffroad"):
      raise web.HTTPConflict(text="Converting is heavy: park first")
    done = await asyncio.get_running_loop().run_in_executor(None, convert_media, t.root)
    await asyncio.get_running_loop().run_in_executor(None, self.themes_reload)
    return web.json_response({"status": "ok", **done})


def install_zip(zip_path: str, wanted_id: str | None = None) -> str:
  """Unpacks a theme zip into THEMES_DIR and returns its id. Raises ValueError on a bad zip."""
  try:
    zf = zipfile.ZipFile(zip_path)
  except zipfile.BadZipFile:
    raise ValueError("Not a zip file") from None
  with zf:
    names = [n for n in zf.namelist() if not n.endswith("/") and "__MACOSX" not in n]
    if "theme.json" in names:
      prefix = ""
    else:
      tops = {n.split("/", 1)[0] for n in names}
      if len(tops) != 1 or f"{next(iter(tops))}/theme.json" not in names:
        raise ValueError("theme.json must be at the top of the zip or in its one folder")
      prefix = next(iter(tops)) + "/"
    theme_id = (wanted_id or prefix.rstrip("/") or os.path.splitext(os.path.basename(zip_path))[0]).lower()
    if not ID_RE.match(theme_id):
      raise ValueError(f"theme id {theme_id!r}: use lower case letters, digits, - and _ (give ?id=)")
    total = sum(i.file_size for i in zf.infolist())
    free = shutil.disk_usage(THEMES_DIR).free
    if total > free - FREE_SPACE_MARGIN:
      raise ValueError(f"Not enough free space: the theme needs {total >> 20} MB")
    staging = tempfile.mkdtemp(prefix=".incoming-", dir=THEMES_DIR)
    try:
      for info in zf.infolist():
        name = info.filename
        if info.is_dir() or not name.startswith(prefix) or "__MACOSX" in name:
          continue
        rel = name[len(prefix):]
        dest = _safe_join(staging, rel)
        if dest is None or (info.external_attr >> 16) & 0o170000 == 0o120000:  # outside, or a symlink
          raise ValueError(f"Unsafe path in the zip: {name}")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with zf.open(info) as src, open(dest, "wb") as out:
          shutil.copyfileobj(src, out, 1 << 20)
      probe = load_theme(theme_id, staging, builtin=False)
      if probe.errors:
        raise ValueError("The theme has errors: " + "; ".join(probe.errors))
      final = os.path.join(THEMES_DIR, theme_id)
      old = None
      if os.path.exists(final):
        old = tempfile.mkdtemp(prefix=f".old-{theme_id}-", dir=THEMES_DIR)
        os.rmdir(old)
        os.rename(final, old)
      os.rename(staging, final)
      if old:
        shutil.rmtree(old, ignore_errors=True)
    except Exception:
      shutil.rmtree(staging, ignore_errors=True)
      raise
  return theme_id


def _remove_quietly(path: str) -> None:
  try:
    os.remove(path)
  except FileNotFoundError:
    pass


def convert_media(root: str) -> dict:
  converted, failed = 0, []
  for rel in list_files(root):
    ext = os.path.splitext(rel)[1].lower()
    if ext in CONVERT_AUDIO_EXT:
      target, args = os.path.splitext(rel)[0] + ".ogg", ["-vn", "-c:a", "libvorbis", "-q:a", "5"]
    elif ext in CONVERT_VIDEO_EXT:
      target, args = os.path.splitext(rel)[0] + ".webm", ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "34", "-an"]
    else:
      continue
    src, dst = os.path.join(root, rel), os.path.join(root, target)
    if os.path.exists(dst):
      continue
    r = subprocess.run(["nice", "-n", "19", "ffmpeg", "-nostdin", "-loglevel", "error", "-i", src, *args, dst],
                       capture_output=True, text=True, timeout=600)
    if r.returncode == 0:
      os.remove(src)
      converted += 1
    else:
      failed.append(rel)
      if os.path.exists(dst):
        os.remove(dst)
  return {"converted": converted, "failed": failed[:50]}
