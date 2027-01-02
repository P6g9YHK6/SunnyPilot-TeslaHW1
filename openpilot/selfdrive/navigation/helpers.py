import time
from typing import NamedTuple

FRESH_SECONDS = 2


class Position(NamedTuple):
  latitude: float
  longitude: float
  bearing: float | None  # degrees, None when unknown
  log_mono_time: int
  source: str


def latest_gps_source(sm) -> str | None:
  """The service with the freshest usable GPS fix, or None."""
  now = time.monotonic()
  sources = [s for s in ('gpsLocation', 'gpsLocationExternal')
             if sm.valid[s] and sm[s].hasFix and 0 <= now - sm.recv_time[s] < FRESH_SECONDS]
  return max(sources, key=lambda s: sm.logMonoTime[s]) if sources else None


def latest_position(sm) -> Position | None:
  """The device's GPS fix, else the car's own GPS (some cars report one on CAN) when the SubMaster has carStateSP."""
  source = latest_gps_source(sm)
  if source is not None:
    gps = sm[source]
    return Position(gps.latitude, gps.longitude, gps.bearingDeg, sm.logMonoTime[source], source)

  if 'carStateSP' in sm.valid and sm.valid['carStateSP'] and 0 <= time.monotonic() - sm.recv_time['carStateSP'] < FRESH_SECONDS:
    car = sm['carStateSP']
    if car.carGpsValid:
      bearing = car.carGpsBearing if car.carGpsBearing >= 0 else None
      return Position(car.carGpsLatitude, car.carGpsLongitude, bearing, sm.logMonoTime['carStateSP'], 'carStateSP')
  return None
