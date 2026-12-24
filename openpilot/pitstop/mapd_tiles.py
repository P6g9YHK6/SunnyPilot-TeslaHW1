"""
Read the offline road tiles mapd downloads (the Maps page), for PitStop's own map, street search and turn hints.

A tile is one 0.25 degree square, a packed capnp Offline message, at <root>/offline/<lat 2deg>/<lon 2deg>/<box>.
Roads are split where they meet, so a junction is a coordinate two roads share. There are no buildings, water
or place names in them: the map drawn from them is roads only.
"""
import gzip
import json
import logging
import math
import os
import threading
import time
import unicodedata
from collections import OrderedDict

from openpilot.common.hardware.hw import Paths

logger = logging.getLogger("pitstop")

TILE_DEG = 0.25
GROUP_DEG = 2
SCHEMA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mapd_offline.capnp")

# HighwayClass numbers of the tiles
CLASSES = ["unknown", "motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary",
           "secondary_link", "tertiary", "tertiary_link", "unclassified", "residential", "living_street"]
MOTORWAY, MOTORWAY_LINK, TRUNK, TRUNK_LINK, PRIMARY, PRIMARY_LINK, SECONDARY, SECONDARY_LINK, TERTIARY, TERTIARY_LINK = range(1, 11)
LINKS = {MOTORWAY_LINK, TRUNK_LINK, PRIMARY_LINK, SECONDARY_LINK, TERTIARY_LINK}

# what each map level shows, and how much its lines are simplified (meters)
LEVEL_CLASSES = (
  {MOTORWAY, TRUNK, PRIMARY},
  {MOTORWAY, MOTORWAY_LINK, TRUNK, TRUNK_LINK, PRIMARY, PRIMARY_LINK, SECONDARY, TERTIARY},
  set(range(len(CLASSES))),
)
LEVEL_TOLERANCE = (60., 12., 2.)
EARTH_R = 6371000.
COVERAGE_TTL = 60.
CACHE_TILES = 8
CLUSTER_M = 1500.      # one street name more than this far apart is another street (another village)
SAME_STREET_M = 3000.  # in search results, the same name closer than this is the same street
LANDMARK_CLASSES = {MOTORWAY, TRUNK, PRIMARY, SECONDARY}  # roads that tell a search result's area
LANDMARK_M = 2500.
COMPASS = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"]

_schema = None
_schema_lock = threading.Lock()


def schema():
  global _schema
  with _schema_lock:
    if _schema is None:
      import capnp
      _schema = capnp.load(SCHEMA)
    return _schema


def tiles_root() -> str:
  return os.path.join(Paths.mapd_root(), "offline")


def tile_key(lat: float, lon: float) -> tuple[float, float]:
  return (math.floor(lat / TILE_DEG) * TILE_DEG, math.floor(lon / TILE_DEG) * TILE_DEG)


def tile_id(key: tuple[float, float]) -> str:
  return f"{key[0]:.2f}_{key[1]:.2f}"


def parse_tile_id(text: str) -> tuple[float, float]:
  lat, lon = (float(x) for x in text.split("_"))
  if not (-90 <= lat < 90 and -180 <= lon < 180):
    raise ValueError(text)
  return tile_key(lat + TILE_DEG / 2, lon + TILE_DEG / 2)


def tile_path(root: str, key: tuple[float, float]) -> str:
  lat, lon = key
  group = f"{int(math.floor(lat / GROUP_DEG) * GROUP_DEG)}/{int(math.floor(lon / GROUP_DEG) * GROUP_DEG)}"
  return os.path.join(root, group, f"{lat:.6f}_{lon:.6f}_{lat + TILE_DEG:.6f}_{lon + TILE_DEG:.6f}")


def meters(a, b) -> float:
  """Distance between two (lat, lon), close enough for a few km."""
  x = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
  y = math.radians(b[0] - a[0])
  return math.hypot(x, y) * EARTH_R


def bearing(a, b) -> float:
  x = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
  y = math.radians(b[0] - a[0])
  return math.degrees(math.atan2(x, y)) % 360


class Road:
  __slots__ = ("box", "cls", "name", "oneway", "points", "ref", "speed", "speed_back", "speed_fwd")

  def __init__(self, name, ref, cls, oneway, speed, speed_fwd, speed_back, points):
    self.name, self.ref, self.cls, self.oneway = name, ref, cls, oneway
    self.speed, self.speed_fwd, self.speed_back = speed, speed_fwd, speed_back
    self.points = points
    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    self.box = (min(lats), min(lons), max(lats), max(lons))

  @property
  def label(self) -> str:
    return self.name or self.ref

  def speed_limit(self, forward: bool = True) -> float:
    """m/s, 0 when unknown."""
    directional = self.speed_fwd if forward else self.speed_back
    return directional or self.speed or 0.


def decode_tile(data: bytes) -> list[Road]:
  message = schema().Offline.from_bytes_packed(data, traversal_limit_in_words=2 ** 40)
  roads = []
  for w in message.ways:
    points = [(n.latitude, n.longitude) for n in w.nodes]
    if len(points) < 2:
      continue
    roads.append(Road(w.name, w.ref, w.highwayClass.raw, w.oneWay, w.maxSpeed, w.maxSpeedForward, w.maxSpeedBackward, points))
  return roads


def simplify(points: list, tolerance: float) -> list:
  """Douglas-Peucker in meters, iterative."""
  if len(points) < 3 or tolerance <= 0:
    return points
  lat0 = math.radians(points[0][0])
  xy = [(math.radians(p[1]) * math.cos(lat0) * EARTH_R, math.radians(p[0]) * EARTH_R) for p in points]
  keep = [False] * len(points)
  keep[0] = keep[-1] = True
  stack = [(0, len(points) - 1)]
  while stack:
    start, end = stack.pop()
    ax, ay = xy[start]
    bx, by = xy[end]
    dx, dy = bx - ax, by - ay
    length = math.hypot(dx, dy)
    worst, index = 0., -1
    for i in range(start + 1, end):
      px, py = xy[i]
      d = abs(dy * px - dx * py + bx * ay - by * ax) / length if length else math.hypot(px - ax, py - ay)
      if d > worst:
        worst, index = d, i
    if worst > tolerance and index > 0:
      keep[index] = True
      stack.append((start, index))
      stack.append((index, end))
  return [p for p, k in zip(points, keep, strict=True) if k]


def encode_polyline(points: list, precision: int = 5) -> str:
  out, prev_lat, prev_lon = [], 0, 0
  factor = 10 ** precision
  for lat, lon in points:
    ilat, ilon = round(lat * factor), round(lon * factor)
    for d in (ilat - prev_lat, ilon - prev_lon):
      v = ~(d << 1) if d < 0 else d << 1
      while v >= 0x20:
        out.append(chr((0x20 | (v & 0x1f)) + 63))
        v >>= 5
      out.append(chr(v + 63))
    prev_lat, prev_lon = ilat, ilon
  return "".join(out)


def fold(text: str) -> str:
  """Lower case without accents, for search: "Général" matches "general"."""
  return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))


class TileStore:
  """Decoded tiles, a few at a time, and which squares are downloaded."""

  def __init__(self, root: str | None = None, cache_tiles: int = CACHE_TILES):
    self.root = root or tiles_root()
    self.cache_tiles = cache_tiles
    self.lock = threading.Lock()
    self._tiles: OrderedDict = OrderedDict()
    self._names: OrderedDict = OrderedDict()
    self._coverage: set | None = None
    self._coverage_at = 0.

  def coverage(self) -> set:
    now = time.monotonic()
    if self._coverage is not None and now - self._coverage_at < COVERAGE_TTL:
      return self._coverage
    keys = set()
    for _dirpath, _, files in os.walk(self.root):
      for f in files:
        parts = f.split("_")
        if len(parts) == 4:
          try:
            keys.add(tile_key(float(parts[0]) + TILE_DEG / 2, float(parts[1]) + TILE_DEG / 2))
          except ValueError:
            pass
    self._coverage, self._coverage_at = keys, now
    return keys

  def covered(self, lat: float, lon: float) -> bool:
    return tile_key(lat, lon) in self.coverage()

  def version(self, key) -> str:
    try:
      st = os.stat(tile_path(self.root, key))
      return f"{int(st.st_mtime)}-{st.st_size}"
    except OSError:
      return ""

  def roads(self, key) -> list[Road] | None:
    with self.lock:
      if key in self._tiles:
        self._tiles.move_to_end(key)
        return self._tiles[key]
    try:
      with open(tile_path(self.root, key), "rb") as f:
        data = f.read()
    except OSError:
      return None
    roads = decode_tile(data)
    with self.lock:
      self._tiles[key] = roads
      while len(self._tiles) > self.cache_tiles:
        self._tiles.popitem(last=False)
    return roads

  def roads_near(self, points: list, margin: float = 0.002) -> list[Road]:
    """Roads of every tile the points pass through (and their edges)."""
    keys = set()
    for lat, lon in points:
      for dlat in (-margin, 0, margin):
        for dlon in (-margin, 0, margin):
          keys.add(tile_key(lat + dlat, lon + dlon))
    out: list[Road] = []
    for key in sorted(keys):
      out.extend(self.roads(key) or [])
    return out

  # ---- map ----

  def map_roads(self, key, level: int) -> list[list]:
    """[class, label, encoded polyline] for one tile at one level."""
    roads = self.roads(key)
    if roads is None:
      return []
    classes, tolerance = LEVEL_CLASSES[level], LEVEL_TOLERANCE[level]
    out: list[tuple[int, str, str]] = []
    for r in roads:
      if r.cls not in classes:
        continue
      points = simplify(r.points, tolerance)
      if len(points) >= 2:
        out.append((r.cls, r.label, encode_polyline(points)))
    out.sort(key=lambda x: -x[0])  # small roads first, big ones drawn on top
    return [list(x) for x in out]

  # ---- street search ----

  def street_names(self, key) -> list[tuple]:
    """(label, folded label, lat, lon, class) per street, one entry per place the name occurs in the tile."""
    with self.lock:
      if key in self._names:
        self._names.move_to_end(key)
        return self._names[key]
    roads = self.roads(key) or []
    clusters: dict[str, list] = {}
    for r in roads:
      label = r.label
      if not label:
        continue
      mid = r.points[len(r.points) // 2]
      spots = clusters.setdefault(label, [])
      for spot in spots:
        if meters(spot[0], mid) < CLUSTER_M:
          spot[1].append(mid)
          spot[2] = min(spot[2], r.cls)
          break
      else:
        spots.append([mid, [mid], r.cls])
    names = []
    for label, spots in clusters.items():
      folded = fold(label)
      for _, mids, cls in spots:
        lat = sum(m[0] for m in mids) / len(mids)
        lon = sum(m[1] for m in mids) / len(mids)
        names.append((label, folded, lat, lon, cls))
    with self.lock:
      self._names[key] = names
      while len(self._names) > 64:
        self._names.popitem(last=False)
    return names

  def _main_road_near(self, lat: float, lon: float, other_than: str) -> str | None:
    """The closest named main road to a spot, which tells apart the many streets that share a name."""
    best = None
    for name, _, a, b, cls in self.street_names(tile_key(lat, lon)):
      if cls not in LANDMARK_CLASSES or name == other_than:
        continue
      d = meters((lat, lon), (a, b))
      if d < LANDMARK_M and (best is None or d < best[0]):
        best = (d, name)
    if best is None:
      return None
    return f"road {best[1]}" if any(c.isdigit() for c in best[1]) and " " not in best[1] else best[1]

  def search(self, query: str, near: tuple[float, float], radius_tiles: int = 3, limit: int = 12,
             deadline: float | None = None) -> list[dict]:
    """Streets whose name has every word of the query, closest first, from the tiles around near."""
    words = fold(query).split()
    if not words:
      return []
    center = tile_key(*near)
    coverage = self.coverage()
    keys = sorted(
      ((center[0] + i * TILE_DEG, center[1] + j * TILE_DEG) for i in range(-radius_tiles, radius_tiles + 1)
       for j in range(-radius_tiles, radius_tiles + 1)),
      key=lambda k: abs(k[0] - center[0]) + abs(k[1] - center[1]))
    found = []
    for key in keys:
      if key not in coverage:
        continue
      if deadline is not None and time.monotonic() > deadline:
        break
      for label, folded, lat, lon, cls in self.street_names(key):
        tokens = folded.replace("-", " ").replace("'", " ").split()
        if all(any(t.startswith(w) for t in tokens) or w in folded for w in words):
          distance = meters(near, (lat, lon))
          starts = folded.startswith(words[0]) or any(t.startswith(words[0]) for t in tokens[:2])
          found.append((distance * (0.7 if starts else 1.), label, lat, lon, cls, distance))
    found.sort()
    out: list[dict] = []
    for _, label, lat, lon, cls, distance in found:
      # a long street is several spots in the list; keep the closest one
      if any(o["name"] == label and meters((o["latitude"], o["longitude"]), (lat, lon)) < SAME_STREET_M for o in out):
        continue
      direction = COMPASS[round(bearing(near, (lat, lon)) / 45) % 8]
      landmark = self._main_road_near(lat, lon, label)
      out.append({"name": label, "latitude": round(lat, 6), "longitude": round(lon, 6), "class": CLASSES[cls],
                  "address": f"near {landmark}, {direction}" if landmark else direction,
                  "distance_m": round(distance), "bearing": round(bearing(near, (lat, lon)))})
      if len(out) >= limit:
        break
    return out


# ---- squares for the browser's map ----

def square_body(tiles: TileStore, key, level: int) -> bytes:
  """What /api/map/roads answers for a square, gzipped."""
  return gzip.compress(json.dumps({"tile": tile_id(key), "level": level, "roads": tiles.map_roads(key, level)},
                                  separators=(",", ":")).encode(), compresslevel=5)


def keep_square(path: str, body: bytes) -> bool:
  try:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"  # PitStop and its workers can build the same square
    with open(tmp, "wb") as f:
      f.write(body)
    os.replace(tmp, path)
    return True
  except OSError as e:
    logger.warning(f"[MAP] could not keep {path}: {e}")
    return False
