"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

Readouts for PitStop's Vehicle page on a Tesla HW1. Display only: nothing that drives the car looks at them.

Everything here was already on the chassis bus and is only read. The messages are listed without a rate, so a
missing one just leaves its fields empty and never raises a CAN error. Values older than a few seconds are dropped.
A Model S HW1 logged on 2026-12-21 is the reference for what each one looks like:

- cabin temperature from BODY_R1; that message's outside reading is always "not available" on that car, so the
  outside comes from GTW_ESP1
- accelerator, motor torque and motor speed from DI_torque1
- brake pedal travel from IBST_status, in mm: 0 with the foot off, mid teens for a firm stop
- air suspension, front motor, wheel side and market from GTW_carConfig
- the twelve parking sensors, in cm, put in left to right order (the rear message counts from the right)
- the last height picked on the screen, from 0x308 (see auto_height.py)
"""
import math

from opendbc.can.parser import CANParser
from opendbc.car import structs

BODY_MESSAGES = ("BODY_R1", "GTW_ESP1", "IBST_status", "GTW_carConfig", "UI_rideHeightRequest", "PARK_sdiFront", "PARK_sdiRear")

TEMP_MAX_AGE_S = 5.
CONFIG_MAX_AGE_S = 5.
FAST_MAX_AGE_S = 0.5  # DI_torque1, IBST_status, the parking sensors

ACCEL_PEDAL_TOP = 100.  # SNA (255) decodes to 102 %
TORQUE_SNA_NM = -1024.  # raw -4096
RPM_SNA = -32768.
CABIN_TEMP_SNA = 63.75  # raw 255
OUTSIDE_TEMP_SNA = 87.  # raw 254 (INIT) and 255 (SNA) decode to 87 and 87.5

PARK_FRONT = ("PARK_sdiFrontLeftCorner", "PARK_sdiFrontLeft", "PARK_sdiFrontLeftCenter",
              "PARK_sdiFrontRightCenter", "PARK_sdiFrontRight", "PARK_sdiFrontRightCorner")
PARK_REAR = ("PARK_sdiRearLeftCorner", "PARK_sdiRearLeft", "PARK_sdiRearLeftCenter",
             "PARK_sdiRearRightCenter", "PARK_sdiRearRight", "PARK_sdiRearRightCorner")

SCREEN_IDLE = 0x40
HEIGHTS = (1, 2, 3, 4)  # Low, Medium, High, Very High


def fresh(cp: CANParser, msg: str, sig: str, max_age_s: float) -> bool:
  ts = cp.ts_nanos[msg][sig]
  return ts != 0 and (cp._last_update_nanos - ts) * 1e-9 <= max_age_s


def country_code(raw: float) -> str:
  """GTW_country holds two ASCII letters, high byte first (0x4348 is CH)."""
  code = int(raw)
  letters = chr((code >> 8) & 0xFF) + chr(code & 0xFF)
  return letters if letters.isascii() and letters.isalpha() and letters.isupper() else ""


def picked_height(byte0: float) -> int:
  """The height a screen frame asks for, 0 when it's idle or not a request."""
  b = int(byte0)
  height = b - SCREEN_IDLE
  return height if (b & 0xF0) == SCREEN_IDLE and height in HEIGHTS else 0


class BodyInfo:
  def __init__(self):
    self.last_pick = 0

  @staticmethod
  def get_messages() -> list[tuple[str, float]]:
    return [(name, math.nan) for name in BODY_MESSAGES]

  def update(self, body: structs.CarStateSP.Body, cp_chassis: CANParser, cp_pt: CANParser) -> None:
    body.valid = True

    # temperatures
    if fresh(cp_chassis, "BODY_R1", "AirTemp_Insd", TEMP_MAX_AGE_S):
      cabin = cp_chassis.vl["BODY_R1"]["AirTemp_Insd"]
      body.cabinTemp = cabin if cabin < CABIN_TEMP_SNA else math.nan
      outside = cp_chassis.vl["BODY_R1"]["AirTemp_Outsd"]
      if outside < OUTSIDE_TEMP_SNA:
        body.outsideTemp = outside
    if math.isnan(body.outsideTemp) and fresh(cp_chassis, "GTW_ESP1", "GTW_ambientTemperature", TEMP_MAX_AGE_S):
      ambient = cp_chassis.vl["GTW_ESP1"]["GTW_ambientTemperature"]
      body.outsideTemp = ambient if ambient < OUTSIDE_TEMP_SNA else math.nan

    # pedal and motor
    if fresh(cp_pt, "DI_torque1", "DI_pedalPos", FAST_MAX_AGE_S):
      torque1 = cp_pt.vl["DI_torque1"]
      body.accelPedal = torque1["DI_pedalPos"] / 100. if 0. <= torque1["DI_pedalPos"] <= ACCEL_PEDAL_TOP else math.nan
      body.motorTorque = torque1["DI_torqueMotor"] if torque1["DI_torqueMotor"] > TORQUE_SNA_NM else math.nan
      body.motorRpm = torque1["DI_motorRPM"] if torque1["DI_motorRPM"] > RPM_SNA else math.nan

    # brake pedal travel
    if fresh(cp_chassis, "IBST_status", "IBST_brakeInputStroke", FAST_MAX_AGE_S):
      body.brakeStroke = max(cp_chassis.vl["IBST_status"]["IBST_brakeInputStroke"], 0.)

    # configuration
    if fresh(cp_chassis, "GTW_carConfig", "GTW_airSuspensionInstalled", CONFIG_MAX_AGE_S):
      config = cp_chassis.vl["GTW_carConfig"]
      body.configValid = True
      body.airSuspension = config["GTW_airSuspensionInstalled"] != 0
      body.dualMotor = config["GTW_fourWheelDrive"] != 0
      body.rightHandDrive = config["GTW_rhd"] != 0
      body.country = country_code(config["GTW_country"])

    # parking sensors
    if fresh(cp_chassis, "PARK_sdiFront", PARK_FRONT[0], FAST_MAX_AGE_S):
      body.parkSensorsFront = [int(cp_chassis.vl["PARK_sdiFront"][s]) for s in PARK_FRONT]
    if fresh(cp_chassis, "PARK_sdiRear", PARK_REAR[0], FAST_MAX_AGE_S):
      body.parkSensorsRear = [int(cp_chassis.vl["PARK_sdiRear"][s]) for s in PARK_REAR]

    # the height last picked on the screen, newest frame first
    for byte0 in reversed(cp_chassis.vl_all["UI_rideHeightRequest"]["UI_rideHeightByte0"]):
      height = picked_height(byte0)
      if height:
        self.last_pick = height
        break
    body.screenHeight = self.last_pick
