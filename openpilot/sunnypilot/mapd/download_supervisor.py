"""
Keeps an offline map download going until it finishes.

mapd's downloader has no stall timeout: when a transfer stops mid-file it waits forever, and the request
only lives in memory params, so a reboot loses it and leaves partial map data behind. This persists the
request, waits for an unmetered network, and restarts mapd and re-requests when nothing has moved for a while.
"""
import time
from collections.abc import Callable
from dataclasses import dataclass, field

STALL_TIMEOUT_S = 120.


@dataclass
class DownloadSupervisor:
  is_pending: Callable[[], bool]       # a download was asked for and hasn't finished (survives reboots)
  set_pending: Callable[[bool], None]
  is_metered: Callable[[], bool]
  request: Callable[[], None]          # hands the download to mapd, and resets its progress
  progress: Callable[[], tuple[int, int]]  # (downloaded_files, total_files)
  activity: Callable[[], object]       # anything that changes while bytes arrive
  restart_mapd: Callable[[], None]
  log: Callable[[str], None] = print
  clock: Callable[[], float] = time.monotonic
  stall_timeout: float = STALL_TIMEOUT_S

  requested: bool = field(default=False, init=False)
  last_activity: object = field(default=None, init=False)
  last_change: float = field(default=0., init=False)
  restarts: int = field(default=0, init=False)

  def _start(self) -> None:
    self.request()
    self.requested = True
    self.last_activity = self.activity()
    self.last_change = self.clock()

  def update(self) -> None:
    if not self.is_pending():
      self.requested = False
      return

    if not self.requested:
      if self.is_metered():
        return  # map downloads are large, wait for wifi
      self.log("mapd: requesting map download")
      self._start()
      return

    downloaded, total = self.progress()
    if total > 0 and downloaded >= total:
      self.log(f"mapd: map download finished ({total} files)")
      self.set_pending(False)
      self.requested = False
      return

    activity = self.activity()
    if activity != self.last_activity:
      self.last_activity = activity
      self.last_change = self.clock()
    elif self.clock() - self.last_change > self.stall_timeout:
      self.restarts += 1
      self.log(f"mapd: map download stalled for {self.stall_timeout:.0f}s at {downloaded}/{total} files, restarting mapd (#{self.restarts})")
      self.restart_mapd()
      self._start()
