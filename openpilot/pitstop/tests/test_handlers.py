import unittest

from openpilot.pitstop.handlers import mask_secret


class TestMaskSecret(unittest.TestCase):
  def test_shows_only_first_and_last(self):
    self.assertEqual("s******3", mask_secret("swordfi3"))
    self.assertEqual("**", mask_secret("ab"))
    self.assertEqual("", mask_secret(""))


if __name__ == "__main__":
  unittest.main()
