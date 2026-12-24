"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

Tesla HW1: keep the "Autopilot is disabled" message off the cluster when the stalk is pulled twice.

With Autopilot switched off in the car, the AP1 ECU answers a double pull with DAS_activationFailureStatus in
DAS_status2 (0x389) and bit 13 of DAS_warningMatrix3 (0x349), both for 5 s. The double pull was meant for openpilot.
Like AutopilotStatus (ap_status_relay.py), openpilot passes both messages on to the car itself: each real frame once,
right after it arrives, with only that cleared while openpilot is engaged, and unchanged otherwise. Once cleared it
stays cleared until the ECU drops it, so disengaging within the 5 s doesn't bring the message up.
"""
from opendbc.car.can_definitions import CanData
from opendbc.car.tesla.values import CANBUS

DAS_STATUS2_ADDR = 0x389
# message: the signal to clear, also the one the timestamp is read from
AUTOPILOT_OFF_SIGNALS = {
  "DAS_status2": "DAS_activationFailureStatus",
  "DAS_warningMatrix3": "DAS_w206",
}


def das_status2_checksum(dat: bytes | bytearray) -> int:
  return (sum(dat[:7]) + (DAS_STATUS2_ADDR & 0xFF) + (DAS_STATUS2_ADDR >> 8)) & 0xFF


class AutopilotOffRelay:
  def __init__(self, packer):
    self.packer = packer
    self.last_real_ts = dict.fromkeys(AUTOPILOT_OFF_SIGNALS, 0)
    self.clearing = dict.fromkeys(AUTOPILOT_OFF_SIGNALS, False)

  def create_copy(self, name: str, values: dict[str, float], clear: bool) -> CanData:
    values = dict(values)
    if clear:
      values[AUTOPILOT_OFF_SIGNALS[name]] = 0
    addr, dat, bus = self.packer.make_can_msg(name, CANBUS.party, values)
    if addr == DAS_STATUS2_ADDR:
      dat = bytearray(dat)
      dat[7] = das_status2_checksum(dat)
    return CanData(addr, bytes(dat), bus)

  def update(self, CS, engaged: bool) -> list[CanData]:
    can_sends = []
    stock_steering = CS.autopark or CS.out.stockLkas
    for name, signal in AUTOPILOT_OFF_SIGNALS.items():
      values, real_ts = CS.autopilot_off_msgs[name]
      if real_ts in (0, self.last_real_ts[name]):
        continue  # this runs at 100Hz: one copy per real frame
      self.last_real_ts[name] = real_ts
      self.clearing[name] = values[signal] != 0 and not stock_steering and (engaged or self.clearing[name])
      can_sends.append(self.create_copy(name, values, self.clearing[name]))
    return can_sends
