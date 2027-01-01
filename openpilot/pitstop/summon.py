"""Summon page (Tesla HW1): a button that only works while it is held.

The browser never says "go" once. The server numbers a ping every 150 ms, and only an answer to a fresh ping counts as
still holding, so a slow or cut connection, a locked phone or a closed page is the same as letting go. What is held goes to
card through REQUEST_FILE, which stops the car after 0.5 s without news (see sunnypilot/selfdrive/car/summon_remote.py).
"""
import asyncio
import json
import logging
import os
import time
from urllib.parse import urlsplit

from aiohttp import WSMsgType, web

from openpilot.sunnypilot.selfdrive.car.summon_remote import REQUEST_FILE, REQUESTS, STATUS_FILE

from .base import PitStopBase

logger = logging.getLogger("pitstop")

PING_S = 0.15
ANSWER_MAX_S = 0.4  # an older ping's answer doesn't count


def write_request(direction: str | None, path: str = REQUEST_FILE) -> None:
  with open(path + ".tmp", "w") as f:
    json.dump({"dir": direction, "t": time.monotonic()}, f)
  os.replace(path + ".tmp", path)


def read_status(path: str = STATUS_FILE) -> dict:
  try:
    with open(path) as f:
      return json.load(f)
  except (OSError, ValueError):
    return {"state": "idle", "text": "", "dir": None}


def same_origin(request: web.Request) -> bool:
  """Another website open in the same browser must not reach the button."""
  return urlsplit(request.headers.get("Origin", "")).netloc == request.host


class SummonMixin(PitStopBase):
  _summon_holder = None  # one browser at a time

  async def handle_summon_ws(self, request):
    if not same_origin(request):
      raise web.HTTPForbidden(text="Only from PitStop's own page")
    ws = web.WebSocketResponse(heartbeat=5)
    await ws.prepare(request)
    sent: dict[int, float] = {}

    async def ping():
      n = 0
      while not ws.closed:
        n += 1
        sent[n] = time.monotonic()
        sent.pop(n - 20, None)
        on = not self.params.get_bool("IsOffroad")
        await ws.send_json({"n": n, "on": on, "busy": self._summon_holder not in (None, ws), **(read_status() if on else {"state": "idle", "text": ""})})
        await asyncio.sleep(PING_S)

    task = asyncio.ensure_future(ping())
    try:
      async for msg in ws:
        if msg.type != WSMsgType.TEXT:
          break
        try:
          data = json.loads(msg.data)
          direction, n = data.get("hold"), data.get("n")
        except (ValueError, AttributeError):
          continue
        if not isinstance(direction, str) or direction not in REQUESTS:
          self._summon_release(ws)
        elif self._summon_holder in (None, ws) and isinstance(n, int) and time.monotonic() - sent.get(n, 0.0) < ANSWER_MAX_S:
          if self._summon_holder is None:
            logger.info(f"[SUMMON] {direction} held")
          self._summon_holder = ws
          write_request(direction)
    finally:
      task.cancel()
      self._summon_release(ws)
    return ws

  def _summon_release(self, ws) -> None:
    if self._summon_holder is ws:
      self._summon_holder = None
      write_request(None)
      logger.info("[SUMMON] let go")
