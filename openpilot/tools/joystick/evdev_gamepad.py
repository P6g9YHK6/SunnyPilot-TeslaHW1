"""Gamepads on the comma, read straight from the kernel, with the parts of the inputs package joystick_control uses.

inputs finds gamepads by their /dev/input/by-id and by-path links. AGNOS makes none for them, so inputs sees no gamepad
and then crashes on the light of an Xbox pad.
"""
import os
import struct
import time
from pathlib import Path
from typing import NamedTuple

SYS_INPUT = Path("/sys/class/input")
DEV_INPUT = Path("/dev/input")

EV_KEY, EV_ABS = 1, 3
BTN_GAMEPAD = 0x130  # every gamepad has this button, nothing else does
CODES = {
  (EV_ABS, 0): "ABS_X", (EV_ABS, 1): "ABS_Y", (EV_ABS, 2): "ABS_Z",
  (EV_ABS, 3): "ABS_RX", (EV_ABS, 4): "ABS_RY", (EV_ABS, 5): "ABS_RZ",
  (EV_KEY, 0x130): "BTN_SOUTH", (EV_KEY, 0x131): "BTN_EAST", (EV_KEY, 0x133): "BTN_NORTH", (EV_KEY, 0x134): "BTN_WEST",
}
EVENT = struct.Struct("llHHi")  # struct input_event
UNPLUGGED_WAIT = 0.1  # s, so waiting for a gamepad doesn't take a whole core


class UnpluggedError(RuntimeError):
  pass


class InputEvent(NamedTuple):
  code: str
  state: int


def has_key(capabilities: str, key: int) -> bool:
  """capabilities: 64 bit hex words, the highest first."""
  words = capabilities.split()[::-1]
  word, bit = divmod(key, 64)
  return word < len(words) and bool(int(words[word], 16) >> bit & 1)


class Gamepad:
  def __init__(self, path: Path, name: str):
    self.path = path
    self.name = name
    self.fd: int | None = None

  def read(self) -> InputEvent:
    """Waits for the next stick, trigger or button event. OSError once the gamepad is gone."""
    try:
      if self.fd is None:
        self.fd = os.open(self.path, os.O_RDONLY)
      while True:
        data = os.read(self.fd, EVENT.size)
        if len(data) < EVENT.size:
          raise OSError(f"{self.path} closed")
        _, _, event_type, code, value = EVENT.unpack(data)
        if (event_type, code) in CODES:
          return InputEvent(CODES[(event_type, code)], value)
    except OSError:
      self.close()
      raise

  def close(self) -> None:
    if self.fd is not None:
      os.close(self.fd)
      self.fd = None


class DeviceManager:
  def __init__(self):
    self.gamepads: list[Gamepad] = []
    for device in sorted(SYS_INPUT.glob("event*")):
      try:
        if has_key((device / "device/capabilities/key").read_text(), BTN_GAMEPAD):
          self.gamepads.append(Gamepad(DEV_INPUT / device.name, (device / "device/name").read_text().strip()))
      except OSError:  # unplugged meanwhile
        continue


devices = DeviceManager()


def get_gamepad() -> list[InputEvent]:
  try:
    if not devices.gamepads:
      raise UnpluggedError("No gamepad found.")
    return [devices.gamepads[0].read()]
  except (OSError, UnpluggedError):
    time.sleep(UNPLUGGED_WAIT)
    raise
