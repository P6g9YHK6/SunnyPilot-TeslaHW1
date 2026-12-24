from typing import Any

from openpilot.common.params import Params
from openpilot.selfdrive.controls.lib.can_api.handler import CanApiHandler
from .car_body import CarBodyCache
from .drive_recorder import DriveRecorder


class PitStopBase:
  """State shared by the PitStop mixins. PitStopServer sets all of it in __init__ (server.py); declaring it here
  lets the type checker see it from each mixin. Annotations only, nothing changes at runtime."""
  params: Params
  _can_handler: CanApiHandler
  _running: bool
  _static_version: str
  _boot_slot: Any
  _setting_gates: Any

  # latest values from the subscriber threads (subscribers.py)
  _model_state: Any
  _device_state: Any
  _chestnut_state: Any
  _chestnut_state_valid: Any
  _diag: Any
  _gps_location: Any
  _calibration: Any
  _speed_data: dict
  _cockpit_data: dict
  _cockpit_live: dict | None
  _drive_snapshot: dict | None
  _drive_recorder: DriveRecorder
  _car_body: CarBodyCache
  _is_engaged: bool
  _panda_states: list
  _mads_state: Any

  # navigation.py and tesla.py call each other through these
  def _nav_apply_destination(self, place: dict, source: str = "pitstop") -> dict:
    raise NotImplementedError
  def _nav_current_destination(self) -> dict | None: ...
  def _nav_clear_destination(self, reason: str = "") -> None: ...
  def tesla_send_after_destination(self, place: dict, source: str) -> None: ...
  async def map_search_offline(self, query: str) -> dict:
    raise NotImplementedError
