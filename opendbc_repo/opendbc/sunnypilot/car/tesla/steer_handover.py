"""
Model S/X HW1: how openpilot takes the wheel and gives it back.

On the logs, the rough engages were the ones where the driver was still turning the wheel: the
command went for the model's angle at the full rate while the driver held the wheel (15 deg apart
on average under 8 m/s, up to 50). And a firm push was fought for about 3 s until the rack gave in
at hands level 3. So:
- steering only starts once the driver's hands are quiet, and then eases in over about a second;
- a push hands the wheel back at once (the command follows the wheel), and steering eases in
  again once the hands are quiet. A push is either hard and short or steady and longer: a hand
  resting on the wheel in a curve is light and brief, and is neither.
Not steering here means the frame goes out inactive with the measured angle, as when disengaged.

Called once per steering frame (50 Hz).
"""

QUIET_TORQUE = 1.0  # Nm, below this the hands are quiet
QUIET_FRAMES = 15  # 0.3 s of quiet hands before steering starts
PUSH_TORQUE = 2.5  # Nm, a hard push (2.0 also caught hands resting in curves: 56 give-backs in 74 min of driving)
PUSH_FRAMES = 10  # held for 0.2 s
STEADY_TORQUE = 1.5  # Nm, a steady push (with only the hard push, the car fought steady pushes about 70% more often)
STEADY_FRAMES = 30  # held for 0.6 s
EASE_FRAMES = 50  # 1 s from a gentle start to the normal rate
EASE_START = 0.05  # share of the normal rate on the first frame


class SteerHandover:
  OFF, WAITING, EASING, STEERING = "off", "waiting", "easing", "steering"

  def __init__(self):
    self.state = self.OFF
    self.quiet_frames = 0
    self.push_frames = 0
    self.steady_frames = 0
    self.ease_frame = 0

  def _rate_share(self) -> float:
    x = min(self.ease_frame / EASE_FRAMES, 1.0)
    return EASE_START + (1.0 - EASE_START) * x * x * (3.0 - 2.0 * x)  # smoothstep

  def update(self, lat_active: bool, torque: float) -> tuple[bool, float]:
    """Returns whether to steer this frame, and the share of the normal angle rate to allow."""
    torque = abs(torque)
    self.quiet_frames = self.quiet_frames + 1 if torque < QUIET_TORQUE else 0
    self.push_frames = self.push_frames + 1 if torque >= PUSH_TORQUE else 0
    self.steady_frames = self.steady_frames + 1 if torque >= STEADY_TORQUE else 0
    pushed = self.push_frames >= PUSH_FRAMES or self.steady_frames >= STEADY_FRAMES

    if not lat_active:
      self.state = self.OFF
      return False, 1.0

    if self.state == self.OFF:
      self.state = self.WAITING
    elif self.state in (self.EASING, self.STEERING) and pushed:
      self.state = self.WAITING

    if self.state == self.WAITING:
      if self.quiet_frames < QUIET_FRAMES:
        return False, 1.0
      self.state = self.EASING
      self.ease_frame = 0

    if self.state == self.EASING:
      share = self._rate_share()
      self.ease_frame += 1
      if self.ease_frame > EASE_FRAMES:
        self.state = self.STEERING
      return True, share

    return True, 1.0
