import math
import tempfile
from itertools import pairwise
import time
import unittest
from unittest import mock

from openpilot.pitstop.mapd_tiles import MOTORWAY, MOTORWAY_LINK, TileStore
from openpilot.pitstop.tesla import TeslaMixin
from openpilot.pitstop.tesla_api import TeslaStore
from openpilot.pitstop.navigation import NavigationMixin
from openpilot.pitstop.tests.test_mapd_tiles import write_tile
from openpilot.pitstop.tile_route import build_route

RES, SEC = 12, 7
LAT, LON = 46.6, 6.6
DLAT, DLON = 1 / 111195, 1 / (111195 * math.cos(math.radians(LAT)))  # one meter


def at(north, east):
  return (LAT + north * DLAT, LON + east * DLON)


def line(*pts, step=20):
  """Points every step meters between the given (north, east) corners."""
  out = []
  for (n0, e0), (n1, e1) in pairwise(pts):
    d = math.hypot(n1 - n0, e1 - e0)
    k = max(1, int(d // step))
    out += [at(n0 + (n1 - n0) * i / k, e0 + (e1 - e0) * i / k) for i in range(k)]
  out.append(at(*pts[-1]))
  return out


def arc(a0, a1, r=25, n=6):
  """Counter-clockwise arc (degrees from east) around (0, 0)."""
  return [at(r * math.sin(math.radians(a0 + (a1 - a0) * i / n)), r * math.cos(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def steps_of(result):
  return [(s["maneuver"]["type"], s["maneuver"].get("modifier", ""), s["maneuver"].get("exit"), s["name"] or s["ref"])
          for s in result["routes"][0]["legs"][0]["steps"]]


class RouteCase(unittest.TestCase):
  def store(self, ways):
    tmp = tempfile.TemporaryDirectory()
    self.addCleanup(tmp.cleanup)
    write_tile(tmp.name, (46.5, 6.5), ways)
    return TileStore(tmp.name)


class TestTurns(RouteCase):
  def test_left_turn_at_a_t_junction(self):
    store = self.store([
      ("Main Street", "", SEC, False, 13.9, line((0, -400), (0, 0), (0, 400))),
      ("Side Road", "", RES, False, 8.3, line((0, 0), (400, 0))),
    ])
    route = build_route(line((0, -400), (0, 0), (400, 0), step=10), store)
    self.assertGreater(route["matched"], 0.9)
    self.assertEqual([("depart", "", None, "Main Street"), ("turn", "left", None, "Side Road"), ("arrive", "", None, "")],
                     steps_of(route))
    self.assertAlmostEqual(800, route["routes"][0]["distance"], delta=15)
    speeds = [s["speed_limit"] for s in route["routes"][0]["legs"][0]["steps"]]
    self.assertEqual([13.9, 8.3], speeds[:2])

  def test_a_new_name_straight_on_says_nothing(self):
    store = self.store([
      ("Quai A", "", SEC, False, 13.9, line((0, -400), (0, 0))),
      ("Quai B", "", SEC, False, 13.9, line((0, 0), (0, 400))),
    ])
    self.assertEqual(["depart", "arrive"], [s[0] for s in steps_of(build_route(line((0, -400), (0, 400), step=10), store))])

  def test_roundabout_third_exit(self):
    ring = [("", "", SEC, True, 8.3, arc(a, a + 90)) for a in (-90, 0, 90, 180)]   # counter-clockwise, in quarters
    arms = [
      ("South Road", "", SEC, False, 13.9, line((-400, 0), (-25, 0))),
      ("East Road", "", SEC, False, 13.9, line((0, 25), (0, 400))),
      ("North Road", "", SEC, False, 13.9, line((25, 0), (400, 0))),
      ("West Road", "", SEC, False, 13.9, line((0, -25), (0, -400))),
    ]
    store = self.store(ring + arms)
    route_line = line((-400, 0), (-25, 0), step=10) + arc(-90, 180, n=27)[1:] + line((0, -25), (0, -400), step=10)[1:]
    kinds = steps_of(build_route(route_line, store))
    roundabout = next(s for s in kinds if s[0] == "roundabout")
    self.assertEqual(3, roundabout[2])
    self.assertEqual("West Road", kinds[kinds.index(roundabout) + 1][3])

  def test_motorway_exit_and_passing_ramps(self):
    store = self.store([
      ("", "A1", MOTORWAY, True, 33.3, line((0, -2000), (0, 0))),
      ("", "A1", MOTORWAY, True, 33.3, line((0, 0), (0, 2000))),
      ("", "", MOTORWAY_LINK, True, 22.2, line((0, -1000), (-200, -600))),   # an exit we pass
      ("", "", MOTORWAY_LINK, True, 22.2, line((0, 0), (-150, 300), (-300, 400))),  # the one we take
      ("Exit Road", "", SEC, False, 13.9, line((-300, 400), (-300, 1500))),
    ])
    route_line = line((0, -2000), (0, 0), step=10) + line((0, 0), (-150, 300), (-300, 400), step=10)[1:] + \
      line((-300, 400), (-300, 1500), step=10)[1:]
    kinds = [s[0] for s in steps_of(build_route(route_line, store))]
    self.assertEqual(1, kinds.count("off ramp"))
    self.assertNotIn("fork", kinds)

  def test_off_the_maps(self):
    store = self.store([])
    route = build_route([at(0, 0), at(0, 1000)], store, minutes_to_arrival=2)
    self.assertEqual(0., route["matched"])
    self.assertEqual(120, route["routes"][0]["duration"])


class FakeParams(dict):
  def get(self, key, default=None):
    return super().get(key, default)

  def get_bool(self, key):
    return bool(super().get(key))

  def put(self, key, value):
    self[key] = value

  def remove(self, key):
    self.pop(key, None)


class Server(NavigationMixin, TeslaMixin):
  def __init__(self, tmp, tiles, client, params):
    self.params = params
    self._tiles = tiles
    self.tesla_setup(TeslaStore(tmp + "/tesla.json"), client)


class TestRouteJob(RouteCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    patcher = mock.patch("openpilot.pitstop.navigation.PITSTOP_DATA_DIR", self.tmp.name)
    patcher.start()
    self.addCleanup(patcher.stop)
    tiles = self.store([
      ("Main Street", "", SEC, False, 13.9, line((0, -400), (0, 0), (0, 400))),
      ("Side Road", "", RES, False, 8.3, line((0, 0), (400, 0))),
    ])
    self.client = mock.MagicMock()
    self.values = FakeParams(IsOffroad=False)
    self.server = Server(self.tmp.name, tiles, self.client, self.values)
    end = at(400, 0)
    self.trip = {"name": "Side Road", "latitude": end[0], "longitude": end[1], "minutes_to_arrival": 2, "last_route_update": 5}

  def test_writes_the_route_for_navd(self):
    self.client.active_route.return_value = {"points": [list(p) for p in line((0, -400), (0, 0), (400, 0), step=10)], "marks": []}
    self.server._tesla_route_job(1, self.trip)
    override = self.values["NavRouteOverride"]
    self.assertEqual("tesla", override["source"])
    self.assertEqual("turn", override["routes"][0]["legs"][0]["steps"][1]["maneuver"]["type"])
    self.assertEqual("used", (self.server._tesla_route or {}).get("state"))

  def test_old_route_is_not_used(self):
    self.client.active_route.return_value = {"points": [list(at(0, -400)), list(at(0, 400))], "marks": []}
    self.server._tesla_route_job(1, self.trip)
    self.assertNotIn("NavRouteOverride", self.values)
    self.assertEqual("stale", (self.server._tesla_route or {}).get("state"))

  def test_route_off_the_maps_is_still_followed(self):
    # the car's line goes where no offline map is: no turns, but navd follows the line, never an online route
    self.client.active_route.return_value = {"points": [list(at(3000, 3000)), list(at(1000, 1000)), list(at(400, 0))], "marks": []}
    self.server._tesla_route_job(1, self.trip)
    override = self.values["NavRouteOverride"]
    steps = override["routes"][0]["legs"][0]["steps"]
    self.assertEqual(["depart", "arrive"], [st["maneuver"]["type"] for st in steps])
    self.assertEqual(120, override["routes"][0]["duration"])
    self.assertEqual("line", (self.server._tesla_route or {}).get("state"))

  def test_answers_navd_when_off_the_line(self):
    self.server._nav_apply_destination({"name": "Side Road", "address": "", "latitude": self.trip["latitude"],
                                        "longitude": self.trip["longitude"]}, source="tesla")
    self.client.active_route.return_value = {"points": [list(p) for p in line((0, -400), (0, 0), (400, 0), step=10)], "marks": []}
    self.assertFalse(self.server._tesla_answer_route_request(1))  # nothing asked
    self.values["NavRouteRequest"] = {"time": 1.0, "try": 1}
    self.assertTrue(self.server._tesla_answer_route_request(1))
    self.client.active_route.assert_called_once_with(1)
    self.assertIn("NavRouteOverride", self.values)
    self.assertFalse(self.server._tesla_answer_route_request(1))  # the same request is answered once
    # a destination set in PitStop is routed by navd, not by the car
    self.server._nav_apply_destination({"name": "y", "address": "", "latitude": 46.0, "longitude": 6.0}, source="pitstop")
    self.values["NavRouteRequest"] = {"time": 2.0, "try": 1}
    self.assertFalse(self.server._tesla_answer_route_request(1))

  def test_route_rewritten_only_when_the_line_changes(self):
    first = [list(p) for p in line((0, -400), (0, 0), (400, 0), step=10)]
    self.client.active_route.return_value = {"points": first, "marks": []}
    self.server._tesla_route_job(1, self.trip)
    version = self.values["NavRouteOverride"]["version"]
    # the same line again, even trimmed to the part not driven yet and with no new stamp: nothing rewritten
    self.client.active_route.return_value = {"points": first[15:], "marks": []}
    with mock.patch("time.time", return_value=time.time() + 5):
      self.server._tesla_route_job(1, self.trip)
    self.assertEqual(version, self.values["NavRouteOverride"]["version"])
    self.assertNotIn("changed_at", self.server._tesla_route)
    # the car rerouted (another way to the same end) without Tesla changing last_route_update: rewritten
    other = [list(p) for p in line((0, -400), (-300, -400), (-300, 300), (400, 300), (400, 0), step=10)]
    self.client.active_route.return_value = {"points": other, "marks": []}
    with mock.patch("time.time", return_value=time.time() + 10):
      with self.assertLogs(level="INFO") as logs:
        self.server._tesla_route_job(1, self.trip)
    self.assertNotEqual(version, self.values["NavRouteOverride"]["version"])
    self.assertIn("changed_at", self.server._tesla_route)
    assert any("no route update stamp" in m for m in logs.output)

  def test_same_line(self):
    from openpilot.pitstop.tesla import same_line
    route = [list(p) for p in line((0, -400), (0, 0), (400, 0), step=10)]
    self.assertTrue(same_line(route, route[20:]))
    self.assertFalse(same_line(None, route))
    self.assertFalse(same_line(route, route[:-30]))  # ends 300 m away
    detour = [list(p) for p in line((0, -400), (300, -400), (300, 0), (400, 0), step=10)]
    self.assertFalse(same_line(route, detour))

  def test_route_due(self):
    self.server._nav_apply_destination({"name": "x", "address": "", "latitude": self.trip["latitude"],
                                        "longitude": self.trip["longitude"]}, source="tesla")
    self.assertTrue(self.server.tesla_route_due(self.trip, "adopted"))
    self.assertTrue(self.server.tesla_route_due(self.trip, "same"))  # read on every check while following
    self.server._nav_apply_destination({"name": "y", "address": "", "latitude": 46.0, "longitude": 6.0}, source="pitstop")
    self.assertFalse(self.server.tesla_route_due({**self.trip, "last_route_update": 7}, "same"))

  def test_route_is_rewritten_only_when_the_line_changes(self):
    first = [list(p) for p in line((0, -400), (0, 0), (400, 0), step=10)]
    self.client.active_route.return_value = {"points": first, "marks": []}
    self.server._tesla_route_job(1, self.trip)
    version = self.values["NavRouteOverride"]["version"]
    self.assertNotIn("changed_at", self.server._tesla_route)

    # the same line, with the part already driven dropped: nothing written
    self.client.active_route.return_value = {"points": first[15:], "marks": []}
    with mock.patch("time.time", return_value=time.time() + 5):
      self.server._tesla_route_job(1, self.trip)
    self.assertEqual(version, self.values["NavRouteOverride"]["version"])
    self.assertIn("checked_at", self.server._tesla_route)

    # the car rerouted with the same update stamp: written again, and the page is told
    detour = [list(p) for p in line((0, -400), (-300, -100), (-300, 300), (400, 0), step=10)]
    self.client.active_route.return_value = {"points": detour, "marks": []}
    with mock.patch("time.time", return_value=time.time() + 10):
      self.server._tesla_route_job(1, self.trip)
    self.assertNotEqual(version, self.values["NavRouteOverride"]["version"])
    self.assertIn("changed_at", self.server._tesla_route)


class TestSameLine(unittest.TestCase):
  def test_same_line(self):
    from openpilot.pitstop.tesla import same_line
    route = [list(p) for p in line((0, -400), (0, 0), (400, 0), step=10)]
    self.assertTrue(same_line(route, route))
    self.assertTrue(same_line(route, route[20:]))  # trimmed from the front
    self.assertFalse(same_line(None, route))
    self.assertFalse(same_line(route, route[:-30]))  # ends 300 m short: somewhere else
    detour = [list(p) for p in line((0, -400), (-300, -100), (-300, 300), (400, 0), step=10)]
    self.assertFalse(same_line(route, detour))

if __name__ == "__main__":
  unittest.main()
