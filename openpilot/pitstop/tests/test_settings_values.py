import unittest
from typing import Any, cast

from openpilot.common.params import ParamKeyType
from openpilot.pitstop.utils import UtilMixin

TYPES = {"Toggle": ParamKeyType.BOOL, "Flag": ParamKeyType.BOOL, "Mode": ParamKeyType.INT, "Ratio": ParamKeyType.FLOAT, "Name": ParamKeyType.STRING,
         "ParamsVersion": ParamKeyType.INT}
DEFAULTS = {"Toggle": True, "Mode": 1}


class FakeParams:
  def __init__(self, values=None):
    self.values = dict(values or {})

  def get(self, key):
    if key not in TYPES:
      raise KeyError(key)
    return self.values.get(key)

  def get_type(self, key):
    return TYPES[key]

  def get_default_value(self, key):
    return DEFAULTS.get(key)

  def put(self, key, value):
    self.values[key] = value

  def put_bool(self, key, value):
    self.values[key] = bool(value)

  def remove(self, key):
    self.values.pop(key, None)


class Server(UtilMixin):
  def __init__(self, values=None):
    self.fake = FakeParams(values)
    self.params = cast(Any, self.fake)


class TestSettingsValues(unittest.TestCase):
  def test_unset_setting_reads_its_default(self):
    s = Server()
    self.assertEqual("1", s._setting_value("Toggle"))  # what sunnylink and the device use, not "nothing"
    self.assertEqual("1", s._setting_value("Mode"))
    self.assertIsNone(s._setting_value("Name"))
    s.fake.values["Toggle"] = False
    self.assertEqual("0", s._setting_value("Toggle"))

  def test_defaults_for_the_changed_mark(self):
    s = Server({"Toggle": False, "Mode": 3})
    self.assertEqual("1", s._setting_default("Toggle"))
    self.assertEqual("0", s._setting_default("Flag"))  # a toggle without a declared default is off
    self.assertEqual("1", s._setting_default("Mode"))  # the default, not the stored 3
    self.assertIsNone(s._setting_default("Name"))

  def test_writes_use_the_declared_type(self):
    s = Server()
    s._smart_put("Mode", "1")  # unset int param: used to be stored as a bool
    self.assertEqual(1, s.fake.values["Mode"])
    self.assertIs(type(s.fake.values["Mode"]), int)
    s._smart_put("Ratio", "1")
    self.assertEqual(1.0, s.fake.values["Ratio"])
    self.assertIs(type(s.fake.values["Ratio"]), float)
    s._smart_put("Toggle", "0")
    self.assertIs(False, s.fake.values["Toggle"])
    s._smart_put("Name", "1")
    self.assertEqual("1", s.fake.values["Name"])

  def test_empty_value_goes_back_to_default(self):
    s = Server({"Mode": 3})
    s._smart_put("Mode", "")
    self.assertNotIn("Mode", s.fake.values)

  def test_unknown_key_is_refused(self):
    with self.assertRaises(ValueError):
      Server()._smart_put("NoSuchKey", "1")

  def test_writes_bump_params_version_like_sunnylink(self):
    s = Server({"ParamsVersion": 4})
    s._smart_put("Mode", "2")
    self.assertEqual(5, s.fake.values["ParamsVersion"])


if __name__ == "__main__":
  unittest.main()
