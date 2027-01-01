"""PitStop Lite: small server-rendered pages for the Tesla MCU1 browser, under /lite.

The MCU1 browser is an old, slow WebKit, so these pages carry no script and no external file: plain HTML with one
inline style, forms that post and come back with a 303, and a meta refresh where values change. Writes go through
the same checks as the full settings page and navigation."""
import asyncio
import json
import logging
import math
import os
import urllib.parse
from html import escape

from aiohttp import web

from openpilot.pitstop.base import PitStopBase
from openpilot.pitstop.extra_settings import pitstop_schema
from openpilot.pitstop.navigation import clean_place, parse_coordinates

logger = logging.getLogger("pitstop")

# the settings changed most from the car, in this order
LITE_KEYS = (
  "TeslaCoopSteering", "TeslaSetSpeedFollowsLimit", "LongitudinalPersonality", "AutoLaneChangeTimer",
  "LaneTurnDesire", "LaneTurnValue", "BlinkerPauseLateralControl", "SpeedLimitMode", "IsMetric",
)
KPH_PER_MPH = 1.609344
MS_TO_KPH = 3.6
MS_TO_MPH = 2.2369363
SPEED_KEPT_IN_MPH = {"LaneTurnValue"}
DRIVE_REFRESH_S = 2
STATUS_REFRESH_S = 10
MAX_PLACES = 8

STYLE = """
body{margin:0;background:#111;color:#eee;font-family:Arial,Helvetica,sans-serif;font-size:22px}
a{color:#8cf}
.top{background:#222;padding:8px}
.top a{display:inline-block;padding:14px 20px;margin:2px;background:#333;color:#eee;text-decoration:none;border-radius:6px}
.top a.on{background:#2a6bd6}
.top a.full{background:#222;color:#8cf}
.box{margin:10px;padding:14px;background:#1c1c1c;border-radius:8px}
.msg{margin:10px;padding:12px;background:#2d3b22;border-radius:8px}
.err{background:#4a2020}
h2{margin:0 0 8px 0;font-size:24px;color:#aaa;font-weight:normal}
table{border-collapse:collapse;width:100%}
td{padding:8px 6px;border-bottom:1px solid #2a2a2a;vertical-align:middle}
td.k{color:#aaa;width:45%}
.big{font-size:96px;font-weight:bold;line-height:1}
.mid{font-size:40px;font-weight:bold}
.small{font-size:18px;color:#999}
.ok{color:#5d5}.warn{color:#fc5}.bad{color:#f66}
form{display:inline;margin:0}
button{font-size:22px;min-width:64px;min-height:60px;padding:8px 16px;margin:3px;background:#333;color:#eee;border:1px solid #555;border-radius:6px}
button.sel{background:#2a6bd6;border-color:#2a6bd6}
input[type=text]{font-size:22px;padding:12px;width:60%;background:#222;color:#eee;border:1px solid #555}
.alert{margin:10px;padding:16px;border-radius:8px;font-size:28px;background:#444}
.alert.userPrompt{background:#7a5a00}.alert.critical{background:#8a1a1a}
"""


def kept_in_mph(key: str) -> bool:
  return key in SPEED_KEPT_IN_MPH


def shown_value(key: str, kept, metric: bool):
  """What the page shows: a setting kept in mph is shown in km/h with metric on."""
  try:
    v = float(kept)
  except (TypeError, ValueError):
    return kept
  if kept_in_mph(key) and metric:
    return round(v * KPH_PER_MPH)
  return int(v) if v == int(v) else v


def kept_value(key: str, shown, metric: bool) -> str:
  if kept_in_mph(key) and metric:
    return str(round(float(shown) / KPH_PER_MPH, 2))
  return str(shown)


def shown_range(key: str, item: dict, metric: bool) -> tuple[float, float, float]:
  lo, hi, step = float(item.get("min", 0)), float(item.get("max", 100)), float(item.get("step") or 1)
  if kept_in_mph(key) and metric:
    # rounded inward, so a saved value never leaves the mph range
    return math.ceil(lo * KPH_PER_MPH), math.floor(hi * KPH_PER_MPH), 1
  return lo, hi, step


def schema_items(schema: dict) -> dict:
  found = {}

  def walk(o):
    if isinstance(o, dict):
      if o.get("key") and o.get("widget"):
        found.setdefault(o["key"], o)
      for v in o.values():
        walk(v)
    elif isinstance(o, list):
      for x in o:
        walk(x)
  walk(schema)
  return found


def fmt_num(x, digits=0) -> str:
  if x is None:
    return "-"
  return f"{x:.{digits}f}" if digits else str(int(round(x)))


def speed(ms, metric: bool) -> str:
  if ms is None:
    return "-"
  return fmt_num(ms * (MS_TO_KPH if metric else MS_TO_MPH))


def page(title: str, active: str, body: str, msg: str = "", error: bool = False, refresh: int = 0) -> str:
  tabs = (("/lite", "Drive"), ("/lite/settings", "Toggles"), ("/lite/nav", "Navigate"), ("/lite/status", "Status"))
  links = "".join(f'<a href="{href}"{" class=on" if href == active else ""}>{name}</a>' for href, name in tabs)
  meta = f'<meta http-equiv="refresh" content="{refresh}">' if refresh else ""
  note = f'<div class="msg{" err" if error else ""}">{escape(msg)}</div>' if msg else ""
  return ('<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">' +
          f'{meta}<title>{escape(title)}</title><style>{STYLE}</style></head><body>' +
          f'<div class="top">{links}<a class="full" href="/">Full PitStop</a></div>{note}{body}</body></html>')


def html_response(text: str) -> web.Response:
  return web.Response(text=text, content_type="text/html", headers={"Cache-Control": "no-store"})


def back_to(path: str, msg: str = "", error: bool = False, anchor: str = "") -> web.HTTPSeeOther:
  query = urllib.parse.urlencode({"msg": msg, **({"err": "1"} if error else {})}) if msg else ""
  return web.HTTPSeeOther(path + (f"?{query}" if query else "") + (f"#{anchor}" if anchor else ""))


def post_button(action: str, label: str, fields: dict, selected: bool = False) -> str:
  hidden = "".join(f'<input type="hidden" name="{escape(k)}" value="{escape(str(v))}">' for k, v in fields.items())
  cls = ' class="sel"' if selected else ""
  return f'<form method="post" action="{action}">{hidden}<button{cls}>{escape(label)}</button></form>'


def render_drive(live: dict | None, metric: bool, engaged: bool, destination: dict | None) -> str:
  if not live or not live.get("onroad"):
    dest = f'<p>Destination: {escape(destination["name"])}</p>' if destination else ""
    return f'<div class="box"><div class="mid">Parked</div><p class="small">The drive view fills in once the car is on.</p>{dest}</div>'
  unit = "km/h" if metric else "mph"
  s = live.get("sample") or {}
  limit = (live.get("speedLimit") or {})
  state = live.get("state") or "-"
  mads = live.get("madsState") or "-"
  cls = "ok" if engaged else ("warn" if state in ("preEnabled", "overriding", "softDisabling") else "")
  out = []
  alert = live.get("alert")
  if alert:
    out.append(f'<div class="alert {escape(alert.get("status") or "")}">{escape(alert.get("text1") or "")}' +
               f'<div class="small">{escape(alert.get("text2") or "")}</div></div>')
  set_speed = speed(s.get("vSet"), metric) if live.get("cruiseEnabled") else "off"
  out.append('<div class="box"><table><tr>' +
             f'<td><div class="big">{speed(s.get("v"), metric)}</div><div class="small">{unit}</div></td>' +
             f'<td><div class="mid">{set_speed}</div><div class="small">set</div></td>' +
             f'<td><div class="mid">{speed(limit.get("final"), metric)}</div><div class="small">limit {escape(str(limit.get("source") or ""))}</div></td>' +
             '</tr></table></div>')
  lead = live.get("lead") or {}
  lead_text = (f'{fmt_num(lead.get("dRel"))} m, {speed(lead.get("vLead"), metric)} {unit}' if lead.get("present") else "none")
  follow = live.get("follow") or {}
  rows = [
    ("Openpilot", f'<span class="{cls}">{escape(state)}</span>'),
    ("Steering (MADS)", escape(mads)),
    ("Lead car", lead_text),
    ("Gear", escape(str(live.get("gear") or "-"))),
    ("Set speed follow", escape(str(follow.get("state") or "-"))),
  ]
  if destination:
    rows.append(("Destination", escape(destination["name"])))
  out.append('<div class="box"><table>' + "".join(f'<tr><td class="k">{k}</td><td>{v}</td></tr>' for k, v in rows) + '</table></div>')
  return "".join(out)


def render_setting(key: str, item: dict, current: str, metric: bool, block: str | None) -> str:
  title = escape(item.get("title") or key)
  head = f'<tr id="{key}"><td class="k">{title}</td><td>'
  if block:
    return head + f'<span class="small">{escape(block)}</span></td></tr>'
  widget = item.get("widget")
  act = "/lite/set"
  if widget == "toggle":
    on = current in ("1", "true", "True")
    return head + post_button(act, "On", {"key": key, "value": "1"}, on) + post_button(act, "Off", {"key": key, "value": "0"}, not on) + '</td></tr>'
  options = item.get("options") or []
  if options:
    return head + "".join(post_button(act, str(o["label"]), {"key": key, "value": o["value"]}, str(o["value"]) == current)
                          for o in options) + '</td></tr>'
  lo, hi, step = shown_range(key, item, metric)
  try:
    value = float(shown_value(key, current, metric))
  except (TypeError, ValueError):
    value = lo
  unit = (" km/h" if metric else " mph") if kept_in_mph(key) else (f' {item["unit"]}' if isinstance(item.get("unit"), str) else "")
  down, up = max(lo, value - step), min(hi, value + step)
  show = lambda v: fmt_num(v) if step >= 1 else f"{v:g}"  # noqa: E731
  return (head + post_button(act, "-", {"key": key, "value": show(down)}) +
          f'<span class="mid"> {show(value)}{escape(unit)} </span>' +
          post_button(act, "+", {"key": key, "value": show(up)}) + '</td></tr>')


def place_button(place: dict, label: str | None = None) -> str:
  fields = {"name": place.get("name") or "", "address": place.get("address") or "",
            "latitude": place.get("latitude"), "longitude": place.get("longitude")}
  return post_button("/lite/nav/go", label or place.get("name") or "?", fields)


class LiteMixin(PitStopBase):
  _lite_items: dict | None = None

  def lite_routes(self, app: web.Application) -> None:
    app.router.add_get("/lite", self.handle_lite_drive)
    app.router.add_get("/lite/settings", self.handle_lite_settings)
    app.router.add_get("/lite/status", self.handle_lite_status)
    app.router.add_get("/lite/nav", self.handle_lite_nav)
    app.router.add_post("/lite/set", self.handle_lite_set)
    app.router.add_post("/lite/nav/go", self.handle_lite_nav_go)
    app.router.add_post("/lite/nav/clear", self.handle_lite_nav_clear)

  def _lite_schema_items(self) -> dict:
    if self._lite_items is None:
      self._lite_items = schema_items(pitstop_schema())
    return self._lite_items

  def _lite_current(self, key: str) -> str:
    try:
      return self._param_to_str(self.params.get(key, return_default=True))
    except Exception:
      return ""

  def _lite_destination(self) -> dict | None:
    try:
      return self._nav_current_destination()
    except Exception:
      return None

  @staticmethod
  def _lite_msg(request) -> tuple[str, bool]:
    return (request.query.get("msg") or "")[:200], request.query.get("err") == "1"

  async def handle_lite_drive(self, request):
    msg, err = self._lite_msg(request)
    body = render_drive(self._cockpit_live, self.params.get_bool("IsMetric"), self._is_engaged, self._lite_destination())
    return html_response(page("PitStop Lite", "/lite", body, msg, err, refresh=DRIVE_REFRESH_S))

  async def handle_lite_settings(self, request):
    from openpilot.pitstop.setting_gates import collect_setting_gates, write_block_reason
    msg, err = self._lite_msg(request)
    if self._setting_gates is None:
      self._setting_gates = collect_setting_gates(pitstop_schema())
    items = self._lite_schema_items()
    metric = self.params.get_bool("IsMetric")
    offroad = self.params.get_bool("IsOffroad")
    rows = []
    for key in LITE_KEYS:
      item = items.get(key)
      if item is None:
        continue
      block = write_block_reason(self._setting_gates.get(key), offroad, self._is_engaged)
      rows.append(render_setting(key, item, self._lite_current(key), metric, block))
    body = '<div class="box"><table>' + "".join(rows) + '</table></div>'
    return html_response(page("PitStop Lite: toggles", "/lite/settings", body, msg, err))

  async def handle_lite_set(self, request):
    form = await request.post()
    key = str(form.get("key") or "")
    value = str(form.get("value") or "")
    item = self._lite_schema_items().get(key)
    if key not in LITE_KEYS or item is None:
      raise back_to("/lite/settings", "That setting can't be changed here", error=True)
    title = item.get("title") or key
    try:
      self._check_setting_write(key)
    except web.HTTPConflict as e:
      raise back_to("/lite/settings", e.text or f"{title}: blocked", error=True, anchor=key) from None
    metric = self.params.get_bool("IsMetric")
    widget = item.get("widget")
    if widget == "toggle":
      if value not in ("0", "1"):
        raise back_to("/lite/settings", f"{title}: bad value", error=True, anchor=key)
    elif item.get("options"):
      if value not in {str(o["value"]) for o in item["options"]}:
        raise back_to("/lite/settings", f"{title}: bad value", error=True, anchor=key)
    else:
      lo, hi, _ = shown_range(key, item, metric)
      try:
        shown = min(hi, max(lo, float(value)))
      except ValueError:
        raise back_to("/lite/settings", f"{title}: bad value", error=True, anchor=key) from None
      value = kept_value(key, shown if shown != int(shown) else int(shown), metric)
    try:
      self._apply_setting_side_effects(key, value == "1")
      self._smart_put(key, value)
    except web.HTTPException as e:
      raise back_to("/lite/settings", e.text or f"{title}: not saved", error=True, anchor=key) from None
    except (ValueError, TypeError) as e:
      raise back_to("/lite/settings", f"{title}: {e}", error=True, anchor=key) from None
    logger.info(f"[LITE] {key} = {value}")
    raise back_to("/lite/settings", f"{title}: saved", anchor=key)

  async def handle_lite_status(self, request):
    msg, err = self._lite_msg(request)
    loop = asyncio.get_running_loop()
    try:
      health = json.loads((await loop.run_in_executor(None, self._health_response)).body)
    except Exception:
      logger.exception("[LITE] health failed")
      health = {}
    system = health.get("system") or {}
    rows = [
      ("State", "driving" if system.get("started") else "parked"),
      ("Engaged", "yes" if self._is_engaged else "no"),
      ("AGNOS", f'{system.get("agnos_current") or "-"}' + ("" if system.get("agnos_current") == system.get("agnos_expected")
                                                           else f' (expected {system.get("agnos_expected") or "-"})')),
    ]
    car = health.get("car") or {}
    if car.get("fingerprint"):
      rows.append(("Car", str(car["fingerprint"])))
    for i, ps in enumerate(health.get("pandas") or []):
      faults = ", ".join(ps.get("faults") or []) or "none"
      rows.append((f"Panda {i}" if i else "Panda", f'{ps.get("type") or "-"}, faults: {faults}, blocked {ps.get("safety_tx_blocked", "-")}'))
    try:
      models = json.loads((await self.handle_models_active(request)).body)
      rows.append(("Driving model", str(models.get("displayName") or models.get("internalName") or "-")))
    except Exception:
      pass
    try:
      st = os.statvfs("/data" if os.path.isdir("/data") else "/")
      rows.append(("Disk free", f"{st.f_frsize * st.f_bavail / 1e9:.1f} GB"))
    except OSError:
      pass
    exited = system.get("exited_processes") or []
    if exited:
      rows.append(("Exited", ", ".join(f'{x["name"]} ({x["exit_code"]})' for x in exited)))
    try:
      from openpilot.common.git import get_commit
      rows.append(("Commit", (get_commit() or "-")[:10]))
    except Exception:
      pass
    problems = health.get("problems") or []
    plist = "".join(f'<tr><td class="{"bad" if p.get("severity") == "error" else "warn"}">{escape(str(p.get("text") or p))}</td></tr>'
                    for p in problems) or '<tr><td class="ok">No problems</td></tr>'
    body = ('<div class="box"><h2>Problems</h2><table>' + plist + '</table></div>' +
            '<div class="box"><table>' + "".join(f'<tr><td class="k">{escape(k)}</td><td>{escape(v)}</td></tr>' for k, v in rows) +
            '</table></div>')
    return html_response(page("PitStop Lite: status", "/lite/status", body, msg, err, refresh=STATUS_REFRESH_S))

  async def _lite_search(self, query: str, online: bool) -> tuple[list[dict], str]:
    if coords := parse_coordinates(query):
      lat, lon = coords
      return [{"name": f"{lat:.5f}, {lon:.5f}", "address": "Coordinates", "latitude": lat, "longitude": lon}], ""
    if not online and getattr(self, "_tiles", None) is not None:
      found = await self.map_search_offline(query[:200])
      return found.get("results") or [], found.get("note") or ""
    try:
      results = await asyncio.get_running_loop().run_in_executor(None, self._nav_search_remote, query[:200], self._nav_position)
      return results, ""
    except Exception as e:
      logger.warning(f"[LITE] search failed: {e}")
      return [], "Online search failed"

  async def handle_lite_nav(self, request):
    msg, err = self._lite_msg(request)
    query = (request.query.get("q") or "").strip()
    online = request.query.get("online") == "1"
    out = []
    dest = self._lite_destination()
    if dest:
      out.append(f'<div class="box"><h2>Destination</h2><div class="mid">{escape(dest["name"])}</div>' +
                 f'<div class="small">{escape(dest.get("address") or "")}</div>'
                 + post_button("/lite/nav/clear", "Clear", {}) + '</div>')
    out.append('<div class="box"><form method="get" action="/lite/nav">' +
               f'<input type="text" name="q" value="{escape(query)}" placeholder="Street, place or lat, lon">' +
               '<button>Search</button></form></div>')
    if query:
      results, note = await self._lite_search(query, online)
      rows = "".join(f'<tr><td>{escape(r.get("name") or "")}<div class="small">{escape(r.get("address") or "")}</div></td>' +
                     f'<td>{place_button(r, "Go")}</td></tr>' for r in results[:MAX_PLACES])
      more = "" if online else f'<p><a href="/lite/nav?{urllib.parse.urlencode({"q": query, "online": "1"})}">Search online</a></p>'
      out.append('<div class="box"><h2>Results</h2>' + (f'<p class="small">{escape(note)}</p>' if note else "")
                 + (f'<table>{rows}</table>' if rows else '<p>Nothing found</p>') + more + '</div>')
    try:
      places = self._nav_load_places()
    except Exception:
      places = {}
    quick = [place_button(places[s], s.capitalize()) for s in ("home", "work") if places.get(s)]
    if quick:
      out.append('<div class="box"><h2>Places</h2>' + "".join(quick) + '</div>')
    for title, key in (("Favorites", "favorites"), ("Recent", "recents")):
      lst = (places.get(key) or [])[:MAX_PLACES]
      if lst:
        out.append(f'<div class="box"><h2>{title}</h2><table>' + "".join(
          f'<tr><td>{escape(p.get("name") or "")}<div class="small">{escape(p.get("address") or "")}</div></td><td>{place_button(p, "Go")}</td></tr>'
          for p in lst) + '</table></div>')
    return html_response(page("PitStop Lite: navigate", "/lite/nav", "".join(out), msg, err))

  async def handle_lite_nav_go(self, request):
    form = await request.post()
    try:
      place = clean_place({k: form.get(k) for k in ("name", "address", "latitude", "longitude")})
    except web.HTTPBadRequest as e:
      raise back_to("/lite/nav", e.text or "Bad destination", error=True) from None
    place = self._nav_apply_destination(place, source="pitstop")
    if hasattr(self, "tesla_send_after_destination"):
      self.tesla_send_after_destination(place, "pitstop")
    raise back_to("/lite/nav", f'Navigating to {place["name"]}')

  async def handle_lite_nav_clear(self, request):
    self._nav_clear_destination("lite")
    raise back_to("/lite/nav", "Destination cleared")
