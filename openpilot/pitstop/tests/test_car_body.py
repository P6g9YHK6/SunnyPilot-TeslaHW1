import json
import math
import os
import tempfile
import unittest
from types import SimpleNamespace as NS

from openpilot.pitstop.car_body import CarBodyCache, auto_height_settings, body_supported, sample_from_messages


def make_body(**kw):
  body = {"valid": True, "cabinTemp": 23., "outsideTemp": 5.5, "accelPedal": 0.128, "motorTorque": 45.25, "motorRpm": 936., "brakeStroke": 0.,
          "configValid": True, "airSuspension": True, "dualMotor": False, "rightHandDrive": False, "country": "CH",
          "parkSensorsFront": [500, 511, 511, 511, 511, 500], "parkSensorsRear": [500, 511, 511, 511, 511, 199],
          "screenHeight": 1, "autoHeightEnabled": True, "autoHeightAsked": 2, "autoHeightResult": "Asked for Medium after the shift into Drive"}
  body.update(kw)
  return NS(**body)


def make_cssp(body=None, gps=True, bearing=123.4):
  return NS(body=body or make_body(), carGpsValid=gps, carGpsLatitude=46.52, carGpsLongitude=6.63, carGpsBearing=bearing, carGpsAccuracy=3.2)


CS = NS(brakePressed=False, gearShifter="GearShifter.drive", vEgo=0., leftBlindspot=False, rightBlindspot=True,
        leftBlinker=False, rightBlinker=True)


class Clock:
  def __init__(self):
    self.t = 1000.

  def __call__(self):
    return self.t


class TestSample(unittest.TestCase):
  def test_sample(self):
    s = sample_from_messages(make_cssp(), CS)
    assert s is not None
    self.assertEqual({"cabin": 23., "outside": 5.5}, s["climate"])
    self.assertEqual("drive", s["drive"]["gear"])
    self.assertEqual(0.128, s["drive"]["accelPedal"])
    self.assertEqual("CH", s["config"]["country"])
    self.assertEqual([500, 511, 511, 511, 511, 199], s["parking"]["rear"])
    self.assertTrue(s["parking"]["blindRight"])
    self.assertTrue(s["parking"]["blinkerRight"])
    self.assertFalse(s["parking"]["blinkerLeft"])
    self.assertEqual({"screen": 1, "autoEnabled": True, "autoAsked": 2, "autoResult": "Asked for Medium after the shift into Drive"},
                     s["rideHeight"])
    self.assertEqual(123.4, s["gps"]["bearing"])

  def test_nan_and_missing(self):
    s = sample_from_messages(make_cssp(make_body(cabinTemp=math.nan, motorRpm=math.nan), bearing=-1.), None)
    assert s is not None
    self.assertIsNone(s["climate"]["cabin"])
    self.assertIsNone(s["drive"]["motorRpm"])
    self.assertIsNone(s["drive"]["gear"])
    self.assertIsNone(s["parking"]["blindLeft"])
    self.assertIsNone(s["gps"]["bearing"])
    json.dumps(s, allow_nan=False)

  def test_other_cars(self):
    self.assertIsNone(sample_from_messages(make_cssp(make_body(valid=False)), CS))


class TestCache(unittest.TestCase):
  def setUp(self):
    self.clock = Clock()
    self.dir = tempfile.TemporaryDirectory()
    self.path = os.path.join(self.dir.name, "car_body.json")

  def tearDown(self):
    self.dir.cleanup()

  def test_live_then_last_known(self):
    cache = CarBodyCache(self.path, clock=self.clock)
    self.assertFalse(cache.snapshot(False)["seen"])
    cache.update(sample_from_messages(make_cssp(), CS))
    live = cache.snapshot(True)
    self.assertTrue(live["climate"]["live"] and live["drive"]["live"])
    self.clock.t += 600
    parked = cache.snapshot(False)
    self.assertFalse(parked["climate"]["live"])
    self.assertEqual(600, parked["climate"]["ageS"])
    self.assertIsNone(parked["drive"])  # live-only groups disappear once the car is off
    self.assertIsNone(parked["parking"])

  def test_keeps_last_real_values(self):
    cache = CarBodyCache(None, clock=self.clock)
    cache.update(sample_from_messages(make_cssp(), CS))
    self.clock.t += 60
    # a new drive: the temperatures, the configuration and the GPS arrive a moment after the rest
    cache.update(sample_from_messages(make_cssp(make_body(cabinTemp=math.nan, outsideTemp=math.nan, configValid=False), gps=False), CS))
    snap = cache.snapshot(True)
    self.assertEqual(23., snap["climate"]["cabin"])
    self.assertEqual(60, snap["climate"]["ageS"])
    self.assertTrue(snap["config"]["valid"])
    self.assertTrue(snap["gps"]["valid"])
    self.assertEqual(0, snap["drive"]["ageS"])

  def test_saved_and_reloaded(self):
    cache = CarBodyCache(self.path, clock=self.clock)
    cache.update(sample_from_messages(make_cssp(), CS))
    cache.save()
    self.assertTrue(os.path.exists(self.path))
    self.clock.t += 3600
    again = CarBodyCache(self.path, clock=self.clock).snapshot(False)
    self.assertEqual("CH", again["config"]["country"])
    self.assertEqual(3600, again["config"]["ageS"])
    self.assertIsNone(again["drive"])

  def test_save_rate_limited(self):
    cache = CarBodyCache(self.path, clock=self.clock)
    cache.update(sample_from_messages(make_cssp(), CS))
    cache.save()
    os.remove(self.path)
    self.clock.t += 5
    cache.update(sample_from_messages(make_cssp(), CS))
    cache.save()
    self.assertFalse(os.path.exists(self.path))
    cache.save(force=True)
    self.assertTrue(os.path.exists(self.path))

  def test_bad_file(self):
    with open(self.path, "w") as f:
      f.write("{not json")
    self.assertFalse(CarBodyCache(self.path, clock=self.clock).snapshot(False)["seen"])


class FakeParams:
  def __init__(self, values):
    self.values = values

  def get(self, key):
    return self.values.get(key)

  def get_bool(self, key):
    return bool(self.values.get(key))


class TestSettings(unittest.TestCase):
  def test_auto_height_settings(self):
    self.assertEqual({"enabled": False, "park": 1, "drive": 2}, auto_height_settings(FakeParams({})))
    self.assertEqual({"enabled": True, "park": 0, "drive": 4},
                     auto_height_settings(FakeParams({"TeslaAutoHeight": True, "TeslaAutoHeightPark": 0, "TeslaAutoHeightDrive": 4})))

  def test_supported(self):
    self.assertEqual({"body": True, "autoHeight": True}, body_supported({"brand": "tesla"}, {"flags": 32}))
    self.assertEqual({"body": False, "autoHeight": False}, body_supported({"brand": "tesla"}, {"flags": 0}))
    self.assertEqual({"body": False, "autoHeight": False}, body_supported({"brand": "toyota"}, {"flags": 32}))
    self.assertEqual({"body": False, "autoHeight": False}, body_supported(None, None))


if __name__ == "__main__":
  unittest.main()
