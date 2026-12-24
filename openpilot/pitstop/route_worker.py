"""
The heavy offline map work, in a process of its own that only runs when the device has nothing better to do.

PitStop starts one per job (run_job), sends the job as JSON on stdin and reads the answer from stdout. The worker only
computes and fills the map cache: PitStop writes the Params, because an idle process holding their lock could keep a
driving process waiting for it. Its memory goes back when it exits.
"""
import ctypes
import json
import logging
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable

from openpilot.common.basedir import BASEDIR
from openpilot.sunnypilot.system.low_priority import run_when_idle

logger = logging.getLogger("pitstop")

WORKER_ARGS = ["-P", "-m", "openpilot.pitstop.route_worker"]
PR_SET_PDEATHSIG = 1


def _route(job: dict) -> dict:
  from openpilot.pitstop.mapd_tiles import TileStore
  from openpilot.pitstop.offline_router import GraphStore, OfflineRouter, graph_roads_along
  from openpilot.pitstop.tile_route import build_route
  tiles = TileStore(job["root"])
  graphs = GraphStore(tiles, job["cache_dir"])
  found = OfflineRouter(graphs).route(tuple(job["start"]), tuple(job["end"]), job["bearing"], deadline=time.monotonic() + job["seconds"])
  if not found:
    return {"found": None, "result": None}
  roads = graph_roads_along(graphs, found["points"])
  return {"found": found, "result": build_route(found["points"], tiles, found["seconds"] / 60, roads=roads)}


def _turns(job: dict) -> dict:
  from openpilot.pitstop.mapd_tiles import TileStore
  from openpilot.pitstop.tile_route import build_route
  return build_route(job["points"], TileStore(job["root"]), job["minutes"])


def _prebuild(job: dict) -> dict:
  from openpilot.pitstop.mapd_tiles import TileStore, keep_square, square_body
  from openpilot.pitstop.offline_router import GraphStore
  tiles = TileStore(job["root"])
  graphs = GraphStore(tiles, job["cache_dir"])
  built = 0
  for key, level, path in job["squares"]:
    built += keep_square(path, square_body(tiles, tuple(key), level))
  for key in job["graphs"]:
    graphs.get(tuple(key))
    built += graphs.have(tuple(key))
  return {"built": built}


JOBS = {"route": _route, "turns": _turns, "prebuild": _prebuild}


def run_job(kind: str, job: dict, timeout: float, keep_going: Callable[[], bool] = lambda: True) -> dict | None:
  """The worker's answer, or None when it failed, took too long, or keep_going (asked every second) said to stop."""
  env = {**os.environ, "PYTHONPATH": BASEDIR, "OPENBLAS_NUM_THREADS": "1"}
  proc = subprocess.Popen([sys.executable, *WORKER_ARGS], env=env, text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
  deadline = time.monotonic() + timeout
  message: str | None = json.dumps({**job, "kind": kind})
  try:
    while True:
      try:
        out, err = proc.communicate(message, timeout=1.)
        break
      except subprocess.TimeoutExpired:
        message = None  # it is on its way, communicate takes it only once
        if time.monotonic() > deadline:
          logger.warning(f"[ROUTE] {kind} job stopped, not done after {timeout:.0f}s")
          return None
        if not keep_going():
          return None
  finally:
    if proc.poll() is None:
      proc.kill()
      proc.communicate()
  if proc.returncode != 0:
    logger.warning(f"[ROUTE] {kind} job failed, exit {proc.returncode}: {err.strip()[-500:]}")
    return None
  try:
    return json.loads(out)
  except ValueError:
    logger.warning(f"[ROUTE] {kind} job gave no answer: {err.strip()[-500:]}")
    return None


def main() -> None:
  run_when_idle()
  if sys.platform == "linux":  # don't outlive PitStop
    ctypes.CDLL(None).prctl(PR_SET_PDEATHSIG, signal.SIGKILL)
  answer_fd = os.dup(1)
  os.dup2(2, 1)  # nothing else may print into the answer
  job = json.load(sys.stdin)
  answer = JOBS[job["kind"]](job)
  with os.fdopen(answer_fd, "w") as f:
    json.dump(answer, f)


if __name__ == "__main__":
  main()
