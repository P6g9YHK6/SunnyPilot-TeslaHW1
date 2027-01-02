"""What the car is, what openpilot can do with it, and whether everything on the driving side is ready.

Kept free of cereal and aiohttp so it can be tested with plain dicts: the diagnostics loop turns the
live messages into a snapshot, CarParams comes in already decoded.
"""
import importlib
import re
from typing import Any
from enum import IntFlag

# processes that matter for driving; anything else being down is the dashboard's business
DRIVE_PROCESSES = ("pandad", "card", "controlsd", "selfdrived", "plannerd", "radard", "modeld", "dmonitoringd",
                   "dmonitoringmodeld", "locationd", "paramsd", "calibrationd", "torqued", "camerad", "sensord")

EVENT_KINDS = ("immediateDisable", "softDisable", "noEntry", "permanent", "userDisable", "warning",
               "preEnable", "enable", "overrideLateral", "overrideLongitudinal")
ACRONYMS = {"mads", "can", "acc", "eps", "ecu", "esp", "fsd", "sng", "aeb", "lkas", "icbm", "nnlc", "pcm", "obd", "vin", "gps", "bsm"}
BLOCKING_KINDS = {"immediateDisable", "softDisable", "noEntry", "permanent"}


def humanize(name: str) -> str:
  """steerTempUnavailable or SET_SPEED_FOLLOW -> 'Steer temp unavailable', 'Set speed follow'."""
  if not name:
    return ""
  words = name.lower().split("_") if "_" in name or name.isupper() else re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name).split()
  words = [w.lower() for w in words]
  words = [w.upper() if w in ACRONYMS or re.fullmatch(r"hw\d", w) else w for w in words if w]
  text = " ".join(words)
  return text[:1].upper() + text[1:]


def _flag_names(value: int, members: dict[str, int]) -> list[str]:
  return [name for name, bit in members.items() if bit and bit & (bit - 1) == 0 and value & bit]


def _flag_members(module_name: str, suffix: str, safety: bool = False) -> dict[str, int]:
  """Single-bit members of every class in the module whose name ends with suffix (IntFlag or a plain class of ints)."""
  try:
    module = importlib.import_module(module_name)
  except Exception:
    return {}
  members: dict[str, int] = {}
  for cls_name, cls in vars(module).items():
    if not isinstance(cls, type) or not cls_name.endswith(suffix) or ("Safety" in cls_name) != safety:
      continue
    if issubclass(cls, IntFlag):
      members.update({m.name: int(m.value) for m in cls if m.name})
    else:
      members.update({k: v for k, v in vars(cls).items() if not k.startswith("_") and isinstance(v, int) and not isinstance(v, bool)})
  return members


def decode_flags(brand: str, flags: int, sp_flags: int, sp_safety: int, safety: int = 0) -> dict[str, list[str]]:
  """The brand's own car flags and sunnypilot's flags as names, so any make gets them without special code."""
  if not brand:
    return {"car": [], "sunnypilot": [], "safety": []}
  car = _flag_names(flags, _flag_members(f"opendbc.car.{brand}.values", "Flags"))
  sp = _flag_names(sp_flags, _flag_members(f"opendbc.sunnypilot.car.{brand}.values", "FlagsSP"))
  safety_names = _flag_names(safety, _flag_members(f"opendbc.car.{brand}.values", "Flags", safety=True))
  safety_names += _flag_names(sp_safety, _flag_members(f"opendbc.sunnypilot.car.{brand}.values", "SafetyFlagsSP", safety=True))
  return {"car": [humanize(n) for n in car], "sunnypilot": [humanize(n) for n in sp], "safety": [humanize(n) for n in dict.fromkeys(safety_names)]}


def car_names(car_list: dict, platform: str) -> list[str]:
  return sorted(name for name, data in car_list.items() if data.get("platform") == platform)


def fw_text(raw: bytes) -> str:
  """Firmware versions are mostly printable ASCII padded with zeros; show the rest as hex."""
  stripped = raw.rstrip(b"\x00 ")
  if stripped and all(32 <= b < 127 for b in stripped):
    return stripped.decode()
  return raw.hex()


def car_profile(cp: dict | None, cp_sp: dict | None, car_list: dict, bundle: dict | None) -> dict:
  """cp and cp_sp are CarParams and CarParamsSP turned into dicts (see diagnostics.py)."""
  if not cp:
    return {"known": False, "manual": bundle is not None, "bundle": bundle}
  platform = cp.get("carFingerprint") or ""
  brand = cp.get("brand") or ""
  sp = cp_sp or {}
  names = car_names(car_list, platform)
  mock = platform in ("", "MOCK")
  return {
    "known": not mock,
    "manual": bundle is not None,
    "bundle": bundle,
    "platform": platform,
    "brand": brand,
    "names": names,
    "make": (car_list.get(names[0], {}).get("make") if names else None) or humanize(brand),
    "source": cp.get("fingerprintSource"),
    "fuzzy": bool(cp.get("fuzzyFingerprint")),
    "vin": cp.get("carVin") if cp.get("carVin") not in (None, "", "VIN_UNKNOWN", "0" * 17) else None,
    "dashcamOnly": bool(cp.get("dashcamOnly")),
    "steering": {
      "type": cp.get("steerControlType"),
      "minSpeed": cp.get("minSteerSpeed"),
      "atStandstill": bool(cp.get("steerAtStandstill")),
      "maxLatAccel": cp.get("maxLateralAccel"),
      "actuatorDelay": cp.get("steerActuatorDelay"),
      # angle-controlled cars do not use the lateral tuning
      "lateralTuning": cp.get("lateralTuning") if cp.get("steerControlType") != "angle" else None,
      "nnlc": sp.get("nnlcModel") if sp.get("nnlcModel") not in (None, "", "MOCK") else None,
    },
    "longitudinal": {
      "openpilot": bool(cp.get("openpilotLongitudinalControl")),
      "alphaAvailable": bool(cp.get("alphaLongitudinalAvailable")),
      "pcmCruise": bool(cp.get("pcmCruise")),
      "pcmCruiseSpeed": bool(sp.get("pcmCruiseSpeed")),
      "minEnableSpeed": cp.get("minEnableSpeed"),
      "autoResumeSng": bool(cp.get("autoResumeSng")),
      "radarUnavailable": bool(cp.get("radarUnavailable")),
      "icbmAvailable": bool(sp.get("intelligentCruiseButtonManagementAvailable")),
    },
    "safety": {
      "models": cp.get("safetyModels") or [],
      "param": cp.get("safetyParam"),
      "spParam": sp.get("safetyParam"),
    },
    "body": {
      "mass": cp.get("mass"),
      "wheelbase": cp.get("wheelbase"),
      "steerRatio": cp.get("steerRatio"),
      "centerToFront": cp.get("centerToFront"),
      "transmission": cp.get("transmissionType"),
      "network": cp.get("networkLocation"),
    },
    "flags": decode_flags(brand, int(cp.get("flags") or 0), int(sp.get("flags") or 0), int(sp.get("safetyParam") or 0),
                          int(cp.get("safetyParam") or 0)),
    "ecus": cp.get("carFw") or [],
  }


def _check(label: str, status: str, value: str = "", hint: str = "") -> dict:
  return {"label": label, "status": status, "value": value, "hint": hint}


def _speed_fmt(metric: bool):
  def fmt(ms) -> str:
    if not isinstance(ms, (int, float)):
      return "-"
    return f"{ms * 3.6:.0f} km/h" if metric else f"{ms * 2.237:.0f} mph"
  return fmt


def drive_checks(profile: dict, snap: dict) -> dict:
  """Groups of checks for the driving side. snap is the diagnostics loop's view of the moment:

  onroad, car (carState pieces, None when not received), selfdrive, events, pandas, processes,
  services, calibration, params (liveParameters), dms.
  """
  onroad = bool(snap.get("onroad"))
  _kmh = _speed_fmt(snap.get("isMetric", True))
  cs = snap.get("car") if onroad else None
  sd = snap.get("selfdrive") if onroad else None
  pandas = [p for p in snap.get("pandas") or [] if p.get("type") != "unknown"]
  idle = "idle"
  waiting = "shown while the car is on"

  # Car link
  link = []
  if pandas:
    p = pandas[0]
    harness = p.get("harness") or "unknown"
    link.append(_check("Panda", "ok" if harness != "notConnected" else "bad", f"{p.get('type')} · harness {harness}",
                       "" if harness != "notConnected" else "The harness is not detected: check the connector at the camera."))
    ign = any(x.get("ignition_line") or x.get("ignition_can") for x in pandas)
    link.append(_check("Ignition", "ok" if ign else idle, "on" if ign else "off",
                       "" if ign else "openpilot starts when the panda sees the ignition."))
  else:
    link.append(_check("Panda", "bad", "not connected", "No panda reports in: the device cannot talk to the car."))
  if cs is not None:
    can_ok = cs.get("canValid") and not cs.get("canTimeout")
    link.append(_check("CAN messages", "ok" if can_ok else "bad",
                       "valid" if can_ok else ("timeout" if cs.get("canTimeout") else "invalid"),
                       "" if can_ok else "Messages the car code needs are missing or late: wiring, harness or wrong car."))
    errs = cs.get("canErrorCounter") or 0
    link.append(_check("CAN errors", "ok" if errs == 0 else "warn", str(errs), "" if errs == 0 else "Counted since the drive started."))
  else:
    link.append(_check("CAN messages", idle, waiting))
  if onroad and pandas:
    expected = profile.get("safety", {}).get("models") or []
    actual = [p.get("safety_model") for p in pandas]
    match = not expected or all(a == e for a, e in zip(actual, expected, strict=False))
    link.append(_check("Panda safety", "ok" if match else "bad", ", ".join(a or "-" for a in actual),
                       "" if match else f"Expected {', '.join(expected)}: the panda did not take the car's safety mode."))
    rx_bad = any(p.get("safety_rx_checks_invalid") for p in pandas)
    link.append(_check("Safety RX checks", "bad" if rx_bad else "ok", "failing" if rx_bad else "passing",
                       "The panda misses messages it checks (counter, checksum or rate)." if rx_bad else ""))
    blocked = sum(p.get("safety_tx_blocked") or 0 for p in pandas)
    link.append(_check("Blocked sends", "ok" if blocked == 0 else "warn", str(blocked),
                       "" if blocked == 0 else "The panda refused messages openpilot tried to send."))
  faults = sorted({f for p in pandas for f in p.get("faults") or []})
  if faults:
    link.append(_check("Panda faults", "warn", ", ".join(faults)))

  # Steering
  steer = []
  st = profile.get("steering") or {}
  if cs is not None:
    perm, temp = cs.get("steerFaultPermanent"), cs.get("steerFaultTemporary")
    steer.append(_check("Steering system", "bad" if perm else ("warn" if temp else "ok"),
                        "fault" if perm else ("temporarily unavailable" if temp else "ok"),
                        "The car reports a steering fault: openpilot cannot steer." if perm else
                        ("Usually clears by itself (hard turn, driver torque, low speed)." if temp else "")))
    min_speed = st.get("minSpeed") or 0
    v = cs.get("vEgo") or 0
    if min_speed > 0.5:
      steer.append(_check("Steer speed", "ok" if v >= min_speed else "warn", f"{_kmh(v)} (min {_kmh(min_speed)})",
                          "" if v >= min_speed else "This car only steers above its minimum speed."))
    if cs.get("invalidLkasSetting"):
      steer.append(_check("Car lane keep setting", "bad", "conflicts", "Turn the car's own lane keeping setting off."))
  else:
    steer.append(_check("Steering system", idle, waiting))
  cal = snap.get("calibration") or {}
  if cal:
    status = cal.get("status")
    steer.append(_check("Camera calibration", "ok" if status == "calibrated" else ("bad" if status == "invalid" else "warn"),
                        f"{status} {cal.get('percent', 0)}%" if status != "calibrated" else "calibrated",
                        {"uncalibrated": "Drive straight on a marked road for a few minutes.",
                         "recalibrating": "The mount moved: openpilot is calibrating again.",
                         "invalid": "The device is mounted at an angle openpilot does not accept: remount it."}.get(status, "")))
  lp = snap.get("params") or {}
  if onroad and lp.get("steerRatio"):
    sr, base = lp["steerRatio"], (profile.get("body") or {}).get("steerRatio")
    off = base and abs(sr - base) / base > 0.25
    steer.append(_check("Learned steer ratio", "warn" if off else "ok", f"{sr:.1f}" + (f" (car {base:.1f})" if base else ""),
                        "Far from the car's value: alignment, tyres or a wrong fingerprint." if off else ""))
    if lp.get("angleOffsetDeg") is not None:
      ao = lp["angleOffsetDeg"]
      steer.append(_check("Angle offset", "warn" if abs(ao) > 5 else "ok", f"{ao:+.1f}°",
                          "Large offset: check the wheel alignment." if abs(ao) > 5 else ""))

  # Speed control
  speed = []
  lg = profile.get("longitudinal") or {}
  if profile.get("known"):
    speed.append(_check("Who controls speed", "ok", "openpilot" if lg.get("openpilot") else "the car's cruise control",
                        "" if lg.get("openpilot") or not lg.get("alphaAvailable") else "openpilot longitudinal (alpha) can be turned on in settings."))
  if cs is not None:
    if cs.get("accFaulted"):
      speed.append(_check("Cruise control", "bad", "faulted", "The car reports a cruise control fault."))
    else:
      avail, on = cs.get("cruiseAvailable"), cs.get("cruiseEnabled")
      speed.append(_check("Cruise control", "ok" if avail else "warn", "engaged" if on else ("ready" if avail else "off"),
                          "" if avail else "Turn the car's cruise control on to engage."))
    if cs.get("espDisabled"):
      speed.append(_check("Stability control", "bad", "off", "ESP/traction control is off: openpilot will not engage."))
    min_en = lg.get("minEnableSpeed") or 0
    if min_en > 0.5:
      v = cs.get("vEgo") or 0
      speed.append(_check("Engage speed", "ok" if v >= min_en else "warn", f"{_kmh(v)} (min {_kmh(min_en)})"))
    pedals = [n for k, n in (("gasPressed", "gas"), ("brakePressed", "brake"), ("steeringPressed", "steering")) if cs.get(k)]
    if pedals:
      speed.append(_check("Driver input", "info", ", ".join(pedals)))
    if cs.get("parkingBrake"):
      speed.append(_check("Parking brake", "warn", "on"))
  else:
    speed.append(_check("Cruise control", idle, waiting))
  services = {s["name"]: s for s in snap.get("services") or []}
  if onroad and "radarState" in services and not lg.get("radarUnavailable"):
    r = services["radarState"]
    ok = r.get("valid") and r.get("alive")
    speed.append(_check("Radar", "ok" if ok else "bad", "ok" if ok else "no valid data", "" if ok else "Lead car distance is unavailable."))

  # Driver and cabin
  cabin = []
  if cs is not None:
    gear = cs.get("gear") or "unknown"
    cabin.append(_check("Gear", "ok" if gear in ("drive", "sport", "low", "eco", "manumatic") else "warn", gear))
    cabin.append(_check("Doors", "bad" if cs.get("doorOpen") else "ok", "open" if cs.get("doorOpen") else "closed"))
    cabin.append(_check("Seatbelt", "bad" if cs.get("seatbeltUnlatched") else "ok", "unlatched" if cs.get("seatbeltUnlatched") else "latched"))
  else:
    cabin.append(_check("Doors, seatbelt, gear", idle, waiting))
  dms = snap.get("dms") or {}
  if onroad and dms.get("wheelSide"):
    cabin.append(_check("Driver side", "ok", f"{dms['wheelSide']}-hand drive",
                        "Detected by driver monitoring from where the driver sits."))
    face = dms.get("faceDetected")
    cabin.append(_check("Driver camera", "ok" if face else "warn", "face seen" if face else "no face",
                        "" if face else "Driver monitoring cannot see a face: check the camera is not covered."))
    if dms.get("isDistracted"):
      cabin.append(_check("Attention", "warn", ", ".join(dms.get("distractedTypes") or []) or "distracted"))
    if dms.get("awarenessPercent") is not None:
      a = dms["awarenessPercent"]
      cabin.append(_check("Awareness", "ok" if a > 0.5 else "warn", f"{a * 100:.0f}%"))
  elif not onroad:
    cabin.append(_check("Driver monitoring", idle, waiting))

  # openpilot
  op = []
  if sd is not None:
    state = sd.get("state") or "unknown"
    op.append(_check("State", "ok" if sd.get("enabled") or sd.get("engageable") else "warn",
                     state + (" (can engage)" if sd.get("engageable") and not sd.get("enabled") else "")))
  else:
    op.append(_check("State", idle, "parked" if not onroad else "no data"))
  events = snap.get("events") or []
  blocking = [e for e in events if BLOCKING_KINDS & set(e.get("kinds") or [])]
  for e in blocking:
    kinds = set(e.get("kinds") or [])
    op.append(_check(humanize(e["name"]), "bad" if kinds & {"immediateDisable", "softDisable"} else "warn",
                     "stops engagement" if "noEntry" in kinds else humanize(next(k for k in EVENT_KINDS if k in kinds))))
  down = [p["name"] for p in snap.get("processes") or [] if p.get("name") in DRIVE_PROCESSES and p.get("should_run") and not p.get("running")]
  if onroad:
    op.append(_check("Driving processes", "bad" if down else "ok", ", ".join(down) + " down" if down else "all running"))
  if profile.get("dashcamOnly"):
    op.append(_check("Dashcam mode", "bad", "this car is not supported for driving", "openpilot only records on this platform."))

  groups: list[dict[str, Any]] = [
    {"id": "link", "title": "Car link", "checks": link},
    {"id": "steering", "title": "Steering", "checks": steer},
    {"id": "speed", "title": "Speed control", "checks": speed},
    {"id": "cabin", "title": "Driver and cabin", "checks": cabin},
    {"id": "openpilot", "title": "openpilot", "checks": op},
  ]
  counts = {k: sum(c["status"] == k for g in groups for c in g["checks"]) for k in ("ok", "warn", "bad", "idle", "info")}
  return {"onroad": onroad, "groups": groups, "counts": counts,
          "verdict": "blocked" if counts["bad"] else ("parked" if not onroad else ("attention" if counts["warn"] else "ready"))}
