import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from openpilot.pitstop.mapd_tiles import Road, tile_key
from openpilot.selfdrive.navigation.renderer import MAJOR, MINOR, STREET, MapRenderer
from openpilot.sunnypilot.navd import offline_map
from openpilot.sunnypilot.navd.offline_map import OfflineMapRenderer, make_renderer, tile_bounds

METER = 1 / 111319.49079327358  # degrees of latitude at the equator, and of longitude there too
LAT, LON = 46.6, 6.6  # well inside one 0.25 degree square, away from its edges


def road(cls, points):
  return Road("", "", cls, False, 0., 0., 0., points)


class FakeStore:
  """Offline squares in memory: key -> roads, a missing key is a square not downloaded."""
  def __init__(self, squares):
    self.squares = squares

  def roads(self, key):
    return self.squares.get(key)

  def coverage(self):
    return set(self.squares)


class FakeParams:
  def __init__(self, prime_type):
    self.prime_type = prime_type

  def get(self, key):
    return self.prime_type if key == "PrimeType" else None


def north_road(cls=1, lon=LON):
  # 500 m north and south of the test point
  return road(cls, [(LAT - 500 * METER, lon), (LAT + 500 * METER, lon)])


class TestOfflineMap(unittest.TestCase):
  def test_tile_bounds(self):
    self.assertEqual(tile_bounds(0, 0, 0)[1::2], (-180.0, 180.0))
    south, west, north, east = tile_bounds(15, 17000, 11600)
    self.assertLess(south, north)
    self.assertAlmostEqual(east - west, 360 / 2 ** 15)

  def test_road_under_the_car_draws_and_is_valid(self):
    renderer = OfflineMapRenderer(FakeStore({tile_key(LAT, LON): [north_road()]}))
    route = np.array([[LON, LAT - 0.005], [LON, LAT + 0.005]])
    image, valid = renderer.render(LON, LAT, 0, route)
    self.assertTrue(valid)
    self.assertEqual(image[100, 128], 128)  # the route over the road, ahead of the car
    self.assertEqual(image[100, 128 + 5], 255)  # the road beside the route line

  def test_no_road_near_the_car_is_not_valid(self):
    renderer = OfflineMapRenderer(FakeStore({tile_key(LAT, LON): [north_road(lon=LON + 0.01)]}))
    route = np.array([[LON, LAT - 0.005], [LON, LAT + 0.005]])
    self.assertFalse(renderer.render(LON, LAT, 0, route)[1])

  def test_square_not_downloaded_is_not_valid(self):
    renderer = OfflineMapRenderer(FakeStore({}))
    route = np.array([[LON, LAT - 0.005], [LON, LAT + 0.005]])
    image, valid = renderer.render(LON, LAT, 0, route)
    self.assertFalse(valid)
    self.assertEqual(image[100, 128], 128)  # the route still shows

  def test_road_classes(self):
    renderer = OfflineMapRenderer(FakeStore({tile_key(LAT, LON): [north_road(1), north_road(2), north_road(8), north_road(12)]}))
    styles = set()
    for tile in renderer.view_tiles(LON, LAT):
      styles |= set(renderer.roads(*tile)[2].tolist())
    self.assertEqual(styles, {MAJOR, STREET, MINOR})  # motorway, motorway link, secondary link, residential

  def test_prime_and_downloads_pick_the_source(self):
    downloaded = FakeStore({tile_key(LAT, LON): [north_road()]})
    self.assertIsInstance(make_renderer(FakeParams(0), downloaded), OfflineMapRenderer)
    self.assertIsInstance(make_renderer(FakeParams(None), downloaded), OfflineMapRenderer)
    for params, store in ((FakeParams(2), downloaded), (FakeParams(0), FakeStore({}))):
      with patch("openpilot.selfdrive.navigation.tiles.RemoteTiles.__init__", return_value=None), \
           patch("openpilot.selfdrive.navigation.pmtiles.PMTiles.__init__", return_value=None) as pmtiles, \
           patch("openpilot.selfdrive.navigation.renderer.MapRenderer.__init__", return_value=None):
        renderer = make_renderer(params, store)  # prime, or nothing downloaded: comma's basemap as upstream
      self.assertNotIsInstance(renderer, OfflineMapRenderer)
      self.assertIsInstance(renderer, MapRenderer)
      pmtiles.assert_called_once()

  def test_prefetch_and_close_need_nothing(self):
    renderer = OfflineMapRenderer(FakeStore({}))
    renderer.prefetch(np.zeros((2, 2)))
    renderer.archive.close()
    self.assertTrue(offline_map.has_prime(FakeParams(1)))


  def test_preload_reads_the_squares_near_the_car_once(self):
    near_edge = (46.749, LON)  # 110 m south of the 46.75 edge: the square to the north is read ahead too
    store = FakeStore({tile_key(*near_edge): [north_road()], tile_key(46.8, LON): [], tile_key(47.5, LON): []})
    store.roads = MagicMock(side_effect=store.roads)
    renderer = OfflineMapRenderer(store)
    renderer.preload(*near_edge)
    renderer._preloading.join()
    self.assertEqual({c.args[0] for c in store.roads.call_args_list}, {tile_key(*near_edge), tile_key(46.8, LON)})
    renderer.preload(*near_edge)  # the same squares: nothing read again
    self.assertIsNone(renderer._preloading.join())
    self.assertEqual(store.roads.call_count, 2)
    self.assertLessEqual(len(offline_map.squares_near(LAT, LON)), 4)

  def test_mapsd_draws_the_roads_without_a_route(self):
    from openpilot.selfdrive.navigation.helpers import Position
    from openpilot.selfdrive.navigation.mapsd import MapsD
    mapsd = MapsD()
    mapsd.renderer = OfflineMapRenderer(FakeStore({tile_key(LAT, LON): [north_road()]}))
    fix = Position(LAT, LON, 0., 123, 'gpsLocationExternal')
    with patch("openpilot.selfdrive.navigation.mapsd.latest_position", return_value=fix):
      sm = MagicMock()
      sm.updated = {'navRoute': False}
      image, timestamp = mapsd.update(sm)
    self.assertEqual(timestamp, 123)
    self.assertEqual(image[100, 128], 255)  # the road ahead, no route line over it
    self.assertIsNone(mapsd.tracker)

if __name__ == "__main__":
  unittest.main()
