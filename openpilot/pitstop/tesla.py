"""
PitStop's Tesla link: sign in, send a destination to the car, follow the car's destination while driving.

Following reads the car's trip every 30 s while driving (60 s on a metered connection), only when the car is
already online, so it never wakes the car. Parked or offroad, nothing is polled.
"""
import asyncio
import itertools
import json
import logging
import os
import secrets
import threading
import time

from aiohttp import web

from .base import PitStopBase
from .mapd_tiles import meters, tile_key
from .route_worker import run_job
from .tile_route import single_step
from .tesla_api import (REGIONS, TeslaClient, TeslaError, TeslaStore, authorize_url, destination_text, parse_callback, pkce_pair,
                        trip_from_drive_state)

logger = logging.getLogger("pitstop")

FOLLOW_INTERVAL = 30.
FOLLOW_INTERVAL_METERED = 60.
FOLLOW_BACKOFF = (60., 120., 300.)
EMPTY_READS_TO_CLEAR = 2
LOGIN_TTL = 900.                # a started sign in stays valid this long
CONFIRM_DELAYS = (5., 10., 15.)  # after a send, read the car at 5, 15 and 30 s
NEAR_DEG = 0.0005               # about 50 m: the car's destination is "the same place" as ours
LINE_CELL_DEG = 0.0005         # about 50 m: the grid two routes are compared on
LINE_STEP_M = 20.              # a route is sampled this often along its line for that grid
LINE_OFF_CELLS = 2             # a new route with more cells than this away from the old one is a new route
ROUTE_END_M = 200.             # the car's route must end this close to its destination (else it is an old one)
MIN_MATCHED = 0.7              # turns are only given when this much of the route is on the offline maps
TURNS_TIMEOUT = 90.  # seconds for the turns of the car's route, its line alone is used after that
ARRIVED_M = 300.               # a stored route ending this close to the car is a finished trip
NAME_M = 300.                  # the street named for a destination taken from the route's end
LAST_ROUTE_FILE = "tesla_last_route.json"  # the last route the car gave, next to tesla.json
NO_ROUTE = ("The car has no route right now. With the car off, Tesla keeps only a route the car already planned: " +
            "set the destination on the car, or switch the car on")


def line_cells(points: list) -> set:
  """The grid cells a route's line goes through, sampled along each segment."""
  cells = set()
  for a, b in itertools.pairwise(points):
    n = max(1, int(meters(a, b) / LINE_STEP_M))
    for i in range(n + 1):
      lat, lon = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n
      cells.add((int(lat // LINE_CELL_DEG), int(lon // LINE_CELL_DEG)))
  return cells


def same_line(old: list | None, new: list) -> bool:
  """The new route runs along the old one to the same end. The car may drop the part already driven, so only the
  new line has to lie on the old one, within a cell or so."""
  if not old or len(old) < 2 or len(new) < 2 or meters(old[-1], new[-1]) > ROUTE_END_M:
    return False
  old_cells = line_cells(old)
  off = sum(1 for (r, c) in line_cells(new)
            if not any((r + dr, c + dc) in old_cells for dr in (-1, 0, 1) for dc in (-1, 0, 1)))
  return off <= LINE_OFF_CELLS


def near(a: dict | None, b: dict | None) -> bool:
  return bool(a and b) and abs(a["latitude"] - b["latitude"]) < NEAR_DEG and abs(a["longitude"] - b["longitude"]) < NEAR_DEG


class TeslaMixin(PitStopBase):
  _tesla_store: TeslaStore
  _tesla: TeslaClient
  _tesla_login: dict | None = None
  _tesla_send: dict | None = None
  _tesla_trip: dict | None = None        # the car's current trip, as last read
  _tesla_trip_at: float = 0.
  _tesla_car_state: str | None = None
  _tesla_error: str | None = None
  _tesla_follow: dict = {}
  _tesla_route: dict | None = None      # what was done with the car's route last time, for the page

  def tesla_setup(self, store: TeslaStore | None = None, client: TeslaClient | None = None) -> None:
    self._tesla_store = store or TeslaStore()
    self._tesla = client or TeslaClient(self._tesla_store)
    self._tesla_follow = {"last_car": None, "empty": 0, "next": 0., "failures": 0, "onroad": False,
                          "route_update": None, "route_at": 0.}
    self._tesla_wake = threading.Event()

  # ---- status ----

  def _tesla_status(self) -> dict:
    data = self._tesla_store.load()
    vehicle = data.get("vehicle")
    return {
      "linked": bool(data.get("refresh_token")),
      "region": data.get("region", "global"),
      "regions": list(REGIONS),
      "vehicle": vehicle,
      "car_state": self._tesla_car_state,
      "auto_follow": bool(data.get("auto_follow", True)),
      "also_send": bool(data.get("also_send", False)),
      "send_supported": bool(vehicle and vehicle.get("send_supported")),
      "token_expires_at": data.get("expires_at") or None,
      "login_pending": bool(self._tesla_login and time.monotonic() - self._tesla_login["at"] < LOGIN_TTL),
      "trip": self._tesla_trip,
      "trip_age": round(time.monotonic() - self._tesla_trip_at) if self._tesla_trip_at else None,
      "send": self._tesla_send,
      "route": self._tesla_route,
      "error": self._tesla_error,
    }

  async def handle_tesla_status(self, request):
    return web.json_response(self._tesla_status())

  # ---- sign in ----

  async def handle_tesla_link(self, request):
    loop = asyncio.get_running_loop()
    if request.method == "DELETE":
      self._tesla_store.clear()
      self._tesla_login = None
      self._tesla_trip = None
      self._tesla_car_state = None
      self._tesla_error = None
      logger.info("[TESLA] signed out")
      return web.json_response({"success": 1, **self._tesla_status()})

    try:
      body = await request.json()
    except Exception:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    action = body.get("action")
    region = body.get("region") if body.get("region") in REGIONS else self._tesla_store.load().get("region", "global")

    try:
      if action == "start":
        verifier, challenge = pkce_pair()
        state = secrets.token_urlsafe(24)
        self._tesla_login = {"verifier": verifier, "state": state, "region": region, "at": time.monotonic()}
        return web.json_response({"success": 1, "url": authorize_url(region, challenge, state)})

      if action == "finish":
        login = self._tesla_login
        if not login or time.monotonic() - login["at"] > LOGIN_TTL:
          raise TeslaError("The sign in expired, press Sign in with Tesla again")
        code, state = parse_callback(str(body.get("url") or ""))
        if state is not None and state != login["state"]:
          raise TeslaError("That address belongs to another sign in, press Sign in with Tesla again")
        await loop.run_in_executor(None, self._tesla.exchange_code, login["region"], code, login["verifier"])
        self._tesla_login = None
      elif action == "token":
        token = str(body.get("refresh_token") or "").strip()
        if len(token) < 20:
          raise TeslaError("That does not look like a refresh token")
        await loop.run_in_executor(None, self._tesla.import_refresh_token, region, token)
      elif action == "select":
        cars = await loop.run_in_executor(None, self._tesla.products)
        chosen = next((c for c in cars if str(c["id"]) == str(body.get("vehicle_id"))), None)
        if not chosen:
          raise TeslaError("That car is not on this Tesla account")
        self._tesla_store.update(vehicle=chosen)
        return web.json_response({"success": 1, **self._tesla_status()})
      elif action == "settings":
        changes = {k: bool(body[k]) for k in ("auto_follow", "also_send") if k in body}
        self._tesla_store.update(**changes)
        self._tesla_wake.set()
        return web.json_response({"success": 1, **self._tesla_status()})
      else:
        raise web.HTTPBadRequest(text="action must be start, finish, token, select or settings")

      # signed in: list the cars, pick the only one
      cars = await loop.run_in_executor(None, self._tesla.products)
      if len(cars) == 1:
        self._tesla_store.update(vehicle=cars[0])
      self._tesla_error = None
      logger.info(f"[TESLA] signed in, {len(cars)} car(s)")
      return web.json_response({"success": 1, "cars": cars, **self._tesla_status()})
    except TeslaError as e:
      logger.warning(f"[TESLA] link {action}: {e}")
      return web.json_response({"success": 0, "error": str(e)}, status=422)

  async def handle_tesla_cars(self, request):
    try:
      cars = await asyncio.get_running_loop().run_in_executor(None, self._tesla.products)
    except TeslaError as e:
      return web.json_response({"error": str(e)}, status=422)
    return web.json_response({"cars": cars})

  # ---- send ----

  def _tesla_vehicle(self) -> dict:
    vehicle = self._tesla_store.load().get("vehicle")
    if not self._tesla.linked():
      raise TeslaError("Not linked to a Tesla account")
    if not vehicle:
      raise TeslaError("Choose a car first")
    return vehicle

  def _tesla_send_job(self, place: dict, wake: bool) -> None:
    def stage(name, message, **extra):
      self._tesla_send = {"stage": name, "message": message, "place": place, "at": time.time(), **extra}

    try:
      vehicle = self._tesla_vehicle()
      vid = vehicle["id"]
      state = self._tesla.car_state(vid)
      self._tesla_car_state = state
      if state != "online":
        if not wake:
          stage("asleep", "The car is asleep")
          return
        stage("waking", "Waking the car")
        self._tesla.wake(vid, on_wait=lambda left: stage("waking", "Waking the car", seconds_left=round(left)))
        self._tesla_car_state = "online"
      stage("sending", "Sending to the car")
      self._tesla.navigation_request(vid, destination_text(place))
      stage("sent", "Sent, waiting for the car to show it")
      for delay in CONFIRM_DELAYS:
        time.sleep(delay)
        trip = trip_from_drive_state(self._tesla.drive_state(vid))
        self._tesla_set_trip(trip)
        if near(trip, place):
          stage("confirmed", "On the car screen")
          return
      stage("sent", "Sent; the car shows it once it is switched on")
    except TeslaError as e:
      logger.warning(f"[TESLA] send failed: {e}")
      stage("error", str(e))
    except Exception as e:
      logger.exception("[TESLA] send failed")
      stage("error", f"{type(e).__name__}: {e}")

  async def handle_tesla_destination(self, request):
    from .navigation import clean_place
    try:
      body = await request.json()
    except Exception:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    place = clean_place(body)
    try:
      vehicle = self._tesla_vehicle()
    except TeslaError as e:
      return web.json_response({"success": 0, "error": str(e)}, status=422)
    if not vehicle.get("send_supported"):
      return web.json_response({"success": 0, "error": "This car needs Tesla's signed commands, which PitStop can't send yet"},
                               status=422)
    if self._tesla_send and self._tesla_send["stage"] in ("waking", "sending"):
      return web.json_response({"success": 0, "error": "Already sending a destination"}, status=409)
    self._tesla_send = {"stage": "starting", "message": "Starting", "place": place, "at": time.time()}
    threading.Thread(target=self._tesla_send_job, args=(place, body.get("wake", True) is not False), daemon=True).start()
    return web.json_response({"success": 1, "send": self._tesla_send})

  def tesla_send_after_destination(self, place: dict, source: str) -> None:
    """navigation.py calls this when a destination is set; "also send to car" forwards PitStop's own picks."""
    try:
      data = self._tesla_store.load()
      vehicle = data.get("vehicle")
    except Exception:
      return
    if source != "pitstop" or not data.get("also_send") or not data.get("refresh_token") or not (vehicle and vehicle.get("send_supported")):
      return
    if self._tesla_send and self._tesla_send["stage"] in ("waking", "sending"):
      return
    self._tesla_send = {"stage": "starting", "message": "Starting", "place": place, "at": time.time()}
    threading.Thread(target=self._tesla_send_job, args=(place, True), daemon=True).start()

  # ---- receive ----

  def _tesla_set_trip(self, trip: dict | None) -> None:
    self._tesla_trip = trip
    self._tesla_trip_at = time.monotonic()

  def _tesla_adopt(self, trip: dict) -> None:
    place = {"name": trip["name"], "address": "From the car", "latitude": trip["latitude"], "longitude": trip["longitude"]}
    self._nav_apply_destination(place, source="tesla")
    logger.info(f"[TESLA] following the car's destination: {trip['name']}")

  def tesla_follow_step(self, drive_state: dict) -> str:
    """One read of the car's trip. Returns what happened, for logs and tests.
    A new destination on the car wins; one set in PitStop afterwards stays until the car's changes again."""
    follow = self._tesla_follow
    trip = trip_from_drive_state(drive_state)
    self._tesla_set_trip(trip)
    if trip:
      follow["empty"] = 0
      if near(trip, follow["last_car"]):
        return "same"
      follow["last_car"] = {"latitude": trip["latitude"], "longitude": trip["longitude"]}
      self._tesla_adopt(trip)
      return "adopted"
    follow["empty"] += 1
    if follow["last_car"] is None or follow["empty"] < EMPTY_READS_TO_CLEAR:
      return "empty"
    last, follow["last_car"] = follow["last_car"], None
    current = self._nav_current_destination()
    if current and current.get("source") == "tesla" and near(current, last):
      self._nav_clear_destination(reason="cleared on the car")
      return "cleared"
    return "dropped"

  # ---- the car's route, with turns from the offline maps ----

  def tesla_route_due(self, trip: dict | None, outcome: str) -> bool:
    """While the car's destination is followed, its route is read on every check: the car reroutes by itself
    (traffic, a missed exit) and Tesla's last_route_update does not always change when it does."""
    current = self._nav_current_destination()
    if not trip or not current or current.get("source") != "tesla" or not near(trip, current):
      return False
    if outcome == "adopted":
      self._tesla_follow["route_points"] = None  # a new destination: its route is written even if the line matches
    return True

  def _tesla_route_job(self, vehicle_id, trip: dict) -> None:
    follow = self._tesla_follow
    stamp_changed = trip.get("last_route_update") != follow.get("route_update")
    follow["route_update"] = trip.get("last_route_update")
    follow["route_at"] = time.monotonic()
    route = self._tesla.active_route(vehicle_id)
    points = (route or {}).get("points") or []
    if len(points) < 2:
      follow["route_points"] = None
      self._tesla_route = {"state": "none", "message": "The car gave no route", "at": time.time()}
      return
    previous = follow.get("route_points")
    if same_line(previous, points):
      if self._tesla_route:
        self._tesla_route["checked_at"] = time.time()
      return
    follow["route_points"] = points
    changed_at = None
    if previous:
      changed_at = time.time()
      logger.info("[TESLA] the car's route changed" + ("" if stamp_changed else ", with no route update stamp from Tesla"))
    self._tesla_keep_route(points)
    if meters(points[-1], (trip["latitude"], trip["longitude"])) > ROUTE_END_M:
      self._tesla_route = {"state": "stale", "message": "The car gave an old route, using the online one", "at": time.time()}
      logger.info("[TESLA] the car's route ends elsewhere, an old one: not used")
      return
    self._tesla_use_route(points, trip)
    if changed_at and self._tesla_route:
      self._tesla_route["changed_at"] = changed_at

  def _tesla_use_route(self, points: list, trip: dict, source: str = "tesla") -> None:
    """Write the car's route for navd: turns from the offline maps, or its line alone off them."""
    tiles = getattr(self, "_tiles", None)
    minutes = trip.get("minutes_to_arrival")
    result = None
    if tiles is not None:
      result = run_job("turns", {"root": tiles.root, "points": points, "minutes": minutes}, TURNS_TIMEOUT)
    result = result or single_step(points, minutes)
    line_only = result.get("matched", 0) < MIN_MATCHED
    if line_only:
      # off the offline maps the turns would be wrong, but the car's line is still the one to follow
      result = single_step(points, minutes)
    steps = len(result["routes"][0]["legs"][0]["steps"]) if result.get("routes") else 0
    self.params.put("NavRouteOverride", {
      "version": int(time.time() * 1000), "source": source,
      "destination": {"latitude": trip["latitude"], "longitude": trip["longitude"]}, **result})
    km = round(result["routes"][0]["distance"] / 1000, 1)
    if line_only:
      self._tesla_route = {"state": "line", "matched": result.get("matched"), "km": km, "at": time.time(),
                           "message": "Following the car's route, without turns: it leaves the offline maps"}
      logger.info("[TESLA] the car's route is mostly off the offline maps: its line only, no turns")
    else:
      self._tesla_route = {"state": "used", "steps": steps, "matched": result["matched"], "km": km, "at": time.time(),
                           "message": "Following the car's route"}
      logger.info(f"[TESLA] the car's route: {steps} steps, {result['matched']:.0%} on the offline maps")

  def _tesla_trip_from_route(self, vehicle_id, drive_state: dict) -> dict | str:
    """The destination at the end of the route the car keeps, or why there is none."""
    route = self._tesla.active_route(vehicle_id)
    points = (route or {}).get("points") or []
    if len(points) < 2:
      return NO_ROUTE
    self._tesla_keep_route(points)
    end = points[-1]
    car = (drive_state.get("latitude"), drive_state.get("longitude"))
    if None not in car and meters(car, end) < ARRIVED_M:
      return "The car's last route ended where it is now: set a destination on the car first"
    return {"name": self._tesla_place_name(end), "latitude": end[0], "longitude": end[1], "km_to_arrival": None,
            "minutes_to_arrival": None, "energy_at_arrival": None, "traffic_minutes_delay": None, "from_route": True}

  # ---- the last route the car gave, to use again when it keeps none ----

  def _tesla_last_route_path(self) -> str:
    return os.path.join(os.path.dirname(self._tesla_store.path), LAST_ROUTE_FILE)

  def _tesla_keep_route(self, points: list) -> None:
    path = self._tesla_last_route_path()
    try:
      with open(path + ".tmp", "w") as f:
        json.dump({"points": points, "at": time.time()}, f)
      os.replace(path + ".tmp", path)
    except OSError as e:
      logger.warning(f"[TESLA] could not keep the car's route: {e}")

  def _tesla_last_route(self) -> dict | None:
    try:
      with open(self._tesla_last_route_path()) as f:
        data = json.load(f)
    except (OSError, ValueError):
      return None
    points = data.get("points") if isinstance(data, dict) else None
    if not points or len(points) < 2:
      return None
    return data

  def _tesla_last_route_info(self) -> dict | None:
    """What the page shows about the saved route: where it ends, how long, when the car gave it."""
    data = self._tesla_last_route()
    if data is None:
      return None
    points = data["points"]
    km = sum(meters(points[i - 1], points[i]) for i in range(1, len(points))) / 1000
    return {"name": self._tesla_place_name(points[-1]), "km": round(km, 1), "at": data.get("at")}

  def _tesla_use_last_route(self) -> dict:
    """Navigate to the end of the saved route, along it. No car needed: it works with the car asleep."""
    data = self._tesla_last_route()
    if data is None:
      return {"success": 0, "error": "No route from the car was kept yet"}
    points = data["points"]
    end = points[-1]
    trip = {"name": self._tesla_place_name(end), "latitude": end[0], "longitude": end[1], "km_to_arrival": None,
            "minutes_to_arrival": None, "energy_at_arrival": None, "traffic_minutes_delay": None, "from_route": True}
    # not the car's current trip: following must not clear it, and navd must not wait for the car's new route
    self._tesla_adopt(trip)
    self._tesla_use_route(points, trip, source="tesla_saved")
    logger.info(f"[TESLA] using the last route the car gave, to {trip['name']}")
    return {"success": 1, "trip": trip, "route": self._tesla_route, "saved": True}

  def _tesla_place_name(self, point) -> str:
    """The closest named street on the offline maps, else the coordinates."""
    tiles = getattr(self, "_tiles", None)
    best = None
    for road in (tiles.roads(tile_key(*point)) or []) if tiles is not None else []:
      if not road.label:
        continue
      for p in road.points:
        if abs(p[0] - point[0]) < 0.005 and abs(p[1] - point[1]) < 0.007:
          d = meters(point, p)
          if d < NAME_M and (best is None or d < best[0]):
            best = (d, road.label)
    return best[1] if best else f"{point[0]:.5f}, {point[1]:.5f}"

  async def handle_tesla_import(self, request):
    """Read the car's destination once and navigate there (the button when following is off)."""
    try:
      body = await request.json()
    except Exception:
      body = {}
    wake = bool(body.get("wake"))
    loop = asyncio.get_running_loop()
    if body.get("use_last"):
      result = await loop.run_in_executor(None, self._tesla_use_last_route)
      return web.json_response(result, status=200 if result.get("success") else 422)

    def work():
      vid = self._tesla_vehicle()["id"]
      state = self._tesla.car_state(vid)
      self._tesla_car_state = state
      if state != "online":
        if not wake:
          return {"success": 0, "asleep": True, "error": "The car is asleep"}
        self._tesla.wake(vid)
        self._tesla_car_state = "online"
      drive_state = self._tesla.drive_state(vid)
      trip = trip_from_drive_state(drive_state)
      if not trip:
        # the trip fields only show while the car is switched on, but the car keeps its route: take its end
        trip = self._tesla_trip_from_route(vid, drive_state)
        if isinstance(trip, str):
          return {"success": 0, "error": trip, "last": self._tesla_last_route_info()}
      self._tesla_set_trip(trip)
      self._tesla_adopt(trip)
      self._tesla_follow["last_car"] = {"latitude": trip["latitude"], "longitude": trip["longitude"]}
      try:
        self._tesla_route_job(vid, trip)
      except TeslaError as e:
        logger.warning(f"[TESLA] the car's route: {e}")
      return {"success": 1, "trip": trip, "route": self._tesla_route}

    try:
      result = await loop.run_in_executor(None, work)
    except TeslaError as e:
      result = {"success": 0, "error": str(e)}
    return web.json_response(result, status=200 if result.get("success") else 422)

  def _tesla_metered(self) -> bool:
    ds = getattr(self, "_device_state", None)
    try:
      return bool(ds.networkMetered) if ds is not None else False
    except Exception:
      return False

  def _tesla_answer_route_request(self, vehicle_id) -> bool:
    """navd left the car's line and asks for its new route: the car reroutes by itself, fetch that now."""
    request = self.params.get("NavRouteRequest")
    if not isinstance(request, dict) or request.get("kind", "car") != "car" or request.get("time") == self._tesla_follow.get("request_time"):
      return False
    self._tesla_follow["request_time"] = request.get("time")
    current = self._nav_current_destination()
    if not current or current.get("source") != "tesla":
      return False
    trip = self._tesla_trip if self._tesla_trip and near(self._tesla_trip, current) else {
      "latitude": current["latitude"], "longitude": current["longitude"]}
    logger.info(f"[TESLA] off the car's route, fetching its new one (try {request.get('try')})")
    self._tesla_route_job(vehicle_id, trip)
    return True

  def _tesla_loop(self):
    logger.info("[LOOP] tesla follow started")
    follow = self._tesla_follow
    while self._running:
      self._tesla_wake.wait(5.)
      self._tesla_wake.clear()
      try:
        onroad = not self.params.get_bool("IsOffroad")
        if not onroad:
          if follow["onroad"]:  # the destination param is cleared offroad, start fresh next drive
            follow.update(last_car=None, empty=0, failures=0, next=0., route_points=None)
          follow["onroad"] = False
          continue
        follow["onroad"] = True
        data = self._tesla_store.load()
        if not data.get("refresh_token") or not data.get("vehicle"):
          continue
        self._tesla_answer_route_request(data["vehicle"]["id"])
        if not data.get("auto_follow", True):
          continue
        if time.monotonic() < follow["next"]:
          continue
        vid = data["vehicle"]["id"]
        state = self._tesla.car_state(vid)
        self._tesla_car_state = state
        if state == "online":
          outcome = self.tesla_follow_step(self._tesla.drive_state(vid))
          trip = self._tesla_trip
          if trip is not None and self.tesla_route_due(trip, outcome):
            self._tesla_route_job(vid, trip)
        follow["failures"] = 0
        self._tesla_error = None
        follow["next"] = time.monotonic() + (FOLLOW_INTERVAL_METERED if self._tesla_metered() else FOLLOW_INTERVAL)
      except TeslaError as e:
        delay = FOLLOW_BACKOFF[min(follow["failures"], len(FOLLOW_BACKOFF) - 1)]
        follow["failures"] += 1
        follow["next"] = time.monotonic() + delay
        self._tesla_error = str(e)
        logger.warning(f"[TESLA] follow: {e}, next try in {delay:.0f}s")
      except Exception:
        follow["next"] = time.monotonic() + FOLLOW_BACKOFF[-1]
        logger.exception("[TESLA] follow failed")

