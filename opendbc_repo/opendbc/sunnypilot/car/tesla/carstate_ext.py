"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import copy
import math
from enum import StrEnum

from opendbc.car import Bus, create_button_events, structs
from opendbc.can import CANDefine
from opendbc.can.parser import CANParser
from opendbc.car.common.conversions import Conversions as CV
from opendbc.car.tesla.values import CAR, DBC, CANBUS
from opendbc.sunnypilot.car.tesla.autopilot_off_relay import AUTOPILOT_OFF_SIGNALS
from opendbc.sunnypilot.car.tesla.body_info import BodyInfo
from opendbc.sunnypilot.car.tesla.values import BSM_CARS, TeslaFlagsSP

ButtonType = structs.CarState.ButtonEvent.Type

STALK_FWD = 1  # STW_ACTN_RQ.SpdCtrlLvr_Stat: push away
STALK_RWD = 2  # pull
FOLLOW_DISTANCE = {0: 1, 33: 2, 66: 3, 100: 4, 133: 5, 166: 6, 200: 7}  # STW_ACTN_RQ.DTR_Dist_Rq, 255 is SNA
STALK_UP = (4, 16)    # UP_2ND (to the next 5), UP_1ST (+1)
STALK_DOWN = (8, 32)  # DN_2ND, DN_1ST

HW1_CARS = (CAR.TESLA_MODEL_S_HW1, CAR.TESLA_MODEL_X_HW1)
CAR_GPS_MAX_AGE_S = 3.  # both messages arrive at about 1Hz

# Blind spots from the ultrasonic parking sensors (PARK_sdiFront/PARK_sdiRear, 25Hz, cm, 500 = nothing, 511 = off).
# Only the side facing sensors keep reading at speed, these are the ones used. The cars are in BSM_CARS (values.py).
BSM_SENSORS = {
  "left": (("PARK_sdiFront", "PARK_sdiFrontLeftCorner"), ("PARK_sdiRear", "PARK_sdiRearLeftCorner"),
           ("PARK_sdiRear", "PARK_sdiRearLeft")),
  "right": (("PARK_sdiFront", "PARK_sdiFrontRightCorner"), ("PARK_sdiRear", "PARK_sdiRearRightCorner"),
            ("PARK_sdiRear", "PARK_sdiRearRight")),
}
BSM_MIN_CM, BSM_MAX_CM = 20, 300  # below 20 is not a real reading, 300 covers a car in the next lane
BSM_CONFIRM_FRAMES = 2  # new sensor frames in a row that must see something, so one bad echo does nothing
BSM_HOLD_S = 1.5  # keep the flag a little, the corner sensors don't see the middle of the car
BSM_MAX_AGE_S = 0.5  # older sensor frames count as nothing


class CarStateExt:
  can_define: CANDefine

  def __init__(self, CP: structs.CarParams, CP_SP: structs.CarParamsSP):
    self.CP = CP
    self.CP_SP = CP_SP

    self.active_touch_points = 0
    self.stalk_fwd_prev = False
    self.stalk_rwd_prev = False
    self.stalk_pull_pressed = False
    self.side_button_prev: int | None = None
    self.lkas_pressed_prev = False

    # set speed follow: the latest real stalk frame, which a press copies, and the car's speed units
    self.stw_actn_rq: dict[str, float] = {}
    self.stw_actn_rq_ts = 0
    self.ap_status: dict[str, float] = {}
    self.ap_status_ts = 0
    self.autopilot_off_msgs: dict[str, tuple[dict[str, float], int]] = {name: ({}, 0) for name in AUTOPILOT_OFF_SIGNALS}
    self.speed_units: str | None = None
    self.stalk_up_prev = False
    self.stalk_down_prev = False

    # blind spots, per side: last sensor frame time seen, close frames in a row, last time it was confirmed
    self.bsm_frame_ts = {side: 0 for side in BSM_SENSORS}
    self.bsm_close_frames = {side: 0 for side in BSM_SENSORS}
    self.bsm_seen_nanos = {side: 0 for side in BSM_SENSORS}

    # body readouts for display, and the screen's ride height request that Auto Height copies (HW1)
    self.body_info = BodyInfo()
    self.height_screen_frame: bytes | None = None
    self.height_screen_age_s = float('inf')
    self.height_screen_first_bytes: list[int] = []
    self.auto_height_status: tuple[bool, int, str] = (False, 0, "")  # set by the car controller

  def update_blind_spot(self, side: str, cp_chassis: CANParser) -> bool:
    now = cp_chassis._last_update_nanos
    frame_ts, close = 0, False
    for msg, sig in BSM_SENSORS[side]:
      ts = cp_chassis.ts_nanos[msg][sig]
      if ts == 0 or (now - ts) * 1e-9 > BSM_MAX_AGE_S:
        continue
      frame_ts = max(frame_ts, ts)
      close = close or BSM_MIN_CM <= cp_chassis.vl[msg][sig] <= BSM_MAX_CM

    if frame_ts == 0:  # no fresh sensor data, nothing is seen
      self.bsm_close_frames[side] = 0
    elif frame_ts != self.bsm_frame_ts[side]:
      self.bsm_frame_ts[side] = frame_ts
      self.bsm_close_frames[side] = self.bsm_close_frames[side] + 1 if close else 0
      # the hold counts from the sensor frame that saw it, not from every update while that frame is still fresh
      if self.bsm_close_frames[side] >= BSM_CONFIRM_FRAMES:
        self.bsm_seen_nanos[side] = frame_ts

    seen = self.bsm_seen_nanos[side]
    return seen != 0 and (now - seen) * 1e-9 <= BSM_HOLD_S

  def update_blind_spots(self, ret: structs.CarState, cp_chassis: CANParser) -> None:
    ret.leftBlindspot = self.update_blind_spot("left", cp_chassis)
    ret.rightBlindspot = self.update_blind_spot("right", cp_chassis)

  def update_body(self, ret_sp: structs.CarStateSP, cp_chassis: CANParser, cp_pt: CANParser) -> None:
    self.body_info.update(ret_sp.body, cp_chassis, cp_pt)
    ret_sp.body.autoHeightEnabled, ret_sp.body.autoHeightAsked, ret_sp.body.autoHeightResult = self.auto_height_status

    ts = cp_chassis.ts_nanos["UI_rideHeightRequest"]["UI_rideHeightByte0"]
    if ts != 0:
      self.height_screen_frame = bytes(int(cp_chassis.vl["UI_rideHeightRequest"][f"UI_rideHeightByte{i}"]) for i in range(8))
      self.height_screen_age_s = (cp_chassis._last_update_nanos - ts) * 1e-9
    self.height_screen_first_bytes = [int(b) for b in cp_chassis.vl_all["UI_rideHeightRequest"]["UI_rideHeightByte0"]]

  @staticmethod
  def update_car_gps(ret_sp: structs.CarStateSP, cp_chassis: CANParser) -> None:
    now = cp_chassis._last_update_nanos
    position_ts = cp_chassis.ts_nanos["MCU_locationStatus"]["MCU_latitude"]
    if position_ts == 0 or (now - position_ts) * 1e-9 > CAR_GPS_MAX_AGE_S:
      return

    location = cp_chassis.vl["MCU_locationStatus"]
    latitude, longitude = location["MCU_latitude"], location["MCU_longitude"]
    if not (-90. <= latitude <= 90. and -180. <= longitude <= 180.) or (latitude == 0. and longitude == 0.):
      return

    ret_sp.carGpsValid = True
    ret_sp.carGpsLatitude = latitude
    ret_sp.carGpsLongitude = longitude
    ret_sp.carGpsAccuracy = location["MCU_gpsAccuracy"]

    heading_ts = cp_chassis.ts_nanos["UI_gpsVehicleSpeed"]["UI_gpsVehicleHeading"]
    heading_fresh = heading_ts != 0 and (now - heading_ts) * 1e-9 <= CAR_GPS_MAX_AGE_S
    ret_sp.carGpsBearing = cp_chassis.vl["UI_gpsVehicleSpeed"]["UI_gpsVehicleHeading"] if heading_fresh else -1.

  def update_mads_stalk(self, ret: structs.CarState, cp_chassis: CANParser) -> list[structs.CarState.ButtonEvent]:
    # HW1 stalk scheme, must match the panda (tesla_legacy.h):
    # - steering on (lkas): a fresh pull while cruise is engaged, or a press of the side button, which flips
    #   VSL_Enbl_Rq on every press. A pull with cruise off only engages cruise, without steering.
    # - everything off (cancel): pushing the stalk away
    stw = cp_chassis.vl["STW_ACTN_RQ"]
    lever = int(stw["SpdCtrlLvr_Stat"])
    stalk_fwd = lever == STALK_FWD
    stalk_rwd = lever == STALK_RWD

    if not stalk_rwd:
      self.stalk_pull_pressed = False
    elif not self.stalk_rwd_prev and ret.cruiseState.enabled:
      self.stalk_pull_pressed = True
    self.stalk_rwd_prev = stalk_rwd

    side_button = int(stw["VSL_Enbl_Rq"])
    side_pressed = self.side_button_prev is not None and side_button != self.side_button_prev
    self.side_button_prev = side_button

    lkas_pressed = self.stalk_pull_pressed or side_pressed
    events = [*create_button_events(lkas_pressed, self.lkas_pressed_prev, {True: ButtonType.lkas}),
              *create_button_events(stalk_fwd, self.stalk_fwd_prev, {True: ButtonType.cancel})]
    self.lkas_pressed_prev = lkas_pressed
    self.stalk_fwd_prev = stalk_fwd
    return events

  def update_set_speed_stalk(self, cp_chassis: CANParser) -> list[structs.CarState.ButtonEvent]:
    self.stw_actn_rq = copy.copy(cp_chassis.vl["STW_ACTN_RQ"])
    self.stw_actn_rq_ts = cp_chassis.ts_nanos["STW_ACTN_RQ"]["MC_STW_ACTN_RQ"]

    # the driver's own set speed presses, so the follower can step aside
    lever = int(self.stw_actn_rq["SpdCtrlLvr_Stat"])
    up, down = lever in STALK_UP, lever in STALK_DOWN
    events = [*create_button_events(up, self.stalk_up_prev, {True: ButtonType.accelCruise}),
              *create_button_events(down, self.stalk_down_prev, {True: ButtonType.decelCruise})]
    self.stalk_up_prev, self.stalk_down_prev = up, down
    return events

  def update_button_events(self, ret: structs.CarState, cp_chassis: CANParser, events: list[structs.CarState.ButtonEvent]) -> None:
    # carState is a capnp builder: assign the list once. Re-reading ret.buttonEvents to append to it copies events
    # from a list that the assignment replaces, and they come out blank (unknown, not pressed).
    if self.CP_SP.flags & TeslaFlagsSP.MADS_STALK:
      events = [*events, *self.update_mads_stalk(ret, cp_chassis)]
    if self.CP_SP.flags & TeslaFlagsSP.SET_SPEED_FOLLOW:
      events = [*events, *self.update_set_speed_stalk(cp_chassis)]
    ret.buttonEvents = events

  def update_ext(self, ret: structs.CarState, ret_sp: structs.CarStateSP, can_parsers: dict[StrEnum, CANParser]) -> None:
    button_events: list[structs.CarState.ButtonEvent] = []
    if Bus.adas in can_parsers:
      cp_adas = can_parsers[Bus.adas]

      prev_active_touch_points = self.active_touch_points
      self.active_touch_points = int(cp_adas.vl["UI_status2"]["UI_activeTouchPoints"])

      finger_count = None
      if self.CP_SP.flags & TeslaFlagsSP.MADS_SCREEN_BUTTON_3_FINGER:
        finger_count = 3
      elif self.CP_SP.flags & TeslaFlagsSP.MADS_SCREEN_BUTTON_4_FINGER:
        finger_count = 4
      elif self.CP_SP.flags & TeslaFlagsSP.MADS_SCREEN_BUTTON_5_FINGER:
        finger_count = 5

      if finger_count is not None:
        button_events = create_button_events(self.active_touch_points, prev_active_touch_points, {finger_count: ButtonType.lkas})

    if self.CP_SP.flags & (TeslaFlagsSP.MADS_STALK | TeslaFlagsSP.SET_SPEED_FOLLOW):
      self.update_button_events(ret, can_parsers[Bus.chassis], button_events)
    elif button_events:
      ret.buttonEvents = button_events

    if self.CP.carFingerprint in HW1_CARS:
      self.update_car_gps(ret_sp, can_parsers[Bus.chassis])
      ret_sp.accFollowDistance = FOLLOW_DISTANCE.get(int(can_parsers[Bus.chassis].vl["STW_ACTN_RQ"]["DTR_Dist_Rq"]), 0)
    if self.CP.carFingerprint in BSM_CARS:
      self.update_blind_spots(ret, can_parsers[Bus.chassis])
    if self.CP.carFingerprint in HW1_CARS:
      self.update_body(ret_sp, can_parsers[Bus.chassis], can_parsers[Bus.pt])

    cp_party = can_parsers[Bus.party]

    cp_ap_party = can_parsers[Bus.ap_party]

    if "DI_state" in self.can_define.dv:
      speed_units = self.can_define.dv["DI_state"]["DI_speedUnits"].get(int(cp_party.vl["DI_state"]["DI_speedUnits"]), None)
    else:
      # HW3 Model S/X: DI_state is only in the chassis DBC, where update_legacy reads it too
      cp_chassis = can_parsers[Bus.chassis]
      speed_units = self.can_defines["DI_state"]["DI_speedUnits"].get(int(cp_chassis.vl["DI_state"]["DI_speedUnits"]), None)
    self.speed_units = speed_units
    if self.CP.carFingerprint in HW1_CARS:
      # the latest real AutopilotStatus, passed on to the car (ap_status_relay.py)
      self.ap_status = copy.copy(cp_ap_party.vl["AutopilotStatus"])
      self.ap_status_ts = cp_ap_party.ts_nanos["AutopilotStatus"]["DAS_statusCounter"]
      # same for the messages that say Autopilot is off (autopilot_off_relay.py)
      self.autopilot_off_msgs = {name: (copy.copy(cp_ap_party.vl[name]), cp_ap_party.ts_nanos[name][signal])
                                 for name, signal in AUTOPILOT_OFF_SIGNALS.items()}
      ret_sp.speedLimit = self.hw1_speed_limit(cp_ap_party, speed_units)
      return
    try:
      speed_limit = cp_ap_party.vl["DAS_status"]["DAS_fusedSpeedLimit"]
      if self.can_define.dv["DAS_status"]["DAS_fusedSpeedLimit"].get(int(speed_limit), None) in ["NONE", "UNKNOWN_SNA"]:
        ret_sp.speedLimit = 0
      else:
        if speed_units == "KPH":
          ret_sp.speedLimit = speed_limit * CV.KPH_TO_MS
        elif speed_units == "MPH":
          ret_sp.speedLimit = speed_limit * CV.MPH_TO_MS
    except (AssertionError, KeyError):
      pass

  @staticmethod
  def hw1_speed_limit(cp_ap_party: CANParser, speed_units: str | None) -> float:
    """The limit the AP1 computer fuses from its map and sign camera (AutopilotStatus on HW1, DAS_status elsewhere), m/s or 0."""
    ts = cp_ap_party.ts_nanos["AutopilotStatus"]["DAS_fusedSpeedLimit"]
    if ts == 0 or (cp_ap_party._last_update_nanos - ts) * 1e-9 > CAR_GPS_MAX_AGE_S:
      return 0.  # stale or never seen, it's sent at about 1Hz
    # the value is scaled by 5, the DBC's NONE (31) and UNKNOWN_SNA (0) are raw; raw 1 (5) is sent while nothing is known
    raw = round(cp_ap_party.vl["AutopilotStatus"]["DAS_fusedSpeedLimit"] / 5)
    if raw in (0, 1, 31):
      return 0.
    factor = {"KPH": CV.KPH_TO_MS, "MPH": CV.MPH_TO_MS}.get(speed_units or "", 0.)
    return raw * 5 * factor

  @staticmethod
  def get_ap_party_messages(CP: structs.CarParams) -> list[tuple[str, float]]:
    # no alive check: only drives speed limit and cluster features, and must never cause a CAN error
    return [(name, math.nan) for name in ("AutopilotStatus", *AUTOPILOT_OFF_SIGNALS)] if CP.carFingerprint in HW1_CARS else []

  @staticmethod
  def get_chassis_messages(CP: structs.CarParams) -> list[tuple[str, float]]:
    # no alive check: these only drive map and blind spot features, and must never cause a CAN error
    messages = [("MCU_locationStatus", math.nan), ("UI_gpsVehicleSpeed", math.nan)] if CP.carFingerprint in HW1_CARS else []
    if CP.carFingerprint in BSM_CARS:
      messages += [("PARK_sdiFront", math.nan), ("PARK_sdiRear", math.nan)]
    if CP.carFingerprint in HW1_CARS:
      names = {name for name, _ in messages}
      messages += [m for m in BodyInfo.get_messages() if m[0] not in names]
    return messages

  @staticmethod
  def get_parser(CP: structs.CarParams, CP_SP: structs.CarParamsSP) -> dict[StrEnum, CANParser]:
    messages = {}

    if CP_SP.flags & TeslaFlagsSP.HAS_VEHICLE_BUS and Bus.adas in DBC[CP.carFingerprint]:
      messages[Bus.adas] = CANParser(DBC[CP.carFingerprint][Bus.adas], [], CANBUS.vehicle)

    return messages
