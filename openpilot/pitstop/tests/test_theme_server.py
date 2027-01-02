import os
import tempfile
import unittest
import urllib.parse
from types import SimpleNamespace
from unittest import mock

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from openpilot.common.params import ParamKeyType
from openpilot.pitstop import server_views as lite
from openpilot.pitstop import themes
from openpilot.pitstop.drive_recorder import flag_bits
from openpilot.pitstop.handlers import HandlerMixin
from openpilot.pitstop.server_views import ServerViewsMixin, kept_value, shown_range, shown_value
from openpilot.pitstop.theme_server import ServerThemeMixin
from openpilot.pitstop.themes import ThemesMixin
from openpilot.pitstop.lite_rules import evaluate_rule

# what the comma reports for the Model S HW1
CAPS = {"has_longitudinal_control": True, "has_icbm": False, "icbm_available": False, "torque_allowed": False, "brand": "tesla",
        "pcm_cruise": True, "alpha_long_available": True, "steer_control_type": "angle", "has_bsm": True, "is_release": False,
        "is_sp_release": False, "is_development": True, "tesla_has_vehicle_bus": False, "tesla_mads_stalk": True,
        "tesla_set_speed_follow": True, "tesla_coop_steering_available": True, "has_stop_and_go": True, "stock_longitudinal": False,
        "device_type": "mici", "custom_model_active": True}


class FakeParams:
  def __init__(self, **values):
    self.values = {"LaneTurnValue": 19.0, "LongitudinalPersonality": 1, "AutoLaneChangeTimer": 0, "SpeedLimitMode": 0,
                   "BlinkerPauseLateralControl": 0, "IsOffroad": True, "AlphaLongitudinalEnabled": True, **values}

  def get(self, key, return_default=False, block=False):
    return self.values.get(key)

  def get_default_value(self, key):
    return None

  def get_bool(self, key, block=False):
    return bool(self.values.get(key, False))

  def put(self, key, value):
    self.values[key] = value

  def put_bool(self, key, value):
    self.values[key] = bool(value)

  def remove(self, key):
    self.values.pop(key, None)

  def get_type(self, key):
    v = self.values.get(key)
    if key in ("LaneTurnValue",):
      return ParamKeyType.FLOAT
    if isinstance(v, bool) or v is None:
      return ParamKeyType.BOOL
    return ParamKeyType.INT


class FakeServer(ServerViewsMixin, ServerThemeMixin, ThemesMixin, HandlerMixin):
  def __init__(self, metric=True, live=None, offroad=True):
    self.params = FakeParams(IsMetric=metric, IsOffroad=offroad)
    self._setting_gates = None
    self._is_engaged = False
    self._cockpit_live = live
    self._nav_position = None
    self._model_state = None
    self.destination = None
    self.cleared = False

  def _lite_capabilities(self):
    return dict(CAPS)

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
    return web.json_response({"displayName": "Springbok", "internalName": "SB", "activeSource": "qcom", "chestnutPresent": False,
                              "slots": {"qcom": {"displayName": "Springbok", "internalName": "SB", "ref": "r0"},
                                        "chestnut": {"displayName": "Big Bear", "internalName": "BB", "ref": "c0"}}})

  def _source_from(self, value):
    return value or "qcom"

  async def _source_bundles_async(self, source):
    if source == "chestnut":
      return [SimpleNamespace(index=0, internalName="BB", displayName="Big Bear", ref="c0"),
              SimpleNamespace(index=1, internalName="GM", displayName="Grand Moose", ref="c1")], source
    return [SimpleNamespace(index=0, internalName="SB", displayName="Springbok", ref="r0"),
            SimpleNamespace(index=1, internalName="LM", displayName="Lebowski", ref="r1")], source

  async def handle_osm_status(self, request):
    return web.json_response({"country": "CH", "state": "All", "size_bytes": 5e8, "downloading": False, "last_checked": 1.8e9})


LIVE = {
  "onroad": True, "isMetric": True, "sample": {"v": 27.78, "vSet": 30.0, "steer": 1.5, "steerDes": 2.0, "torque": 0.4},
  "flags": flag_bits(engaged=True, lat=True, long=True, blinkerL=True, bsmR=True), "gear": "drive", "cruiseEnabled": True,
  "state": "enabled", "alert": {"text1": "Take <b>control</b>", "text2": "now", "status": "critical"}, "madsState": "enabled",
  "lead": {"present": True, "dRel": 42.0, "vLead": 25.0, "vRel": -2.0, "radar": True}, "speedLimit": {"final": 27.78, "source": "car"},
  "follow": {"state": "idle"}, "park": {"front": [511, 80, 30, 500, 500, 511], "rear": [500] * 6},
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


class TestRules(unittest.TestCase):
  def test_rules_match_the_settings_page(self):
    caps, values, status = {"brand": "tesla"}, {"A": "1", "N": "3"}, {"is_offroad": False, "engaged": True}
    self.assertTrue(evaluate_rule({"type": "capability", "field": "brand", "equals": "tesla"}, caps, values, status))
    self.assertTrue(evaluate_rule({"type": "param", "key": "A", "equals": True}, caps, values, status))
    self.assertTrue(evaluate_rule({"type": "param", "key": "B", "equals": False}, caps, values, status))
    self.assertTrue(evaluate_rule({"type": "param_compare", "key": "N", "op": ">", "value": 2}, caps, values, status))
    self.assertFalse(evaluate_rule({"type": "offroad_only"}, caps, values, status))
    self.assertFalse(evaluate_rule({"type": "not_engaged"}, caps, values, status))
    self.assertTrue(evaluate_rule({"type": "not", "condition": {"type": "offroad_only"}}, caps, values, status))
    self.assertTrue(evaluate_rule({"type": "any", "conditions": [{"type": "offroad_only"}, {"type": "param", "key": "A", "equals": "1"}]},
                                  caps, values, status))


class TestLitePages(unittest.IsolatedAsyncioTestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    for mod, name, value in ((lite, "PITSTOP_DATA_DIR", self.tmp.name), (themes, "THEMES_DIR", os.path.join(self.tmp.name, "themes")),
                             (themes, "THEMES_STATE", os.path.join(self.tmp.name, "themes.json"))):
      patcher = mock.patch.object(mod, name, value)
      patcher.start()
      self.addCleanup(patcher.stop)

  async def client(self, server):
    app = web.Application()
    server.themes_setup()
    server.theme_routes(app)
    app.router.add_get("/{filename:.*}", server.handle_static)
    server.theme_catchall_routes(app)
    c = TestClient(TestServer(app))
    await c.start_server()
    self.addAsyncCleanup(c.close)
    return c

  def assertLight(self, text, limit=16_000):
    self.assertNotIn("<script", text.lower())
    self.assertNotIn("<link", text.lower())
    self.assertNotIn("var(--", text)  # no CSS variables on the old browser
    self.assertLess(len(text.encode()), limit)

  async def post(self, c, path, data):
    return await c.post(path, data=data, allow_redirects=False)

  def location(self, r):
    loc = urllib.parse.urlsplit(r.headers["Location"])
    return loc.path, dict(urllib.parse.parse_qsl(loc.query))

  # drive, status

  async def test_drive_parked(self):
    c = await self.client(FakeServer())
    text = await (await c.get("/lite")).text()
    self.assertIn("Parked", text)
    self.assertIn('http-equiv="refresh"', text)
    self.assertLight(text)

  async def test_drive_onroad(self):
    c = await self.client(FakeServer(live=LIVE))
    text = await (await c.get("/lite")).text()
    self.assertIn(">100<", text)  # 27.78 m/s in km/h
    self.assertIn("Take &lt;b&gt;control&lt;/b&gt;", text)
    self.assertIn("Engaged", text)
    self.assertIn('class="blink on">&#9664;', text)
    self.assertIn('class="bsm on">BSM R', text)
    self.assertIn('class="p3">30<', text)
    self.assertIn("42 m", text)
    self.assertLight(text)

  async def test_status_page(self):
    c = await self.client(FakeServer())
    text = await (await c.get("/lite/status")).text()
    self.assertIn("Panda faults: &lt;x&gt;", text)
    self.assertIn("Springbok", text)
    self.assertIn("TESLA_MODEL_S_HW1", text)
    self.assertLight(text)

  # settings

  async def test_every_settings_panel_renders(self):
    c = await self.client(FakeServer())
    text = await (await c.get("/lite/settings")).text()
    for title in ("Cooperative Steering", "Use Lane Turn Desires", "Auto Lane Change by Blinker", "Use Metric System"):
      self.assertIn(title, text)
    self.assertIn("31 ", text)
    panels = [urllib.parse.parse_qs(urllib.parse.urlsplit(h).query)["p"][0]
              for h in __import__("re").findall(r'href="(/lite/settings\?p=[^"]+)"', text)]
    self.assertIn("vehicle", panels)
    self.assertGreater(len(panels), 8)
    for p in panels:
      page = await (await c.get("/lite/settings", params={"p": p})).text()
      self.assertLight(page, 60_000)
      self.assertNotIn("No such settings page", page, p)

  async def test_set_converts_and_clamps(self):
    s = FakeServer()
    s.params.values["LaneTurnDesire"] = True
    s.params.values["ShowAdvancedControls"] = True
    c = await self.client(s)
    r = await self.post(c, "/lite/set", {"key": "LaneTurnValue", "value": "32", "p": "quick"})
    self.assertEqual(303, r.status)
    self.assertEqual(("/lite/settings", "quick"), (self.location(r)[0], self.location(r)[1]["p"]))
    self.assertAlmostEqual(19.88, s.params.values["LaneTurnValue"])
    await self.post(c, "/lite/set", {"key": "LaneTurnValue", "value": "100"})
    self.assertLessEqual(s.params.values["LaneTurnValue"], 20)
    await self.post(c, "/lite/set", {"key": "LaneTurnValue", "value": "1"})
    self.assertGreaterEqual(s.params.values["LaneTurnValue"], 5)

  async def test_set_follows_the_rules(self):
    s = FakeServer()
    c = await self.client(s)
    # Adjust Lane Turn Speed needs Use Lane Turn Desires on
    r = await self.post(c, "/lite/set", {"key": "LaneTurnValue", "value": "25"})
    self.assertIn("Use Lane Turn Desires", self.location(r)[1]["msg"])
    self.assertEqual(19.0, s.params.values["LaneTurnValue"])
    await self.post(c, "/lite/set", {"key": "LaneTurnDesire", "value": "1"})
    self.assertTrue(s.params.values["LaneTurnDesire"])
    r = await self.post(c, "/lite/set", {"key": "LaneTurnValue", "value": "25"})
    self.assertIn("Show Advanced Controls", self.location(r)[1]["msg"])
    await self.post(c, "/lite/set", {"key": "AutoLaneChangeTimer", "value": "3"})
    self.assertEqual(3, s.params.values["AutoLaneChangeTimer"])

  async def test_set_refuses_unknown_keys_and_bad_values(self):
    s = FakeServer()
    c = await self.client(s)
    before = dict(s.params.values)
    for data in ({"key": "NotASetting", "value": "1"}, {"key": "AutoLaneChangeTimer", "value": "9"},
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

  async def test_risky_toggle_asks_first(self):
    s = FakeServer()
    c = await self.client(s)
    r = await self.post(c, "/lite/set", {"key": "LateralManeuverMode", "value": "1", "p": "developer"})
    if r.status == 303:  # hidden on this car: nothing to confirm, and nothing written
      self.assertNotIn("LateralManeuverMode", s.params.values)
      return
    text = await r.text()
    self.assertIn("closed area", text)
    self.assertNotIn("LateralManeuverMode", s.params.values)

  # navigation

  async def test_nav_go_and_clear(self):
    s = FakeServer()
    c = await self.client(s)
    text = await (await c.get("/lite/nav")).text()
    self.assertIn("Home", text)
    self.assertLight(text)
    await self.post(c, "/lite/nav/go", {"name": "Lake", "address": "", "latitude": "46.2", "longitude": "6.15"})
    self.assertEqual("Lake", s.destination["name"])
    r = await self.post(c, "/lite/nav/go", {"name": "x", "latitude": "999", "longitude": "0"})
    self.assertEqual("1", self.location(r)[1].get("err"))
    await self.post(c, "/lite/nav/clear", {})
    self.assertTrue(s.cleared)

  async def test_nav_coordinates_search(self):
    c = await self.client(FakeServer())
    text = await (await c.get("/lite/nav", params={"q": "46.2, 6.15"})).text()
    self.assertIn("46.20000, 6.15000", text)

  # models, tools

  async def test_models_select_only_parked(self):
    s = FakeServer()
    c = await self.client(s)
    text = await (await c.get("/lite/models", params={"all": "1"})).text()
    self.assertIn("Lebowski", text)
    self.assertLight(text)
    await self.post(c, "/lite/models/select", {"index": "1", "source": "qcom"})
    self.assertEqual("r1", s.params.values["ModelManager_DownloadRef"])
    s.params.values["IsOffroad"] = False
    s.params.values.pop("ModelManager_DownloadRef")
    r = await self.post(c, "/lite/models/select", {"index": "1", "source": "qcom"})
    self.assertEqual("1", self.location(r)[1].get("err"))
    self.assertNotIn("ModelManager_DownloadRef", s.params.values)

  async def test_models_small_and_large_apart(self):
    s = FakeServer()
    c = await self.client(s)
    small = await (await c.get("/lite/models", params={"all": "1"})).text()
    self.assertIn("Lebowski", small)
    self.assertNotIn("Grand Moose", small)
    self.assertIn("no external GPU is connected", small)
    self.assertIn("Big Bear</b> takes over once it is", small)
    large = await (await c.get("/lite/models", params={"slot": "chestnut", "all": "1"})).text()
    self.assertIn("Grand Moose", large)
    self.assertNotIn("Lebowski", large)
    self.assertIn("Use no large model", large)
    self.assertLight(large)
    r = await self.post(c, "/lite/models/select", {"index": "1", "source": "chestnut"})
    self.assertEqual("c1", s.params.values["ModelManager_DownloadRef"])
    self.assertEqual("chestnut", self.location(r)[1]["slot"])
    s.params.values["ModelManager_ActiveBundle_Chestnut"] = "x"
    with mock.patch.dict("openpilot.pitstop.models.ACTIVE_BUNDLE_KEYS", {"chestnut": "ModelManager_ActiveBundle_Chestnut"}):
      r = await self.post(c, "/lite/models/default", {"source": "chestnut"})
    self.assertNotIn("ModelManager_ActiveBundle_Chestnut", s.params.values)
    self.assertIn("No large model", self.location(r)[1]["msg"])

  async def test_tools(self):
    s = FakeServer()
    c = await self.client(s)
    text = await (await c.get("/lite/tools")).text()
    self.assertIn("Offline maps", text)
    self.assertLight(text)
    confirm = await (await c.get("/lite/tools", params={"confirm": "reboot"})).text()
    self.assertIn('action="/lite/tools/reboot"', confirm)
    await self.post(c, "/lite/tools/reboot", {})
    self.assertTrue(s.params.values["DoReboot"])
    with mock.patch("openpilot.pitstop.handlers.PITSTOP_DATA_DIR", self.tmp.name):
      s.params.all_keys = lambda flag=None: [b"IsMetric"]
      r = await self.post(c, "/lite/tools/backup", {})
    self.assertIn("created", self.location(r)[1]["msg"])
    self.assertTrue(os.listdir(os.path.join(self.tmp.name, lite.BACKUP_DIR_NAME)))


if __name__ == "__main__":
  unittest.main()
