from types import SimpleNamespace

from openpilot.common.realtime import DT_DMON
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.monitoring.policy import DriverMonitoring
from openpilot.selfdrive.monitoring.test_monitoring import make_msg
from openpilot.sunnypilot.selfdrive.monitoring.car_wheel_side import CarWheelSide


class FakeParams(dict):
  def put_bool(self, key, value):
    self[key] = value


class TestCarWheelSide(OpenpilotTestCase):
  def _drive(self, saved, config, camera_right, engaged=False, seconds=60, config_after=6, config_until=1e9):
    params = FakeParams()
    DM, side = DriverMonitoring(rhd_saved=saved), CarWheelSide(params)
    msg = make_msg(True)
    msg.rightDriverData = msg.leftDriverData  # a face on both sides
    msg.wheelOnRightProb = float(camera_right)
    sides = []
    for i in range(int(seconds / DT_DMON)):
      t = i * DT_DMON
      valid = config is not None and config_after <= t < config_until
      side.update(DM, SimpleNamespace(configValid=valid, rightHandDrive=bool(config) and valid))
      DM._update_states(msg, [0., 0., 0.], 20., engaged and t > 10, False)
      sides.append(DM.wheel_on_right)
    return sides, params

  def test_a_passenger_does_not_flip_the_side(self):
    for car_right in (False, True):
      for engaged in (False, True):
        with self.subTest(car_right=car_right, engaged=engaged):
          sides, params = self._drive(car_right, car_right, not car_right, engaged)
          self.assertEqual({car_right}, set(sides))
          self.assertEqual({}, params)

  def test_a_wrong_saved_side_is_corrected(self):
    for car_right in (False, True):
      with self.subTest(car_right=car_right):
        sides, params = self._drive(not car_right, car_right, not car_right)
        self.assertEqual(car_right, sides[int(7 / DT_DMON)])
        self.assertEqual(car_right, sides[-1])
        self.assertEqual({"IsRhdDetected": car_right}, params)

  def test_the_side_stays_when_the_car_goes_quiet(self):
    self.assertEqual({False}, set(self._drive(False, False, True, config_until=20)[0]))

  def test_other_cars_use_the_camera(self):
    sides, params = self._drive(False, None, True)
    self.assertFalse(sides[0])
    self.assertTrue(sides[-1])
    self.assertEqual({}, params)
