"""
PitStop's map, drawn from the offline road tiles on the device (mapd_tiles.py), and the offline street search.

The browser asks which squares are downloaded (/api/map/coverage), then fetches the roads of the squares it shows
(/api/map/roads), at one of three levels of detail. The answers are gzipped and cached by the browser: the URL
carries the tile's version, so a new download is fetched again.
"""
import asyncio
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor

from aiohttp import web

from .base import PitStopBase
from .constants import PITSTOP_DATA_DIR
from .mapd_tiles import TileStore, keep_square, parse_tile_id, square_body, tile_id, tile_key
from .offline_router import GRAPH_FORMAT, GraphStore, on_line
from .route_worker import run_job

logger = logging.getLogger("pitstop")

SEARCH_SECONDS = 4.   # offline search stops decoding new tiles after this, the closest are done first
MAX_ZOOM_LEVEL = 2
# a square takes about 1.5 s to build on the comma: built ones are kept on disk, and the two coarse levels are built
# ahead while parked, so a zoomed out map does not wait for dozens of them
MAP_CACHE_DIR = os.path.join(PITSTOP_DATA_DIR, "map_cache")
PREBUILD_LEVELS = (0, 1)
PREBUILD_PAUSE = 0.2  # seconds between batches
PREBUILD_BATCH = 20   # squares per worker
PREBUILD_TIMEOUT = 600.
ROUTE_SECONDS = 25.   # an offline route search gives up after this
ROUTE_TIMEOUT = 40.   # and its worker, with the turns, after this: navd waits 45 s before it routes online
ROUTE_COVERS_M = 50.  # a request made this close to the route just found is answered by it


def level_for_zoom(zoom: int) -> int:
  return 0 if zoom <= 10 else 1 if zoom <= 13 else 2


class MapMixin(PitStopBase):
  _tiles: TileStore
  _map_cache: dict

  def map_setup(self, store: TileStore | None = None, cache_dir: str | None = MAP_CACHE_DIR) -> None:
    self._tiles = store or TileStore()
    self._map_cache = {}
    self._map_cache_dir = cache_dir
    # one square at a time: in parallel they only slow each other down, and the first asked come first
    self._map_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="map")
    self._graphs = GraphStore(self._tiles, cache_dir)
    self._route_request_time = None
    self._offline_route: dict | None = None

  def _osm_country_at(self, lat: float, lon: float) -> dict | None:
    """The smallest country box around a position, from the list the Maps page caches."""
    load = getattr(self, "_osm_load_cached", None)
    countries = load("countries") if load else None
    best = None
    for code, info in (countries or {}).items():
      box = info.get("bounding_box") or {}
      try:
        if box["min_lat"] <= lat <= box["max_lat"] and box["min_lon"] <= lon <= box["max_lon"]:
          area = (box["max_lat"] - box["min_lat"]) * (box["max_lon"] - box["min_lon"])
          if best is None or area < best[0]:
            best = (area, {"code": code, "name": info.get("full_name") or code})
      except (KeyError, TypeError):
        continue
    return best[1] if best else None

  async def handle_map_coverage(self, request):
    loop = asyncio.get_running_loop()
    coverage = await loop.run_in_executor(None, self._tiles.coverage)
    tiles = {tile_id(k): self._tiles.version(k) for k in coverage}
    answer: dict = {"tile_deg": 0.25, "tiles": tiles}
    try:
      lat, lon = float(request.query["lat"]), float(request.query["lon"])
    except (KeyError, ValueError):
      return web.json_response(answer)
    covered = tile_key(lat, lon) in coverage
    answer["covered"] = covered
    if not covered:
      answer["country"] = self._osm_country_at(lat, lon)
    return web.json_response(answer)

  def _map_cache_path(self, key, level: int, version: str) -> str | None:
    if not self._map_cache_dir:
      return None
    return os.path.join(self._map_cache_dir, f"{tile_id(key)}_{level}_{version}.json.gz")

  def _map_roads_body(self, key, level: int, version: str) -> bytes:
    cache_key = (key, level, version)
    body = self._map_cache.get(cache_key)
    if body is not None:
      return body
    path = self._map_cache_path(key, level, version)
    try:
      if path:
        with open(path, "rb") as f:
          body = f.read()
    except OSError:
      body = None
    if body is None:
      body = square_body(self._tiles, key, level)
      if path:
        keep_square(path, body)
    self._map_cache[cache_key] = body
    while len(self._map_cache) > 48:
      self._map_cache.pop(next(iter(self._map_cache)))
    return body

  def map_prebuild_step(self) -> bool:
    """Build the next missing squares and drop files of squares that changed. False when there is nothing left to do."""
    if not self._map_cache_dir:
      return False
    wanted = {}
    for key in self._tiles.coverage():
      version = self._tiles.version(key)
      if version:
        for level in PREBUILD_LEVELS:
          wanted[os.path.basename(self._map_cache_path(key, level, version) or "")] = (key, level, version)
    try:
      have = set(os.listdir(self._map_cache_dir))
    except OSError:
      have = set()
    for name in have:
      # a square downloaded again has a new version: its old files go (the detailed level too)
      # and what a stopped worker left half written
      if name.endswith((".tmp", ".tmp.npz")) or (name.endswith(".npz") and f"_g{GRAPH_FORMAT}_" not in name):
        try:
          os.remove(os.path.join(self._map_cache_dir, name))
        except OSError:
          pass
        continue
      if name.endswith((".json.gz", ".npz")) and name not in wanted:
        parts = name.removesuffix(".json.gz").removesuffix(".npz").split("_")
        if len(parts) == 4 and self._tiles.version(parse_tile_id(f"{parts[0]}_{parts[1]}")) != parts[3]:
          try:
            os.remove(os.path.join(self._map_cache_dir, name))
          except OSError:
            pass
    squares = [(key, level, os.path.join(self._map_cache_dir, name))
               for name, (key, level, _) in sorted(wanted.items(), key=lambda kv: (kv[1][1], kv[0])) if name not in have]
    # then the road networks the offline router reads
    graphs = [key for key in sorted(self._tiles.coverage()) if not self._graphs.have(key)]
    squares = squares[:PREBUILD_BATCH]
    graphs = graphs[:PREBUILD_BATCH - len(squares)]
    if not squares and not graphs:
      return False
    answer = run_job("prebuild", {"root": self._tiles.root, "cache_dir": self._map_cache_dir, "squares": squares, "graphs": graphs},
                     PREBUILD_TIMEOUT, keep_going=lambda: self.params.get_bool("IsOffroad"))
    return bool(answer and answer["built"])  # nothing built: something is wrong, try again later

  def map_route_step(self) -> bool:
    """Answer navd's request for a route on the offline maps (NavRouteRequest kind offline), once per request."""
    request = self.params.get("NavRouteRequest")
    if not isinstance(request, dict) or request.get("kind") != "offline" or request.get("time") == self._route_request_time:
      return False
    self._route_request_time = request.get("time")
    try:
      start = (float(request["from"]["latitude"]), float(request["from"]["longitude"]))
      end = (float(request["to"]["latitude"]), float(request["to"]["longitude"]))
    except (KeyError, TypeError, ValueError):
      return False
    bearing = request["from"].get("bearing")
    t0 = time.monotonic()
    answer = run_job("route", {"root": self._tiles.root, "cache_dir": self._map_cache_dir, "start": start, "end": end, "bearing": bearing,
                               "seconds": ROUTE_SECONDS}, ROUTE_TIMEOUT)
    found, result = (answer["found"], answer["result"]) if answer else (None, None)
    took = time.monotonic() - t0
    if not found or not result or not result.get("routes"):
      on_maps = self._tiles.covered(*start) and self._tiles.covered(*end)
      why = "outside the offline maps" if not on_maps else "no road found between them" if answer else "it took too long or failed"
      self._offline_route = {"state": "none", "message": f"No offline route: {why}, using OpenStreetMap online",
                             "at": time.time()}
      logger.info(f"[ROUTE] no offline route ({why}), {took:.1f}s")
      return True
    self.params.put("NavRouteOverride", {"version": int(time.time() * 1000), "source": "offline",
                                         "destination": {"latitude": end[0], "longitude": end[1]}, **result})
    # navd asks again while it waits: don't search a second time for a request this route already answers
    newer = self.params.get("NavRouteRequest")
    if isinstance(newer, dict) and newer.get("kind") == "offline" and newer.get("to") == request["to"]:
      if on_line((newer["from"]["latitude"], newer["from"]["longitude"]), found["points"], ROUTE_COVERS_M):
        self._route_request_time = newer.get("time")
    km = round(found["meters"] / 1000, 1)
    self._offline_route = {"state": "used", "km": km, "minutes": round(found["seconds"] / 60), "at": time.time(),
                           "message": f"Route made on the comma, {km} km"}
    logger.info(f"[ROUTE] offline route {km} km, {found['seconds'] / 60:.0f} min, {found['expansions']} steps, {took:.1f}s")
    return True

  def _map_route_loop(self):
    """Routes on the offline maps, when navd asks for one."""
    while True:
      try:
        self.map_route_step()
      except Exception:
        logger.exception("[ROUTE] offline route failed")
      time.sleep(1.)

  def _map_prebuild_loop(self):
    """While parked, build the coarse map squares ahead."""
    while True:
      try:
        if self.params.get_bool("IsOffroad") and self.map_prebuild_step():
          time.sleep(PREBUILD_PAUSE)
          continue
      except Exception:
        logger.exception("[MAP] prebuild failed")
      time.sleep(60)

  async def handle_map_roads(self, request):
    try:
      key = parse_tile_id(request.query["tile"])
      level = min(max(int(request.query.get("level", 2)), 0), MAX_ZOOM_LEVEL)
    except (KeyError, ValueError):
      raise web.HTTPBadRequest(text="tile=<lat>_<lon> and level=0..2 are required") from None
    version = self._tiles.version(key)
    if not version:
      raise web.HTTPNotFound(text="That map square is not downloaded")
    body = await asyncio.get_running_loop().run_in_executor(self._map_pool, self._map_roads_body, key, level, version)
    return web.Response(body=body, content_type="application/json", headers={
      "Content-Encoding": "gzip",
      "Cache-Control": "public, max-age=604800" if request.query.get("v") == version else "no-cache",
    })

  def _search_origin(self) -> tuple[float, float] | None:
    """Where to search around: the car, else the destination, else home."""
    position = getattr(self, "_nav_position", None)
    if position:
      return position["latitude"], position["longitude"]
    load = getattr(self, "_nav_load_places", None)
    places = load() if load else {}
    for slot in ("destination", "home", "work"):
      place = places.get(slot)
      if place:
        return place["latitude"], place["longitude"]
    recents = places.get("recents") or []
    if recents:
      return recents[0]["latitude"], recents[0]["longitude"]
    coverage = self._tiles.coverage()
    if coverage:
      lat, lon = sorted(coverage)[len(coverage) // 2]
      return lat + 0.125, lon + 0.125
    return None

  async def map_search_offline(self, query: str) -> dict:
    origin = self._search_origin()
    if origin is None:
      return {"results": [], "source": "offline", "note": "No offline maps yet, use Search online or download a map"}
    deadline = time.monotonic() + SEARCH_SECONDS
    results = await asyncio.get_running_loop().run_in_executor(None, lambda: self._tiles.search(query, origin, deadline=deadline))
    for r in results:
      r.setdefault("address", "Street")
      r["type"] = "street"
    note = None
    if not results:
      note = ("No street with that name in the offline maps around you" if self._tiles.coverage()
              else "No offline maps yet, use Search online or download a map")
    return {"results": results, "source": "offline", "note": note}
