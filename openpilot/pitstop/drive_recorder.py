"""
Records the current drive for the Cockpit page: a few numbers per sample, kept as float32 columns.

Sampled by the diagnostics loop (5 Hz). Memory is bounded: when the buffer is full, every other sample is dropped and
recording continues at half the rate, so the whole drive is always kept, just coarser for long drives.
A new drive (offroad to onroad) starts a fresh recording.
"""
import bisect
import math
import threading
import time
from array import array

CAPACITY = 36000  # samples: 2 h at 5 Hz before the first halving, about 3.5 MB for all channels

# order matters only for the API, which sends the names along
CHANNELS = (
  "t",          # s since the drive started
  "v",          # m/s
  "a",          # m/s^2
  "vSet",       # m/s, the car's cruise set speed, 0 when cruise is off
  "vLimit",     # m/s, the resolved speed limit with offset, NaN when unknown
  "vTarget",    # m/s, the planner's target speed
  "aTarget",    # m/s^2, the planner's target acceleration
  "steer",      # deg, steering wheel angle
  "steerDes",   # deg, the angle sunnypilot asks for
  "torque",     # driver torque on the wheel (car units)
  "latAcc",     # m/s^2, lateral acceleration from the path curvature
  "latAccDes",  # m/s^2, the lateral acceleration sunnypilot asks for
  "leadD",      # m, NaN when there is no lead
  "leadV",      # m/s, NaN when there is no lead
  "flags",      # bit field, see FLAGS
)

FLAGS = ("engaged", "lat", "long", "mads", "gas", "brake", "override", "blinkerL", "blinkerR", "bsmL", "bsmR",
         "standstill", "follow")


def flag_bits(**values: bool) -> int:
  return sum(1 << i for i, name in enumerate(FLAGS) if values.get(name))


def _round(x: float) -> float | None:
  return None if math.isnan(x) or math.isinf(x) else round(x, 3)


class DriveRecorder:
  def __init__(self, capacity: int = CAPACITY):
    self.capacity = capacity
    self._lock = threading.Lock()
    self.drive_id = 0
    self._reset(time.time())

  def _reset(self, wall: float) -> None:
    self.cols = {c: array("f") for c in CHANNELS}
    self.started_wall = wall
    self.stride = 1          # record one sample in `stride`
    self._skip = 0
    self.distance = 0.       # m
    self.engaged_time = 0.   # s
    self.disengagements = 0
    self.max_speed = 0.
    self.max_lat_acc = 0.
    self._last_t: float | None = None
    self._last_engaged = False

  def new_drive(self, wall: float | None = None) -> None:
    with self._lock:
      self.drive_id += 1
      self._reset(time.time() if wall is None else wall)

  def add(self, t: float, sample: dict[str, float]) -> None:
    """t: seconds since the drive started (monotonic). Stats use every sample, storage only every `stride`-th."""
    with self._lock:
      v = sample.get("v", math.nan)
      flags = int(sample.get("flags", 0))
      engaged = bool(flags & 1)
      if self._last_t is not None:
        dt = min(max(t - self._last_t, 0.), 1.)  # a stalled loop shouldn't add a jump
        if not math.isnan(v):
          self.distance += v * dt
        if engaged:
          self.engaged_time += dt
      if self._last_engaged and not engaged:
        self.disengagements += 1
      self._last_t, self._last_engaged = t, engaged
      if not math.isnan(v):
        self.max_speed = max(self.max_speed, v)
      lat = sample.get("latAcc", math.nan)
      if not math.isnan(lat):
        self.max_lat_acc = max(self.max_lat_acc, abs(lat))

      self._skip += 1
      if self._skip < self.stride:
        return
      self._skip = 0
      if len(self.cols["t"]) >= self.capacity:
        for c in CHANNELS:
          self.cols[c] = self.cols[c][::2]
        self.stride *= 2
      for c in CHANNELS:
        self.cols[c].append(t if c == "t" else float(sample.get(c, math.nan)))

  def stats(self) -> dict:
    with self._lock:
      return self._stats()

  def _stats(self) -> dict:
    duration = self._last_t or 0.
    return {
      "duration": round(duration, 1), "distance": round(self.distance, 1),
      "engagedTime": round(self.engaged_time, 1), "disengagements": self.disengagements,
      "maxSpeed": round(self.max_speed, 2), "maxLatAcc": round(self.max_lat_acc, 2),
      "avgSpeed": round(self.distance / duration, 2) if duration > 0 else 0.,
    }

  def query(self, drive_id: int | None, since: float | None, max_points: int) -> dict:
    """Samples after `since` (s) of the same drive, or the whole drive thinned to about `max_points` when the
    client has nothing yet, is on another drive, or asks for more than max_points (it fell behind)."""
    with self._lock:
      ts = self.cols["t"]
      n = len(ts)
      full = drive_id != self.drive_id or since is None
      start = 0 if full else bisect.bisect_right(ts, since)
      if not full and n - start > max_points:
        full, start = True, 0
      step = max(1, math.ceil((n - start) / max_points)) if full else 1
      idx = range(start, n, step)
      data = {c: [_round(self.cols[c][i]) for i in idx] for c in CHANNELS}
      if full and n and (n - 1) % step:  # always end on the newest sample
        for c in CHANNELS:
          data[c].append(_round(self.cols[c][n - 1]))
      return {
        "driveId": self.drive_id, "startedWall": self.started_wall, "full": full, "stride": self.stride,
        "channels": list(CHANNELS), "flags": list(FLAGS), "data": data, "stats": self._stats(),
      }
