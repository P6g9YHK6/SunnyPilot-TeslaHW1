import unittest
from unittest import mock

from openpilot.pitstop import server


class TestServeForever(unittest.TestCase):
  def run_with(self, outcomes):
    """outcomes: one per run() call, an exception to raise or None for a clean stop."""
    calls, sleeps = [], []

    def run(app, **kw):
      calls.append(app)
      out = outcomes[len(calls) - 1]
      if out is not None:
        raise out

    with self.assertLogs("pitstop", level="INFO") as logs:
      server.logger.info("start")
      server.serve_forever(lambda: f"app{len(calls)}", run=run, sleep=sleeps.append)
    return calls, sleeps, logs.output

  def test_clean_stop_returns(self):
    calls, sleeps, _ = self.run_with([None])
    self.assertEqual((1, []), (len(calls), sleeps))

  def test_failure_retries_with_growing_wait(self):
    calls, sleeps, _ = self.run_with([OSError("address in use")] * 7 + [None])
    self.assertEqual(8, len(calls))
    self.assertEqual([10, 20, 40, 80, 160, 300, 300], sleeps)

  def test_same_error_logged_once(self):
    _, _, logs = self.run_with([OSError("address in use")] * 5 + [None])
    self.assertEqual(1, sum("trying again" in line for line in logs))

  def test_new_error_logged_again(self):
    _, _, logs = self.run_with([OSError("a"), OSError("a"), ValueError("b"), None])
    self.assertEqual(2, sum("trying again" in line for line in logs))

  def test_app_built_fresh_each_try(self):
    calls, _, _ = self.run_with([OSError("x"), None])
    self.assertEqual(["app0", "app1"], calls)


class TestOptionalStep(unittest.TestCase):
  def test_failure_is_logged_not_raised(self):
    with self.assertLogs("pitstop", level="ERROR") as logs:
      server._optional_step("hotspot rules", mock.Mock(side_effect=RuntimeError("nmcli missing")))
    self.assertIn("hotspot rules failed at startup", logs.output[0])

  def test_passes_arguments(self):
    fn = mock.Mock()
    server._optional_step("x", fn, 1, 2)
    fn.assert_called_once_with(1, 2)


if __name__ == "__main__":
  unittest.main()
