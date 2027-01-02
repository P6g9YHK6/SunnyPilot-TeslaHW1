"""
Tesla cloud link: send a destination to the car, follow the destination set on the car, read the car's route.

Uses the Owner API, what the Tesla app talks to. Older Model S and X take its commands as they are; newer cars want
signed commands through Tesla's Fleet API, so sending is turned off for them.

The login is Tesla's own page (PKCE, client ownerapi). After it Tesla shows a "Page not found" page whose address
holds a one time code; the user pastes that address here and we swap the code for tokens. Tokens live in
/data/pitstop/tesla.json (0600) and never in Params: the params endpoint and backups would hand them out.
"""
import base64
import hashlib
import json
import logging
import os
import secrets
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from .constants import PITSTOP_DATA_DIR

logger = logging.getLogger("pitstop")

CLIENT_ID = "ownerapi"
SCOPE = "openid email offline_access"
REGIONS = {
  "global": {"auth": "https://auth.tesla.com", "api": "https://owner-api.teslamotors.com"},
  "china": {"auth": "https://auth.tesla.cn", "api": "https://owner-api.vn.cloud.tesla.cn"},
}
USER_AGENT = "openpilot-pitstop/1.0"
TESLA_FILE = "tesla.json"
REFRESH_MARGIN = 300.      # refresh this long before the access token runs out
WAKE_TIMEOUT = 60.
WAKE_POLL = 2.
HTTP_TIMEOUT = 20.

# VIN position 10 is the model year; 'L' is 2020. Refreshed S/X from 2021 and every 3/Y need signed commands.
YEAR_CODES = "ABCDEFGHJKLMNPRSTVWXY123456789"


class TeslaError(Exception):
  def __init__(self, message: str, status: int = 0):
    super().__init__(message)
    self.status = status


def region_urls(region: str) -> dict:
  return REGIONS.get(region, REGIONS["global"])


# ---- login ----

def pkce_pair() -> tuple[str, str]:
  verifier = secrets.token_urlsafe(64)
  challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
  return verifier, challenge


def redirect_uri(region: str) -> str:
  return region_urls(region)["auth"] + "/void/callback"


def authorize_url(region: str, challenge: str, state: str) -> str:
  query = {
    "client_id": CLIENT_ID,
    "code_challenge": challenge,
    "code_challenge_method": "S256",
    "redirect_uri": redirect_uri(region),
    "response_type": "code",
    "scope": SCOPE,
    "state": state,
  }
  return region_urls(region)["auth"] + "/oauth2/v3/authorize?" + urllib.parse.urlencode(query)


def parse_callback(text: str) -> tuple[str, str | None]:
  """The code (and state) from the pasted "Page not found" address. A bare code is accepted too."""
  text = text.strip()
  if "code=" not in text:
    if text and "/" not in text and " " not in text:
      return text, None
    raise TeslaError("That address has no login code in it. Copy the whole address of the 'Page not found' page.")
  query = urllib.parse.parse_qs(urllib.parse.urlsplit(text).query or text.split("?", 1)[-1])
  code = (query.get("code") or [""])[0]
  if not code:
    raise TeslaError("That address has no login code in it. Copy the whole address of the 'Page not found' page.")
  return code, (query.get("state") or [None])[0]


# ---- cars ----

def car_info(product: dict) -> dict:
  vin = str(product.get("vin") or "")
  model = vin[3] if len(vin) >= 10 else "?"
  # year codes repeat every 30 years, 'A' is 2010
  year = YEAR_CODES.index(vin[9]) % 30 + 2010 if len(vin) >= 10 and vin[9] in YEAR_CODES else None
  send_ok = model in ("S", "X") and year is not None and year <= 2020
  return {
    "id": product.get("id"),
    "name": product.get("display_name") or vin[-6:] or "Tesla",
    "vin_tail": vin[-6:],
    "model": model,
    "year": year,
    "state": product.get("state"),
    "send_supported": send_ok,
  }


def trip_from_drive_state(ds: dict | None) -> dict | None:
  """The route the car is following, from vehicle_data drive_state, or None when it has none."""
  if not ds:
    return None
  lat, lon = ds.get("active_route_latitude"), ds.get("active_route_longitude")
  if lat is None or lon is None or ds.get("active_route_miles_to_arrival") is None:
    return None
  miles = ds.get("active_route_miles_to_arrival")
  return {
    "name": str(ds.get("active_route_destination") or "").strip() or f"{lat:.5f}, {lon:.5f}",
    "latitude": float(lat),
    "longitude": float(lon),
    "km_to_arrival": round(float(miles) * 1.609344, 2) if miles is not None else None,
    "minutes_to_arrival": ds.get("active_route_minutes_to_arrival"),
    "energy_at_arrival": ds.get("active_route_energy_at_arrival"),
    "traffic_minutes_delay": ds.get("active_route_traffic_minutes_delay"),
    "last_route_update": ds.get("last_route_update"),
  }


# ---- the car's route (get_active_route) ----

def _varint(b: bytes, i: int) -> tuple[int, int]:
  value = shift = 0
  while True:
    byte = b[i]
    i += 1
    value |= (byte & 0x7f) << shift
    shift += 7
    if byte < 0x80:
      return value, i


def decode_polyline(text: str, precision: int = 6) -> list[list[float]]:
  points, i, lat, lon = [], 0, 0, 0
  factor = 10 ** precision
  while i < len(text):
    deltas = []
    for _ in range(2):
      result = shift = 0
      while True:
        c = ord(text[i]) - 63
        i += 1
        result |= (c & 0x1f) << shift
        shift += 5
        if c < 0x20:
          break
      deltas.append(~(result >> 1) if result & 1 else result >> 1)
    lat += deltas[0]
    lon += deltas[1]
    points.append([lat / factor, lon / factor])
  return points


def decode_active_route(reason: str) -> dict:
  """get_active_route answers with base64 protobuf: field 1 is the route as a polyline (6 decimals), field 2
  repeats small records of km left at points along it plus a flag, their meaning is still unknown."""
  raw = base64.b64decode(reason + "=" * (-len(reason) % 4))
  polyline, marks, i = "", [], 0
  while i < len(raw):
    key, i = _varint(raw, i)
    field, wire = key >> 3, key & 7
    if wire != 2:
      raise TeslaError("Unexpected route data from the car")
    n, i = _varint(raw, i)
    chunk, i = raw[i:i + n], i + n
    if field == 1:
      polyline = chunk.decode()
    elif field == 2:
      mark, j = {}, 0
      while j < len(chunk):
        k, j = _varint(chunk, j)
        if k & 7 == 5:
          mark["km" if k >> 3 == 1 else f"f{k >> 3}"] = round(struct.unpack("<f", chunk[j:j + 4])[0], 3)
          j += 4
        elif k & 7 == 0:
          v, j = _varint(chunk, j)
          mark["flag" if k >> 3 == 2 else f"f{k >> 3}"] = v
        else:
          break
      marks.append(mark)
  return {"points": decode_polyline(polyline) if polyline else [], "marks": marks}


# ---- storage ----

class TeslaStore:
  """tesla.json: tokens, the chosen car and the link's settings. Written atomically, readable by root only."""
  DEFAULTS = {"region": "global", "access_token": "", "refresh_token": "", "expires_at": 0, "vehicle": None,
              "auto_follow": True, "also_send": False}

  def __init__(self, path: str | None = None):
    self.path = path or os.path.join(PITSTOP_DATA_DIR, TESLA_FILE)
    self.lock = threading.RLock()

  def load(self) -> dict:
    data = dict(self.DEFAULTS)
    try:
      with open(self.path) as f:
        data.update(json.load(f))
    except (OSError, ValueError):
      pass
    return data

  def save(self, data: dict) -> None:
    with self.lock:
      tmp = self.path + ".tmp"
      fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
      with os.fdopen(fd, "w") as f:
        json.dump(data, f)
      os.chmod(tmp, 0o600)
      os.replace(tmp, self.path)

  def update(self, **changes) -> dict:
    with self.lock:
      data = self.load()
      data.update(changes)
      self.save(data)
      return data

  def clear(self) -> None:
    with self.lock:
      try:
        os.remove(self.path)
      except FileNotFoundError:
        pass


# ---- client ----

def _http(method: str, url: str, form: dict | None = None, body: dict | None = None, token: str | None = None,
          timeout: float = HTTP_TIMEOUT) -> dict:
  headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
  data = None
  if form is not None:
    data = urllib.parse.urlencode(form).encode()
    headers["Content-Type"] = "application/x-www-form-urlencoded"
  elif body is not None:
    data = json.dumps(body).encode()
    headers["Content-Type"] = "application/json"
  if token:
    headers["Authorization"] = "Bearer " + token
  req = urllib.request.Request(url, data=data, headers=headers, method=method)
  try:
    with urllib.request.urlopen(req, timeout=timeout) as resp:
      return json.loads(resp.read().decode() or "{}")
  except urllib.error.HTTPError as e:
    try:
      detail = json.loads(e.read().decode() or "{}")
      text = detail.get("error_description") or detail.get("error") or ""
    except Exception:
      text = ""
    raise TeslaError(describe_status(e.code, str(text)), e.code) from None
  except (urllib.error.URLError, TimeoutError, OSError) as e:
    raise TeslaError(f"Could not reach Tesla, the device may be offline ({e.__class__.__name__})") from None


def describe_status(status: int, text: str = "") -> str:
  text = text.split("{", 1)[0].strip()[:160]
  if status == 401:
    return "Tesla refused the login, sign in again"
  if status == 403:
    return "Tesla says this account may not do that" + (f" ({text})" if text else "")
  if status == 408:
    return "The car is asleep or out of reach"
  if status == 412:
    return "Tesla only allows this through its Fleet API now" + (f" ({text})" if text else "")
  if status == 429:
    return "Tesla is rate limiting, try again in a few minutes"
  if status >= 500:
    return f"Tesla's servers had a problem ({status})"
  return f"Tesla answered {status}" + (f": {text}" if text else "")


class TeslaClient:
  def __init__(self, store: TeslaStore, http=_http):
    self.store = store
    self.http = http
    self.refresh_lock = threading.Lock()

  def linked(self) -> bool:
    return bool(self.store.load().get("refresh_token"))

  # login
  def exchange_code(self, region: str, code: str, verifier: str) -> dict:
    urls = region_urls(region)
    tokens = self.http("POST", urls["auth"] + "/oauth2/v3/token", form={
      "grant_type": "authorization_code", "client_id": CLIENT_ID, "code": code, "code_verifier": verifier,
      "redirect_uri": redirect_uri(region),
    })
    return self._save_tokens(region, tokens)

  def import_refresh_token(self, region: str, refresh_token: str) -> dict:
    self.store.update(region=region, refresh_token=refresh_token.strip(), access_token="", expires_at=0)
    return self.refresh(force=True)

  def _save_tokens(self, region: str, tokens: dict) -> dict:
    if not tokens.get("access_token"):
      raise TeslaError("Tesla did not return a token, try signing in again")
    data = self.store.load()
    return self.store.update(
      region=region,
      access_token=tokens["access_token"],
      # Tesla may hand out a new refresh token; the old one can stop working, so keep the newest at once
      refresh_token=tokens.get("refresh_token") or data.get("refresh_token", ""),
      expires_at=time.time() + float(tokens.get("expires_in") or 28800),
    )

  def refresh(self, force: bool = False) -> dict:
    with self.refresh_lock:
      data = self.store.load()
      if not data.get("refresh_token"):
        raise TeslaError("Not linked to a Tesla account", 401)
      if not force and data.get("access_token") and data.get("expires_at", 0) - time.time() > REFRESH_MARGIN:
        return data
      tokens = self.http("POST", region_urls(data["region"])["auth"] + "/oauth2/v3/token", form={
        "grant_type": "refresh_token", "client_id": CLIENT_ID, "refresh_token": data["refresh_token"], "scope": SCOPE,
      })
      logger.info("[TESLA] access token refreshed")
      return self._save_tokens(data["region"], tokens)

  # owner api
  def api(self, method: str, path: str, body: dict | None = None, timeout: float = HTTP_TIMEOUT) -> dict:
    data = self.refresh()
    url = region_urls(data["region"])["api"] + "/api/1/" + path
    try:
      return self.http(method, url, body=body, token=data["access_token"], timeout=timeout)
    except TeslaError as e:
      if e.status != 401:
        raise
    data = self.refresh(force=True)
    return self.http(method, url, body=body, token=data["access_token"], timeout=timeout)

  def products(self) -> list[dict]:
    return [car_info(p) for p in (self.api("GET", "products").get("response") or []) if p.get("vin")]

  def car_state(self, vehicle_id) -> str | None:
    for car in self.products():
      if str(car["id"]) == str(vehicle_id):
        return car["state"]
    raise TeslaError("The chosen car is no longer on this Tesla account")

  def wake(self, vehicle_id, timeout: float = WAKE_TIMEOUT, on_wait=None) -> None:
    self.api("POST", f"vehicles/{vehicle_id}/wake_up", body={})
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
      if self.car_state(vehicle_id) == "online":
        return
      if on_wait:
        on_wait(deadline - time.monotonic())
      time.sleep(WAKE_POLL)
    raise TeslaError("The car did not wake up within a minute", 408)

  def drive_state(self, vehicle_id) -> dict:
    data = self.api("GET", f"vehicles/{vehicle_id}/vehicle_data?endpoints=" + urllib.parse.quote("drive_state;location_data"))
    return (data.get("response") or {}).get("drive_state") or {}

  def navigation_request(self, vehicle_id, text: str) -> dict:
    data = self.api("POST", f"vehicles/{vehicle_id}/command/navigation_request", body={
      "type": "share_ext_content_raw", "locale": "en-US", "timestamp_ms": str(int(time.time() * 1000)),
      "value": {"android.intent.extra.TEXT": text},
    })
    response = data.get("response") or {}
    if not response.get("result"):
      raise TeslaError("The car did not accept the destination" + (f" ({response.get('reason')})" if response.get("reason") else ""))
    return response

  def active_route(self, vehicle_id) -> dict | None:
    response = self.api("POST", f"vehicles/{vehicle_id}/command/get_active_route", body={}).get("response") or {}
    if not response.get("result") or not response.get("reason"):
      return None
    return decode_active_route(response["reason"])


def destination_text(place: dict) -> str:
  """What we share with the car. Plain coordinates are what the car resolves without guessing."""
  return f"{place['latitude']:.6f},{place['longitude']:.6f}"
