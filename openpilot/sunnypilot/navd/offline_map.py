"""The on-screen navigation map drawn from the offline mapd roads, for a device without comma prime.

comma's hosted basemap answers 403 without prime, so mapsd would retry it forever and never draw. The offline roads
PitStop downloads (0.25 degree squares under Paths.mapd_root()) hold the same road classes the map style uses, without
service roads, tracks, bridges or tunnels. The image only feeds the onroad UI, never the driving model.
"""
import math
import threading
from functools import lru_cache
from typing import Any, Protocol

import numpy as np

from openpilot.common.params import Params
from openpilot.pitstop.mapd_tiles import TileStore, tile_key
from openpilot.selfdrive.navigation.renderer import MAJOR, MEDIUM, MINOR, STREET, ZOOM, MapRenderer, mercator

# mapd_offline.capnp HighwayClass -> renderer style
STYLES = {
  1: MAJOR, 3: MAJOR, 5: MAJOR,  # motorway, trunk, primary
  7: MEDIUM, 9: MEDIUM,  # secondary, tertiary
  2: STREET, 4: STREET, 6: STREET,  # motorway, trunk and primary links
  8: MINOR, 10: MINOR,  # secondary and tertiary links
}  # unclassified, residential, living streets and unknown roads draw as streets


PRELOAD_M = 2000.  # squares this close to the car are read ahead, so crossing into one doesn't stall the map
METERS_PER_DEG = 111320.


def squares_near(latitude: float, longitude: float, distance: float = PRELOAD_M) -> set:
  """The square under a point and those within distance of it: at most four, the cache holds eight."""
  dlat = distance / METERS_PER_DEG
  dlon = distance / (METERS_PER_DEG * max(math.cos(math.radians(latitude)), 0.1))
  return {tile_key(latitude + a, longitude + b) for a in (-dlat, 0., dlat) for b in (-dlon, 0., dlon)}


class RoadSource(Protocol):
  def roads(self, key) -> list | None: ...

  def coverage(self) -> set: ...


class ParamReader(Protocol):
  def get(self, key: str) -> Any: ...


def has_prime(params: ParamReader) -> bool:
  return (params.get("PrimeType") or 0) > 0


def tile_bounds(zoom: int, x: int, y: int) -> tuple[float, float, float, float]:
  """South, west, north and east edges of a web mercator tile, in degrees."""
  n = 1 << zoom
  west, east = x / n * 360.0 - 180.0, (x + 1) / n * 360.0 - 180.0
  north = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
  south = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n))))
  return south, west, north, east


class _NoArchive:
  """mapsd closes the archive with the renderer; the offline squares need nothing closed."""
  def close(self):
    pass


class OfflineMapRenderer(MapRenderer):
  def __init__(self, store: RoadSource | None = None):  # no super().__init__: it reads zoom limits from an archive
    self.archive = _NoArchive()
    self.store: RoadSource = store or TileStore()
    self.zoom = ZOOM
    self.roads = lru_cache(maxsize=128)(self._load_roads)
    self.draws_without_route = True  # the squares are on the device: a map around the car needs no route
    self._preloaded: set = set()
    self._preloading: threading.Thread | None = None

  def prefetch(self, route: np.ndarray):
    pass  # the squares are on the device already, see preload

  def preload(self, latitude: float, longitude: float) -> None:
    """Read the downloaded squares near the car in the background. Reading one takes seconds on the device, and
    doing it inside a frame would freeze the map just as the car enters it."""
    if self._preloading is not None and self._preloading.is_alive():
      return
    keys = squares_near(latitude, longitude) & self.store.coverage()
    if not keys or keys == self._preloaded:
      return
    self._preloaded = keys  # squares already in the store's cache come back at once

    def read():
      for key in keys:
        self.store.roads(key)
    self._preloading = threading.Thread(target=read, name="mapsd-preload", daemon=True)
    self._preloading.start()

  def _load_roads(self, x: int, y: int):
    """The tile's road segments in the renderer's form, or None when a square under it is not downloaded."""
    south, west, north, east = tile_bounds(self.zoom, x, y)
    keys = {tile_key(lat, lon) for lat in (south, north) for lon in (west, east)}
    starts, ends, styles, caps = [np.empty((0, 2))], [np.empty((0, 2))], [np.empty(0, int)], [np.empty((0, 2), bool)]
    for key in keys:
      roads = self.store.roads(key)
      if roads is None:
        return None
      for road in roads:
        lat0, lon0, lat1, lon1 = road.box
        if lat1 < south or lat0 > north or lon1 < west or lon0 > east:
          continue
        points = mercator(np.array([(lon, lat) for lat, lon in road.points], dtype=np.float64))
        n = len(points) - 1
        starts.append(points[:-1])
        ends.append(points[1:])
        styles.append(np.full(n, STYLES.get(road.cls, STREET)))
        ends_of_line = np.zeros((n, 2), dtype=bool)
        ends_of_line[0, 0] = ends_of_line[-1, 1] = True
        caps.append(ends_of_line)
    styles_all = np.concatenate(styles)
    return np.concatenate(starts), np.concatenate(ends), styles_all, np.zeros(len(styles_all), int), np.concatenate(caps)


def make_renderer(params: ParamReader | None = None, store: RoadSource | None = None) -> MapRenderer:
  """The offline roads without prime once some are downloaded, comma's hosted basemap otherwise."""
  store = store or TileStore()
  if not has_prime(params or Params()) and store.coverage():
    return OfflineMapRenderer(store)
  from openpilot.selfdrive.navigation.pmtiles import PMTiles
  from openpilot.selfdrive.navigation.tiles import RemoteTiles
  return MapRenderer(PMTiles(RemoteTiles()))
