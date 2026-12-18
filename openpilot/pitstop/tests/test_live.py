import asyncio
import json
import unittest

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from openpilot.pitstop.live import LiveMixin, watch_allowed


class FakeServer(LiveMixin):
  def __init__(self):
    self.value = 0
    self.calls = 0

  async def handle_value(self, request):
    self.calls += 1
    return web.json_response({"value": self.value, "q": request.query.get("q")})

  async def handle_item(self, request):
    return web.json_response({"name": request.match_info["name"]})

  async def handle_set(self, request):
    self.value = (await request.json())["value"]
    return web.json_response({"ok": True})

  async def handle_fail(self, request):
    raise ValueError("broken")

  async def handle_text(self, request):
    return web.Response(text="plain")

  def build_app(self):
    app = web.Application()
    self.live_setup(app)
    app.router.add_get("/api/value", self.handle_value)
    app.router.add_get("/api/item/{name}", self.handle_item)
    app.router.add_post("/api/value", self.handle_set)
    app.router.add_get("/api/fail", self.handle_fail)
    app.router.add_get("/api/text", self.handle_text)
    return app


class TestLive(unittest.IsolatedAsyncioTestCase):
  async def asyncSetUp(self):
    self.server = FakeServer()
    self.client = TestClient(TestServer(self.server.build_app()))
    await self.client.start_server()
    self.ws = await self.client.ws_connect("/api/ws")

  async def asyncTearDown(self):
    await self.ws.close()
    await self.client.close()

  async def watch(self, wid, path, ms=200):
    await self.ws.send_str(json.dumps({"watch": {"id": wid, "path": path, "ms": ms}}))

  async def recv(self, timeout=1.0):
    return json.loads((await self.ws.receive(timeout=timeout)).data)

  async def nothing(self, timeout=0.6):
    with self.assertRaises(asyncio.TimeoutError):
      await self.ws.receive(timeout=timeout)

  async def test_first_answer_then_only_changes(self):
    await self.watch("v", "/api/value?q=x")
    self.assertEqual({"id": "v", "status": 200, "data": {"value": 0, "q": "x"}}, await self.recv())
    await self.nothing()  # ran again, but unchanged: nothing sent
    self.assertGreater(self.server.calls, 1)
    self.server.value = 5
    self.assertEqual(5, (await self.recv())["data"]["value"])

  async def test_write_wakes_watches_at_once(self):
    await self.watch("v", "/api/value", ms=10000)
    await self.recv()
    resp = await self.client.post("/api/value", json={"value": 7})
    self.assertEqual(200, resp.status)
    self.assertEqual(7, (await self.recv(timeout=0.5))["data"]["value"])

  async def test_path_params(self):
    await self.watch("i", "/api/item/abc")
    self.assertEqual({"name": "abc"}, (await self.recv())["data"])

  async def test_errors_are_answers(self):
    await self.watch("f", "/api/fail")
    m = await self.recv()
    self.assertEqual(500, m["status"])
    self.assertIn("broken", m["data"]["error"])
    await self.watch("t", "/api/text")
    self.assertEqual(415, (await self.recv())["status"])
    await self.watch("n", "/api/nope")
    self.assertEqual(404, (await self.recv())["status"])

  async def test_refused_paths(self):
    for path in ("/api/ws", "/api/cockpit/camera/road", "/index.html", "/api/backup/download/x"):
      await self.watch("x", path)
      self.assertEqual(403, (await self.recv())["status"])

  async def test_unwatch_and_poke(self):
    await self.watch("v", "/api/value")
    await self.recv()
    await self.ws.send_str(json.dumps({"poke": "v"}))
    self.assertEqual(0, (await self.recv())["data"]["value"])  # sent although unchanged
    await self.ws.send_str(json.dumps({"unwatch": "v"}))
    await asyncio.sleep(0.1)
    self.server.value = 3
    await self.nothing()

  async def test_new_path_same_id(self):
    await self.watch("v", "/api/value?q=a")
    self.assertEqual("a", (await self.recv())["data"]["q"])
    await self.watch("v", "/api/value?q=b")
    self.assertEqual("b", (await self.recv())["data"]["q"])

  async def test_two_connections_share_answers(self):
    ws2 = await self.client.ws_connect("/api/ws")
    try:
      await self.watch("v", "/api/value", ms=1000)
      await ws2.send_str(json.dumps({"watch": {"id": "v", "path": "/api/value", "ms": 1000}}))
      await self.recv()
      await ws2.receive(timeout=1.0)
      self.assertEqual(1, self.server.calls)
    finally:
      await ws2.close()

  async def test_bad_messages_are_ignored(self):
    for bad in ("not json", "[1]", json.dumps({"watch": {"id": 1}})):
      await self.ws.send_str(bad)
    await self.watch("v", "/api/value")
    self.assertEqual(200, (await self.recv())["status"])


class TestWatchAllowed(unittest.TestCase):
  def test_paths(self):
    self.assertTrue(watch_allowed("/api/status"))
    self.assertTrue(watch_allowed("/api/cockpit/live?max=2000"))
    self.assertFalse(watch_allowed("/api/ws"))
    self.assertFalse(watch_allowed("/api/cockpit/camera/road?size=small"))
    self.assertFalse(watch_allowed("/static/x.js"))


if __name__ == "__main__":
  unittest.main()
