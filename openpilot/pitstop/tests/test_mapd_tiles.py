import asyncio
import gzip
import json
import os
import tempfile
import unittest
from unittest import mock

from aiohttp import web
from aiohttp.test_utils import make_mocked_request

from openpilot.pitstop.map_view import MapMixin, level_for_zoom
from openpilot.pitstop.mapd_tiles import (MOTORWAY, PRIMARY, TileStore, encode_polyline, fold, parse_tile_id, schema, simplify,
                                          tile_id, tile_key, tile_path)
from openpilot.pitstop.navigation import NavigationMixin
from openpilot.pitstop.tesla_api import decode_polyline

RESIDENTIAL = 12


def write_tile(root, key, ways):
  """ways: (name, ref, class, oneway, max speed m/s, [(lat, lon), ...])"""
  msg = schema().Offline.new_message()
  msg.minLat, msg.minLon, msg.maxLat, msg.maxLon = key[0], key[1], key[0] + 0.25, key[1] + 0.25
  out = msg.init("ways", len(ways))
  for w, (name, ref, cls, oneway, speed, points) in zip(out, ways, strict=True):
    w.name, w.ref, w.highwayClass, w.oneWay, w.maxSpeed = name, ref, cls, oneway, speed
    nodes = w.init("nodes", len(points))
    for n, (lat, lon) in zip(nodes, points, strict=True):
      n.latitude, n.longitude = lat, lon
  path = tile_path(root, key)
  os.makedirs(os.path.dirname(path), exist_ok=True)
  with open(path, "wb") as f:
    f.write(msg.to_bytes_packed())
  return path


LAUSANNE = [
  ("Avenue de Rhodanie", "", PRIMARY, False, 13.9, [(46.5100, 6.6100), (46.5105, 6.6150), (46.5110, 6.6200)]),
  ("Chemin du Coteau", "", RESIDENTIAL, False, 8.3, [(46.5112, 6.6520), (46.5113, 6.6540)]),
  ("Chemin du Coteau", "", RESIDENTIAL, False, 8.3, [(46.6000, 6.7000), (46.6001, 6.7010)]),   # another village
  ("", "A1", MOTORWAY, True, 33.3, [(46.5400, 6.5600), (46.5500, 6.5800), (46.5600, 6.6000)]),
  ("Avenue Général Guisan", "", PRIMARY, False, 13.9, [(46.5060, 6.6480), (46.5070, 6.6490)]),
]


class TestHelpers(unittest.TestCase):
  def test_tile_ids(self):
    key = tile_key(46.51, 6.63)
    self.assertEqual((46.5, 6.5), key)
    self.assertEqual("46.50_6.50", tile_id(key))
    self.assertEqual(key, parse_tile_id("46.50_6.50"))
    self.assertEqual((-34.0, -58.5), tile_key(-33.9, -58.4))
    self.assertTrue(tile_path("/r", key).endswith("/r/46/6/46.500000_6.500000_46.750000_6.750000"))

  def test_polyline_round_trip(self):
    points = [(46.51234, 6.65432), (46.6, 6.7), (-33.5, -70.25)]
    self.assertEqual([list(p) for p in points], decode_polyline(encode_polyline(points), precision=5))

  def test_simplify_keeps_corners(self):
    line = [(46.5, 6.5 + i * 0.0001) for i in range(20)] + [(46.5 + i * 0.0001, 6.5019) for i in range(1, 20)]
    out = simplify(line, 2.)
    self.assertEqual(3, len(out))
    self.assertEqual(line[0], out[0])
    self.assertEqual(line[-1], out[-1])

  def test_fold(self):
    self.assertEqual("avenue general guisan", fold("Avenue Général Guisan"))

  def test_zoom_levels(self):
    self.assertEqual([0, 1, 1, 2], [level_for_zoom(z) for z in (9, 11, 13, 16)])


class TestStore(unittest.TestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    write_tile(self.tmp.name, (46.5, 6.5), LAUSANNE)
    self.store = TileStore(self.tmp.name)

  def test_coverage_and_decode(self):
    self.assertEqual({(46.5, 6.5)}, self.store.coverage())
    roads = self.store.roads((46.5, 6.5))
    assert roads is not None
    self.assertEqual(5, len(roads))
    self.assertEqual("A1", roads[3].label)
    self.assertTrue(roads[3].oneway)
    self.assertIsNone(self.store.roads((47.0, 7.0)))

  def test_map_levels(self):
    far = self.store.map_roads((46.5, 6.5), 0)
    self.assertEqual({MOTORWAY, PRIMARY}, {r[0] for r in far})
    near = self.store.map_roads((46.5, 6.5), 2)
    self.assertEqual(5, len(near))
    self.assertEqual(MOTORWAY, near[0][0] if near[0][0] == MOTORWAY else near[-1][0])

  def test_search(self):
    origin = (46.5111, 6.6525)
    found = self.store.search("ch coteau", origin)
    self.assertEqual(["Chemin du Coteau", "Chemin du Coteau"], [r["name"] for r in found])
    self.assertLess(found[0]["distance_m"], found[1]["distance_m"])
    self.assertEqual("Avenue Général Guisan", self.store.search("general guisan", origin)[0]["name"])
    self.assertEqual("A1", self.store.search("a1", origin)[0]["name"])
    self.assertEqual([], self.store.search("nowhere street", origin))

  def test_search_says_where(self):
    # streets that share a name are told apart by the closest main road and the direction
    found = self.store.search("ch coteau", (46.5111, 6.6525))
    for r in found:
      self.assertRegex(r["address"], r"^(near .+, )?(north|south|east|west|north-east|north-west|south-east|south-west)$")
    self.assertTrue(any(r["address"].startswith("near ") for r in found))


class Server(NavigationMixin, MapMixin):
  countries: dict | None = None

  def _osm_load_cached(self, name):
    return self.countries

  def __init__(self, store, cache_dir=None):
    self.params = mock.MagicMock()
    self._nav_position = {"latitude": 46.5111, "longitude": 6.6525}
    self.map_setup(store, cache_dir)


class TestEndpoints(unittest.TestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    write_tile(self.tmp.name, (46.5, 6.5), LAUSANNE)
    self.cache = os.path.join(self.tmp.name, "cache")
    self.server = Server(TileStore(os.path.join(self.tmp.name)), self.cache)

  def get(self, handler, path):
    return asyncio.run(handler(make_mocked_request("GET", path)))

  def test_coverage(self):
    body = json.loads(self.get(self.server.handle_map_coverage, "/api/map/coverage?lat=46.51&lon=6.63").body)
    self.assertIn("46.50_6.50", body["tiles"])
    self.assertTrue(body["covered"])
    countries = {"CH": {"full_name": "Switzerland", "bounding_box": {"min_lat": 45.8, "max_lat": 47.8, "min_lon": 5.9, "max_lon": 10.5}},
                 "EU": {"full_name": "Big", "bounding_box": {"min_lat": 30, "max_lat": 70, "min_lon": -10, "max_lon": 40}}}
    self.server.countries = countries
    body = json.loads(self.get(self.server.handle_map_coverage, "/api/map/coverage?lat=47.2&lon=8.5").body)
    self.assertFalse(body["covered"])
    self.assertEqual("CH", body["country"]["code"])

  def test_roads(self):
    version = self.server._tiles.version((46.5, 6.5))
    resp = self.get(self.server.handle_map_roads, f"/api/map/roads?tile=46.50_6.50&level=0&v={version}")
    self.assertIn("max-age", resp.headers["Cache-Control"])
    body = json.loads(gzip.decompress(resp.body))
    self.assertEqual(3, len(body["roads"]))

  def test_built_squares_are_kept(self):
    key = (46.5, 6.5)
    version = self.server._tiles.version(key)
    body = self.server._map_roads_body(key, 0, version)
    self.assertEqual([f"46.50_6.50_0_{version}.json.gz"], os.listdir(self.cache))
    self.server._map_cache.clear()
    with mock.patch.object(self.server._tiles, "map_roads", side_effect=AssertionError("built again")):
      self.assertEqual(body, self.server._map_roads_body(key, 0, version))

  def test_prebuild(self):
    self.assertTrue(self.server.map_prebuild_step())  # the two coarse levels and the road network for the offline router
    self.assertFalse(self.server.map_prebuild_step())
    self.assertEqual(3, len(os.listdir(self.cache)))
    self.assertEqual(1, len([n for n in os.listdir(self.cache) if n.endswith(".npz")]))
    # a square downloaded again: its old files go and the new ones get built
    old = os.listdir(self.cache)
    os.utime(tile_path(self.tmp.name, (46.5, 6.5)), (1, 1))
    self.assertTrue(self.server.map_prebuild_step())
    now = os.listdir(self.cache)
    self.assertEqual(3, len(now))
    self.assertFalse(set(old) & set(now))

  def test_prebuild_cleans_up_after_a_stopped_worker(self):
    self.server.map_prebuild_step()
    built = sorted(os.listdir(self.cache))
    for name in built:
      open(os.path.join(self.cache, name + ".123.tmp" + (".npz" if name.endswith(".npz") else "")), "w").close()
    self.assertFalse(self.server.map_prebuild_step())
    self.assertEqual(built, sorted(os.listdir(self.cache)))

  def test_prebuild_failed(self):
    with mock.patch("openpilot.pitstop.map_view.run_job", return_value=None):
      self.assertFalse(self.server.map_prebuild_step())  # waits a minute instead of starting workers in a row

  def test_routing_choice(self):
    values = {"NavMapboxToken": "pk.mine"}
    params = mock.MagicMock()
    params.get.side_effect = values.get
    params.put.side_effect = values.__setitem__
    self.server.params = params
    self.assertEqual("mapbox", self.server._nav_routing())
    req = make_mocked_request("POST", "/api/nav/routing")
    req.json = mock.AsyncMock(return_value={"routing": "osm"})
    body = json.loads(asyncio.run(self.server.handle_nav_routing(req)).body)
    self.assertEqual(("osm", "osm"), (body["routing_choice"], body["routing"]))
    req.json = mock.AsyncMock(return_value={"routing": "offline-ish"})
    with self.assertRaises(web.HTTPBadRequest):
      asyncio.run(self.server.handle_nav_routing(req))

  def test_search_is_offline_first(self):
    resp = self.get(self.server.handle_nav_search, "/api/nav/search?q=rhodanie")
    body = json.loads(resp.body)
    self.assertEqual("offline", body["source"])
    self.assertEqual("Avenue de Rhodanie", body["results"][0]["name"])


if __name__ == "__main__":
  unittest.main()
