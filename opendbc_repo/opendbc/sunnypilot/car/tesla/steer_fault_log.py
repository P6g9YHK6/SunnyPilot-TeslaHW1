"""
Writes the EPAS steering faults to the device log, so a drive can show when and why the rack refused to steer.

One line when a fault starts (EPAS status and error code, speed, wheel angle and torque), one more if it is still
there after STILL_ON_S, and one when it clears with how long it lasted. A different error code during a fault
counts as a new start. Nothing is written while the rack is fine.
"""
from opendbc.car.carlog import carlog

FINE = ("EAC_AVAILABLE", "EAC_ACTIVE")
STILL_ON_S = 5.0


class SteerFaultLog:
  def __init__(self):
    self.fault: tuple[str | None, str | None] | None = None  # (status, error code) of the fault going on
    self.since_nanos = 0
    self.still_on_written = False

  def update(self, now_nanos: int, status: str | None, code: str | None, v_ego: float, angle: float, torque: float) -> str | None:
    """Returns the line written, if any."""
    line = None
    if status in FINE:
      if self.fault is not None:
        line = f"steer fault cleared: {self.fault[0]} {self.fault[1]} after {(now_nanos - self.since_nanos) * 1e-9:.1f} s"
        self.fault = None
    elif (status, code) != self.fault:
      line = f"steer fault: {status} {code} at {v_ego:.1f} m/s, wheel {angle:.1f} deg, torque {torque:.2f} Nm"
      self.fault = (status, code)
      self.since_nanos = now_nanos
      self.still_on_written = False
    elif not self.still_on_written and (now_nanos - self.since_nanos) * 1e-9 >= STILL_ON_S:
      line = f"steer fault still on after {STILL_ON_S:.0f} s: {status} {code} at {v_ego:.1f} m/s"
      self.still_on_written = True

    if line is not None:
      carlog.warning(line)
    return line
