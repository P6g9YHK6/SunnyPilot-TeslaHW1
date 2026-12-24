"""
Turn-by-turn for a route line that comes without it (the Tesla's own route), from the offline road tiles.

The line is walked every 10 m and each point is put on the road it runs along (within 25 m, same direction, one way
roads only forwards, staying on the same or a joining road when it can). Where the road changes a step starts; its
kind comes from the angle between the road before and after, and from the road classes (ramps, motorways,
roundabouts). The answer has OSRM's shape, so navd reads it with the converter it already has (osrm.py).

When a match is unsure, the step is left out: no hint is better than a wrong one.
"""
import math

from .mapd_tiles import (LINKS, MOTORWAY, MOTORWAY_LINK, PRIMARY, SECONDARY, TERTIARY, TRUNK, TRUNK_LINK, Road, TileStore, bearing, meters,
                         simplify)

SAMPLE_M = 10.
MATCH_M = 25.
MATCH_HEADING = 45.
STAY_BONUS = 8.        # meters of slack for staying on the same road
JOIN_BONUS = 4.        # and for moving onto a road that joins it
MIN_RUN_M = 40.        # a road matched for less than this is noise (a crossing, a bridge over the route)
HEADING_SPAN_M = 30.   # the direction before and after a junction is measured over this length
MIN_SIDE_SAMPLES = 3
RING_MAX_M = 600.      # one way roads closing into a loop this short are a roundabout
RING_HOPS = 10
MAX_EXIT = 5           # a higher exit count is more likely a miscount than a real roundabout, leave it out
ROUNDABOUT_WORDS = ("rond-point", "rond point", "giratoire", "kreisel", "kreisverkehr", "rotonda", "roundabout", "rotatoria")
CLASS_SPEED = {MOTORWAY: 30., MOTORWAY_LINK: 14., TRUNK: 25., TRUNK_LINK: 14., PRIMARY: 17., SECONDARY: 14., TERTIARY: 12.}
DEFAULT_SPEED = 9.
GRID_M = 50.
NEAR_M = 300.  # roads further than this from a route never touch its turns
GEOMETRY_TOLERANCE = 2.  # meters; the steps' lines are thinned this much before they go to navd
FAST = {MOTORWAY, TRUNK}


def _xy(p, lat0):
  return (math.radians(p[1]) * math.cos(lat0) * 6371000., math.radians(p[0]) * 6371000.)


def angle_diff(a: float, b: float) -> float:
  """b minus a, in -180..180 (positive = to the right)."""
  return (b - a + 180.) % 360. - 180.


def modifier_for(angle: float) -> str:
  a = abs(angle)
  if a < 20:
    return "straight"
  side = "right" if angle > 0 else "left"
  if a < 50:
    return "slight " + side
  if a < 140:
    return side
  return "sharp " + side


def resample(points: list, step: float = SAMPLE_M) -> list[tuple]:
  """(lat, lon, heading, index into points) every step meters along the line."""
  out = []
  carry = 0.
  for i in range(1, len(points)):
    a, b = points[i - 1], points[i]
    seg = meters(a, b)
    if seg <= 0:
      continue
    h = bearing(a, b)
    pos = step - carry if out else 0.
    while pos <= seg:
      t = pos / seg
      out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, h, i - 1))
      pos += step
    carry = seg - (pos - step)
  return out


def line_cells(points: list, cell: float = NEAR_M) -> tuple[float, set]:
  """The grid cells (cell meters wide) a line passes through, for near_line."""
  lat0 = math.radians(points[0][0])
  cells = set()
  for lat, lon, _, _ in resample(points, cell / 2):
    x, y = _xy((lat, lon), lat0)
    cells.add((int(x // cell), int(y // cell)))
  return lat0, cells


def near_line(road_points: list, lat0: float, cells: set, cell: float = NEAR_M) -> bool:
  """Whether a road comes within about a cell of the line those cells came from."""
  for k in range(len(road_points)):
    x, y = _xy(road_points[k], lat0)
    if any((int(x // cell) + dx, int(y // cell) + dy) in cells for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
      return True
    if k + 1 < len(road_points):
      # a long straight piece can pass the line with both ends far away: check along it too
      x2, y2 = _xy(road_points[k + 1], lat0)
      n = int(math.hypot(x2 - x, y2 - y) // cell)
      if any((int((x + (x2 - x) * i / (n + 1)) // cell), int((y + (y2 - y) * i / (n + 1)) // cell)) in cells for i in range(1, n + 1)):
        return True
  return False


def roads_along(points: list, roads: list[Road], near_m: float = NEAR_M) -> list[Road]:
  """The roads that come within about near_m of the line: a long route crosses squares of many thousand roads, and
  only the ones along it matter for matching and for the turns."""
  lat0, cells = line_cells(points, near_m)
  return [road for road in roads if near_line(road.points, lat0, cells, near_m)]


class Matcher:
  def __init__(self, roads: list[Road], lat0: float):
    self.roads = roads
    self.lat0 = math.radians(lat0)
    self.grid: dict[tuple, list] = {}
    self.nodes: dict[tuple, list] = {}
    self._rings: dict[int, frozenset | None] = {}
    self._lengths: dict[int, float] = {}
    for ri, road in enumerate(roads):
      xy = [_xy(p, self.lat0) for p in road.points]
      for k in range(len(xy) - 1):
        a, b = xy[k], xy[k + 1]
        for gx in range(int(min(a[0], b[0]) // GRID_M) - 1, int(max(a[0], b[0]) // GRID_M) + 2):
          for gy in range(int(min(a[1], b[1]) // GRID_M) - 1, int(max(a[1], b[1]) // GRID_M) + 2):
            self.grid.setdefault((gx, gy), []).append((ri, k, a, b))
      for p in road.points:
        self.nodes.setdefault(self.node_key(p), []).append(ri)

  @staticmethod
  def node_key(p) -> tuple:
    return (round(p[0], 6), round(p[1], 6))

  def length(self, ri: int) -> float:
    if ri not in self._lengths:
      pts = self.roads[ri].points
      self._lengths[ri] = sum(meters(pts[i - 1], pts[i]) for i in range(1, len(pts)))
    return self._lengths[ri]

  def ring(self, ri: int) -> frozenset | None:
    """The roads of the roundabout ri belongs to: one way roads that lead back to where ri starts, in a short loop."""
    if ri in self._rings:
      return self._rings[ri]
    found = None
    road = self.roads[ri]
    if road.oneway:
      target = self.node_key(road.points[0])
      stack: list[tuple[int, tuple[int, ...], float]] = [(ri, (ri,), self.length(ri))]
      while stack:
        cur, path, length = stack.pop()
        end = self.node_key(self.roads[cur].points[-1])
        if end == target:
          found = frozenset(path)
          break
        if len(path) >= RING_HOPS:
          continue
        for nxt in self.nodes.get(end, ()):
          r = self.roads[nxt]
          if nxt in path or not r.oneway or self.node_key(r.points[0]) != end:
            continue
          total = length + self.length(nxt)
          if total <= RING_MAX_M:
            stack.append((nxt, path + (nxt,), total))
    if found:
      for member in found:
        self._rings[member] = found
    self._rings[ri] = found
    return found

  def roundabout(self, ri: int | None) -> frozenset | None:
    if ri is None:
      return None
    name = (self.roads[ri].name or "").casefold()
    ring = self.ring(ri)
    if ring is None and self.roads[ri].oneway and any(w in name for w in ROUNDABOUT_WORDS):
      ring = frozenset((ri,))
    return ring

  def joined(self, a: int, b: int) -> bool:
    ends = (self.roads[a].points[0], self.roads[a].points[-1])
    return any(b in self.nodes.get(self.node_key(p), ()) for p in ends)

  def match(self, lat, lon, heading, previous):
    p = _xy((lat, lon), self.lat0)
    best = None
    seen = set()
    for ri, k, a, b in self.grid.get((int(p[0] // GRID_M), int(p[1] // GRID_M)), ()):
      if (ri, k) in seen:
        continue
      seen.add((ri, k))
      dx, dy = b[0] - a[0], b[1] - a[1]
      length2 = dx * dx + dy * dy or 1e-9
      t = max(0., min(1., ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length2))
      d = math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)
      if d > MATCH_M:
        continue
      seg_heading = math.degrees(math.atan2(dx, dy)) % 360
      forward = abs(angle_diff(seg_heading, heading))
      backward = abs(angle_diff((seg_heading + 180) % 360, heading))
      if self.roads[ri].oneway:
        backward = 999.
      off = min(forward, backward)
      if off > MATCH_HEADING:
        continue
      cost = d + 0.3 * off
      if previous is not None:
        if ri == previous:
          cost -= STAY_BONUS
        elif self.joined(previous, ri):
          cost -= JOIN_BONUS
      if best is None or cost < best[0]:
        best = (cost, ri, forward <= backward)
    return best


def road_speed(road: Road | None, forward: bool = True) -> float:
  if road is None:
    return DEFAULT_SPEED
  limit = road.speed_limit(forward)
  if limit > 0:
    return limit * 0.9
  return CLASS_SPEED.get(road.cls, DEFAULT_SPEED)


def build_route(points: list, store: TileStore, minutes_to_arrival: float | None = None, roads: list[Road] | None = None) -> dict:
  """OSRM shaped route for a [[lat, lon], ...] line, with maneuvers from the offline tiles (or the roads given, when
  the caller has them already)."""
  if len(points) < 2:
    return {"code": "NoRoute", "routes": []}
  if roads is None:
    roads = roads_along(points, store.roads_near(points))
  samples = resample(points)
  if not roads or len(samples) < 2:
    return single_step(points, minutes_to_arrival)
  matcher = Matcher(roads, points[0][0])

  # 1. every sample on a road
  matched = []
  previous = None
  for lat, lon, heading, _ in samples:
    best = matcher.match(lat, lon, heading, previous)
    if best is None:
      matched.append(None)
    else:
      matched.append((best[1], best[2]))
      previous = best[1]

  # 2. runs of the same road, short ones folded into their neighbor
  runs = []  # [road index or None, forward, first sample, last sample]
  for i, m in enumerate(matched):
    ri, fwd = m if m else (None, True)
    if runs and runs[-1][0] == ri:
      runs[-1][3] = i
    else:
      runs.append([ri, fwd, i, i])
  min_samples = MIN_RUN_M / SAMPLE_M
  changed = True
  while changed and len(runs) > 1:
    changed = False
    for k, run in enumerate(runs):
      if run[0] is not None and (run[3] - run[2] + 1 >= min_samples or matcher.roundabout(run[0]) is not None):
        continue
      if run[0] is None and run[3] - run[2] + 1 >= 10:   # a real stretch off our maps, keep it
        continue
      target = k - 1 if k > 0 else k + 1
      lo, hi = sorted((k, target))
      keep = runs[target]
      runs[lo:hi + 1] = [[keep[0], keep[1], runs[lo][2], runs[hi][3]]]
      changed = True
      break
  merged = []
  for run in runs:
    if merged and merged[-1][0] == run[0]:
      merged[-1][3] = run[3]
    else:
      merged.append(list(run))
  runs = merged

  # 3. steps where the road changes in a way worth saying
  def heading_at(i0, i1):
    i0, i1 = max(i0, 0), min(i1, len(samples) - 1)
    if i1 <= i0:
      return samples[i0][2]
    return bearing(samples[i0][:2], samples[i1][:2])

  span = int(HEADING_SPAN_M / SAMPLE_M)
  steps = [{"start": 0, "road": runs[0][0], "forward": runs[0][1], "type": "depart", "modifier": ""}]
  k = 1
  while k < len(runs):
    run, prev = runs[k], runs[k - 1]
    road = roads[run[0]] if run[0] is not None else None
    prev_road = roads[prev[0]] if prev[0] is not None else None
    start = run[2]
    angle = angle_diff(heading_at(start - span, start), heading_at(start, start + span))
    sure = (prev[3] - prev[2] + 1) >= MIN_SIDE_SAMPLES and (run[3] - run[2] + 1) >= MIN_SIDE_SAMPLES

    ring = matcher.roundabout(run[0])
    if ring is not None:
      # the whole roundabout, possibly several pieces, is one step; the exit is the road after it
      end = k
      while end + 1 < len(runs) and runs[end + 1][0] in ring:
        end += 1
      before = prev[0]
      after = runs[end + 1][0] if end + 1 < len(runs) else None
      exit_number = count_exits(matcher, roads, ring, before, after, samples[runs[k][2]][:2], samples[runs[end][3]][:2])
      if exit_number > MAX_EXIT:
        exit_number = None
      steps.append({"start": start, "road": run[0], "forward": True, "type": "roundabout",
                    "modifier": modifier_for(angle_diff(heading_at(start - span, start), heading_at(runs[end][3], runs[end][3] + span))),
                    "exit": exit_number})
      if end + 1 < len(runs):
        nxt = runs[end + 1]
        steps.append({"start": nxt[2], "road": nxt[0], "forward": nxt[1], "type": "exit roundabout", "modifier": "right"})
      k = end + 2
      continue

    if not sure or road is None or prev_road is None:
      k += 1
      continue

    same_label = bool(road.label) and road.label == prev_road.label
    if abs(angle) < 50 and (same_label or not (road.label or prev_road.label)):
      # the same street going on (split in the data), or nameless bits of road: nothing worth saying
      k += 1
      continue
    kind = None
    if prev_road.cls in FAST and road.cls in (MOTORWAY_LINK, TRUNK_LINK):
      kind = "off ramp"
    elif prev_road.cls in LINKS and road.cls in FAST:
      kind = "merge"
    elif prev_road.cls not in FAST and prev_road.cls not in LINKS and road.cls in (MOTORWAY_LINK, TRUNK_LINK):
      kind = "on ramp"
    elif prev_road.cls in FAST and road.cls in FAST:
      kind = "fork" if fast_split(matcher, roads, samples[start][:2], run[0], prev[0]) else None
    elif abs(angle) >= 20:
      kind = "turn"
    elif not same_label and (road.cls in LINKS) != (prev_road.cls in LINKS):
      kind = "continue"
    if kind:
      modifier = modifier_for(angle)
      if kind in ("off ramp", "on ramp", "fork", "merge") and modifier == "straight":
        modifier = "slight right" if angle >= 0 else "slight left"
      steps.append({"start": start, "road": run[0], "forward": run[1], "type": kind, "modifier": modifier})
    k += 1

  result = assemble(points, samples, steps, roads, minutes_to_arrival)
  result["matched"] = round(sum(m is not None for m in matched) / len(matched), 3)
  return result


def fast_split(matcher: Matcher, roads: list[Road], at, new: int, old: int) -> bool:
  """True when another motorway or trunk carries on from where the route changes road: a real fork."""
  for p in (roads[new].points[0], roads[new].points[-1]):
    if meters(p, at) > 60:
      continue
    others = [ri for ri in matcher.nodes.get(matcher.node_key(p), ()) if ri not in (new, old)]
    # another motorway leaving here (not a ramp, not one joining) means the road really splits
    if any(roads[ri].cls in FAST and not (roads[ri].oneway and roads[ri].points[-1] == p) for ri in others):
      return True
  return False


def ring_points(matcher: Matcher, roads: list[Road], ring: frozenset) -> list:
  """The roundabout as one loop of points in driving order (its pieces joined end to start)."""
  key = matcher.node_key
  by_start = {key(roads[ri].points[0]): ri for ri in ring}
  first = next(iter(ring))
  points, ri = list(roads[first].points), first
  for _ in range(len(ring) - 1):
    ri = by_start.get(key(roads[ri].points[-1]))
    if ri is None or ri == first:
      break
    points.extend(roads[ri].points[1:])
  if len(points) > 1 and key(points[-1]) == key(points[0]):
    points.pop()
  return points


def count_exits(matcher: Matcher, roads: list[Road], ring: frozenset, before: int | None, after: int | None, entry_at, leave_at) -> int:
  """Which exit the route takes: go round from the junction the route comes in at (where the road before joins)
  to the one it leaves at (where the road after starts) and count the roads going out in between."""
  key = matcher.node_key
  loop = ring_points(matcher, roads, ring)
  junctions = [i for i, p in enumerate(loop) if any(ri not in ring for ri in matcher.nodes.get(key(p), ()))]
  if len(junctions) < 2:
    return 1

  def find(road, near):
    hits = [i for i in junctions if road is not None and road in matcher.nodes.get(key(loop[i]), ())]
    pool = hits or junctions
    return min(pool, key=lambda i: meters(loop[i], near))

  entry, leave = find(before, entry_at), find(after, leave_at)
  exits = 0
  i = entry
  for _ in range(len(loop)):
    i = (i + 1) % len(loop)
    if i == leave or i == entry:
      break
    if i not in junctions:
      continue
    for ri in matcher.nodes.get(key(loop[i]), ()):
      if ri in ring:
        continue
      road = roads[ri]
      if road.oneway and key(road.points[-1]) == key(loop[i]):   # only comes in
        continue
      exits += 1
      break
  return exits + 1


def single_step(points: list, minutes_to_arrival: float | None) -> dict:
  distance = sum(meters(points[i - 1], points[i]) for i in range(1, len(points)))
  duration = minutes_to_arrival * 60 if minutes_to_arrival else distance / DEFAULT_SPEED
  points = simplify(points, GEOMETRY_TOLERANCE)
  return {"matched": 0., **wrap([
    step_dict(points, "depart", "", None, distance, duration),
    step_dict([points[-1], points[-1]], "arrive", "", None, 0., 0.),
  ], distance, duration)}


def step_dict(points, kind, modifier, road: Road | None, distance, duration, exit_number=None, forward=True) -> dict:
  maneuver = {"type": kind, "location": [points[0][1], points[0][0]]}
  if modifier:
    maneuver["modifier"] = modifier
  if exit_number:
    maneuver["exit"] = exit_number
  return {
    "geometry": {"type": "LineString", "coordinates": [[p[1], p[0]] for p in points]},
    "distance": round(distance, 1),
    "duration": round(duration, 1),
    "name": road.name if road else "",
    "ref": road.ref if road else "",
    "maneuver": maneuver,
    "speed_limit": round(road.speed_limit(forward), 2) if road else 0.,
    "road_class": road.cls if road else 0,
  }


def assemble(points, samples, steps, roads, minutes_to_arrival) -> dict:
  out = []
  total_d = total_t = 0.
  for n, step in enumerate(steps):
    # a step runs from its own start (a spot on the segment points[j] -> points[j + 1]) to the next step's start
    s0 = samples[step["start"]]
    geometry = [(s0[0], s0[1])]
    if n + 1 < len(steps):
      s1 = samples[steps[n + 1]["start"]]
      geometry += [tuple(p) for p in points[s0[3] + 1:s1[3] + 1]] + [(s1[0], s1[1])]
    else:
      geometry += [tuple(p) for p in points[s0[3] + 1:]]
    if len(geometry) < 2:
      geometry = geometry * 2
    geometry = simplify(geometry, GEOMETRY_TOLERANCE)
    distance = sum(meters(geometry[i - 1], geometry[i]) for i in range(1, len(geometry)))
    road = roads[step["road"]] if step["road"] is not None else None
    duration = distance / road_speed(road, step.get("forward", True))
    out.append(step_dict(geometry, step["type"], step["modifier"], road, distance, duration, step.get("exit"), step.get("forward", True)))
    total_d += distance
    total_t += duration
  out.append(step_dict([points[-1], points[-1]], "arrive", "", None, 0., 0.))
  if minutes_to_arrival and total_t > 0:  # the car knows the traffic, spread its time over the steps
    scale = minutes_to_arrival * 60 / total_t
    for s in out:
      s["duration"] = round(s["duration"] * scale, 1)
    total_t = minutes_to_arrival * 60
  return wrap(out, total_d, total_t)


def wrap(steps, distance, duration) -> dict:
  return {"code": "Ok", "routes": [{"distance": round(distance, 1), "duration": round(duration, 1), "legs": [{"steps": steps}]}]}
