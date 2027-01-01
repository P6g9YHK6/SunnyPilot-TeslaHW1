import io
import json
import os
import tempfile
import unittest
import zipfile
from unittest import mock

from aiohttp import FormData, web
from aiohttp.test_utils import TestClient, TestServer
from yarl import URL

from openpilot.pitstop import themes
from openpilot.pitstop.handlers import HandlerMixin
from openpilot.pitstop.server_views import ServerViewsMixin
from openpilot.pitstop.theme_server import ServerThemeMixin, TemplateError, render_template
from openpilot.pitstop.themes import ThemesMixin, expand, install_zip, load_theme


class FakeParams:
  def __init__(self, **values):
    self.values = {"IsOffroad": True, "IsMetric": True, **values}

  def get_bool(self, key, block=False):
    return bool(self.values.get(key))

  def get(self, key, block=False, return_default=False):
    return self.values.get(key)


class FakeServer(ServerViewsMixin, ServerThemeMixin, ThemesMixin, HandlerMixin):
  def __init__(self, **params):
    self.params = FakeParams(**params)
    self._cockpit_live = {"onroad": True, "sample": {"v": 25.0, "vSet": 27.78}, "cruiseEnabled": True, "gear": "drive",
                          "state": "enabled", "alert": {"text1": "Hold <on>", "text2": "", "status": "normal"},
                          "lead": {"present": True, "dRel": 41.6}, "speedLimit": {"final": 22.22}}
    self._is_engaged = True

  def _nav_current_destination(self):
    return {"name": "Lake <b>", "latitude": 46.2, "longitude": 6.1}

  def _nav_load_places(self):
    return {"home": {"name": "Home"}, "work": None, "favorites": [{"name": "Cafe"}, {"name": "Shop"}], "recents": []}


def write_theme(root, theme_id, manifest, files=None):
  d = os.path.join(root, theme_id)
  os.makedirs(d, exist_ok=True)
  with open(os.path.join(d, "theme.json"), "w") as f:
    json.dump(manifest, f)
  for rel, content in (files or {}).items():
    path = os.path.join(d, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb" if isinstance(content, bytes) else "w") as f:
      f.write(content)
  return d


SAMPLE = {
  "schema": 1, "name": "Sample", "mount": "sample", "tokens": {"bg": "#101418", "accent": "#3fa7ff"},
  "states": {"idle": {"when": "!onroad"}, "driving": {"when": "engaged"}},
  "media": {"idle": {"src": "assets/face/idle*.png", "loop": True}, "talk": {"src": "assets/face/talk_*.png"}},
  "triggers": {"engage": {"clips": ["assets/voice/engage_*.ogg"], "cooldown_s": 10}},
  "rules": [{"glob": "assets/voice/*hello*", "trigger": "open_morning"}],
  "subtitles": "assets/subs.json", "scripts": ["extra.js"],
}
SAMPLE_FILES = {
  "assets/face/idle.png": b"png", "assets/face/talk_1.png": b"png", "assets/face/talk_2.png": b"png",
  "assets/voice/engage_1.ogg": b"ogg", "assets/voice/engage_2.ogg": b"ogg", "assets/voice/hello_a.ogg": b"ogg",
  "assets/voice/spare.ogg": b"ogg", "assets/subs.json": json.dumps({"assets/voice/engage_1.ogg": "Line one"}),
  "extra.js": "window.extra = 1;", "style.css": "body{color:red}",
}


class TestManifest(unittest.TestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)

  def test_sample_resolves(self):
    t = load_theme("sample", write_theme(self.tmp.name, "sample", SAMPLE, SAMPLE_FILES), False)
    self.assertEqual([], t.errors)
    r = t.resolved
    self.assertEqual(["/sample/assets/face/talk_1.png", "/sample/assets/face/talk_2.png"], r["media"]["talk"]["srcs"])
    self.assertEqual(2, len(r["triggers"]["engage"]["clips"]))
    self.assertEqual(["/sample/assets/voice/hello_a.ogg"], r["triggers"]["open_morning"]["clips"])
    self.assertEqual(["/sample/assets/voice/spare.ogg"], r["unmapped"])
    self.assertEqual("Line one", r["subtitles"]["/sample/assets/voice/engage_1.ogg"])

  def test_bad_manifests(self):
    cases = {
      "reserved mount": {**SAMPLE, "mount": "api"},
      "static clash": {**SAMPLE, "mount": "js"},
      "bad kind": {**SAMPLE, "kind": "flash"},
      "bad token": {**SAMPLE, "tokens": {"bg": "red;}body{display:none"}},
      "path out": {**SAMPLE, "scripts": ["../../etc/passwd"]},
      "old schema": {**SAMPLE, "schema": 99},
      "server without front page": {"kind": "server", "pages": {"x": {"view": "drive"}}},
    }
    for label, manifest in cases.items():
      with self.subTest(label):
        t = load_theme("bad", write_theme(self.tmp.name, "bad", manifest), False)
        self.assertTrue(t.errors, label)

  def test_bad_folder_name_and_json(self):
    self.assertTrue(load_theme("Bad Name", write_theme(self.tmp.name, "Bad Name", SAMPLE), False).errors)
    d = os.path.join(self.tmp.name, "broken")
    os.makedirs(d)
    with open(os.path.join(d, "theme.json"), "w") as f:
      f.write("{nope")
    self.assertIn("can't be read", load_theme("broken", d, False).errors[0])

  def test_expand_keeps_order_and_plain_names(self):
    files = ["a/1.ogg", "a/2.ogg", "b.ogg"]
    self.assertEqual(["b.ogg", "a/1.ogg", "a/2.ogg"], expand(["b.ogg", "a/*.ogg", "a/1.ogg"], files))
    self.assertEqual([], expand("missing.ogg", files))


class TestTemplates(unittest.TestCase):
  def test_escapes_and_loops(self):
    out = render_template("{% for p in places %}<i>{{ p.name }}</i>{% endfor %}{% if not x %}none{% else %}{{ x }}{% endif %}",
                          {"places": [{"name": "<a>"}, {"name": "B"}], "x": None})
    self.assertEqual("<i>&lt;a&gt;</i><i>B</i>none", out)

  def test_compare_and_raw_blocks(self):
    self.assertEqual("fast", render_template("{% if v > 20 %}fast{% endif %}", {"v": 25}))
    self.assertEqual("<b>", render_template("{{ blocks.x|raw }}", {"blocks": {"x": "<b>"}}))

  def test_refuses_code_and_raw_values(self):
    for bad in ("{{ a + b }}", "{{ name|raw }}", "{% if a %}", "{% for a b %}{% endfor %}", "{% import os %}", "{{ __class__.x() }}"):
      with self.subTest(bad), self.assertRaises(TemplateError):
        render_template(bad, {})


class TestThemeRoutes(unittest.IsolatedAsyncioTestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    self.dir = os.path.join(self.tmp.name, "themes")
    for name, value in (("THEMES_DIR", self.dir), ("THEMES_STATE", os.path.join(self.tmp.name, "themes.json")), ("FREE_SPACE_MARGIN", 0)):
      p = mock.patch.object(themes, name, value)
      p.start()
      self.addCleanup(p.stop)
    os.makedirs(self.dir)
    write_theme(self.dir, "sample", SAMPLE, SAMPLE_FILES)
    write_theme(self.dir, "mcu", {"kind": "server", "mount": "mcu", "tabs": [["", "Home"]],
                                  "pages": {"": {"template": "pages/home.html", "context": ["drive", "nav"], "refresh_s": 3},
                                            "lite-drive": {"view": "drive"}},
                                  "actions": {"go": "nav_go"}},
                {"pages/home.html": ("<html><head></head><body>{{ drive.speed }} {{ drive.unit }}|{{ nav.destination.name }}|" +
                                     "{% for f in nav.favorites %}{{ f.name }};{% endfor %}|{{ drive.alert.text }}</body></html>"),
                 "style.css": "b{color:blue}"})

  async def client(self, server=None):
    self.server = server or FakeServer()
    app = web.Application()
    self.server.themes_setup()
    self.server.theme_routes(app)
    app.router.add_get("/{filename:.*}", self.server.handle_static)
    self.server.theme_catchall_routes(app)
    c = TestClient(TestServer(app))
    await c.start_server()
    self.addAsyncCleanup(c.close)
    return c

  async def test_list_includes_lite_and_user_themes(self):
    c = await self.client()
    data = await (await c.get("/api/themes")).json()
    by_id = {t["id"]: t for t in data["themes"]}
    self.assertTrue(by_id["lite"]["builtin"])
    self.assertEqual("server", by_id["lite"]["kind"])
    self.assertTrue(by_id["sample"]["ok"])

  async def test_client_page_gets_engine_and_tokens(self):
    c = await self.client()
    text = await (await c.get("/sample/")).text()
    self.assertIn("/theme-engine/engine.js", text)
    self.assertIn("--ps-accent:#3fa7ff;", text)
    self.assertIn('href="/sample/style.css"', text)
    self.assertIn('src="/sample/extra.js"', text)
    self.assertIn('"mount": "sample"', text)
    self.assertEqual(200, (await c.get("/sample/assets/face/idle.png")).status)
    self.assertEqual(404, (await c.get("/sample/theme.json")).status)
    r = await c.get(URL("/sample/%2E%2E/%2E%2E/etc/passwd", encoded=True))
    self.assertNotIn("root:", await r.text())
    self.assertIsNone(themes._safe_join(self.dir, "../x"))
    self.assertIsNone(themes._safe_join(self.dir, "/etc/passwd"))

  async def test_theme_api_gives_urls(self):
    c = await self.client()
    data = await (await c.get("/api/themes/sample")).json()
    self.assertEqual(2, len(data["triggers"]["engage"]["clips"]))
    self.assertEqual({"idle", "talk"}, set(data["media"]))

  async def test_server_template_page(self):
    c = await self.client()
    text = await (await c.get("/mcu")).text()
    self.assertIn("90 km/h|Lake &lt;b&gt;|Cafe;Shop;|Hold &lt;on&gt;", text)
    self.assertIn('http-equiv="refresh" content="3"', text)
    self.assertIn("<style>b{color:blue}</style>", text)
    self.assertNotIn("<script", text)
    view = await (await c.get("/mcu/lite-drive")).text()
    self.assertIn('href="/mcu"', view)  # the built-in view renders under this theme's mount

  async def test_server_action_under_its_mount(self):
    c = await self.client()
    self.server._nav_apply_destination = lambda place, source="pitstop": place
    r = await c.post("/mcu/go", data={"name": "X", "latitude": "46.1", "longitude": "6.1"}, allow_redirects=False)
    self.assertEqual(303, r.status)
    self.assertTrue(r.headers["Location"].startswith("/mcu/nav"))
    self.assertEqual(404, (await c.post("/mcu/nope", data={})).status)
    self.assertEqual(404, (await c.post("/sample/go", data={})).status)

  async def test_default_theme_opens_at_root(self):
    c = await self.client()
    self.assertEqual(200, (await c.get("/", allow_redirects=False)).status)
    r = await c.post("/api/themes/sample/default", json={"on": True})
    self.assertEqual(200, r.status)
    r = await c.get("/", allow_redirects=False)
    self.assertEqual("/sample/", r.headers["Location"])
    self.assertEqual(400, (await c.post("/api/themes/lite/default", json={"on": True})).status)  # server themes stay off /
    await c.post("/api/themes/sample/default", json={"on": False})
    self.assertEqual(200, (await c.get("/", allow_redirects=False)).status)

  async def test_upload_replace_and_delete(self):
    c = await self.client()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
      z.writestr("mine/theme.json", json.dumps({"name": "Mine", "mount": "mine"}))
      z.writestr("mine/index.html", "<html><head></head><body>hi</body></html>")
    form = FormData()
    form.add_field("file", buf.getvalue(), filename="mine.zip")
    r = await c.post("/api/themes/upload", data=form)
    self.assertEqual(200, r.status, await r.text())
    self.assertIn("hi", await (await c.get("/mine/")).text())
    self.assertEqual(200, (await c.delete("/api/themes/mine")).status)
    self.assertEqual(404, (await c.get("/api/themes/mine")).status)
    self.assertEqual(400, (await c.delete("/api/themes/lite")).status)

  async def test_upload_refused_while_driving_when_large(self):
    c = await self.client(FakeServer(IsOffroad=False))
    form = FormData()
    form.add_field("file", b"x" * 10, filename="t.zip")
    with mock.patch.object(themes, "UPLOAD_ONROAD_LIMIT", 5):
      r = await c.post("/api/themes/upload", data=form)
    self.assertEqual(413, r.status)


class TestZip(unittest.TestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    for name, value in (("THEMES_DIR", self.tmp.name), ("FREE_SPACE_MARGIN", 0)):
      p = mock.patch.object(themes, name, value)
      p.start()
      self.addCleanup(p.stop)

  def zip(self, entries):
    path = os.path.join(self.tmp.name, "t.zip")
    with zipfile.ZipFile(path, "w") as z:
      for name, data in entries.items():
        z.writestr(name, data)
    return path

  def test_zip_slip_refused(self):
    with self.assertRaises(ValueError):
      install_zip(self.zip({"theme.json": "{}", "../evil.txt": "x"}), "ok")
    self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.tmp.name), "evil.txt")))

  def test_needs_theme_json(self):
    with self.assertRaises(ValueError):
      install_zip(self.zip({"a/readme.txt": "x"}))

  def test_bad_theme_not_installed(self):
    with self.assertRaises(ValueError):
      install_zip(self.zip({"t/theme.json": json.dumps({"mount": "api"})}))
    self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "t")))


if __name__ == "__main__":
  unittest.main()
