"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
from enum import IntFlag

from opendbc.car.tesla.values import CAR

# legacy cars with blind spots from the ultrasonic parking sensors (see carstate_ext.py), checked on a Model S HW1 only
BSM_CARS = (CAR.TESLA_MODEL_S_HW1,)


class TeslaFlagsSP(IntFlag):
  HAS_VEHICLE_BUS = 1  # Multi-finger infotainment press signal is present on the VEHICLE bus with the deprecated Tesla harness installed
  COOP_STEERING = 2  # Coop steering
  MADS_SCREEN_BUTTON_3_FINGER = 4
  MADS_SCREEN_BUTTON_4_FINGER = 8
  MADS_SCREEN_BUTTON_5_FINGER = 16
  MADS_STALK = 32  # HW1: the cruise stalk switches steering (pull with cruise on, side button) and push ends everything
  SET_SPEED_FOLLOW = 64  # HW1: openpilot presses the cruise stalk so the car's set speed follows the speed limit
  AUTO_HEIGHT = 128  # HW1: the air suspension goes to a chosen height on the shifts into Park and from Park into Drive


class MadsScreenButtonType:
  OFF = 0
  THREE_FINGER = 1
  FOUR_FINGER = 2
  FIVE_FINGER = 3


class TeslaSafetyFlagsSP:
  HAS_VEHICLE_BUS = 1
  MADS_SCREEN_BUTTON_3_FINGER = 2
  MADS_SCREEN_BUTTON_4_FINGER = 4
  MADS_SCREEN_BUTTON_5_FINGER = 8
  MADS_STALK = 16
  SET_SPEED_FOLLOW = 32
  AUTO_HEIGHT = 64
  COOP_STEERING = 256  # HW1: a hard wheel turn only pauses steering, for 15.5 s at most
