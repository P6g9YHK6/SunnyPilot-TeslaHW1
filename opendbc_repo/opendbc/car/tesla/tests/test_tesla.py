import math
import re
import unittest
from types import SimpleNamespace

from opendbc.car import gen_empty_fingerprint
from opendbc.can import CANPacker
from opendbc.can.parser import CANParser
from opendbc.car.structs import CarParams, CarParamsSP, CarState, CarStateSP as CarStateSP_
from opendbc.car.tesla.interface import CarInterface
from opendbc.car.tesla.fingerprints import FW_VERSIONS
from opendbc.car.tesla.radar_interface import RADAR_START_ADDR
from opendbc.car.tesla.values import CAR, LEGACY_CARS, TeslaSafetyFlags
from opendbc.sunnypilot.car.tesla.carstate_ext import CarStateExt
from opendbc.sunnypilot.car.tesla.ap_status_relay import ApStatusRelay, ap_status_checksum
from opendbc.sunnypilot.car.tesla.autopilot_off_relay import AUTOPILOT_OFF_SIGNALS, AutopilotOffRelay, das_status2_checksum
from opendbc.sunnypilot.car.tesla.values import TeslaFlagsSP, TeslaSafetyFlagsSP
from opendbc.sunnypilot.car.tesla.auto_height import AutoHeight, REQUEST_COPIES, heights_from_params
from opendbc.sunnypilot.car.tesla.body_info import BodyInfo, country_code, picked_height
from opendbc.sunnypilot.car.tesla.steer_handover import EASE_FRAMES, EASE_START, PUSH_FRAMES, QUIET_FRAMES, STEADY_FRAMES, SteerHandover

Ecu = CarParams.Ecu

# Fields prefixed unknown_* we observe structurally but don't know the meaning of.
# Only `platform` has evidence-backed semantic meaning (matches car_model in FW_VERSIONS).
#
# unknown_prefix is everything before the comma; we don't split it because we don't know what its
# parts mean, but observed shape is: <family>_<package>_<triplet> (<build>), e.g.
#   TeMYG4 _ Main     _ 0.0.0 (78)     or     TeM3 _ SP_XP002p2 _ 0.0.0 (23)
#   family   package    triplet build           family  package    triplet build
#
# After the comma, the version string decomposes into:
#   platform             : E/Y/X = car model (Model 3 / Y / X). The only field with known meaning.
#   variant_code         : differentiator WITHIN a platform — hardware/trim/calibration bits packed
#                          into <digit?><letters?><3-digit series>, e.g. '4HP015', '4003', 'L014',
#                          'PR003'. We don't fully know what the parts mean individually, but the
#                          whole string identifies a specific variant within the car model.
#   software_major/minor : numeric components after the first '.' — conventional release numbers.
#                          minor is optional (e.g. 'E4S014.27' has no minor).
#
# Suspected (not confirmed): for M3/MY, `TeM3_*` outer + no-leading-digit variant_code == HW3, and
# `TeMYG4_*` outer + leading-'4' variant_code == HW4 (the 'G4' in TeMYG4 likely denotes Gen 4).
#
# Example full parse of 'TeMYG4_Main_0.0.0 (78),E4HP015.05.0':
#   unknown_prefix='TeMYG4_Main_0.0.0 (78)'
#   platform=E  variant_code=4HP015  software_major=05  software_minor=0
FW_RE = re.compile(
  rb'^(?P<unknown_prefix>.+),' +
  rb'(?P<platform>[EYX])' +
  rb'(?P<variant_code>\d?[A-Z]*\d{3})' +
  rb'\.(?P<software_major>\d+)' +
  rb'(?:\.(?P<software_minor>\d+))?$'
)

PLATFORM_TO_CAR = {
  b'E': CAR.TESLA_MODEL_3,
  b'Y': CAR.TESLA_MODEL_Y,
  b'X': CAR.TESLA_MODEL_X,
}


class TestTeslaFingerprint(unittest.TestCase):
  def test_fw_platform_code(self):
    # Every EPS FW must parse and its platform letter must match the car it's filed under.
    # Legacy (HW1/HW2/HW3) EPS FW is raw/binary, not the modern comma-separated format below.
    # TESLA_MODEL_S uses its own 'S'-prefixed FW convention (e.g. 'SPP003.6.0'), outside the
    # E/Y/X platform-letter scheme this regex validates for the cars upstream defines.
    for car_model, ecus in FW_VERSIONS.items():
      if car_model in LEGACY_CARS or car_model == CAR.TESLA_MODEL_S:
        continue
      for fw in ecus.get((Ecu.eps, 0x730, None), []):
        m = FW_RE.match(fw)

        assert m is not None, f"Unparsable FW: {fw}"
        assert PLATFORM_TO_CAR[m['platform']] == car_model, f"Platform letter {m['platform']!r} != {car_model.value}: {fw}"

  def test_radar_detection(self):
    # Test radar availability detection for cars with radar DBC defined
    for radar in (True, False):
      fingerprint = gen_empty_fingerprint()
      if radar:
        fingerprint[1][RADAR_START_ADDR] = 8
      CP = CarInterface.get_params(CAR.TESLA_MODEL_3, fingerprint, [], False, False, False)
      assert CP.radarUnavailable != radar

  def test_no_radar_car(self):
    # Model X doesn't have radar DBC defined, should always be unavailable
    for radar in (True, False):
      fingerprint = gen_empty_fingerprint()
      if radar:
        fingerprint[1][RADAR_START_ADDR] = 8
      CP = CarInterface.get_params(CAR.TESLA_MODEL_X, fingerprint, [], False, False, False)
      assert CP.radarUnavailable  # Always unavailable since no radar DBC


class TestMadsStalk(unittest.TestCase):
  def _params_sp(self, candidate, seen_addrs):
    fingerprint = gen_empty_fingerprint()
    fingerprint[0] = {addr: 8 for addr in seen_addrs}
    CP = CarInterface.get_non_essential_params(candidate)
    return CarInterface._get_params_sp(CP, CarParamsSP(), candidate, fingerprint, [], False, False, False)

  def test_flag_only_on_hw1(self):
    for candidate, addrs, expected in ((CAR.TESLA_MODEL_S_HW1, {0x45}, True), (CAR.TESLA_MODEL_X_HW1, {0x45}, True),
                                       (CAR.TESLA_MODEL_S_HW1, set(), True), (CAR.TESLA_MODEL_S_HW2, {0x45}, False),
                                       (CAR.TESLA_MODEL_Y, {0x45}, False)):
      with self.subTest(candidate=candidate, addrs=addrs):
        ret = self._params_sp(candidate, addrs)
        self.assertEqual(expected, bool(ret.flags & TeslaFlagsSP.MADS_STALK))
        self.assertEqual(expected, bool(ret.safetyParam & TeslaSafetyFlagsSP.MADS_STALK))

  def test_button_events(self):
    CP_SP = CarParamsSP()
    CP_SP.flags = TeslaFlagsSP.MADS_STALK.value
    ext = CarStateExt(CarParams(), CP_SP)

    def step(lever, cruise_enabled=False, side_button=1):
      ret = CarState()
      ret.cruiseState.enabled = cruise_enabled
      parser = SimpleNamespace(vl={"STW_ACTN_RQ": {"SpdCtrlLvr_Stat": lever, "VSL_Enbl_Rq": side_button}})
      return [(be.type, be.pressed) for be in ext.update_mads_stalk(ret, parser)]

    lkas, cancel = CarState.ButtonEvent.Type.lkas, CarState.ButtonEvent.Type.cancel
    self.assertEqual([], step(0))

    # a pull with cruise off only engages cruise, also once cruise comes on with the stalk still pulled
    self.assertEqual([], step(2))
    self.assertEqual([], step(2, cruise_enabled=True))
    self.assertEqual([], step(0, cruise_enabled=True))

    # a new pull with cruise on turns steering on
    self.assertEqual([(lkas, True)], step(2, cruise_enabled=True))
    self.assertEqual([], step(2, cruise_enabled=True))
    self.assertEqual([(lkas, False)], step(0, cruise_enabled=True))

    # the side button flips its bit on every press: one short press each time, cruise on or off
    for cruise_enabled, side_button in ((False, 0), (False, 1), (True, 0)):
      self.assertEqual([(lkas, True)], step(0, cruise_enabled, side_button))
      self.assertEqual([(lkas, False)], step(0, cruise_enabled, side_button))

    # pushing away is cancel (everything off), cruise on or off
    for cruise_enabled in (False, True):
      self.assertEqual([(cancel, True)], step(1, cruise_enabled, side_button=0))
      self.assertEqual([], step(1, cruise_enabled, side_button=0))
      self.assertEqual([(cancel, False)], step(0, cruise_enabled, side_button=0))

    # speed up/down are neither
    for lever in (4, 8, 16, 32):
      self.assertEqual([], step(lever, cruise_enabled=True, side_button=0))

  def test_side_button_starting_value_is_not_a_press(self):
    for side_button in (0, 1):
      ext = CarStateExt(CarParams(), CarParamsSP())
      ret = CarState()
      self.assertEqual([], ext.update_mads_stalk(ret, SimpleNamespace(vl={"STW_ACTN_RQ": {"SpdCtrlLvr_Stat": 0, "VSL_Enbl_Rq": side_button}})))

  def test_events_survive_with_set_speed_follow(self):
    # carState is a capnp builder: both stalk features add events and none may come out blank
    CP_SP = CarParamsSP()
    CP_SP.flags = TeslaFlagsSP.MADS_STALK.value | TeslaFlagsSP.SET_SPEED_FOLLOW.value
    ext = CarStateExt(CarParams(), CP_SP)

    def step(lever, side_button=1):
      ret = CarState()
      ret.cruiseState.enabled = True
      parser = SimpleNamespace(vl={"STW_ACTN_RQ": {"SpdCtrlLvr_Stat": lever, "VSL_Enbl_Rq": side_button}},
                               ts_nanos={"STW_ACTN_RQ": {"MC_STW_ACTN_RQ": 0}})
      ext.update_button_events(ret, parser, [])
      return [(be.type, be.pressed) for be in ret.buttonEvents]

    lkas, cancel, accel = (CarState.ButtonEvent.Type.lkas, CarState.ButtonEvent.Type.cancel,
                           CarState.ButtonEvent.Type.accelCruise)
    self.assertEqual([], step(0))
    self.assertEqual([(lkas, True)], step(2))
    self.assertEqual([(lkas, False)], step(0))
    self.assertEqual([(lkas, True)], step(0, side_button=0))
    self.assertEqual([(lkas, False), (accel, True)], step(4, side_button=0))
    self.assertEqual([(cancel, True), (accel, False)], step(1, side_button=0))


class TestHW1Longitudinal(unittest.TestCase):
  def _params(self, candidate, alpha_long):
    return CarInterface.get_params(candidate, gen_empty_fingerprint(), [], alpha_long, False, False)

  def test_hw1_follows_alpha_long_toggle(self):
    for candidate in (CAR.TESLA_MODEL_S_HW1, CAR.TESLA_MODEL_X_HW1):
      for alpha_long in (True, False):
        with self.subTest(candidate=candidate, alpha_long=alpha_long):
          CP = self._params(candidate, alpha_long)
          self.assertTrue(CP.alphaLongitudinalAvailable)
          self.assertEqual(alpha_long, CP.openpilotLongitudinalControl)
          self.assertEqual(alpha_long, bool(CP.safetyConfigs[0].safetyParam & TeslaSafetyFlags.LONG_CONTROL))

  def test_other_legacy_cars_stay_openpilot_long(self):
    for candidate in (CAR.TESLA_MODEL_S_HW2, CAR.TESLA_MODEL_S_HW3, CAR.TESLA_MODEL_X_HW2):
      self.assertTrue(self._params(candidate, False).openpilotLongitudinalControl)


class TestCarGps(unittest.TestCase):
  NOW = 100_000_000_000
  LAT, LON = 46.5, 6.5

  def _parser(self, position_age=0.5, heading_age=0.5, lat=LAT, lon=LON):
    def ts(age):
      return 0 if age is None else self.NOW - int(age * 1e9)
    return SimpleNamespace(_last_update_nanos=self.NOW,
                           ts_nanos={"MCU_locationStatus": {"MCU_latitude": ts(position_age)}, "UI_gpsVehicleSpeed": {"UI_gpsVehicleHeading": ts(heading_age)}},
                           vl={"MCU_locationStatus": {"MCU_latitude": lat, "MCU_longitude": lon, "MCU_gpsAccuracy": 3.2},
                               "UI_gpsVehicleSpeed": {"UI_gpsVehicleHeading": 123.5}})

  def _update(self, **kwargs):
    ret_sp = CarStateSP_()
    CarStateExt.update_car_gps(ret_sp, self._parser(**kwargs))
    return ret_sp

  def test_fresh_position(self):
    ret = self._update()
    self.assertTrue(ret.carGpsValid)
    self.assertEqual((self.LAT, self.LON, 123.5, 3.2), (ret.carGpsLatitude, ret.carGpsLongitude, ret.carGpsBearing, ret.carGpsAccuracy))

  def test_position_rejected(self):
    for kwargs in ({"position_age": None}, {"position_age": 3.5}, {"lat": 0., "lon": 0.}, {"lat": 134.2}, {"lon": 268.4}):
      with self.subTest(**kwargs):
        self.assertFalse(self._update(**kwargs).carGpsValid)

  def test_stale_heading_keeps_position(self):
    for age in (None, 3.5):
      with self.subTest(age=age):
        ret = self._update(heading_age=age)
        self.assertTrue(ret.carGpsValid)
        self.assertEqual(-1., ret.carGpsBearing)

  def test_chassis_messages_only_on_hw1(self):
    # car GPS and the body readouts (with the parking sensors) on both HW1 cars, nothing on the others
    for candidate, count in ((CAR.TESLA_MODEL_S_HW1, 9), (CAR.TESLA_MODEL_X_HW1, 9), (CAR.TESLA_MODEL_S_HW2, 0)):
      self.assertEqual(count, len(CarStateExt.get_chassis_messages(CarInterface.get_non_essential_params(candidate))))


class TestBlindSpots(unittest.TestCase):
  # real frames from a Model S HW1: nothing around, and parked with a car on the left only (front left corner 100 cm)
  FRONT_CLEAR = "f4e9d3a74f9f3e93"
  REAR_CLEAR = "f4e9d3a74f9f3eb3"
  FRONT_CAR_LEFT = "64e8d3a74f9f7e42"
  FRAME_NS = 40_000_000  # the sensors send at about 25Hz

  def setUp(self):
    from opendbc.can import CANPacker, CANParser
    self.CP = CarInterface.get_non_essential_params(CAR.TESLA_MODEL_S_HW1)
    self.ext = CarStateExt(self.CP, CarParamsSP())
    self.parser = CANParser("tesla_can", CarStateExt.get_chassis_messages(self.CP), 0)
    self.packer = CANPacker("tesla_can")
    self.t = 1_000_000_000

  def _frame(self, msg, cm=None):
    values = {s: 500 for s in self.parser.vl[msg] if not s.endswith(("Counter", "Checksum"))}
    values.update(cm or {})
    return self.packer.make_can_msg(msg, 0, values)

  def _step(self, frames=None, dt_ns=FRAME_NS):
    self.t += dt_ns
    frames = frames if frames is not None else [self._frame("PARK_sdiFront"), self._frame("PARK_sdiRear")]
    self.parser.update([(self.t, [(f[0], bytes(f[1]), f[2]) for f in frames])])
    ret = CarState()
    self.ext.update_blind_spots(ret, self.parser)
    return ret.leftBlindspot, ret.rightBlindspot

  def test_real_frames(self):
    real = lambda addr, h: (addr, bytes.fromhex(h), 0)  # noqa: E731
    self.assertEqual((False, False), self._step([real(0x20E, self.FRONT_CLEAR), real(0x22E, self.REAR_CLEAR)]))
    self.assertEqual(500, self.parser.vl["PARK_sdiFront"]["PARK_sdiFrontLeftCorner"])
    for _ in range(2):
      seen = self._step([real(0x20E, self.FRONT_CAR_LEFT), real(0x22E, self.REAR_CLEAR)])
    self.assertEqual(100, self.parser.vl["PARK_sdiFront"]["PARK_sdiFrontLeftCorner"])
    self.assertEqual((True, False), seen)

  def test_each_side_sensor(self):
    for side, msg, sig in (("left", "PARK_sdiFront", "PARK_sdiFrontLeftCorner"), ("left", "PARK_sdiRear", "PARK_sdiRearLeftCorner"),
                           ("left", "PARK_sdiRear", "PARK_sdiRearLeft"), ("right", "PARK_sdiFront", "PARK_sdiFrontRightCorner"),
                           ("right", "PARK_sdiRear", "PARK_sdiRearRightCorner"), ("right", "PARK_sdiRear", "PARK_sdiRearRight")):
      with self.subTest(sig=sig):
        self.setUp()
        other = "PARK_sdiRear" if msg == "PARK_sdiFront" else "PARK_sdiFront"
        frames = [self._frame(msg, {sig: 150}), self._frame(other)]
        self.assertEqual((False, False), self._step(frames))  # one frame is not enough
        self.assertEqual((side == "left", side == "right"), self._step(frames))

  def test_front_and_middle_sensors_are_not_blind_spots(self):
    middle = {"PARK_sdiFrontLeft": 60, "PARK_sdiFrontLeftCenter": 60, "PARK_sdiFrontRightCenter": 60, "PARK_sdiFrontRight": 60}
    rear_middle = {"PARK_sdiRearRightCenter": 60, "PARK_sdiRearLeftCenter": 60}
    for _ in range(5):
      seen = self._step([self._frame("PARK_sdiFront", middle), self._frame("PARK_sdiRear", rear_middle)])
    self.assertEqual((False, False), seen)

  def test_ignored_readings(self):
    # nothing (500), sensor off (511), too far, not a real reading
    for cm in (500, 511, 301, 0, 19):
      with self.subTest(cm=cm):
        self.setUp()
        for _ in range(5):
          seen = self._step([self._frame("PARK_sdiFront", {"PARK_sdiFrontLeftCorner": cm}), self._frame("PARK_sdiRear")])
        self.assertEqual((False, False), seen)

  def test_one_bad_echo_does_nothing(self):
    self._step([self._frame("PARK_sdiFront", {"PARK_sdiFrontLeftCorner": 120}), self._frame("PARK_sdiRear")])
    for _ in range(5):
      self.assertEqual((False, False), self._step())

  def test_holds_then_clears(self):
    close = [self._frame("PARK_sdiFront", {"PARK_sdiFrontRightCorner": 200}), self._frame("PARK_sdiRear")]
    self._step(close)
    self.assertEqual((False, True), self._step(close))
    self.assertEqual((False, True), self._step(dt_ns=1_400_000_000))  # clear frames, still held
    self.assertEqual((False, False), self._step(dt_ns=200_000_000))

  def test_no_sensor_frames(self):
    self.assertEqual((False, False), self._step([]))  # never received: the parser's zeros must not count
    close = [self._frame("PARK_sdiFront", {"PARK_sdiFrontLeftCorner": 150}), self._frame("PARK_sdiRear")]
    self._step(close)
    self.assertEqual((True, False), self._step(close))
    # the sensors stop: the last close reading doesn't stick
    self.assertEqual((False, False), self._step([], dt_ns=2_000_000_000))
    self.assertEqual((False, False), self._step([], dt_ns=self.FRAME_NS))

  def test_sensors_always_report_the_same_frame_once(self):
    # the parser keeps the last frame between car state updates (100Hz vs 25Hz): it must not count twice
    self._step([self._frame("PARK_sdiFront", {"PARK_sdiFrontLeftCorner": 150}), self._frame("PARK_sdiRear")])
    for _ in range(3):
      self.assertEqual((False, False), self._step([], dt_ns=10_000_000))


class TestHW1Autopark(unittest.TestCase):
  def _cs(self, candidate=CAR.TESLA_MODEL_S_HW1):
    CP = CarInterface.get_params(candidate, gen_empty_fingerprint(), [], True, False, False)
    CP_SP = CarInterface.get_params_sp(CP, candidate, gen_empty_fingerprint(), [], True, False, False)
    return CarInterface.CarState(CP, CP_SP)

  def _run(self, cs, frames):
    # frames: (steer type, acc state, car cruise on); returns what openpilot sees as cruise on
    out = []
    for steer_type, acc_state, cruise in frames:
      cs.update_hw1_autopark(steer_type, acc_state, cruise)
      out.append(cruise and not cs.autopark)
    return out

  def test_real_autopark(self):
    # drive 000013b1 seg 43: angle steering, then APC_BACKWARD, then the car reports cruise on, forward, pause, abort
    frames = [(0, 4, False), (1, 4, False), (1, 5, False), (1, 5, True), (1, 6, True), (1, 5, True), (1, 9, True),
              (1, 9, False), (1, 8, False), (0, 8, False), (0, 4, False), (0, 4, True)]
    self.assertEqual([False] * 11 + [True], self._run(self._cs(), frames))

  def test_real_completed_autopark(self):
    # drive 000013c7 seg 4: the ECU is done (APC_COMPLETE) while cruise stays on until the car is in Park
    cs = self._cs()
    frames = [(0, 4, False), (1, 5, False), (1, 5, True), (1, 6, True), (0, 7, True), (0, 7, True), (0, 7, False)]
    self.assertEqual([False] * 7, self._run(cs, frames))
    self.assertFalse(cs.autopark)
    # the driver engaging afterwards counts again
    self.assertEqual([True], self._run(cs, [(0, 4, True)]))

  def test_not_started_while_cruising(self):
    cs = self._cs()
    self.assertEqual([True, True, True], self._run(cs, [(0, 4, True), (1, 5, True), (1, 6, True)]))
    self.assertFalse(cs.autopark)

  def test_normal_driving_unchanged(self):
    cs = self._cs()
    for acc_state in (0, 3, 4, 7, 8, 10, 13, 15):
      self.assertEqual([False, True], self._run(cs, [(0, acc_state, False), (0, acc_state, True)]))
      self.assertEqual([False], self._run(cs, [(3, acc_state, False)]))

  def test_both_hw1_cars(self):
    for candidate in (CAR.TESLA_MODEL_S_HW1, CAR.TESLA_MODEL_X_HW1):
      self.assertEqual([False, False], self._run(self._cs(candidate), [(1, 5, False), (1, 5, True)]))


class TestHW1ApStatus(unittest.TestCase):
  REAL = {"DAS_laneDepartureWarning": 4, "DAS_sideCollisionWarning": 2, "DAS_statusCounter": 9, "DAS_fusedSpeedLimit": 80,
          "DAS_blindSpotRearRight": 1, "DAS_forwardCollisionWarning": 1, "DAS_sideCollisionInhibit": 0, "DAS_csaState": 2,
          "autopilotStatus": 3, "DAS_autopilotHandsOnState": 2, "DAS_autoparkReady": 1, "DAS_statusChecksum": 0}

  def setUp(self):
    self.packer = CANPacker("tesla_can")
    self.relay = ApStatusRelay(self.packer)

  def _cs(self, ts, lane=4, side=2, autopark=False, stock_lkas=False):
    return SimpleNamespace(ap_status={**self.REAL, "DAS_laneDepartureWarning": lane, "DAS_sideCollisionWarning": side},
                           ap_status_ts=ts, autopark=autopark, out=SimpleNamespace(stockLkas=stock_lkas))

  def _bytes(self, lane, side):
    values = {**self.REAL, "DAS_laneDepartureWarning": lane, "DAS_sideCollisionWarning": side}
    dat = bytearray(self.packer.make_can_msg("AutopilotStatus", 0, values)[1])
    dat[7] = ap_status_checksum(dat)
    return bytes(dat)

  def test_alarm_cleared_while_steering(self):
    (addr, dat, bus), = self.relay.update(self._cs(1), True)
    self.assertEqual((0x399, 0), (addr, bus))
    self.assertEqual(self._bytes(0, 0), dat)

  def test_only_severe_lane_warnings_cleared(self):
    for ts, lane in enumerate((1, 2, 5), start=1):
      (_, dat, _), = self.relay.update(self._cs(ts, lane=lane, side=3), True)
      self.assertEqual(self._bytes(lane, 0), dat)
    (_, dat, _), = self.relay.update(self._cs(9, lane=3, side=0), True)
    self.assertEqual(self._bytes(0, 0), dat)

  def test_unchanged_when_not_steering(self):
    (_, dat, _), = self.relay.update(self._cs(1), False)
    self.assertEqual(self._bytes(4, 2), dat)

  def test_unchanged_while_the_ecu_steers(self):
    for ts, kwargs in enumerate(({"autopark": True}, {"stock_lkas": True}), start=1):
      (_, dat, _), = self.relay.update(self._cs(ts, **kwargs), True)
      self.assertEqual(self._bytes(4, 2), dat)

  def test_once_per_real_frame(self):
    self.assertEqual([], self.relay.update(self._cs(0), True))
    self.assertEqual(1, len(self.relay.update(self._cs(5), True)))
    for _ in range(3):
      self.assertEqual([], self.relay.update(self._cs(5), True))
    self.assertEqual(1, len(self.relay.update(self._cs(6), True)))

  def test_only_on_hw1(self):
    for candidate, expected in ((CAR.TESLA_MODEL_S_HW1, True), (CAR.TESLA_MODEL_X_HW1, True), (CAR.TESLA_MODEL_S_HW2, False),
                                (CAR.TESLA_MODEL_S_HW3, False)):
      CP = CarInterface.get_params(candidate, gen_empty_fingerprint(), [], True, False, False)
      CP_SP = CarInterface.get_params_sp(CP, candidate, gen_empty_fingerprint(), [], True, False, False)
      self.assertEqual(expected, CarInterface(CP, CP_SP).CC.ap_status_relay is not None, candidate)


class TestHW1AutopilotOff(unittest.TestCase):
  # drive 000013ce seg 47: after the second stalk pull, with the failure cleared, and before it
  STATUS2 = {"failed": "ff6100043180f091", "cleared": "ff2100043180f051", "idle": "0020e000308090cc"}
  MATRIX3 = {"failed": "0020000000000000", "cleared": "0000000000000000", "idle": "0000000000000000"}

  def setUp(self):
    self.relay = AutopilotOffRelay(CANPacker("tesla_can"))
    self.parser = CANParser("tesla_can", [(name, math.nan) for name in AUTOPILOT_OFF_SIGNALS], 2)
    self.ts = 0

  def _update(self, state, engaged, autopark=False, stock_lkas=False):
    self.ts += 1_000_000_000
    self.parser.update([(self.ts, [(0x389, bytes.fromhex(self.STATUS2[state]), 2), (0x349, bytes.fromhex(self.MATRIX3[state]), 2)])])
    self.cs = SimpleNamespace(autopark=autopark, out=SimpleNamespace(stockLkas=stock_lkas),
                              autopilot_off_msgs={name: (dict(self.parser.vl[name]), self.parser.ts_nanos[name][signal])
                                                  for name, signal in AUTOPILOT_OFF_SIGNALS.items()})
    return [(addr, dat.hex(), bus) for addr, dat, bus in self.relay.update(self.cs, engaged)]

  def _frames(self, state):
    return [(0x389, self.STATUS2[state], 0), (0x349, self.MATRIX3[state], 0)]

  def test_cleared_while_engaged(self):
    self.assertEqual(self._frames("cleared"), self._update("failed", True))

  def test_unchanged_otherwise(self):
    self.assertEqual(self._frames("idle"), self._update("idle", True))
    self.assertEqual(self._frames("failed"), self._update("failed", False))
    self.assertEqual(self._frames("failed"), self._update("failed", True, autopark=True))
    self.assertEqual(self._frames("failed"), self._update("failed", True, stock_lkas=True))

  def test_stays_cleared_after_disengaging(self):
    self._update("failed", True)
    self.assertEqual(self._frames("cleared"), self._update("failed", False))
    self._update("idle", False)
    self.assertEqual(self._frames("failed"), self._update("failed", False))

  def test_every_bit_is_kept(self):
    for byte in range(8):
      for bit in range(8):
        dat = bytearray(8)
        dat[byte] = 1 << bit
        self.STATUS2 = {"x": bytes(dat[:7] + bytes([das_status2_checksum(dat)])).hex()}
        self.MATRIX3 = {"x": dat.hex()}
        self.assertEqual(self._frames("x"), self._update("x", False))

  def test_once_per_real_frame(self):
    self._update("idle", True)
    self.assertEqual([], self.relay.update(self.cs, True))
    none = SimpleNamespace(autopark=False, out=SimpleNamespace(stockLkas=False), autopilot_off_msgs={n: ({}, 0) for n in AUTOPILOT_OFF_SIGNALS})
    self.assertEqual([], AutopilotOffRelay(CANPacker("tesla_can")).update(none, True))

  def test_only_on_hw1(self):
    for candidate, expected in ((CAR.TESLA_MODEL_S_HW1, True), (CAR.TESLA_MODEL_X_HW1, True), (CAR.TESLA_MODEL_S_HW2, False),
                                (CAR.TESLA_MODEL_S_HW3, False)):
      CP = CarInterface.get_params(candidate, gen_empty_fingerprint(), [], True, False, False)
      CP_SP = CarInterface.get_params_sp(CP, candidate, gen_empty_fingerprint(), [], True, False, False)
      self.assertEqual(expected, CarInterface(CP, CP_SP).CC.autopilot_off_relay is not None, candidate)


class TestHw1SpeedLimit(unittest.TestCase):
  NOW = 100_000_000_000

  def _limit(self, value, units="KPH", age=0.5):
    cp = SimpleNamespace(_last_update_nanos=self.NOW,
                         ts_nanos={"AutopilotStatus": {"DAS_fusedSpeedLimit": 0 if age is None else self.NOW - int(age * 1e9)}},
                         vl={"AutopilotStatus": {"DAS_fusedSpeedLimit": value}})
    return CarStateExt.hw1_speed_limit(cp, units)

  def test_signs(self):
    self.assertAlmostEqual(80 / 3.6, self._limit(80.), places=4)
    self.assertAlmostEqual(120 / 3.6, self._limit(120.), places=4)
    self.assertAlmostEqual(65 * 0.44704, self._limit(65., "MPH"), places=4)

  def test_no_limit(self):
    # NONE (raw 31, 155 scaled), UNKNOWN_SNA (0), the 5 sent while nothing is known, stale, unknown units
    for kwargs in ({"value": 155.}, {"value": 0.}, {"value": 5.}, {"value": 80., "age": 3.5}, {"value": 80., "age": None},
                   {"value": 80., "units": None}):
      with self.subTest(**kwargs):
        self.assertEqual(0., self._limit(**kwargs))

  def test_ap_party_message_only_on_hw1(self):
    hw1 = ["AutopilotStatus", "DAS_status2", "DAS_warningMatrix3"]
    for candidate, names in ((CAR.TESLA_MODEL_S_HW1, hw1), (CAR.TESLA_MODEL_X_HW1, hw1), (CAR.TESLA_MODEL_S_HW2, [])):
      messages = CarStateExt.get_ap_party_messages(CarInterface.get_non_essential_params(candidate))
      self.assertEqual(names, [name for name, _ in messages])
      self.assertTrue(all(math.isnan(freq) for _, freq in messages))  # never a CAN error


class TestSetSpeedFollow(unittest.TestCase):
  # real STW_ACTN_RQ frames from a Model S HW1 (counter 0-3, lever idle)
  REAL = ["40850400000002b8", "4085040000001275", "408504000000223f", "40850400000032f2"]

  def setUp(self):
    from opendbc.can import CANPacker, CANParser
    from opendbc.sunnypilot.car.tesla.set_speed_follow import SetSpeedFollowController
    self.packer = CANPacker("tesla_can")
    self.parser = CANParser("tesla_can", [("STW_ACTN_RQ", float("nan"))], 0)
    self.ctrl = SetSpeedFollowController(self.packer)
    self.ts = 0

  def _real(self, hexdat, lever=None):
    dat = bytearray(bytes.fromhex(hexdat))
    if lever is not None:
      from opendbc.sunnypilot.car.tesla.set_speed_follow import stw_crc
      dat[0] = (dat[0] & 0xC0) | lever
      dat[7] = stw_crc(dat)
    self.ts += 100_000_000
    self.parser.update([(self.ts, [(0x45, bytes(dat), 0)])])
    return dict(self.parser.vl["STW_ACTN_RQ"])

  def _cs(self, stw, set_kph, enabled=True, units="KPH"):
    out = SimpleNamespace(cruiseState=SimpleNamespace(enabled=enabled, speed=set_kph / 3.6))
    return SimpleNamespace(out=out, stw_actn_rq=stw, stw_actn_rq_ts=self.ts, speed_units=units)

  def _icbm(self, target_kph, button="increase"):
    from opendbc.car.structs import IntelligentCruiseButtonManagement as ICBM
    return ICBM(sendButton=getattr(ICBM.SendButtonState, button), vTarget=target_kph / 3.6)

  def test_crc_matches_the_car(self):
    from opendbc.sunnypilot.car.tesla.set_speed_follow import stw_crc
    for h in self.REAL:
      dat = bytes.fromhex(h)
      self.assertEqual(dat[7], stw_crc(dat), h)

  def test_choose_lever(self):
    from opendbc.sunnypilot.car.tesla.set_speed_follow import choose_lever, UP_5, UP_1, DN_5, DN_1
    for set_speed, target, lever in ((50, 80, UP_5), (78, 80, UP_5), (77, 79, UP_1), (53, 60, UP_5), (56, 58, UP_1), (80, 50, DN_5),
                                     (52, 50, DN_5), (57, 50, DN_5), (51, 49, DN_5), (50, 49, DN_1), (49, 48, DN_1), (80, 80, None)):
      self.assertEqual(lever, choose_lever(set_speed, target), (set_speed, target))

  def test_press_copies_the_real_frame(self):
    from opendbc.sunnypilot.car.tesla.set_speed_follow import UP_5, stw_crc
    for h in self.REAL:
      stw = self._real(h)
      addr, dat, bus = self.ctrl.create_press(stw, UP_5)
      real = bytes.fromhex(h)
      self.assertEqual((0x45, 0), (addr, bus))
      self.assertEqual(UP_5, dat[0] & 0x3F)
      self.assertEqual(real[0] & 0xC0, dat[0] & 0xC0)
      self.assertEqual(real[1:6], dat[1:6])
      self.assertEqual(real[6] & 0x0F, dat[6] & 0x0F)
      self.assertEqual(((real[6] >> 4) + 1) % 16, dat[6] >> 4)
      self.assertEqual(stw_crc(dat), dat[7])

  def test_one_press_per_real_frame_then_waits(self):
    stw = self._real(self.REAL[0])
    self.assertEqual(1, len(self.ctrl.update(self._icbm(80), self._cs(stw, 50))))
    self.assertEqual([], self.ctrl.update(self._icbm(80), self._cs(stw, 50)))  # same real frame
    stw = self._real(self.REAL[1])
    self.assertEqual([], self.ctrl.update(self._icbm(80), self._cs(stw, 55)))  # moved, but too soon
    stw = self._real(self.REAL[2])
    self.assertEqual(1, len(self.ctrl.update(self._icbm(80), self._cs(stw, 55))))  # 200 ms after the last press
    stw = self._real(self.REAL[3])
    self.assertEqual([], self.ctrl.update(self._icbm(80), self._cs(stw, 55)))  # waiting for the set speed to move

  def test_gives_up_on_ignored_presses(self):
    sent = 0
    for i in range(80):
      stw = self._real(self.REAL[i % 4])
      sent += len(self.ctrl.update(self._icbm(20, "decrease"), self._cs(stw, 30)))  # below the car's minimum
    self.assertEqual(3, sent)

  def test_no_press_when_driver_or_cruise(self):
    stw = self._real(self.REAL[0], lever=16)  # the driver is pressing up
    self.assertEqual([], self.ctrl.update(self._icbm(80), self._cs(stw, 50)))
    stw = self._real(self.REAL[1])
    self.assertEqual([], self.ctrl.update(self._icbm(80), self._cs(stw, 50, enabled=False)))
    stw = self._real(self.REAL[2])
    self.assertEqual([], self.ctrl.update(self._icbm(80, "none"), self._cs(stw, 50)))
    stw = self._real(self.REAL[3])
    self.assertEqual([], self.ctrl.update(self._icbm(80), self._cs(stw, 50, units=None)))

  def test_mph(self):
    from opendbc.sunnypilot.car.tesla.set_speed_follow import UP_1
    stw = self._real(self.REAL[0])
    # 46 mph set, 47 mph target: one +1
    sends = self.ctrl.update(self._icbm(47 * 1.609344), self._cs(stw, 46 * 1.609344, units="MPH"))
    self.assertEqual(UP_1, sends[0][1][0] & 0x3F)


class TestFollowDistanceDial(unittest.TestCase):
  def test_matches_the_dbc(self):
    from opendbc.sunnypilot.car.tesla.carstate_ext import FOLLOW_DISTANCE
    from opendbc.can import CANDefine
    dv = CANDefine("tesla_can").dv["STW_ACTN_RQ"]["DTR_Dist_Rq"]
    self.assertEqual({raw: f"ACC_DIST_{n}" for raw, n in FOLLOW_DISTANCE.items()}, {k: v for k, v in dv.items() if v != "SNA"})


class TestBodyInfo(unittest.TestCase):
  # laid out like a Model S HW1's (2026-12-21): outside SNA in BODY_R1, so GTW_ESP1 gives it
  FRAMES = {
    0x283: "00000000005c00ff",  # BODY_R1, cabin 23 C
    0x208: "002d000000000000",  # GTW_ESP1, -17.5 C
  }

  def setUp(self):
    self.cp_chassis = CANParser("tesla_can", BodyInfo.get_messages(), 0)
    self.cp_pt = CANParser("tesla_can", [("DI_torque1", math.nan)], 0)
    self.packer = CANPacker("tesla_can")
    self.t = 1_000_000_000

  def _copy(self, frames, dt=0.01):
    self.t += int(dt * 1e9)
    msgs = [(addr, bytes.fromhex(dat) if isinstance(dat, str) else dat, 0) for addr, dat in frames]
    self.cp_chassis.update([(self.t, msgs)])
    self.cp_pt.update([(self.t, msgs)])

  def _pack(self, name, values):
    addr, dat, _ = self.packer.make_can_msg(name, 0, values)
    return addr, dat

  def _body(self, info=None):
    body = CarStateSP_().body
    (info or BodyInfo()).update(body, self.cp_chassis, self.cp_pt)
    return body

  def test_nothing_received(self):
    body = self._body()
    self.assertTrue(body.valid)
    for name in ("cabinTemp", "outsideTemp", "accelPedal", "motorTorque", "motorRpm", "brakeStroke"):
      self.assertTrue(math.isnan(getattr(body, name)), name)
    self.assertFalse(body.configValid)
    self.assertEqual(([], [], 0), (body.parkSensorsFront, body.parkSensorsRear, body.screenHeight))

  def test_temperatures(self):
    self._copy([(0x283, self.FRAMES[0x283]), (0x208, self.FRAMES[0x208])])
    body = self._body()
    self.assertAlmostEqual(23., body.cabinTemp)
    self.assertAlmostEqual(-17.5, body.outsideTemp)
    self._copy([self._pack("BODY_R1", {"AirTemp_Insd": 21.5, "AirTemp_Outsd": 4.})])
    self.assertAlmostEqual(4., self._body().outsideTemp)

  def test_temperatures_sna_and_stale(self):
    self._copy([self._pack("BODY_R1", {"AirTemp_Insd": 63.75, "AirTemp_Outsd": 87.5}), self._pack("GTW_ESP1", {"GTW_ambientTemperature": 87.5})])
    body = self._body()
    self.assertTrue(math.isnan(body.cabinTemp) and math.isnan(body.outsideTemp))
    self._copy([self._pack("BODY_R1", {"AirTemp_Insd": 20.})])
    self._copy([], dt=6.)
    self.assertTrue(math.isnan(self._body().cabinTemp))

  def test_pedal_and_motor(self):
    self._copy([self._pack("DI_torque1", {"DI_pedalPos": 40., "DI_torqueMotor": -20.5, "DI_motorRPM": 3200})])
    body = self._body()
    self.assertAlmostEqual(0.4, body.accelPedal, places=3)
    self.assertEqual((-20.5, 3200.), (body.motorTorque, body.motorRpm))
    self._copy([self._pack("DI_torque1", {"DI_pedalPos": 102., "DI_torqueMotor": -1024., "DI_motorRPM": -32768})])
    body = self._body()
    self.assertTrue(math.isnan(body.accelPedal) and math.isnan(body.motorTorque) and math.isnan(body.motorRpm))

  def test_brake_stroke(self):
    self._copy([self._pack("IBST_status", {"IBST_brakeInputStroke": 12.9})])
    self.assertAlmostEqual(12.9, self._body().brakeStroke, places=1)
    self._copy([self._pack("IBST_status", {"IBST_brakeInputStroke": -0.5})])
    self.assertEqual(0., self._body().brakeStroke)

  def test_configuration(self):
    self._copy([self._pack("GTW_carConfig", {"GTW_airSuspensionInstalled": 1, "GTW_fourWheelDrive": 0, "GTW_rhd": 0, "GTW_country": 0x4348})])
    body = self._body()
    self.assertTrue(body.configValid and body.airSuspension)
    self.assertFalse(body.dualMotor or body.rightHandDrive)
    self.assertEqual("CH", body.country)
    self.assertEqual(("GB", ""), (country_code(0x4742), country_code(0)))

  def test_parking_sensors_left_to_right(self):
    sides = ("LeftCorner", "Left", "LeftCenter", "RightCenter", "Right", "RightCorner")
    front = {f"PARK_sdiFront{s}": 500 for s in sides}
    rear = {f"PARK_sdiRear{s}": 500 for s in sides}
    front["PARK_sdiFrontLeftCorner"] = 100
    rear["PARK_sdiRearRightCorner"] = 199
    self._copy([self._pack("PARK_sdiFront", front), self._pack("PARK_sdiRear", rear)])
    body = self._body()
    self.assertEqual([100, 500, 500, 500, 500, 500], body.parkSensorsFront)
    self.assertEqual([500, 500, 500, 500, 500, 199], body.parkSensorsRear)

  def test_ride_height_tap_is_kept(self):
    info = BodyInfo()
    self._copy([self._pack("UI_rideHeightRequest", {"UI_rideHeightByte0": 0x40})])
    self.assertEqual(0, self._body(info).screenHeight)
    self._copy([self._pack("UI_rideHeightRequest", {"UI_rideHeightByte0": 0x44})])
    self.assertEqual(4, self._body(info).screenHeight)
    self._copy([self._pack("UI_rideHeightRequest", {"UI_rideHeightByte0": 0x40})])
    self.assertEqual(4, self._body(info).screenHeight)
    self.assertEqual([0, 1, 2, 3, 4, 0, 0, 0, 0], [picked_height(b) for b in (0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x00, 0x47, 0xC1)])


class TestAutoHeight(unittest.TestCase):
  REAL = bytes.fromhex("405b306844038000")
  G = CarState.GearShifter

  def setUp(self):
    self.ah = AutoHeight()
    self.copies_sent = []

  def _run(self, gear, frames=1, v=0., gas=False, engaged=False, screen_frame=REAL, age=0.05, screen_first_bytes=None, park=1, drive=2):
    for _ in range(frames):
      self.copies_sent += self.ah.update(gear, v, gas, engaged, screen_frame, age, screen_first_bytes or [], park, drive)

  def test_no_request_on_start_in_park(self):
    self._run(self.G.park, 300)
    self.assertEqual([], self.copies_sent)

  def test_park_burst(self):
    self._run(self.G.drive, 10)
    self._run(self.G.park, 400)
    self.assertEqual(REQUEST_COPIES, len(self.copies_sent))
    self.assertTrue(all(addr == 0x308 and dat == bytes([0x41]) + self.REAL[1:] and bus == 0 for addr, dat, bus in self.copies_sent))
    self.assertIn("Asked for Low after the shift into Park", self.ah.result)
    self.assertEqual(1, self.ah.height)

  def test_burst_is_50hz(self):
    self._run(self.G.drive)
    self._run(self.G.park, 20)
    self.assertEqual(10, len(self.copies_sent))

  def test_drive_burst_from_park(self):
    self._run(self.G.park, 10)
    self._run(self.G.drive, 400)
    self.assertEqual(REQUEST_COPIES, len(self.copies_sent))
    self.assertTrue(all(dat[0] == 0x42 for _, dat, _ in self.copies_sent))

  def test_drive_not_after_reverse_or_moving(self):
    self._run(self.G.park, 10)
    self._run(self.G.reverse, 10)
    self._run(self.G.drive, 300)
    self.assertEqual([], self.copies_sent)
    self.setUp()
    self._run(self.G.park, 10)
    self._run(self.G.neutral, 10, v=1.)
    self._run(self.G.drive, 300)
    self.assertEqual([], self.copies_sent)

  def test_neutral_keeps_drive_armed(self):
    self._run(self.G.park, 10)
    self._run(self.G.neutral, 50)
    self._run(self.G.drive, 300)
    self.assertEqual(REQUEST_COPIES, len(self.copies_sent))

  def test_skipped(self):
    for kwargs in ({"engaged": True}, {"v": 0.5}, {"gas": True}, {"screen_frame": None}, {"age": 1.},
                   {"screen_frame": bytes.fromhex("425b306844038000")}, {"screen_first_bytes": [0x43]}, {"drive": 0}):
      with self.subTest(**{k: str(v) for k, v in kwargs.items()}):
        self.setUp()
        self._run(self.G.park, 10)
        self._run(self.G.drive, 300, **kwargs)
        self.assertEqual([], self.copies_sent)
        self.assertIn("Shift into Drive", self.ah.result)

  def test_gas_only_matters_in_drive(self):
    self._run(self.G.drive)
    self._run(self.G.park, 300, gas=True)
    self.assertEqual(REQUEST_COPIES, len(self.copies_sent))

  def test_stops(self):
    for gear, kwargs, why in ((self.G.reverse, {}, "left Park"), (self.G.park, {"screen_first_bytes": [0x42]}, "driver picked"),
                              (self.G.park, {"engaged": True}, "engaged"), (self.G.park, {"v": 0.3}, "moved"),
                              (self.G.park, {"age": 1.}, "went missing")):
      with self.subTest(why=why):
        self.setUp()
        self._run(self.G.drive)
        self._run(self.G.park, 20)
        n = len(self.copies_sent)
        self._run(gear, 300, **kwargs)
        self.assertEqual(n, len(self.copies_sent))
        self.assertIn(why, self.ah.result)

  def test_gas_stops_drive_burst(self):
    self._run(self.G.park)
    self._run(self.G.drive, 20)
    n = len(self.copies_sent)
    self._run(self.G.drive, 300, gas=True)
    self.assertEqual(n, len(self.copies_sent))
    self.assertIn("accelerator", self.ah.result)

  def test_first_known_gear_is_no_shift(self):
    self._run(self.G.unknown, 10)
    self._run(self.G.park, 10)
    self.assertEqual([], self.copies_sent)

  def test_heights_from_params(self):
    P = SimpleNamespace
    self.assertEqual((1, 2), heights_from_params([]))
    self.assertEqual((3, 0), heights_from_params([P(key="TeslaAutoHeightPark", value=b"3"), P(key="TeslaAutoHeightDrive", value=b"0")]))
    self.assertEqual((1, 2), heights_from_params([P(key="TeslaAutoHeightPark", value=b"7"), P(key="TeslaAutoHeightDrive", value=b"x")]))


class TestAutoHeightController(unittest.TestCase):
  def _interface(self, flags):
    CP = CarInterface.get_non_essential_params(CAR.TESLA_MODEL_S_HW1)
    CP_SP = CarInterface.get_non_essential_params_sp(CP, CAR.TESLA_MODEL_S_HW1)
    CP_SP.flags |= flags
    return CarInterface(CP, CP_SP)

  def test_only_with_the_flag(self):
    self.assertIsNone(self._interface(TeslaFlagsSP.MADS_STALK).CC.auto_height)
    self.assertIsNotNone(self._interface(TeslaFlagsSP.MADS_STALK | TeslaFlagsSP.AUTO_HEIGHT).CC.auto_height)

  def test_status_reaches_car_state(self):
    from opendbc.car import structs
    CI = self._interface(TeslaFlagsSP.MADS_STALK | TeslaFlagsSP.AUTO_HEIGHT)
    CI.update([(1_000_000_000, [])])
    CI.apply(structs.CarControl().as_reader(), structs.CarControlSP(), 1_000_000_000)
    _, cs_sp = CI.update([(1_010_000_000, [])])
    self.assertTrue(cs_sp.body.autoHeightEnabled)
    self.assertEqual("Waiting for a shift", cs_sp.body.autoHeightResult)


class TestSteerHandover(unittest.TestCase):
  def setUp(self):
    self.h = SteerHandover()

  def _run(self, frames, lat=True, torque=0.0):
    return [self.h.update(lat, torque) for _ in range(frames)]

  def test_quiet_hands_ease_in_right_away(self):
    self._run(QUIET_FRAMES, lat=False)  # hands already quiet before the engage
    out = self._run(EASE_FRAMES + 2)
    self.assertTrue(all(steer for steer, _ in out))
    shares = [share for _, share in out]
    self.assertAlmostEqual(EASE_START, shares[0])
    self.assertEqual(sorted(shares), shares)
    self.assertEqual(1.0, shares[-1])

  def test_waits_while_the_driver_turns(self):
    self.assertFalse(any(steer for steer, _ in self._run(100, torque=1.5)))
    out = self._run(QUIET_FRAMES)
    self.assertFalse(any(steer for steer, _ in out[:-1]))
    self.assertTrue(out[-1][0])
    self.assertAlmostEqual(EASE_START, out[-1][1])

  def test_firm_push_hands_the_wheel_back(self):
    self._run(QUIET_FRAMES, lat=False)
    self._run(EASE_FRAMES + 5)
    out = self._run(PUSH_FRAMES, torque=2.5)
    self.assertTrue(all(steer for steer, _ in out[:-1]))
    self.assertFalse(out[-1][0])
    self.assertFalse(any(steer for steer, _ in self._run(50, torque=1.2)))  # resting hands keep it waiting
    out = self._run(QUIET_FRAMES)
    self.assertTrue(out[-1][0])
    self.assertAlmostEqual(EASE_START, out[-1][1])

  def test_short_or_light_push_keeps_steering(self):
    self._run(QUIET_FRAMES, lat=False)
    self._run(EASE_FRAMES + 5)
    self.assertTrue(all(steer for steer, _ in self._run(PUSH_FRAMES - 1, torque=3.0)))
    self.assertTrue(all(steer for steer, _ in self._run(200, torque=1.2)))  # a hand resting on the wheel
    self.assertTrue(all(steer for steer, _ in self._run(STEADY_FRAMES - 1, torque=2.3)))  # medium, not long enough
    self.assertEqual((True, 1.0), self.h.update(True, 0.0))

  def test_steady_push_hands_the_wheel_back(self):
    self._run(QUIET_FRAMES, lat=False)
    self._run(EASE_FRAMES + 5)
    out = self._run(STEADY_FRAMES, torque=1.8)
    self.assertTrue(all(steer for steer, _ in out[:-1]))
    self.assertFalse(out[-1][0])

  def test_disengage_resets(self):
    self._run(QUIET_FRAMES, lat=False)
    self._run(EASE_FRAMES + 5)
    self.assertEqual((False, 1.0), self.h.update(False, 0.0))
    self.assertAlmostEqual(EASE_START, self.h.update(True, 0.0)[1])


class TestSteerHandoverController(unittest.TestCase):
  def _controller(self, car, coop=True):
    from opendbc.car import structs
    CP = CarInterface.get_non_essential_params(car)
    CP_SP = CarInterface.get_non_essential_params_sp(CP, car)
    CP_SP.flags |= TeslaFlagsSP.MADS_STALK
    if coop:
      CP_SP.flags |= TeslaFlagsSP.COOP_STEERING
    CI = CarInterface(CP, CP_SP)
    CI.update([(1_000_000_000, [])])
    return CI, structs

  def _drive(self, CI, structs, frames, lat, want, torque=0.0, angle=0.0, v=3.0):
    CC = structs.CarControl(latActive=lat)
    CC.actuators.steeringAngleDeg = want
    CI.CS.out.vEgoRaw = v
    CI.CS.out.vEgo = v
    CI.CS.out.steeringAngleDeg = angle
    CI.CS.out.steeringTorque = torque
    CI.CS.hands_on_level = 0
    sent = []
    for _ in range(frames):
      actuators, _ = CI.CC.update(CC.as_reader(), structs.CarControlSP(), CI.CS, 0)
      sent.append(actuators.steeringAngleDeg)
    return sent

  def test_hw1_eases_into_a_far_target(self):
    CI, structs = self._controller(CAR.TESLA_MODEL_S_HW1)
    self.assertIsNotNone(CI.CC.steer_handover)
    self._drive(CI, structs, 40, False, 0.0)
    sent = self._drive(CI, structs, 140, True, 30.0)[::2]  # steering frames
    steps = [b - a for a, b in zip([0.0] + sent, sent, strict=False)]
    self.assertLess(steps[0], 0.5)  # a gentle first move instead of the full 5 deg
    self.assertLess(steps[2], steps[20])  # speeding up while it eases in
    self.assertGreater(sum(1 for s in steps if s > 0.01), 20)  # about half a second for 30 deg, not 6 frames
    self.assertAlmostEqual(30.0, sent[-1], delta=0.5)

  def test_hw1_follows_the_wheel_while_pushed(self):
    CI, structs = self._controller(CAR.TESLA_MODEL_S_HW1)
    self._drive(CI, structs, 40, False, 0.0)
    self._drive(CI, structs, 200, True, 10.0)
    sent = self._drive(CI, structs, 30, True, 10.0, torque=2.5, angle=-5.0)
    self.assertEqual(-5.0, sent[-1])

  def test_other_teslas_unchanged(self):
    CI, _ = self._controller(CAR.TESLA_MODEL_S_HW2)
    self.assertIsNone(CI.CC.steer_handover)

  def test_hw1_setting_off_steers_as_before(self):
    CI, structs = self._controller(CAR.TESLA_MODEL_S_HW1, coop=False)
    self.assertIsNone(CI.CC.steer_handover)
    self._drive(CI, structs, 40, False, 0.0)
    sent = self._drive(CI, structs, 4, True, 30.0)[::2]
    self.assertEqual(5.0, sent[0])  # the full rate step from the first frame

  def _warnings(self, CI, structs, frames, lat, torque=0.0, hands=0):
    """Whether each frame's steering command is active, and whether the ECU's warnings still reach the car."""
    CC = structs.CarControl(latActive=lat)
    CI.CS.out.vEgoRaw = CI.CS.out.vEgo = 10.0
    CI.CS.out.steeringTorque = torque
    CI.CS.hands_on_level = hands
    CI.CS.ap_status = dict(TestHW1ApStatus.REAL)  # a side collision and a severe lane departure warning
    steering, out = False, []
    for _ in range(frames):
      CI.CS.ap_status_ts += 1
      _, can_sends = CI.CC.update(CC.as_reader(), structs.CarControlSP(), CI.CS, 0)
      sent = {addr: dat for addr, dat, _ in can_sends}
      if 0x488 in sent:
        steering = sent[0x488][2] >> 6 == 1
      side, lane = sent[0x399][4] & 0x3, sent[0x399][4] >> 5
      self.assertIn((side, lane), ((2, 4), (0, 0)))
      out.append((steering, (side, lane) == (2, 4)))
    return out

  def test_hw1_warnings_hidden_only_while_steering(self):
    for car in (CAR.TESLA_MODEL_S_HW1, CAR.TESLA_MODEL_X_HW1):
      with self.subTest(car=car):
        CI, structs = self._controller(car)
        self.assertEqual({(False, True)}, set(self._warnings(CI, structs, 20, False, torque=1.5)))
        # engaged with the hands still turning the wheel: waiting, so the driver sees the warnings
        self.assertEqual({(False, True)}, set(self._warnings(CI, structs, 100, True, torque=1.5)))
        # quiet hands: steering starts and the warnings go away with it
        out = self._warnings(CI, structs, 200, True)
        self.assertEqual({(False, True), (True, False)}, set(out))
        self.assertEqual((True, False), out[-1])
        # a firm push: the warnings are back as soon as the wheel is handed over
        out = self._warnings(CI, structs, 60, True, torque=2.5)
        self.assertEqual({(False, True), (True, False)}, set(out))
        self.assertEqual((False, True), out[-1])

  def test_hw1_warnings_with_the_setting_off(self):
    CI, structs = self._controller(CAR.TESLA_MODEL_S_HW1, coop=False)
    self.assertEqual({(False, True)}, set(self._warnings(CI, structs, 20, False)))
    self.assertEqual({(True, False)}, set(self._warnings(CI, structs, 100, True, torque=2.5)))
    self.assertEqual({(False, True)}, set(self._warnings(CI, structs, 20, True, hands=3)))
