"""
Point to point navigation, in place of comma connect's: pick a destination and follow the route navd makes.

Setting and clearing the destination is what athena's setNavDestination / clearNavDestination do, so navd
can't tell the two apart. Places (home, work, favorites, recents) are kept on the device.
"""
import asyncio
import json
import logging
import math
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from aiohttp import web

from openpilot.cereal import messaging
from openpilot.selfdrive.navigation.helpers import latest_position

from .base import PitStopBase
from .constants import PITSTOP_DATA_DIR

logger = logging.getLogger("pitstop")

PLACES_FILE = "nav_places.json"
MAX_RECENTS = 10
MAX_FAVORITES = 50
ROUTE_POINTS = 400
ROUTING_CHOICES = ("auto", "mapbox", "comma", "osm", "offline")  # NavRouting, as navd reads it
ONLINE_MAP_CHOICES = ("outside", "always", "never")  # online map pictures on the Navigate page
FRESH_SECONDS = 3.
MAPBOX_URL = "https://api.mapbox.com"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "openpilot-pitstop/1.0"
SEARCH_INTERVAL = 1.1  # Nominatim allows one request a second

COORDS_RE = re.compile(r"(-?\d{1,2}(?:\.\d+)?)\s*[,; ]\s*(-?\d{1,3}(?:\.\d+)?)")
LINK_PATTERNS = (
  re.compile(r"@(-?\d+\.\d+),(-?\d+\.\d+)"),                     # google maps .../@47.37,8.54,15z
  re.compile(r"[?&](?:q|query|ll|daddr|destination)=(-?\d+\.\d+)(?:,|%2C)(-?\d+\.\d+)"),
  re.compile(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)"),                 # google maps place data
  re.compile(r"geo:(-?\d+\.\d+),(-?\d+\.\d+)"),
)


def valid_coordinates(latitude, longitude) -> bool:
  return (isinstance(latitude, (int, float)) and isinstance(longitude, (int, float)) and
          math.isfinite(latitude) and math.isfinite(longitude) and -90 <= latitude <= 90 and -180 <= longitude <= 180)


def parse_coordinates(text: str) -> tuple[float, float] | None:
  """A typed "lat, lon" or a coordinate from a pasted map link."""
  text = text.strip()
  for pattern in LINK_PATTERNS:
    if m := pattern.search(text):
      lat, lon = float(m.group(1)), float(m.group(2))
      return (lat, lon) if valid_coordinates(lat, lon) else None
  if m := COORDS_RE.fullmatch(text):
    lat, lon = float(m.group(1)), float(m.group(2))
    return (lat, lon) if valid_coordinates(lat, lon) else None
  return None


def same_place(a: dict | None, b: dict | None) -> bool:
  return bool(a and b) and abs(a["latitude"] - b["latitude"]) < 1e-5 and abs(a["longitude"] - b["longitude"]) < 1e-5


def clean_place(body) -> dict:
  if not isinstance(body, dict):
    raise web.HTTPBadRequest(text="Expected a JSON object")
  try:
    latitude, longitude = float(body.get("latitude")), float(body.get("longitude"))
  except (TypeError, ValueError):
    raise web.HTTPBadRequest(text="latitude and longitude are required") from None
  if not valid_coordinates(latitude, longitude):
    raise web.HTTPBadRequest(text="Invalid destination coordinates")
  name = str(body.get("name") or "").strip()[:120] or f"{latitude:.5f}, {longitude:.5f}"
  return {"name": name, "address": str(body.get("address") or "").strip()[:200], "latitude": latitude, "longitude": longitude}


def downsample(points: list, n: int) -> list:
  if len(points) <= n:
    return points
  step = (len(points) - 1) / (n - 1)
  return [points[round(i * step)] for i in range(n)]


class NavigationMixin(PitStopBase):
  _nav_position: dict | None = None
  _nav_instruction = None
  _nav_route: list = []
  _nav_lock = threading.Lock()
  _nav_last_search = 0.

  # ---- live state ----

  def _nav_loop(self):
    logger.info("[LOOP] navigation monitor started")
    try:
      sm = messaging.SubMaster(['navInstruction', 'navRoute', 'gpsLocation', 'gpsLocationExternal', 'carStateSP'])
      while self._running:
        sm.update(0)
        now = time.monotonic()
        if sm.updated['navRoute']:
          coords = [[round(c.latitude, 6), round(c.longitude, 6)] for c in sm['navRoute'].coordinates]
          self._nav_route = downsample(coords, ROUTE_POINTS)
        if now - sm.recv_time['navRoute'] > 3 * FRESH_SECONDS + 10:  # navd resends every 10s while it runs
          self._nav_route = []

        position = latest_position(sm)
        self._nav_position = None if position is None else {
          "latitude": position.latitude, "longitude": position.longitude, "bearing": position.bearing,
          "source": "car" if position.source == "carStateSP" else "device",
        }

        fresh = sm.valid['navInstruction'] and now - sm.recv_time['navInstruction'] < FRESH_SECONDS
        self._nav_instruction = sm['navInstruction'].to_dict() if fresh else None
        time.sleep(1.)
    except Exception:
      logger.exception("navigation monitor failed")

  def _nav_speed_limit(self) -> float | None:
    """The speed limit openpilot uses now (m/s), for the trip card."""
    limit = (getattr(self, "_speed_data", None) or {}).get("limit") or {}
    value = limit.get("speedLimit")
    return value if limit.get("valid") and value else None

  def _nav_places_path(self) -> str:
    return os.path.join(PITSTOP_DATA_DIR, PLACES_FILE)

  def _nav_load_places(self) -> dict:
    places = {"home": None, "work": None, "favorites": [], "recents": [], "destination": None}
    try:
      with open(self._nav_places_path()) as f:
        places.update(json.load(f))
    except (OSError, ValueError):
      pass
    return places

  def _nav_save_places(self, places: dict) -> None:
    path = self._nav_places_path()
    with open(path + ".tmp", "w") as f:
      json.dump(places, f)
    os.replace(path + ".tmp", path)

  def _nav_mask_token(self) -> str:
    token = self.params.get("NavMapboxToken") or ""
    return f"{token[:7]}…{token[-4:]}" if len(token) > 12 else ""

  def _nav_routing(self, choice: str | None = None) -> str:
    """Who navd routes with, the way it decides (navd.RouteEngine.routing)."""
    choice = choice or self._nav_routing_choice()
    if choice in ("osm", "offline"):
      return choice
    if choice in ("auto", "mapbox") and self.params.get("NavMapboxToken"):
      return "mapbox"
    return "comma" if (self.params.get("PrimeType") or 0) > 0 else "osm"

  def _nav_routing_choice(self) -> str:
    choice = self.params.get("NavRouting") or "auto"
    return choice if choice in ROUTING_CHOICES else "auto"

  async def handle_nav_routing(self, request):
    try:
      body = await request.json()
    except Exception:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    online_map = body.get("online_map")
    if online_map is not None:
      if online_map not in ONLINE_MAP_CHOICES:
        raise web.HTTPBadRequest(text=f"online_map must be one of {', '.join(ONLINE_MAP_CHOICES)}")
      with self._nav_lock:
        places = self._nav_load_places()
        places["online_map"] = online_map
        self._nav_save_places(places)
    choice = body.get("routing")
    if choice is not None:
      if choice not in ROUTING_CHOICES:
        raise web.HTTPBadRequest(text=f"routing must be one of {', '.join(ROUTING_CHOICES)}")
      self.params.put("NavRouting", choice)
      logger.info(f"[NAV] routing set to {choice}")
    elif online_map is None:
      raise web.HTTPBadRequest(text="nothing to change: give routing or online_map")
    return web.json_response({"success": 1, "routing_choice": self._nav_routing_choice(), "routing": self._nav_routing(),
                              "online_map": self._nav_online_map()})

  def _nav_online_map(self) -> str:
    mode = self._nav_load_places().get("online_map")
    return mode if mode in ONLINE_MAP_CHOICES else "outside"

  async def handle_nav_status(self, request):
    destination = self._nav_current_destination()
    places = self._nav_load_places()
    return web.json_response({
      "enabled": self.params.get_bool("NavigationEnabled"),
      "onroad": not self.params.get_bool("IsOffroad"),
      "metric": self.params.get_bool("IsMetric"),
      "routing": self._nav_routing(),
      "routing_choice": self._nav_routing_choice(),
      "online_map": places.get("online_map") if places.get("online_map") in ONLINE_MAP_CHOICES else "outside",
      "prime": (self.params.get("PrimeType") or 0) > 0,
      "mapbox_token_set": bool(self.params.get("NavMapboxToken")),
      "mapbox_token_masked": self._nav_mask_token(),
      "destination": destination,
      "position": self._nav_position,
      "instruction": self._nav_instruction,
      "route": self._nav_route,
      "route_from_car": (getattr(self, "_tesla_route", None) or {}).get("state") in ("used", "line") and bool(destination)
                        and (destination or {}).get("source") == "tesla",
      "speed_limit": self._nav_speed_limit(),
      "offline_route": getattr(self, "_offline_route", None),
      "places": {k: places[k] for k in ("home", "work", "favorites", "recents")},
    })

  # ---- destination, as athena sets it ----

  def _nav_apply_destination(self, place: dict, source: str = "pitstop") -> dict:
    """Navigate to place, the way athena does, and remember its name and who set it (pitstop or tesla)."""
    place = {**place, "source": source}
    if source != "tesla":
      self.params.remove("NavRouteOverride")  # the car's route is for the car's destination only
    self.params.put("NavDestination", {"latitude": place["latitude"], "longitude": place["longitude"]})
    with self._nav_lock:
      places = self._nav_load_places()
      places["destination"] = place
      saved = {k: v for k, v in place.items() if k != "source"}
      places["recents"] = [saved] + [p for p in places["recents"] if not same_place(p, saved)][:MAX_RECENTS - 1]
      self._nav_save_places(places)
    logger.info(f"[NAV] destination set by {source}: {place['name']} ({place['latitude']:.5f}, {place['longitude']:.5f})")
    return place

  def _nav_current_destination(self) -> dict | None:
    """The destination navd follows, with its name and source when we know them."""
    destination = self.params.get("NavDestination")
    if not destination:
      return None
    named = self._nav_load_places().get("destination")
    return named if same_place(named, destination) else {**clean_place(destination), "source": "other"}

  def _nav_clear_destination(self, reason: str = "") -> None:
    self.params.remove("NavDestination")
    self.params.remove("NavRouteOverride")
    logger.info("[NAV] destination cleared" + (f" ({reason})" if reason else ""))

  async def handle_nav_set_destination(self, request):
    try:
      body = await request.json()
    except json.JSONDecodeError:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    place = self._nav_apply_destination(clean_place(body), source="pitstop")
    if body.get("send_to_car") is not False and hasattr(self, "tesla_send_after_destination"):
      self.tesla_send_after_destination(place, "pitstop")
    return web.json_response({"success": 1, "destination": place})

  async def handle_nav_clear_destination(self, request):
    self._nav_clear_destination()
    return web.json_response({"success": 1})

  # ---- places ----

  async def handle_nav_place(self, request):
    slot = request.match_info["slot"]
    if slot not in ("home", "work"):
      raise web.HTTPNotFound(text="Unknown place")
    place = None if request.method == "DELETE" else clean_place(await request.json())
    with self._nav_lock:
      places = self._nav_load_places()
      places[slot] = place
      self._nav_save_places(places)
    return web.json_response({"success": 1, slot: place})

  async def handle_nav_favorites(self, request):
    with self._nav_lock:
      places = self._nav_load_places()
      if request.method == "POST":
        place = clean_place(await request.json())
        if not any(same_place(p, place) for p in places["favorites"]):
          places["favorites"] = (places["favorites"] + [place])[-MAX_FAVORITES:]
      else:
        try:
          target = {"latitude": float(request.query["latitude"]), "longitude": float(request.query["longitude"])}
        except (KeyError, ValueError):
          raise web.HTTPBadRequest(text="latitude and longitude are required") from None
        places["favorites"] = [p for p in places["favorites"] if not same_place(p, target)]
      self._nav_save_places(places)
    return web.json_response({"success": 1, "favorites": places["favorites"]})

  async def handle_nav_clear_recents(self, request):
    with self._nav_lock:
      places = self._nav_load_places()
      places["recents"] = []
      self._nav_save_places(places)
    return web.json_response({"success": 1})

  def _nav_test_token(self, token: str) -> dict:
    """A real directions request, the one navd makes, near the car when its position is known."""
    pos = self._nav_position or {"latitude": 47.3769, "longitude": 8.5417}
    lat, lon = pos["latitude"], pos["longitude"]
    url = (f"{MAPBOX_URL}/directions/v5/mapbox/driving-traffic/{lon:.5f},{lat:.5f};{lon + 0.01:.5f},{lat + 0.01:.5f}?"
           + urllib.parse.urlencode({"access_token": token, "geometries": "geojson", "steps": "true", "banner_instructions": "true"}))
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
      with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode())
      routes = data.get("routes") or []
      if not routes:
        return {"ok": False, "message": f"Mapbox answered without a route ({data.get('code', 'unknown')})"}
      steps = len(routes[0]["legs"][0]["steps"])
      return {"ok": True, "message": f"Token works: test route of {routes[0]['distance'] / 1000:.1f} km with {steps} steps"}
    except urllib.error.HTTPError as e:
      reason = {401: "the token is invalid or was revoked",
                403: "the token isn't allowed this request (URL restriction or missing scope)",
                429: "rate limited, try again in a minute"}.get(e.code, e.reason)
      return {"ok": False, "status": e.code, "message": f"Mapbox refused: {reason}"}
    except Exception as e:
      return {"ok": False, "message": f"Could not reach Mapbox, the device may be offline ({e.__class__.__name__})"}

  async def handle_nav_token_test(self, request):
    try:
      body = await request.json()
    except Exception:
      body = {}
    token = str(body.get("token") or "").strip() or self.params.get("NavMapboxToken") or ""
    if not token:
      raise web.HTTPBadRequest(text="No token entered or saved")
    result = await asyncio.get_running_loop().run_in_executor(None, self._nav_test_token, token)
    logger.info(f"[NAV] mapbox token test: {result['message']}")
    return web.json_response(result)

  async def handle_nav_token(self, request):
    body = await request.json()
    token = str(body.get("token") or "").strip()
    if token:
      if not token.startswith(("pk.", "sk.")):
        raise web.HTTPBadRequest(text="A Mapbox token starts with pk. or sk.")
      result = await asyncio.get_running_loop().run_in_executor(None, self._nav_test_token, token)
      if not result["ok"] and not body.get("force"):
        return web.json_response({"success": 0, **result}, status=422)
      self.params.put("NavMapboxToken", token)
    else:
      self.params.remove("NavMapboxToken")
    return web.json_response({"success": 1, "routing": self._nav_routing()})

  # ---- search ----

  def _nav_search_remote(self, query: str, near: dict | None) -> list[dict]:
    params = {"q": query, "format": "jsonv2", "limit": "8", "addressdetails": "0"}
    if near:  # prefer results around the car, without excluding the rest
      lat, lon = near["latitude"], near["longitude"]
      params["viewbox"] = f"{lon - 1:.4f},{lat + 1:.4f},{lon + 1:.4f},{lat - 1:.4f}"
    wait = self._nav_last_search + SEARCH_INTERVAL - time.monotonic()
    if wait > 0:
      time.sleep(wait)
    NavigationMixin._nav_last_search = time.monotonic()
    req = urllib.request.Request(f"{NOMINATIM_URL}?{urllib.parse.urlencode(params)}",
                                 headers={"User-Agent": USER_AGENT, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=10) as resp:
      results = json.loads(resp.read().decode())
    out = []
    for r in results:
      display = r.get("display_name", "")
      name = r.get("name") or display.split(",")[0]
      address = display[len(name):].lstrip(", ") if display.startswith(name) else display
      out.append({"name": name, "address": address, "latitude": float(r["lat"]), "longitude": float(r["lon"]),
                  "type": r.get("type", "")})
    return out

  async def handle_nav_search(self, request):
    """Offline first: street names from the downloaded maps. online=1 asks OpenStreetMap's Nominatim."""
    query = (request.query.get("q") or "").strip()
    if not query:
      raise web.HTTPBadRequest(text="Missing q")
    if coords := parse_coordinates(query):
      lat, lon = coords
      return web.json_response({"source": "coordinates", "results": [{
        "name": f"{lat:.5f}, {lon:.5f}", "address": "Coordinates", "latitude": lat, "longitude": lon, "type": "coordinates"}]})
    if request.query.get("online") != "1" and getattr(self, "_tiles", None) is not None:
      return web.json_response(await self.map_search_offline(query[:200]))
    try:
      results = await asyncio.get_running_loop().run_in_executor(None, self._nav_search_remote, query[:200], self._nav_position)
    except Exception as e:
      logger.warning(f"[NAV] search failed: {e}")
      return web.json_response({"error": "Online search is unavailable, the device may be offline"}, status=503)
    return web.json_response({"source": "online", "results": results})
