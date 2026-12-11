import re
import unittest
from types import SimpleNamespace

from opendbc.car import gen_empty_fingerprint
from opendbc.car.structs import CarParams, CarParamsSP, CarState, CarStateSP as CarStateSP_
from opendbc.car.tesla.interface import CarInterface
from opendbc.car.tesla.fingerprints import FW_VERSIONS
from opendbc.car.tesla.radar_interface import RADAR_START_ADDR
from opendbc.car.tesla.values import CAR, LEGACY_CARS, TeslaSafetyFlags
from opendbc.sunnypilot.car.tesla.carstate_ext import CarStateExt
from opendbc.sunnypilot.car.tesla.values import TeslaFlagsSP, TeslaSafetyFlagsSP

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
    # car GPS on both HW1 cars, the parking sensors (blind spots) only on the Model S where they were checked
    for candidate, count in ((CAR.TESLA_MODEL_S_HW1, 4), (CAR.TESLA_MODEL_X_HW1, 2), (CAR.TESLA_MODEL_S_HW2, 0)):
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
    for candidate, count in ((CAR.TESLA_MODEL_S_HW1, 1), (CAR.TESLA_MODEL_X_HW1, 1), (CAR.TESLA_MODEL_S_HW2, 0)):
      self.assertEqual(count, len(CarStateExt.get_ap_party_messages(CarInterface.get_non_essential_params(candidate))))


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
    self.assertEqual([], self.ctrl.update(self._icbm(80), self._cs(stw, 50)))  # waiting for the set speed to move
    stw = self._real(self.REAL[2])
    self.assertEqual([], self.ctrl.update(self._icbm(80), self._cs(stw, 55)))  # moved, but too soon
    stw = self._real(self.REAL[3])
    self.assertEqual(1, len(self.ctrl.update(self._icbm(80), self._cs(stw, 55))))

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
