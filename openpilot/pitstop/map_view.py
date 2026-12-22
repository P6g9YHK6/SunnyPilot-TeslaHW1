"""
PitStop's map, drawn from the offline road tiles on the device (mapd_tiles.py), and the offline street search.

The browser asks which squares are downloaded (/api/map/coverage), then fetches the roads of the squares it shows
(/api/map/roads), at one of three levels of detail. The answers are gzipped and cached by the browser: the URL
carries the tile's version, so a new download is fetched again.
"""
import asyncio
import gzip
import json
import logging
import time

from aiohttp import web

from .base import PitStopBase
from .mapd_tiles import TileStore, parse_tile_id, tile_id, tile_key

logger = logging.getLogger("pitstop")

SEARCH_SECONDS = 4.   # offline search stops decoding new tiles after this, the closest are done first
MAX_ZOOM_LEVEL = 2


def level_for_zoom(zoom: int) -> int:
  return 0 if zoom <= 10 else 1 if zoom <= 13 else 2


class MapMixin(PitStopBase):
  _tiles: TileStore
  _map_cache: dict

  def map_setup(self, store: TileStore | None = None) -> None:
    self._tiles = store or TileStore()
    self._map_cache = {}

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

  def _map_roads_body(self, key, level: int, version: str) -> bytes:
    cache_key = (key, level, version)
    body = self._map_cache.get(cache_key)
    if body is None:
      roads = self._tiles.map_roads(key, level)
      body = gzip.compress(json.dumps({"tile": tile_id(key), "level": level, "roads": roads},
                                      separators=(",", ":")).encode(), compresslevel=5)
      self._map_cache[cache_key] = body
      while len(self._map_cache) > 48:
        self._map_cache.pop(next(iter(self._map_cache)))
    return body

  async def handle_map_roads(self, request):
    try:
      key = parse_tile_id(request.query["tile"])
      level = min(max(int(request.query.get("level", 2)), 0), MAX_ZOOM_LEVEL)
    except (KeyError, ValueError):
      raise web.HTTPBadRequest(text="tile=<lat>_<lon> and level=0..2 are required") from None
    version = self._tiles.version(key)
    if not version:
      raise web.HTTPNotFound(text="That map square is not downloaded")
    body = await asyncio.get_running_loop().run_in_executor(None, self._map_roads_body, key, level, version)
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
