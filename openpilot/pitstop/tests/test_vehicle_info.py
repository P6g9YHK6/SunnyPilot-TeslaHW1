import unittest

from openpilot.pitstop.vehicle_info import car_profile, decode_flags, drive_checks, fw_text, humanize

CAR_LIST = {
  "Tesla Model S (with HW1) 2014-16": {"platform": "TESLA_MODEL_S_HW1", "make": "Tesla", "brand": "tesla"},
  "Tesla Model 3 (with HW3) 2019-23": {"platform": "TESLA_MODEL_3", "make": "Tesla", "brand": "tesla"},
}
CP = {"carFingerprint": "TESLA_MODEL_S_HW1", "brand": "tesla", "fingerprintSource": "fw", "carVin": "0" * 17,
      "steerControlType": "angle", "minSteerSpeed": 0., "openpilotLongitudinalControl": True,
      "safetyModels": ["teslaLegacy"], "steerRatio": 15., "flags": 0}
SP = {"flags": 32 | 64, "safetyParam": 16 | 32}
PANDA = {"type": "dos", "harness": "normal", "ignition_line": True, "safety_model": "teslaLegacy", "faults": []}
CAR = {"canValid": True, "canTimeout": False, "canErrorCounter": 0, "vEgo": 20., "gear": "drive",
       "cruiseAvailable": True, "cruiseEnabled": False}


def statuses(result):
  return {c["label"]: c["status"] for g in result["groups"] for c in g["checks"]}


class TestVehicleInfo(unittest.TestCase):
  def test_humanize(self):
    self.assertEqual("Steer temp unavailable", humanize("steerTempUnavailable"))
    self.assertEqual("Set speed follow", humanize("SET_SPEED_FOLLOW"))
    self.assertEqual("MADS stalk", humanize("MADS_STALK"))
    self.assertEqual("Flag HW1", humanize("FLAG_HW1"))

  def test_fw_text(self):
    self.assertEqual("ABC-12", fw_text(b"ABC-12\x00\x00"))
    self.assertEqual("01ff", fw_text(b"\x01\xff"))

  def test_profile_unknown_without_car_params(self):
    self.assertFalse(car_profile(None, None, CAR_LIST, None)["known"])

  def test_profile_names_and_flags(self):
    p = car_profile(CP, SP, CAR_LIST, None)
    self.assertTrue(p["known"])
    self.assertEqual(["Tesla Model S (with HW1) 2014-16"], p["names"])
    self.assertIsNone(p["vin"])  # all zeros is no VIN
    self.assertIn("MADS stalk", p["flags"]["sunnypilot"])
    self.assertIn("Set speed follow", p["flags"]["safety"])
    self.assertNotIn("Set speed follow", p["flags"]["car"])

  def test_decode_flags_unknown_brand(self):
    self.assertEqual({"car": [], "sunnypilot": [], "safety": []}, decode_flags("nosuchbrand", 7, 7, 7))

  def test_parked_is_not_blocked(self):
    r = drive_checks(car_profile(CP, SP, CAR_LIST, None), {"onroad": False, "pandas": [PANDA], "car": CAR})
    self.assertEqual("parked", r["verdict"])
    self.assertEqual("idle", statuses(r)["CAN messages"])  # stale carState is not used when parked

  def test_onroad_ready(self):
    r = drive_checks(car_profile(CP, SP, CAR_LIST, None), {
      "onroad": True, "pandas": [PANDA], "car": CAR, "selfdrive": {"state": "disabled", "engageable": True},
      "processes": [{"name": "card", "should_run": True, "running": True}]})
    self.assertEqual("ready", r["verdict"], statuses(r))

  def test_onroad_problems(self):
    snap = {"onroad": True, "pandas": [{**PANDA, "safety_model": "silent"}],
            "car": {**CAR, "steerFaultPermanent": True, "doorOpen": True},
            "events": [{"name": "doorOpen", "kinds": ["noEntry"]}],
            "processes": [{"name": "controlsd", "should_run": True, "running": False}]}
    s = statuses(drive_checks(car_profile(CP, SP, CAR_LIST, None), snap))
    self.assertEqual("bad", s["Panda safety"])
    self.assertEqual("bad", s["Steering system"])
    self.assertEqual("bad", s["Doors"])
    self.assertEqual("warn", s["Door open"])
    self.assertEqual("bad", s["Driving processes"])

  def test_driver_side(self):
    snap = {"onroad": True, "pandas": [PANDA], "car": CAR, "dms": {"wheelSide": "right", "faceDetected": True}}
    r = drive_checks(car_profile(CP, SP, CAR_LIST, None), snap)
    side = next(c for g in r["groups"] for c in g["checks"] if c["label"] == "Driver side")
    self.assertEqual("right-hand drive", side["value"])


if __name__ == "__main__":
  unittest.main()
