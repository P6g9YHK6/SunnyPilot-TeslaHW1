import unittest

from openpilot.sunnypilot.mapd.download_supervisor import DownloadSupervisor


class FakeDevice:
  def __init__(self):
    self.pending = True
    self.metered = False
    self.requests = 0
    self.restarts = 0
    self.downloaded, self.total = 0, 0
    self.bytes = 0
    self.now = 0.

  def supervisor(self) -> DownloadSupervisor:
    def request():
      self.requests += 1
      self.downloaded, self.total = 0, 0
    def restart():
      self.restarts += 1
    return DownloadSupervisor(is_pending=lambda: self.pending, set_pending=lambda v: setattr(self, "pending", v),
                              is_metered=lambda: self.metered, request=request, progress=lambda: (self.downloaded, self.total),
                              activity=lambda: (self.downloaded, self.bytes), restart_mapd=restart, log=lambda _: None,
                              clock=lambda: self.now, stall_timeout=120.)


class TestDownloadSupervisor(unittest.TestCase):
  def setUp(self):
    self.d = FakeDevice()
    self.s = self.d.supervisor()

  def step(self, seconds=1., bytes_arrive=False):
    self.d.now += seconds
    if bytes_arrive:
      self.d.bytes += 1
    self.s.update()

  def test_requests_once_and_finishes(self):
    self.step()
    self.assertEqual(1, self.d.requests)
    self.d.total = 6
    for i in range(6):
      self.d.downloaded = i
      self.step(bytes_arrive=True)
    self.assertTrue(self.d.pending)
    self.d.downloaded = 6
    self.step()
    self.assertFalse(self.d.pending)
    self.assertEqual((1, 0), (self.d.requests, self.d.restarts))

  def test_waits_for_unmetered_network(self):
    self.d.metered = True
    for _ in range(5):
      self.step()
    self.assertEqual(0, self.d.requests)
    self.d.metered = False
    self.step()
    self.assertEqual(1, self.d.requests)

  def test_restarts_a_stalled_download(self):
    self.step()
    self.d.total, self.d.downloaded = 6, 2
    self.step(bytes_arrive=True)
    self.step(seconds=100)
    self.assertEqual(0, self.d.restarts)
    self.step(seconds=30)
    self.assertEqual((1, 2), (self.d.restarts, self.d.requests))

  def test_slow_but_moving_download_is_left_alone(self):
    self.step()
    self.d.total = 6
    for _ in range(20):
      self.step(seconds=60, bytes_arrive=True)
    self.assertEqual(0, self.d.restarts)

  def test_resumes_after_reboot(self):
    self.step()
    self.s = self.d.supervisor()  # a reboot: the request is gone, the pending flag is not
    self.step()
    self.assertEqual(2, self.d.requests)

  def test_nothing_pending_does_nothing(self):
    self.d.pending = False
    for _ in range(3):
      self.step()
    self.assertEqual(0, self.d.requests)
