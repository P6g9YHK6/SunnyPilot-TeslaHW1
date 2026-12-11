#!/usr/bin/env python3
import unittest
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


class TestTeslaLegacyHW1MadsStalk(unittest.TestCase):
  STALK_IDLE, STALK_FWD, STALK_RWD = 0, 1, 2
  UNAVAILABLE, NOT_PRESSED, PRESSED = -1, 0, 1

  def _init_safety(self, param_sp, hw=TeslaSafetyFlags.FLAG_HW1):
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(param_sp)
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(hw)))
    self.safety.init_tests()
    self.safety.set_mads_button_press(self.UNAVAILABLE)
    self.safety.set_mads_params(True, False, False)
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
    dat[4] = hands_on_level << 6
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



class TestTeslaLegacyHW1SetSpeedFollow(unittest.TestCase):
  REAL = [bytes.fromhex(h) for h in ("40850400000002b8", "4085040000001275", "408504000000223f", "40850400000032f2")]
  UP_5, DN_5, UP_1, DN_1 = 4, 8, 16, 32

  def _init_safety(self, param_sp=TeslaSafetyFlagsSP.MADS_STALK | TeslaSafetyFlagsSP.SET_SPEED_FOLLOW, hw=TeslaSafetyFlags.FLAG_HW1):
    self.safety = libsafety_py.libsafety
    self.safety.set_current_safety_param_sp(param_sp)
    self.assertEqual(0, self.safety.set_safety_hooks(CarParams.SafetyModel.teslaLegacy, int(hw | TeslaSafetyFlags.LONG_CONTROL)))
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


if __name__ == "__main__":
  unittest.main()
