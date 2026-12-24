"""What the car says about itself, for the Vehicle page: temperatures, pedals and motor, brake, configuration,
parking sensors and blind spots, ride height and Auto Height, and the car's own GPS (carStateSP.body and friends).

card only runs while the car is on, so the last values of each group are kept with when they were seen, and saved
to disk now and then so they still show after a reboot. Free of cereal so it can be tested with plain objects.
"""
import json
import math
import os
import time
from typing import Any

from opendbc.sunnypilot.car.tesla.values import TeslaFlagsSP

# groups that stay meaningful once the car is off (shown as "last seen"), and the ones only worth showing live
KEPT_GROUPS = ("climate", "config", "gps", "rideHeight")
LIVE_GROUPS = ("drive", "parking")
LIVE_MAX_AGE_S = 3.
SAVE_PERIOD_S = 30.



def _num(v, digits: int = 2):
  if v is None:
    return None
  try:
    f = float(v)
  except (TypeError, ValueError):
    return None
  return None if math.isnan(f) or math.isinf(f) else round(f, digits)


def sample_from_messages(cssp, cs) -> dict[str, Any] | None:
  """carStateSP (and carState, may be None) as plain groups, None when this car sends no body readouts."""
  body = cssp.body
  if not body.valid:
    return None
  name = lambda x: str(x).split('.')[-1]  # noqa: E731
  climate = {"cabin": _num(body.cabinTemp, 1), "outside": _num(body.outsideTemp, 1)}
  drive = {
    "accelPedal": _num(body.accelPedal, 3), "motorTorque": _num(body.motorTorque, 1), "motorRpm": _num(body.motorRpm, 0),
    "brakeStroke": _num(body.brakeStroke, 1),
    "brakePressed": bool(cs.brakePressed) if cs is not None else None,
    "gear": name(cs.gearShifter) if cs is not None else None,
    "vEgo": _num(cs.vEgo, 2) if cs is not None else None,
  }
  config = {"valid": bool(body.configValid), "airSuspension": bool(body.airSuspension), "dualMotor": bool(body.dualMotor),
            "rightHandDrive": bool(body.rightHandDrive), "country": str(body.country)}
  parking = {"front": [int(x) for x in body.parkSensorsFront], "rear": [int(x) for x in body.parkSensorsRear],
             "blindLeft": bool(cs.leftBlindspot) if cs is not None else None,
             "blindRight": bool(cs.rightBlindspot) if cs is not None else None,
             "blinkerLeft": bool(cs.leftBlinker) if cs is not None else None,
             "blinkerRight": bool(cs.rightBlinker) if cs is not None else None}
  ride = {"screen": int(body.screenHeight), "autoEnabled": bool(body.autoHeightEnabled),
          "autoAsked": int(body.autoHeightAsked), "autoResult": str(body.autoHeightResult)}
  gps = {"valid": bool(cssp.carGpsValid), "lat": _num(cssp.carGpsLatitude, 6), "lon": _num(cssp.carGpsLongitude, 6),
         "bearing": _num(cssp.carGpsBearing, 1) if cssp.carGpsBearing >= 0 else None, "accuracy": _num(cssp.carGpsAccuracy, 1)}
  return {"climate": climate, "drive": drive, "config": config, "parking": parking, "rideHeight": ride, "gps": gps}


def _group_has_data(group: str, data: dict) -> bool:
  if group == "climate":
    return data.get("cabin") is not None or data.get("outside") is not None
  if group in ("config", "gps"):
    return bool(data.get("valid"))
  return True


class CarBodyCache:
  def __init__(self, path: str | None = None, clock=time.time):
    self.path = path
    self.clock = clock
    self.groups: dict[str, dict] = {}  # group -> {"data": ..., "seen": wall time}
    self.last_save = 0.
    self.dirty = False
    self._load()

  def _load(self) -> None:
    if not self.path:
      return
    try:
      with open(self.path) as f:
        saved = json.load(f)
      self.groups = {g: v for g, v in saved.get("groups", {}).items()
                     if g in KEPT_GROUPS and isinstance(v, dict) and isinstance(v.get("data"), dict)}
    except (OSError, ValueError, AttributeError):
      self.groups = {}

  def update(self, sample: dict | None) -> None:
    if sample is None:
      return
    now = self.clock()
    for group, data in sample.items():
      # keep the last real value of the slow groups: the temperatures and the configuration arrive a second after start
      if _group_has_data(group, data) or group not in self.groups:
        self.groups[group] = {"data": data, "seen": now}
    self.dirty = True

  def save(self, force: bool = False) -> None:
    now = self.clock()
    if not self.path or not self.dirty or (not force and now - self.last_save < SAVE_PERIOD_S):
      return
    self.last_save = now
    try:
      os.makedirs(os.path.dirname(self.path), exist_ok=True)
      tmp = self.path + ".tmp"
      with open(tmp, "w") as f:
        json.dump({"groups": {g: v for g, v in self.groups.items() if g in KEPT_GROUPS}}, f)
      os.replace(tmp, self.path)
      self.dirty = False
    except OSError:
      pass

  def snapshot(self, onroad: bool) -> dict[str, Any]:
    now = self.clock()
    out: dict[str, Any] = {"seen": bool(self.groups)}
    for group in KEPT_GROUPS + LIVE_GROUPS:
      entry = self.groups.get(group)
      if entry is None:
        out[group] = None
        continue
      age = max(0., now - entry["seen"])
      live = onroad and age <= LIVE_MAX_AGE_S
      if group in LIVE_GROUPS and not live:
        out[group] = None
        continue
      out[group] = {**entry["data"], "live": live, "ageS": round(age, 1)}
    return out


def auto_height_settings(params) -> dict[str, Any]:
  def get_int(key, default):
    try:
      v = params.get(key)
      return int(v) if v is not None else default
    except (TypeError, ValueError):
      return default
  return {"enabled": bool(params.get_bool("TeslaAutoHeight")), "park": get_int("TeslaAutoHeightPark", 1),
          "drive": get_int("TeslaAutoHeightDrive", 2)}


def body_supported(cp: dict | None, cp_sp: dict | None) -> dict[str, bool]:
  """Which cards make sense for the recognized car: the body readouts and Auto Height are Tesla HW1 only so far."""
  brand = (cp or {}).get("brand") or ""
  sp_flags = int((cp_sp or {}).get("flags") or 0)
  hw1 = brand == "tesla" and bool(sp_flags & TeslaFlagsSP.MADS_STALK)  # set on HW1 cars only
  return {"body": hw1, "autoHeight": hw1}
