"""Server themes: script-free pages for old browsers, rendered on the comma.

A server theme's manifest lists its pages and form actions:
  "pages":   {"": {"view": "drive"}, "trip": {"template": "pages/trip.html", "context": ["drive", "nav"], "refresh_s": 2}}
  "actions": {"set": "set", "nav/go": "nav_go", "tools/*": "tool"}
  "tabs":    [["", "Drive"], ["/trip", "Trip"]]
A page is either a built-in view (server_views.py, the pages the included Lite theme is made of) or a template of
the theme's own, filled from the contexts it names. Actions are the built-in form handlers; they answer with a 303
back to a page of the theme. The theme's style.css is put inline, so each page is one request."""
import html
import math
import os
import re

from aiohttp import web

from openpilot.pitstop.server_views import VIEW, html_response, render_drive, speed

VIEWS = {"drive": "handle_lite_drive", "status": "handle_lite_status", "settings": "handle_lite_settings",
         "nav": "handle_lite_nav", "models": "handle_lite_models", "tools": "handle_lite_tools"}
ACTIONS = {"set": "handle_lite_set", "nav_go": "handle_lite_nav_go", "nav_clear": "handle_lite_nav_clear",
           "models_select": "handle_lite_models_select", "models_default": "handle_lite_models_default", "tool": "handle_lite_tool"}
CONTEXTS = ("drive", "nav", "status")
MAX_TEMPLATE = 256 * 1024


# ---- a small template language: {{ a.b }}, {{ blocks.x|raw }}, {% if %}/{% else %}/{% endif %}, {% for x in a %} ----

class TemplateError(ValueError):
  pass


_TOKEN = re.compile(r"({{.*?}}|{%.*?%})", re.S)
_PATH = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)*$")
_RAW_OK = ("blocks.",)


def _parse(text: str):
  root: list = []
  stack = [("root", root, None)]
  for part in _TOKEN.split(text):
    if not part:
      continue
    body = stack[-1][1]
    if part.startswith("{{"):
      expr = part[2:-2].strip()
      raw = expr.endswith("|raw")
      path = expr[:-4].strip() if raw else expr
      if not _PATH.match(path):
        raise TemplateError(f"not a value: {expr}")
      if raw and not path.startswith(_RAW_OK):
        raise TemplateError(f"|raw is only for blocks: {expr}")
      body.append(("var", path, raw))
    elif part.startswith("{%"):
      words = part[2:-2].split()
      if not words:
        raise TemplateError("empty tag")
      tag = words[0]
      if tag == "if":
        node = ("if", _condition(words[1:]), [], [])
        body.append(node)
        stack.append(("if", node[2], node))
      elif tag == "else":
        if stack[-1][0] != "if":
          raise TemplateError("else outside if")
        node = stack.pop()[2]
        stack.append(("else", node[3], node))
      elif tag == "endif":
        if stack[-1][0] not in ("if", "else"):
          raise TemplateError("endif without if")
        stack.pop()
      elif tag == "for":
        if len(words) != 4 or words[2] != "in" or not _PATH.match(words[3]) or not _PATH.match(words[1]):
          raise TemplateError("write: for item in list")
        node = ("for", words[1], words[3], [])
        body.append(node)
        stack.append(("for", node[3], node))
      elif tag == "endfor":
        if stack[-1][0] != "for":
          raise TemplateError("endfor without for")
        stack.pop()
      else:
        raise TemplateError(f"unknown tag {tag}")
    else:
      body.append(("text", part))
  if len(stack) != 1:
    raise TemplateError(f"{stack[-1][0]} is not closed")
  return root


def _condition(words: list[str]):
  negate = bool(words) and words[0] == "not"
  words = words[1:] if negate else words
  if len(words) == 1 and _PATH.match(words[0]):
    return (negate, words[0], None, None)
  if len(words) == 3 and _PATH.match(words[0]) and words[1] in ("==", "!=", "<", ">", "<=", ">="):
    lit = words[2]
    if lit[:1] in "\"'" and lit[-1:] == lit[:1]:
      value = lit[1:-1]
    else:
      try:
        value = float(lit)
      except ValueError:
        raise TemplateError(f"not a literal: {lit}") from None
    return (negate, words[0], words[1], value)
  raise TemplateError("write: if path, if not path, or if path == literal")


def _lookup(path: str, scopes: list[dict]):
  head, *rest = path.split(".")
  for scope in reversed(scopes):
    if head in scope:
      value = scope[head]
      break
  else:
    return None
  for key in rest:
    if isinstance(value, dict):
      value = value.get(key)
    elif isinstance(value, list) and key.isdigit():
      value = value[int(key)] if int(key) < len(value) else None
    else:
      return None
  return value


def _test(cond, scopes) -> bool:
  negate, path, op, lit = cond
  v = _lookup(path, scopes)
  if op is None:
    result = bool(v)
  else:
    try:
      a, b = (float(v), lit) if isinstance(lit, float) else (str(v if v is not None else ""), lit)
      result = {"==": a == b, "!=": a != b, "<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]
    except (TypeError, ValueError):
      result = False
  return result != negate


def _show(v) -> str:
  if v is None:
    return ""
  if isinstance(v, bool):
    return "yes" if v else "no"
  if isinstance(v, float):
    return "" if math.isnan(v) else (str(int(v)) if v.is_integer() else f"{v:.1f}")
  return str(v)


def _render(nodes, scopes, out: list) -> None:
  for node in nodes:
    kind = node[0]
    if kind == "text":
      out.append(node[1])
    elif kind == "var":
      v = _show(_lookup(node[1], scopes))
      out.append(v if node[2] else html.escape(v))
    elif kind == "if":
      _render(node[2] if _test(node[1], scopes) else node[3], scopes, out)
    elif kind == "for":
      items = _lookup(node[2], scopes)
      for i, item in enumerate(items if isinstance(items, list) else []):
        _render(node[3], scopes + [{node[1]: item, "loop": {"index": i, "first": i == 0}}], out)


def render_template(text: str, context: dict) -> str:
  out: list[str] = []
  _render(_parse(text), [context], out)
  return "".join(out)


# ---- contexts a template can ask for ----

def drive_context(live: dict | None, metric: bool, engaged: bool) -> dict:
  live = live or {}
  s = live.get("sample") or {}
  limit = (live.get("speedLimit") or {}).get("final")
  lead = live.get("lead") or {}
  alert = live.get("alert") or {}
  return {
    "onroad": bool(live.get("onroad")), "engaged": engaged, "metric": metric, "unit": "km/h" if metric else "mph",
    "speed": speed(s.get("v"), metric), "set_speed": speed(s.get("vSet"), metric) if live.get("cruiseEnabled") else "",
    "limit": speed(limit, metric) if limit else "", "gear": live.get("gear") or "", "state": live.get("state") or "",
    "mads": live.get("madsState") or "",
    "lead": {"present": bool(lead.get("present")), "distance": round(lead["dRel"]) if lead.get("dRel") is not None else None},
    "alert": {"text": " ".join(x for x in (alert.get("text1"), alert.get("text2")) if x), "status": alert.get("status") or ""},
  }


class ServerThemeMixin:

  def _view_context(self, t, base: str) -> dict:
    style = ""
    rel = t.manifest.get("style") or ("style.css" if "style.css" in t.files else None)
    if rel:
      try:
        with open(os.path.join(t.root, rel), encoding="utf-8") as f:
          style = f.read().replace("</", "<\\/")
      except OSError:
        pass
    tabs = [(str(a), str(b)) for a, b in (t.manifest.get("tabs") or []) if isinstance(a, str)]
    return {"base": base, "name": t.manifest.get("name") or t.id, "tabs": tabs, "style": style}

  async def _in_view(self, t, fn, request):
    token = VIEW.set(self._view_context(t, f"/{t.mount}"))
    try:
      return await fn(request)
    finally:
      VIEW.reset(token)

  async def server_theme_page(self, request, t, tail: str):
    page = (t.manifest.get("pages") or {}).get(tail.rstrip("/"))
    if page is None:
      raise web.HTTPNotFound()
    if page.get("view"):
      name = VIEWS.get(page["view"])
      if name is None:
        raise web.HTTPNotFound(text=f"No view {page['view']}")
      return await self._in_view(t, getattr(self, name), request)
    return self._render_theme_template(request, t, page)

  def _render_theme_template(self, request, t, page: dict) -> web.Response:
    path = os.path.join(t.root, page["template"])
    if os.path.getsize(path) > MAX_TEMPLATE:
      raise web.HTTPInternalServerError(text="Template too large")
    with open(path, encoding="utf-8") as f:
      text = f.read()
    view = self._view_context(t, f"/{t.mount}")
    metric = self.params.get_bool("IsMetric")
    ctx = {"theme": {"name": view["name"], "base": view["base"], "tabs": [{"href": view["base"] + h, "name": n} for h, n in view["tabs"]]},
           "msg": (request.query.get("msg") or "")[:300], "error": request.query.get("err") == "1",
           "query": {k: v[:200] for k, v in request.query.items()}, "blocks": {}}
    wanted = page.get("context") or []
    if "drive" in wanted:
      ctx["drive"] = drive_context(self._cockpit_live, metric, self._is_engaged)
      token = VIEW.set(view)
      try:
        ctx["blocks"]["drive"] = render_drive(self._cockpit_live, metric, self._is_engaged, self._lite_destination())
      finally:
        VIEW.reset(token)
    if "nav" in wanted:
      places = self._nav_load_places()
      ctx["nav"] = {"destination": self._lite_destination(), "home": places.get("home"), "work": places.get("work"),
                    "favorites": places.get("favorites") or [], "recents": (places.get("recents") or [])[:8]}
    if "status" in wanted:
      ctx["status"] = {"offroad": self.params.get_bool("IsOffroad"), "metric": metric, "engaged": self._is_engaged}
    try:
      body = render_template(text, ctx)
    except TemplateError as e:
      body = f"<!DOCTYPE html><p>Template error in {html.escape(page['template'])}: {html.escape(str(e))}</p>"
    head = f"<style>{view['style']}</style>" if view["style"] else ""
    refresh = page.get("refresh_s")
    if isinstance(refresh, (int, float)) and 0 < refresh <= 3600:
      head = f'<meta http-equiv="refresh" content="{int(refresh)}">' + head
    body = body.replace("</head>", head + "</head>", 1) if "</head>" in body else head + body
    return html_response(body)

  async def server_theme_action(self, request, t, tail: str):
    actions = t.manifest.get("actions") or {}
    tail = tail.rstrip("/")
    action, arg = actions.get(tail), None
    if action is None:
      for pattern, name in actions.items():
        if pattern.endswith("/*") and tail.startswith(pattern[:-1]) and "/" not in tail[len(pattern) - 1:]:
          action, arg = name, tail[len(pattern) - 1:]
          break
    handler = ACTIONS.get(action or "")
    if handler is None:
      raise web.HTTPNotFound()
    if arg is not None:
      request["view_arg"] = arg
    return await self._in_view(t, getattr(self, handler), request)
