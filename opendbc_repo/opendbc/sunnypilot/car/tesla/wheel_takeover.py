"""
Model S/X HW1 with Cooperative Steering: steering comes back by itself after the driver turned the wheel hard.

A hard turn (EPAS hands level 3) makes the EPAS drop out. Steering comes back as soon as the driver lets go, also in the
middle of a turn: with nobody holding the wheel the car would run wide. Holding a curve takes 1.5 to 3.5 Nm (drive of
2026-12-27), so the torque tells holding from letting go, and the wheel's position doesn't matter. It starts from the
wheel's own angle and eases towards the wanted one, and for the first 2 s a light push takes the wheel again. Not when it
turns the wheel towards the wanted angle: then the driver only helps (5 of 8 such pushes on the next drive), up to 2 Nm. Above
that the driver is turning faster than the car and would have to drag it along (drive 0000143e). A driver who
really holds on for 15 s wants to drive: steering ends. Swinging the wheel from one bend into the next isn't letting go (see
line_follow.py). Steering also comes back with the hands still on the wheel when they follow openpilot's line. Then none of
the above applies, it starts softly instead (see steer_handover.py).
After a push that took the wheel from a return, only really letting go is quick, the rest is soft too.
Pulling the cruise stalk asks for steering now: the quick return, also with hands on, and only a hard push away from the
wanted angle ends it. The same for the pull that turns steering on. A driver who pushes along with the car can still make the
EPAS drop out (5 of 9 lost pulls on drive 00001431), then the pull stays valid and steering is back as soon as the EPAS is.

The car controller and MADS both run this with the same inputs, so they agree on who has the wheel. The panda has its own,
simpler limit. Called at 100 Hz.
"""

from opendbc.car import structs
from opendbc.sunnypilot.car.tesla.line_follow import FOLLOW_TIME, LineFollow, WheelSwing, on_the_line

QUIET_TORQUE = 1.0  # Nm
QUIET_FRAMES = 30  # 0.3 s, with 0.2 s the push changing sides in a bend often counted as letting go
FREE_TORQUE = 0.3  # Nm, nobody holds the wheel: a push that changes sides passes through here faster
FREE_FRAMES = 10  # 0.1 s
LIMIT_FRAMES = 1500  # 15 s from the hard turn (the panda allows 15.5 s)
RETURN_FRAMES = 200  # 2 s after a return
RETURN_PUSH_TORQUE = 1.5  # Nm, in which a light push is enough to take the wheel again
RETURN_PUSH_FRAMES = 10  # 0.1 s
RETURN_HELP_TORQUE = 2.0  # Nm, the same for a push towards the wanted angle
RETURN_LEAD = 7.0  # deg the command may be ahead of the wheel: 46 of 54 lasting returns stayed below, lost ones went up to 30
RETURN_MAX_RATE = 100.0  # deg/s, with the wheel far from the wanted angle the normal limits allow a 250 deg/s swing
PULL_FRAMES = 200  # 2 s, a stalk pull during a hard turn waits this long for the EPAS
# Relaxing isn't a push, nor are the 1.5 to 2.2 Nm of hands that the turning wheel takes along (drive 00001430)
PULL_PUSH_TORQUE = 2.5  # Nm more than the grip at the pull, takes the wheel back
PULL_PUSH_FRAMES = 20  # 0.2 s
PULL_ENABLE_FRAMES = 50  # 0.5 s, from the pull that turns steering on until it's on
HELPED_FRAMES = 20  # 0.2 s, the driver pushed along with the car just before the EPAS dropped out
SETTLED_FRAMES = 500  # 5 s without a takeover
HELP_ANGLE = 3.0  # deg between the wheel and the wanted angle, closer than this no push is a help


def steering_asked(CS: structs.CarState) -> bool:
  """The driver just pulled the cruise stalk with cruise on, or pressed its side button."""
  return any(be.pressed and be.type == structs.CarState.ButtonEvent.Type.lkas for be in CS.buttonEvents)


class WheelTakeover:
  IDLE, HELD, RETURNING = "idle", "held", "returning"

  def __init__(self):
    self.follow = LineFollow(100)
    self.swing = WheelSwing(100)
    self.pulls = 0  # returns the driver asked for with the stalk
    self.reset()

  def reset(self) -> None:
    self.follow.reset()
    self.swing.reset()
    self.follow.time = FOLLOW_TIME
    self.pushed = False  # the driver recently took the wheel from a return
    self.settled_frames = 0
    self.soft = False  # the last return was with hands on, following the line
    self.state = self.IDLE
    self.over = False  # the driver kept the wheel: no steering until it's turned on again
    self.held_frames = 0
    self.quiet_frames = 0
    self.free_frames = 0
    self.push_frames = 0
    self.return_frames = 0
    self.helping = False  # after a return, the driver pushes towards the wanted angle
    self.pull_wait = 0  # frames a stalk pull is still valid
    self.pulled = False  # this return was asked for with the stalk
    self.helped_wait = 0  # frames since the driver last pushed towards the wanted angle, counted down

  @property
  def held(self) -> bool:
    return self.state == self.HELD

  def _hold(self) -> None:
    if self.state == self.RETURNING or self.soft:
      self.pushed = True
      self.follow.failed()
    self.settled_frames = 0
    self.state = self.HELD
    self.soft = self.pulled = False
    self.follow.reset()
    self.held_frames = 0
    self.quiet_frames = 0
    self.free_frames = 0

  def update(self, enabled: bool, lat_active: bool, hard_turn: bool, torque: float, angle: float, wanted_angle: float,
             stalk_pull: bool = False) -> None:
    self.helping = False
    if not enabled:
      pull_wait = PULL_ENABLE_FRAMES if stalk_pull else min(max(self.pull_wait - 1, 0), PULL_ENABLE_FRAMES)
      self.reset()
      self.pull_wait = pull_wait
      return
    if self.over:
      return

    swinging = self.swing.update(torque, angle, wanted_angle)
    self.settled_frames += 1
    if self.settled_frames == SETTLED_FRAMES and self.state != self.HELD:
      self.pushed = False
      self.follow.time = FOLLOW_TIME

    self.pull_wait = PULL_FRAMES if stalk_pull else max(self.pull_wait - 1, 0)

    if self.pull_wait > 0 and lat_active and not hard_turn:
      self.pull_wait = 0
      self.state = self.RETURNING
      self.return_frames = self.push_frames = 0
      self.soft = self.pushed = False
      self.follow.time = FOLLOW_TIME
      self.pulled = True
      self.helped_wait = 0
      self.follow.grip = torque
      self.pulls += 1

    elif hard_turn and self.state != self.HELD:
      helped = self.pulled and self.helped_wait > 0
      self._hold()
      if helped:
        self.pull_wait = PULL_FRAMES

    elif self.state == self.HELD:
      self.held_frames += 1
      self.settled_frames = 0
      can_steer = lat_active and not hard_turn  # not lat_active: the EPAS is still out
      self.quiet_frames = self.quiet_frames + 1 if can_steer and not swinging and abs(torque) < QUIET_TORQUE else 0
      self.free_frames = self.free_frames + 1 if can_steer and not swinging and abs(torque) < FREE_TORQUE else 0
      free, quiet = self.free_frames >= FREE_FRAMES, self.quiet_frames >= QUIET_FRAMES
      following = self.follow.update(can_steer, torque, angle, wanted_angle)
      # a light hand on the line is still a hand
      if not free and (following or (quiet and (self.pushed or on_the_line(angle, wanted_angle)))):
        self.state = self.IDLE
        self.soft = True
      elif free or quiet:
        self.state = self.RETURNING
        self.pulled = False
        self.return_frames = 0
        self.push_frames = 0
      elif self.held_frames >= LIMIT_FRAMES:
        self.over = True

    elif self.state == self.RETURNING:
      self.return_frames += 1
      gap = wanted_angle - angle
      self.helping = abs(gap) >= HELP_ANGLE and gap * torque > 0
      self.helped_wait = HELPED_FRAMES if self.helping and abs(torque) >= RETURN_PUSH_TORQUE else max(self.helped_wait - 1, 0)
      if self.pulled:
        pushing, frames = abs(self.follow.push(torque)) >= PULL_PUSH_TORQUE and not self.helping, PULL_PUSH_FRAMES
      else:
        pushing, frames = abs(torque) >= (RETURN_HELP_TORQUE if self.helping else RETURN_PUSH_TORQUE), RETURN_PUSH_FRAMES
      self.push_frames = self.push_frames + 1 if pushing else 0
      if self.push_frames >= frames:
        self._hold()
      elif self.return_frames >= RETURN_FRAMES:
        self.state = self.IDLE
        self.pulled = False
