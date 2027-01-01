"""Built-in views for server themes: server-rendered pages for old browsers such as the Tesla MCU1's.

The included Lite theme (themes_builtin/lite) is made of these views; any server theme can use them too. They
render under the theme's mount, with its name, tabs and style, through VIEW (set per request by theme_server.py).

The MCU1 browser is an old, slow WebKit, so these pages carry no script and no external file: plain HTML with one
inline style (no CSS variables, no flex or grid), forms that post and come back with a 303, and a meta refresh where
values change. Every write goes through the same checks as the full PitStop; the settings rules are lite_rules.py."""
import asyncio
import contextvars
import json
import logging
import math
import os
import re
import time
import urllib.parse
from html import escape

from aiohttp import web

from openpilot.pitstop.base import PitStopBase
from openpilot.pitstop.constants import BACKUP_DIR_NAME, PITSTOP_DATA_DIR, PREBUILT_PATH
from openpilot.pitstop.drive_recorder import FLAGS
from openpilot.pitstop.extra_settings import pitstop_schema
from openpilot.pitstop.lite_rules import OFFROAD_REASON, Explainer, evaluate_rules, has_offroad_only, sub_panel_visible
from openpilot.pitstop.navigation import clean_place, parse_coordinates
from openpilot.pitstop.setting_gates import QUICKBOOT_KEY

logger = logging.getLogger("pitstop")

# the Quick panel: the settings changed most from the car, in this order
LITE_KEYS = (
  "TeslaCoopSteering", "TeslaSetSpeedFollowsLimit", "LongitudinalPersonality", "AutoLaneChangeTimer",
  "LaneTurnDesire", "LaneTurnValue", "BlinkerPauseLateralControl", "SpeedLimitMode", "IsMetric",
)
# turning these on asks first, like the full settings page (settings.js SETTING_WARNINGS)
SETTING_WARNINGS = {
  "LateralManeuverMode": "Replaces normal steering with a scripted test sequence once engaged, and it won't steer to follow the road. " +
                         "Only use it in a closed area with nothing nearby, and turn it off afterwards.",
  "LongitudinalManeuverMode": "Replaces normal gas and brake control with a scripted test sequence once engaged, and it won't react to " +
                              "traffic. Only use it in a closed area with nothing nearby, and turn it off afterwards.",
  "QuickBootToggle": "Skips the compile step at boot. After an update or any code change the device can run stale binaries, or fail to " +
                     "start, until this is turned off. Only use it on a checkout that's already built.",
}
KPH_PER_MPH = 1.609344
MS_TO_KPH = 3.6
MS_TO_MPH = 2.2369363
SPEED_KEPT_IN_MPH = {"LaneTurnValue"}
SPEED_IN_UNIT = {"BlinkerMinLateralControlSpeed", "CustomAccShortPressIncrement"}
DRIVE_REFRESH_S = 2
STATUS_REFRESH_S = 10
MAX_PLACES = 8
DESC_CHARS = 180
PARK_CLEAR_CM, PARK_OFF_CM = 500, 511



# the server theme rendering the current request: mount path, name, tabs and style
VIEW: contextvars.ContextVar[dict | None] = contextvars.ContextVar("pitstop_view", default=None)
VIEW_DEFAULT = {"base": "/lite", "name": "PitStop Lite", "tabs": [], "style": ""}


def _view() -> dict:
  return VIEW.get() or VIEW_DEFAULT


def B(path: str = "") -> str:
  """A path under the current theme's mount."""
  return _view()["base"] + path


def page_title(suffix: str = "") -> str:
  name = _view()["name"]
  return f"{name}: {suffix}" if suffix else name


# ---- small helpers ----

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


def unit_label(key: str, item: dict, metric: bool, values: dict) -> str:
  if kept_in_mph(key) or key in SPEED_IN_UNIT:
    return "km/h" if metric else "mph"
  if key == "SpeedLimitValueOffset":
    kind = str(values.get("SpeedLimitOffsetType") or "0")
    return "%" if kind == "2" else (("km/h" if metric else "mph") if kind == "1" else "")
  unit = item.get("unit")
  if isinstance(unit, dict):
    return unit.get("metric" if metric else "imperial") or ""
  return unit or ""


def fmt_num(x, digits=0) -> str:
  if x is None:
    return "-"
  return f"{x:.{digits}f}" if digits else str(int(round(x)))


def speed(ms, metric: bool) -> str:
  return "-" if ms is None else fmt_num(ms * (MS_TO_KPH if metric else MS_TO_MPH))


def plain(text: str, limit: int = DESC_CHARS) -> str:
  text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()
  return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "..."


def pill(kind: str, text: str) -> str:
  return f'<span class="pill {kind}">{escape(text)}</span>'


def card(title: str, body: str) -> str:
  return f'<div class="card">{f"<h2>{escape(title)}</h2>" if title else ""}{body}</div>'


def rows_table(rows) -> str:
  return "<table>" + "".join(f'<tr><td class="k">{escape(k)}</td><td>{v}</td></tr>' for k, v in rows) + "</table>"


def page(title: str, active: str, body: str, msg: str = "", error: bool = False, refresh: int = 0) -> str:
  view = _view()
  links = "".join(f'<a href="{escape(B(href))}"{" class=on" if B(href) == active else ""}>{escape(name)}</a>' for href, name in view["tabs"])
  meta = f'<meta http-equiv="refresh" content="{refresh}">' if refresh else ""
  note = f'<div class="msg{" err" if error else ""}">{escape(msg)}</div>' if msg else ""
  return ('<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">' +
          f'{meta}<title>{escape(title)}</title><style>{view['style']}</style></head><body>' +
          f'<div class="top">{links}<a class="full" href="/">Full PitStop</a></div>{note}<div class="wrap">{body}</div></body></html>')


def html_response(text: str) -> web.Response:
  return web.Response(text=text, content_type="text/html", headers={"Cache-Control": "no-store"})


def back_to(path: str, msg: str = "", error: bool = False, anchor: str = "", **query) -> web.HTTPSeeOther:
  q = {k: v for k, v in query.items() if v}
  if msg:
    q["msg"] = msg
    if error:
      q["err"] = "1"
  return web.HTTPSeeOther(path + (f"?{urllib.parse.urlencode(q)}" if q else "") + (f"#{anchor}" if anchor else ""))


def post_button(action: str, label: str, fields: dict, cls: str = "", disabled: bool = False) -> str:
  hidden = "".join(f'<input type="hidden" name="{escape(k)}" value="{escape(str(v))}">' for k, v in fields.items())
  attrs = (f' class="{cls}"' if cls else "") + (" disabled" if disabled else "")
  return f'<form method="post" action="{action}">{hidden}<button{attrs}>{escape(label)}</button></form>'


def place_button(place: dict, label: str | None = None) -> str:
  fields = {"name": place.get("name") or "", "address": place.get("address") or "",
            "latitude": place.get("latitude"), "longitude": place.get("longitude")}
  return post_button(B("/nav/go"), label or place.get("name") or "?", fields, "sel")


def fmt_age(ts) -> str:
  try:
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(float(ts)))
  except (TypeError, ValueError, OverflowError):
    return "-"


def _num(v):
  try:
    return float(v)
  except (TypeError, ValueError):
    return None


def _digits(step: float) -> int:
  text = f"{step:g}"
  return len(text.split(".")[1]) if "." in text else 0


# ---- drive view ----

def _flags(bits: int) -> dict:
  return {name: bool(bits & (1 << i)) for i, name in enumerate(FLAGS)}


def _park_row(values) -> str:
  cells = []
  for cm in values or []:
    if cm >= PARK_OFF_CM:
      cells.append('<td class="p0">off</td>')
    elif cm >= PARK_CLEAR_CM:
      cells.append('<td class="p1">clear</td>')
    else:
      cls = "p3" if cm < 40 else ("p2" if cm < 100 else "p1")
      cells.append(f'<td class="{cls}">{cm}</td>')
  return f'<table class="park"><tr>{"".join(cells)}</tr></table>'


def render_drive(live: dict | None, metric: bool, engaged: bool, destination: dict | None) -> str:
  dest = card("Destination", f'<b>{escape(destination["name"])}</b>') if destination else ""
  if not live or not live.get("onroad"):
    return card("", '<div class="speed mute">P</div><p class="dim">Parked. The drive view fills in once the car is on.</p>') + dest
  unit = "km/h" if metric else "mph"
  s = live.get("sample") or {}
  f = _flags(int(live.get("flags") or 0))
  limit = live.get("speedLimit") or {}
  out = []
  alert = live.get("alert")
  if alert:
    out.append(f'<div class="alert {escape(alert.get("status") or "")}">{escape(alert.get("text1") or "")}' +
               f'<div class="small">{escape(alert.get("text2") or "")}</div></div>')

  state = live.get("state") or "-"
  if f["override"] or state == "overriding":
    state_pill = pill("warn", "Override")
  elif engaged or f["engaged"]:
    state_pill = pill("ok", "Engaged")
  elif state in ("preEnabled", "softDisabling"):
    state_pill = pill("warn", state)
  else:
    state_pill = pill("", "Off")
  badges = [state_pill,
            pill("ok" if f["lat"] else "", "Steering"), pill("ok" if f["long"] else "", "Cruise"),
            pill("acc" if f["mads"] else "", f'MADS {live.get("madsState") or "-"}')]
  badges += [pill("warn", "Gas")] if f["gas"] else []
  badges += [pill("bad", "Brake")] if f["brake"] else []
  badges += [pill("", "Standstill")] if f["standstill"] else []
  badges += [pill("acc", "Set speed following")] if f["follow"] else []

  set_speed = speed(s.get("vSet"), metric) if live.get("cruiseEnabled") else "off"
  sign = f'<div class="sign{" none" if limit.get("final") is None else ""}">{speed(limit.get("final"), metric)}</div>'
  out.append(card("", f'<div class="blk"><span class="speed">{speed(s.get("v"), metric)}</span> <span class="unit">{unit}</span></div>' +
                      f'<div class="blk"><div class="gauge"><b>{set_speed}</b><span>set</span></div></div>' +
                      f'<div class="blk">{sign}<div class="small dim">{escape(str(limit.get("source") or ""))}</div></div>' +
                      '<div class="badges">' + "".join(badges) + '</div>'))

  blinkers = (f'<span class="blink{" on" if f["blinkerL"] else ""}">&#9664;</span>' +
              f'<span class="bsm{" on" if f["bsmL"] else ""}">BSM L</span> ' +
              f'<span class="bsm{" on" if f["bsmR"] else ""}">BSM R</span>' +
              f'<span class="blink{" on" if f["blinkerR"] else ""}">&#9654;</span>')
  out.append(card("", f'<div class="blk">{blinkers}</div><div class="blk">Gear <b>{escape(str(live.get("gear") or "-"))}</b></div>'))

  def pair(a, b, digits=1):
    return f'{fmt_num(a, digits)} <span class="dim">/ {fmt_num(b, digits)}</span>'
  out.append(card("Steering", rows_table([
    ("Angle / wanted", pair(s.get("steer"), s.get("steerDes")) + " deg"),
    ("Driver torque", f'{fmt_num(s.get("torque"), 2)} Nm'),
    ("Lateral accel / wanted", pair(s.get("latAcc"), s.get("latAccDes"), 2) + " m/s&sup2;"),
  ])))
  follow = live.get("follow") or {}
  out.append(card("Speed control", rows_table([
    ("Accel / target", pair(s.get("a"), s.get("aTarget"), 2) + " m/s&sup2;"),
    ("Target speed", f'{speed(s.get("vTarget"), metric)} {unit}'),
    ("Limit car / map", f'{speed(limit.get("car"), metric)} / {speed(limit.get("map"), metric)} {unit}'),
    ("Set speed follow", escape(str(follow.get("state") or "-"))),
  ])))
  lead = live.get("lead") or {}
  if lead.get("present"):
    closing = -(lead.get("vRel") or 0)
    out.append(card("Lead car", rows_table([
      ("Distance", f'{fmt_num(lead.get("dRel"))} m'), ("Speed", f'{speed(lead.get("vLead"), metric)} {unit}'),
      ("Closing", f'{speed(closing, metric)} {unit}'), ("Seen by", "radar" if lead.get("radar") else "camera")])))
  else:
    out.append(card("Lead car", '<span class="dim">none</span>'))
  park = live.get("park")
  if park:
    out.append(card("Parking sensors (cm)", '<div class="small dim">Front</div>' + _park_row(park.get("front")) +
                    '<div class="small dim">Rear</div>' + _park_row(park.get("rear"))))
  return "".join(out) + dest


# ---- models ----

# one selected model per slot: small runs on the comma's own GPU, large on the external GPU (as in static/js/models.js)
MODEL_SLOTS = {"qcom": ("Small model", "small models", "Runs on the comma's own GPU."),
               "chestnut": ("Large model", "large models", "Runs on the external GPU. The small model takes over when it isn't there.")}


def model_driver(active: dict, parked: bool) -> str:
  """Which model drives, the same rules as modelDriver() on the full models page."""
  slots = active.get("slots") or {}
  small, large = slots.get("qcom"), slots.get("chestnut")

  def name(b):
    return f'<b>{escape(str(b.get("displayName") or b.get("internalName") or "?"))}</b>'
  verb = "will drive" if parked else "is driving"
  small_name = name(small) if small else "The built-in small model"
  if not active.get("chestnutPresent"):
    return f"{small_name} {verb}: no external GPU is connected." + (f" {name(large)} takes over once it is." if large else "")
  if not large:
    return f"The built-in small model {verb}: the external GPU is connected, but no large model is selected."
  if not parked and active.get("chestnutAvailable") is False:
    return f"{small_name} is driving: the external GPU isn't ready ({escape(str(active.get('chestnutHardwareLabel') or 'unknown state'))})."
  return f"{name(large)} {verb} on the external GPU. {small_name} takes over if the GPU fails."


# ---- settings ----

class SettingsView:
  """The schema, the values and the rules for one settings page or one change."""

  def __init__(self, schema: dict, caps: dict, values: dict, status: dict, favorites: list):
    self.schema, self.caps, self.values, self.status = schema, caps, values, status
    self.metric = str(values.get("IsMetric")).lower() in ("1", "true")
    self.items: dict[str, dict] = {}
    self.section_rules: dict[str, list] = {}  # key -> the enablement of the section holding it
    self.titles: dict[str, str] = {}
    self.option_labels: dict[str, dict] = {}
    for panel in schema.get("panels") or []:
      for section in panel.get("sections") or []:
        rules = section.get("enablement") or []
        for item in _flat(section.get("items")) + [i for sp in section.get("sub_panels") or [] for i in _flat(sp.get("items"))]:
          self._index(item, rules)
    for vs in (schema.get("vehicle_settings") or {}).values():
      for item in _flat(vs.get("items") if isinstance(vs, dict) else vs):
        self._index(item, [])
    self.favorites = [k for k in favorites if k in self.items]
    self.explain = Explainer(schema, self.titles, self.option_labels, caps, values, status)

  def _index(self, item: dict, section_rules: list) -> None:
    key = item.get("key")
    if not key or key in self.items:
      return
    self.items[key] = item
    self.section_rules[key] = section_rules
    self.titles[key] = item.get("title") or key
    if item.get("options"):
      self.option_labels[key] = {str(o["value"]): o["label"] for o in item["options"]}

  def holds(self, rules) -> bool:
    return evaluate_rules(rules, self.caps, self.values, self.status)

  def brand_settings(self):
    brand = str(self.caps.get("brand") or "").lower()
    for name, vs in (self.schema.get("vehicle_settings") or {}).items():
      if not brand or name.lower() == brand:
        return vs.get("items") if isinstance(vs, dict) else vs
    return None

  def panels(self) -> list[tuple[str, str]]:
    out = [("quick", "Quick")]
    out += [(p["id"], p.get("label") or p["id"]) for p in self.schema.get("panels") or [] if self.holds(p.get("visibility"))]
    if self.brand_settings():
      out.append(("vehicle", "Vehicle"))
    return out

  def block_reason(self, key: str) -> str:
    """Why this setting can't be changed now, or "" when it can."""
    item = self.items[key]
    if item.get("blocked") or item.get("requires_attestation"):
      return "Can only be changed on the device itself"
    if not self.holds(self.section_rules.get(key)):
      return self.explain.rules(self.section_rules.get(key)) or "Not supported in this vehicle configuration"
    if not self.holds(item.get("enablement")):
      return self.explain.rules(item.get("enablement")) or "Not available now"
    return ""

  def title(self, item: dict) -> str:
    t = item.get("title") or item.get("key") or ""
    suffix = item.get("title_param_suffix")
    if suffix:
      extra = (suffix.get("values") or {}).get(str(self.values.get(suffix.get("param"))))
      if extra:
        t += " " + extra
    return t

  def render_item(self, item: dict, panel_id: str, depth: int = 0) -> str:
    key = item.get("key")
    if not key or not self.holds(item.get("visibility")):
      return ""
    current = self.values.get(key)
    reason = self.block_reason(key)
    badges = []
    if key in SETTING_WARNINGS:
      badges.append(pill("warn", "Warning"))
    if item.get("needs_onroad_cycle"):
      badges.append(pill("acc", "Needs restart"))
    parked_only = has_offroad_only(item.get("enablement"))
    if parked_only:
      badges.append(pill("", "Parked only"))
    if reason and not (reason == OFFROAD_REASON and parked_only):
      badges.append(pill("warn" if "Disengage" in reason else "", reason))
    desc = plain(item.get("description") or "")
    info = f'<b>{escape(self.title(item))}</b> {"".join(badges)}' + (f'<div class="desc">{escape(desc)}</div>' if desc else "")
    control = self.control(item, current, panel_id, disabled=bool(reason))
    cls = "set indent" if depth else "set"
    if (item.get("widget") or "toggle") == "toggle":
      html = f'<div class="{cls}" id="{escape(key)}"><div class="tog">{control}</div>{info}</div>'
    else:
      html = f'<div class="{cls}" id="{escape(key)}">{info}<div class="ctl">{control}</div></div>'
    if item.get("sub_items") and str(current).lower() in ("1", "true"):
      html += "".join(self.render_item(sub, panel_id, depth + 1) for sub in item["sub_items"])
    return html

  def control(self, item: dict, current, panel_id: str, disabled: bool) -> str:
    key, widget = item["key"], item.get("widget") or "toggle"
    fields = {"key": key, "p": panel_id}
    if widget == "toggle":
      on = str(current).lower() in ("1", "true")
      return post_button(B("/set"), "ON" if on else "OFF", {**fields, "value": "0" if on else "1"}, "on" if on else "off", disabled)
    options = item.get("options") or []
    if options:
      out = []
      for o in options:
        n = _num(o["value"])
        selected = str(o["value"]) == str(current) or (n is not None and n == _num(current))
        allowed = widget == "option" or self.holds(o.get("enablement"))
        out.append(post_button(B("/set"), str(o["label"]), {**fields, "value": o["value"]}, "sel" if selected else "", disabled or not allowed))
      return "".join(out)
    unit = unit_label(key, item, self.metric, self.values)
    unit_html = f' <span class="unit">{escape(unit)}</span>' if unit else ""
    if is_number(item):
      lo, hi, step = shown_range(key, item, self.metric)
      value = _num(shown_value(key, current, self.metric))
      value = lo if value is None else value
      digits = _digits(step)

      def show(v):
        return f"{v:.{digits}f}" if digits else str(int(round(v)))
      return ('<span class="step">' +
              post_button(B("/set"), "-", {**fields, "value": show(max(lo, value - step))}, "", disabled or value <= lo) +
              f'<span class="val">{show(value)}{unit_html}</span>' +
              post_button(B("/set"), "+", {**fields, "value": show(min(hi, value + step))}, "", disabled or value >= hi) + "</span>")
    shown = shown_value(key, current, self.metric) if current is not None else "-"
    return f'<span class="val">{escape(str(shown))}{unit_html}</span>'

  def render_panel(self, panel_id: str) -> str:
    if panel_id == "quick":
      keys = list(LITE_KEYS) + [k for k in self.favorites if k not in LITE_KEYS]
      rows = "".join(self.render_item(self.items[k], "quick") for k in keys if k in self.items)
      return card("Quick settings", rows +
                  '<p class="dim small">Settings starred in the full PitStop show up here too.</p>')
    if panel_id == "vehicle":
      return card("Vehicle", "".join(self.render_item(i, "vehicle") for i in self.brand_settings() or []))
    panel = next((p for p in self.schema.get("panels") or [] if p["id"] == panel_id), None)
    if panel is None or not self.holds(panel.get("visibility")):
      return card("", '<span class="dim">No such settings page.</span>')
    out = []
    for section in panel.get("sections") or []:
      if not self.holds(section.get("visibility")):
        continue
      rows = "".join(self.render_item(i, panel_id) for i in section.get("items") or [])
      for sub in section.get("sub_panels") or []:
        if not sub_panel_visible(sub, self.caps, self.values, self.status):
          continue
        sub_rows = "".join(self.render_item(i, panel_id) for i in sub.get("items") or [])
        if sub_rows:
          rows += f'<h3>{escape(sub.get("title") or sub.get("label") or "")}</h3>' + sub_rows
      if rows:
        out.append(card(section.get("title") or panel.get("label") or "", rows))
    return "".join(out) or card("", '<span class="dim">Nothing to set here on this car.</span>')


def _flat(items) -> list:
  out = []
  for item in items or []:
    out.append(item)
    out += _flat(item.get("sub_items"))
  return out


def is_number(item: dict) -> bool:
  return (item.get("widget") in ("option", "calibrate") and not item.get("options") and
          (item.get("min") is not None or item.get("max") is not None))


class ServerViewsMixin(PitStopBase):

  # -- shared --

  @staticmethod
  def _lite_msg(request) -> tuple[str, bool]:
    return (request.query.get("msg") or "")[:300], request.query.get("err") == "1"

  def _lite_destination(self) -> dict | None:
    try:
      return self._nav_current_destination()
    except Exception:
      return None

  def _lite_favorites(self) -> list:
    try:
      with open(os.path.join(PITSTOP_DATA_DIR, "settings_favs.json")) as f:
        favs = json.load(f)
      return [str(k) for k in favs] if isinstance(favs, list) else []
    except (OSError, ValueError):
      return []

  def _lite_capabilities(self) -> dict:
    from openpilot.sunnypilot.sunnylink.capabilities import generate_capabilities
    try:
      return generate_capabilities(self.params)
    except Exception:
      logger.exception("[LITE] capabilities failed")
      return {}

  def _lite_settings_view(self) -> SettingsView:
    schema = pitstop_schema()
    keys = set(SettingsView(schema, {}, {}, {}, []).items)
    keys.update(sp["trigger_key"] for p in schema.get("panels") or [] for sec in p.get("sections") or []
                for sp in sec.get("sub_panels") or [] if sp.get("trigger_key"))
    keys.update(("SpeedLimitOffsetType", "IsMetric"))
    values = {}
    for key in keys:
      if key == QUICKBOOT_KEY:
        values[key] = "1" if os.path.exists(PREBUILT_PATH) else "0"
        continue
      try:
        values[key] = self._setting_value(key)
      except Exception:
        continue
    status = {"is_offroad": self.params.get_bool("IsOffroad"), "engaged": self._is_engaged}
    return SettingsView(schema, self._lite_capabilities(), values, status, self._lite_favorites())

  # -- drive, status --

  async def handle_lite_drive(self, request):
    msg, err = self._lite_msg(request)
    body = render_drive(self._cockpit_live, self.params.get_bool("IsMetric"), self._is_engaged, self._lite_destination())
    return html_response(page(page_title(), B(""), body, msg, err, refresh=DRIVE_REFRESH_S))

  async def handle_lite_status(self, request):
    msg, err = self._lite_msg(request)
    try:
      health = json.loads((await asyncio.get_running_loop().run_in_executor(None, self._health_response)).body)
    except Exception:
      logger.exception("[LITE] health failed")
      health = {}
    system = health.get("system") or {}
    agnos_ok = system.get("agnos_current") == system.get("agnos_expected")
    rows = [
      ("State", pill("ok", "Driving") if system.get("started") else pill("", "Parked")),
      ("Engaged", pill("ok", "Yes") if self._is_engaged else pill("", "No")),
      ("AGNOS", escape(str(system.get("agnos_current") or "-")) +
       ("" if agnos_ok else " " + pill("warn", "expected " + str(system.get("agnos_expected") or "-")))),
      ("Boot slot", escape(str(system.get("boot_slot") or "-"))),
    ]
    car = health.get("car") or {}
    if car.get("fingerprint"):
      rows.append(("Car", escape(str(car["fingerprint"]))))
    for i, ps in enumerate(health.get("pandas") or []):
      faults = ps.get("faults") or []
      rows.append((f"Panda {i}" if i else "Panda", escape(str(ps.get("type") or "-")) + " " +
                   ("".join(pill("warn", x) for x in faults) if faults else pill("ok", "no faults")) +
                   f' <span class="dim">blocked {escape(str(ps.get("safety_tx_blocked", "-")))}, ' +
                   f'{float(ps.get("voltage_v") or 0):.1f} V</span>'))
    try:
      models = json.loads((await self.handle_models_active(request)).body)
      rows.append(("Driving model", escape(str(models.get("displayName") or models.get("internalName") or "-"))))
    except Exception:
      pass
    try:
      st = os.statvfs("/data" if os.path.isdir("/data") else "/")
      free = st.f_frsize * st.f_bavail / 1e9
      rows.append(("Disk free", f'<span class="{"warn" if free < 5 else ""}">{free:.1f} GB</span>'))
    except OSError:
      pass
    exited = system.get("exited_processes") or []
    rows.append(("Processes", "".join(pill("bad", f'{x["name"]} ({x["exit_code"]})') for x in exited) if exited else pill("ok", "all running")))
    try:
      from openpilot.common.git import get_commit
      rows.append(("Commit", escape((get_commit() or "-")[:10])))
    except Exception:
      pass
    problems = health.get("problems") or []
    plist = "".join(f'<tr><td>{pill("bad" if p.get("severity") == "error" else "warn", p.get("severity") or "note")} ' +
                    f'{escape(str(p.get("text") or p))}</td></tr>' for p in problems) or f'<tr><td>{pill("ok", "No problems")}</td></tr>'
    body = card("Problems", f"<table>{plist}</table>") + card("Device", rows_table(rows))
    return html_response(page(page_title("status"), B("/status"), body, msg, err, refresh=STATUS_REFRESH_S))

  # -- settings --

  async def handle_lite_settings(self, request):
    msg, err = self._lite_msg(request)
    view = await asyncio.get_running_loop().run_in_executor(None, self._lite_settings_view)
    panels = view.panels()
    current = request.query.get("p") or "quick"
    if current not in dict(panels):
      current = "quick"
    nav = "".join(f'<a class="sub{" on" if pid == current else ""}" href="{B("/settings")}?p={escape(pid)}">{escape(label)}</a>'
                  for pid, label in panels)
    lock = "" if view.status["is_offroad"] else card("", '<span class="warn">Driving: settings marked Parked only are locked.</span>')
    body = f'<div class="card">{nav}</div>{lock}{view.render_panel(current)}'
    return html_response(page(page_title("settings"), B("/settings"), body, msg, err))

  async def handle_lite_set(self, request):
    form = await request.post()
    key = str(form.get("key") or "")
    value = str(form.get("value") or "")
    panel = str(form.get("p") or "quick")[:40]
    view = await asyncio.get_running_loop().run_in_executor(None, self._lite_settings_view)
    item = view.items.get(key)

    def fail(text):
      return back_to(B("/settings"), text, error=True, anchor=key, p=panel)
    if item is None or not view.holds(item.get("visibility")):
      raise fail("That setting can't be changed here")
    title = item.get("title") or key
    reason = view.block_reason(key)
    if reason:
      raise fail(f"{title}: {reason}")
    try:
      self._check_setting_write(key)
    except web.HTTPConflict as e:
      raise fail(e.text or f"{title}: blocked") from None
    widget = item.get("widget") or "toggle"
    if widget == "toggle":
      if value not in ("0", "1"):
        raise fail(f"{title}: bad value")
      if value == "1" and key in SETTING_WARNINGS and form.get("confirm") != "1":
        body = card(f"Turn on {title}?", f'<p class="warn">{escape(SETTING_WARNINGS[key])}</p>' +
                    post_button(B("/set"), "Turn it on", {"key": key, "value": "1", "p": panel, "confirm": "1"}, "danger") +
                    f' <a class="sub" href="{B("/settings")}?p={escape(panel)}#{escape(key)}">Cancel</a>')
        return html_response(page(page_title("confirm"), B("/settings"), body))
    elif item.get("options"):
      option = next((o for o in item["options"] if str(o["value"]) == value), None)
      if option is None or (widget != "option" and not view.holds(option.get("enablement"))):
        raise fail(f"{title}: bad value")
    elif is_number(item):
      lo, hi, _ = shown_range(key, item, view.metric)
      try:
        shown = min(hi, max(lo, float(value)))
      except ValueError:
        raise fail(f"{title}: bad value") from None
      value = kept_value(key, int(shown) if shown == int(shown) else shown, view.metric)
    else:
      raise fail(f"{title}: can't be changed here")
    try:
      self._apply_setting_side_effects(key, value == "1")
      self._smart_put(key, value)
    except web.HTTPException as e:
      raise fail(e.text or f"{title}: not saved") from None
    except (ValueError, TypeError) as e:
      raise fail(f"{title}: {e}") from None
    logger.info(f"[LITE] {key} = {value}")
    raise back_to(B("/settings"), f"{title}: saved", anchor=key, p=panel)

  # -- navigation --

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
      out.append(card("Destination", f'<div style="font-size:30px;font-weight:bold">{escape(dest["name"])}</div>' +
                      f'<div class="dim">{escape(dest.get("address") or "")}</div>' + post_button(B("/nav/clear"), "Clear", {}, "danger")))
    out.append(card("Where to", f'<form method="get" action="{B("/nav")}">' +
                    f'<input type="text" name="q" value="{escape(query)}" placeholder="Street, place or lat, lon">' +
                    '<button class="sel">Search</button></form>'))
    if query:
      results, note = await self._lite_search(query, online)
      rows = "".join(f'<tr><td><b>{escape(r.get("name") or "")}</b><div class="desc">{escape(r.get("address") or "")}</div></td>' +
                     f'<td class="c">{place_button(r, "Go")}</td></tr>' for r in results[:MAX_PLACES])
      more = "" if online else f'<p><a href="{B("/nav")}?{urllib.parse.urlencode({"q": query, "online": "1"})}">Search online</a></p>'
      out.append(card("Results", (f'<p class="dim">{escape(note)}</p>' if note else "") +
                      (f"<table>{rows}</table>" if rows else '<p class="dim">Nothing found</p>') + more))
    try:
      places = self._nav_load_places()
    except Exception:
      places = {}
    quick = [place_button(places[s], s.capitalize()) for s in ("home", "work") if places.get(s)]
    if quick:
      out.append(card("Places", "".join(quick)))
    for title, key in (("Favorites", "favorites"), ("Recent", "recents")):
      lst = (places.get(key) or [])[:MAX_PLACES]
      if lst:
        out.append(card(title, "<table>" + "".join(
          f'<tr><td><b>{escape(p.get("name") or "")}</b><div class="desc">{escape(p.get("address") or "")}</div></td>' +
          f'<td class="c">{place_button(p, "Go")}</td></tr>' for p in lst) + "</table>"))
    return html_response(page(page_title("navigate"), B("/nav"), "".join(out), msg, err))

  async def handle_lite_nav_go(self, request):
    form = await request.post()
    try:
      place = clean_place({k: form.get(k) for k in ("name", "address", "latitude", "longitude")})
    except web.HTTPBadRequest as e:
      raise back_to(B("/nav"), e.text or "Bad destination", error=True) from None
    place = self._nav_apply_destination(place, source="pitstop")
    if hasattr(self, "tesla_send_after_destination"):
      self.tesla_send_after_destination(place, "pitstop")
    raise back_to(B("/nav"), f'Navigating to {place["name"]}')

  async def handle_lite_nav_clear(self, request):
    self._nav_clear_destination("lite")
    raise back_to(B("/nav"), "Destination cleared")

  # -- models --

  async def handle_lite_models(self, request):
    msg, err = self._lite_msg(request)
    show_all = request.query.get("all") == "1"
    offroad = self.params.get_bool("IsOffroad")
    try:
      active = json.loads((await self.handle_models_active(request)).body)
    except Exception:
      active = {}
    slots = active.get("slots") or {}
    slot = request.query.get("slot")
    if slot not in MODEL_SLOTS:
      slot = active.get("activeSource") if active.get("activeSource") in MODEL_SLOTS else "qcom"
    label, plural, runs = MODEL_SLOTS[slot]

    out = []
    rows = [("Driving", model_driver(active, offroad))]
    if active.get("chestnutHardwareLabel"):
      rows.append(("External GPU", escape(str(active["chestnutHardwareLabel"]))))
    model_state = getattr(self, "_model_state", None)
    downloading = (model_state.to_dict().get("selectedBundle") if model_state is not None else None) or {}
    if str(downloading.get("status") or "") not in ("", "notDownloading", "downloaded"):
      rows.append(("Download", f'{escape(str(downloading.get("displayName") or ""))} {pill("acc", str(downloading.get("status")))}'))
    out.append(card("Driving model", rows_table(rows) +
                    ("" if offroad else '<p class="warn small">Models can only be changed while parked.</p>')))

    tabs = "".join(f'<a class="sub{" on" if s == slot else ""}" href="{B("/models")}?slot={s}">{MODEL_SLOTS[s][0]}s</a>' for s in MODEL_SLOTS)
    out.append(f'<div class="card">{tabs}<p class="dim small">{escape(runs)}</p></div>')

    chosen = slots.get(slot)
    if chosen:
      current = f'<b>{escape(str(chosen.get("displayName") or chosen.get("internalName") or "-"))}</b>'
    else:
      current = '<span class="dim">' + ("None" if slot == "chestnut" else "The built-in small model") + "</span>"
    reset = ("Use no large model" if slot == "chestnut" else "Use the built-in small model")
    reset_btn = "" if not chosen else post_button(B("/models/default"), reset, {"source": slot}, "", not offroad)
    out.append(card(f"Selected {label.lower()}", current + "<br>" + reset_btn))

    try:
      bundles, _ = await self._source_bundles_async(slot)
    except Exception as e:
      bundles = []
      out.append(card("", f'<span class="bad">The {escape(plural)} list is not available: {escape(str(e))}</span>'))
    favs = [r for r in (self.params.get("ModelManager_Favs") or "").split(";") if r]
    chosen_ref = (chosen or {}).get("ref")
    model_rows = []
    for b in bundles:
      picked = bool(chosen_ref) and b.ref == chosen_ref
      if not (show_all or picked or b.ref in favs):
        continue
      tags = (pill("ok", "selected") if picked else "") + (pill("acc", "favorite") if b.ref in favs else "")
      btn = "" if picked else post_button(B("/models/select"), "Use", {"index": b.index, "source": slot}, "sel", not offroad)
      model_rows.append(f'<tr><td><b>{escape(b.displayName)}</b> {tags}</td><td class="c">{btn}</td></tr>')
    if not model_rows:
      model_rows.append(f'<tr><td class="dim">No favorite {escape(plural)} yet</td></tr>')
    switch = (f'<a class="sub" href="{B("/models")}?slot={slot}">Favorites only</a>' if show_all else
              f'<a class="sub" href="{B("/models")}?slot={slot}&amp;all=1">All {len(bundles)} {escape(plural)}</a>')
    title = f"All {plural}" if show_all else f"Favorite {plural}"
    out.append(card(title, f'<table>{"".join(model_rows)}</table>' + switch))
    return html_response(page(page_title("models"), B("/models"), "".join(out), msg, err))

  async def handle_lite_models_select(self, request):
    form = await request.post()
    if not self.params.get_bool("IsOffroad"):
      raise back_to(B("/models"), "Models can only be changed while parked", error=True)
    try:
      index = int(str(form.get("index")))
      bundles, source = await self._source_bundles_async(self._source_from(str(form.get("source") or "")))
    except (ValueError, web.HTTPException):
      raise back_to(B("/models"), "Bad model choice", error=True) from None
    bundle = next((b for b in bundles if b.index == index), None)
    if bundle is None or not bundle.ref:
      raise back_to(B("/models"), "That model is no longer in the list, try again", error=True)
    self.params.put("ModelManager_DownloadRef", bundle.ref)
    logger.info(f"[LITE] model {source} index {index} (ref={bundle.ref})")
    raise back_to(B("/models"), f"{bundle.displayName}: selected, it downloads and loads next", slot=source)

  async def handle_lite_models_default(self, request):
    from openpilot.pitstop.models import ACTIVE_BUNDLE_KEYS
    form = await request.post()
    if not self.params.get_bool("IsOffroad"):
      raise back_to(B("/models"), "Models can only be changed while parked", error=True)
    try:
      source = self._source_from(str(form.get("source") or ""))
    except web.HTTPException:
      raise back_to(B("/models"), "Bad model source", error=True) from None
    self.params.remove(ACTIVE_BUNDLE_KEYS[source])
    done = "No large model selected" if source == "chestnut" else "Back to the built-in small model"
    raise back_to(B("/models"), done, slot=source)

  # -- tools --

  def _lite_backups(self) -> list[dict]:
    backup_dir = os.path.join(PITSTOP_DATA_DIR, BACKUP_DIR_NAME)
    out = []
    if os.path.isdir(backup_dir):
      for name in sorted(os.listdir(backup_dir), reverse=True):
        path = os.path.join(backup_dir, name)
        if os.path.isfile(path):
          label = ""
          try:
            with open(path) as f:
              label = str(json.load(f).get("label") or "")
          except (OSError, ValueError, AttributeError):
            pass
          out.append({"name": name, "label": label, "mtime": os.path.getmtime(path)})
    return out

  async def handle_lite_tools(self, request):
    msg, err = self._lite_msg(request)
    offroad = self.params.get_bool("IsOffroad")
    confirm = request.query.get("confirm")
    out = []
    if confirm in ("reboot", "restart"):
      what = "Reboot the comma" if confirm == "reboot" else "Restart openpilot"
      out.append(card(f"{what}?", '<p class="warn">Only do this with the car parked.</p>' +
                      post_button(B(f"/tools/{confirm}"), what, {}, "danger") + f' <a class="sub" href="{B("/tools")}">Cancel</a>'))
    out.append(card("System", f'<a class="sub" href="{B("/tools")}?confirm=reboot">Reboot the comma</a>' +
                    (f'<a class="sub" href="{B("/tools")}?confirm=restart">Restart openpilot</a>' if offroad else "") +
                    post_button(B("/tools/restart-pitstop"), "Restart PitStop", {}) +
                    ("" if offroad else '<p class="dim small">Restarting openpilot needs the car parked.</p>')))
    try:
      osm = json.loads((await self.handle_osm_status(request)).body)
    except Exception:
      osm = {}
    if osm:
      where = " / ".join(str(x) for x in (osm.get("country_title") or osm.get("country"), osm.get("state_title") or osm.get("state")) if x)
      size = osm.get("size_bytes")
      if osm.get("downloading"):
        download = pill("acc", "in progress")
      elif osm.get("waiting_for_wifi"):
        download = pill("warn", "waiting for wifi")
      else:
        download = pill("ok", "idle")
      out.append(card("Offline maps", rows_table([
        ("Region", escape(where or "none")), ("Size", f"{size / 1e9:.2f} GB" if size else "-"),
        ("Checked", escape(fmt_age(osm.get("last_checked")))), ("Download", download)])))
    backups = await asyncio.get_running_loop().run_in_executor(None, self._lite_backups)
    brows = "".join(f'<tr><td><b>{escape(b["label"] or b["name"])}</b><div class="desc">{escape(fmt_age(b["mtime"]))}</div></td></tr>'
                    for b in backups[:10]) or '<tr><td class="dim">No backups yet</td></tr>'
    out.append(card("Settings backups", f"<table>{brows}</table>" + post_button(B("/tools/backup"), "Back up settings now", {}, "sel") +
                    '<p class="dim small">Restore and download are in the full PitStop.</p>'))
    return html_response(page(page_title("tools"), B("/tools"), "".join(out), msg, err))

  async def handle_lite_tool(self, request):
    action = request.get("view_arg") or request.match_info.get("action", "")
    if action == "reboot":
      await self.handle_system_reboot(request)
      raise back_to(B("/tools"), "Rebooting: PitStop is back in about a minute")
    if action == "restart":
      try:
        await self.handle_system_restart(request)
      except web.HTTPConflict as e:
        raise back_to(B("/tools"), e.text or "Can't restart now", error=True) from None
      raise back_to(B("/tools"), "openpilot is restarting")
    if action == "restart-pitstop":
      await self.handle_pitstop_restart(request)
      raise back_to(B("/tools"), "PitStop is restarting: reload in a few seconds")
    if action == "backup":
      res = json.loads((await self.handle_backup_create(request)).body)
      raise back_to(B("/tools"), f'Backup {res.get("name", "")} created')
    raise web.HTTPNotFound(text="Unknown tool")
