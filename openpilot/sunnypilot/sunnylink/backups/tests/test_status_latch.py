import asyncio
import unittest
from unittest import mock

from openpilot.cereal import custom
from openpilot.sunnypilot.sunnylink.backups import manager as backup_manager

Status = custom.BackupManagerSP.Status


class Stop(BaseException):
  pass


class FakeParams:
  def __init__(self, values):
    self.values = dict(values)

  def get_bool(self, key):
    return bool(self.values.get(key))

  def get(self, key):
    return self.values.get(key)

  def remove(self, key):
    self.values.pop(key, None)


def run_loops(requests_per_loop, restore_ok=True):
  """Runs main_thread for one loop per entry; each entry is the params set before that loop."""
  m = backup_manager.BackupManagerSP.__new__(backup_manager.BackupManagerSP)
  m.backup_status = m.restore_status = Status.idle
  m.progress, m.operation, m.last_error = 0.0, None, ""
  fake = FakeParams({})
  m.params = fake  # ty: ignore[invalid-assignment]
  sent = []
  m._report_status = lambda: sent.append((m.backup_status, m.restore_status))

  async def create_backup():
    m.backup_status = Status.completed
    return True

  async def restore_backup(version=None):
    m.restore_status = Status.completed if restore_ok else Status.failed
    return restore_ok

  m.create_backup, m.restore_backup = create_backup, restore_backup
  loops = iter(requests_per_loop)
  fake.values.update(next(loops))

  def keep_time():
    try:
      fake.values.update(next(loops))
    except StopIteration:
      raise Stop from None

  with mock.patch.object(backup_manager, "Ratekeeper") as rk:
    rk.return_value.keep_time.side_effect = keep_time
    try:
      asyncio.run(m.main_thread())
    except Stop:
      pass
  return sent, fake.values


class TestStatusLatch(unittest.TestCase):
  def test_completed_restore_stays_completed(self):
    sent, params = run_loops([{"BackupManager_RestoreVersion": "latest"}, {}, {}])
    self.assertEqual([Status.completed] * 3, [r for _, r in sent])
    self.assertNotIn("BackupManager_RestoreVersion", params)

  def test_failed_restore_stays_failed(self):
    # an idle reset after a failure used to read as a success in the UI
    sent, _ = run_loops([{"BackupManager_RestoreVersion": "latest"}, {}, {}], restore_ok=False)
    self.assertEqual([Status.failed] * 3, [r for _, r in sent])

  def test_backup_stays_completed(self):
    sent, params = run_loops([{"BackupManager_CreateBackup": True}, {}])
    self.assertEqual([Status.completed] * 2, [b for b, _ in sent])
    self.assertNotIn("BackupManager_CreateBackup", params)


if __name__ == "__main__":
  unittest.main()
