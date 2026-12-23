import asyncio
import unittest

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from openpilot.pitstop.onroad_warning import CONFIRM_HEADER, WARNINGS, onroad_warning_middleware


class FakeParams:
  def __init__(self, offroad):
    self.offroad = offroad

  def get_bool(self, key):
    assert key == "IsOffroad"
    return self.offroad


def run(offroad, method, path, headers=None):
  async def go():
    ran = []

    async def handler(request):
      ran.append(request.path)
      return web.json_response({"ok": True})

    app = web.Application(middlewares=[onroad_warning_middleware(FakeParams(offroad))])
    app.router.add_post("/api/system/reboot", handler)
    app.router.add_post("/api/system/restart-pitstop", handler)
    app.router.add_post("/api/backup/restore", handler)
    app.router.add_route("*", "/api/vehicle/select", handler)
    app.router.add_post("/api/osm/download", handler)
    app.router.add_post("/api/osm/delete", handler)
    app.router.add_get("/api/status", handler)
    app.router.add_put("/api/params/{key}/bool", handler)
    async with TestClient(TestServer(app)) as client:
      res = await client.request(method, path, headers=headers or {})
      return res.status, await res.json(), ran
  return asyncio.run(go())


class TestOnroadWarning(unittest.TestCase):
  def test_parked_runs_without_asking(self):
    status, _, ran = run(True, "POST", "/api/system/reboot")
    self.assertEqual((200, ["/api/system/reboot"]), (status, ran))

  def test_car_on_asks_first(self):
    status, body, ran = run(False, "POST", "/api/system/reboot")
    self.assertEqual(428, status)
    self.assertIn("steering", body["onroad_warning"])
    self.assertEqual([], ran)

  def test_confirmed_runs(self):
    status, _, ran = run(False, "POST", "/api/system/reboot", {CONFIRM_HEADER: "1"})
    self.assertEqual((200, ["/api/system/reboot"]), (status, ran))

  def test_every_warned_route_asks(self):
    for method, path in WARNINGS:
      with self.subTest(route=(method, path)):
        status, body, ran = run(False, method, path)
        self.assertEqual(428, status)
        self.assertTrue(body["onroad_warning"])
        self.assertEqual([], ran)

  def test_other_routes_untouched(self):
    for method, path in (("GET", "/api/status"), ("PUT", "/api/params/X/bool"), ("GET", "/api/vehicle/select")):
      with self.subTest(route=(method, path)):
        status, _, ran = run(False, method, path)
        self.assertEqual((200, [path]), (status, ran))

  def test_no_wording_about_us(self):
    for text in WARNINGS.values():
      self.assertNotRegex(text.lower(), r"\b(our|ours|us|we|your|yours)\b")


if __name__ == "__main__":
  unittest.main()
