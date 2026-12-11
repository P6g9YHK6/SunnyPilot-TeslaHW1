"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import json
import platform

import openpilot.cereal.messaging as messaging
from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.sunnypilot.mapd.live_map_data.osm_map_data import OsmMapData


class TestOsmMapData(OpenpilotTestCase):
  """The mapd binary reads its position from the memory params as JSON, so mapd_manager has to feed it."""

  LATITUDE = 32.875134
  LONGITUDE = -117.209777
  BEARING = 90.0

  def setup_method(self):
    self.mem_params = Params("/dev/shm/params") if platform.system() != "Darwin" else Params()
    self.mem_params.remove("LastGPSPosition")
    self.map_data = OsmMapData()
    self.pm = messaging.PubMaster(['gpsLocationSP'])

  def location_message(self, has_fix: bool):
    msg = messaging.new_message('gpsLocationSP', valid=has_fix)
    location = msg.gpsLocationSP
    location.hasFix = has_fix
    location.latitude, location.longitude, location.bearingDeg = self.LATITUDE, self.LONGITUDE, self.BEARING
    return msg

  def send_location(self, has_fix: bool) -> None:
    # the first exchange synchronizes the PUB/SUB connection, the second one is actually received
    self.pm.send('gpsLocationSP', self.location_message(has_fix))
    self.map_data.sm.update(1000)
    self.pm.send('gpsLocationSP', self.location_message(has_fix))
    self.map_data.sm.update(1000)

  def read_position(self) -> dict:
    value = self.mem_params.get("LastGPSPosition")
    self.assertIsNotNone(value, "LastGPSPosition was not written for mapd")
    return json.loads(value)

  def test_writes_position_for_mapd(self):
    self.send_location(True)
    self.map_data.tick()

    position = self.read_position()
    self.assertAlmostEqual(position['latitude'], self.LATITUDE, delta=1e-6)
    self.assertAlmostEqual(position['longitude'], self.LONGITUDE, delta=1e-6)
    self.assertAlmostEqual(position['bearing'], self.BEARING, delta=1e-6)

  def test_uses_car_gps_without_a_localizer_fix(self, mocker):
    car_state_sp = mocker.MagicMock(carGpsValid=True, carGpsLatitude=46.5, carGpsLongitude=6.5, carGpsBearing=123.5)
    location = mocker.MagicMock(hasFix=False)
    self.map_data.sm = mocker.MagicMock()
    self.map_data.sm.__getitem__.side_effect = {'gpsLocationSP': location, 'carStateSP': car_state_sp}.__getitem__
    self.map_data.sm.valid = {'gpsLocationSP': False, 'carStateSP': True}
    self.map_data.update_location()

    position = self.read_position()
    self.assertAlmostEqual(position['latitude'], 46.5, delta=1e-6)
    self.assertAlmostEqual(position['longitude'], 6.5, delta=1e-6)
    self.assertAlmostEqual(position['bearing'], 123.5, delta=1e-6)

  def test_invalid_localizer_keeps_last_known_position(self):
    self.send_location(True)
    self.map_data.tick()

    self.send_location(False)
    self.map_data.tick()

    position = self.read_position()
    self.assertAlmostEqual(position['latitude'], self.LATITUDE, delta=1e-6)
    self.assertAlmostEqual(position['longitude'], self.LONGITUDE, delta=1e-6)
