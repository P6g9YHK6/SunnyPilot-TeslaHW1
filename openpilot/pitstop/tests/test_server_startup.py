import subprocess
import unittest
from unittest import mock

from openpilot.pitstop import server


def fake_iptables(fail_add=False):
  calls = []

  def run(cmd, **kwargs):
    calls.append(cmd)
    # deleting a rule that isn't there always fails, adding fails only when asked to
    failed = "-D" in cmd or (fail_add and "-A" in cmd)
    return subprocess.CompletedProcess(cmd, 1 if failed else 0, "", "iptables: No chain/target/match by that name." if failed else "")

  return calls, run


class TestPortRedirect(unittest.TestCase):
  def test_delete_then_add_on_both_chains(self):
    calls, run = fake_iptables()
    with mock.patch.object(server.subprocess, "run", run), mock.patch.object(server.logger, "warning") as warning:
      server._setup_port_redirect()
    self.assertEqual([("-D", "PREROUTING"), ("-A", "PREROUTING"), ("-D", "OUTPUT"), ("-A", "OUTPUT")],
                     [(c[4], c[5]) for c in calls])
    warning.assert_not_called()  # a failed delete is normal on the first start

  def test_failed_add_is_logged(self):
    _, run = fake_iptables(fail_add=True)
    with mock.patch.object(server.subprocess, "run", run), mock.patch.object(server.logger, "warning") as warning:
      server._setup_port_redirect()
    self.assertEqual(2, warning.call_count)
    self.assertIn("No chain/target/match", warning.call_args.args[0])


if __name__ == "__main__":
  unittest.main()
