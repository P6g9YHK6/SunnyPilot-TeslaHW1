"""
Model S/X HW1 with Cooperative Steering: the driver holds the wheel but follows openpilot's line, so openpilot can take over.

Following means the wheel stays within 20% of the wanted angle (2 deg at least, for straight roads) for a second. The hands
still pull on the wheel then, 1.5 to 3.5 Nm in a curve, which must not count as a new push once openpilot steers. So the pull
at that moment is remembered as the grip, and only what the driver adds to it counts. The grip shrinks as the hands relax.

Going from one bend into the next, the driver's push changes sides and passes through zero, often for 0.3 to 1.3 s. That isn't
letting go: 57 of 127 quick starts on drives 00001431 to 00001433 were lost within 1.5 s, half of them with the wheel turning
at more than 10 deg/s. So while the wheel still turns towards the wanted angle, quiet hands don't count, for 0.8 s at most
(slow swings on drive 0000143e took 0.7 to 0.9 s). A wheel that turns away from the wanted angle is either really let go in a
bend, or the driver is ahead of openpilot, which then pulled back into the last bend: all 5 such starts on drives 00001432 to
0000143e were lost at once, the push came back within 0.25 s. So that counts after 0.3 s.
"""

from collections import deque

FOLLOW_MARGIN = 0.2  # share of the wanted angle
FOLLOW_MIN_ANGLE = 2.0  # deg
FOLLOW_TIME = 1.0  # s
FOLLOW_TIME_MAX = 4.0  # s, doubles up to this each time the driver ends the attempt
SWING_RATE = 10.0  # deg/s, the wheel turns
SWING_WINDOW = 0.1  # s
SWING_TORQUE = 1.0  # Nm, quiet hands
SWING_TIME_MAX = 0.8  # s of quiet hands, after that the driver did let go
SWING_AWAY_TIME = 0.2  # s, the same with the wheel turning away from the wanted angle, plus 0.1 s to see free hands


def on_the_line(angle: float, wanted_angle: float) -> bool:
  return abs(wanted_angle - angle) <= max(FOLLOW_MIN_ANGLE, FOLLOW_MARGIN * abs(wanted_angle))


class WheelSwing:
  """The driver takes the wheel through the middle, from one bend into the next."""
  def __init__(self, rate: int):
    self.angles = deque(maxlen=round(SWING_WINDOW * rate) + 1)
    self.max_frames = round(SWING_TIME_MAX * rate)
    self.away_frames = round(SWING_AWAY_TIME * rate)
    self.reset()

  def reset(self) -> None:
    self.angles.clear()
    self.quiet_frames = 0

  def update(self, torque: float, angle: float, wanted_angle: float) -> bool:
    self.angles.append(angle)
    self.quiet_frames = self.quiet_frames + 1 if abs(torque) < SWING_TORQUE else 0
    moved = angle - self.angles[0]
    away = moved * (wanted_angle - angle) < 0 and not on_the_line(angle, wanted_angle)
    return abs(moved) > SWING_RATE * SWING_WINDOW and self.quiet_frames <= (self.away_frames if away else self.max_frames)


class LineFollow:
  def __init__(self, rate: int):
    self.rate = rate
    self.time = FOLLOW_TIME
    self.reset()

  def reset(self) -> None:
    self.frames = 0
    self.grip = 0.0

  def failed(self) -> None:
    """The driver ended the attempt: wait longer before the next one, or the two keep trading the wheel."""
    self.time = min(2 * self.time, FOLLOW_TIME_MAX)

  def push(self, torque: float) -> float:
    """What the driver adds to the grip."""
    if self.grip > 0.0:
      self.grip = min(self.grip, max(torque, 0.0))
    else:
      self.grip = max(self.grip, min(torque, 0.0))
    return torque - self.grip

  def update(self, can_steer: bool, torque: float, angle: float, wanted_angle: float) -> bool:
    """Called while the driver has the wheel. Returns whether openpilot can take over."""
    self.grip = 0.0
    self.frames = self.frames + 1 if can_steer and on_the_line(angle, wanted_angle) else 0
    if self.frames < round(self.time * self.rate):
      return False
    self.frames = 0
    self.grip = torque
    return True
