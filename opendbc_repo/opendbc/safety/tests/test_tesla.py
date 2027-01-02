#!/usr/bin/env python3
import unittest
from pathlib import Path
import numpy as np

from opendbc.car.lateral import get_max_angle_delta_vm, get_max_angle_vm
from opendbc.car.tesla.teslacan import get_steer_ctrl_type
from opendbc.car.tesla.values import CarControllerParams, TeslaSafetyFlags, TeslaFlags, CANBUS
from opendbc.car.tesla.carcontroller import get_safety_CP
from opendbc.car.structs import CarParams
from opendbc.car.vehicle_model import VehicleModel
from opendbc.can import CANDefine, CANPacker
from opendbc.car.tesla.teslacan_legacy import TeslaCANRaven
import opendbc.safety.tests.common as common
from opendbc.safety.tests.libsafety import libsafety_py
from opendbc.safety.tests.common import CANPackerSafety, away_round, round_speed, speeds_within_delta

from opendbc.sunnypilot.car.tesla.values import TeslaSafetyFlagsSP

MSG_DAS_steeringControl = 0x488
MSG_APS_eacMonitor = 0x27d
MSG_DAS_Control = 0x2b9


def hw1_steer_frame(dat3: bytes) -> bytes:
  """DAS_steeringControl with its sum byte: address bytes plus the three data bytes."""
  return bytes(dat3) + bytes([(0x88 + 0x04 + sum(dat3)) & 0xFF])
def round_angle(apply_angle, can_offset=0):
  apply_angle_can = (apply_angle + 1638.35) / 0.1 + can_offset
  # 0.49999_ == 0.5
  rnd_offset = 1e-5 if apply_angle >= 0 else -1e-5
  return away_round(apply_angle_can + rnd_offset) * 0.1 - 1638.35


TESLA_DBC = "tesla_model3_party"


class TestTeslaSafetyBase(common.CarSafetyTest, common.AngleSteeringSafetyTest, common.LongitudinalAccelSafetyTest):

  DBC = TESLA_DBC
  SAFETY_MODEL = CarParams.SafetyModel.tesla

  RELAY_MALFUNCTION_ADDRS = {0: (MSG_DAS_steeringControl, MSG_APS_eacMonitor)}
  FWD_BLACKLISTED_ADDRS = {2: [MSG_DAS_steeringControl, MSG_APS_eacMonitor]}
  TX_MSGS = [[MSG_DAS_steeringControl, 0], [MSG_APS_eacMonitor, 0], [MSG_DAS_Control, 0]]

  STANDSTILL_THRESHOLD = 0.1

  # Angle control limits
  STEER_ANGLE_MAX = 360  # deg
  DEG_TO_CAN = 10

  # Real time limits
  LATERAL_FREQUENCY = 50  # Hz

  # Long control limits
  MAX_ACCEL = 2.0
  MIN_ACCEL = -3.48
  INACTIVE_ACCEL = 0.0

  cnt_angle_cmd = 0

  def _get_steer_cmd_angle_max(self, speed):
    return get_max_angle_vm(max(speed, 1), self.VM, CarControllerParams)

  def setUp(self):
    super().setUp()
    self.VM = VehicleModel(get_safety_CP())
    self.define = CANDefine(TESLA_DBC)
    self.acc_states = {d: v for v, d in self.define.dv["DAS_control"]["DAS_accState"].items()}
    self.autopark_states = {d: v for v, d in self.define.dv["DI_state"]["DI_autoparkState"].items()}
    self.active_autopark_states = [self.autopark_states[s] for s in ('ACTIVE', 'COMPLETE', 'SELFPARK_STARTED')]

    self.steer_control_types = {d: v for v, d in self.define.dv["DAS_steeringControl"]["DAS_steeringControlType"].items()}

  def _angle_cmd_msg(self, angle: float, state: bool | int, increment_timer: bool = True, bus: int = 0):
    # If FSD 14, translate steer control type to new flipped definition
    if self.safety.get_current_safety_param() & TeslaSafetyFlags.FSD_14:
      state = get_steer_ctrl_type(TeslaFlags.FSD_14, int(state))

    values = {"DAS_steeringAngleRequest": angle, "DAS_steeringControlType": int(state)}
    if increment_timer:
      self.safety.set_timer(self.cnt_angle_cmd * int(1e6 / self.LATERAL_FREQUENCY))
      self.__class__.cnt_angle_cmd += 1
    return self.packer.make_can_msg_safety("DAS_steeringControl", bus, values)

  def _angle_meas_msg(self, angle: float, hands_on_level: int = 0, eac_status: int = 1, eac_error_code: int = 0):
    values = {"EPAS3S_internalSAS": angle, "EPAS3S_handsOnLevel": hands_on_level,
              "EPAS3S_eacStatus": eac_status, "EPAS3S_eacErrorCode": eac_error_code}
    return self.packer.make_can_msg_safety("EPAS3S_sysStatus", 0, values)

  def _user_brake_msg(self, brake):
    values = {"ESP_driverBrakeApply": 2 if brake else 1}
    return self.packer.make_can_msg_safety("ESP_status", 0, values)

  # ESP_driverBrakeApply 0 is NotInit_orOff, 3 is Faulty_SNA
  RX_QUALITY_FLAGS = {
    "ESP_B": {"ESP_wheelSpeedsQF": (1,)},
    "ESP_status": {"ESP_driverBrakeApply": (1, 2)},
  }

  def _speed_msg(self, speed):
    values = {"DI_vehicleSpeed": speed * 3.6}
    return self.packer.make_can_msg_safety("DI_speed", 0, values)

  def _speed_msg_2(self, speed):
    values = {"ESP_vehicleSpeed": speed * 3.6, "ESP_wheelSpeedsQF": 1}
    return self.packer.make_can_msg_safety("ESP_B", 0, values)

  def _vehicle_moving_msg(self, speed: float):
    values = {"ESP_vehicleStandstillSts": 1 if speed <= self.STANDSTILL_THRESHOLD else 0, "ESP_wheelSpeedsQF": 1}
    return self.packer.make_can_msg_safety("ESP_B", 0, values)

  def _user_gas_msg(self, gas):
    values = {"DI_accelPedalPos": gas}
    return self.packer.make_can_msg_safety("DI_systemStatus", 0, values)

  def _pcm_status_msg(self, enable, autopark_state=0):
    values = {
      "DI_cruiseState": 2 if enable else 0,
      "DI_autoparkState": autopark_state,
    }
    return self.packer.make_can_msg_safety("DI_state", 0, values)

  def _long_control_msg(self, set_speed, acc_state=0, jerk_limits=(0, 0), accel_limits=(0, 0), aeb_event=0, bus=0):
    values = {
      "DAS_setSpeed": set_speed,
      "DAS_accState": acc_state,
      "DAS_aebEvent": aeb_event,
      "DAS_jerkMin": jerk_limits[0],
      "DAS_jerkMax": jerk_limits[1],
      "DAS_accelMin": accel_limits[0],
      "DAS_accelMax": accel_limits[1],
    }
    return self.packer.make_can_msg_safety("DAS_control", bus, values)

  def _accel_msg(self, accel: float):
    # For common.LongitudinalAccelSafetyTest
    return self._long_control_msg(10, accel_limits=(accel, max(accel, 0)))

  def test_vehicle_speed_measurements(self):
    # OVERRIDDEN: 79.1667 is the max speed in m/s
    self._common_measurement_test(self._speed_msg, 0, 285 / 3.6, 1,
                                  self.safety.get_vehicle_speed_min, self.safety.get_vehicle_speed_max)

  def test_rx_hook_speed_mismatch(self):
    # TODO: overridden because of custom rounding
    # Tesla relies on speed for lateral limits close to ISO 11270, so it checks two sources
    for speed in np.arange(0, 40, 0.5):
      # match signal rounding on CAN
      speed = away_round(speed / 0.08 * 3.6) * 0.08 / 3.6
      for speed_delta in np.arange(-5, 5, 0.1):
        speed_2 = max(speed + speed_delta, 0)
        speed_2 = away_round(speed_2 * 2 * 3.6) / 2 / 3.6

        # Set controls allowed in between rx since first message can reset it
        self.assertTrue(self._rx(self._speed_msg(speed)))
        self.safety.set_controls_allowed(True)
        self.assertTrue(self._rx(self._speed_msg_2(speed_2)))

        within_delta = speeds_within_delta(speed, speed_2)
        self.assertEqual(self.safety.get_controls_allowed(), within_delta)

  def test_steering_wheel_disengage(self):
    # Tesla disengages when the user forcibly overrides the locked-in angle steering control
    # Either when the hands on level is high, or if there is a high angle rate fault
    for hands_on_level in range(4):
      for eac_status in range(8):
        for eac_error_code in range(16):
          self.safety.set_controls_allowed(True)

          should_disengage = hands_on_level >= 3 or (eac_status == 0 and eac_error_code == 9)
          self.assertTrue(self._rx(self._angle_meas_msg(0, hands_on_level=hands_on_level, eac_status=eac_status,
                                                        eac_error_code=eac_error_code)))
          self.assertNotEqual(should_disengage, self.safety.get_controls_allowed())
          self.assertEqual(should_disengage, self.safety.get_steering_disengage_prev())

          # Should not recover
          self.assertTrue(self._rx(self._angle_meas_msg(0, hands_on_level=0, eac_status=1, eac_error_code=0)))
          self.assertNotEqual(should_disengage, self.safety.get_controls_allowed())
          self.assertFalse(self.safety.get_steering_disengage_prev())

  def test_cruise_states(self):
    for state in range(8):
      self._rx(self._pcm_status_msg(False))
      self._rx(self.packer.make_can_msg_safety("DI_state", 0, {"DI_cruiseState": state}))
      self.assertEqual(state in (2, 3, 4, 6, 7), self.safety.get_controls_allowed())

  def test_autopark_summon_while_enabled(self):
    # We should not respect Autopark that activates while controls are allowed
    self._rx(self._pcm_status_msg(True, 0))

    self._rx(self._pcm_status_msg(True, self.autopark_states["SELFPARK_STARTED"]))
    self.assertTrue(self.safety.get_controls_allowed())
    self.assertTrue(self._tx(self._angle_cmd_msg(0, True)))
    self.assertTrue(self._tx(self._long_control_msg(0, acc_state=self.acc_states["ACC_CANCEL_GENERIC_SILENT"])))

    # We should still not respect Autopark if we disengage cruise
    self._rx(self._pcm_status_msg(False, self.autopark_states["SELFPARK_STARTED"]))
    self.assertFalse(self.safety.get_controls_allowed())
    self.assertTrue(self._tx(self._angle_cmd_msg(0, False)))
    self.assertTrue(self._tx(self._long_control_msg(0, acc_state=self.acc_states["ACC_CANCEL_GENERIC_SILENT"])))

  def test_autopark_summon_behavior(self):
    for autopark_state in range(16):
      self._rx(self._pcm_status_msg(False, 0))

      # We shouldn't allow controls if Autopark is an active state
      autopark_active = autopark_state in self.active_autopark_states
      self._rx(self._pcm_status_msg(False, autopark_state))
      self._rx(self._pcm_status_msg(True, autopark_state))
      self.assertNotEqual(autopark_active, self.safety.get_controls_allowed())

      # We should also start blocking all inactive/active openpilot msgs
      self.assertNotEqual(autopark_active, self._tx(self._angle_cmd_msg(0, False)))
      self.assertNotEqual(autopark_active, self._tx(self._angle_cmd_msg(0, True)))
      self.assertNotEqual(autopark_active, self._tx(self._long_control_msg(0, acc_state=self.acc_states["ACC_CANCEL_GENERIC_SILENT"])))
      self.assertNotEqual(autopark_active or not self.LONGITUDINAL, self._tx(self._long_control_msg(0, acc_state=self.acc_states["ACC_ON"])))
      self.assertEqual(0 if autopark_active else -1, self.safety.safety_fwd_hook(2, MSG_APS_eacMonitor))

      # Regain controls when Autopark disables
      self._rx(self._pcm_status_msg(True, 0))
      self.assertTrue(self.safety.get_controls_allowed())
      self.assertTrue(self._tx(self._angle_cmd_msg(0, False)))
      self.assertTrue(self._tx(self._angle_cmd_msg(0, True)))
      self.assertTrue(self._tx(self._long_control_msg(0, acc_state=self.acc_states["ACC_CANCEL_GENERIC_SILENT"])))
      self.assertEqual(self.LONGITUDINAL, self._tx(self._long_control_msg(0, acc_state=self.acc_states["ACC_ON"])))

  def test_steering_control_type(self):
    # Only angle control is allowed (no LANE_KEEP_ASSIST, EMERGENCY_LANE_KEEP, or FSD)
    self.safety.set_controls_allowed(True)
    for steer_control_type in range(8):
      should_tx = steer_control_type in (self.steer_control_types["NONE"],
                                         self.steer_control_types["ANGLE_CONTROL"],
                                         self.steer_control_types["LANE_KEEP_ASSIST"])
      self.assertEqual(should_tx, self._tx(self._angle_cmd_msg(0, state=steer_control_type)))

  def test_stock_lkas_passthrough(self):
    # TODO: make these generic passthrough tests
    no_lkas_msg = self._angle_cmd_msg(0, state=False)
    no_lkas_msg_cam = self._angle_cmd_msg(0, state=True, bus=2)
    lkas_msg_cam = self._angle_cmd_msg(0, state=self.steer_control_types['LANE_KEEP_ASSIST'], bus=2)

    # stock system sends no LKAS -> no forwarding, and OP is allowed to TX
    self.assertEqual(1, self._rx(no_lkas_msg_cam))
    self.assertEqual(-1, self.safety.safety_fwd_hook(2, no_lkas_msg_cam.addr))
    self.assertTrue(self._tx(no_lkas_msg))

    # stock system sends LKAS -> forwarding, and OP is not allowed to TX
    self.assertEqual(1, self._rx(lkas_msg_cam))
    self.assertEqual(0, self.safety.safety_fwd_hook(2, lkas_msg_cam.addr))
    self.assertFalse(self._tx(no_lkas_msg))

  def test_stock_lkas_not_latched_while_engaged(self):
    for controls_allowed, controls_allowed_lateral in ((False, False), (True, False), (False, True)):
      self.setUp()
      self.safety.set_controls_allowed(controls_allowed)
      self.safety.set_controls_allowed_lateral(controls_allowed_lateral)
      lkas_msg_cam = self._angle_cmd_msg(0, state=self.steer_control_types['LANE_KEEP_ASSIST'], bus=2)
      self.assertEqual(1, self._rx(lkas_msg_cam))
      engaged = controls_allowed or controls_allowed_lateral
      self.assertEqual(-1 if engaged else 0, self.safety.safety_fwd_hook(2, lkas_msg_cam.addr))

  # Tesla uses get_max_angle_delta_vm and get_max_angle_vm for real lateral accel and jerk limits
  # TODO: integrate this into AngleSteeringSafetyTest
  def test_angle_cmd_when_enabled(self):
    # We properly test lateral acceleration and jerk below
    pass

  def test_lateral_accel_limit(self):
    for speed in np.linspace(0, 40, 100):
      speed = max(speed, 1)
      # match DI_vehicleSpeed rounding on CAN
      speed = round_speed(away_round(speed / 0.08 * 3.6) * 0.08 / 3.6)
      for sign in (-1, 1):
        self.safety.set_controls_allowed(True)
        self._reset_speed_measurement(speed + 1)  # safety fudges the speed

        # angle signal can't represent 0, so it biases one unit down
        angle_unit_offset = -1 if sign == -1 else 0

        # at limit (safety tolerance adds 1)
        max_angle = round_angle(get_max_angle_vm(speed, self.VM, CarControllerParams), angle_unit_offset + 1) * sign
        max_angle = np.clip(max_angle, -self.STEER_ANGLE_MAX, self.STEER_ANGLE_MAX)
        self.safety.set_desired_angle_last(round(max_angle * self.DEG_TO_CAN))

        self.assertTrue(self._tx(self._angle_cmd_msg(max_angle, True)))

        # 1 unit above limit
        max_angle_raw = round_angle(get_max_angle_vm(speed, self.VM, CarControllerParams), angle_unit_offset + 2) * sign
        max_angle = np.clip(max_angle_raw, -self.STEER_ANGLE_MAX, self.STEER_ANGLE_MAX)
        self._tx(self._angle_cmd_msg(max_angle, True))

        # at low speeds max angle is above 360, so adding 1 has no effect
        should_tx = abs(max_angle_raw) >= self.STEER_ANGLE_MAX
        self.assertEqual(should_tx, self._tx(self._angle_cmd_msg(max_angle, True)))

  def test_lateral_jerk_limit(self):
    for speed in np.linspace(0, 40, 100):
      speed = max(speed, 1)
      # match DI_vehicleSpeed rounding on CAN
      speed = round_speed(away_round(speed / 0.08 * 3.6) * 0.08 / 3.6)
      for sign in (-1, 1):  # (-1, 1):
        self.safety.set_controls_allowed(True)
        self._reset_speed_measurement(speed + 1)  # safety fudges the speed
        self._tx(self._angle_cmd_msg(0, True))

        # angle signal can't represent 0, so it biases one unit down
        angle_unit_offset = 1 if sign == -1 else 0

        # Stay within limits
        # Up
        max_angle_delta = round_angle(get_max_angle_delta_vm(speed, self.VM, CarControllerParams), angle_unit_offset) * sign
        self.assertTrue(self._tx(self._angle_cmd_msg(max_angle_delta, True)))

        # Don't change
        self.assertTrue(self._tx(self._angle_cmd_msg(max_angle_delta, True)))

        # Down
        self.assertTrue(self._tx(self._angle_cmd_msg(0, True)))

        # Inject too high rates
        # Up
        max_angle_delta = round_angle(get_max_angle_delta_vm(speed, self.VM, CarControllerParams), angle_unit_offset + 1) * sign
        self.assertFalse(self._tx(self._angle_cmd_msg(max_angle_delta, True)))

        # Don't change
        self.safety.set_desired_angle_last(round(max_angle_delta * self.DEG_TO_CAN))
        self.assertTrue(self._tx(self._angle_cmd_msg(max_angle_delta, True)))

        # Down
        self.assertFalse(self._tx(self._angle_cmd_msg(0, True)))

        # Recover
        self.assertTrue(self._tx(self._angle_cmd_msg(0, True)))
class TestTeslaStockSafety(TestTeslaSafetyBase):

  LONGITUDINAL = False

  def test_cancel(self):
    for acc_state in range(16):
      self.safety.set_controls_allowed(True)
      should_tx = acc_state == self.acc_states["ACC_CANCEL_GENERIC_SILENT"]
      self.assertFalse(self._tx(self._long_control_msg(0, acc_state=acc_state, accel_limits=(self.MIN_ACCEL, self.MAX_ACCEL))))
      self.assertEqual(should_tx, self._tx(self._long_control_msg(0, acc_state=acc_state)))

  def test_no_aeb(self):
    for aeb_event in range(4):
      should_tx = aeb_event == 0
      ret = self._tx(self._long_control_msg(10, acc_state=self.acc_states["ACC_CANCEL_GENERIC_SILENT"], aeb_event=aeb_event))
      self.assertEqual(ret, should_tx)

  def test_stock_aeb_no_cancel(self):
    # No passthrough logic since we always forward DAS_control,
    # but ensure we can't send cancel cmd while stock AEB is active
    no_aeb_msg = self._long_control_msg(10, acc_state=self.acc_states["ACC_CANCEL_GENERIC_SILENT"], aeb_event=0)
    no_aeb_msg_cam = self._long_control_msg(10, aeb_event=0, bus=2)
    aeb_msg_cam = self._long_control_msg(10, aeb_event=1, bus=2)

    # stock system sends no AEB -> no forwarding, and OP is allowed to TX
    self.assertEqual(1, self._rx(no_aeb_msg_cam))
    self.assertEqual(0, self.safety.safety_fwd_hook(2, no_aeb_msg_cam.addr))
    self.assertTrue(self._tx(no_aeb_msg))

    # stock system sends AEB -> forwarding, and OP is not allowed to TX
    self.assertEqual(1, self._rx(aeb_msg_cam))
    self.assertEqual(0, self.safety.safety_fwd_hook(2, aeb_msg_cam.addr))
    self.assertFalse(self._tx(no_aeb_msg))


class TestTeslaFSD14StockSafety(TestTeslaStockSafety):
  SAFETY_PARAM = TeslaSafetyFlags.FSD_14


class TestTeslaLongitudinalSafety(TestTeslaSafetyBase):
  SAFETY_PARAM = TeslaSafetyFlags.LONG_CONTROL

  RELAY_MALFUNCTION_ADDRS = {0: (MSG_DAS_steeringControl, MSG_APS_eacMonitor, MSG_DAS_Control)}
  FWD_BLACKLISTED_ADDRS = {2: [MSG_DAS_steeringControl, MSG_APS_eacMonitor, MSG_DAS_Control]}

  def test_no_aeb(self):
    for aeb_event in range(4):
      self.assertEqual(self._tx(self._long_control_msg(10, aeb_event=aeb_event)), aeb_event == 0)

  def test_stock_aeb_passthrough(self):
    no_aeb_msg = self._long_control_msg(10, aeb_event=0)
    no_aeb_msg_cam = self._long_control_msg(10, aeb_event=0, bus=2)
    aeb_msg_cam = self._long_control_msg(10, aeb_event=1, bus=2)

    # stock system sends no AEB -> no forwarding, and OP is allowed to TX
    self.assertEqual(1, self._rx(no_aeb_msg_cam))
    self.assertEqual(-1, self.safety.safety_fwd_hook(2, no_aeb_msg_cam.addr))
    self.assertTrue(self._tx(no_aeb_msg))

    # stock system sends AEB -> forwarding, and OP is not allowed to TX
    self.assertEqual(1, self._rx(aeb_msg_cam))
    self.assertEqual(0, self.safety.safety_fwd_hook(2, aeb_msg_cam.addr))
    self.assertFalse(self._tx(no_aeb_msg))

  def test_prevent_reverse(self):
    # Note: Tesla can reverse while at a standstill if both accel_min and accel_max are negative.
    self.safety.set_controls_allowed(True)

    # accel_min and accel_max are positive
    self.assertTrue(self._tx(self._long_control_msg(set_speed=10, accel_limits=(1.1, 0.8))))
    self.assertTrue(self._tx(self._long_control_msg(set_speed=0, accel_limits=(1.1, 0.8))))

    # accel_min and accel_max are both zero
    self.assertTrue(self._tx(self._long_control_msg(set_speed=10, accel_limits=(0, 0))))
    self.assertTrue(self._tx(self._long_control_msg(set_speed=0, accel_limits=(0, 0))))

    # accel_min and accel_max have opposing signs
    self.assertTrue(self._tx(self._long_control_msg(set_speed=10, accel_limits=(-0.8, 1.3))))
    self.assertTrue(self._tx(self._long_control_msg(set_speed=0, accel_limits=(0.8, -1.3))))
    self.assertTrue(self._tx(self._long_control_msg(set_speed=0, accel_limits=(0, -1.3))))

    # accel_min and accel_max are negative
    self.assertFalse(self._tx(self._long_control_msg(set_speed=10, accel_limits=(-1.1, -0.6))))
    self.assertFalse(self._tx(self._long_control_msg(set_speed=0, accel_limits=(-0.6, -1.1))))
    self.assertFalse(self._tx(self._long_control_msg(set_speed=0, accel_limits=(-0.1, -0.1))))


class TestTeslaFSD14LongitudinalSafety(TestTeslaLongitudinalSafety):
  SAFETY_PARAM = TeslaSafetyFlags.LONG_CONTROL | TeslaSafetyFlags.FSD_14


class TestTeslaIgnition(common.CanIgnitionSafetyTest):
  DBC = TESLA_DBC
  IGNITION_VALUES = range(4)
  IGNITION_ON_VALUES = {3}  # VEHICLE_POWER_STATE_DRIVE
  IGNITION_COUNTER_MOD = 16

  def _ignition_msg(self, value, counter=None, bus=0):
    return self.packer.make_can_msg_safety("VCFRONT_LVPowerState", bus,
                                           {"VCFRONT_LVPowerStateCounter": counter, "VCFRONT_vehiclePowerState": value})


class TestTeslaLegacyIgnition(common.CanIgnitionSafetyTest):
  # HW1 (AP1): GTW_status reaches the panda on bus 0 or bus 1, each with its own counter
  DBC = "tesla_can"
  IGNITION_VALUES = range(2)
  IGNITION_ON_VALUES = {1}  # GTW_driveRailReq
  IGNITION_COUNTER_MOD = 16
  IGNITION_BUSES = (0, 1)

  def _ignition_msg(self, value, counter=None, bus=0):
    return self.packer.make_can_msg_safety("GTW_status", bus, {"GTW_statusCounter": counter, "GTW_driveRailReq": value})

  def test_airbag_module_does_not_turn_ignition_on(self):
    # SDM1 also talks for a moment when the parked car wakes up
    self.safety.init_tests()
    for bus in (0, 2):
      self.assertFalse(self._ignition(libsafety_py.make_CANPacket(0x201, bus, bytes(5)), read=False))


class TestTeslaVehicleBusSafety(TestTeslaSafetyBase):

  LONGITUDINAL = False

  def setUp(self):
    super().setUp()
    self.safety = libsafety_py.libsafety
    self.packer_adas = CANPackerSafety("tesla_model3_vehicle")
    self._safety_param_sp = TeslaSafetyFlagsSP.HAS_VEHICLE_BUS | TeslaSafetyFlagsSP.MADS_SCREEN_BUTTON_3_FINGER
    self.safety.set_current_safety_param_sp(self._safety_param_sp)
    self.safety.set_safety_hooks(CarParams.SafetyModel.tesla, 0)
    self.safety.init_tests()

  @property
  def _all_packers(self):
    return [self.packer, self.packer_adas]

  def _packer_for_addr(self, addr):
    for p in self._all_packers:
      if addr in p.dbc.addr_to_msg:
        return p
    raise KeyError(f"addr {hex(addr)} not in any DBC")

  def _rx_check_msg(self, addr, bus, values=None):
    p = self._packer_for_addr(addr)
    name = p.dbc.addr_to_msg[addr].name
    quality_flags = {sig: valid[0] for sig, valid in self.RX_QUALITY_FLAGS.get(name, {}).items()}
    return p.make_can_msg_safety(addr, bus, {**quality_flags, **(values or {})})

  def _rx_check_builders(self):
    import functools
    cfg = self.safety.safety_a.setup.current_safety_config
    builders = []
    for i in range(cfg.rx_checks_len):
      msgs = [m for m in cfg.rx_checks[i].msg
              if any(m.addr in p.dbc.addr_to_msg for p in self._all_packers)]
      self.assertTrue(msgs, f"RX check {i}: none of its msgs are in {self.DBC} or tesla_model3_vehicle")
      builders += [(i, m, functools.partial(self._rx_check_msg, m.addr, m.bus)) for m in msgs]
    return builders

  def _lkas_button_msg(self, enabled):
    values = {"UI_activeTouchPoints": 3 if enabled else 0}
    return self.packer_adas.make_can_msg_safety("UI_status2", CANBUS.vehicle, values)

  def _ignore_frequency_check_msgs(self):
    return [self._lkas_button_msg(False)]

  def test_rx_reads_only_signal_bits(self):
    from opendbc.safety.tests.common import set_value, state_buffer
    for _, m, build in self._rx_check_builders():
      with self.subTest(addr=hex(m.addr), bus=m.bus):
        msg = build()
        dat = bytes(msg[0].data)[:m.len]
        p = self._packer_for_addr(m.addr)
        sigs = p.dbc.addr_to_msg[m.addr].sigs.values()
        signal_bits = bytearray(m.len)
        for sig in sigs:
          set_value(signal_bits, sig, (1 << sig.size) - 1)
        noisy_dat = bytearray(byte | (~mask & 0xFF) for byte, mask in zip(dat, signal_bits, strict=True))
        for sig in sigs:
          if sig.calc_checksum:
            set_value(noisy_dat, sig, sig.calc_checksum(m.addr, sig, noisy_dat))
        states = []
        for frame, fill in ((dat, 0x00), (bytes(noisy_dat), 0xFF)):
          self._reset_safety_hooks()
          self.assertTrue(self._rx(libsafety_py.make_CANPacket(m.addr, m.bus, frame, fill)), f"{fill=:#x}")
          states.append(state_buffer("safety_a")[:])
        self.assertEqual(states[0], states[1])

  def _set_mads_screen_button_config(self, finger_flag):
    param_sp = TeslaSafetyFlagsSP.HAS_VEHICLE_BUS
    if finger_flag is not None:
      param_sp |= finger_flag
    self.safety.set_current_safety_param_sp(param_sp)
    self.safety.set_safety_hooks(CarParams.SafetyModel.tesla, 0)
    self.safety.init_tests()

  def _touch_points_msg(self, touch_points):
    return self.packer_adas.make_can_msg_safety("UI_status2", CANBUS.vehicle, {"UI_activeTouchPoints": touch_points})

  def test_mads_screen_button_finger_count_match(self):
    """Configured finger count must match received touch-point count to register a MADS button press."""
    configs = [
      (TeslaSafetyFlagsSP.MADS_SCREEN_BUTTON_3_FINGER, 3),
      (TeslaSafetyFlagsSP.MADS_SCREEN_BUTTON_4_FINGER, 4),
      (TeslaSafetyFlagsSP.MADS_SCREEN_BUTTON_5_FINGER, 5),
    ]
    for config_flag, config_count in configs:
      for actual in (0, 3, 4, 5):
        with self.subTest(configured=config_count, actual=actual):
          self._set_mads_screen_button_config(config_flag)
          self._rx(self._touch_points_msg(actual))
          expected = 1 if actual == config_count else 0  # PRESSED vs NOT_PRESSED
          self.assertEqual(expected, self.safety.get_mads_button_press())

  def test_mads_screen_button_disabled(self):
    """With no finger-count flag set, touch messages must not change the MADS button state from UNAVAILABLE."""
    self._set_mads_screen_button_config(None)
    for actual in (0, 3, 4, 5):
      with self.subTest(actual=actual):
        self._rx(self._touch_points_msg(actual))
        self.assertEqual(-1, self.safety.get_mads_button_press())  # UNAVAILABLE


class TestTeslaLegacyHW1Common(common.CarSafetyTest, common.AngleSteeringSafetyTest, common.LongitudinalAccelSafetyTest):
  # the shared panda tests on the HW1 mode with openpilot longitudinal, with HW1 messages (tesla_can)
  DBC = "tesla_can"
  SAFETY_MODEL = CarParams.SafetyModel.teslaLegacy
  SAFETY_PARAM = TeslaSafetyFlags.FLAG_HW1 | TeslaSafetyFlags.LONG_CONTROL

  RELAY_MALFUNCTION_ADDRS = {0: (MSG_DAS_steeringControl, MSG_DAS_Control)}
  # the stock DAS_control keeps going to the car until openpilot sends its own (TestTeslaLegacyHW1Longitudinal)
  FWD_BLACKLISTED_ADDRS = {2: [MSG_DAS_steeringControl]}
  TX_MSGS = [[MSG_DAS_steeringControl, 0], [MSG_DAS_Control, 0]]

  STANDSTILL_THRESHOLD = 0.  # HW1 counts any wheel speed as moving, the same as carState.standstill
  STEER_ANGLE_MAX = 360
  DEG_TO_CAN = 10
  LATERAL_FREQUENCY = 50
  MAX_ACCEL = 2.0
  MIN_ACCEL = -3.48
  INACTIVE_ACCEL = 0.0

  cnt_angle_cmd = 0

  def setUp(self):
    self.packer = CANPackerSafety(self.DBC)
    self.plain_packer = CANPacker(self.DBC)
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(0)
    self.safety.set_safety_hooks(self.SAFETY_MODEL, int(self.SAFETY_PARAM))
    self.safety.init_tests()
    # legacy cars limit with the Model S HW3 vehicle model, in the car code and in the panda
    from opendbc.car.tesla.interface import CarInterface
    self.VM = VehicleModel(CarInterface.get_non_essential_params("TESLA_MODEL_S_HW3"))

  def _summed(self, name, bus, values):
    # the packer leaves the sum byte of these HW1 frames at 0; the car code fills it the same way
    addr, dat, _ = self.plain_packer.make_can_msg(name, bus, values)
    dat = bytearray(dat)
    dat[-1] = ((addr & 0xFF) + (addr >> 8) + sum(dat[:-1])) & 0xFF
    return libsafety_py.make_CANPacket(addr, bus, bytes(dat))

  def _get_steer_cmd_angle_max(self, speed):
    return get_max_angle_vm(max(speed, 1), self.VM, CarControllerParams)

  def _angle_cmd_msg(self, angle: float, state: bool | int, increment_timer: bool = True, bus: int = 0):
    if increment_timer:
      self.safety.set_timer(self.cnt_angle_cmd * int(1e6 / self.LATERAL_FREQUENCY))
      self.__class__.cnt_angle_cmd += 1
    return self._summed("DAS_steeringControl", bus, {"DAS_steeringAngleRequest": angle, "DAS_steeringControlType": int(state)})

  def _angle_meas_msg(self, angle: float, hands_on_level: int = 0, eac_status: int = 1, eac_error_code: int = 0):
    values = {"EPAS_internalSAS": angle, "EPAS_handsOnLevel": hands_on_level, "EPAS_eacStatus": eac_status, "EPAS_eacErrorCode": eac_error_code}
    return self.packer.make_can_msg_safety("EPAS_sysStatus", 0, values)

  def _user_brake_msg(self, brake):
    return self.packer.make_can_msg_safety("BrakeMessage", 0, {"driverBrakeStatus": 2 if brake else 1})

  def _speed_msg(self, speed):
    return self.packer.make_can_msg_safety("ESP_B", 0, {"ESP_vehicleSpeed": speed * 3.6})

  def _vehicle_moving_msg(self, speed: float):
    return self._speed_msg(speed)

  def _user_gas_msg(self, gas):
    return self.packer.make_can_msg_safety("DI_torque1", 0, {"DI_pedalPos": gas})

  def _pcm_status_msg(self, enable):
    return self.packer.make_can_msg_safety("DI_state", 0, {"DI_cruiseState": 2 if enable else 0})

  # the shared angle test has no vehicle model limits; the Model 3 tests check them and fit HW1 as well
  test_angle_cmd_when_enabled = TestTeslaSafetyBase.test_angle_cmd_when_enabled
  test_lateral_accel_limit = TestTeslaSafetyBase.test_lateral_accel_limit
  test_lateral_jerk_limit = TestTeslaSafetyBase.test_lateral_jerk_limit

  def _ignore_frequency_check_msgs(self):
    # sent by the AP1 ECU only on a change, so there's no rate to check
    return [self.packer.make_can_msg_safety(name, 2, {}) for name in ("AutopilotStatus", "DAS_status2", "DAS_warningMatrix3")]

  def test_rx_reads_only_signal_bits(self):
    # AutopilotStatus is kept whole: openpilot's copy of it must match the real frame bit for bit
    builders = self._rx_check_builders
    self._rx_check_builders = lambda: [b for b in builders() if b[1].addr != 0x399]
    super().test_rx_reads_only_signal_bits()

  def _accel_msg(self, accel: float):
    values = {"DAS_setSpeed": 10, "DAS_accState": 4, "DAS_jerkMin": -1.0, "DAS_jerkMax": 1.0,
              "DAS_accelMin": accel, "DAS_accelMax": max(accel, 0)}
    return self._summed("DAS_control", 0, values)


class TestTeslaLegacyHW1MadsStalk(unittest.TestCase):
  STALK_IDLE, STALK_FWD, STALK_RWD = 0, 1, 2
  UNAVAILABLE, NOT_PRESSED, PRESSED = -1, 0, 1

  def _init_safety(self, param_sp, hw=TeslaSafetyFlags.FLAG_HW1, mads=True):
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(param_sp)
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(hw)))
    self.safety.init_tests()
    self.safety.set_mads_button_press(self.UNAVAILABLE)
    self.safety.set_mads_params(mads, False, False)
    self.safety.set_heartbeat_engaged_mads(True)

  def setUp(self):
    self._init_safety(TeslaSafetyFlagsSP.MADS_STALK)

  def _stalk(self, lever, side_button=0, bus=0):
    return self.safety.safety_rx_hook(common.make_msg(bus, 0x45, 8, bytes([lever | (side_button << 6)]) + bytes(7)))

  def _cruise(self, engaged):
    cruise_state = 2 if engaged else 1  # ENABLED, STANDBY
    self.assertTrue(self.safety.safety_rx_hook(common.make_msg(0, 0x368, 8, bytes([0, cruise_state << 4]) + bytes(6))))

  def _wheel(self, hands_on_level):
    dat = bytearray(8)
    dat[4] = (hands_on_level << 6) | 0x20  # the wheel is straight
    dat[6] = 1 << 5  # eacStatus
    self.assertTrue(self.safety.safety_rx_hook(common.make_msg(0, 0x370, 8, bytes(dat))))

  def test_pull_with_cruise_engaged_enables_steering(self):
    self._cruise(True)
    self.assertTrue(self._stalk(self.STALK_IDLE))
    self.safety.set_controls_allowed_lateral(False)
    self.assertTrue(self._stalk(self.STALK_RWD))
    self.assertEqual(self.PRESSED, self.safety.get_mads_button_press())
    self.assertTrue(self._stalk(self.STALK_IDLE))
    self.assertEqual(self.NOT_PRESSED, self.safety.get_mads_button_press())
    self.assertTrue(self.safety.get_controls_allowed_lateral())

  def test_pull_with_cruise_off_is_not_a_press(self):
    self._cruise(False)
    self._stalk(self.STALK_IDLE)
    self._stalk(self.STALK_RWD)
    self.assertEqual(self.NOT_PRESSED, self.safety.get_mads_button_press())
    self.assertFalse(self.safety.get_controls_allowed_lateral())

  def test_pull_that_engages_cruise_is_not_a_press(self):
    # cruise comes on while the stalk is still pulled: only a second, separate pull counts
    self._cruise(False)
    self._stalk(self.STALK_IDLE)
    self._stalk(self.STALK_RWD)
    self._cruise(True)
    self._stalk(self.STALK_RWD)
    self.assertEqual(self.NOT_PRESSED, self.safety.get_mads_button_press())
    self._stalk(self.STALK_IDLE)
    self._stalk(self.STALK_RWD)
    self.assertEqual(self.PRESSED, self.safety.get_mads_button_press())

  def test_side_button_press_enables_steering(self):
    for cruise in (False, True):
      with self.subTest(cruise=cruise):
        self.setUp()
        self._cruise(cruise)
        # the first frame only gives the button's starting value
        self._stalk(self.STALK_IDLE, side_button=1)
        self.assertEqual(self.NOT_PRESSED, self.safety.get_mads_button_press())
        self.safety.set_controls_allowed_lateral(False)

        # every press flips the bit and stays there
        for side_button in (0, 1, 0):
          self._stalk(self.STALK_IDLE, side_button=side_button)
          self.assertEqual(self.PRESSED, self.safety.get_mads_button_press())
          self._stalk(self.STALK_IDLE, side_button=side_button)
          self.assertEqual(self.NOT_PRESSED, self.safety.get_mads_button_press())
        self.assertTrue(self.safety.get_controls_allowed_lateral())

  def test_push_is_not_a_press(self):
    for cruise in (False, True):
      with self.subTest(cruise=cruise):
        self.setUp()
        self._cruise(cruise)
        self._stalk(self.STALK_IDLE)
        self._stalk(self.STALK_FWD)
        self.assertEqual(self.NOT_PRESSED, self.safety.get_mads_button_press())
        self._stalk(self.STALK_IDLE)
        self.assertEqual(self.NOT_PRESSED, self.safety.get_mads_button_press())

  def test_other_stalk_positions_ignored(self):
    self._cruise(True)
    for lever in (self.STALK_FWD, 4, 8, 16, 32):
      with self.subTest(lever=lever):
        self._stalk(self.STALK_IDLE)
        self._stalk(lever)
        self.assertEqual(self.NOT_PRESSED, self.safety.get_mads_button_press())

  def test_wheel_turn_ends_steering_only(self):
    self._cruise(False)
    self._cruise(True)
    self.assertTrue(self.safety.get_controls_allowed())
    self.safety.set_controls_allowed_lateral(True)

    self._wheel(3)
    self.assertFalse(self.safety.get_controls_allowed_lateral())
    self.assertTrue(self.safety.get_controls_allowed())

    # holding the wheel doesn't block a new request, and a lighter grip doesn't end it
    self._wheel(3)
    self._stalk(self.STALK_IDLE)
    self._stalk(self.STALK_RWD)
    self._stalk(self.STALK_IDLE)
    self.assertTrue(self.safety.get_controls_allowed_lateral())
    for level in (0, 1, 2):
      self._wheel(level)
    self.assertTrue(self.safety.get_controls_allowed_lateral())

    # only a new firm turn ends it again
    self._wheel(3)
    self.assertFalse(self.safety.get_controls_allowed_lateral())
    self.assertTrue(self.safety.get_controls_allowed())

  def test_wheel_turn_without_flag_ends_everything(self):
    self._init_safety(0)
    self._cruise(False)
    self._cruise(True)
    self.assertTrue(self.safety.get_controls_allowed())
    self._wheel(3)
    self.assertFalse(self.safety.get_controls_allowed())

  def test_wheel_turn_with_mads_off_ends_everything(self):
    # with MADS off the firm turn used to leave openpilot steering against the driver
    self._init_safety(TeslaSafetyFlagsSP.MADS_STALK, mads=False)
    self._cruise(False)
    self._cruise(True)
    self.assertTrue(self.safety.get_controls_allowed())
    self._wheel(3)
    self.assertFalse(self.safety.get_controls_allowed())

  def _steer(self, control_type=1):
    return bool(self.safety.safety_tx_hook(common.make_msg(0, MSG_DAS_steeringControl, 4, hw1_steer_frame([0x40, 0, control_type << 6]))))

  def _coop(self, mads=True):
    self._init_safety(TeslaSafetyFlagsSP.MADS_STALK | TeslaSafetyFlagsSP.COOP_STEERING, mads=mads)
    self.safety.set_timer(0)
    self._wheel(0)
    self._cruise(False)
    self._cruise(True)
    self.safety.set_controls_allowed_lateral(mads)
    self.assertTrue(self._steer())

  def _turn(self, seconds, level=3, start=0.):
    for i in range(int(seconds * 25) + 1):
      self.safety.set_timer(int((start + i / 25) * 1e6))
      self._wheel(level)

  def test_coop_steering_pauses_on_a_hard_turn(self):
    for mads in (True, False):
      with self.subTest(mads=mads):
        self._coop(mads)
        self._turn(3)
        self.assertFalse(self._steer())
        self.assertTrue(self._steer(0))
        self.assertTrue(self.safety.get_controls_allowed())
        self.assertEqual(mads, self.safety.get_controls_allowed_lateral())
        self._wheel(1)
        self.assertTrue(self._steer())

  def test_coop_steering_ends_after_a_long_takeover(self):
    self._coop()
    self._turn(3)
    self._turn(12.4, level=1, start=3)  # a lighter hand still has the wheel
    self.assertTrue(self.safety.get_controls_allowed_lateral())
    self._turn(0.2, level=1, start=15.4)
    self.assertFalse(self.safety.get_controls_allowed_lateral())
    self.assertTrue(self.safety.get_controls_allowed())  # cruise stays
    self.assertFalse(self._steer())
    self.assertTrue(self._steer(0))

    # only a new request brings it back
    self._stalk(self.STALK_IDLE)
    self._stalk(self.STALK_RWD)
    self._stalk(self.STALK_IDLE)
    self.assertTrue(self._steer())

  def test_coop_steering_with_mads_off_ends_everything_after_a_long_takeover(self):
    self._coop(mads=False)
    self._turn(15.4)
    self.assertTrue(self.safety.get_controls_allowed())
    self._turn(0.2, start=15.4)
    self.assertFalse(self.safety.get_controls_allowed())
    self.assertFalse(self._steer())

  def test_coop_steering_limit_starts_again_after_steering(self):
    self._coop()
    self._turn(14)
    self._turn(0.3, level=0, start=14)
    self.assertTrue(self._steer())
    self._turn(14, start=14.4)
    self.assertTrue(self.safety.get_controls_allowed_lateral())

  def test_coop_steering_old_takeover_does_not_end_a_new_request(self):
    self._coop()
    self._turn(14)
    self.safety.set_controls_allowed_lateral(False)  # the brake or the stalk ended steering
    self._turn(0.2, level=1, start=14)
    self.safety.set_controls_allowed_lateral(True)
    self._turn(13, level=1, start=14.3)
    self.assertTrue(self.safety.get_controls_allowed_lateral())
    self.assertTrue(self._steer())

  def test_modes_never_read_the_timer(self):
    # both safety copies must see the same time (safety_ts), or their states differ and the panda reports safetyRedundancy
    for path in (Path(__file__).parents[1] / "modes").glob("*.h"):
      with self.subTest(mode=path.name):
        self.assertNotIn("microsecond_timer_get", path.read_text())

  def test_wrong_bus_ignored(self):
    self._cruise(True)
    self._stalk(self.STALK_IDLE, bus=2)
    self._stalk(self.STALK_RWD, bus=2)
    self.assertEqual(self.UNAVAILABLE, self.safety.get_mads_button_press())

  def test_flag_not_set_ignores_stalk(self):
    self._init_safety(0)
    self._cruise(True)
    self._stalk(self.STALK_IDLE)
    self._stalk(self.STALK_RWD)
    self._stalk(self.STALK_IDLE, side_button=1)
    self.assertEqual(self.UNAVAILABLE, self.safety.get_mads_button_press())

  def test_only_hw1_uses_stalk(self):
    self._init_safety(TeslaSafetyFlagsSP.MADS_STALK, hw=TeslaSafetyFlags.FLAG_HW2)
    self.safety.safety_rx_hook(common.make_msg(0, 0x368, 8, bytes([0, 2 << 4]) + bytes(6)))
    self.safety.safety_rx_hook(common.make_msg(0, 0x45, 8, bytes([self.STALK_IDLE]) + bytes(7)))
    self.safety.safety_rx_hook(common.make_msg(0, 0x45, 8, bytes([self.STALK_RWD]) + bytes(7)))
    self.assertEqual(self.UNAVAILABLE, self.safety.get_mads_button_press())


class TestTeslaLegacyHW1Longitudinal(unittest.TestCase):
  def _init_safety(self, safety_param):
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(0)
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(safety_param)))
    self.safety.init_tests()

  def _das_control(self, acc_state, accel):
    packer = CANPacker("tesla_can")
    can = TeslaCANRaven({CANBUS.party: packer, CANBUS.powertrain: packer})
    addr, dat, _ = can.create_longitudinal_command(acc_state, accel, 0, 10., False, False)
    return common.make_msg(0, addr, 8, dat)

  def _forwarded(self):
    return self.safety.safety_fwd_hook(2, MSG_DAS_Control) != -1

  def test_stock_long_forwards_das_control(self):
    self._init_safety(TeslaSafetyFlags.FLAG_HW1)
    self.assertTrue(self._forwarded())

  def test_stock_long_only_allows_cancel(self):
    self._init_safety(TeslaSafetyFlags.FLAG_HW1)
    self.assertTrue(self.safety.safety_tx_hook(self._das_control(13, 0.)))
    self.assertFalse(self.safety.safety_tx_hook(self._das_control(4, 0.)))
    # must hold even with controls allowed, where the generic accel checks would pass these
    self.safety.set_controls_allowed(True)
    self.assertFalse(self.safety.safety_tx_hook(self._das_control(13, 1.)))
    self.assertFalse(self.safety.safety_tx_hook(self._das_control(13, -1.)))

  def test_op_long_blocks_das_control_and_allows_accel(self):
    self._init_safety(TeslaSafetyFlags.FLAG_HW1 | TeslaSafetyFlags.LONG_CONTROL)
    self.safety.set_controls_allowed(True)
    self.assertTrue(self.safety.safety_tx_hook(self._das_control(4, 1.)))
    self.assertFalse(self._forwarded())

  def test_op_long_forwards_stock_das_control_until_first_send(self):
    # the car must never go without DAS_control: the AP1 ECU latches an AEB fault after a short gap
    self._init_safety(TeslaSafetyFlags.FLAG_HW1 | TeslaSafetyFlags.LONG_CONTROL)
    self.assertTrue(self._forwarded())

    # a rejected frame doesn't count (stock AEB event, or accel while not allowed)
    self.assertFalse(self.safety.safety_tx_hook(self._das_control(4, 1.)))
    self.assertTrue(self._forwarded())

    self.assertTrue(self.safety.safety_tx_hook(self._das_control(13, 0.)))
    self.assertFalse(self._forwarded())

    # a fresh init (new drive, mode switch) starts forwarding again
    self._init_safety(TeslaSafetyFlags.FLAG_HW1 | TeslaSafetyFlags.LONG_CONTROL)
    self.assertTrue(self._forwarded())

  def test_other_legacy_cars_are_unaffected(self):
    self._init_safety(TeslaSafetyFlags.FLAG_HW2)
    self.assertTrue(self._forwarded())  # HW2 doesn't intercept DAS_control without an external panda

    # the external panda config has no long flag, and must keep intercepting DAS_control
    self._init_safety(TeslaSafetyFlags.FLAG_HW2 | TeslaSafetyFlags.FLAG_EXTERNAL_PANDA)
    self.assertEqual(-1, self.safety.safety_fwd_hook(2, 0x2bf))


class TestTeslaLegacyHW1Autopark(unittest.TestCase):
  # HW1 has no DI_autoparkState: the AP1 ECU's own commands show it is parking the car
  NONE, ANGLE_CONTROL, LANE_KEEP = 0, 1, 2
  ACC_ON, APC_BACKWARD, APC_FORWARD, APC_COMPLETE, APC_ABORT, CANCEL_SILENT = 4, 5, 6, 7, 8, 13

  def _init_safety(self, hw=TeslaSafetyFlags.FLAG_HW1, long=True):
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(0)
    flags = hw | (TeslaSafetyFlags.LONG_CONTROL if long else 0)
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(flags)))
    self.safety.init_tests()

  def setUp(self):
    self._init_safety()
    # openpilot has taken over DAS_control, as it does right after starting with Alpha long
    self.assertTrue(self.safety.safety_tx_hook(self._op_das_control(self.CANCEL_SILENT)))

  def _stock_steer(self, control_type):
    self.safety.safety_rx_hook(common.make_msg(2, MSG_DAS_steeringControl, 4, bytes([0x40, 0, control_type << 6, 0])))

  def _stock_das_control(self, acc_state):
    self.safety.safety_rx_hook(common.make_msg(2, MSG_DAS_Control, 8, bytes([0, acc_state << 4]) + bytes(6)))

  def _cruise(self, state):
    self.safety.safety_rx_hook(common.make_msg(0, 0x368, 8, bytes([0, state << 4]) + bytes(6)))  # DI_state

  def _op_steer(self):
    return self.safety.safety_tx_hook(common.make_msg(0, MSG_DAS_steeringControl, 4, hw1_steer_frame([0x40, 0, 0])))

  def _op_das_control(self, acc_state):
    packer = CANPacker("tesla_can")
    can = TeslaCANRaven({CANBUS.party: packer, CANBUS.powertrain: packer})
    addr, dat, _ = can.create_longitudinal_command(acc_state, 0., 0, 10., False, False)
    return common.make_msg(0, addr, 8, dat)

  def _stock_forwarded(self, addr):
    return self.safety.safety_fwd_hook(2, addr) != -1

  def _assert_autopark(self, active):
    self.assertEqual(active, self._stock_forwarded(MSG_DAS_steeringControl))
    self.assertEqual(active, self._stock_forwarded(MSG_DAS_Control))
    self.assertEqual(not active, self._op_steer())
    self.assertEqual(not active, self.safety.safety_tx_hook(self._op_das_control(self.CANCEL_SILENT)))

  def test_autopark_passes_through(self):
    self._stock_steer(self.NONE)
    self._stock_das_control(self.CANCEL_SILENT)
    self._assert_autopark(False)

    # the ECU starts steering: its steering and speed commands reach the car, openpilot's don't
    self._stock_steer(self.ANGLE_CONTROL)
    self._assert_autopark(True)
    self._stock_das_control(self.APC_BACKWARD)
    self._assert_autopark(True)

    # done: openpilot's frames take over again straight away, so DAS_control never has a gap
    self._stock_steer(self.NONE)
    self._stock_das_control(self.CANCEL_SILENT)
    self._assert_autopark(False)

  def test_holds_until_cruise_is_off(self):
    # drive 000013c7 seg 4: 0.4 s without DAS_control between APC_COMPLETE and Park faulted the cruise control
    for after in (1, 5):  # STANDBY, FAULT
      self._init_safety()
      self.assertTrue(self.safety.safety_tx_hook(self._op_das_control(self.CANCEL_SILENT)))
      self._stock_steer(self.ANGLE_CONTROL)
      self._stock_das_control(self.APC_FORWARD)
      self._cruise(3)  # STANDSTILL
      self._stock_steer(self.NONE)
      self._stock_das_control(self.APC_COMPLETE)
      self._assert_autopark(True)
      self._cruise(after)
      self._stock_das_control(self.APC_COMPLETE)
      self._assert_autopark(False)

  def test_apc_state_alone_starts_it(self):
    self._stock_steer(self.NONE)
    self._stock_das_control(self.APC_FORWARD)
    self._assert_autopark(True)
    self._stock_das_control(self.APC_ABORT)
    self._assert_autopark(False)

  def test_real_failed_attempt(self):
    # drive 000013af 15:49:17: ANGLE_CONTROL with CANCEL_SILENT, then APC_ABORT once it gave up
    self._stock_das_control(self.CANCEL_SILENT)
    self._stock_steer(self.ANGLE_CONTROL)
    self._assert_autopark(True)
    self._stock_steer(self.NONE)
    self._stock_das_control(self.APC_ABORT)
    self._assert_autopark(False)

  def test_not_started_while_engaged(self):
    self._stock_steer(self.NONE)
    self._stock_das_control(self.ACC_ON)
    self.safety.set_controls_allowed(True)
    self._stock_steer(self.ANGLE_CONTROL)
    self.assertFalse(self._stock_forwarded(MSG_DAS_steeringControl))
    # only a fresh start counts, not one that was already going when openpilot disengaged
    self.safety.set_controls_allowed(False)
    self._stock_steer(self.ANGLE_CONTROL)
    self.assertFalse(self._stock_forwarded(MSG_DAS_steeringControl))
    self._stock_steer(self.NONE)
    self._stock_steer(self.ANGLE_CONTROL)
    self.assertTrue(self._stock_forwarded(MSG_DAS_steeringControl))

  def test_already_running_when_the_mode_starts(self):
    # Summon wakes the car (drives 00001418 and 0000141a): cruise on arrived first and openpilot's frames made the car abort
    for name, steer, acc in (("backward", self.ANGLE_CONTROL, self.APC_BACKWARD), ("starting", self.NONE, 11), ("steering", self.ANGLE_CONTROL, self.ACC_ON)):
      for steer_first in (True, False):
        with self.subTest(name, steer_first=steer_first):
          self._init_safety()
          self._cruise(2)
          self.assertTrue(self.safety.get_controls_allowed())
          frames = [lambda s=steer: self._stock_steer(s), lambda a=acc: self._stock_das_control(a)]
          for frame in frames if steer_first else frames[::-1]:
            frame()
          self._assert_autopark(True)
          self._cruise(2)
          self.assertFalse(self.safety.get_controls_allowed())

          # over once the car's cruise is off, then the driver can engage
          self._stock_steer(self.NONE)
          self._stock_das_control(self.APC_COMPLETE)
          self._assert_autopark(True)
          self._cruise(1)
          self._stock_das_control(self.CANCEL_SILENT)
          self.assertTrue(self.safety.safety_tx_hook(self._op_das_control(self.CANCEL_SILENT)))
          self._assert_autopark(False)
          self._cruise(2)
          self.assertTrue(self.safety.get_controls_allowed())

  def test_cruise_already_on_when_the_mode_starts(self):
    # openpilot starting on the road with cruise on: no parking, controls as before
    self._init_safety()
    self._cruise(2)
    self._stock_steer(self.NONE)
    self._stock_das_control(self.ACC_ON)
    self._cruise(2)
    self.assertTrue(self.safety.get_controls_allowed())
    # only the first frames count, not a later start
    self._stock_steer(self.ANGLE_CONTROL)
    self.assertFalse(self._stock_forwarded(MSG_DAS_steeringControl))

  def test_normal_driving_unchanged(self):
    # while driving the ECU sends NONE and ACC_ON: openpilot keeps both messages
    for _ in range(10):
      self._stock_steer(self.NONE)
      self._stock_das_control(self.ACC_ON)
    self._assert_autopark(False)

  def test_stock_longitudinal(self):
    # with the stock ACC, DAS_control is forwarded anyway; steering still switches over
    self._init_safety(long=False)
    self._stock_steer(self.ANGLE_CONTROL)
    self.assertTrue(self._stock_forwarded(MSG_DAS_steeringControl))
    self.assertTrue(self._stock_forwarded(MSG_DAS_Control))
    self.assertFalse(self._op_steer())

  def test_other_legacy_cars_are_unaffected(self):
    for hw in (TeslaSafetyFlags.FLAG_HW2, TeslaSafetyFlags.FLAG_HW3):
      self._init_safety(hw=hw)
      self._stock_steer(self.ANGLE_CONTROL)
      self.assertFalse(self._stock_forwarded(MSG_DAS_steeringControl))


class TestTeslaLegacyHW1SteeringChecks(unittest.TestCase):
  # HW1 has no external panda setup: with that bit set too, the steering checks must still run
  def _init_safety(self, flags):
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(0)
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(flags)))
    self.safety.init_tests()

  def _op_steer(self, control_type, angle_raw=0x4000):
    dat = hw1_steer_frame([(angle_raw >> 8) & 0x7F, angle_raw & 0xFF, control_type << 6])
    return self.safety.safety_tx_hook(common.make_msg(0, MSG_DAS_steeringControl, 4, dat))

  def test_external_panda_bit_keeps_hw1_checks(self):
    for extra in (0, TeslaSafetyFlags.FLAG_EXTERNAL_PANDA):
      with self.subTest(extra=extra):
        self._init_safety(TeslaSafetyFlags.FLAG_HW1 | TeslaSafetyFlags.LONG_CONTROL | extra)
        self.assertFalse(self._op_steer(3))  # DISABLED is never sent
        self.assertFalse(self._op_steer(1, 0x4000 + 900))  # 90 degrees while not engaged
        self.assertTrue(self._op_steer(0))  # NONE stays allowed


class TestTeslaLegacyHW1TxFrames(unittest.TestCase):
  # DAS_control frames openpilot sent on drive 00001431 seg 5, with ACC_ON and with a cancel
  DAS_ON = bytes.fromhex("aa4544b7b87b370f")
  DAS_CANCEL = bytes.fromhex("98d2c037b87b57a6")
  # idle DAS_steeringControl at 0 deg (an idle frame must match the measured angle, which is 0 here)
  STEER_IDLE = hw1_steer_frame([0x40, 0, 0])

  def _init_safety(self, flags):
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(0)
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(flags)))
    self.safety.init_tests()
    self.safety.set_controls_allowed(True)

  @staticmethod
  def _resum(dat, n, addr):
    dat = bytearray(dat)
    dat[n] = ((addr & 0xFF) + (addr >> 8) + sum(dat[:n])) & 0xFF
    return bytes(dat)

  def _das(self, dat):
    return bool(self.safety.safety_tx_hook(common.make_msg(0, MSG_DAS_Control, 8, dat)))

  def _steer(self, dat):
    return bool(self.safety.safety_tx_hook(common.make_msg(0, MSG_DAS_steeringControl, 4, dat)))

  def test_real_frames_pass(self):
    self._init_safety(TeslaSafetyFlags.FLAG_HW1 | TeslaSafetyFlags.LONG_CONTROL)
    self.assertTrue(self._das(self.DAS_ON))
    self.assertTrue(self._das(self.DAS_CANCEL))
    self.assertTrue(self._steer(self.STEER_IDLE))
    self.assertTrue(self._steer(hw1_steer_frame([0x40, 0, 1 << 6])))

  def test_bad_sum_is_blocked(self):
    self._init_safety(TeslaSafetyFlags.FLAG_HW1 | TeslaSafetyFlags.LONG_CONTROL)
    self.assertFalse(self._das(self.DAS_ON[:7] + bytes([(self.DAS_ON[7] + 1) & 0xFF])))
    self.assertFalse(self._steer(self.STEER_IDLE[:3] + bytes([(self.STEER_IDLE[3] + 1) & 0xFF])))

  def test_only_acc_on_and_cancel(self):
    self._init_safety(TeslaSafetyFlags.FLAG_HW1 | TeslaSafetyFlags.LONG_CONTROL)
    for acc_state in range(16):
      with self.subTest(acc_state=acc_state):
        dat = bytearray(self.DAS_ON)
        dat[1] = (dat[1] & 0x0F) | (acc_state << 4)
        self.assertEqual(acc_state in (4, 13), self._das(self._resum(dat, 7, MSG_DAS_Control)))

  def test_jerk_limits(self):
    self._init_safety(TeslaSafetyFlags.FLAG_HW1 | TeslaSafetyFlags.LONG_CONTROL)

    def with_jerk(jerk_min, jerk_max):
      dat = bytearray(self.DAS_ON)
      dat[2] = (dat[2] & 0x03) | ((jerk_min << 2) & 0xFC)
      dat[3] = ((jerk_min >> 6) & 0x07) | ((jerk_max << 3) & 0xF8)
      dat[4] = (dat[4] & 0xF8) | ((jerk_max >> 5) & 0x07)
      return self._resum(dat, 7, MSG_DAS_Control)
    for jerk_min, jerk_max, ok in ((344, 0, True), (508, 83, True), (343, 0, False), (509, 0, False), (511, 0, False),
                                   (400, 84, False), (400, 255, False)):
      with self.subTest(jerk_min=jerk_min, jerk_max=jerk_max):
        self.assertEqual(ok, self._das(with_jerk(jerk_min, jerk_max)))

  def test_other_legacy_cars_unchanged(self):
    # HW2/HW3 steering frames aren't sum checked by this rule
    self._init_safety(TeslaSafetyFlags.LONG_CONTROL)
    self.assertTrue(self._steer(bytes([0x40, 0, 0, 0])))


class TestTeslaLegacyHW1ControlType(unittest.TestCase):
  # the HW1 EPAS refuses LANE_KEEP_ASSIST (2), so only ANGLE_CONTROL (1) may steer, with or without Cooperative Steering
  def test_only_angle_control_steers(self):
    for param_sp in (0, TeslaSafetyFlagsSP.COOP_STEERING):
      with self.subTest(param_sp=param_sp):
        self.safety = libsafety_py.libsafety
        self.safety.set_current_safety_param_sp(param_sp)
        self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(TeslaSafetyFlags.FLAG_HW1 | TeslaSafetyFlags.LONG_CONTROL)))
        self.safety.init_tests()
        self.safety.set_controls_allowed(True)
        self.safety.set_controls_allowed_lateral(True)
        for control_type, allowed in ((0, True), (1, True), (2, False), (3, False)):
          dat = hw1_steer_frame([0x40, 0, control_type << 6])
          self.assertEqual(allowed, bool(self.safety.safety_tx_hook(common.make_msg(0, MSG_DAS_steeringControl, 4, dat))), control_type)


class TestTeslaLegacyHW1AutopilotOff(unittest.TestCase):
  # openpilot passes DAS_status2 and DAS_warningMatrix3 on to the car without "Autopilot is disabled" after a double stalk pull
  # drive 000013ce seg 47: the frames before and after the second pull
  STATUS2, MATRIX3 = 0x389, 0x349
  IDLE = {STATUS2: "ff2100043180e041", MATRIX3: "0000000000000000"}
  FAILED = {STATUS2: "ff6100043180f091", MATRIX3: "0020000000000000"}
  MASK = {STATUS2: 0xC0, MATRIX3: 0x20}
  FRAMES = {STATUS2: 2, MATRIX3: 1}  # real frames lost at most when the copies stop

  def _init_safety(self, hw=TeslaSafetyFlags.FLAG_HW1, long=True):
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(0)
    flags = hw | (TeslaSafetyFlags.LONG_CONTROL if long else 0)
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(flags)))
    self.safety.init_tests()

  def setUp(self):
    self._init_safety()
    self.safety.set_controls_allowed(True)

  def _real(self, addr, dat):
    dat = bytes.fromhex(dat)
    forwarded = self.safety.safety_fwd_hook(2, addr) != -1
    self.assertTrue(self.safety.safety_rx_hook(common.make_msg(2, addr, 8, dat)))
    return dat, forwarded

  def _tx(self, addr, dat, bus=0):
    dat = bytearray(dat)
    if addr == self.STATUS2:
      dat[7] = (sum(dat[:7]) + 0x8C) & 0xFF
    return self.safety.safety_tx_hook(common.make_msg(bus, addr, 8, bytes(dat)))

  def _cleared(self, addr, dat):
    dat = bytearray(dat)
    dat[1] &= ~self.MASK[addr] & 0xFF
    return dat

  def test_cleared_while_engaged(self):
    for long in (True, False):
      self._init_safety(long=long)
      for addr in self.MASK:
        self.safety.set_controls_allowed(True)
        dat, forwarded = self._real(addr, self.IDLE[addr])
        self.assertTrue(forwarded)
        self.assertTrue(self._tx(addr, dat))
        for _ in range(10):
          dat, forwarded = self._real(addr, self.FAILED[addr])
          self.assertFalse(forwarded)
          self.assertTrue(self._tx(addr, self._cleared(addr, dat)))

  def test_lateral_only(self):
    self.safety.set_controls_allowed(False)
    self.safety.set_controls_allowed_lateral(True)
    for addr in self.MASK:
      dat, _ = self._real(addr, self.FAILED[addr])
      self.assertTrue(self._tx(addr, self._cleared(addr, dat)))

  def test_not_cleared_when_not_engaged(self):
    self.safety.set_controls_allowed(False)
    for addr in self.MASK:
      dat, _ = self._real(addr, self.FAILED[addr])
      self.assertFalse(self._tx(addr, self._cleared(addr, dat)))
      self.assertTrue(self._tx(addr, dat))

  def test_stays_cleared_after_disengaging(self):
    for addr in self.MASK:
      self.safety.set_controls_allowed(True)
      dat, _ = self._real(addr, self.FAILED[addr])
      self.assertTrue(self._tx(addr, self._cleared(addr, dat)))
      self.safety.set_controls_allowed(False)
      for _ in range(3):
        dat, _ = self._real(addr, self.FAILED[addr])
        self.assertTrue(self._tx(addr, self._cleared(addr, dat)))
      # the next one, without openpilot, is shown
      self._real(addr, self.IDLE[addr])
      for _ in range(2):
        dat, _ = self._real(addr, self.FAILED[addr])
      self.assertFalse(self._tx(addr, self._cleared(addr, dat)))

  def test_not_cleared_during_autopark(self):
    self.safety.set_controls_allowed(False)
    self.safety.safety_rx_hook(common.make_msg(2, MSG_DAS_steeringControl, 4, bytes([0x40, 0, 1 << 6, 0])))
    self.safety.set_controls_allowed(True)
    for addr in self.MASK:
      dat, _ = self._real(addr, self.FAILED[addr])
      self.assertFalse(self._tx(addr, self._cleared(addr, dat)))
      self.assertTrue(self._tx(addr, dat))

  def test_everything_else_must_match(self):
    for addr, mask in self.MASK.items():
      for real in (self.IDLE[addr], self.FAILED[addr]):
        dat, _ = self._real(addr, real)
        self._real(addr, real)
        for bit in range(56 if addr == self.STATUS2 else 64):
          changed = bytearray(dat)
          changed[bit // 8] ^= 1 << (bit % 8)
          only_clears = bit // 8 == 1 and mask >> (bit % 8) & 1 and not changed[1] & mask
          self.assertEqual(bool(only_clears), self._tx(addr, changed), (hex(addr), real, bit))

  def test_checksum_and_bus(self):
    dat, _ = self._real(self.STATUS2, self.IDLE[self.STATUS2])
    self.assertFalse(self.safety.safety_tx_hook(common.make_msg(0, self.STATUS2, 8, dat[:7] + bytes([dat[7] ^ 1]))))
    for addr in self.MASK:
      dat, _ = self._real(addr, self.IDLE[addr])
      self.assertFalse(self._tx(addr, dat, bus=2))

  def test_nothing_before_a_real_frame(self):
    for addr in self.MASK:
      self.assertFalse(self._tx(addr, bytes(8)))

  def test_forwarded_again_when_copies_stop(self):
    for addr, frames in self.FRAMES.items():
      dat, _ = self._real(addr, self.IDLE[addr])
      self.assertTrue(self._tx(addr, dat))
      self.assertEqual([False] * frames + [True] * 3, [self._real(addr, self.IDLE[addr])[1] for _ in range(frames + 3)])

  def test_only_on_hw1(self):
    for hw in (TeslaSafetyFlags.FLAG_HW2, TeslaSafetyFlags.FLAG_HW3):
      self._init_safety(hw)
      self.safety.set_controls_allowed(True)
      for addr in self.MASK:
        dat, forwarded = self._real(addr, self.IDLE[addr])
        self.assertTrue(forwarded)
        self.assertFalse(self._tx(addr, dat))


class TestTeslaLegacyHW1ApStatus(unittest.TestCase):
  # openpilot passes AutopilotStatus on to the car with the side collision alarm cleared while it steers
  MSG = 0x399
  LEFT, RIGHT, LEFT_SEVERE, RIGHT_SEVERE = 1, 2, 3, 4

  def _init_safety(self, hw=TeslaSafetyFlags.FLAG_HW1, long=True):
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(0)
    flags = hw | (TeslaSafetyFlags.LONG_CONTROL if long else 0)
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(flags)))
    self.safety.init_tests()

  def setUp(self):
    self._init_safety()
    self.safety.set_controls_allowed(True)
    self.packer = CANPacker("tesla_can")
    self.counter = 0

  def _frame(self, lane, side, counter):
    values = {"DAS_laneDepartureWarning": lane, "DAS_sideCollisionWarning": side, "DAS_statusCounter": counter,
              "DAS_fusedSpeedLimit": 80, "DAS_blindSpotRearRight": 1, "DAS_forwardCollisionWarning": 1,
              "DAS_sideCollisionInhibit": 1, "DAS_csaState": 2, "autopilotStatus": 3, "DAS_autopilotHandsOnState": 2}
    dat = bytearray(self.packer.make_can_msg("AutopilotStatus", 2, values)[1])
    dat[7] = (sum(dat[:7]) + 0x99 + 0x03) & 0xFF
    return bytes(dat)

  def _real(self, lane=0, side=0):
    self.counter = (self.counter + 1) % 16
    dat = self._frame(lane, side, self.counter)
    forwarded = self.safety.safety_fwd_hook(2, self.MSG) != -1
    self.assertTrue(self.safety.safety_rx_hook(common.make_msg(2, self.MSG, 8, dat)))
    return dat, forwarded

  def _copy(self, dat, lane=None, side=None, bus=0):
    dat = bytearray(dat)
    if lane is not None:
      dat[4] = (dat[4] & 0x1F) | (lane << 5)
    if side is not None:
      dat[4] = (dat[4] & 0xFC) | side
    dat[7] = (sum(dat[:7]) + 0x9C) & 0xFF
    return self.safety.safety_tx_hook(common.make_msg(bus, self.MSG, 8, bytes(dat)))

  def test_alarm_cleared_while_steering(self):
    dat, forwarded = self._real(self.RIGHT_SEVERE, self.RIGHT)
    self.assertTrue(forwarded)
    self.assertTrue(self._copy(dat, 0, 0))
    # openpilot's copy now replaces the real frame
    for _ in range(10):
      dat, forwarded = self._real(self.LEFT_SEVERE, 3)
      self.assertFalse(forwarded)
      self.assertTrue(self._copy(dat, 0, 0))

  def test_lateral_only(self):
    self.safety.set_controls_allowed(False)
    self.safety.set_controls_allowed_lateral(True)
    dat, _ = self._real(self.RIGHT_SEVERE, self.RIGHT)
    self.assertTrue(self._copy(dat, 0, 0))

  def test_not_cleared_when_not_steering(self):
    self.safety.set_controls_allowed(False)
    self.safety.set_controls_allowed_lateral(False)
    dat, _ = self._real(self.RIGHT_SEVERE, self.RIGHT)
    self.assertFalse(self._copy(dat, 0, 0))
    self.assertFalse(self._copy(dat, side=0))
    self.assertFalse(self._copy(dat, lane=0))
    self.assertTrue(self._copy(dat))

  def test_exact_copies(self):
    for lane in range(6):
      for side in range(4):
        dat, _ = self._real(lane, side)
        self.assertTrue(self._copy(dat))

  def test_only_severe_lane_warnings(self):
    for lane in (self.LEFT, self.RIGHT, 5):
      dat, _ = self._real(lane, 0)
      self.assertFalse(self._copy(dat, lane=0))
    dat, _ = self._real(self.RIGHT_SEVERE, 0)
    for fake in (self.LEFT, self.RIGHT, self.LEFT_SEVERE, 5):
      self.assertFalse(self._copy(dat, lane=fake))
    self.assertTrue(self._copy(dat, lane=0))

  def test_side_warning_only_cleared(self):
    dat, _ = self._real(0, 3)
    for fake in (self.LEFT, self.RIGHT):
      self.assertFalse(self._copy(dat, side=fake))
    dat, _ = self._real(0, 0)
    self.assertFalse(self._copy(dat, side=self.RIGHT))

  def test_everything_else_must_match(self):
    dat, _ = self._real(self.RIGHT_SEVERE, self.RIGHT)
    for byte in range(7):
      for bit in range(8):
        if byte == 4 and (bit < 2 or bit >= 5):
          continue  # the two warnings
        changed = bytearray(dat)
        changed[byte] ^= 1 << bit
        self.assertFalse(self._copy(changed, 0, 0), (byte, bit))
    bad_checksum = bytearray(dat)
    bad_checksum[7] ^= 1
    self.assertFalse(self.safety.safety_tx_hook(common.make_msg(0, self.MSG, 8, bytes(bad_checksum))))
    self.assertTrue(self._copy(dat, 0, 0))

  def test_latest_two_real_frames(self):
    self.assertFalse(self._copy(self._frame(0, 0, 1)))  # nothing real seen yet
    old, _ = self._real(self.RIGHT_SEVERE, self.RIGHT)
    prev, _ = self._real(self.RIGHT_SEVERE, self.RIGHT)
    latest, _ = self._real(self.RIGHT_SEVERE, self.RIGHT)
    self.assertTrue(self._copy(latest, 0, 0))
    self.assertTrue(self._copy(prev, 0, 0))
    self.assertFalse(self._copy(old, 0, 0))

  def test_real_frame_forwarded_again_when_copies_stop(self):
    dat, _ = self._real()
    self.assertTrue(self._copy(dat))
    self.assertFalse(self._real()[1])
    for _ in range(5):
      self.assertTrue(self._real()[1])
    # a rejected copy doesn't block anything
    dat, _ = self._real()
    self.assertFalse(self._copy(dat, lane=self.LEFT))
    self.assertTrue(self._real()[1])

  def test_kept_while_the_ecu_steers(self):
    # Autopark: the ECU steers itself, its warnings stay
    self.safety.set_controls_allowed(False)
    self.safety.safety_rx_hook(common.make_msg(2, MSG_DAS_steeringControl, 4, bytes([0x40, 0, 1 << 6, 0])))
    self.safety.set_controls_allowed(True)
    dat, _ = self._real(self.RIGHT_SEVERE, self.RIGHT)
    self.assertFalse(self._copy(dat, 0, 0))
    self.assertTrue(self._copy(dat))
    self.safety.safety_rx_hook(common.make_msg(2, MSG_DAS_steeringControl, 4, bytes([0x40, 0, 0, 0])))
    dat, _ = self._real(self.RIGHT_SEVERE, self.RIGHT)
    self.assertTrue(self._copy(dat, 0, 0))

  def test_only_to_the_car(self):
    dat, _ = self._real(self.RIGHT_SEVERE, self.RIGHT)
    for bus in (1, 2):
      self.assertFalse(self._copy(dat, bus=bus))

  def test_stock_longitudinal(self):
    self._init_safety(long=False)
    self.safety.set_controls_allowed(True)
    dat, _ = self._real(self.RIGHT_SEVERE, self.RIGHT)
    self.assertTrue(self._copy(dat, 0, 0))
    self.assertFalse(self._real()[1])

  def test_other_legacy_cars_are_unaffected(self):
    for hw in (TeslaSafetyFlags.FLAG_HW2, TeslaSafetyFlags.FLAG_HW3):
      self._init_safety(hw=hw)
      self.safety.set_controls_allowed(True)
      dat = self._frame(self.RIGHT_SEVERE, self.RIGHT, 1)
      self.safety.safety_rx_hook(common.make_msg(2, self.MSG, 8, dat))
      self.assertFalse(self._copy(dat))
      self.assertNotEqual(-1, self.safety.safety_fwd_hook(2, self.MSG))


class TestTeslaLegacyHW1SetSpeedFollow(unittest.TestCase):
  REAL = [bytes.fromhex(h) for h in ("40850400000002b8", "4085040000001275", "408504000000223f", "40850400000032f2")]
  UP_5, DN_5, UP_1, DN_1 = 4, 8, 16, 32

  def _init_safety(self, param_sp=TeslaSafetyFlagsSP.MADS_STALK | TeslaSafetyFlagsSP.SET_SPEED_FOLLOW, hw=TeslaSafetyFlags.FLAG_HW1, long=True):
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(param_sp)
    flags = hw | (TeslaSafetyFlags.LONG_CONTROL if long else 0)
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(flags)))
    self.safety.init_tests()

  def setUp(self):
    self._init_safety()
    self._cruise(True)
    self.safety.set_controls_allowed(True)

  def _cruise(self, engaged):
    cruise_state = 2 if engaged else 1  # ENABLED, STANDBY
    self.safety.safety_rx_hook(common.make_msg(0, 0x368, 8, bytes([0, cruise_state << 4]) + bytes(6)))

  def _real(self, dat):
    self.safety.safety_rx_hook(common.make_msg(0, 0x45, 8, dat))

  @staticmethod
  def _press(real, lever, counter_step=1, edit=None):
    from opendbc.sunnypilot.car.tesla.set_speed_follow import stw_crc
    dat = bytearray(real)
    dat[0] = (dat[0] & 0xC0) | lever
    dat[6] = (((dat[6] >> 4) + counter_step) % 16) << 4 | (dat[6] & 0x0F)
    if edit:
      edit(dat)
    dat[7] = stw_crc(dat)
    return common.make_msg(0, 0x45, 8, bytes(dat))

  def _tx(self, msg):
    return self.safety.safety_tx_hook(msg)

  def test_press_after_each_real_frame(self):
    for real in self.REAL:
      for lever in (self.UP_5, self.DN_5, self.UP_1, self.DN_1):
        with self.subTest(real=real.hex(), lever=lever):
          self._real(real)
          self.assertTrue(self._tx(self._press(real, lever)))
          self.assertFalse(self._tx(self._press(real, lever)))  # one per real frame

  def test_stock_longitudinal(self):
    # the follower only needs the car's cruise engaged, not openpilot longitudinal (Alpha)
    self._init_safety(long=False)
    self._cruise(False)
    self._cruise(True)  # engaging the car's cruise allows controls
    self.assertTrue(self.safety.get_controls_allowed())
    self._real(self.REAL[0])
    self.assertTrue(self._tx(self._press(self.REAL[0], self.UP_5)))
    self._cruise(False)
    self._real(self.REAL[1])
    self.assertFalse(self._tx(self._press(self.REAL[1], self.UP_5)))

  def test_no_real_frame_yet(self):
    self.assertFalse(self._tx(self._press(self.REAL[0], self.UP_5)))

  def test_only_set_speed_levers(self):
    for lever in (0, 1, 2, 3, 5, 12, 48, 63):  # idle, FWD (cancel), RWD (engage), combinations
      with self.subTest(lever=lever):
        self._real(self.REAL[0])
        self.assertFalse(self._tx(self._press(self.REAL[0], lever)))

  def test_everything_else_must_match_the_real_frame(self):
    def flip(byte, mask):
      def edit(dat):
        dat[byte] ^= mask
      return edit
    # VSL enable, the inverse bit, follow distance, turn signal, high beam, wipers, horn, switches, wiper position
    for byte, mask in ((0, 0x40), (0, 0x80), (1, 0x01), (2, 0x01), (2, 0x04), (2, 0x10), (3, 0x40), (4, 0x01), (5, 0x80), (6, 0x01)):
      with self.subTest(byte=byte, mask=mask):
        self._real(self.REAL[0])
        self.assertFalse(self._tx(self._press(self.REAL[0], self.UP_5, edit=flip(byte, mask))))

  def test_counter_and_crc(self):
    for step in (0, 2, 15):
      with self.subTest(step=step):
        self._real(self.REAL[0])
        self.assertFalse(self._tx(self._press(self.REAL[0], self.UP_5, counter_step=step)))
    self._real(self.REAL[0])
    bad = bytearray(self._press(self.REAL[0], self.UP_5).data[0:8])
    bad[7] ^= 0xFF
    self.assertFalse(self._tx(common.make_msg(0, 0x45, 8, bytes(bad))))

  def test_not_while_driver_uses_the_stalk(self):
    from opendbc.sunnypilot.car.tesla.set_speed_follow import stw_crc
    held = bytearray(self.REAL[0])
    held[0] = (held[0] & 0xC0) | self.UP_1
    held[7] = stw_crc(held)
    self._real(bytes(held))
    self.assertFalse(self._tx(self._press(bytes(held), self.UP_5)))

  def test_needs_cruise_and_controls(self):
    self._cruise(False)
    self._real(self.REAL[0])
    self.assertFalse(self._tx(self._press(self.REAL[0], self.UP_5)))
    self._cruise(True)
    self.safety.set_controls_allowed(False)
    self._real(self.REAL[1])
    self.assertFalse(self._tx(self._press(self.REAL[1], self.UP_5)))

  def test_off_without_the_flag_or_on_other_cars(self):
    for param_sp, hw in ((TeslaSafetyFlagsSP.MADS_STALK, TeslaSafetyFlags.FLAG_HW1),
                         (TeslaSafetyFlagsSP.SET_SPEED_FOLLOW, TeslaSafetyFlags.FLAG_HW2)):
      with self.subTest(param_sp=param_sp, hw=hw):
        self._init_safety(param_sp, hw)
        self._cruise(True)
        self.safety.set_controls_allowed(True)
        self._real(self.REAL[0])
        self.assertFalse(self._tx(self._press(self.REAL[0], self.UP_5)))

  def test_stalk_still_reaches_the_autopilot_ecu(self):
    self.assertNotEqual(-1, self.safety.safety_fwd_hook(0, 0x45))


class TestTeslaLegacyHW1CruiseState(unittest.TestCase):
  # DI_cruiseState is a 4 bit signal; only 2, 3, 4, 6 and 7 mean the car's cruise is on
  ENGAGED = (2, 3, 4, 6, 7)

  def setUp(self):
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(0)
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(TeslaSafetyFlags.FLAG_HW1)))
    self.safety.init_tests()

  def _cruise(self, state):
    self.assertTrue(self.safety.safety_rx_hook(common.make_msg(0, 0x368, 8, bytes([0, state << 4]) + bytes(6))))

  def test_every_value(self):
    for state in range(16):
      with self.subTest(state=state):
        self._cruise(0)
        self._cruise(state)
        engaged = state in self.ENGAGED
        self.assertEqual(engaged, self.safety.get_cruise_engaged_prev())
        self.assertEqual(engaged, self.safety.get_controls_allowed())

  def test_undefined_values_never_alias_to_engaged(self):
    # 10 used to read as 2 (ENABLED), 11 as STANDSTILL, and so on
    for state in (10, 11, 12, 14, 15):
      with self.subTest(state=state):
        self._cruise(0)
        self._cruise(state)
        self.assertFalse(self.safety.get_controls_allowed())

  def _speed(self, kph):
    raw = int(kph * 100)
    self.assertTrue(self.safety.safety_rx_hook(common.make_msg(0, 0x155, 8, bytes([0, 0, 0, 0, 0, raw >> 8, raw & 0xFF, 0]))))

  def test_moving_follows_speed(self):
    # stopped with cruise off is still standstill, and cruise STANDSTILL alone no longer decides it
    for cruise in (0, 1, 2, 3):
      with self.subTest(cruise=cruise):
        self._cruise(cruise)
        self._speed(0)
        self.assertFalse(self.safety.get_vehicle_moving())
        self._cruise(cruise)
        self.assertFalse(self.safety.get_vehicle_moving())
        self._speed(0.01)
        self.assertTrue(self.safety.get_vehicle_moving())
        self._cruise(cruise)
        self.assertTrue(self.safety.get_vehicle_moving())

  def test_external_panda_moving_follows_cruise(self):
    # the external panda cars read DI_state at 0x256 and get no ESP_B, so cruise STANDSTILL still decides
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy,
                                                     int(TeslaSafetyFlags.FLAG_HW2 | TeslaSafetyFlags.FLAG_EXTERNAL_PANDA)))
    self.safety.init_tests()
    for cruise, moving in ((3, False), (2, True), (3, False), (0, True)):
      with self.subTest(cruise=cruise):
        self.assertTrue(self.safety.safety_rx_hook(common.make_msg(0, 0x256, 8, bytes([0, cruise << 4]) + bytes(6))))
        self.assertEqual(moving, self.safety.get_vehicle_moving())


class TestTeslaLegacyHW1Summon(unittest.TestCase):
  # real UI_driverAssistControl frames (drive 00001446), the app idle
  REAL = bytes.fromhex("030800006709051a")
  OTHER = bytes.fromhex("0308000067090518")
  NONE, FORWARD, BACKWARD, STOP, PREPARE = range(5)

  def _init_safety(self, param_sp=TeslaSafetyFlagsSP.MADS_STALK, hw=TeslaSafetyFlags.FLAG_HW1, long=True):
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(param_sp)
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(hw | (TeslaSafetyFlags.LONG_CONTROL if long else 0))))
    self.safety.init_tests()
    self.now = 1000000
    self.safety.set_timer(self.now)

  def _setup(self, **kwargs):
    self._init_safety(**kwargs)
    self._gear(1)
    self._speed(0)
    self._real(self.REAL)

  def setUp(self):
    self._setup()

  def _gear(self, gear):
    self.safety.safety_rx_hook(common.make_msg(0, 0x118, 6, bytes([0, gear << 4, 0, 0, 0, 0])))

  def _speed(self, kph):
    raw = int(kph * 100)
    for _ in range(6):
      self.safety.safety_rx_hook(common.make_msg(0, 0x155, 8, bytes([0, 0, 0, 0, 0, raw >> 8, raw & 0xFF, 0])))

  def _real(self, dat):
    self.safety.safety_rx_hook(common.make_msg(0, 0x3E8, 8, dat))

  def _send(self, request, heartbeat=0, real=None, bus=2, edit=None, after=0.1):
    self.now += int(after * 1e6)
    self.safety.set_timer(self.now)
    dat = bytearray(real or self.REAL)
    dat[0] = (dat[0] & 0xF3) | (heartbeat << 2)
    dat[3] = (dat[3] & 0x0F) | (request << 4)
    if edit is not None:
      dat[edit[0]] ^= edit[1]
    return self.safety.safety_tx_hook(common.make_msg(bus, 0x3E8, 8, bytes(dat)))

  def _forwarded(self):
    return self.safety.safety_fwd_hook(0, 0x3E8) == 2

  def test_whole_summon(self):
    for long in (True, False):
      for auto_height in (0, TeslaSafetyFlagsSP.AUTO_HEIGHT):
        with self.subTest(long=long, auto_height=auto_height):
          self._setup(long=long, param_sp=TeslaSafetyFlagsSP.MADS_STALK | auto_height)
          self.assertTrue(self._forwarded())
          for i in range(10):
            self.assertTrue(self._send(self.PREPARE, i % 4))
            self.assertFalse(self._forwarded())
          self.assertTrue(self._send(self.FORWARD))
          self._gear(4)
          self._speed(2)
          for i in range(50):
            self.assertTrue(self._send(self.NONE, i % 4))
          self.assertTrue(self._send(self.STOP))
          self.now += 300000
          self.safety.set_timer(self.now)
          self._real(self.REAL)
          self.assertTrue(self._forwarded())

  def test_start_only_parked(self):
    for request in (self.FORWARD, self.BACKWARD, self.PREPARE):
      for gear in (0, 2, 3, 4, 7):
        with self.subTest(request=request, gear=gear):
          self._gear(gear)
          self.assertFalse(self._send(request))
      self._gear(1)
      self._speed(1)
      self.assertFalse(self._send(request))
      self._speed(0)
      self.assertTrue(self._send(request))

  def test_not_while_engaged(self):
    for setter in (self.safety.set_controls_allowed, self.safety.set_controls_allowed_lateral):
      self._setup()
      self.assertTrue(self._send(self.PREPARE))
      setter(True)
      for request in (self.NONE, self.FORWARD, self.BACKWARD, self.PREPARE):
        self.assertFalse(self._send(request))
      self.assertTrue(self._send(self.STOP))
      setter(False)

  def test_heartbeat_needs_a_running_summon(self):
    self.assertFalse(self._send(self.NONE))
    self.assertTrue(self._send(self.PREPARE))
    self.assertTrue(self._send(self.NONE))
    self.assertFalse(self._send(self.NONE, after=0.31))

  def test_time_limit(self):
    self.assertTrue(self._send(self.FORWARD))
    self._gear(4)
    for _ in range(448):
      self.assertTrue(self._send(self.NONE))
    self.assertFalse(all(self._send(self.NONE) for _ in range(3)))
    self.assertTrue(self._send(self.STOP))

  def test_must_copy_the_real_frame(self):
    for byte in range(8):
      for bit in range(8):
        if (byte == 0 and bit in (2, 3)) or (byte == 3 and bit >= 4):
          continue
        self.assertFalse(self._send(self.PREPARE, edit=(byte, 1 << bit)), (byte, bit))
    self._real(self.OTHER)
    self.assertFalse(self._send(self.PREPARE))
    self.assertTrue(self._send(self.PREPARE, real=self.OTHER))

  def test_unknown_requests(self):
    self.assertTrue(self._send(self.PREPARE))
    for request in range(5, 16):
      self.assertFalse(self._send(request))

  def test_the_app_comes_first(self):
    real = bytearray(self.REAL)
    real[3] |= self.FORWARD << 4
    self._real(bytes(real))
    for request in (self.NONE, self.FORWARD, self.BACKWARD, self.PREPARE):
      self.assertFalse(self._send(request))

  def test_not_before_a_real_frame(self):
    self._init_safety()
    self._gear(1)
    self._speed(0)
    self.assertFalse(self._send(self.PREPARE))

  def test_only_bus_2_and_hw1_with_the_stalk_flag(self):
    for bus in (0, 1):
      self.assertFalse(self._send(self.PREPARE, bus=bus))
    self._setup(param_sp=0)
    self.assertFalse(self._send(self.PREPARE))
    self._setup(hw=TeslaSafetyFlags.FLAG_HW2)
    self.assertFalse(self._send(self.PREPARE))


class TestTeslaLegacyHW1AutoHeight(unittest.TestCase):
  # real UI_rideHeightRequest frames from a Model S HW1 (2026-12-21), the screen idle
  REAL = [bytes.fromhex(h) for h in ("405b306844038000", "405b30684400f600")]
  GEAR_P, GEAR_R, GEAR_N, GEAR_D = 1, 2, 3, 4
  FLAGS_SP = TeslaSafetyFlagsSP.MADS_STALK | TeslaSafetyFlagsSP.AUTO_HEIGHT

  def _init_safety(self, param_sp=FLAGS_SP, hw=TeslaSafetyFlags.FLAG_HW1, long=False):
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(param_sp)
    flags = hw | (TeslaSafetyFlags.LONG_CONTROL if long else 0)
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(flags)))
    self.safety.init_tests()

  def setUp(self):
    self._init_safety()
    self._gear(self.GEAR_P)
    self._speed(0)
    self._real(self.REAL[0])

  def _gear(self, gear):
    self.safety.safety_rx_hook(common.make_msg(0, 0x118, 6, bytes([0, gear << 4, 0, 0, 0, 0])))

  def _speed(self, kph):
    raw = int(kph * 100)
    self.safety.safety_rx_hook(common.make_msg(0, 0x155, 8, bytes([0, 0, 0, 0, 0, raw >> 8, raw & 0xFF, 0])))

  def _gas(self, pressed):
    self.safety.safety_rx_hook(common.make_msg(0, 0x108, 8, bytes([0] * 6 + [100 if pressed else 0, 0])))

  def _real(self, dat):
    self.safety.safety_rx_hook(common.make_msg(0, 0x308, 8, dat))

  def _request(self, level, real=None, bus=0, edit=None):
    dat = bytearray(real or self.REAL[0])
    dat[0] = 0x40 + level
    if edit:
      edit(dat)
    return common.make_msg(bus, 0x308, 8, bytes(dat))

  def _tx(self, msg):
    return self.safety.safety_tx_hook(msg)

  def test_request_in_park(self):
    for level in (1, 2, 3, 4):
      with self.subTest(level=level):
        self._real(self.REAL[0])
        self.assertTrue(self._tx(self._request(level)))

  def test_request_in_drive_at_standstill(self):
    self._gear(self.GEAR_D)
    self.assertTrue(self._tx(self._request(2)))
    self._gas(True)
    self._real(self.REAL[0])
    self.assertFalse(self._tx(self._request(2)))

  def test_not_in_reverse_or_neutral(self):
    for gear in (self.GEAR_R, self.GEAR_N, 0, 7):
      with self.subTest(gear=gear):
        self._gear(gear)
        self._real(self.REAL[0])
        self.assertFalse(self._tx(self._request(1)))

  def test_not_moving(self):
    self._speed(1)
    self._real(self.REAL[0])
    self.assertFalse(self._tx(self._request(1)))

  def test_not_while_engaged(self):
    self.safety.set_controls_allowed(True)
    self.assertFalse(self._tx(self._request(1)))
    self.safety.set_controls_allowed(False)
    self.safety.set_controls_allowed_lateral(True)
    self._real(self.REAL[0])
    self.assertFalse(self._tx(self._request(1)))

  def test_only_real_levels(self):
    for byte0 in (0x00, 0x40, 0x45, 0x47, 0x41 | 0x80, 0x31, 0xFF):
      with self.subTest(byte0=byte0):
        self._real(self.REAL[0])
        self.assertFalse(self._tx(self._request(0, edit=lambda d, b=byte0: d.__setitem__(0, b))))

  def test_must_copy_a_real_frame(self):
    for byte in range(1, 8):
      with self.subTest(byte=byte):
        self._real(self.REAL[0])
        self.assertFalse(self._tx(self._request(1, edit=lambda d, i=byte: d.__setitem__(i, d[i] ^ 0x01))))
    # either of the two latest real frames
    self._real(self.REAL[1])
    self.assertTrue(self._tx(self._request(1, real=self.REAL[0])))
    self.assertTrue(self._tx(self._request(1, real=self.REAL[1])))

  def test_not_while_the_driver_taps(self):
    tap = bytearray(self.REAL[0])
    tap[0] = 0x42
    self._real(bytes(tap))
    self.assertFalse(self._tx(self._request(1)))

  def test_rate_limited_per_real_frame(self):
    for _ in range(8):
      self.assertTrue(self._tx(self._request(1)))
    self.assertFalse(self._tx(self._request(1)))
    self._real(self.REAL[0])
    self.assertTrue(self._tx(self._request(1)))

  def test_no_real_frame_yet(self):
    self._init_safety()
    self._gear(self.GEAR_P)
    self._speed(0)
    self.assertFalse(self._tx(self._request(1)))

  def test_only_bus_0(self):
    self.assertFalse(self._tx(self._request(1, bus=2)))

  def test_openpilot_longitudinal(self):
    self._init_safety(long=True)
    self._gear(self.GEAR_P)
    self._speed(0)
    self._real(self.REAL[0])
    self.assertTrue(self._tx(self._request(1)))

  def test_off_without_the_flag_or_on_other_cars(self):
    for param_sp, hw in ((TeslaSafetyFlagsSP.MADS_STALK, TeslaSafetyFlags.FLAG_HW1),
                         (TeslaSafetyFlagsSP.AUTO_HEIGHT, TeslaSafetyFlags.FLAG_HW1),  # needs the HW1 stalk scheme too
                         (self.FLAGS_SP, TeslaSafetyFlags.FLAG_HW2)):
      with self.subTest(param_sp=param_sp, hw=hw):
        self._init_safety(param_sp, hw)
        self._gear(self.GEAR_P)
        self._speed(0)
        self._real(self.REAL[0])
        self.assertFalse(self._tx(self._request(1)))

  def test_screen_frame_reaches_the_car(self):
    self.assertNotEqual(-1, self.safety.safety_fwd_hook(0, 0x308))


if __name__ == "__main__":
  unittest.main()
