import json
import os
import tempfile
import unittest
from unittest import mock

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from openpilot.pitstop import summon


class FakeParams:
  offroad = False

  def get_bool(self, key):
    return self.offroad


class FakeServer(summon.SummonMixin):
  def __init__(self):
    self.params = FakeParams()


class TestSummon(unittest.IsolatedAsyncioTestCase):
  async def asyncSetUp(self):
    self.dir = tempfile.TemporaryDirectory()
    self.file = os.path.join(self.dir.name, "request")
    real = summon.write_request
    patch = mock.patch.object(summon, "write_request", lambda direction: real(direction, self.file))
    patch.start()
    self.addCleanup(patch.stop)
    self.server = FakeServer()
    app = web.Application()
    app.router.add_get("/api/summon/ws", self.server.handle_summon_ws)
    self.client = TestClient(TestServer(app))
    await self.client.start_server()
    self.origin = f"http://{self.client.host}:{self.client.port}"

  async def asyncTearDown(self):
    await self.client.close()
    self.dir.cleanup()

  def _held(self):
    if not os.path.exists(self.file):
      return None
    with open(self.file) as f:
      return json.load(f)["dir"]

  async def _connect(self):
    return await self.client.ws_connect("/api/summon/ws", headers={"Origin": self.origin})

  async def _answer(self, ws, direction, n=None):
    ping = await ws.receive_json()
    await ws.send_json({"hold": direction, "n": ping["n"] if n is None else n})
    await ws.receive_json()

  async def test_hold_and_let_go(self):
    ws = await self._connect()
    await self._answer(ws, "forward")
    self.assertEqual("forward", self._held())
    await self._answer(ws, None)
    self.assertIsNone(self._held())

  async def test_a_closed_page_lets_go(self):
    ws = await self._connect()
    await self._answer(ws, "backward")
    self.assertEqual("backward", self._held())
    await ws.close()
    self.assertIsNone(self._held())

  async def test_late_or_made_up_answers_dont_count(self):
    ws = await self._connect()
    await self._answer(ws, "forward", n=999)
    self.assertIsNone(self._held())
    ping = await ws.receive_json()
    for _ in range(5):
      await ws.receive_json()
    await ws.send_json({"hold": "forward", "n": ping["n"]})
    await ws.receive_json()
    self.assertIsNone(self._held())

  async def test_broken_messages(self):
    ws = await self._connect()
    for text in ("x", "[]", '{"hold": "up", "n": 1}', '{"hold": ["forward"], "n": 1}', '{"hold": "forward", "n": "1"}'):
      await ws.send_str(text)
    await ws.receive_json()
    await self._answer(ws, "forward")
    self.assertEqual("forward", self._held())

  async def test_one_browser_at_a_time(self):
    first, second = await self._connect(), await self._connect()
    await self._answer(first, "forward")
    await self._answer(second, "backward")
    self.assertEqual("forward", self._held())
    await second.close()
    self.assertEqual("forward", self._held())

  async def test_other_websites(self):
    for headers in ({}, {"Origin": "http://evil.example"}):
      r = await self.client.get("/api/summon/ws", headers=headers)
      self.assertEqual(403, r.status)


if __name__ == "__main__":
  unittest.main()
