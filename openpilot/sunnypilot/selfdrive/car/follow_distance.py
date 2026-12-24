"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

The car's own follow distance setting (e.g. the Tesla HW1 stalk dial, 1 closest to 7 farthest) picks openpilot's
longitudinal personality when openpilot controls speed. Only a change of the dial counts, so a personality picked
in the settings stays until the dial is moved.
"""
from openpilot.cereal import log

Personality = log.LongitudinalPersonality


def personality_for(distance: int) -> int | None:
  if 1 <= distance <= 2:
    return Personality.aggressive
  if 3 <= distance <= 5:
    return Personality.standard
  if 6 <= distance <= 7:
    return Personality.relaxed
  return None


class FollowDistanceDial:
  def __init__(self):
    self.distance_prev = 0

  def update(self, distance: int, personality: int) -> tuple[int, bool]:
    """Returns (personality, changed_by_the_driver). The first reading of a drive applies silently."""
    target = personality_for(distance)
    if target is None or distance == self.distance_prev:
      return personality, False
    first = self.distance_prev == 0
    self.distance_prev = distance
    if target == personality:
      return personality, False
    return target, not first
