import asyncio
from email.message import Message
import json
import tempfile
import unittest
from unittest import mock

from aiohttp import web
from aiohttp.test_utils import make_mocked_request

from openpilot.pitstop import navigation
from openpilot.pitstop.navigation import NavigationMixin, clean_place, downsample, parse_coordinates


class FakeParams:
  def __init__(self, values=None):
    self.values = dict(values or {})

  def get(self, key):
    return self.values.get(key)

  def get_bool(self, key):
    return bool(self.values.get(key))

  def put(self, key, value):
    self.values[key] = value

  def remove(self, key):
    self.values.pop(key, None)


class Server(NavigationMixin):
  def __init__(self, params):
    self.params = params


def request(method, path, body=None, match_info=None):
  req = make_mocked_request(method, path, match_info=match_info or {})
  req.json = mock.AsyncMock(return_value=body)
  return req


def run(coro):
  response = asyncio.run(coro)
  return json.loads(response.body)


class TestParsing(unittest.TestCase):
  def test_coordinates_and_links(self):
    for text, expected in [
      ("47.3769, 8.5417", (47.3769, 8.5417)),
      ("47.3769 8.5417", (47.3769, 8.5417)),
      ("https://www.google.com/maps/place/Zurich/@47.3769,8.5417,15z", (47.3769, 8.5417)),
      ("https://maps.google.com/?q=47.3769,8.5417", (47.3769, 8.5417)),
      ("https://www.google.com/maps/place/x/data=!3d47.1!4d8.2", (47.1, 8.2)),
      ("geo:47.5,8.7?z=12", (47.5, 8.7)),
    ]:
      self.assertEqual(expected, parse_coordinates(text), text)
    for text in ("Zurich HB", "Route 66", "95, 200", "12"):
      self.assertIsNone(parse_coordinates(text), text)

  def test_clean_place(self):
    self.assertEqual({"name": "47.00000, 8.00000", "address": "", "latitude": 47., "longitude": 8.},
                     clean_place({"latitude": 47, "longitude": "8"}))
    for bad in ({"latitude": 91, "longitude": 0}, {"latitude": "x", "longitude": 0}, {"longitude": 0}, [1, 2],
                {"latitude": float("nan"), "longitude": 0}):
      with self.assertRaises(web.HTTPBadRequest):
        clean_place(bad)

  def test_downsample_keeps_ends(self):
    points = list(range(1000))
    out = downsample(points, 400)
    self.assertEqual((400, 0, 999), (len(out), out[0], out[-1]))
    self.assertEqual([1, 2], downsample([1, 2], 400))


class TestHandlers(unittest.TestCase):
  def setUp(self):
    self.dir = tempfile.TemporaryDirectory()
    self.addCleanup(self.dir.cleanup)
    patcher = mock.patch.object(navigation, "PITSTOP_DATA_DIR", self.dir.name)
    patcher.start()
    self.addCleanup(patcher.stop)
    self.params = FakeParams({"IsOffroad": True})
    self.server = Server(self.params)

  def test_destination_is_what_athena_sets(self):
    place = {"name": "Zurich HB", "address": "Bahnhofplatz", "latitude": 47.378, "longitude": 8.540}
    run(self.server.handle_nav_set_destination(request("POST", "/api/nav/destination", place)))
    self.assertEqual({"latitude": 47.378, "longitude": 8.540}, self.params.values["NavDestination"])

    status = run(self.server.handle_nav_status(request("GET", "/api/nav/status")))
    self.assertEqual("Zurich HB", status["destination"]["name"])
    self.assertEqual(["Zurich HB"], [p["name"] for p in status["places"]["recents"]])
    self.assertEqual("osm", status["routing"])

    run(self.server.handle_nav_clear_destination(request("DELETE", "/api/nav/destination")))
    assert "NavDestination" not in self.params.values

  def test_destination_set_elsewhere_has_no_stale_name(self):
    run(self.server.handle_nav_set_destination(request("POST", "/", {"name": "Old", "latitude": 1, "longitude": 1})))
    self.params.put("NavDestination", {"latitude": 2, "longitude": 2})  # from connect / athena
    status = run(self.server.handle_nav_status(request("GET", "/")))
    self.assertEqual("2.00000, 2.00000", status["destination"]["name"])

  def test_recents_dedupe_and_cap(self):
    for i in range(navigation.MAX_RECENTS + 3):
      run(self.server.handle_nav_set_destination(request("POST", "/", {"name": str(i), "latitude": i, "longitude": 0})))
    run(self.server.handle_nav_set_destination(request("POST", "/", {"name": "again", "latitude": 5, "longitude": 0})))
    recents = self.server._nav_load_places()["recents"]
    self.assertEqual(navigation.MAX_RECENTS, len(recents))
    self.assertEqual("again", recents[0]["name"])
    self.assertEqual(1, sum(p["latitude"] == 5 for p in recents))

  def test_places(self):
    place = {"name": "Home", "latitude": 47, "longitude": 8}
    run(self.server.handle_nav_place(request("PUT", "/", place, {"slot": "home"})))
    run(self.server.handle_nav_favorites(request("POST", "/", place)))
    run(self.server.handle_nav_favorites(request("POST", "/", place)))  # no duplicates
    places = self.server._nav_load_places()
    self.assertEqual(("Home", 1), (places["home"]["name"], len(places["favorites"])))
    run(self.server.handle_nav_favorites(request("DELETE", "/api/nav/favorites?latitude=47&longitude=8")))
    run(self.server.handle_nav_place(request("DELETE", "/", None, {"slot": "home"})))
    places = self.server._nav_load_places()
    self.assertEqual((None, []), (places["home"], places["favorites"]))
    with self.assertRaises(web.HTTPNotFound):
      asyncio.run(self.server.handle_nav_place(request("PUT", "/", place, {"slot": "garage"})))

  def test_routing_and_online_map_are_kept_on_the_comma(self):
    status = run(self.server.handle_nav_status(request("GET", "/api/nav/status")))
    self.assertEqual("outside", status["online_map"])
    result = run(self.server.handle_nav_routing(request("POST", "/", {"online_map": "never"})))
    self.assertEqual("never", result["online_map"])
    self.assertEqual("auto", result["routing_choice"])  # routing untouched
    self.assertEqual("never", run(self.server.handle_nav_status(request("GET", "/")))["online_map"])
    result = run(self.server.handle_nav_routing(request("POST", "/", {"routing": "offline"})))
    self.assertEqual(("offline", "never"), (result["routing"], result["online_map"]))
    for bad in ({}, {"online_map": "sometimes"}, {"routing": "carrier pigeon"}):
      with self.assertRaises(web.HTTPBadRequest):
        run(self.server.handle_nav_routing(request("POST", "/", bad)))

  def test_search_coordinates_skip_the_network(self):
    with mock.patch("urllib.request.urlopen") as urlopen:
      res = run(self.server.handle_nav_search(make_mocked_request("GET", "/api/nav/search?q=47.1,8.2")))
    urlopen.assert_not_called()
    self.assertEqual((47.1, 8.2), (res["results"][0]["latitude"], res["results"][0]["longitude"]))

  def test_token_is_tested_before_saving(self):
    good, bad = {"ok": True, "message": "ok"}, {"ok": False, "message": "Mapbox refused"}
    with mock.patch.object(Server, "_nav_test_token", return_value=good):
      self.assertEqual("mapbox", run(self.server.handle_nav_token(request("POST", "/", {"token": "pk.abc"})))["routing"])
    self.assertEqual("osm", run(self.server.handle_nav_token(request("POST", "/", {"token": ""})))["routing"])
    with mock.patch.object(Server, "_nav_test_token", return_value=bad):
      res = asyncio.run(self.server.handle_nav_token(request("POST", "/", {"token": "pk.bad"})))
      self.assertEqual(422, res.status)
      assert "NavMapboxToken" not in self.params.values
      run(self.server.handle_nav_token(request("POST", "/", {"token": "pk.bad", "force": True})))
      self.assertEqual("pk.bad", self.params.values["NavMapboxToken"])
    with self.assertRaises(web.HTTPBadRequest):
      asyncio.run(self.server.handle_nav_token(request("POST", "/", {"token": "nonsense"})))

  def test_token_test_reports_mapbox_errors(self):
    import urllib.error
    self.server._nav_position = None
    for code, words in ((401, "invalid"), (403, "allowed")):
      err = urllib.error.HTTPError("u", code, "x", Message(), None)
      with mock.patch("urllib.request.urlopen", side_effect=err):
        result = self.server._nav_test_token("pk.x")
      self.assertFalse(result["ok"])
      assert words in result["message"]
    with self.assertRaises(web.HTTPBadRequest):  # nothing entered and nothing saved
      asyncio.run(self.server.handle_nav_token_test(request("POST", "/", {})))
