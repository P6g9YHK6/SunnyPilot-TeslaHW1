import unittest
from types import SimpleNamespace

from openpilot.cereal import custom
from opendbc.car.structs import car
from openpilot.sunnypilot.selfdrive.car.set_speed_follow import SetSpeedFollower

State = custom.IntelligentCruiseButtonManagement.IntelligentCruiseButtonManagementState
Send = custom.IntelligentCruiseButtonManagement.SendButtonState
ButtonType = car.CarState.ButtonEvent.Type


def cs(set_kph, enabled=True, gas=False, brake=False, buttons=()):
  return SimpleNamespace(cruiseState=SimpleNamespace(enabled=enabled, speed=set_kph / 3.6), gasPressed=gas, brakePressed=brake,
                         buttonEvents=[SimpleNamespace(type=b) for b in buttons])


def lp(limit_kph, valid=True):
  return SimpleNamespace(speedLimit=SimpleNamespace(resolver=SimpleNamespace(speedLimitValid=valid, speedLimitFinal=limit_kph / 3.6)))


class TestSetSpeedFollower(unittest.TestCase):
  def setUp(self):
    self.f = SetSpeedFollower(True)

  def step(self, set_kph, limit_kph, **kwargs):
    valid = kwargs.pop("valid", True)
    self.f.update(cs(set_kph, **kwargs), lp(limit_kph, valid), True)
    return self.f.cruise_button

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
    self.assertEqual(Send.none, self.step(60, 80, buttons=[ButtonType.decelCruise]))
    for _ in range(5):
      self.assertEqual(Send.none, self.step(55, 80))  # the driver's 55 stays
    self.assertEqual(Send.increase, self.step(55, 100))  # a new limit: follow again

  def test_idle_when_not_ready(self):
    for kwargs in ({"enabled": False}, {"gas": True}, {"brake": True}, {"valid": False}):
      with self.subTest(**kwargs):
        self.assertEqual(Send.none, self.step(50, 80, **kwargs))
        self.assertEqual(State.inactive, self.f.state)

  def test_disabled(self):
    f = SetSpeedFollower(False)
    f.update(cs(50), lp(80), True)
    self.assertEqual((Send.none, State.inactive), (f.cruise_button, f.state))
