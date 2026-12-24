"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

The car's own cruise set speed follows the resolved speed limit (offset included), only with Speed Limit Mode set to
Assist: Information and Warning never touch the set speed. This only decides up / down /
nothing; the car's interface presses its cruise buttons (Tesla HW1: opendbc sunnypilot/car/tesla/set_speed_follow.py).

The driver always wins: changing the set speed by hand pauses following until the limit changes.
A new limit is followed almost at once: STABLE_TIME only drops single bad readings. A limit that flickers more slowly
(seen at a junction: 80, 60, 80, 60, each for about 1 s) is followed each time, and ends a manual override.

`announce` is True for the one update where the set speed starts moving to a new target, so the driver gets a chime
instead of the speed changing silently.
"""
from openpilot.cereal import custom
from opendbc.car.structs import car
from openpilot.common.constants import CV
from openpilot.common.realtime import DT_CTRL
from openpilot.sunnypilot.selfdrive.car.intelligent_cruise_button_management.helpers import get_minimum_set_speed
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.common import Mode as SpeedLimitMode

State = custom.IntelligentCruiseButtonManagement.IntelligentCruiseButtonManagementState
SendButtonState = custom.IntelligentCruiseButtonManagement.SendButtonState
ButtonType = car.CarState.ButtonEvent.Type

MANUAL_BUTTONS = (ButtonType.accelCruise, ButtonType.decelCruise)
STABLE_TIME = 0.1  # s a new limit must hold before the set speed follows it


class SetSpeedFollower:
  def __init__(self, enabled: bool):
    self.enabled = enabled
    self.assist_mode = False  # Speed Limit Mode is Assist, refreshed by read_params
    self.state = State.inactive
    self.cruise_button = SendButtonState.none
    self.v_target = 0.  # m/s, the set speed to reach
    self.paused_target: float | None = None  # the target when the driver took over
    self.paused = False
    self.candidate: tuple[float | None, int] | None = None  # (target m/s, rounded) not yet stable
    self.candidate_frames = 0
    self.stable: tuple[float | None, int] | None = None
    self.announce = False
    self.announced: int | None = None  # the target last chimed for, forgotten when cruise turns off

  def _stable_target(self, target: float | None, rounded: int | None) -> tuple[float | None, int | None]:
    key = None if rounded is None else (target, rounded)
    cand = self.candidate
    if (key is None) != (cand is None) or (key is not None and cand is not None and key[1] != cand[1]):
      self.candidate, self.candidate_frames = key, 0
    else:
      self.candidate_frames += 1
    if self.candidate_frames * DT_CTRL >= STABLE_TIME:
      self.stable = self.candidate
    return self.stable if self.stable is not None else (None, None)

  def read_params(self, params) -> None:
    if self.enabled:
      self.assist_mode = params.get("SpeedLimitMode", return_default=True) == SpeedLimitMode.assist

  def update(self, CS: car.CarState, LP_SP: custom.LongitudinalPlanSP, is_metric: bool) -> None:
    self.cruise_button = SendButtonState.none
    self.announce = False
    if not self.enabled or not self.assist_mode:
      self.state = State.inactive
      return

    resolver = LP_SP.speedLimit.resolver
    conv = CV.MS_TO_KPH if is_metric else CV.MS_TO_MPH
    target = None
    if resolver.speedLimitValid and resolver.speedLimitFinal > 0:
      # the car won't go below its minimum set speed, so don't keep pressing for a 10 or 20 zone
      target = max(resolver.speedLimitFinal, get_minimum_set_speed(is_metric) / conv)
    target, target_rounded = self._stable_target(target, round(target * conv) if target is not None else None)

    if any(be.type in MANUAL_BUTTONS for be in CS.buttonEvents):
      self.paused = True
      self.paused_target = target_rounded
    elif self.paused and target_rounded is not None and target_rounded != self.paused_target:
      self.paused = False  # a new limit: follow again

    ready = CS.cruiseState.enabled and CS.cruiseState.speed > 0 and not CS.gasPressed and not CS.brakePressed
    if not ready or target is None:
      self.state = State.inactive
      if not CS.cruiseState.enabled:
        self.announced = None
      return
    if self.paused:
      self.state = State.holding
      return

    self.v_target = target
    diff = target_rounded - round(CS.cruiseState.speed * conv)
    if diff > 0:
      self.state, self.cruise_button = State.increasing, SendButtonState.increase
    elif diff < 0:
      self.state, self.cruise_button = State.decreasing, SendButtonState.decrease
    else:
      self.state = State.holding
    if self.cruise_button != SendButtonState.none and target_rounded != self.announced:
      self.announce, self.announced = True, target_rounded
