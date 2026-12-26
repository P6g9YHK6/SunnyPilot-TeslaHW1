"""Checks behind pitstop's System Health card. No device imports, so they can be tested anywhere."""
import os
import re

CRITICAL = "critical"
WARNING = "warning"

MODELS_DIR = "openpilot/selfdrive/modeld/models"
LFS_POINTER_PREFIX = b"version https://git-lfs"

# A checkout missing any of these as real files can't boot or draw its UI
REQUIRED_REAL_FILES = (
  "openpilot/common/hardware/comma/updater",
  "openpilot/selfdrive/assets/fonts/Inter-Regular.ttf",
  "openpilot/selfdrive/assets/fonts/unifont.otf",
)
SMALL_MODEL_FILES = tuple(f"{MODELS_DIR}/{f}.pkl" for f in (
  "driving_tinygrad", "dmonitoring_model_tinygrad",
  "driving_warp_1344x760_tinygrad", "driving_warp_1928x1208_tinygrad",
  "dm_warp_1344x760_tinygrad", "dm_warp_1928x1208_tinygrad",
))
BIG_MODEL_FILES = tuple(f"{MODELS_DIR}/{f}.pkl" for f in (
  "big_driving_tinygrad", "big_driving_warp_1344x760_tinygrad", "big_driving_warp_1928x1208_tinygrad",
))

ALTERNATIVE_EXPERIENCE_FLAGS = {
  2: "DISABLE_STOCK_AEB",
  8: "RAISE_LONGITUDINAL_LIMITS_TO_ISO_MAX",
  16: "ALLOW_AEB",
  1024: "ENABLE_MADS",
  2048: "MADS_DISENGAGE_LATERAL_ON_BRAKE",
  4096: "MADS_PAUSE_LATERAL_ON_BRAKE",
}
ENABLE_MADS = 1024


def repo_root() -> str:
  return os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))


def expected_agnos_version(root: str) -> str | None:
  try:
    with open(os.path.join(root, "launch_env.sh")) as f:
      match = re.search(r'AGNOS_VERSION="([^"]+)"', f.read())
  except OSError:
    return None
  return match.group(1) if match else None


def file_state(path: str) -> str:
  """ "ok", "missing", or "pointer" for an LFS file that was never downloaded."""
  try:
    with open(path, "rb") as f:
      return "pointer" if f.read(len(LFS_POINTER_PREFIX)) == LFS_POINTER_PREFIX else "ok"
  except OSError:
    return "missing"


def bad_files(root: str, paths: tuple[str, ...]) -> dict[str, str]:
  states = {p: file_state(os.path.join(root, p)) for p in paths}
  return {p: s for p, s in states.items() if s != "ok"}


def decode_alternative_experience(value: int) -> list[str]:
  return [name for bit, name in ALTERNATIVE_EXPERIENCE_FLAGS.items() if value & bit]


def _problem(severity: str, key: str, text: str) -> dict:
  return {"severity": severity, "key": key, "text": text}


def _file_list(files: dict[str, str]) -> str:
  names = [f"{os.path.basename(p)} ({s})" for p, s in files.items()]
  return ", ".join(names[:4]) + (f" and {len(names) - 4} more" if len(names) > 4 else "")


def _big_model_problem(missing_big: dict, big_model: str | None, big_model_ready: bool, builtin_big_model: bool) -> str | None:
  """Why the external GPU has nothing to run. A model picked on Models replaces the built-in one, whose files then don't matter."""
  if big_model:
    if big_model_ready:
      return None
    return (f"The external GPU is connected, but the file of its model, {big_model}, isn't on the comma. " +
            "Drives use the small model until it is downloaded again on Models.")
  if not builtin_big_model:
    return ("The external GPU is connected, but no big model is selected for it, so drives use the small model. " +
            "Pick a big model on Models to use the GPU.")
  if missing_big:
    return (f"The external GPU is connected, but the built-in big model wasn't downloaded with this build: {_file_list(missing_big)}. " +
            "Drives use the small model. Pick a big model on Models to use the GPU.")
  return None


def find_problems(*, agnos_current: str | None, agnos_expected: str | None, missing_required: dict, missing_small: dict,
                  missing_big: dict, chestnut_present: bool, big_model: str | None, big_model_ready: bool,
                  builtin_big_model: bool, started: bool, pandas: list[dict], processes: list[dict],
                  mads_param: bool, mads_full_expected: bool, mads_limited: bool, alpha_param: bool | None, op_long: bool | None,
                  alpha_available: bool, firmware: dict | None, last_update_exception: str | None,
                  update_failed_count: int) -> list[dict]:
  problems = []

  if agnos_current and agnos_expected and agnos_current != agnos_expected:
    problems.append(_problem(CRITICAL, "agnos", f"AGNOS {agnos_current} is running but this build needs {agnos_expected}. " +
                                                  "The next boot will try to update the OS."))
  if missing_required:
    problems.append(_problem(CRITICAL, "lfs", f"Files this build needs weren't downloaded: {_file_list(missing_required)}. Run git lfs pull."))
  if missing_small:
    problems.append(_problem(CRITICAL, "models", f"Default model files aren't usable: {_file_list(missing_small)}."))
  if chestnut_present and (text := _big_model_problem(missing_big, big_model, big_model_ready, builtin_big_model)):
    problems.append(_problem(WARNING, "big_model", text))

  for panda in pandas:
    if panda.get("heartbeat_lost"):
      problems.append(_problem(CRITICAL, "panda_heartbeat", "Panda lost its heartbeat from the device."))
    if panda.get("faults"):
      problems.append(_problem(WARNING, "panda_faults", f"Panda faults: {', '.join(panda['faults'])}."))
    if started and panda.get("safety_model") in ("silent", "noOutput"):
      problems.append(_problem(WARNING, "panda_safety", f"Onroad but the panda safety mode is {panda['safety_model']}, so it can't actuate."))
    if started and mads_param and not panda.get("alternative_experience", 0) & ENABLE_MADS and panda.get("safety_model") not in ("silent", "noOutput"):
      problems.append(_problem(WARNING, "mads_safety", "MADS is on in settings, but the panda doesn't have it enabled. Restart sunnypilot to apply it."))

  for proc in processes:
    # exit code 0 is a process that finished normally, like updated with updates disabled
    if proc.get("should_run") and not proc.get("running") and proc.get("exit_code"):
      problems.append(_problem(CRITICAL, "process_down", f"{proc['name']} should be running but isn't (last exit code {proc.get('exit_code', 0)})."))

  if mads_param and mads_full_expected and mads_limited:
    problems.append(_problem(WARNING, "mads_limited", "This car should support full MADS, but the saved car params don't show the toggle input. " +
                                                         "It needs a fresh fingerprint: start the car once."))
  if alpha_available and alpha_param is not None and op_long is not None and alpha_param != op_long:
    problems.append(_problem(WARNING, "alpha_long", f"Alpha Longitudinal is {'on' if alpha_param else 'off'} " +
                                                       f"but the car is running with it {'on' if op_long else 'off'}. It applies after a restart."))
  if firmware and (firmware.get("mismatch") or firmware.get("failed")):
    state = "failed to flash" if firmware.get("failed") else "is out of date"
    problems.append(_problem(CRITICAL if firmware.get("failed") else WARNING, "gpu_firmware",
                             f"Chestnut firmware {firmware.get('detected_version')} {state} (needs {firmware.get('expected_version')}). " +
                             "It flashes while offroad, and the big model won't load until then."))
  if last_update_exception:
    problems.append(_problem(WARNING, "update_exception", f"Last update failed: {last_update_exception[:200]}"))
  elif update_failed_count:
    problems.append(_problem(WARNING, "update_failed", f"{update_failed_count} failed update checks in a row."))

  return sorted(problems, key=lambda p: p["severity"] != CRITICAL)
