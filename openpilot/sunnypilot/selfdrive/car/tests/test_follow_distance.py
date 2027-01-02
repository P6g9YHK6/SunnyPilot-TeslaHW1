import unittest

from openpilot.cereal import log
from openpilot.sunnypilot.selfdrive.car.follow_distance import FollowDistanceDial, personality_for

P = log.LongitudinalPersonality


class TestFollowDistance(unittest.TestCase):
  def test_mapping(self):
    expected = {0: None, 1: P.aggressive, 2: P.aggressive, 3: P.standard, 4: P.standard, 5: P.standard, 6: P.relaxed, 7: P.relaxed, 8: None}
    for distance, personality in expected.items():
      self.assertEqual(personality, personality_for(distance), distance)

  def test_first_reading_is_silent(self):
    d = FollowDistanceDial()
    self.assertEqual((P.aggressive, False), d.update(1, P.relaxed))

  def test_dial_moves(self):
    d = FollowDistanceDial()
    d.update(4, P.standard)
    self.assertEqual((P.standard, False), d.update(4, P.standard))
    self.assertEqual((P.standard, False), d.update(5, P.standard))  # same band
    self.assertEqual((P.relaxed, True), d.update(6, P.standard))
    self.assertEqual((P.aggressive, True), d.update(2, P.relaxed))

  def test_settings_choice_kept_until_the_dial_moves(self):
    d = FollowDistanceDial()
    d.update(4, P.standard)
    self.assertEqual((P.relaxed, False), d.update(4, P.relaxed))  # picked in the settings
    self.assertEqual((P.standard, True), d.update(5, P.relaxed))

  def test_unknown_ignored(self):
    d = FollowDistanceDial()
    d.update(4, P.standard)
    self.assertEqual((P.standard, False), d.update(0, P.standard))
    self.assertEqual((P.standard, False), d.update(4, P.standard))
