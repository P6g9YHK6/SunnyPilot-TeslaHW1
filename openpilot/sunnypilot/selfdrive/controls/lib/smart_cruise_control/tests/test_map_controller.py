"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import json
import math
import platform
from types import SimpleNamespace
from unittest.mock import MagicMock

from openpilot.cereal import custom
from openpilot.common.params import Params
from openpilot.common.realtime import DT_MDL
from openpilot.selfdrive.car.cruise import V_CRUISE_UNSET
from openpilot.sunnypilot.selfdrive.controls.lib.smart_cruise_control.map_controller import R, SmartCruiseControlMap
from openpilot.common.test import OpenpilotTestCase

MapState = VisionState = custom.LongitudinalPlanSP.SmartCruiseControl.MapState


class TestSmartCruiseControlMap(OpenpilotTestCase):

  def setup_method(self):
    self.params = Params()
    self.mem_params = Params("/dev/shm/params") if platform.system() != "Darwin" else self.params
    self.reset_params()
    self.scc_m = SmartCruiseControlMap()
    self.sm = MagicMock()
    self.sm.__getitem__.return_value = SimpleNamespace(latitude=0.0, longitude=0.0, hasFix=True, horizontalAccuracy=5.0,
                                                       carGpsValid=False)

  def reset_params(self):
    self.params.put_bool("SmartCruiseControlMap", True, block=True)

    self.params.put("MapTargetVelocities", "{}", block=True)

  def test_initial_state(self):
    assert self.scc_m.state == VisionState.disabled
    assert not self.scc_m.is_active
    assert self.scc_m.output_v_target == V_CRUISE_UNSET
    assert self.scc_m.output_a_target == 0.

  def test_system_disabled(self):
    self.params.put_bool("SmartCruiseControlMap", False, block=True)
    self.scc_m.enabled = self.params.get_bool("SmartCruiseControlMap")

    for _ in range(int(10. / DT_MDL)):
      self.scc_m.update(self.sm, True, False, 0., 0., 0.)
    assert self.scc_m.state == VisionState.disabled
    assert not self.scc_m.is_active

  def test_disabled(self):
    for _ in range(int(10. / DT_MDL)):
      self.scc_m.update(self.sm, False, False, 0., 0., 0.)
    assert self.scc_m.state == VisionState.disabled

  def test_transition_disabled_to_enabled(self):
    for _ in range(int(10. / DT_MDL)):
      self.scc_m.update(self.sm, True, False, 0., 0., 0.)
    assert self.scc_m.state == VisionState.enabled

  def test_moderate_curve(self):
    # Regression: `... / 2 * a` parsed as `(.../2)*a` instead of `.../(2*a)`,
    # making max_d ~11x too small so the moderate-curve branch never tripped.
    # v_ego=25, a_ego=0, tv=24: fixed max_d≈45m vs buggy ≈4m at a 40m waypoint.
    waypoint_lon_deg = (40.0 / R) * (180.0 / math.pi)
    self.mem_params.put("MapTargetVelocities",
                        json.dumps([{"latitude": 0.0, "longitude": waypoint_lon_deg, "velocity": 24.0}]), block=True)

    self.scc_m.update(self.sm, True, False, 25.0, 0.0, 30.0)

    self.assertAlmostEqual(self.scc_m.v_target, 24.0, delta=24.0 * 1e-6)

  # TODO-SP: mock data from modelV2 to test other states

  def _curve_ahead(self):
    waypoint_lon_deg = (40.0 / R) * (180.0 / math.pi)
    self.mem_params.put("MapTargetVelocities",
                        json.dumps([{"latitude": 0.0, "longitude": waypoint_lon_deg, "velocity": 24.0}]), block=True)

  def test_no_fix_no_curve(self):
    self._curve_ahead()
    self.sm.__getitem__.return_value = SimpleNamespace(latitude=0.0, longitude=0.0, hasFix=False, horizontalAccuracy=5.0,
                                                       carGpsValid=False)
    self.scc_m.update(self.sm, True, False, 25.0, 0.0, 30.0)
    assert self.scc_m.v_target == 0.0

  def test_loose_fix_no_curve(self):
    self._curve_ahead()
    self.sm.__getitem__.return_value = SimpleNamespace(latitude=0.0, longitude=0.0, hasFix=True, horizontalAccuracy=80.0,
                                                       carGpsValid=False)
    self.scc_m.update(self.sm, True, False, 25.0, 0.0, 30.0)
    assert self.scc_m.v_target == 0.0

  def test_car_gps_when_the_device_has_no_fix(self):
    self._curve_ahead()
    gps = SimpleNamespace(latitude=50.0, longitude=8.0, hasFix=False, horizontalAccuracy=5.0)
    car = SimpleNamespace(carGpsValid=True, carGpsLatitude=0.0, carGpsLongitude=0.0, carGpsAccuracy=10.0)
    self.sm.__getitem__.side_effect = lambda s: car if s == 'carStateSP' else gps
    self.scc_m.update(self.sm, True, False, 25.0, 0.0, 30.0)
    self.assertAlmostEqual(self.scc_m.v_target, 24.0, delta=24.0 * 1e-6)

    car.carGpsAccuracy = 50.0
    self.scc_m.update(self.sm, True, False, 25.0, 0.0, 30.0)
    assert self.scc_m.v_target == 0.0
