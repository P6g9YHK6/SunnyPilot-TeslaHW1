"""
Keep work that has nothing to do with driving out of its way.

The driving processes are realtime and always go first, but they share cores 4 and 5 with everything that is not
pinned, and the ones that are not realtime (loggerd, hardwared) compete with it as equals.
"""
import os
import sys

from openpilot.common.hardware import PC

BACKGROUND_CORES = {0, 1, 2, 3}  # the small cores: card, controlsd and selfdrived are on 4, the model on 7


def _use_background_cores() -> None:
  cores = os.sched_getaffinity(0) & BACKGROUND_CORES
  if cores:
    os.sched_setaffinity(0, cores)


def run_in_background() -> None:
  """Lowest normal priority, small cores. Call it before starting threads: they take it over, and so do subprocesses.
  For processes that must keep answering: they still get a small share of a busy device."""
  if sys.platform != "linux" or PC:
    return
  try:
    os.setpriority(os.PRIO_PROCESS, 0, 19)
    _use_background_cores()
  except OSError as e:
    print(f"could not lower the priority: {e}", file=sys.stderr)


def run_when_idle() -> None:
  """Only run when nothing else wants the core (the disk too, the kernel derives that), and be the first to go when
  memory runs out. Never take a lock another process needs in here (Params writes do): it could be held for long."""
  if sys.platform != "linux":
    return
  try:
    os.sched_setscheduler(0, os.SCHED_IDLE, os.sched_param(0))
    _use_background_cores()
    with open("/proc/self/oom_score_adj", "w") as f:
      f.write("1000")
  except OSError as e:
    print(f"could not switch to idle priority: {e}", file=sys.stderr)
