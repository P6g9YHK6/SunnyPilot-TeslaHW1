from types import SimpleNamespace

from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.lib.desire_helper import DesireHelper, LaneChangeState
from openpilot.sunnypilot.selfdrive.controls.lib.auto_lane_change import AutoLaneChangeMode

V_HIGHWAY = 30.0


def car(left=False, torque=0.0, pressed=False, v=V_HIGHWAY):
  return SimpleNamespace(vEgo=v, leftBlinker=left, rightBlinker=False, steeringPressed=pressed, steeringTorque=torque,
                         leftBlindspot=False, rightBlindspot=False, brakePressed=False)


class TestLaneChangeHeldBlinker(OpenpilotTestCase):
  """Nudgeless lane change: a blinker that was already on when steering came on waits for a nudge."""

  def setup_method(self):
    Params().put("AutoLaneChangeTimer", int(AutoLaneChangeMode.NUDGELESS))
    self.DH = DesireHelper()

  def _run(self, frames, cs, lat=True):
    """The lane change states seen (the model's lane change probability stays 0, so a start falls back after a while)."""
    seen = set()
    for _ in range(frames):
      self.DH.update(cs, lat, 0.0)
      seen.add(self.DH.lane_change_state)
    return seen

  def test_blinker_while_steering_changes_lane_on_its_own(self):
    self._run(5, car())
    self.assertIn(LaneChangeState.laneChangeStarting, self._run(40, car(left=True)))

  def test_blinker_held_through_a_steering_pause_waits_for_a_nudge(self):
    self._run(5, car())
    self._run(20, car(left=True), lat=False)  # the driver steers with the blinker on, openpilot's steering is paused
    self.assertEqual({LaneChangeState.preLaneChange}, self._run(60, car(left=True)))  # steering back: armed, not moving

  def test_nudge_after_a_steering_pause_still_changes_lane(self):
    self._run(20, car(left=True), lat=False)
    self._run(10, car(left=True))
    self.assertIn(LaneChangeState.laneChangeStarting, self._run(3, car(left=True, torque=1.0, pressed=True)))

  def test_next_blinker_is_nudgeless_again(self):
    self._run(20, car(left=True), lat=False)
    self._run(10, car(left=True))
    self._run(5, car())  # blinker off
    self.assertIn(LaneChangeState.laneChangeStarting, self._run(40, car(left=True)))
