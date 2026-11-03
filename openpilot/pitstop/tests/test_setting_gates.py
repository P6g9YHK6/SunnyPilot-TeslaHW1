import json
import os
import unittest

from openpilot.pitstop.setting_gates import EXCLUSIVE_DEBUG_MODES, collect_setting_gates, debug_modes_to_clear, write_block_reason

SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "sunnypilot", "sunnylink", "settings_ui.json")


class TestSettingGates(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    with open(SCHEMA_PATH) as f:
      cls.gates = collect_setting_gates(json.load(f))

  def _reason(self, key, offroad, engaged):
    return write_block_reason(self.gates.get(key), offroad, engaged)

  def test_device_only(self):
    self.assertIsNotNone(self._reason("SshEnabled", True, False))

  def test_not_engaged(self):
    self.assertIsNotNone(self._reason("OffroadMode", False, True))
    self.assertIsNone(self._reason("OffroadMode", False, False))

  def test_section_rules_apply_to_items(self):
    self.assertIsNotNone(self._reason("CustomAccShortPressIncrement", False, False))

  def test_maneuvers_writable_only_offroad(self):
    for key in ("LateralManeuverMode", "LongitudinalManeuverMode"):
      self.assertIsNone(self._reason(key, True, False))
      self.assertIsNotNone(self._reason(key, False, False))

  def test_quickboot_not_device_only(self):
    self.assertFalse(self.gates["QuickBootToggle"]["blocked"])

  def test_unknown_key_is_not_gated(self):
    self.assertIsNone(self._reason("NotASetting", False, True))

  def test_enabling_a_debug_mode_clears_the_others(self):
    for key in EXCLUSIVE_DEBUG_MODES:
      cleared = debug_modes_to_clear(key, True)
      self.assertEqual(set(EXCLUSIVE_DEBUG_MODES) - {key}, set(cleared))
      self.assertEqual((), debug_modes_to_clear(key, False))
    self.assertEqual((), debug_modes_to_clear("Mads", True))


if __name__ == "__main__":
  unittest.main()
