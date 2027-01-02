"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

Tesla HW1: keep the AP1 ECU's side collision alarm off the cluster while openpilot steers.

The ECU warns when the car runs close alongside a barrier in a curve while nobody turns the wheel. With
openpilot steering that is normal driving, and the cluster shows "Take Over Immediately" with a loud chime.
openpilot passes AutopilotStatus (0x399) on to the car itself: each real frame once, right after it arrives,
with DAS_sideCollisionWarning and the severe lane departure warnings cleared while openpilot steers, and
unchanged otherwise. The panda only forwards the real frame again if these copies stop, and only lets
through a copy of one of the last two real frames with exactly those changes.
"""
from opendbc.car.can_definitions import CanData
from opendbc.car.tesla.values import CANBUS

AP_STATUS_ADDR = 0x399
LANE_WARNING_SEVERE = (3, 4)  # LEFT_WARNING_SEVERE, RIGHT_WARNING_SEVERE


def ap_status_checksum(dat: bytes | bytearray) -> int:
  return (sum(dat[:7]) + (AP_STATUS_ADDR & 0xFF) + (AP_STATUS_ADDR >> 8)) & 0xFF


class ApStatusRelay:
  def __init__(self, packer):
    self.packer = packer
    self.last_real_ts = 0

  def create_copy(self, ap_status: dict[str, float], clear_warnings: bool) -> CanData:
    values = dict(ap_status)
    if clear_warnings:
      values["DAS_sideCollisionWarning"] = 0
      if int(values["DAS_laneDepartureWarning"]) in LANE_WARNING_SEVERE:
        values["DAS_laneDepartureWarning"] = 0
    dat = bytearray(self.packer.make_can_msg("AutopilotStatus", CANBUS.party, values)[1])
    dat[7] = ap_status_checksum(dat)
    return CanData(AP_STATUS_ADDR, bytes(dat), CANBUS.party)

  def update(self, CS, lat_active: bool) -> list[CanData]:
    real_ts = CS.ap_status_ts
    if real_ts == 0 or real_ts == self.last_real_ts:
      return []  # this runs at 100Hz: one copy per real frame
    self.last_real_ts = real_ts
    stock_steering = CS.autopark or CS.out.stockLkas
    return [self.create_copy(CS.ap_status, lat_active and not stock_steering)]
