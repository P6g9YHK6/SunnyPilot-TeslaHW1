import os
import subprocess
import sys
import time
import unittest
from unittest import mock

from openpilot.common.basedir import BASEDIR
from openpilot.pitstop import route_worker
from openpilot.pitstop.offline_router import graph_roads_along
from openpilot.pitstop.route_worker import run_job
from openpilot.pitstop.tests.test_offline_router import FAST, SLOW, RouterCase
from openpilot.pitstop.tests.test_tile_route import at
from openpilot.pitstop.tile_route import build_route


def python(code: str) -> list[str]:
  out = subprocess.run([sys.executable, "-c", code], env={**os.environ, "PYTHONPATH": BASEDIR}, capture_output=True, text=True, check=True)
  return out.stdout.split()


class TestJobs(RouterCase):
  def test_same_route_as_in_process(self):
    router = self.router([SLOW, FAST])
    start, end = at(0, 10), at(0, 1990)
    found = router.route(start, end, 90.)
    assert found is not None
    expected = build_route(found["points"], self.tiles, found["seconds"] / 60, roads=graph_roads_along(router.graphs, found["points"]))
    answer = run_job("route", {"root": self.tiles.root, "cache_dir": self.cache.name, "start": start, "end": end, "bearing": 90.,
                               "seconds": 20.}, timeout=30.)
    assert answer is not None
    self.assertEqual([list(p) for p in found["points"]], answer["found"]["points"])
    self.assertAlmostEqual(found["seconds"], answer["found"]["seconds"], places=3)
    self.assertEqual([s["name"] for s in expected["routes"][0]["legs"][0]["steps"]],
                     [s["name"] for s in answer["result"]["routes"][0]["legs"][0]["steps"]])

  def test_no_route_is_an_answer(self):
    self.router([SLOW])
    answer = run_job("route", {"root": self.tiles.root, "cache_dir": self.cache.name, "start": at(0, 10), "end": (48., 9.), "bearing": None,
                               "seconds": 20.}, timeout=30.)
    self.assertEqual({"found": None, "result": None}, answer)


class TestRunJob(unittest.TestCase):
  def run_code(self, code, timeout=20., keep_going=lambda: True):
    with mock.patch.object(route_worker, "WORKER_ARGS", ["-c", code]):
      t0 = time.monotonic()
      answer = run_job("route", {}, timeout, keep_going)
      return answer, time.monotonic() - t0

  def test_crash(self):
    self.assertIsNone(self.run_code("raise SystemExit(3)")[0])

  def test_killed(self):
    self.assertIsNone(self.run_code("import os; os.kill(os.getpid(), 9)")[0])

  def test_no_answer(self):
    self.assertIsNone(self.run_code("print('hello')")[0])

  def test_too_slow(self):
    answer, took = self.run_code("import time; time.sleep(60)", timeout=.5)
    self.assertIsNone(answer)
    self.assertLess(took, 10.)

  def test_told_to_stop(self):
    answer, took = self.run_code("import time; time.sleep(60)", keep_going=lambda: False)
    self.assertIsNone(answer)
    self.assertLess(took, 10.)


@unittest.skipUnless(sys.platform == "linux", "Linux scheduling")
class TestLowPriority(unittest.TestCase):
  def test_idle(self):
    policy, oom = python("import os; from openpilot.sunnypilot.system.low_priority import run_when_idle; run_when_idle(); " +
                         "print(os.sched_getscheduler(0), open('/proc/self/oom_score_adj').read())")
    self.assertEqual((os.SCHED_IDLE, 1000), (int(policy), int(oom)))

  def test_background_reaches_threads(self):
    nice, cores = python("import os, threading; from openpilot.sunnypilot.system import low_priority as lp; lp.PC = False; lp.run_in_background(); " +
                         "t = threading.Thread(target=lambda: print(os.getpriority(os.PRIO_PROCESS, 0), " +
                         "os.sched_getaffinity(0) <= lp.BACKGROUND_CORES)); t.start(); t.join()")
    self.assertEqual(("19", "True"), (nice, cores))


if __name__ == "__main__":
  unittest.main()
