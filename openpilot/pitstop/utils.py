import hashlib
import json
import logging
import os

from openpilot.common.params import ParamKeyType

from .constants import STATIC_DIR
from .base import PitStopBase

logger = logging.getLogger("pitstop")


class UtilMixin(PitStopBase):

  @staticmethod
  def _hash_static():
    h = hashlib.md5()
    for root, dirs, files in os.walk(STATIC_DIR):
      dirs.sort()
      for f in sorted(files):
        if f.endswith(('.js', '.html', '.css')):
          with open(os.path.join(root, f), 'rb') as fh:
            h.update(fh.read())
    return h.hexdigest()[:8]

  @staticmethod
  def _param_to_str(raw) -> str:
    if isinstance(raw, bool):
      return "1" if raw else "0"
    if isinstance(raw, bytes):
      return raw.decode("utf-8", errors="replace")
    if isinstance(raw, (int, float)):
      return str(raw)
    if isinstance(raw, (dict, list)):
      return json.dumps(raw)
    return str(raw) if raw is not None else ""

  def _smart_put(self, key: str, str_value: str):
    """Store a value sent as text with the param's declared type, the way sunnylink's saveParams does."""
    try:
      ptype = self.params.get_type(key)
    except Exception as e:
      raise ValueError(f"Unknown param '{key}'") from e

    sv = str(str_value)
    # an empty value means back to default, e.g. the Default option of TorqueControlTune
    if sv == "" and ptype in (ParamKeyType.FLOAT, ParamKeyType.INT, ParamKeyType.BOOL):
      self.params.remove(key)
      logger.debug(f"[PARAM] {key} -> removed")
    elif ptype == ParamKeyType.BOOL:
      self.params.put_bool(key, sv.lower() in ("1", "true", "yes", "on"))
    elif ptype == ParamKeyType.INT:
      self.params.put(key, int(float(sv)))
    elif ptype == ParamKeyType.FLOAT:
      self.params.put(key, float(sv))
    elif ptype == ParamKeyType.JSON:
      self.params.put(key, json.loads(sv))
    elif ptype == ParamKeyType.BYTES:
      self.params.put(key, sv.encode("utf-8"))
    else:
      self.params.put(key, sv)
    self._bump_params_version()

  def _bump_params_version(self) -> None:
    """sunnylink's saveParams bumps this so its app notices changed settings; do the same for changes made here."""
    try:
      self.params.put("ParamsVersion", int(self.params.get("ParamsVersion") or 0) + 1)
    except Exception:
      logger.debug("ParamsVersion not bumped", exc_info=True)

  def _setting_default(self, key: str) -> str | None:
    """What a setting reads when it was never written: the declared default, off for a toggle without one."""
    raw = self.params.get_default_value(key)
    if raw is None and self.params.get_type(key) == ParamKeyType.BOOL:
      raw = False
    return None if raw is None else self._param_to_str(raw)

  def _setting_value(self, key: str) -> str | None:
    """A setting as the settings page shows it: the stored value, else the default (as sunnylink's getParams)."""
    raw = self.params.get(key)
    if raw is None:
      raw = self.params.get_default_value(key)
    return None if raw is None else self._param_to_str(raw)
