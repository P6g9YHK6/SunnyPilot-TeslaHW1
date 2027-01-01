import asyncio
import ast
import re
import datetime
import json
import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from aiohttp import web

from openpilot.common.hardware.hw import Paths
from openpilot.common.hardware.usb import (CHESTNUT_SLOW_USB_MBPS, CHESTNUT_USABLE_STATES, ChestnutState, CHESTNUT_STATE_LABELS,
                                            get_chestnut_hardware_state, get_usb_state, is_chestnut_usb_id)
from openpilot.common.params import ParamKeyFlag, ParamKeyType, UnknownKeyName
from openpilot.common.version import get_build_metadata
from openpilot.selfdrive.modeld.helpers import chestnut_compiled
from openpilot.system.hardware.chestnut.status import GPU_TEMP_LIMIT, MEMORY_TEMP_LIMIT, TEMP_HYSTERESIS
from openpilot.sunnypilot.sunnylink.capabilities import generate_capabilities
from . import health
from .fathership import PARAM_KEY as HOTSPOT_TESLA_KEY, apply_hotspot_rules, hotspot_enabled
from .hotspot import (GATEWAY_KEY as HOTSPOT_GATEWAY_KEY, get_hotspot, hotspot_active, in_background, restart_hotspot, set_hotspot_active, set_hotspot_gateway,
                      set_hotspot_password)
from .extra_settings import get_wifi_metered, pitstop_schema, set_wifi_metered
from .setting_gates import QUICKBOOT_KEY, collect_setting_gates, debug_modes_to_clear, write_block_reason
from openpilot.pitstop.schema import generate_openapi_schema
from openpilot.cereal import custom, messaging
from opendbc.car.structs import car

from .constants import STATIC_DIR, PITSTOP_DATA_DIR, BACKUP_DIR_NAME, EXTERNAL_PORT, PREBUILT_PATH
from .logs import LogMixin
from .models import chestnut_has_model, selected_chestnut_model
from .utils import UtilMixin

logger = logging.getLogger("pitstop")

SWAGGER_HTML = """<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <title>PitStop API Docs</title>
  <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist/swagger-ui.css">
  <style>body{margin:0}</style>
</head>
<body>
<div id="swagger-ui"></div>
<script src="https://unpkg.com/swagger-ui-dist/swagger-ui-bundle.js"></script>
<script>
SwaggerUIBundle({
  url: "/openapi.json",
  dom_id: "#swagger-ui",
  presets: [SwaggerUIBundle.presets.apis, SwaggerUIBundle.SwaggerUIStandalonePreset],
  layout: "BaseLayout",
  deepLinking: true,
})
</script>
</body>
</html>"""



def mask_secret(value: str) -> str:
  """First and last character only, so the full password never leaves the device."""
  return "*" * len(value) if len(value) <= 2 else value[0] + "*" * (len(value) - 2) + value[-1]

# how the manager starts PitStop (system/manager/process.py launcher)
RESTART_ARGS = [sys.executable, "-c", "from openpilot.system.manager.process import launcher; launcher('openpilot.pitstop.server', 'pitstop')"]


def restart_in_place() -> None:
  """Start PitStop over in the same process: the manager starts each process once and never again after it exits,
  so an exit would leave PitStop down until a reboot. Same PID, so the manager still sees it running."""
  time.sleep(0.5)  # let the reply leave first
  logging.shutdown()
  os.execv(sys.executable, RESTART_ARGS)


class HandlerMixin(LogMixin, UtilMixin):

  async def handle_diag(self, request):
    if self._diag is None:
      return web.json_response({"error": "no diag data"}, status=503)
    return web.json_response(self._diag)

  def _car_params_summary(self) -> dict:
    summary = {"fingerprint": None, "op_long": None, "pcm_cruise": None, "alpha_available": False, "flags_sp": 0, "safety_param_sp": 0}
    try:
      raw = self.params.get("CarParamsPersistent")
      if raw is not None:
        CP = messaging.log_from_bytes(raw, car.CarParams)
        summary.update(fingerprint=str(CP.carFingerprint), op_long=bool(CP.openpilotLongitudinalControl), pcm_cruise=bool(CP.pcmCruise),
                       alpha_available=bool(CP.alphaLongitudinalAvailable))
      raw_sp = self.params.get("CarParamsSPPersistent")
      if raw_sp is not None:
        CP_SP = messaging.log_from_bytes(raw_sp, custom.CarParamsSP)
        summary.update(flags_sp=int(CP_SP.flags), safety_param_sp=int(CP_SP.safetyParam))
    except Exception:
      logger.exception("failed to read car params")
    return summary

  async def handle_health(self, request):
    # abctl, the USB scan and file checks: off the event loop so a slow call can't stall every other request
    return await asyncio.get_running_loop().run_in_executor(None, self._health_response)

  def _health_response(self):
    root = health.repo_root()
    p = self.params
    def text(key):
      try:
        value = p.get(key)
      except UnknownKeyName:
        return None
      return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value

    try:
      with open("/VERSION") as f:
        agnos_current = f.read().strip()
    except OSError:
      agnos_current = None
    agnos_expected = health.expected_agnos_version(root)
    if self._boot_slot is None:
      try:
        self._boot_slot = subprocess.run(["abctl", "--boot_slot"], capture_output=True, text=True, timeout=2).stdout.strip()
      except (OSError, subprocess.SubprocessError):
        self._boot_slot = ""

    missing_required = health.bad_files(root, health.REQUIRED_REAL_FILES)
    missing_small = health.bad_files(root, health.SMALL_MODEL_FILES)
    missing_big = health.bad_files(root, health.BIG_MODEL_FILES)

    big_model, big_model_ready = selected_chestnut_model(p)

    usb_state = get_usb_state()
    chestnut_seen = any(is_chestnut_usb_id(d["vendorId"], d["productId"], include_bootloader=True) for d in usb_state)
    try:
      firmware = json.loads(p.get("ChestnutFlashStatus") or "null")
    except (ValueError, TypeError):
      firmware = None

    car_params = self._car_params_summary()
    caps = generate_capabilities(p)
    mads_param = p.get_bool("Mads")
    alpha_param = p.get_bool("AlphaLongitudinalEnabled")
    processes = (self._diag or {}).get("processes", [])
    started = not p.get_bool("IsOffroad")
    pandas = [{**ps, "alternative_experience_flags": health.decode_alternative_experience(ps["alternative_experience"])} for ps in self._panda_states]

    problems = health.find_problems(
      agnos_current=agnos_current, agnos_expected=agnos_expected, missing_required=missing_required, missing_small=missing_small,
      missing_big=missing_big, chestnut_present=chestnut_seen, big_model=big_model, big_model_ready=big_model_ready,
      builtin_big_model=chestnut_compiled(), started=started, pandas=pandas, processes=processes,
      mads_param=mads_param, mads_full_expected=bool(car_params["fingerprint"] and "HW1" in car_params["fingerprint"]),
      mads_limited=not caps.get("tesla_mads_stalk"), alpha_param=alpha_param if car_params["alpha_available"] else None,
      op_long=car_params["op_long"], alpha_available=car_params["alpha_available"], firmware=firmware,
      last_update_exception=text("LastUpdateException"), update_failed_count=int(p.get("UpdateFailedCount") or 0),
    )

    checkout = "/data/openpilot"
    return web.json_response({
      "problems": problems,
      "system": {
        "agnos_current": agnos_current, "agnos_expected": agnos_expected, "boot_slot": self._boot_slot,
        "checkout": root, "checkout_is_symlink": os.path.islink(checkout),
        "prebuilt": os.path.exists(PREBUILT_PATH), "disable_updates": p.get_bool("DisableUpdates"),
        "started": started, "last_manager_exit": text("LastManagerExitReason"), "last_power_drop": text("LastPowerDropDetected"),
        "exited_processes": [{"name": x["name"], "exit_code": x["exit_code"]} for x in processes if x.get("exit_code")],
      },
      "pandas": pandas,
      "mads": {
        **(self._mads_state or {}), "setting_on": mads_param, "steering_mode": p.get("MadsSteeringMode", return_default=True),
        "unified_engagement": p.get_bool("MadsUnifiedEngagementMode"), "stalk_toggle": bool(caps.get("tesla_mads_stalk")),
      },
      "car": {**car_params, "alpha_setting": alpha_param},
      "files": {"required": missing_required, "small_model": missing_small, "big_model": missing_big},
    })

  async def handle_gps(self, request):
    g = self._gps_location
    if g is None:
      return web.json_response({"error": "no gps fix"}, status=503)
    return web.json_response({
      "latitude": g.latitude, "longitude": g.longitude, "altitude": g.altitude,
      "speed": g.speed, "bearing": g.bearingDeg, "accuracy": g.horizontalAccuracy,
      "vertical_accuracy": g.verticalAccuracy, "bearing_accuracy": g.bearingAccuracyDeg,
      "speed_accuracy": g.speedAccuracy, "has_fix": g.hasFix,
      "satellites": g.satelliteCount, "source": str(g.source).split('.')[-1],
    })

  async def handle_calibration(self, request):
    if self._calibration is None:
      return web.json_response({"error": "no calibration data"}, status=503)
    return web.json_response(self._calibration)

  async def handle_wifi_metered(self, request):
    loop = asyncio.get_running_loop()
    try:
      if request.method == "PUT":
        try:
          value = str((await request.json()).get("value", ""))
        except Exception:
          raise web.HTTPBadRequest(text="Invalid JSON") from None
        result = await loop.run_in_executor(None, set_wifi_metered, value)
      else:
        result = await loop.run_in_executor(None, get_wifi_metered)
    except ValueError as e:
      raise web.HTTPBadRequest(text=str(e)) from None
    except LookupError as e:
      raise web.HTTPConflict(text=str(e)) from None
    except (OSError, subprocess.SubprocessError) as e:
      raise web.HTTPInternalServerError(text=f"nmcli failed: {e}") from None
    return web.json_response(result)

  async def handle_hotspot(self, request):
    loop = asyncio.get_running_loop()
    pending = None
    try:
      if request.method == "PUT":
        try:
          body = await request.json()
        except Exception:
          raise web.HTTPBadRequest(text="Invalid JSON") from None
        if not isinstance(body, dict):
          raise web.HTTPBadRequest(text="Expected a JSON object")
        pending = await self._update_hotspot(body)
      result = await loop.run_in_executor(None, get_hotspot)
    except ValueError as e:
      raise web.HTTPBadRequest(text=str(e)) from None
    except (OSError, subprocess.SubprocessError) as e:
      raise web.HTTPInternalServerError(text=f"nmcli failed: {e}") from None
    result["tesla_online"] = hotspot_enabled(self.params)
    result["pending"] = pending
    return web.json_response(result)

  async def _update_hotspot(self, body: dict) -> str | None:
    """Apply a PUT: everything is checked before anything changes. Returns what is still happening in the background."""
    for key, kind in (("active", bool), ("tesla_online", bool), ("password", str), ("gateway", str)):
      if key in body and not isinstance(body[key], kind):
        raise web.HTTPBadRequest(text=f"'{key}' must be {'boolean' if kind is bool else 'a string'}")
    if body.get("active") is True and not self.params.get_bool("IsOffroad"):
      raise web.HTTPConflict(text="Can't turn the hotspot on while driving, it drops the device's Wi-Fi")
    if "tesla_online" in body:
      self._check_setting_write(HOTSPOT_TESLA_KEY)

    loop = asyncio.get_running_loop()
    if "password" in body:
      await loop.run_in_executor(None, set_hotspot_password, body["password"])
    if "gateway" in body:
      gateway = body["gateway"].strip()
      await loop.run_in_executor(None, set_hotspot_gateway, gateway)
      self.params.put(HOTSPOT_GATEWAY_KEY, gateway)
    if "tesla_online" in body:
      self._apply_setting_side_effects(HOTSPOT_TESLA_KEY, body["tesla_online"])
      self.params.put_bool(HOTSPOT_TESLA_KEY, body["tesla_online"])
      self._bump_params_version()
    elif "gateway" in body:
      await loop.run_in_executor(None, apply_hotspot_rules, hotspot_enabled(self.params))

    if "active" in body:
      in_background(set_hotspot_active, body["active"])
      return "starting" if body["active"] else "stopping"
    if ("password" in body or "gateway" in body) and await loop.run_in_executor(None, hotspot_active):
      in_background(restart_hotspot)
      return "restarting"
    return None

  async def handle_network(self, request):
    # ip and nmcli, up to 3 s each: off the event loop so a slow call can't stall every other request
    return await asyncio.get_running_loop().run_in_executor(None, self._network_response)

  def _network_response(self):
    ds = self._device_state
    if ds is None:
      return web.json_response({"error": "no device state"}, status=503)
    result = {
      "type": str(ds.networkType).split('.')[-1],
      "strength": str(ds.networkStrength).split('.')[-1],
      "metered": bool(ds.networkMetered),
    }
    try:
      ni = ds.networkInfo
      result["tech"] = str(ni.technology) if ni.technology else None
      result["net_state"] = str(ni.state) if ni.state else None
    except Exception:
      pass
    try:
      ns = ds.networkStats
      result["wwanTx"] = ns.wwanTx
      result["wwanRx"] = ns.wwanRx
    except Exception:
      pass
    try:
      ping_ns = ds.lastAthenaPingTime
      if ping_ns:
        result["last_athena_ping"] = max(0, int((time.monotonic_ns() - ping_ns) / 1_000_000_000))
    except Exception:
      pass
    try:
      ip_out = subprocess.run(["ip", "-4", "addr", "show", "scope", "global"], capture_output=True, text=True, timeout=3)
      for line in ip_out.stdout.split('\n'):
        parts = line.strip().split()
        if parts and parts[0] == 'inet':
          result["device_ip"] = parts[1].split('/')[0]
          break
    except Exception:
      pass
    try:
      gw_out = subprocess.run(["ip", "route", "show", "default"], capture_output=True, text=True, timeout=3)
      for line in gw_out.stdout.split('\n'):
        parts = line.strip().split()
        if len(parts) >= 3:
          result["gateway"] = parts[2]
          break
    except Exception:
      pass
    if mac := self._sysfs_read("/sys/class/net/wlan0/address"):
      result["mac"] = mac
    hotspot = {"active": False}
    try:
      hotspot["active"] = hotspot_active()
    except (OSError, subprocess.SubprocessError):
      pass
    if hotspot["active"]:
      try:
        info = get_hotspot()
        hotspot.update(ssid=info["ssid"], password=mask_secret(info["password"]), gateway=info["gateway"], clients=info["clients"])
      except (OSError, subprocess.SubprocessError):
        pass
    result["hotspot"] = hotspot
    return web.json_response(result)

  async def handle_sunnylink(self, request):
    def _gp(key):
      v = self.params.get(key)
      return v.decode() if isinstance(v, bytes) else v
    enabled = self.params.get_bool("SunnylinkEnabled")
    dongle_id = _gp("SunnylinkDongleId")
    registered = bool(dongle_id)
    last_ping = self.params.get("LastSunnylinkPingTime")
    temp_fault = self.params.get_bool("SunnylinkTempFault")
    online = False
    if last_ping is not None:
      try:
        last_ping_ns = int(last_ping)
        online = (time.time_ns() - last_ping_ns) < 80_000_000_000
      except (ValueError, AttributeError, OverflowError):
        pass
    return web.json_response({
      "enabled": enabled, "registered": registered, "dongle_id": dongle_id,
      "online": online, "temp_fault": temp_fault,
      "ready": enabled and registered and not temp_fault,
    })

  async def handle_storage(self, request):
    def _usage(path):
      try:
        s = os.statvfs(path)
        total = s.f_frsize * s.f_blocks
        free = s.f_frsize * s.f_bfree
        used = total - free
        return {"total": total, "used": used, "free": free,
                "pct": round(used / total * 100, 1) if total else 0}
      except Exception:
        return None
    return web.json_response({
      "root": _usage("/"), "data": _usage("/data") if os.path.isdir("/data") else None,
      "logs": _usage(Paths.log_root()), "models": _usage(Paths.model_root()),
      "crashes": _usage(Paths.crash_log_root()),
    })

  async def handle_speeds(self, request):
    if self._speed_data is None:
      return web.json_response({"error": "no speed data"}, status=503)
    return web.json_response(self._speed_data)

  async def handle_cockpit_live(self, request):
    """The Cockpit's instruments and the current drive's graphs. ?drive=<id>&since=<s> returns only newer samples;
    without them (or for another drive) the whole drive, thinned to about ?max= points."""
    q = request.query
    try:
      drive = int(q["drive"]) if "drive" in q else None
      since = float(q["since"]) if "since" in q else None
      max_points = min(max(int(q.get("max", 1500)), 100), 5000)
    except ValueError:
      raise web.HTTPBadRequest(text="drive, since and max must be numbers") from None
    loop = asyncio.get_running_loop()
    rec = await loop.run_in_executor(None, self._drive_recorder.query, drive, since, max_points)
    return web.json_response({"live": self._cockpit_live, "recording": rec})

  async def handle_cockpit(self, request):
    if self._cockpit_data is None:
      return web.json_response({"error": "no cockpit data"}, status=503)
    return web.json_response(self._cockpit_data)

  async def handle_telemetry(self, request):
    ds = self._device_state
    car_info = {"brand": None, "fingerprint": None, "vin": None}
    try:
      raw = self.params.get("CarParamsPersistent")
      if raw is not None:
        CP = messaging.log_from_bytes(raw, car.CarParams)
        car_info = {"brand": str(CP.brand) or None, "fingerprint": str(CP.carFingerprint) or None, "vin": str(CP.carVin) or None}
    except Exception:
      logger.exception("failed to read car params")
    ego = (self._speed_data or {}).get("ego") or {}
    try:
      net_type = str(ds.networkType).split('.')[-1] if ds is not None else None
    except Exception:
      net_type = None
    try:
      thermal = str(ds.thermalStatus).split('.')[-1] if ds is not None else None
    except Exception:
      thermal = None
    return web.json_response({
      "ignition": bool(ds.started) if ds is not None else None,
      "started": bool(ds.started) if ds is not None else None,
      "car": car_info,
      "motion": {"speed_ms": ego.get("speed"), "standstill": ego.get("standstill")},
      "device": {
        "temp_c": float(ds.maxTempC) if ds is not None else None,
        "memory_pct": float(ds.memoryUsagePercent) if ds is not None else None,
        "cpu_pct": float(ds.cpuUsagePercent[0]) if ds is not None and len(ds.cpuUsagePercent) > 0 else None,
        "free_space_pct": float(ds.freeSpacePercent) if ds is not None else None,
        "network_type": net_type, "thermal_status": thermal,
      },
    })

  @staticmethod
  def _sysfs_read(path):
    try:
      with open(path) as f:
        return f.read().strip()
    except Exception:
      return None

  @staticmethod
  def _sysfs_int(path):
    val = HandlerMixin._sysfs_read(path)
    try:
      return int(val.split()[0]) if val else None
    except Exception:
      return None

  @staticmethod
  def _chestnut_usb_state(usb_state: list[dict]):
    firmware = [d for d in usb_state if is_chestnut_usb_id(d["vendorId"], d["productId"])]
    if not firmware:
      return None
    device = next((d for d in firmware if d["speedMbps"]), firmware[0])
    speed = device["speedMbps"]
    return {
      "present": True,
      "speed_mbps": speed,
      "slow": len(firmware) == 1 and speed < CHESTNUT_SLOW_USB_MBPS,
      "usb3_lane": device.get("usb3Lane", "unknown"),
      "link_error_count": device.get("linkErrorCount", 0),
      "product": device.get("product", ""),
    }

  @staticmethod
  def _chestnut_temp_level(temp: float, limit: float, overheated_latched: bool) -> str:
    eff_limit = limit - (TEMP_HYSTERESIS if overheated_latched else 0.)
    if temp >= eff_limit:
      return "critical"
    if temp >= eff_limit - 10.:
      return "warn"
    return "ok"

  _CHESTNUT_ALERT_KEYS = (
    "Offroad_ChestnutBranch", "Offroad_ChestnutNotDetected", "Offroad_ChestnutOverheated",
    "Offroad_ChestnutPcieUnavailable", "Offroad_ChestnutModelError",
    "Offroad_ChestnutUpdateFailed", "Offroad_ChestnutUsbSlow",
  )

  def _chestnut_offroad_alerts(self) -> list[dict]:
    """Offroad alert text from ChestnutStatus.update(). These are JSON params, so Params.get()
    already decodes them, unlike the STRING param ChestnutFlashStatus below."""
    alerts = []
    for key in self._CHESTNUT_ALERT_KEYS:
      a = self.params.get(key)
      if not isinstance(a, dict):
        continue
      text = a.get("text", "")
      extra = a.get("extra") or ""
      alerts.append({"key": key, "text": text.replace("%1", extra) if extra else text, "severity": a.get("severity", 0)})
    return alerts

  async def handle_gpu(self, request):
    # sysfs reads and the USB scan: off the event loop so a slow call can't stall every other request
    return await asyncio.get_running_loop().run_in_executor(None, self._gpu_response)

  def _gpu_response(self):
    ds = self._device_state
    kgsl = "/sys/class/kgsl/kgsl-3d0"

    present = os.path.exists("/dev/dri/renderD128") or os.path.exists("/dev/kgsl-3d0") or os.path.isdir(kgsl)

    model = self._sysfs_read(f"{kgsl}/gpu_model")
    clock_mhz = self._sysfs_int(f"{kgsl}/clock_mhz")
    max_clock_mhz = self._sysfs_int(f"{kgsl}/max_clock_mhz")
    min_clock_mhz = self._sysfs_int(f"{kgsl}/min_clock_mhz")
    busy_percent = self._sysfs_int(f"{kgsl}/gpu_busy_percentage")
    default_pwrlevel = self._sysfs_int(f"{kgsl}/default_pwrlevel")
    min_pwrlevel = self._sysfs_int(f"{kgsl}/min_pwrlevel")
    max_pwrlevel = self._sysfs_int(f"{kgsl}/max_pwrlevel")
    num_pwrlevels = self._sysfs_int(f"{kgsl}/num_pwrlevels")
    thermal_pwrlevel = self._sysfs_int(f"{kgsl}/thermal_pwrlevel")
    reset_count = self._sysfs_int(f"{kgsl}/reset_count")
    governor = self._sysfs_read(f"{kgsl}/devfreq/governor")

    gpu_busy = None
    raw_busy = self._sysfs_read(f"{kgsl}/gpubusy")
    if raw_busy:
      try:
        used, total = raw_busy.split()
        gpu_busy = {"used": int(used), "total": int(total)}
      except Exception:
        pass

    clocks = []
    avail_freqs = self._sysfs_read(f"{kgsl}/gpu_available_frequencies")
    clock_stats = self._sysfs_read(f"{kgsl}/gpu_clock_stats")
    if avail_freqs and clock_stats:
      try:
        freqs = [int(x) for x in avail_freqs.split()]
        times = [int(x) for x in clock_stats.split()]
        total_ns = sum(times)
        for hz, ns in zip(freqs, times, strict=False):
          clocks.append({
            "mhz": hz // 1000000,
            "time_ns": ns,
            "pct": round(100.0 * ns / total_ns, 2) if total_ns else 0.0,
          })
      except Exception:
        clocks = []

    gpu_temps = list(ds.gpuTempC) if ds is not None and ds.gpuTempC else []
    thermal_status = None
    if ds is not None:
      try:
        thermal_status = str(ds.thermalStatus).split('.')[-1].lower()
      except Exception:
        pass

    max_gpu_clock = max((c["mhz"] for c in clocks), default=0)

    try:
      usb_state = get_usb_state()
    except Exception:
      usb_state = []
    cs = self._chestnut_state
    hw = get_chestnut_hardware_state(usb_state, cs, chestnut_has_model(self.params), self.params.get_bool("ChestnutActive"))

    chestnut = None
    chestnut_usb = self._chestnut_usb_state(usb_state)
    if chestnut_usb is not None or hw.state != ChestnutState.ABSENT:
      chestnut = {}
      if chestnut_usb is not None:
        chestnut["usb"] = chestnut_usb
      chestnut["hardware_state"] = hw.state.value
      chestnut["hardware_state_label"] = CHESTNUT_STATE_LABELS[hw.state]
      chestnut["ready"] = hw.state in CHESTNUT_USABLE_STATES
      chestnut["powered"] = hw.powered
      chestnut["pcie_link_up"] = hw.pcie_link_up
      chestnut["pcie_link_label"] = hw.pcie_label
      chestnut["loading"] = self.params.get_bool("ChestnutLoading")
      chestnut["model_error"] = self.params.get("ChestnutActive") is False
      if cs is not None:
        overheated_latched = self.params.get_bool("ChestnutOverheated")
        chestnut.update({
          # None (not True/False) when no telemetry sample has ever arrived - see
          # subscribers.py's _subscriber_loop, which now tracks Event.valid
          # alongside the chestnutState substruct itself
          "valid": self._chestnut_state_valid,
          "temp_c": float(cs.tempC),
          "memory_temp_c": float(cs.memoryTempC),
          "temp_level": self._chestnut_temp_level(float(cs.tempC), GPU_TEMP_LIMIT, overheated_latched),
          "memory_temp_level": self._chestnut_temp_level(float(cs.memoryTempC), MEMORY_TEMP_LIMIT, overheated_latched),
          "power_draw_w": float(cs.powerDrawW),
          "power_limit_w": float(cs.powerLimitW),
          "gpu_usage_percent": int(cs.gpuUsagePercent),
          "gpu_clock_mhz": int(cs.gpuClockMhz),
          "fan_speed_rpm": int(cs.fanSpeedRpm),
          "pcie_ltssm": int(cs.pcieLtssm),
          "supply_voltage": int(cs.supplyVoltage),
          "supply_current": int(cs.supplyCurrent),
          "supply_fault": bool(cs.supplyFault),
        })
      raw_flash_status = self.params.get("ChestnutFlashStatus")
      if raw_flash_status:
        try:
          flash_status = json.loads(raw_flash_status)
        except (ValueError, TypeError):
          flash_status = None
        # only worth surfacing when there's something noteworthy - not on every
        # healthy, up-to-date request
        if flash_status and (flash_status.get("mismatch") or flash_status.get("in_progress") or flash_status.get("failed")):
          chestnut["firmware"] = flash_status
      alerts = self._chestnut_offroad_alerts()
      if alerts:
        chestnut["alerts"] = alerts

    return web.json_response({
      "present": present,
      "model": model,
      "status": {
        "present": present,
        "active": bool(busy_percent) if busy_percent is not None else None,
        "max_mode": bool(max_clock_mhz and max_clock_mhz >= max_gpu_clock),
        "throttled": bool(thermal_pwrlevel) if thermal_pwrlevel is not None else None,
        "thermal_pwrlevel": thermal_pwrlevel,
      },
      "clock": {
        "current_mhz": clock_mhz,
        "min_mhz": min_clock_mhz,
        "max_mhz": max_clock_mhz,
        "governor": governor,
      },
      "busy_percent": busy_percent,
      "busy": gpu_busy,
      "power": {
        "default_pwrlevel": default_pwrlevel,
        "min_pwrlevel": min_pwrlevel,
        "max_pwrlevel": max_pwrlevel,
        "num_pwrlevels": num_pwrlevels,
        "reset_count": reset_count,
      },
      "clocks": clocks,
      "temps_c": gpu_temps,
      "thermal_status": thermal_status,
      "chestnut": chestnut,
    })

  async def handle_status(self, request):
    return web.json_response({
      "enabled": self.params.get_bool("PitStopEnabled"),
      "is_offroad": self.params.get_bool("IsOffroad"),
      "offroad_mode": self.params.get_bool("OffroadMode"),
      "is_metric": self.params.get_bool("IsMetric"),
      "engaged": self._is_engaged, "version": 1,
      "webVersion": self._static_version,
    })

  async def handle_device(self, request):
    def _getstr(key):
      v = self.params.get(key)
      return v.decode("utf-8", errors="replace") if isinstance(v, bytes) else (v or "")
    dongle_id = _getstr("DongleId")
    hardware_serial = _getstr("HardwareSerial")
    try:
      build = get_build_metadata()
      version = build.openpilot.version
      branch = build.channel
      git_commit = build.openpilot.git_commit
      raw_date = (build.openpilot.git_commit_date or '').strip("'")
      date_parts = raw_date.split(' ')
      git_commit_date = ' '.join(date_parts[1:]) if len(date_parts) > 1 else raw_date
      is_dirty = build.openpilot.is_dirty
      git_origin = build.openpilot.git_normalized_origin
      git_repo = '/'.join(git_origin.split('/')[1:]) if '/' in git_origin else git_origin
    except Exception:
      version = _getstr("Version")
      branch = None
      git_commit = None
      git_commit_date = None
      is_dirty = None
      git_repo = None
    return web.json_response({
      "dongle_id": dongle_id, "hardware_serial": hardware_serial,
      "version": version, "branch": branch, "git_commit": git_commit,
      "git_commit_date": git_commit_date, "git_repo": git_repo,
      "is_dirty": is_dirty,
    })

  async def handle_params_list(self, request):
    try:
      keys = sorted(k.decode("utf-8") for k in self.params.all_keys())
      return web.json_response({k: {} for k in keys})
    except Exception as e:
      logger.exception("failed to list params")
      return web.json_response({"error": f"failed to list params: {e}"}, status=500)

  def _apply_setting_side_effects(self, key: str, enabled: bool) -> None:
    """What the device UI does beyond writing the param. Quickboot's real state is the prebuilt file."""
    if key == QUICKBOOT_KEY:
      if enabled and not self.params.get_bool("DisableUpdates"):
        raise web.HTTPConflict(text=f"{key}: requires updates to be disabled")
      if enabled:
        Path(PREBUILT_PATH).touch(exist_ok=True)
      else:
        Path(PREBUILT_PATH).unlink(missing_ok=True)
    if key == HOTSPOT_TESLA_KEY:
      apply_hotspot_rules(enabled)
    for mode in debug_modes_to_clear(key, enabled):
      self.params.put_bool(mode, False)

  async def handle_param_get(self, request):
    key = request.match_info.get("key")
    if key == QUICKBOOT_KEY:
      return web.json_response({"key": key, "value": "1" if os.path.exists(PREBUILT_PATH) else "0"})
    try:
      raw = self.params.get(key)
    except Exception:
      raise web.HTTPNotFound(text=f"Unknown param '{key}'") from None
    if raw is None:
      return web.json_response({"key": key, "value": None})
    return web.json_response({"key": key, "value": self._param_to_str(raw)})

  def _check_setting_write(self, key: str) -> None:
    """The settings page's gates are also enforced here, since a queued change can outlive them (and for the raw params page)."""
    if self._setting_gates is None:
      self._setting_gates = collect_setting_gates(pitstop_schema())
    reason = write_block_reason(self._setting_gates.get(key), self.params.get_bool("IsOffroad"), self._is_engaged)
    if reason:
      raise web.HTTPConflict(text=f"{key}: {reason}")

  async def handle_param_set(self, request):
    key = request.match_info.get("key")
    self._check_setting_write(key)
    try:
      body = await request.json()
    except Exception:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    value = body.get("value")
    if value is None:
      raise web.HTTPBadRequest(text="Missing 'value'")
    self._apply_setting_side_effects(key, str(value) in ("1", "true", "True"))
    try:
      self._smart_put(key, str(value))
    except (ValueError, TypeError) as e:
      raise web.HTTPBadRequest(text=str(e)) from None
    logger.info(f"[PARAM] {key} = {value}")
    return web.json_response({"key": key, "status": "ok"})

  async def handle_param_put_bool(self, request):
    key = request.match_info.get("key")
    self._check_setting_write(key)
    try:
      body = await request.json()
    except Exception:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    value = body.get("value")
    if not isinstance(value, bool):
      raise web.HTTPBadRequest(text="'value' must be boolean")
    self._apply_setting_side_effects(key, value)
    try:
      self.params.put_bool(key, value)
      self._bump_params_version()
    except Exception as e:
      raise web.HTTPBadRequest(text=f"Cannot set '{key}': {e}") from None
    return web.json_response({"key": key, "value": value, "status": "ok"})

  async def handle_param_put_int(self, request):
    key = request.match_info.get("key")
    self._check_setting_write(key)
    try:
      body = await request.json()
    except Exception:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    value = body.get("value")
    if not isinstance(value, (int, float)):
      raise web.HTTPBadRequest(text="'value' must be a number")
    try:
      self.params.put(key, int(value))
      self._bump_params_version()
    except Exception as e:
      raise web.HTTPBadRequest(text=f"Cannot set '{key}': {e}") from None
    return web.json_response({"key": key, "value": int(value), "status": "ok"})

  async def handle_param_put_float(self, request):
    key = request.match_info.get("key")
    self._check_setting_write(key)
    try:
      body = await request.json()
    except Exception:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    value = body.get("value")
    if not isinstance(value, (int, float)):
      raise web.HTTPBadRequest(text="'value' must be a number")
    try:
      self.params.put(key, float(value))
      self._bump_params_version()
    except Exception as e:
      raise web.HTTPBadRequest(text=f"Cannot set '{key}': {e}") from None
    return web.json_response({"key": key, "value": float(value), "status": "ok"})

  async def handle_settings_values(self, request):
    """All the settings page's values in one request; unknown keys are left out."""
    keys = [k for k in request.query.get("keys", "").split(",") if k][:500]
    values = {}
    for key in keys:
      if key == QUICKBOOT_KEY:
        values[key] = "1" if os.path.exists(PREBUILT_PATH) else "0"
        continue
      try:
        values[key] = self._setting_value(key)
      except Exception:
        continue
    return web.json_response(values)

  async def handle_settings_defaults(self, request):
    """Each setting's default, so the page can mark the ones that were changed; unknown keys are left out."""
    keys = [k for k in request.query.get("keys", "").split(",") if k][:500]
    defaults = {}
    for key in keys:
      if key == QUICKBOOT_KEY:
        continue
      try:
        defaults[key] = self._setting_default(key)
      except Exception:
        continue
    return web.json_response(defaults)

  async def handle_settings_schema(self, request):
    try:
      schema = pitstop_schema()
    except FileNotFoundError:
      raise web.HTTPNotFound(text="settings_ui.json not found") from None
    except (json.JSONDecodeError, ValueError) as e:
      raise web.HTTPInternalServerError(text=f"settings_ui.json is corrupted: {e}") from None
    return web.json_response(schema)

  async def handle_capabilities(self, request):
    caps = generate_capabilities(self.params)
    return web.json_response(caps)

  async def handle_backup_list(self, request):
    backup_dir = os.path.join(PITSTOP_DATA_DIR, BACKUP_DIR_NAME)
    backups = []
    if os.path.isdir(backup_dir):
      for fname in sorted(os.listdir(backup_dir)):
        fpath = os.path.join(backup_dir, fname)
        if os.path.isfile(fpath):
          info = {"name": fname, "size": os.path.getsize(fpath), "mtime": os.path.getmtime(fpath)}
          try:
            with open(fpath) as f:
              data = json.load(f)
              if "label" in data:
                info["label"] = data["label"]
          except Exception:
            pass
          backups.append(info)
    return web.json_response(backups)

  async def handle_backup_create(self, request):
    backup_dir = os.path.join(PITSTOP_DATA_DIR, BACKUP_DIR_NAME)
    os.makedirs(backup_dir, exist_ok=True)
    config = {}
    for k in self.params.all_keys(ParamKeyFlag.PERSISTENT):
      key = k.decode("utf-8")
      val = self.params.get(key)
      if val is not None:
        config[key] = val.hex() if isinstance(val, bytes) else str(val)
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    fname = f"backup-{timestamp}.json"
    fpath = os.path.join(backup_dir, fname)
    with open(fpath, "w") as f:
      json.dump({"created": time.time(), "params": config}, f)
    logger.info(f"[BACKUP] created {fname} ({len(config)} params)")
    return web.json_response({"name": fname, "status": "created"})

  async def handle_backup_delete(self, request):
    name = request.match_info.get("name")
    if not name:
      raise web.HTTPBadRequest(text="Missing name")
    backup_dir = os.path.join(PITSTOP_DATA_DIR, BACKUP_DIR_NAME)
    fpath = os.path.normpath(os.path.join(backup_dir, name))
    if not fpath.startswith(backup_dir + os.sep):
      raise web.HTTPBadRequest(text="Invalid backup name")
    if not os.path.isfile(fpath):
      raise web.HTTPNotFound(text=f"Backup '{name}' not found")
    os.remove(fpath)
    return web.json_response({"status": "deleted"})

  async def handle_backup_upload(self, request):
    backup_dir = os.path.join(PITSTOP_DATA_DIR, BACKUP_DIR_NAME)
    os.makedirs(backup_dir, exist_ok=True)
    reader = await request.multipart()
    field = await reader.next()
    if field is None or field.name != "file":
      raise web.HTTPBadRequest(text="Missing file field")
    # the name ends up in the page and in file paths: plain characters only
    filename = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(field.filename or "")).lstrip(".") or f"backup-upload-{int(time.time())}.json"
    if not filename.endswith(".json"):
      filename += ".json"
    data = await field.read()
    try:
      parsed = json.loads(data)
    except json.JSONDecodeError:
      raise web.HTTPBadRequest(text="Invalid JSON file") from None
    if not isinstance(parsed, dict) or "params" not in parsed:
      raise web.HTTPBadRequest(text="Not a valid backup file (missing 'params')")
    fpath = os.path.normpath(os.path.join(backup_dir, filename))
    if not fpath.startswith(backup_dir + os.sep):
      raise web.HTTPBadRequest(text="Invalid filename")
    with open(fpath, "wb") as f:
      f.write(data)
    logger.info(f"[BACKUP] uploaded {filename} ({len(data)} bytes)")
    return web.json_response({"name": filename, "status": "uploaded"})

  async def handle_backup_set_label(self, request):
    name = request.match_info.get("name")
    if not name:
      raise web.HTTPBadRequest(text="Missing name")
    try:
      body = await request.json()
    except Exception:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    label = body.get("label")
    if label is None:
      raise web.HTTPBadRequest(text="Missing 'label'")
    backup_dir = os.path.join(PITSTOP_DATA_DIR, BACKUP_DIR_NAME)
    fpath = os.path.normpath(os.path.join(backup_dir, name))
    if not fpath.startswith(backup_dir + os.sep):
      raise web.HTTPBadRequest(text="Invalid backup name")
    if not os.path.isfile(fpath):
      raise web.HTTPNotFound(text=f"Backup '{name}' not found")
    with open(fpath) as f:
      data = json.load(f)
    data["label"] = label
    with open(fpath, "w") as f:
      json.dump(data, f)
    return web.json_response({"status": "ok", "label": label})

  async def handle_backup_download(self, request):
    name = request.match_info.get("name")
    if not name:
      raise web.HTTPBadRequest(text="Missing name")
    backup_dir = os.path.join(PITSTOP_DATA_DIR, BACKUP_DIR_NAME)
    fpath = os.path.normpath(os.path.join(backup_dir, name))
    if not fpath.startswith(backup_dir + os.sep):
      raise web.HTTPBadRequest(text="Invalid backup name")
    if not os.path.isfile(fpath):
      raise web.HTTPNotFound(text=f"Backup '{name}' not found")
    return web.FileResponse(fpath, headers={
      "Content-Disposition": f'attachment; filename="{name}"',
    })

  async def handle_backup_restore(self, request):
    try:
      body = await request.json()
    except Exception:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    name = body.get("name")
    if not name:
      raise web.HTTPBadRequest(text="Missing 'name'")
    backup_dir = os.path.join(PITSTOP_DATA_DIR, BACKUP_DIR_NAME)
    fpath = os.path.normpath(os.path.join(backup_dir, name))
    if not fpath.startswith(backup_dir + os.sep):
      raise web.HTTPBadRequest(text="Invalid backup name")
    if not os.path.isfile(fpath):
      raise web.HTTPNotFound(text=f"Backup '{name}' not found")
    with open(fpath) as f:
      data = json.load(f)
    restored = 0
    for key, val in data.get("params", {}).items():
      # handle_backup_create() serializes each value as val.hex() for bytes params
      # and str(val) for everything else (bool/int/float/dict/list all become a
      # plain string, and a dict/list goes through Python repr, not JSON). Decode
      # each key according to its actual schema type rather than guessing from
      # the string's shape, since e.g. a hex-looking DongleId or a bare "0"/"1"
      # would otherwise round-trip through the wrong type or corrupt silently.
      try:
        t = self.params.get_type(key)
      except UnknownKeyName:
        logger.warning(f"Skipping unknown param {key} (not in current schema)")
        continue
      try:
        if t == ParamKeyType.STRING:
          decoded = val
        elif t == ParamKeyType.BOOL:
          decoded = val == "True"
        elif t == ParamKeyType.INT:
          decoded = int(val)
        elif t == ParamKeyType.FLOAT:
          decoded = float(val)
        elif t == ParamKeyType.TIME:
          try:
            decoded = datetime.datetime.fromisoformat(val)
          except ValueError:
            decoded = datetime.datetime.fromisoformat(val.replace(" ", "T", 1))
        elif t == ParamKeyType.JSON:
          try:
            decoded = json.loads(val)
          except json.JSONDecodeError:
            decoded = ast.literal_eval(val)
        elif t == ParamKeyType.BYTES:
          decoded = bytes.fromhex(val) if val else b""
        else:
          raise TypeError(f"unhandled ParamKeyType {t}")
        self.params.put(key, decoded, block=True)
        restored += 1
      except Exception:
        logger.exception(f"Failed to restore param {key}")
    logger.info(f"[BACKUP] restored {name} ({restored} params)")
    return web.json_response({"restored": restored, "status": "ok"})

  async def handle_settings_favorites(self, request):
    fpath = os.path.join(PITSTOP_DATA_DIR, "settings_favs.json")
    if request.method == "GET":
      try:
        with open(fpath) as f:
          refs = json.load(f)
      except (FileNotFoundError, json.JSONDecodeError):
        refs = []
      return web.json_response(refs)
    else:
      try:
        body = await request.json()
      except Exception:
        raise web.HTTPBadRequest(text="Invalid JSON") from None
      refs = body.get("refs", [])
      os.makedirs(PITSTOP_DATA_DIR, exist_ok=True)
      with open(fpath, "w") as f:
        json.dump(refs, f)
      logger.info(f"[SETTINGS] favorites saved ({len(refs)} refs)")
      return web.json_response({"status": "ok", "count": len(refs)})

  async def handle_update_status(self, request):
    def _getstr(key):
      try:
        v = self.params.get(key)
      except Exception:
        return ""
      return v.decode("utf-8", errors="replace").strip() if isinstance(v, bytes) else (v or "")

    updater_state = _getstr("UpdaterState") or "idle"
    update_available = self.params.get_bool("UpdateAvailable")
    fetch_available = self.params.get_bool("UpdaterFetchAvailable")
    failed_count = self.params.get("UpdateFailedCount", return_default=True) or 0
    current_desc = _getstr("UpdaterCurrentDescription")
    new_desc = _getstr("UpdaterNewDescription")
    fork_url = _getstr("UpdaterForkUrl")
    last_exception = _getstr("LastUpdateException")
    try:
      last_update_dt = self.params.get("LastUpdateTime")
      last_update_time = last_update_dt.isoformat() if last_update_dt else ""
    except Exception:
      last_update_time = ""

    progress_states = {"checking...": "checking", "downloading...": "downloading", "finalizing update...": "finalizing"}
    if updater_state in progress_states:
      state = progress_states[updater_state]
    elif update_available:
      state = "ready"
    elif failed_count > 0:
      state = "failed"
    elif fetch_available:
      state = "fetch_available"
    else:
      state = "up_to_date"

    return web.json_response({
      "state": state,
      "available": update_available and new_desc != current_desc,  # kept for compat
      "current_description": current_desc,
      "description": new_desc,
      "fork_url": fork_url,
      "failed_count": failed_count,
      "last_update_time": last_update_time,
      "last_exception": last_exception if state == "failed" else "",
    })

  async def handle_update_check(self, request):
    result = subprocess.run(["pkill", "-SIGUSR1", "-f", "system.updated.updated"], check=False)
    found = result.returncode == 0
    logger.info(f"[UPDATE] check requested via PitStop (updated running: {found})")
    if not found:
      raise web.HTTPServiceUnavailable(text="updated is not running")
    return web.json_response({"status": "checking"})

  async def handle_system_reboot(self, request):
    self.params.put_bool("DoReboot", True)
    logger.info("[SYSTEM] clean reboot requested via PitStop")
    return web.json_response({"status": "rebooting"})

  async def handle_system_restart(self, request):
    # the cycle is too short for pandad to notice with ignition on, which leaves card waiting on the panda forever
    if not self.params.get_bool("IsOffroad"):
      raise web.HTTPConflict(text="Can't restart while the car is on, it can leave the stack stuck. Turn the car off and on instead.")
    self.params.put_bool("OnroadCycleRequested", True)
    logger.info("[SYSTEM] onroad cycle requested via PitStop")
    return web.json_response({"status": "restarting"})

  async def handle_pitstop_restart(self, request):
    logger.info("[SYSTEM] PitStop restart requested")
    threading.Thread(target=restart_in_place, daemon=True).start()
    return web.json_response({"status": "restarting"})

  def _check_can_send_allowed(self) -> None:
    # sendcan has one publisher, and onroad that's card: a second one crashes it
    if not self.params.get_bool("IsOffroad"):
      raise web.HTTPConflict(text="CAN can only be sent while offroad, it would crash card")

  async def handle_can_status(self, request):
    try:
      dbc_names = self._can_handler.dbc_names
    except Exception:
      dbc_names = None
    return web.json_response({
      "car": list(dbc_names.keys()) if dbc_names else None,
      "dbc_loaded": self._can_handler.dbc is not None,
      "api_enabled": self.params.get_bool("PitStopEnabled"),
      "offroad": self.params.get_bool("IsOffroad"),
    })

  async def handle_can_signals(self, request):
    return web.json_response(self._can_handler.get_signals())

  async def handle_can_signal_send(self, request):
    self._check_can_send_allowed()
    msg_name = request.match_info.get("name")
    try:
      body = await request.json()
    except Exception:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    values = body.get("values", {})
    bus = body.get("bus", 0)
    result = self._can_handler.send_signal(msg_name, values, bus)
    if result is None:
      raise web.HTTPBadRequest(text=f"Unknown message: {msg_name}")
    return web.json_response(result)

  async def handle_can_batch_send(self, request):
    self._check_can_send_allowed()
    try:
      body = await request.json()
    except Exception:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    if not isinstance(body, list):
      raise web.HTTPBadRequest(text="Expected array of messages")
    results = []
    for item in body:
      msg_name = item.get("message")
      values = item.get("values", {})
      bus = item.get("bus", 0)
      result = self._can_handler.send_signal(msg_name, values, bus)
      results.append({"message": msg_name, "ok": result is not None})
    return web.json_response(results)

  async def handle_can_raw_send(self, request):
    self._check_can_send_allowed()
    try:
      body = await request.json()
    except Exception:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    address = body.get("address")
    data_hex = body.get("data")
    bus = body.get("bus", 0)
    if address is None or data_hex is None:
      raise web.HTTPBadRequest(text="Missing address or data")
    try:
      data = bytes.fromhex(data_hex)
    except ValueError:
      raise web.HTTPBadRequest(text="Invalid hex data") from None
    self._can_handler.send_raw(int(address), data, int(bus))
    return web.json_response({"address": int(address), "data": data.hex(), "bus": int(bus)})

  async def handle_error_log(self, request):
    crash_log = "/data/community/crashes/error.log"
    try:
      with open(crash_log) as f:
        content = f.read()
    except FileNotFoundError:
      return web.json_response({"error": "no error log"}, status=404)
    except Exception as e:
      return web.json_response({"error": f"failed to read log: {e}"}, status=500)
    return web.json_response({"path": crash_log, "content": content})

  async def handle_logs(self, request):
    source = request.rel_url.query.get('source', 'swaglog')
    search = request.rel_url.query.get('search', '').strip() or None
    proc = request.rel_url.query.get('process', '').strip() or None
    try:
      limit = min(int(request.rel_url.query.get('limit', '500')), 2000)
      min_level = int(request.rel_url.query.get('level', '0'))
    except (ValueError, TypeError):
      limit, min_level = 500, 0
    try:
      if source == 'journal':
        entries = self._read_journal(limit=limit, search=search, proc=proc)
      elif source == 'kernel':
        entries = self._read_journal(limit=limit, search=search, kernel=True)
      elif source == 'crash':
        entries = self._read_crashes(limit=50, search=search)
      elif source == 'pitstop':
        entries = self._read_pitstop(limit=limit, min_level=min_level, search=search)
      else:
        entries = self._read_swaglog(limit=limit, min_level=min_level, search=search, proc=proc)
      return web.json_response(entries)
    except Exception as e:
      logger.exception("Failed to read logs")
      return web.json_response({"error": str(e)}, status=500)

  async def handle_openapi(self, request):
    host = request.host.split(":")[0] if ":" in request.host else request.host
    schema = generate_openapi_schema(host=host, port=EXTERNAL_PORT, dbc=self._can_handler.dbc)
    return web.json_response(schema)

  async def handle_docs(self, request):
    return web.Response(text=SWAGGER_HTML, content_type="text/html")

  async def handle_static(self, request):
    filename = request.match_info.get("filename") or ""
    has_themes = hasattr(self, "theme_dispatch")  # ThemesMixin (themes.py); absent in some tests
    if filename == "":  # "/": the default theme when one is picked, else PitStop
      default = self.theme_default() if has_themes else None
      if default is not None:
        raise web.HTTPFound(f"/{default.mount}/")
      filename = "index.html"
    themed = await self.theme_dispatch(request, filename) if has_themes else None
    if themed is not None:
      return themed
    filepath = os.path.normpath(os.path.join(STATIC_DIR, filename))
    if not filepath.startswith(STATIC_DIR + os.sep):  # a bare prefix would also let ../static2/ through
      raise web.HTTPForbidden()
    # revalidate every time (a 304 when unchanged), or browsers keep running old JS after an update
    no_cache = {"Cache-Control": "no-cache"}
    if os.path.isfile(filepath):
      return web.FileResponse(filepath, headers=no_cache)
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.isfile(index_path):
      return web.FileResponse(index_path, headers=no_cache)
    raise web.HTTPNotFound()
