import tempfile
import unittest
from pathlib import Path
from unittest import mock

from openpilot.tools.joystick import evdev_gamepad as eg

XBOX_KEYS = "7cdb000000000000 0 0 0 0"  # from the comma, 8BitDo receiver
FINGERPRINT_KEYS = "3f0000000000 0 0 0 0 0 400 0 100000 100000000000 14000000000000 0"


class TestEvdevGamepad(unittest.TestCase):
  def setUp(self):
    tmp = tempfile.TemporaryDirectory()
    self.addCleanup(tmp.cleanup)
    self.sys, self.dev = Path(tmp.name) / "sys", Path(tmp.name) / "dev"
    self.sys.mkdir()
    self.dev.mkdir()
    for name, value in (("SYS_INPUT", self.sys), ("DEV_INPUT", self.dev), ("UNPLUGGED_WAIT", 0.)):
      patcher = mock.patch.object(eg, name, value)
      patcher.start()
      self.addCleanup(patcher.stop)

  def _device(self, event, name, keys):
    (self.sys / event / "device/capabilities").mkdir(parents=True)
    (self.sys / event / "device/name").write_text(name + "\n")
    (self.sys / event / "device/capabilities/key").write_text(keys + "\n")

  def test_finds_only_the_gamepad(self):
    self._device("event1", "qbt1000_key_input", FINGERPRINT_KEYS)
    self._device("event2", "touch", "0")
    self._device("event3", "Microsoft X-Box 360 pad", XBOX_KEYS)
    self.assertEqual([("Microsoft X-Box 360 pad", self.dev / "event3")], [(g.name, g.path) for g in eg.DeviceManager().gamepads])

  def test_events_then_unplugged(self):
    events = [(eg.EV_ABS, 3, -32768), (0, 0, 0), (4, 4, 1), (eg.EV_ABS, 5, 255), (eg.EV_KEY, 0x133, 1)]
    (self.dev / "event3").write_bytes(b"".join(eg.EVENT.pack(0, 0, *e) for e in events))
    pad = eg.Gamepad(self.dev / "event3", "pad")
    self.assertEqual([("ABS_RX", -32768), ("ABS_RZ", 255), ("BTN_NORTH", 1)], [tuple(pad.read()) for _ in range(3)])
    with self.assertRaises(OSError):
      pad.read()
    self.assertIsNone(pad.fd)

  def test_no_gamepad(self):
    with mock.patch.object(eg, "devices", eg.DeviceManager()), self.assertRaises(eg.UnpluggedError):
      eg.get_gamepad()


class TestJoystickMapping(unittest.TestCase):
  path = Path("/dev/input/event3")

  def _joystick(self, gamepads):
    from openpilot.tools.joystick import joystick_control as jc
    devices = mock.Mock(gamepads=gamepads)
    for name, value in (("input_devices", devices), ("HARDWARE", mock.Mock(get_device_type=lambda: "mici"))):
      patcher = mock.patch.object(jc, name, value)
      patcher.start()
      self.addCleanup(patcher.stop)
    return jc, jc.Joystick()

  def _send(self, jc, joystick, *event):
    with mock.patch.object(jc, "get_gamepad", return_value=[eg.InputEvent(*event)]):
      joystick.update()
    return [joystick.axes_values[a] for a in joystick.axes_order]

  def test_xbox_axes(self):
    jc, joystick = self._joystick([eg.Gamepad(self.path, "Microsoft X-Box 360 pad")])
    self.assertEqual([1., 0.], self._send(jc, joystick, "ABS_RZ", 255))  # right trigger: gas
    self.assertEqual([0., 0.], self._send(jc, joystick, "ABS_RZ", 0))
    self.assertEqual([-1., 0.], self._send(jc, joystick, "ABS_Z", 255))  # left trigger: brake
    self.assertEqual([0., 0.], self._send(jc, joystick, "ABS_Z", 0))
    self.assertEqual([0., 1.], self._send(jc, joystick, "ABS_RX", -32768))  # right stick to the left: steer left
    self.assertEqual([0., -1.], self._send(jc, joystick, "ABS_RX", 32767))

  def test_unplugged_resets_the_axes(self):
    jc, joystick = self._joystick([])
    joystick.axes_values = dict.fromkeys(joystick.axes_values, 1.)
    with mock.patch.object(jc, "get_gamepad", side_effect=OSError), mock.patch.object(jc, "DeviceManager", eg.DeviceManager):
      joystick.update()
    self.assertEqual([0., 0.], [joystick.axes_values[a] for a in joystick.axes_order])

  def test_late_gamepad_keeps_the_old_axes_readable(self):
    # send_thread reads axes_order and axes_values while the mapping changes
    jc, joystick = self._joystick([])
    before = joystick.axes_order
    jc.input_devices.gamepads = [eg.Gamepad(self.path, "Microsoft X-Box 360 pad")]
    joystick._detect_mapping()
    self.assertNotEqual(before, joystick.axes_order)
    for axis in (*before, *joystick.axes_order):
      self.assertIn(axis, joystick.axes_values)


if __name__ == "__main__":
  unittest.main()
