import os
import tempfile
import unittest
from typing import Any

from openpilot.pitstop import health


def problems(**overrides):
  args: dict[str, Any] = {"agnos_current": "19.9", "agnos_expected": "19.9", "missing_required": {}, "missing_small": {}, "missing_big": {},
          "chestnut_present": False, "big_model": None, "big_model_ready": False, "builtin_big_model": False,
          "started": False, "pandas": [], "processes": [], "mads_param": False, "mads_full_expected": False, "mads_limited": False, "alpha_param": None,
          "op_long": None, "alpha_available": False, "firmware": None, "last_update_exception": None, "update_failed_count": 0}
  return {p["key"]: p for p in health.find_problems(**{**args, **overrides})}


class TestFiles(unittest.TestCase):
  def test_file_state(self):
    with tempfile.TemporaryDirectory() as d:
      pointer, real = os.path.join(d, "pointer"), os.path.join(d, "real")
      with open(pointer, "wb") as f:
        f.write(b"version https://git-lfs.github.com/spec/v1\noid sha256:abc\nsize 1\n")
      with open(real, "wb") as f:
        f.write(b"\x7fELF real file")
      self.assertEqual("pointer", health.file_state(pointer))
      self.assertEqual("ok", health.file_state(real))
      self.assertEqual("missing", health.file_state(os.path.join(d, "nope")))
      self.assertEqual({"pointer": "pointer", "nope": "missing"}, health.bad_files(d, ("pointer", "real", "nope")))

  def test_expected_agnos_version(self):
    with tempfile.TemporaryDirectory() as d:
      with open(os.path.join(d, "launch_env.sh"), "w") as f:
        f.write('if [ -z "$AGNOS_VERSION" ]; then\n  export AGNOS_VERSION="19.9"\nfi\n')
      self.assertEqual("19.9", health.expected_agnos_version(d))
      self.assertIsNone(health.expected_agnos_version(os.path.join(d, "nope")))


class TestProblems(unittest.TestCase):
  def test_healthy_has_no_problems(self):
    self.assertEqual({}, problems())

  def test_agnos_mismatch(self):
    self.assertEqual(health.CRITICAL, problems(agnos_current="19.7")["agnos"]["severity"])

  def test_critical_sorted_first(self):
    found = health.find_problems(agnos_current="1", agnos_expected="1", missing_required={"a": "pointer"}, missing_small={}, missing_big={},
                                 chestnut_present=False, big_model=None, big_model_ready=False, builtin_big_model=False,
                                 started=False, pandas=[], processes=[], mads_param=False, mads_full_expected=False, mads_limited=False, alpha_param=True,
                                 op_long=False, alpha_available=True, firmware=None, last_update_exception=None, update_failed_count=0)
    self.assertEqual(["lfs", "alpha_long"], [p["key"] for p in found])

  def test_big_model_only_matters_with_chestnut(self):
    assert "big_model" not in problems(missing_big={"x": "pointer"})
    assert "no big model is selected" in problems(missing_big={"x": "pointer"}, chestnut_present=True)["big_model"]["text"]

  def test_a_downloaded_big_model_needs_no_built_in_one(self):
    picked = {"missing_big": {"x": "pointer"}, "chestnut_present": True, "big_model": "Light Speed 2"}
    assert "big_model" not in problems(**picked, big_model_ready=True)
    assert "Light Speed 2" in problems(**picked, big_model_ready=False)["big_model"]["text"]

  def test_built_in_big_model_files(self):
    assert "x (pointer)" in problems(missing_big={"x": "pointer"}, chestnut_present=True, builtin_big_model=True)["big_model"]["text"]
    assert "big_model" not in problems(chestnut_present=True, builtin_big_model=True)

  def test_process_down(self):
    down = {"name": "modeld", "should_run": True, "running": False, "exit_code": 1}
    assert "modeld" in problems(processes=[down])["process_down"]["text"]
    self.assertEqual({}, problems(processes=[{**down, "should_run": False}]))
    self.assertEqual({}, problems(processes=[{**down, "exit_code": 0}]))

  def test_panda_safety_only_flagged_onroad(self):
    panda = {"safety_model": "silent", "alternative_experience": 0}
    self.assertEqual({}, problems(pandas=[panda]))
    assert "panda_safety" in problems(pandas=[panda], started=True)

  def test_mads_not_in_panda(self):
    panda = {"safety_model": "teslaLegacy", "alternative_experience": 0}
    assert "mads_safety" in problems(pandas=[panda], started=True, mads_param=True)
    self.assertEqual({}, problems(pandas=[{**panda, "alternative_experience": 1024}], started=True, mads_param=True))

  def test_alpha_mismatch(self):
    assert "alpha_long" in problems(alpha_available=True, alpha_param=False, op_long=True)
    self.assertEqual({}, problems(alpha_available=True, alpha_param=True, op_long=True))

  def test_gpu_firmware(self):
    fw = {"mismatch": True, "failed": False, "detected_version": "a", "expected_version": "b"}
    self.assertEqual(health.WARNING, problems(firmware=fw)["gpu_firmware"]["severity"])
    self.assertEqual(health.CRITICAL, problems(firmware={**fw, "failed": True})["gpu_firmware"]["severity"])

  def test_decode_alternative_experience(self):
    self.assertEqual(["ENABLE_MADS", "MADS_DISENGAGE_LATERAL_ON_BRAKE"], health.decode_alternative_experience(3072))


if __name__ == "__main__":
  unittest.main()


class TestErrorMiddleware(unittest.TestCase):
  def test_api_crash_becomes_readable_json(self):
    import asyncio
    import json
    from aiohttp.test_utils import make_mocked_request
    from openpilot.pitstop.server import access_log_middleware

    async def broken(request):
      raise NameError("name 'Paths' is not defined")

    resp = asyncio.run(access_log_middleware(make_mocked_request("GET", "/api/storage"), broken))
    assert resp.status == 500
    body = json.loads(resp.body)
    assert body["error"] == "NameError: name 'Paths' is not defined"
    assert body["path"] == "/api/storage"

  def test_non_api_crash_still_raises(self):
    import asyncio
    from aiohttp.test_utils import make_mocked_request
    from openpilot.pitstop.server import access_log_middleware

    async def broken(request):
      raise RuntimeError("boom")

    with self.assertRaises(RuntimeError):
      asyncio.run(access_log_middleware(make_mocked_request("GET", "/"), broken))
