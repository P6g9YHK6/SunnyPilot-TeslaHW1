import unittest
from types import SimpleNamespace

from openpilot.cereal import custom
from opendbc.car.structs import car
from openpilot.common.realtime import DT_CTRL
from openpilot.sunnypilot.selfdrive.car.set_speed_follow import STABLE_TIME, SetSpeedFollower
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.common import Mode

State = custom.IntelligentCruiseButtonManagement.IntelligentCruiseButtonManagementState
Send = custom.IntelligentCruiseButtonManagement.SendButtonState
ButtonType = car.CarState.ButtonEvent.Type


def cs(set_kph, enabled=True, gas=False, brake=False, buttons=()):
  return SimpleNamespace(cruiseState=SimpleNamespace(enabled=enabled, speed=set_kph / 3.6), gasPressed=gas, brakePressed=brake,
                         buttonEvents=[SimpleNamespace(type=b) for b in buttons])


def lp(limit_kph, valid=True):
  return SimpleNamespace(speedLimit=SimpleNamespace(resolver=SimpleNamespace(speedLimitValid=valid, speedLimitFinal=limit_kph / 3.6)))


class FakeParams:
  def __init__(self, mode):
    self.mode = mode

  def get(self, key, return_default=False):
    assert key == "SpeedLimitMode"
    return int(self.mode)


class TestSetSpeedFollower(unittest.TestCase):
  def setUp(self):
    self.f = SetSpeedFollower(True)
    self.f.read_params(FakeParams(Mode.assist))

  def step(self, set_kph, limit_kph, frames=int(STABLE_TIME / DT_CTRL) + 1, **kwargs):
    # by default long enough for the limit to count as stable
    valid = kwargs.pop("valid", True)
    for _ in range(frames):
      self.f.update(cs(set_kph, **kwargs), lp(limit_kph, valid), True)
    return self.f.cruise_button

  def test_flickering_limit_is_ignored(self):
    self.assertEqual(Send.none, self.step(80, 80))
    for limit in (60, 80, 60, 80):  # each held 1 s, like the junction in drive 00001317
      self.assertEqual(Send.none, self.step(80, limit, frames=int(1.0 / DT_CTRL)))
    self.assertEqual(Send.none, self.step(80, 60, frames=int((STABLE_TIME - 0.1) / DT_CTRL)))
    self.assertEqual(Send.decrease, self.step(80, 60, frames=int(0.2 / DT_CTRL)))  # held STABLE_TIME now

  def test_flicker_does_not_end_a_manual_override(self):
    self.step(80, 80)
    self.step(70, 80, frames=1, buttons=[ButtonType.decelCruise])
    self.assertEqual(Send.none, self.step(70, 60, frames=int(1.0 / DT_CTRL)))
    self.assertEqual(Send.none, self.step(70, 80))

  def test_follows_up_and_down(self):
    self.assertEqual(Send.increase, self.step(50, 80))
    self.assertAlmostEqual(80, self.f.v_target * 3.6)
    self.assertEqual(Send.decrease, self.step(80, 50))
    self.assertEqual(Send.none, self.step(50, 50))
    self.assertEqual(State.holding, self.f.state)

  def test_car_minimum_set_speed(self):
    self.assertEqual(Send.none, self.step(30, 10))  # a 10 zone: the car can't go below 30
    self.assertEqual(Send.decrease, self.step(40, 10))
    self.assertAlmostEqual(30, self.f.v_target * 3.6)

  def test_manual_change_wins_until_the_limit_changes(self):
    self.assertEqual(Send.increase, self.step(60, 80))
    self.assertEqual(Send.none, self.step(60, 80, frames=1, buttons=[ButtonType.decelCruise]))
    for _ in range(5):
      self.assertEqual(Send.none, self.step(55, 80))  # the driver's 55 stays
    self.assertEqual(Send.increase, self.step(55, 100))  # a new limit: follow again

  def test_idle_when_not_ready(self):
    for kwargs in ({"enabled": False}, {"gas": True}, {"brake": True}, {"valid": False}):
      with self.subTest(**kwargs):
        self.assertEqual(Send.none, self.step(50, 80, **kwargs))
        self.assertEqual(State.inactive, self.f.state)

  def test_only_in_assist_mode(self):
    for mode in (Mode.off, Mode.information, Mode.warning):
      with self.subTest(mode=mode):
        self.f.read_params(FakeParams(mode))
        self.assertEqual(Send.none, self.step(50, 80))
        self.assertEqual(State.inactive, self.f.state)
    self.f.read_params(FakeParams(Mode.assist))
    self.assertEqual(Send.increase, self.step(50, 80))

  def test_disabled(self):
    f = SetSpeedFollower(False)
    f.update(cs(50), lp(80), True)
    self.assertEqual((Send.none, State.inactive), (f.cruise_button, f.state))
