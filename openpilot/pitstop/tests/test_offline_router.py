import os
import tempfile
import unittest
from unittest import mock

from openpilot.pitstop.map_view import MapMixin
from openpilot.pitstop.mapd_tiles import meters
from openpilot.pitstop.offline_router import GraphStore, OfflineRouter, build_graph
from openpilot.pitstop.route_worker import run_job
from openpilot.pitstop.tests.test_tile_route import RES, SEC, RouteCase, at, line

# a street straight east, a faster road around it, and a lane north from the street's middle (the street is one
# way in the tiles, not cut there: the lane meets it part way along)
SLOW = ("Slow Street", "", RES, False, 8.3, line((0, 0), (0, 2000)))
FAST = ("Fast Road", "", SEC, False, 25., line((0, 0), (500, 0), (500, 2000), (0, 2000)))
FAST_ONE_WAY_BACK = ("Fast Road", "", SEC, True, 25., line((0, 2000), (500, 2000), (500, 0), (0, 0)))
LANE = ("Cross Lane", "", RES, False, 8.3, line((0, 1000), (300, 1000)))


class FakeParams(dict):
  def get(self, key, default=None):
    return super().get(key, default)

  def put(self, key, value):
    self[key] = value


class RouterCase(RouteCase):
  def router(self, ways):
    self.tiles = self.store(ways)
    self.cache = tempfile.TemporaryDirectory()
    self.addCleanup(self.cache.cleanup)
    return OfflineRouter(GraphStore(self.tiles, self.cache.name))


class TestGraph(RouterCase):
  def test_roads_are_cut_where_they_meet(self):
    tiles = self.store([SLOW, LANE])
    arrays = build_graph(tiles.roads((46.5, 6.5)))
    self.assertEqual(3, len(arrays["length"]))  # the street in two, and the lane
    self.assertAlmostEqual(2000 + 300, float(arrays["length"].sum()), delta=5)

  def test_kept_on_disk(self):
    router = self.router([SLOW])
    router.graphs.get((46.5, 6.5))
    self.assertEqual(1, len(os.listdir(self.cache.name)))
    again = GraphStore(self.tiles, self.cache.name)
    self.assertTrue(again.have((46.5, 6.5)))
    graph = again.get((46.5, 6.5))
    assert graph is not None
    self.assertEqual(1, len(graph))


class TestRoute(RouterCase):
  def test_takes_the_faster_road(self):
    found = self.router([SLOW, FAST]).route(at(0, 10), at(0, 1990))
    assert found is not None
    self.assertGreater(found["meters"], 2900)  # around, on the fast road
    self.assertLess(meters(found["points"][0], at(0, 10)), 2)
    self.assertLess(meters(found["points"][-1], at(0, 1990)), 2)

  def test_keeps_to_one_way_roads(self):
    found = self.router([SLOW, FAST_ONE_WAY_BACK]).route(at(0, 10), at(0, 1990))
    assert found is not None
    self.assertLess(found["meters"], 2100)  # straight on, the fast road only goes the other way

  def test_turns_where_roads_meet_part_way(self):
    found = self.router([SLOW, LANE]).route(at(0, 10), at(290, 1000))
    assert found is not None
    self.assertAlmostEqual(990 + 290, found["meters"], delta=15)

  def test_same_road(self):
    found = self.router([SLOW]).route(at(0, 100), at(0, 600))
    assert found is not None
    self.assertAlmostEqual(500, found["meters"], delta=5)

  def test_nothing_near(self):
    self.assertIsNone(self.router([SLOW]).route(at(0, 10), at(5000, 5000)))


class Server(MapMixin):
  def __init__(self, tiles, cache_dir, params):
    self.params = params
    self.map_setup(tiles, cache_dir)


class TestRouteRequests(RouterCase):
  def test_answers_navd(self):
    self.router([SLOW, FAST])
    params = FakeParams()
    server = Server(self.tiles, self.cache.name, params)
    self.assertFalse(server.map_route_step())  # nothing asked
    a, b = at(0, 10), at(0, 1990)
    params["NavRouteRequest"] = {"time": 1.0, "kind": "offline", "from": {"latitude": a[0], "longitude": a[1], "bearing": 90},
                                        "to": {"latitude": b[0], "longitude": b[1]}}
    self.assertTrue(server.map_route_step())
    override = params["NavRouteOverride"]
    self.assertEqual("offline", override["source"])
    self.assertEqual("Fast Road", override["routes"][0]["legs"][0]["steps"][0]["name"])
    self.assertEqual("used", (server._offline_route or {}).get("state"))
    self.assertFalse(server.map_route_step())  # answered once
    params["NavRouteRequest"] = {**params["NavRouteRequest"], "time": 2.0, "kind": "car"}
    self.assertFalse(server.map_route_step())  # the car's route is the Tesla link's job

  def test_asked_again_while_searching(self):
    self.router([SLOW, FAST])
    params = FakeParams()
    server = Server(self.tiles, self.cache.name, params)
    a, b, further, away = at(0, 10), at(0, 1990), at(200, 0), at(-900, 0)

    def request(t, p):
      return {"time": t, "kind": "offline", "from": {"latitude": p[0], "longitude": p[1], "bearing": None},
              "to": {"latitude": b[0], "longitude": b[1]}}

    for second, searches_again in ((further, False), (away, True)):
      params["NavRouteRequest"] = request(1.0, a)
      server._route_request_time = None

      def search(*args, second=second, **kwargs):
        answer = run_job(*args, **kwargs)
        params["NavRouteRequest"] = request(2.0, second)
        return answer

      with mock.patch("openpilot.pitstop.map_view.run_job", side_effect=search):
        self.assertTrue(server.map_route_step())
        self.assertEqual(searches_again, server.map_route_step())

  def test_worker_failed(self):
    self.router([SLOW, FAST])
    params = FakeParams()
    server = Server(self.tiles, self.cache.name, params)
    a, b = at(0, 10), at(0, 1990)
    params["NavRouteRequest"] = {"time": 1.0, "kind": "offline", "from": {"latitude": a[0], "longitude": a[1]},
                                        "to": {"latitude": b[0], "longitude": b[1]}}
    with mock.patch("openpilot.pitstop.map_view.run_job", return_value=None):
      self.assertTrue(server.map_route_step())
    self.assertNotIn("NavRouteOverride", params)
    self.assertIn("took too long or failed", (server._offline_route or {}).get("message", ""))

  def test_no_route(self):
    self.router([SLOW])
    params = FakeParams()
    server = Server(self.tiles, self.cache.name, params)
    a = at(0, 10)
    params["NavRouteRequest"] = {"time": 1.0, "kind": "offline", "from": {"latitude": a[0], "longitude": a[1]},
                                        "to": {"latitude": 48.0, "longitude": 9.0}}
    self.assertTrue(server.map_route_step())
    self.assertNotIn("NavRouteOverride", params)
    self.assertIn("outside the offline maps", (server._offline_route or {}).get("message", ""))


if __name__ == "__main__":
  unittest.main()
