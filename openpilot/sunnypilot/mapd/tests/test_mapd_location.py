import os
import tempfile
import unittest
from unittest import mock

from openpilot.sunnypilot.mapd import mapd_manager


class TestClearOtherLocationData(unittest.TestCase):
  def setUp(self):
    self.root = tempfile.mkdtemp()
    patcher = mock.patch.object(mapd_manager.Paths, "mapd_root", return_value=self.root)
    patcher.start()
    self.addCleanup(patcher.stop)
    self.tile = os.path.join(self.root, "offline", "50", "8")
    os.makedirs(self.tile)

  def test_unmarked_data_is_removed(self):
    # data left by a download from before the marker existed (the DE tiles that outlived the switch to CH)
    mapd_manager.clear_other_location_data('{"nations": ["CH"]}')
    self.assertFalse(os.path.exists(self.tile))

  def test_same_location_keeps_data(self):
    mapd_manager.clear_other_location_data('{"nations": ["CH"]}')
    os.makedirs(self.tile)
    mapd_manager.clear_other_location_data('{"nations": ["CH"]}')
    self.assertTrue(os.path.exists(self.tile))

  def test_switching_country_removes_data(self):
    mapd_manager.clear_other_location_data('{"nations": ["DE"]}')
    os.makedirs(self.tile)
    mapd_manager.clear_other_location_data('{"nations": ["CH"]}')
    self.assertFalse(os.path.exists(self.tile))
