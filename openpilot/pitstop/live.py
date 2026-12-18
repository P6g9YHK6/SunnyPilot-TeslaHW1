"""Live updates over one WebSocket per browser (/api/ws), in place of the pages polling.

A page asks to watch any JSON GET endpoint: {"watch": {"id": "status", "path": "/api/status", "ms": 1000}}.
The server runs that endpoint's handler every `ms` and sends the answer only when it changed, so an idle page costs
no traffic. Answers are shared between connections for a moment, so two open browsers cost about the same as one.
Any change made through PitStop (POST, PUT, DELETE) wakes every watch at once, so it shows without waiting.

Client messages:
  {"watch": {"id", "path", "ms"}}  add or replace a watch; a new path for the same id keeps its place in time
  {"unwatch": id}                  stop it
  {"poke": id}                     run it now, and send even if unchanged
Server messages:
  {"id", "status", "data"}         status is the HTTP status the endpoint answered with
"""
import asyncio
import json
import logging
import time
import weakref

from aiohttp import WSMsgType, web
from aiohttp.test_utils import make_mocked_request

from .base import PitStopBase

logger = logging.getLogger("pitstop")

MIN_MS = 200  # fastest a watch may run
MAX_WATCHES = 32  # per connection
TICK = 0.05  # s between checks for due watches
SHARE_AGE = 0.15  # s an answer is reused by other connections asking for the same path


def watch_allowed(path: str) -> bool:
  """Only reads, and never the socket itself or the binary camera pictures."""
  return (path.startswith("/api/") and not path.startswith("/api/ws") and not path.startswith("/api/cockpit/camera/")
          and "/download/" not in path)


class LiveHub:
  """Runs the watched GET handlers in process, without a real HTTP request."""

  def __init__(self, app: web.Application):
    self.app = app
    self.cache: dict[str, tuple[float, int, str]] = {}
    self.pending: dict[str, asyncio.Future] = {}
    self.wakers: weakref.WeakSet = weakref.WeakSet()

  async def fetch(self, path: str, fresh: bool = False) -> tuple[int, str]:
    """(status, JSON text) of GET path. Concurrent asks for one path share a single run."""
    hit = self.cache.get(path)
    if hit is not None and not fresh and time.monotonic() - hit[0] < SHARE_AGE:
      return hit[1], hit[2]
    fut = self.pending.get(path)
    if fut is None:
      fut = asyncio.ensure_future(self._run(path))
      self.pending[path] = fut
      fut.add_done_callback(lambda _: self.pending.pop(path, None))
    return await asyncio.shield(fut)

  async def _run(self, path: str) -> tuple[int, str]:
    try:
      match = await self.app.router.resolve(make_mocked_request("GET", path, app=self.app))
      if match.http_exception is not None:
        status, text = match.http_exception.status, json.dumps({"error": match.http_exception.reason})
      else:
        req = make_mocked_request("GET", path, match_info=dict(match), app=self.app)
        try:
          resp = await match.handler(req)
        except web.HTTPException as ex:
          resp = ex
        status = resp.status
        body = resp.text if isinstance(resp, web.Response) else None
        if body is None or not (resp.content_type or "").endswith("json"):
          status, text = 415, json.dumps({"error": f"{path} does not answer JSON"})
        else:
          text = body
    except Exception as e:
      logger.exception(f"live: {path} failed")
      status, text = 500, json.dumps({"error": f"{type(e).__name__}: {e}"[:300]})
    self.cache[path] = (time.monotonic(), status, text)
    return status, text

  def changed(self) -> None:
    """Something was written: drop shared answers and run every watch now."""
    self.cache.clear()
    for ev in list(self.wakers):
      ev.set()


class Watch:
  __slots__ = ("path", "ms", "due", "last", "force")

  def __init__(self, path: str, ms: int):
    self.path, self.ms, self.due, self.last, self.force = path, ms, 0., None, False


async def run_connection(hub: LiveHub, ws: web.WebSocketResponse) -> None:
  watches: dict[str, Watch] = {}
  wake = asyncio.Event()
  hub.wakers.add(wake)

  async def reader():
    async for msg in ws:
      if msg.type != WSMsgType.TEXT:
        continue
      try:
        m = json.loads(msg.data)
      except ValueError:
        continue
      if not isinstance(m, dict):
        continue
      w = m.get("watch")
      if isinstance(w, dict) and isinstance(w.get("id"), str) and isinstance(w.get("path"), str):
        if not watch_allowed(w["path"]):
          await ws.send_str(json.dumps({"id": w["id"], "status": 403, "data": {"error": "not watchable"}}))
          continue
        ms = max(MIN_MS, int(w.get("ms") or 1000))
        old = watches.get(w["id"])
        if old is not None:
          old.path, old.ms = w["path"], ms
        elif len(watches) < MAX_WATCHES:
          watches[w["id"]] = Watch(w["path"], ms)
          wake.set()
      elif isinstance(m.get("unwatch"), str):
        watches.pop(m["unwatch"], None)
      elif isinstance(m.get("poke"), str) and m["poke"] in watches:
        watches[m["poke"]].force = True
        wake.set()

  read_task = asyncio.ensure_future(reader())
  try:
    while not ws.closed and not read_task.done():
      if wake.is_set():
        wake.clear()
        for w in watches.values():
          w.due = 0.
      now = time.monotonic()
      for wid, w in list(watches.items()):
        if now < w.due:
          continue
        w.due = now + w.ms / 1000.
        force, w.force = w.force, False
        status, text = await hub.fetch(w.path, fresh=force)
        if watches.get(wid) is not w or ws.closed:
          continue
        if force or (status, text) != w.last:
          w.last = (status, text)
          await ws.send_str(f'{{"id":{json.dumps(wid)},"status":{status},"data":{text}}}')
      try:
        await asyncio.wait_for(wake.wait(), TICK)
      except asyncio.TimeoutError:
        pass
  except (ConnectionResetError, RuntimeError):
    pass
  finally:
    read_task.cancel()


class LiveMixin(PitStopBase):
  _live_hub: LiveHub

  def live_setup(self, app: web.Application) -> None:
    self._live_hub = LiveHub(app)

    @web.middleware
    async def live_middleware(request, handler):
      response = await handler(request)
      if request.method in ("POST", "PUT", "DELETE") and response.status < 400:
        self._live_hub.changed()
      return response
    app.middlewares.append(live_middleware)
    app.router.add_get("/api/ws", self.handle_ws)

  async def handle_ws(self, request):
    ws = web.WebSocketResponse(heartbeat=20)
    await ws.prepare(request)
    await run_connection(self._live_hub, ws)
    return ws
