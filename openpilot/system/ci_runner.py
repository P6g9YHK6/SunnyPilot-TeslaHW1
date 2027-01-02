#!/usr/bin/env python3
"""
Runs a GitHub Actions self-hosted runner on the device while it is offroad, for CI jobs that need real
comma hardware (compiling the QCOM GPU models). Setup: .github/workflows/comma-device.yaml.

Opt-in: the manager only starts this when a runner has been configured in RUNNER_DIR, so a device without
one never runs it. It is offroad only: going onroad (or the manager shutting down) stops it, and every
runner and job process goes with it, so a build can never run while driving.
"""
import os
import signal
import subprocess
import sys
import time

RUNNER_DIR = os.environ.get("CI_RUNNER_DIR", "/data/actions-runner")
DISABLE_FILE = "disabled"   # touch RUNNER_DIR/disabled to keep a configured runner off
LOG_FILE = "ci_runner.log"
LOG_MAX_BYTES = 5 << 20
RETRY_S = 300.
STOP_GRACE_S = 2.0          # the manager sends SIGKILL 5 s after SIGINT, so finish well before that


def runner_configured() -> bool:
  # cheap: the manager calls this on every loop
  return (os.path.isfile(os.path.join(RUNNER_DIR, ".runner")) and
          os.path.isfile(os.path.join(RUNNER_DIR, "run.sh")) and
          not os.path.exists(os.path.join(RUNNER_DIR, DISABLE_FILE)))


def _runner_pids() -> list[int]:
  """Processes left by the runner: its binaries, its run.sh loop, and job processes working in RUNNER_DIR/_work.
  A shell someone opened in RUNNER_DIR (for example to run config.sh) is not matched."""
  root = os.path.realpath(RUNNER_DIR)
  work = os.path.join(root, "_work") + os.sep
  me = os.getpid()
  pids = []
  for entry in os.listdir("/proc"):
    if not entry.isdigit() or int(entry) == me:
      continue
    try:
      exe = os.path.realpath(f"/proc/{entry}/exe")
      cwd = os.path.realpath(f"/proc/{entry}/cwd")
      with open(f"/proc/{entry}/cmdline", "rb") as f:
        args = f.read().split(b"\0")
    except OSError:
      continue
    loop_script = cwd == root and any(a.endswith((b"run.sh", b"run-helper.sh")) for a in args)
    if exe.startswith(root + os.sep) or (cwd + os.sep).startswith(work) or loop_script:
      pids.append(int(entry))
  return pids


def _descendants(pid: int) -> list[int]:
  children: dict[int, list[int]] = {}
  for entry in os.listdir("/proc"):
    if not entry.isdigit():
      continue
    try:
      with open(f"/proc/{entry}/stat") as f:
        ppid = int(f.read().rsplit(")", 1)[1].split()[1])
      children.setdefault(ppid, []).append(int(entry))
    except (OSError, ValueError, IndexError):
      pass
  out, todo = [], [pid]
  while todo:
    for c in children.get(todo.pop(), []):
      out.append(c)
      todo.append(c)
  return out


def _kill(pids: list[int], sig: int) -> None:
  for pid in pids:
    try:
      os.kill(pid, sig)
    except ProcessLookupError:
      pass


def stop_everything(proc: subprocess.Popen | None) -> None:
  targets = set(_runner_pids())
  if proc is not None and proc.poll() is None:
    targets |= {proc.pid, *_descendants(proc.pid)}
  if not targets:
    return
  _kill(sorted(targets), signal.SIGINT)  # the runner cancels its job on SIGINT
  deadline = time.monotonic() + STOP_GRACE_S
  while time.monotonic() < deadline and any(os.path.exists(f"/proc/{p}") for p in targets):
    time.sleep(0.1)
  if proc is not None:
    targets |= set(_descendants(proc.pid))
  _kill(sorted(targets | set(_runner_pids())), signal.SIGKILL)


def _open_log():
  path = os.path.join(RUNNER_DIR, LOG_FILE)
  if os.path.exists(path) and os.path.getsize(path) > LOG_MAX_BYTES:
    os.replace(path, path + ".1")
  return open(path, "a", buffering=1)


def main() -> int:
  if not runner_configured():
    return 0

  # a previous instance that was SIGKILLed can leave the runner or a job behind
  stop_everything(None)

  home = os.path.join(RUNNER_DIR, "home")
  os.makedirs(home, exist_ok=True)
  # a clean environment: jobs must not inherit openpilot's (PYTHONPATH, venv, params paths)
  env = {
    "HOME": home,
    "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
    "LANG": "C.UTF-8",
    "RUNNER_ALLOW_RUNASROOT": "0",
  }

  proc: subprocess.Popen | None = None

  def on_signal(signum, frame):
    stop_everything(proc)
    sys.exit(0)

  signal.signal(signal.SIGINT, on_signal)
  signal.signal(signal.SIGTERM, on_signal)

  # the manager doesn't restart a process that exits, so start the runner again from here
  while runner_configured():
    with _open_log() as log:
      log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} starting runner\n")
      proc = subprocess.Popen(["./run.sh"], cwd=RUNNER_DIR, env=env, stdout=log, stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, start_new_session=True)
      while proc.poll() is None and runner_configured():
        time.sleep(1)
      if proc.poll() is not None:
        log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} runner exited with {proc.returncode}\n")
    stop_everything(proc)
    # don't spin on a broken setup (expired registration, no network)
    retry_at = time.monotonic() + RETRY_S
    while time.monotonic() < retry_at and runner_configured():
      time.sleep(1)
  return 0


if __name__ == "__main__":
  sys.exit(main())
