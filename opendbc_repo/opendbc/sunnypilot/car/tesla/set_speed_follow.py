"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

Tesla HW1: move the car's cruise set speed to openpilot's target (the speed limit) by pressing the cruise stalk.

A press is the latest real STW_ACTN_RQ from the steering column with only the lever, counter (+1) and CRC changed,
sent right after that real frame, so the drive inverter takes it in place of the next one. The panda only lets
exactly such a copy through, once per real frame, while cruise is engaged and the driver isn't touching the stalk.

On this car UP_2ND / DN_2ND move the set speed to the next / previous multiple of 5, UP_1ST / DN_1ST by 1.
A 2ND press shows up as two changes about 100 ms apart, 200 to 300 ms after the press (100, 99, 95), so the next
press waits for the full step, otherwise every press is decided one step late and the last one overshoots.
Pressing up while the car is faster than the set speed sets it to the current speed (seen with UP_2ND and with a
driver's UP_1ST): then only single steps are sent, to see on a drive whether an injected UP_1ST does the same.
"""
from opendbc.car import structs
from opendbc.car.can_definitions import CanData
from opendbc.car.common.conversions import Conversions as CV
from opendbc.car.tesla.values import CANBUS

SendButtonState = structs.IntelligentCruiseButtonManagement.SendButtonState

UP_5, DN_5, UP_1, DN_1 = 4, 8, 16, 32  # SpdCtrlLvr_Stat
STW_ACTN_RQ_ADDR = 0x45

MIN_PRESS_INTERVAL_NS = 200_000_000  # let the set speed update before deciding the next press
PRESS_TIMEOUT_NS = 1_000_000_000     # a press the car didn't act on
MAX_IGNORED_PRESSES = 3              # then stop until the target changes (e.g. below the car's minimum set speed)


def stw_crc(dat: bytes | bytearray) -> int:
  """CRC-8 SAE J1850 over bytes 0-6, as the steering column computes it."""
  crc = 0xFF
  for b in dat[:7]:
    crc ^= b
    for _ in range(8):
      crc = ((crc << 1) ^ 0x1D) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
  return crc ^ 0xFF


def choose_lever(set_speed: int, target: int) -> int | None:
  """Big steps to the nearest multiple of 5 while that doesn't pass the target, then single steps."""
  if target > set_speed:
    return UP_5 if (set_speed // 5 + 1) * 5 <= target else UP_1
  if target < set_speed:
    return DN_5 if ((set_speed - 1) // 5) * 5 >= target else DN_1
  return None


def press_result(set_speed: int, lever: int) -> int:
  """The set speed a press should end at."""
  if lever == UP_5:
    return (set_speed // 5 + 1) * 5
  if lever == DN_5:
    return ((set_speed - 1) // 5) * 5
  return set_speed + 1 if lever == UP_1 else set_speed - 1


def press_done(set_speed: int, start: int, expected: int) -> bool:
  """The set speed reached the press's result, or went past it (an up press can jump to the current speed)."""
  return set_speed >= expected if expected > start else set_speed <= expected


class SetSpeedFollowController:
  def __init__(self, packer):
    self.packer = packer
    self.last_real_ts = 0
    self.press_ts = 0               # when the last press was sent, 0 when none is in flight
    self.press_set_speed = 0        # the set speed when it was sent
    self.press_expected = 0         # the set speed it should end at
    self.ignored_presses = 0
    self.target_prev = None

  def create_press(self, stw_actn_rq: dict[str, float], lever: int) -> CanData:
    values = dict(stw_actn_rq)
    values["SpdCtrlLvr_Stat"] = lever
    values["MC_STW_ACTN_RQ"] = (int(stw_actn_rq["MC_STW_ACTN_RQ"]) + 1) % 16
    values["CRC_STW_ACTN_RQ"] = 0
    dat = bytearray(self.packer.make_can_msg("STW_ACTN_RQ", CANBUS.party, values)[1])
    dat[7] = stw_crc(dat)
    return CanData(STW_ACTN_RQ_ADDR, bytes(dat), CANBUS.party)

  def update(self, icbm: structs.IntelligentCruiseButtonManagement, CS) -> list[CanData]:
    out = CS.out
    factor = {"KPH": CV.KPH_TO_MS, "MPH": CV.MPH_TO_MS}.get(CS.speed_units or "")
    real_ts = CS.stw_actn_rq_ts
    new_real_frame = real_ts != 0 and real_ts != self.last_real_ts
    self.last_real_ts = real_ts

    if factor is None or not out.cruiseState.enabled or icbm.sendButton == SendButtonState.none:
      self.press_ts = 0
      return []
    if not new_real_frame:
      return []  # this runs at 100Hz, the stalk frame comes at 10Hz: at most one press per real frame
    if int(CS.stw_actn_rq["SpdCtrlLvr_Stat"]) != 0:
      return []  # the driver is using the stalk

    set_speed = round(out.cruiseState.speed / factor)
    target = round(icbm.vTarget / factor)
    if target != self.target_prev:
      self.ignored_presses = 0
      self.target_prev = target

    if self.press_ts:
      elapsed = real_ts - self.press_ts
      if press_done(set_speed, self.press_set_speed, self.press_expected):
        if elapsed < MIN_PRESS_INTERVAL_NS:
          return []
        self.ignored_presses = 0
      elif elapsed < PRESS_TIMEOUT_NS:
        return []  # not there yet, or only the first half of a 5 step
      elif set_speed != self.press_set_speed:
        self.ignored_presses = 0  # moved, but not as far as expected: decide again from here
      else:
        self.ignored_presses += 1
      self.press_ts = 0

    if self.ignored_presses >= MAX_IGNORED_PRESSES:
      return []

    lever = choose_lever(set_speed, target)
    if lever is None:
      return []
    # If the set speed ever lands below the target again while the car is faster (then an up press jumps to the
    # current speed and it can loop, drive 0000141f 2026-12-27), two possible fixes:
    #  - near the target only step down by 1 (DN_1 for the last 5), and if the car is still much faster than the
    #    target, wait for it to slow down first, so the set speed never goes below the target;
    #  - or check on a drive whether the injected UP_1 below sets +1 or also jumps to the current speed
    #    (a driver UP_1 at 102 km/h went 100 to 103), and if it jumps, hold the up press until vEgo is near the target.
    if lever == UP_5 and out.vEgo / factor >= set_speed + 2:
      lever = UP_1  # faster than the set speed: see whether a single step also jumps to the current speed
    self.press_ts = real_ts
    self.press_set_speed = set_speed
    self.press_expected = press_result(set_speed, lever)
    return [self.create_press(CS.stw_actn_rq, lever)]
