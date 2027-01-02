"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

Tesla HW1: Summon with a hold button on PitStop's Summon page.

The phone app's Summon ends up in UI_driverAssistControl (0x3E8): UI_selfParkRequest 4 prepares, 1 drives forward, 2
backward, 3 stops, and UI_summonHeartbeat counts on while the button is held (drives 00001414 to 0000141c). The AP1 ECU does the
driving and watches the parking sensors, the same as with the app. Here the latest real frame is sent on to the ECU with only
those two fields changed, at 10 Hz. The panda checks that again, see tesla_legacy.h.

PitStop writes the button to REQUEST_FILE while it is held. No news for 0.5 s is the same as letting go: the car stops. The
button has to be let go before the next try.
"""
import json
import os
import time

from opendbc.car.can_definitions import CanData

REQUEST_FILE = "/dev/shm/pitstop_summon"
STATUS_FILE = "/dev/shm/pitstop_summon_status"

ADDR_REQUEST = 0x3E8
ADDR_DAS_CONTROL = 0x2B9
ADDR_AP_STATUS = 0x399
ADDR_EPB = 0x214
REQUESTS = {"forward": 1, "backward": 2}
NONE, STOP, PREPARE = 0, 3, 4
ACC_COMPLETE, ACC_ABORT = 7, 8
ACC_DRIVING = (5, 6)  # backward, forward

STEP = 0.1  # s between frames, as the app
STALE = 0.5  # s without news from the button
WAIT_MAX = 2.5  # s for the real messages, UI_driverAssistControl comes once a second
PREPARE_MAX = 8.0  # s for the ECU to be ready, about 1 s on the logs
START_MAX = 1.5  # s from the request until the ECU drives, 0.2 s on the logs
HOLD_MAX = 30.0  # s, one press
STOP_TIME = 2.0  # s the stop is repeated
MAX_ANGLE = 10.0  # deg: with the wheel at 20 deg the EPAS refused and Summon stayed blocked until the car slept (00001446)


def read_request(path: str, now: float) -> str | None:
  """The direction held right now."""
  try:
    with open(path) as f:
      request = json.load(f)
    direction, age = request["dir"], now - float(request["t"])
  except (OSError, ValueError, KeyError, TypeError):
    return None
  return direction if direction in REQUESTS and 0 <= age < STALE else None


class SummonRemote:
  IDLE, WAIT, PREPARING, STARTING, MOVING, STOPPING = "idle", "wait", "preparing", "starting", "moving", "stopping"

  def __init__(self, supported: bool, request_file: str = REQUEST_FILE, status_file: str = STATUS_FILE):
    self.supported = supported
    self.request_file = request_file
    self.status_file = status_file
    self.state = self.IDLE
    self.text = ""
    self.direction = None
    self.let_go = True
    self.next_step = self.since = self.started = 0.0
    self.heartbeat = 0
    self.real = None
    self.ready = self.acc_state = self.eac_allowed = None

  def rx(self, can_list) -> None:
    if self.state == self.IDLE:
      return
    for _, frames in can_list:
      for address, dat, src in frames:
        if src == 0 and address == ADDR_REQUEST:
          self.real = bytes(dat)
        elif src == 0 and address == ADDR_EPB:
          self.eac_allowed = (dat[0] & 7) != 0
        elif src == 2 and address == ADDR_AP_STATUS:
          self.ready = bool(dat[3] & 1)
        elif src == 2 and address == ADDR_DAS_CONTROL:
          self.acc_state = dat[1] >> 4

  def _go(self, state: str, now: float, text: str) -> None:
    self.state, self.since, self.text = state, now, text

  def _stop(self, now: float, text: str) -> None:
    self._go(self.STOPPING, now, text)

  def _refusal(self, CS, engaged: bool) -> str | None:
    """Why it can't start, checked until the car moves."""
    if engaged or CS.cruiseState.enabled:
      return "Turn cruise and steering off first."
    if str(CS.gearShifter) != "park" or CS.vEgo > 0.1:
      return "The car has to stand in Park."
    if CS.brakePressed:
      return "Release the brake pedal."
    if abs(CS.steeringAngleDeg) > MAX_ANGLE:
      return "Straighten the wheels first."
    return None

  def _update(self, now: float, held: str | None, CS, engaged: bool) -> int | None:
    """Every 0.1 s. Returns the request to send."""
    if self.state == self.IDLE:
      if held is None:
        self.let_go = True
      elif self.let_go:
        self.let_go = False
        self.direction = held
        self.started = now
        self.real = self.ready = self.acc_state = self.eac_allowed = None
        self._go(self.WAIT, now, "Talking to the car.")
      return None

    if self.state == self.STOPPING:
      if now - self.since > STOP_TIME:
        self.state = self.IDLE
        return None
      return STOP

    elapsed = now - self.since
    if self.state == self.WAIT:
      refusal = self._refusal(CS, engaged)
      if held != self.direction:
        self._go(self.IDLE, now, "")
      elif refusal:
        self._go(self.IDLE, now, refusal)
      elif None not in (self.real, self.ready, self.acc_state, self.eac_allowed):
        if self.real[3] >> 4:
          self._go(self.IDLE, now, "The Tesla app is using Summon.")
        elif not self.eac_allowed:
          self._go(self.IDLE, now, "The car blocks automatic steering. Lock it and let it sleep, then try again.")
        else:
          self._go(self.PREPARING, now, "Preparing.")
          return PREPARE
      elif elapsed > WAIT_MAX:
        self._go(self.IDLE, now, "No answer from the car.")
      return None

    if held != self.direction:
      self._stop(now, "Stopped.")
      return STOP
    if engaged:
      self._stop(now, "Stopped: openpilot engaged.")
      return STOP
    if CS.brakePressed and self.state != self.MOVING:
      self._stop(now, "Stopped: brake pedal.")
      return STOP
    if now - self.started > HOLD_MAX:
      self._stop(now, f"Stopped after {HOLD_MAX:.0f} s.")
      return STOP

    if self.state == self.PREPARING:
      refusal = self._refusal(CS, engaged)
      if refusal or elapsed > PREPARE_MAX:
        self._stop(now, refusal or "The car isn't ready for Summon.")
        return STOP
      if not (self.ready and elapsed >= 0.3):
        return PREPARE
      self._go(self.STARTING, now, "Starting.")
      return REQUESTS[self.direction]

    if self.acc_state in (ACC_COMPLETE, ACC_ABORT):
      self._stop(now, "The car ended Summon.")
      return STOP
    if self.state == self.STARTING:
      if self.acc_state in ACC_DRIVING:
        self._go(self.MOVING, now, f"Driving {self.direction}.")
        return NONE
      if elapsed > START_MAX:
        self._stop(now, "The car didn't start.")
        return STOP
      return REQUESTS[self.direction]

    if self.acc_state not in ACC_DRIVING and elapsed > 1.0 and self.acc_state != 9:  # 9 is a pause, e.g. for an obstacle
      self._stop(now, "The car ended Summon.")
      return STOP
    return NONE

  def tx(self, CS, engaged: bool, now: float | None = None) -> list[CanData]:
    if not self.supported:
      return []
    now = time.monotonic() if now is None else now
    if now < self.next_step:
      return []
    self.next_step = now + STEP - 0.005
    before = (self.state, self.text)
    request = self._update(now, read_request(self.request_file, now), CS, engaged)
    if before != (self.state, self.text):
      self._write_status()
    if request is None or self.real is None:
      return []
    self.heartbeat = (self.heartbeat + 1) % 4
    dat = bytearray(self.real)
    dat[0] = (dat[0] & 0xF3) | (self.heartbeat << 2)
    dat[3] = (dat[3] & 0x0F) | (request << 4)
    return [CanData(ADDR_REQUEST, bytes(dat), 2)]

  def _write_status(self) -> None:
    try:
      with open(self.status_file + ".tmp", "w") as f:
        json.dump({"state": self.state, "text": self.text, "dir": self.direction}, f)
      os.replace(self.status_file + ".tmp", self.status_file)
    except OSError:
      pass
