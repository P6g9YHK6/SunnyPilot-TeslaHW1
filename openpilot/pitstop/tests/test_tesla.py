import asyncio
import base64
import json
import os
import stat
import struct
import tempfile
import unittest
import urllib.parse
from unittest import mock

from aiohttp.test_utils import make_mocked_request

from openpilot.pitstop import tesla, tesla_api
from openpilot.pitstop.navigation import NavigationMixin
from openpilot.pitstop.tesla import TeslaMixin
from openpilot.pitstop.tesla_api import (TeslaClient, TeslaError, TeslaStore, authorize_url, car_info, decode_active_route,
                                         decode_polyline, parse_callback, pkce_pair, trip_from_drive_state)


class FakeParams:
  def __init__(self, values=None):
    self.values = dict(values or {})

  def get(self, key):
    return self.values.get(key)

  def get_bool(self, key):
    return bool(self.values.get(key))

  def put(self, key, value):
    self.values[key] = value

  def remove(self, key):
    self.values.pop(key, None)


def drive_state(lat=46.53, lon=6.58, name="Supercharger Crissier, Switzerland", miles=10.):
  return {"active_route_destination": name, "active_route_latitude": lat, "active_route_longitude": lon,
          "active_route_miles_to_arrival": miles, "active_route_minutes_to_arrival": 12.5,
          "active_route_energy_at_arrival": 61, "active_route_traffic_minutes_delay": 0.0}


def encode_polyline(points, precision=6):
  out, prev = [], (0, 0)
  for lat, lon in points:
    cur = (round(lat * 10 ** precision), round(lon * 10 ** precision))
    for d in (cur[0] - prev[0], cur[1] - prev[1]):
      v = ~(d << 1) if d < 0 else d << 1
      while v >= 0x20:
        out.append(chr((0x20 | (v & 0x1f)) + 63))
        v >>= 5
      out.append(chr(v + 63))
    prev = cur
  return "".join(out)


def varint(n):
  out = bytearray()
  while n >= 0x80:
    out.append((n & 0x7f) | 0x80)
    n >>= 7
  out.append(n)
  return bytes(out)


class FakeHttp:
  """Answers by (method, url path) and records the calls."""
  def __init__(self, answers):
    self.answers = answers
    self.calls = []

  def __call__(self, method, url, form=None, body=None, token=None, timeout=20.):
    path = urllib.parse.urlsplit(url).path
    self.calls.append((method, path, form, body, token))
    answer = self.answers.get((method, path))
    if callable(answer):
      answer = answer(form=form, body=body, token=token)
    if isinstance(answer, Exception):
      raise answer
    if answer is None:
      raise AssertionError(f"unexpected call {method} {path}")
    return answer


class Server(NavigationMixin, TeslaMixin):
  def __init__(self, params, store, client):
    self.params = params
    self._running = True
    self.tesla_setup(store, client)


class TempDirCase(unittest.TestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    patcher = mock.patch("openpilot.pitstop.navigation.PITSTOP_DATA_DIR", self.tmp.name)
    patcher.start()
    self.addCleanup(patcher.stop)
    self.store = TeslaStore(os.path.join(self.tmp.name, "tesla.json"))


class TestLogin(unittest.TestCase):
  def test_pkce_and_authorize_url(self):
    verifier, challenge = pkce_pair()
    self.assertGreater(len(verifier), 43)
    self.assertNotIn("=", challenge)
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(authorize_url("global", challenge, "st")).query)
    self.assertEqual(["ownerapi"], query["client_id"])
    self.assertEqual(["S256"], query["code_challenge_method"])
    self.assertEqual(["https://auth.tesla.com/void/callback"], query["redirect_uri"])
    self.assertEqual(["openid email offline_access"], query["scope"])
    self.assertTrue(authorize_url("china", challenge, "st").startswith("https://auth.tesla.cn/"))

  def test_parse_callback(self):
    self.assertEqual(("abc", "xyz"), parse_callback("https://auth.tesla.com/void/callback?code=abc&state=xyz&issuer=x"))
    self.assertEqual(("abc", None), parse_callback("  abc  "))
    with self.assertRaises(TeslaError):
      parse_callback("https://auth.tesla.com/void/callback?error=login_required")


class TestCars(unittest.TestCase):
  def test_send_supported_only_for_old_s_and_x(self):
    self.assertTrue(car_info({"id": 1, "vin": "5YJSA7S19FF099268", "state": "asleep"})["send_supported"])  # 2015 S
    self.assertEqual(2015, car_info({"vin": "5YJSA7S19FF099268"})["year"])
    self.assertFalse(car_info({"vin": "5YJSA1E50MF000001"})["send_supported"])  # 2021 S
    self.assertFalse(car_info({"vin": "5YJ3E1EA5KF000001"})["send_supported"])  # Model 3

  def test_trip(self):
    trip = trip_from_drive_state(drive_state(miles=10.))
    assert trip is not None
    self.assertEqual("Supercharger Crissier, Switzerland", trip["name"])
    self.assertAlmostEqual(16.09, trip["km_to_arrival"], places=2)
    self.assertIsNone(trip_from_drive_state({"gps_as_of": 1}))
    self.assertIsNone(trip_from_drive_state(None))


class TestRoute(unittest.TestCase):
  def test_decode_active_route(self):
    points = [[46.511283, 6.652522], [46.6, 6.7], [47.500522, 6.812294]]
    poly = encode_polyline(points).encode()
    mark = b"\x0d" + struct.pack("<f", 166.1) + b"\x10\x01"
    raw = b"\x0a" + varint(len(poly)) + poly + b"\x12" + varint(len(mark)) + mark
    route = decode_active_route(base64.b64encode(raw).decode().rstrip("="))
    self.assertEqual(points, route["points"])
    self.assertEqual([{"km": 166.1, "flag": 1}], route["marks"])

  def test_polyline_negative(self):
    self.assertEqual([[-33.5, -70.25]], decode_polyline(encode_polyline([[-33.5, -70.25]])))


class TestStoreAndClient(TempDirCase):
  def test_store_is_private(self):
    self.store.update(refresh_token="r" * 40)
    self.assertEqual(0o600, stat.S_IMODE(os.stat(self.store.path).st_mode))
    self.assertEqual("r" * 40, self.store.load()["refresh_token"])
    self.store.clear()
    self.assertEqual("", self.store.load()["refresh_token"])

  def test_refresh_keeps_the_newest_refresh_token(self):
    http = FakeHttp({("POST", "/oauth2/v3/token"): {"access_token": "A2", "refresh_token": "R2", "expires_in": 3600}})
    client = TeslaClient(self.store, http)
    self.store.update(refresh_token="R1", access_token="A1", expires_at=0)
    client.refresh()
    data = self.store.load()
    self.assertEqual(("A2", "R2"), (data["access_token"], data["refresh_token"]))
    self.assertEqual("refresh_token", http.calls[0][2]["grant_type"])
    # still fresh: no second call
    client.refresh()
    self.assertEqual(1, len(http.calls))

  def test_api_retries_once_after_401(self):
    answers = {("POST", "/oauth2/v3/token"): {"access_token": "A2", "expires_in": 3600}}
    seen = []

    def products(token, **_):
      seen.append(token)
      if token == "A1":
        raise TeslaError("expired", 401)
      return {"response": [{"id": 7, "vin": "5YJSA7S19FF099268", "state": "online"}, {"id": 9, "energy_site_id": 1}]}
    answers[("GET", "/api/1/products")] = products
    client = TeslaClient(self.store, FakeHttp(answers))
    self.store.update(refresh_token="R1", access_token="A1", expires_at=9e12)
    cars = client.products()
    self.assertEqual(["A1", "A2"], seen)
    self.assertEqual([7], [c["id"] for c in cars])

  def test_exchange_code(self):
    http = FakeHttp({("POST", "/oauth2/v3/token"): {"access_token": "A", "refresh_token": "R", "expires_in": 100}})
    TeslaClient(self.store, http).exchange_code("global", "CODE", "VERIFIER")
    form = http.calls[0][2]
    self.assertEqual(("authorization_code", "CODE", "VERIFIER"), (form["grant_type"], form["code"], form["code_verifier"]))
    self.assertEqual("R", self.store.load()["refresh_token"])


class TestFollow(TempDirCase):
  def setUp(self):
    super().setUp()
    self.params = FakeParams({"IsOffroad": False})
    self.server = Server(self.params, self.store, mock.MagicMock())

  def test_adopts_a_new_car_destination_once(self):
    self.assertEqual("adopted", self.server.tesla_follow_step(drive_state()))
    self.assertEqual({"latitude": 46.53, "longitude": 6.58}, self.params.values["NavDestination"])
    current = self.server._nav_current_destination()
    assert current is not None
    self.assertEqual("tesla", current["source"])
    self.assertEqual("same", self.server.tesla_follow_step(drive_state()))

  def test_pitstop_destination_wins_until_the_car_changes(self):
    self.server.tesla_follow_step(drive_state())
    self.server._nav_apply_destination({"name": "Work", "address": "", "latitude": 46.6, "longitude": 6.7}, source="pitstop")
    self.assertEqual("same", self.server.tesla_follow_step(drive_state()))
    self.assertEqual(46.6, self.params.values["NavDestination"]["latitude"])
    self.assertEqual("adopted", self.server.tesla_follow_step(drive_state(lat=47.0, lon=7.0, name="Bern")))
    self.assertEqual(47.0, self.params.values["NavDestination"]["latitude"])

  def test_clears_only_its_own_after_two_empty_reads(self):
    self.server.tesla_follow_step(drive_state())
    self.assertEqual("empty", self.server.tesla_follow_step({}))
    self.assertIn("NavDestination", self.params.values)
    self.assertEqual("cleared", self.server.tesla_follow_step({}))
    self.assertNotIn("NavDestination", self.params.values)

    self.server.tesla_follow_step(drive_state())
    self.server._nav_apply_destination({"name": "Work", "address": "", "latitude": 46.6, "longitude": 6.7}, source="pitstop")
    self.server.tesla_follow_step({})
    self.assertEqual("dropped", self.server.tesla_follow_step({}))
    self.assertIn("NavDestination", self.params.values)


class TestEndpoints(TempDirCase):
  def setUp(self):
    super().setUp()
    self.params = FakeParams({"IsOffroad": True})
    self.client = mock.MagicMock(spec=TeslaClient)
    self.server = Server(self.params, self.store, self.client)

  def call(self, handler, method, path, body=None):
    req = make_mocked_request(method, path)
    req.json = mock.AsyncMock(return_value=body)
    response = asyncio.run(handler(req))
    return response.status, json.loads(response.body)

  def test_sign_in_flow(self):
    status, start = self.call(self.server.handle_tesla_link, "POST", "/api/tesla/link", {"action": "start"})
    self.assertEqual(200, status)
    state = urllib.parse.parse_qs(urllib.parse.urlsplit(start["url"]).query)["state"][0]
    car = car_info({"id": 7, "vin": "5YJSA7S19FF099268", "state": "asleep", "display_name": "Elmo"})
    self.client.products.return_value = [car]
    status, _ = self.call(self.server.handle_tesla_link, "POST", "/api/tesla/link",
                              {"action": "finish", "url": "https://auth.tesla.com/void/callback?code=C&state=other"})
    self.assertEqual(422, status)
    self.client.exchange_code.assert_not_called()
    self.store.update(refresh_token="R")  # what exchange_code would store
    status, done = self.call(self.server.handle_tesla_link, "POST", "/api/tesla/link",
                             {"action": "finish", "url": f"https://auth.tesla.com/void/callback?code=C&state={state}"})
    self.assertEqual(200, status)
    self.client.exchange_code.assert_called_once()
    self.assertEqual(7, done["vehicle"]["id"])
    self.assertTrue(done["send_supported"])

  def test_status_never_contains_tokens(self):
    self.store.update(refresh_token="SECRET_REFRESH_TOKEN_1234567890", access_token="SECRET_ACCESS")
    _, status = self.call(self.server.handle_tesla_status, "GET", "/api/tesla/status")
    self.assertNotIn("SECRET", json.dumps(status))
    self.assertTrue(status["linked"])

  def test_send_refused_for_unsupported_car(self):
    self.client.linked.return_value = True
    self.store.update(refresh_token="R", vehicle=car_info({"id": 1, "vin": "5YJ3E1EA5KF000001"}))
    status, body = self.call(self.server.handle_tesla_destination, "POST", "/api/tesla/destination",
                             {"name": "X", "latitude": 46.5, "longitude": 6.6})
    self.assertEqual(422, status)
    self.assertIn("signed", body["error"])

  def test_send_job_wakes_then_confirms(self):
    self.client.linked.return_value = True
    self.store.update(refresh_token="R", vehicle=car_info({"id": 1, "vin": "5YJSA7S19FF099268"}))
    self.client.car_state.return_value = "asleep"
    self.client.drive_state.return_value = drive_state(lat=46.5, lon=6.6, name="X")
    with mock.patch.object(tesla.time, "sleep"):
      self.server._tesla_send_job({"name": "X", "address": "", "latitude": 46.5, "longitude": 6.6}, wake=True)
    self.client.wake.assert_called_once()
    self.client.navigation_request.assert_called_once_with(1, "46.500000,6.600000")
    self.assertEqual("confirmed", (self.server._tesla_send or {}).get("stage"))

  def test_send_job_without_wake_stops_when_asleep(self):
    self.client.linked.return_value = True
    self.store.update(refresh_token="R", vehicle=car_info({"id": 1, "vin": "5YJSA7S19FF099268"}))
    self.client.car_state.return_value = "asleep"
    self.server._tesla_send_job({"name": "X", "address": "", "latitude": 46.5, "longitude": 6.6}, wake=False)
    self.client.navigation_request.assert_not_called()
    self.assertEqual("asleep", (self.server._tesla_send or {}).get("stage"))


  def import_parked(self, car_at, route):
    """Import with the car switched off: no trip in drive_state, only the route it keeps."""
    self.client.linked.return_value = True
    self.store.update(refresh_token="R", vehicle=car_info({"id": 1, "vin": "5YJSA7S19FF099268"}))
    self.client.car_state.return_value = "online"
    self.client.drive_state.return_value = {"latitude": car_at[0], "longitude": car_at[1]}
    self.client.active_route.return_value = {"points": route, "marks": []}
    return self.call(self.server.handle_tesla_import, "POST", "/api/tesla/import", {})

  def test_import_takes_the_end_of_the_cars_route(self):
    status, body = self.import_parked((46.51, 6.65), [[46.51, 6.65], [46.8, 6.7], [47.5, 6.8]])
    self.assertEqual(200, status)
    self.assertEqual((47.5, 6.8), (body["trip"]["latitude"], body["trip"]["longitude"]))
    self.assertEqual("47.50000, 6.80000", body["trip"]["name"])  # no offline maps in this test
    self.assertEqual({"latitude": 47.5, "longitude": 6.8}, self.params.get("NavDestination"))

  def test_last_route_can_be_used_again(self):
    route = [[46.51, 6.65], [46.8, 6.7], [47.5, 6.8]]
    self.assertEqual(200, self.import_parked((46.51, 6.65), route)[0])
    # later the car keeps no route: the error offers the one it gave before
    status, body = self.import_parked((46.51, 6.65), [])
    self.assertEqual(422, status)
    self.assertEqual("47.50000, 6.80000", body["last"]["name"])
    self.assertGreater(body["last"]["km"], 100)
    # using it needs no car, even asleep
    self.client.reset_mock()
    self.client.car_state.return_value = "asleep"
    status, body = self.call(self.server.handle_tesla_import, "POST", "/api/tesla/import", {"use_last": True})
    self.assertEqual(200, status)
    self.assertTrue(body["saved"])
    self.client.active_route.assert_not_called()
    self.assertEqual({"latitude": 47.5, "longitude": 6.8}, self.params.get("NavDestination"))
    override = self.params.get("NavRouteOverride")
    self.assertEqual("tesla_saved", override["source"])  # navd routes on its own off this line, it does not wait for the car

  def test_no_last_route(self):
    status, body = self.import_parked((46.51, 6.65), [])
    self.assertEqual((422, None), (status, body["last"]))
    status, body = self.call(self.server.handle_tesla_import, "POST", "/api/tesla/import", {"use_last": True})
    self.assertEqual(422, status)

  def test_import_ignores_a_finished_route(self):
    status, body = self.import_parked((47.5, 6.8), [[46.51, 6.65], [47.5, 6.8]])
    self.assertEqual(422, status)
    self.assertIn("ended where it is now", body["error"])
    self.assertIsNone(self.params.get("NavDestination"))


class TestDescribe(unittest.TestCase):
  def test_messages(self):
    self.assertIn("Fleet API", tesla_api.describe_status(412, "Endpoint is only available on fleetapi"))
    self.assertIn("asleep", tesla_api.describe_status(408))


if __name__ == "__main__":
  unittest.main()
