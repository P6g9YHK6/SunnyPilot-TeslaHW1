"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

The car's own cruise set speed follows the resolved speed limit (offset included). This only decides up / down /
nothing; the car's interface presses its cruise buttons (Tesla HW1: opendbc sunnypilot/car/tesla/set_speed_follow.py).

The driver always wins: changing the set speed by hand pauses following until the limit changes.
"""
from openpilot.cereal import custom
from opendbc.car.structs import car
from openpilot.common.constants import CV
from openpilot.sunnypilot.selfdrive.car.intelligent_cruise_button_management.helpers import get_minimum_set_speed

State = custom.IntelligentCruiseButtonManagement.IntelligentCruiseButtonManagementState
SendButtonState = custom.IntelligentCruiseButtonManagement.SendButtonState
ButtonType = car.CarState.ButtonEvent.Type

MANUAL_BUTTONS = (ButtonType.accelCruise, ButtonType.decelCruise)


class SetSpeedFollower:
  def __init__(self, enabled: bool):
    self.enabled = enabled
    self.state = State.inactive
    self.cruise_button = SendButtonState.none
    self.v_target = 0.  # m/s, the set speed to reach
    self.paused_target: float | None = None  # the target when the driver took over
    self.paused = False

  def update(self, CS: car.CarState, LP_SP: custom.LongitudinalPlanSP, is_metric: bool) -> None:
    self.cruise_button = SendButtonState.none
    if not self.enabled:
      self.state = State.inactive
      return

    resolver = LP_SP.speedLimit.resolver
    conv = CV.MS_TO_KPH if is_metric else CV.MS_TO_MPH
    target = None
    if resolver.speedLimitValid and resolver.speedLimitFinal > 0:
      # the car won't go below its minimum set speed, so don't keep pressing for a 10 or 20 zone
      target = max(resolver.speedLimitFinal, get_minimum_set_speed(is_metric) / conv)
    target_rounded = round(target * conv) if target is not None else None

    if any(be.type in MANUAL_BUTTONS for be in CS.buttonEvents):
      self.paused = True
      self.paused_target = target_rounded
    elif self.paused and target_rounded is not None and target_rounded != self.paused_target:
      self.paused = False  # a new limit: follow again

    ready = CS.cruiseState.enabled and CS.cruiseState.speed > 0 and not CS.gasPressed and not CS.brakePressed
    if not ready or target is None:
      self.state = State.inactive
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
