"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

Auto Height (Tesla HW1 with air suspension): pick one height for parking and one for driving off, and the car
gets asked for it on each shift.

How the car asks: the screen keeps sending 0x308 ten times a second. Its first byte sits at 0x40, and while
someone picks a height it reads 0x40 plus the height's number for about two seconds (Low is 1, Very High is 4;
both seen in the logs of a Model S HW1). The request copies that: the screen's latest frame with the height in the
first byte and the other seven bytes untouched, sent for two seconds.

When: going into Park, and going from Park into Drive. The car has to be stopped and openpilot off, and for Drive
the accelerator up. The request stops the moment any of that changes, the screen stops sending, or the driver picks a
height themselves. tesla_legacy.h refuses anything else on the panda side.
"""
from opendbc.car import structs
from opendbc.car.can_definitions import CanData
from opendbc.car.tesla.values import CANBUS

GearShifter = structs.CarState.GearShifter

HEIGHT_REQUEST_ADDR = 0x308
SCREEN_IDLE = 0x40
HEIGHTS = (1, 2, 3, 4)  # Low, Medium, High, Very High
HEIGHT_NAMES = {0: "None", 1: "Low", 2: "Medium", 3: "High", 4: "Very High"}

PARAM_PARK = "TeslaAutoHeightPark"
PARAM_DRIVE = "TeslaAutoHeightDrive"
DEFAULT_PARK, DEFAULT_DRIVE = 1, 2  # Low, Medium

REQUEST_COPIES = 100  # 2 s at 50Hz
SEND_EVERY = 2  # controller frames (100Hz) per request frame
SCREEN_FRAME_MAX_AGE_S = 0.5  # the screen sends at 10Hz
STOPPED_BELOW_MS = 0.1


def heights_from_params(params) -> tuple[int, int]:
  """Park and Drive heights from CarControlSP.params (0 None, 1 Low to 4 Very High), defaults when not there."""
  heights = {PARAM_PARK: DEFAULT_PARK, PARAM_DRIVE: DEFAULT_DRIVE}
  for p in params:
    if p.key in heights:
      try:
        height = int(bytes(p.value).decode() if isinstance(p.value, (bytes, bytearray)) else p.value)
      except (TypeError, ValueError):
        continue
      heights[p.key] = height if height == 0 or height in HEIGHTS else heights[p.key]
  return heights[PARAM_PARK], heights[PARAM_DRIVE]


def with_height(screen_frame: bytes, height: int) -> bytes:
  return bytes([SCREEN_IDLE + height]) + bytes(screen_frame[1:8])


class AutoHeight:
  def __init__(self):
    self.last_gear: GearShifter | None = None  # None until the gear is known: starting up in Park is no shift
    self.parked_since_moving = False  # in Park since the last time it moved or reversed
    self.sending_for: GearShifter | None = None  # the gear of the request being sent, None when idle
    self.copies_sent = 0
    self.frames_in_request = 0
    self.height = 0  # height asked for last
    self.result = "Waiting for a shift"

  def _give_up(self, why: str) -> list[CanData]:
    self.sending_for = None
    self.result = why
    return []

  def update(self, gear: GearShifter, v_ego: float, gas_pressed: bool, engaged: bool, screen_frame: bytes | None, screen_age_s: float,
             screen_first_bytes: list[int], park_height: int, drive_height: int) -> list[CanData]:
    driver_picked = any(int(b) != SCREEN_IDLE for b in screen_first_bytes)
    screen_ok = screen_frame is not None and len(screen_frame) == 8 and screen_age_s <= SCREEN_FRAME_MAX_AGE_S
    moving = abs(v_ego) >= STOPPED_BELOW_MS

    shifted_into = None
    if gear != GearShifter.unknown:
      if gear == GearShifter.park and self.last_gear not in (None, GearShifter.park):
        shifted_into = GearShifter.park
      elif gear == GearShifter.drive and self.parked_since_moving:
        shifted_into = GearShifter.drive
      if gear == GearShifter.park:
        self.parked_since_moving = True
      elif gear in (GearShifter.drive, GearShifter.reverse):
        self.parked_since_moving = False
      self.last_gear = gear
    if moving:
      self.parked_since_moving = False

    if self.sending_for is not None:
      if gear != self.sending_for:
        return self._give_up("Stopped: the car left " + ("Park" if self.sending_for == GearShifter.park else "Drive"))
      if driver_picked:
        return self._give_up("Stopped: the driver picked a height on the screen")
      if engaged:
        return self._give_up("Stopped: openpilot engaged")
      if moving:
        return self._give_up("Stopped: the car moved")
      if gas_pressed and self.sending_for == GearShifter.drive:
        return self._give_up("Stopped: accelerator pressed")
      if not screen_ok:
        return self._give_up("Stopped: the screen's height message went missing")
      self.frames_in_request += 1
      return self._copy(screen_frame) if self.frames_in_request % SEND_EVERY == 0 else []

    if shifted_into is None:
      return []

    height = park_height if shifted_into == GearShifter.park else drive_height
    where = "Park" if shifted_into == GearShifter.park else "Drive"
    if height not in HEIGHTS:
      self.result = f"Shift into {where}: no height set for it"
      return []
    if engaged or moving or (gas_pressed and shifted_into == GearShifter.drive):
      self.result = f"Shift into {where}: skipped, " + ("openpilot engaged" if engaged else "moving" if moving else "accelerator pressed")
      return []
    if not screen_ok or screen_frame[0] != SCREEN_IDLE or driver_picked:
      self.result = f"Shift into {where}: skipped, the screen is busy or not sending"
      return []

    self.sending_for = shifted_into
    self.height = height
    self.copies_sent = 0
    self.frames_in_request = 0
    self.result = f"Asking for {HEIGHT_NAMES[height]} after the shift into {where}"
    return self._copy(screen_frame)

  def _copy(self, screen_frame: bytes) -> list[CanData]:
    self.copies_sent += 1
    if self.copies_sent >= REQUEST_COPIES:
      where = "Park" if self.sending_for == GearShifter.park else "Drive"
      self.sending_for = None
      self.result = f"Asked for {HEIGHT_NAMES[self.height]} after the shift into {where}"
    return [CanData(HEIGHT_REQUEST_ADDR, with_height(screen_frame, self.height), CANBUS.party)]
