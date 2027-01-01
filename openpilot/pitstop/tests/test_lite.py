import unittest
import urllib.parse

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from openpilot.common.params import ParamKeyType
from openpilot.pitstop.handlers import HandlerMixin
from openpilot.pitstop.lite import LiteMixin, kept_value, shown_range, shown_value

TYPES = {
  "TeslaCoopSteering": ParamKeyType.BOOL, "TeslaSetSpeedFollowsLimit": ParamKeyType.BOOL, "LongitudinalPersonality": ParamKeyType.INT,
  "AutoLaneChangeTimer": ParamKeyType.INT, "LaneTurnDesire": ParamKeyType.BOOL, "LaneTurnValue": ParamKeyType.FLOAT,
  "BlinkerPauseLateralControl": ParamKeyType.INT, "SpeedLimitMode": ParamKeyType.INT, "IsMetric": ParamKeyType.BOOL,
  "IsOffroad": ParamKeyType.BOOL, "ParamsVersion": ParamKeyType.INT, "DisableUpdates": ParamKeyType.BOOL,
}


class FakeParams:
  def __init__(self, **values):
    self.values = {"LaneTurnValue": 19.0, "LongitudinalPersonality": 1, "AutoLaneChangeTimer": 0, "SpeedLimitMode": 0,
                   "BlinkerPauseLateralControl": 0, "IsOffroad": True, **values}

  def get(self, key, return_default=False, block=False):
    return self.values.get(key)

  def get_bool(self, key, block=False):
    return bool(self.values.get(key, False))

  def put(self, key, value):
    self.values[key] = value

  def put_bool(self, key, value):
    self.values[key] = bool(value)

  def remove(self, key):
    self.values.pop(key, None)

  def get_type(self, key):
    return TYPES[key]


class FakeServer(LiteMixin, HandlerMixin):
  def __init__(self, metric=True, live=None):
    self.params = FakeParams(IsMetric=metric)
    self._setting_gates = None
    self._is_engaged = False
    self._cockpit_live = live
    self._nav_position = None
    self.destination = None
    self.cleared = False

  def _nav_current_destination(self):
    return self.destination

  def _nav_load_places(self):
    return {"home": {"name": "Home", "latitude": 46.2, "longitude": 6.1}, "work": None, "favorites": [], "recents": []}

  def _nav_apply_destination(self, place, source="pitstop"):
    self.destination = {**place, "source": source}
    return self.destination

  def _nav_clear_destination(self, reason=""):
    self.cleared = True
    self.destination = None

  def _health_response(self):
    return web.json_response({"problems": [{"severity": "warning", "text": "Panda faults: <x>"}],
                              "system": {"started": False, "agnos_current": "20.8", "agnos_expected": "20.8", "exited_processes": []},
                              "pandas": [{"type": "cuatro", "faults": [], "safety_tx_blocked": 3}], "car": {"fingerprint": "TESLA_MODEL_S_HW1"}})

  async def handle_models_active(self, request):
    return web.json_response({"displayName": "Springbok"})


ONROAD = {
  "onroad": True, "isMetric": True, "sample": {"v": 27.78, "vSet": 30.0, "vLimit": 27.78}, "gear": "drive", "cruiseEnabled": True,
  "state": "enabled", "alert": {"text1": "Take <b>control</b>", "text2": "now", "status": "critical"}, "madsState": "enabled",
  "lead": {"present": True, "dRel": 42.0, "vLead": 25.0}, "speedLimit": {"final": 27.78, "source": "car"}, "follow": {"state": "idle"},
}


class TestConversion(unittest.TestCase):
  def test_lane_turn_speed_in_kph(self):
    self.assertEqual(31, shown_value("LaneTurnValue", "19.0", True))
    self.assertEqual("19.88", kept_value("LaneTurnValue", 32, True))
    self.assertEqual((9, 32, 1), shown_range("LaneTurnValue", {"min": 5, "max": 20, "step": 1}, True))

  def test_imperial_and_other_keys_unchanged(self):
    self.assertEqual(19, shown_value("LaneTurnValue", "19.0", False))
    self.assertEqual("19", kept_value("LaneTurnValue", 19, False))
    self.assertEqual("3", kept_value("AutoLaneChangeTimer", 3, True))


class TestLitePages(unittest.IsolatedAsyncioTestCase):
  async def client(self, server):
    app = web.Application()
    server.lite_routes(app)
    c = TestClient(TestServer(app))
    await c.start_server()
    self.addAsyncCleanup(c.close)
    return c

  def assertLight(self, text):
    self.assertNotIn("<script", text.lower())
    self.assertNotIn("<link", text.lower())
    self.assertLess(len(text.encode()), 10_000)

  async def test_drive_parked(self):
    c = await self.client(FakeServer())
    r = await c.get("/lite")
    text = await r.text()
    self.assertEqual(200, r.status)
    self.assertIn("Parked", text)
    self.assertIn('http-equiv="refresh"', text)
    self.assertLight(text)

  async def test_drive_onroad(self):
    c = await self.client(FakeServer(live=ONROAD))
    text = await (await c.get("/lite")).text()
    self.assertIn(">100<", text)  # 27.78 m/s in km/h
    self.assertIn("Take &lt;b&gt;control&lt;/b&gt;", text)
    self.assertIn("42 m", text)
    self.assertLight(text)

  async def test_settings_page(self):
    c = await self.client(FakeServer())
    text = await (await c.get("/lite/settings")).text()
    for title in ("Cooperative Steering", "Use Lane Turn Desires", "Auto Lane Change by Blinker", "Use Metric System"):
      self.assertIn(title, text)
    self.assertIn("31 km/h", text)
    self.assertLight(text)

  async def post(self, c, path, data):
    return await c.post(path, data=data, allow_redirects=False)

  def location(self, r):
    loc = urllib.parse.urlsplit(r.headers["Location"])
    return loc.path, dict(urllib.parse.parse_qsl(loc.query))

  async def test_set_converts_and_clamps(self):
    s = FakeServer()
    c = await self.client(s)
    r = await self.post(c, "/lite/set", {"key": "LaneTurnValue", "value": "32"})
    self.assertEqual(303, r.status)
    self.assertAlmostEqual(19.88, s.params.values["LaneTurnValue"])
    await self.post(c, "/lite/set", {"key": "LaneTurnValue", "value": "100"})
    self.assertLessEqual(s.params.values["LaneTurnValue"], 20)
    await self.post(c, "/lite/set", {"key": "LaneTurnValue", "value": "1"})
    self.assertGreaterEqual(s.params.values["LaneTurnValue"], 5)

  async def test_set_toggle_and_option(self):
    s = FakeServer()
    c = await self.client(s)
    await self.post(c, "/lite/set", {"key": "LaneTurnDesire", "value": "1"})
    self.assertTrue(s.params.values["LaneTurnDesire"])
    await self.post(c, "/lite/set", {"key": "AutoLaneChangeTimer", "value": "3"})
    self.assertEqual(3, s.params.values["AutoLaneChangeTimer"])

  async def test_set_refuses_other_keys_and_bad_values(self):
    s = FakeServer()
    c = await self.client(s)
    before = dict(s.params.values)
    for data in ({"key": "DisableUpdates", "value": "1"}, {"key": "AutoLaneChangeTimer", "value": "9"},
                 {"key": "LaneTurnDesire", "value": "yes"}):
      r = await self.post(c, "/lite/set", data)
      self.assertEqual("1", self.location(r)[1].get("err"))
    self.assertEqual(before, s.params.values)

  async def test_set_respects_gates(self):
    s = FakeServer()

    def blocked(key):
      raise web.HTTPConflict(text=f"{key}: disengage first")
    s._check_setting_write = blocked
    c = await self.client(s)
    r = await self.post(c, "/lite/set", {"key": "TeslaCoopSteering", "value": "1"})
    path, query = self.location(r)
    self.assertEqual("/lite/settings", path)
    self.assertIn("disengage first", query["msg"])
    self.assertNotIn("TeslaCoopSteering", s.params.values)

  async def test_nav_go_and_clear(self):
    s = FakeServer()
    c = await self.client(s)
    text = await (await c.get("/lite/nav")).text()
    self.assertIn("Home", text)
    self.assertLight(text)
    await self.post(c, "/lite/nav/go", {"name": "Lake", "address": "", "latitude": "46.2", "longitude": "6.15"})
    self.assertEqual("Lake", s.destination["name"])
    self.assertEqual("pitstop", s.destination["source"])
    r = await self.post(c, "/lite/nav/go", {"name": "x", "latitude": "999", "longitude": "0"})
    self.assertEqual("1", self.location(r)[1].get("err"))
    await self.post(c, "/lite/nav/clear", {})
    self.assertTrue(s.cleared)

  async def test_nav_coordinates_search(self):
    c = await self.client(FakeServer())
    text = await (await c.get("/lite/nav", params={"q": "46.2, 6.15"})).text()
    self.assertIn("46.20000, 6.15000", text)

  async def test_status_page(self):
    c = await self.client(FakeServer())
    text = await (await c.get("/lite/status")).text()
    self.assertIn("Panda faults: &lt;x&gt;", text)
    self.assertIn("Springbok", text)
    self.assertIn("TESLA_MODEL_S_HW1", text)
    self.assertLight(text)


if __name__ == "__main__":
  unittest.main()
