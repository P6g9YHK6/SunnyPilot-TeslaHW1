"""
Routing on the comma, from mapd's offline tiles: no internet, no traffic.

Each 0.25 degree square becomes a small road network (junctions and the road pieces between them, with travel times
from the speed limits) that is kept on disk next to the map squares. A route search reads squares only as it reaches
them, and only counts small roads near the start and the end, which keeps a long trip quick enough in Python.
The route found is a line; tile_route.build_route turns it into steps for navd, the same as the Tesla's own route.
"""
import heapq
import math
import os
import time

import numpy as np

from .mapd_tiles import SECONDARY_LINK, TERTIARY_LINK, Road, TileStore, meters, tile_id, tile_key
from .tile_route import NEAR_M, line_cells, near_line, road_speed

GRAPH_FORMAT = 4
LOCAL_M = 6000.           # small roads (below tertiary) count this close to the start or the end
TERTIARY_M = 30000.       # tertiary roads this close
SNAP_M = 250.             # the start and the end must be this close to a road
TURN_BACK_S = 60.         # what turning around at the start costs, when the car faces the other way
MAX_SPEED = 36.           # m/s, the fastest any road is assumed to be (keeps the search's estimate optimistic)
MAX_EXPANSIONS = 400_000
SEARCH_SECONDS = 25.


def point_key(lat: float, lon: float) -> tuple[int, int]:
  return round(lat * 1e6), round(lon * 1e6)


def _ll(key) -> tuple[float, float]:
  return key[0] / 1e6, key[1] / 1e6


class TileGraph:
  """The road pieces of one square, as arrays: kept on disk as .npz, read in a few milliseconds."""
  __slots__ = ("cls", "geo_lat", "geo_lon", "geo_off", "length", "name", "names", "ref", "road_of", "speed", "t_back", "t_fwd",
               "u", "v")

  def __init__(self, arrays: dict):
    self.u = arrays["u"]            # (n, 2) int32: lat, lon * 1e6 of the start of each piece
    self.v = arrays["v"]            # (n, 2) int32: its end
    self.length = arrays["length"]  # meters
    self.t_fwd = arrays["t_fwd"]    # seconds start to end, inf when it is one way the other way
    self.t_back = arrays["t_back"]
    self.cls = arrays["cls"]
    self.name = arrays["name"]      # index into names, -1 without one
    self.ref = arrays["ref"]        # the road number, also into names
    self.names = [str(n) for n in arrays["names"]]
    self.speed = arrays["speed"]    # (n, 3) m/s speed limits: both ways, forward, back; 0 unknown
    self.road_of = arrays["road"]   # the map road each piece was cut from: its pieces follow each other, in order
    self.geo_off = arrays["geo_off"]  # piece i's line is geo_lat/lon[geo_off[i]:geo_off[i + 1]]
    self.geo_lat = arrays["geo_lat"]
    self.geo_lon = arrays["geo_lon"]

  def __len__(self) -> int:
    return len(self.length)

  def line(self, i: int) -> list[tuple[float, float]]:
    a, b = self.geo_off[i], self.geo_off[i + 1]
    return list(zip((self.geo_lat[a:b] / 1e6).tolist(), (self.geo_lon[a:b] / 1e6).tolist(), strict=True))

  def road(self, i: int) -> Road:
    """The whole map road piece i was cut from, for the turn builder (which wants roads as the map has them)."""
    first, last = np.searchsorted(self.road_of, self.road_of[i], side="left"), np.searchsorted(self.road_of, self.road_of[i], side="right")
    points: list = []
    for k in range(int(first), int(last)):
      line = self.line(k)
      points += line[1:] if points and points[-1] == line[0] else line
    name = self.names[self.name[i]] if self.name[i] >= 0 else ""
    ref = self.names[self.ref[i]] if self.ref[i] >= 0 else ""
    speed, fwd, back = self.speed[i].tolist()
    return Road(name, ref, int(self.cls[i]), bool(np.isinf(self.t_back[i])), speed, fwd, back, points)


def build_graph(roads) -> dict:
  """Arrays for a square's roads, cut at every point two roads share (roads are not always cut at junctions)."""
  seen: dict = {}
  ends = set()
  keyed = []
  for road in roads:
    if not road.cls or len(road.points) < 2:
      continue
    keys = [point_key(*p) for p in road.points]
    keyed.append((road, keys))
    ends.add(keys[0])
    ends.add(keys[-1])
    for k in set(keys):
      seen[k] = seen.get(k, 0) + 1
  names: dict[str, int] = {}
  u, v, length, t_fwd, t_back, cls, name, ref, speed, road_of, geo_off, geo_lat, geo_lon = [], [], [], [], [], [], [], [], [], [], [0], [], []
  for road_i, (road, keys) in enumerate(keyed):
    name_i = names.setdefault(road.name, len(names)) if road.name else -1
    ref_i = names.setdefault(road.ref, len(names)) if road.ref else -1
    limits = (road.speed or 0., road.speed_fwd or 0., road.speed_back or 0.)
    fwd_speed, back_speed = road_speed(road, True), road_speed(road, False)
    start = 0
    for i in range(1, len(keys)):
      if i < len(keys) - 1 and keys[i] not in ends and seen.get(keys[i], 0) < 2:
        continue
      pts = road.points[start:i + 1]
      dist = sum(meters(pts[j - 1], pts[j]) for j in range(1, len(pts)))
      if dist > 0:
        line = pts  # kept whole: the turn builder reads these lines, and thinning them changes its turns
        u.append(keys[start])
        v.append(keys[i])
        length.append(dist)
        t_fwd.append(dist / fwd_speed)
        t_back.append(math.inf if road.oneway else dist / back_speed)
        cls.append(road.cls)
        name.append(name_i)
        ref.append(ref_i)
        speed.append(limits)
        road_of.append(road_i)
        geo_lat.extend(round(p[0] * 1e6) for p in line)
        geo_lon.extend(round(p[1] * 1e6) for p in line)
        geo_off.append(len(geo_lat))
      start = i
  return {
    "format": np.array([GRAPH_FORMAT]),
    "u": np.array(u, dtype=np.int32).reshape(-1, 2), "v": np.array(v, dtype=np.int32).reshape(-1, 2),
    "length": np.array(length, dtype=np.float32), "t_fwd": np.array(t_fwd, dtype=np.float32),
    "t_back": np.array(t_back, dtype=np.float32), "cls": np.array(cls, dtype=np.uint8),
    "name": np.array(name, dtype=np.int32), "ref": np.array(ref, dtype=np.int32),
    "speed": np.array(speed, dtype=np.float32).reshape(-1, 3), "road": np.array(road_of, dtype=np.int32), "names": np.array(list(names) or [""]),
    "geo_off": np.array(geo_off, dtype=np.int32), "geo_lat": np.array(geo_lat, dtype=np.int32),
    "geo_lon": np.array(geo_lon, dtype=np.int32),
  }


class GraphStore:
  """Square road networks, from disk when built before, else from the tiles (about a second each on the comma)."""

  def __init__(self, tiles: TileStore, cache_dir: str | None):
    self.tiles = tiles
    self.cache_dir = cache_dir
    self._graphs: dict = {}

  def path(self, key, version: str) -> str | None:
    return os.path.join(self.cache_dir, f"{tile_id(key)}_g{GRAPH_FORMAT}_{version}.npz") if self.cache_dir else None

  def have(self, key) -> bool:
    version = self.tiles.version(key)
    path = self.path(key, version) if version else None
    return bool(path and os.path.exists(path))

  def get(self, key) -> TileGraph | None:
    if key in self._graphs:
      return self._graphs[key]
    version = self.tiles.version(key)
    graph = None
    if version:
      path = self.path(key, version)
      try:
        if path:
          with np.load(path) as f:
            graph = TileGraph(dict(f))
      except (OSError, ValueError, KeyError):
        graph = None
      if graph is None:
        arrays = build_graph(self.tiles.roads(key) or [])
        graph = TileGraph(arrays)
        if path:
          try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = f"{path}.{os.getpid()}.tmp.npz"  # two workers can build the same square
            np.savez_compressed(tmp, **arrays)
            os.replace(tmp, path)
          except OSError:
            pass
    self._graphs[key] = graph
    if len(self._graphs) > 160:  # a long trip's squares, and a few more
      self._graphs.pop(next(iter(self._graphs)))
    return graph


def graph_roads_along(graphs: "GraphStore", points: list, near_m: float = NEAR_M) -> list[Road]:
  """The pieces near a line, as roads: what the turn builder needs, without decoding the map squares again."""
  lat0 = points[0][0]
  lat_m, lon_m = 111195., 111195. * math.cos(math.radians(lat0))
  margin = 0.002
  keys = {tile_key(lat + dlat, lon + dlon) for lat, lon in points for dlat in (-margin, 0, margin) for dlon in (-margin, 0, margin)}
  # the line's cells, near_m wide, and their neighbors
  dense = []
  for k in range(1, len(points)):
    a, b = points[k - 1], points[k]
    n = max(1, int(meters(a, b) // (near_m / 2)))
    dense += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
  dense.append(points[-1])
  cells = set()
  for lat, lon in dense:
    cx, cy = int(lon * lon_m // near_m), int(lat * lat_m // near_m)
    cells.update((cx + dx, cy + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1))
  cell_ids = np.array(sorted(cx * 1_000_003 + cy for cx, cy in cells), dtype=np.int64)
  rad0, exact_cells = line_cells(points, near_m)
  out: list[Road] = []
  for key in sorted(keys):
    graph = graphs.get(key)
    if graph is None or not len(graph):
      continue
    cx = np.floor(graph.geo_lon / 1e6 * lon_m / near_m).astype(np.int64)
    cy = np.floor(graph.geo_lat / 1e6 * lat_m / near_m).astype(np.int64)
    hit = np.isin(cx * 1_000_003 + cy, cell_ids)
    starts = graph.geo_off[:-1]
    near = np.maximum.reduceat(hit, starts) if len(hit) else np.zeros(0, bool)
    # long straight pieces can pass the line with every point far away: the exact check for those
    long_ones = np.nonzero(~near & (graph.length > near_m))[0]
    for i in long_ones.tolist():
      if near_line(graph.line(i), rad0, exact_cells, near_m):
        near[i] = True
    # one road for all the pieces near the line it was cut from
    for road_i in sorted(set(graph.road_of[near].tolist())):
      out.append(graph.road(int(np.searchsorted(graph.road_of, road_i))))
  return out


def _heading(a, b) -> float:
  y = math.sin(math.radians(b[1] - a[1])) * math.cos(math.radians(b[0]))
  x = math.cos(math.radians(a[0])) * math.sin(math.radians(b[0])) - \
      math.sin(math.radians(a[0])) * math.cos(math.radians(b[0])) * math.cos(math.radians(b[1] - a[1]))
  return math.degrees(math.atan2(y, x)) % 360


def _project(p, a, b) -> tuple[float, float]:
  """(fraction along a-b, distance in meters) of the closest point to p."""
  scale = math.cos(math.radians(p[0]))
  ax, ay, bx, by, px, py = a[1] * scale, a[0], b[1] * scale, b[0], p[1] * scale, p[0]
  dx, dy = bx - ax, by - ay
  seg = dx * dx + dy * dy
  t = 0. if seg == 0 else max(0., min(1., ((px - ax) * dx + (py - ay) * dy) / seg))
  return t, math.hypot(px - (ax + t * dx), py - (ay + t * dy)) * 111195.


def on_line(p, points: list, within_m: float) -> bool:
  return any(_project(p, points[k - 1], points[k])[1] <= within_m for k in range(1, len(points)))


class Snap:
  """Where a point meets the road network: piece i of a square, cut at its line's point j plus a fraction."""
  __slots__ = ("dist", "frac", "graph", "heading", "i", "j", "key", "point")

  def __init__(self, graph, key, i, j, frac, point, dist, heading):
    self.graph, self.key, self.i, self.j, self.frac, self.point, self.dist, self.heading = graph, key, i, j, frac, point, dist, heading

  def lines(self) -> tuple[list, list, float]:
    """The piece's line before and after the point, and the fraction of its length before it."""
    line = self.graph.line(self.i)
    before = [*line[:self.j + 1], self.point]
    after = [self.point, *line[self.j + 1:]]
    done = sum(meters(before[k - 1], before[k]) for k in range(1, len(before)))
    total = done + sum(meters(after[k - 1], after[k]) for k in range(1, len(after)))
    return before, after, (done / total if total > 0 else 0.)


class OfflineRouter:
  def __init__(self, graphs: GraphStore):
    self.graphs = graphs

  def snap(self, point) -> Snap | None:
    key = tile_key(*point)
    graph = self.graphs.get(key)
    if graph is None or not len(graph):
      return None
    p = np.array(point_key(*point))
    # the pieces whose ends are within a few km first, then the closest point of their lines
    near = np.nonzero((np.abs(graph.u - p).max(axis=1) < 20000) | (np.abs(graph.v - p).max(axis=1) < 20000))[0]
    best = None
    for i in near.tolist():
      line = graph.line(i)
      for j in range(len(line) - 1):
        frac, dist = _project(point, line[j], line[j + 1])
        if dist > SNAP_M or (best is not None and dist >= best.dist):
          continue
        at = (line[j][0] + frac * (line[j + 1][0] - line[j][0]), line[j][1] + frac * (line[j + 1][1] - line[j][1]))
        best = Snap(graph, key, i, j, frac, at, dist, _heading(line[j], line[j + 1]))
    return best

  def route(self, start, end, bearing: float | None = None, deadline: float | None = None) -> dict | None:
    """The fastest line from start to end on the offline maps: {points, seconds, meters}, or None."""
    deadline = deadline or time.monotonic() + SEARCH_SECONDS
    s, e = self.snap(start), self.snap(end)
    if s is None or e is None:
      return None
    s_before, s_after, s_frac = s.lines()
    e_before, e_after, e_frac = e.lines()
    gs, ge = s.graph, e.graph
    turn_fwd = TURN_BACK_S if bearing is not None and abs((s.heading - bearing + 180) % 360 - 180) > 100 else 0.
    turn_back = TURN_BACK_S if bearing is not None and turn_fwd == 0. else 0.

    START, END = ("start",), ("end",)
    adj: dict = {}
    loaded: set = set()
    total_m = meters(start, end)

    lat_m, lon_m = 111195., 111195. * math.cos(math.radians(start[0]))

    def load(key):
      """The square's pieces the search may use: main roads everywhere, small ones only near the start or the end."""
      loaded.add(key)
      graph = self.graphs.get(key)
      if graph is None or not len(graph):
        return
      near = np.full(len(graph), np.inf)
      for lat, lon in (start, end):
        d = np.hypot((graph.u[:, 0] / 1e6 - lat) * lat_m, (graph.u[:, 1] / 1e6 - lon) * lon_m)
        near = np.minimum(near, d)
      cls = graph.cls
      keep = (cls <= SECONDARY_LINK) | ((cls <= TERTIARY_LINK) & (near < TERTIARY_M)) | (near < LOCAL_M)
      if total_m < LOCAL_M:
        keep[:] = True
      idx = np.nonzero(keep)[0]
      u, v = graph.u[idx].tolist(), graph.v[idx].tolist()
      tf, tb = graph.t_fwd[idx].tolist(), graph.t_back[idx].tolist()
      for k, i in enumerate(idx.tolist()):
        a, b = (u[k][0], u[k][1]), (v[k][0], v[k][1])
        if tf[k] != math.inf:
          adj.setdefault(a, []).append((b, tf[k], key, i, True))
        if tb[k] != math.inf:
          adj.setdefault(b, []).append((a, tb[k], key, i, False))

    # the ends of the pieces the start and the end are on
    su, sv = tuple(gs.u[s.i].tolist()), tuple(gs.v[s.i].tolist())
    eu, ev = tuple(ge.u[e.i].tolist()), tuple(ge.v[e.i].tolist())
    first = []
    if gs.t_fwd[s.i] != np.inf:
      first.append((sv, float(gs.t_fwd[s.i]) * (1 - s_frac) + turn_fwd, "fwd"))
    if gs.t_back[s.i] != np.inf:
      first.append((su, float(gs.t_back[s.i]) * s_frac + turn_back, "back"))
    last = {}
    if ge.t_fwd[e.i] != np.inf:
      last[eu] = (float(ge.t_fwd[e.i]) * e_frac, "fwd")
    if ge.t_back[e.i] != np.inf:
      last[ev] = (float(ge.t_back[e.i]) * (1 - e_frac), "back")

    def estimate(node) -> float:
      return meters(_ll(node), end) / MAX_SPEED

    best_cost: dict = {START: 0.}
    came: dict = {}
    heap: list = []
    for node, cost, how in first:
      if cost < best_cost.get(node, math.inf):
        best_cost[node] = cost
        came[node] = (START, how)
        heapq.heappush(heap, (cost + estimate(node), cost, node))
    # both on the same piece, the end ahead of the start
    if s.key == e.key and s.i == e.i:
      if e_frac >= s_frac and gs.t_fwd[s.i] != np.inf:
        best_cost[END], came[END] = float(gs.t_fwd[s.i]) * (e_frac - s_frac) + turn_fwd, (START, "same_fwd")
      elif e_frac < s_frac and gs.t_back[s.i] != np.inf:
        best_cost[END], came[END] = float(gs.t_back[s.i]) * (s_frac - e_frac) + turn_back, (START, "same_back")
      if END in best_cost:
        heapq.heappush(heap, (best_cost[END], best_cost[END], END))

    expansions = 0
    while heap:
      _, cost, node = heapq.heappop(heap)
      if node == END:
        break
      if cost > best_cost.get(node, math.inf):
        continue
      expansions += 1
      if expansions > MAX_EXPANSIONS or (expansions % 2000 == 0 and time.monotonic() > deadline):
        return None
      tk = tile_key(*_ll(node))
      if tk not in loaded:
        load(tk)
      if node in last:
        c = cost + last[node][0]
        if c < best_cost.get(END, math.inf):
          best_cost[END], came[END] = c, (node, last[node][1])
          heapq.heappush(heap, (c, c, END))
      for nxt, t, key, i, fwd in adj.get(node, ()):
        c = cost + t
        if c < best_cost.get(nxt, math.inf):
          best_cost[nxt] = c
          came[nxt] = (node, (key, i, fwd))
          heapq.heappush(heap, (c + estimate(nxt), c, nxt))
    if END not in came:
      return None

    # the line, from the end back to the start
    pieces = []
    node = END
    while node != START:
      prev, how = came[node]
      pieces.append((prev, node, how))
      node = prev
    pieces.reverse()
    points: list = []

    def extend(line):
      for p in line:
        if not points or meters(points[-1], p) > 0.5:
          points.append(p)

    for prev, node, how in pieces:
      if prev == START and how == "fwd":
        extend(s_after)
      elif prev == START and how == "back":
        extend(list(reversed(s_before)))
      elif prev == START and how in ("same_fwd", "same_back"):
        extend([s.point, e.point])
      elif node == END:
        extend(e_before if how == "fwd" else list(reversed(e_after)))
      else:
        key, i, fwd = how
        graph = self.graphs.get(key)
        assert graph is not None  # it was read to find this piece
        line = graph.line(i)
        extend(line if fwd else list(reversed(line)))
    dist = sum(meters(points[k - 1], points[k]) for k in range(1, len(points)))
    return {"points": points, "seconds": best_cost[END], "meters": dist, "expansions": expansions}

