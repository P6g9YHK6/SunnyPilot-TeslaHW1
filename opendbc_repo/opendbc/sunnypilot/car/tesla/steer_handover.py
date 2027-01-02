"""
Model S/X HW1: how openpilot takes the wheel and gives it back.

On the logs, the rough engages were the ones where the driver was still turning the wheel: the
command went for the model's angle at the full rate while the driver held the wheel (15 deg apart
on average under 8 m/s, up to 50). And a firm push was fought for about 3 s until the rack gave in
at hands level 3. So:
- steering only starts once the driver's hands are quiet, and then eases in over about a second;
- a push hands the wheel back at once (the command follows the wheel), and steering eases in
  again once the hands are quiet. A push is either hard and short or steady and longer: a hand
  resting on the wheel in a curve is light and brief, and is neither;
- when the driver holds the wheel but follows openpilot's line (see line_follow.py), steering starts softly instead. The
  EPAS only takes an angle, but it pulls harder the further the command is from the wheel, about 0.5 to 0.7 Nm per degree
  (drives of 2026-12-28). So the command may only lead the wheel by a few degrees, starting at zero. The lead grows slowly,
  resistance slows it down and then makes it yield, so the pull never jumps and a hand that resists a bit doesn't end the
  attempt. Only a hard push does. Letting go meanwhile is the quick way again. The same for a light hand on the line;
- after a push that took the wheel, only really letting go is quick, any other start is soft, so the two don't keep
  trading the wheel. That's forgotten after 5 s of steering.
Not steering here means the frame goes out inactive with the measured angle, as when disengaged.

Called once per steering frame (50 Hz).
"""

import numpy as np

from opendbc.sunnypilot.car.tesla.line_follow import FOLLOW_TIME, LineFollow, WheelSwing, on_the_line

DT = 0.02  # s
QUIET_TORQUE = 1.0  # Nm, below this the hands are quiet
QUIET_FRAMES = 10  # 0.2 s of quiet hands before steering starts
PUSH_TORQUE = 2.5  # Nm, a hard push (2.0 also caught hands resting in curves: 56 give-backs in 74 min of driving)
PUSH_FRAMES = 10  # held for 0.2 s
STEADY_TORQUE = 1.5  # Nm, a steady push (with only the hard push, the car fought steady pushes about 70% more often)
STEADY_FRAMES = 30  # held for 0.6 s
EASE_FRAMES = 50  # 1 s from a gentle start to the normal rate
TAKEOVER_EASE_FRAMES = 35  # 0.7 s after a hard turn (see wheel_takeover.py), with 1.5 s the wheel lagged and the driver had to help
EASE_START = 0.05  # share of the normal rate on the first frame

# soft start: how far the command may lead the wheel
LEAD_RATE = 2.0  # deg/s, about 1 to 1.4 Nm more each second
LEAD_YIELD_RATE = 8.0  # deg/s, at twice the resistance that stops it
LEAD_FULL = 10.0  # deg, then steering is back to normal
RESIST_LOW = 0.5  # Nm against the pull, up to here the lead grows at its full rate
RESIST_HIGH = 2.0  # Nm, here it stops growing, above it yields
RESIST_MIN_GAP = 0.5  # deg to the wanted angle, closer than this a push either way is resistance
FREE_TORQUE = 0.3  # Nm, nobody holds the wheel
FREE_FRAMES = 5  # 0.1 s
SETTLED_FRAMES = 250  # 5 s


class SteerHandover:
  OFF, WAITING, SOFT, EASING, STEERING = "off", "waiting", "soft", "easing", "steering"

  def __init__(self):
    self.state = self.OFF
    self.follow = LineFollow(50)
    self.swing = WheelSwing(50)
    self.quiet_frames = 0
    self.pushed = False  # the driver recently took the wheel from a start
    self.pulls = 0  # stalk pulls already answered
    self.free_frames = 0
    self.steering_frames = 0
    self.push_frames = 0
    self.steady_frames = 0
    self.ease_frame = 0
    self.ease_frames = EASE_FRAMES
    self.lead = None  # deg the command may be from the wheel, None when not limited

  def _start_soft(self, torque: float) -> None:
    self.state = self.SOFT
    self.follow.grip = torque
    self.lead = 0.0
    self.push_frames = self.steady_frames = 0

  def _pushed(self) -> None:
    self.state = self.WAITING
    self.follow.reset()
    self.follow.failed()
    self.pushed = True

  def _start_easing(self, ease_frames: int) -> None:
    self.state = self.EASING
    self.follow.grip = 0.0
    self.ease_frame = 0
    self.ease_frames = ease_frames
    self.push_frames = self.steady_frames = 0

  def _update_lead(self, torque: float, gap: float) -> None:
    resist = -torque * float(np.sign(gap)) if abs(gap) > RESIST_MIN_GAP else abs(torque)
    if resist <= RESIST_HIGH:
      rate = LEAD_RATE * min((RESIST_HIGH - resist) / (RESIST_HIGH - RESIST_LOW), 1.0)
    else:
      rate = -LEAD_YIELD_RATE * min((resist - RESIST_HIGH) / RESIST_HIGH, 1.0)
      self.lead = min(self.lead, abs(gap))  # yield from the pull there is now
    self.lead = max(self.lead + rate * DT, 0.0)

  def _rate_share(self) -> float:
    x = min(self.ease_frame / self.ease_frames, 1.0)
    return EASE_START + (1.0 - EASE_START) * x * x * (3.0 - 2.0 * x)  # smoothstep

  def update(self, lat_active: bool, torque: float, angle: float, wanted_angle: float, helping: bool = False,
             soft: bool = False, takeover_return: bool = False, takeover_pushed: bool = False,
             stalk_pulls: int = 0, pulled: bool = False) -> tuple[bool, float]:
    """Returns whether to steer this frame, and the share of the normal angle rate to allow. See also lead.
    Helping: only a hard push counts. Soft: the wheel takeover ended with hands on, following the line.
    Takeover return: it ended with the driver letting go. Takeover pushed: the driver ended a recent one.
    Stalk pulls: how many times the driver asked for steering with the stalk, a new one starts quickly with hands on.
    Pulled: it was just now, a steady push doesn't end it yet, nor does any push that helps."""
    added = abs(self.follow.push(torque))
    self.quiet_frames = self.quiet_frames + 1 if abs(torque) < QUIET_TORQUE else 0
    self.free_frames = self.free_frames + 1 if abs(torque) < FREE_TORQUE else 0
    self.push_frames = self.push_frames + 1 if added >= PUSH_TORQUE and not (helping and pulled) else 0
    self.steady_frames = self.steady_frames + 1 if added >= STEADY_TORQUE and not (helping or pulled) else 0
    hard_push = self.push_frames >= PUSH_FRAMES
    ease_frames = TAKEOVER_EASE_FRAMES if takeover_return else EASE_FRAMES

    if self.swing.update(torque, angle, wanted_angle) and self.state in (self.WAITING, self.SOFT):
      self.free_frames = self.quiet_frames = 0  # from one bend into the next, the driver didn't let go
    free, quiet = self.free_frames >= FREE_FRAMES, self.quiet_frames >= QUIET_FRAMES
    self.pushed |= takeover_pushed

    if not lat_active:
      self.state = self.OFF
      self.lead = None
      self.follow.reset()
      return False, 1.0

    pull = stalk_pulls != self.pulls
    self.pulls = stalk_pulls
    if pull and self.state not in (self.EASING, self.STEERING):  # pulling again must not start it over
      self.pushed = False
      self.follow.time = FOLLOW_TIME
      self.lead = None
      self._start_easing(TAKEOVER_EASE_FRAMES)
      self.follow.grip = torque  # the hands may stay on, only what they add is a push
    elif self.state == self.OFF:
      self.state = self.WAITING
      if soft:
        self._start_soft(torque)
      elif takeover_return:
        self._start_easing(ease_frames)  # the wheel takeover saw the driver let go
    elif self.state == self.SOFT and hard_push:
      self._pushed()
    elif self.state in (self.EASING, self.STEERING) and (hard_push or self.steady_frames >= STEADY_FRAMES):
      self._pushed()

    if self.state == self.WAITING:
      self.lead = None
      following = self.follow.update(True, torque, angle, wanted_angle)
      if not free and (following or (quiet and (self.pushed or on_the_line(angle, wanted_angle)))):
        self._start_soft(torque)
      elif free or quiet:
        self._start_easing(ease_frames)
      else:
        return False, 1.0

    if self.state == self.SOFT:
      self._update_lead(self.follow.push(torque), wanted_angle - angle)
      if free or (quiet and not self.pushed and not on_the_line(angle, wanted_angle)):
        self.lead = None
        self._start_easing(TAKEOVER_EASE_FRAMES)
      elif self.lead >= LEAD_FULL:
        self.lead = None
        self.state = self.STEERING

    if self.state == self.EASING:
      share = self._rate_share()
      self.ease_frame += 1
      if self.ease_frame > self.ease_frames:
        self.state = self.STEERING
      return True, share

    self.steering_frames = self.steering_frames + 1 if self.state == self.STEERING else 0
    if self.steering_frames >= SETTLED_FRAMES:
      self.follow.time = FOLLOW_TIME
      self.pushed = False
    return True, 1.0
