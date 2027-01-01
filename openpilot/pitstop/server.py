import logging
import os
import time
import threading
import subprocess

from aiohttp import web

from openpilot.common.params import Params
from openpilot.selfdrive.controls.lib.can_api.handler import CanApiHandler
from openpilot.sunnypilot.system.low_priority import run_in_background

from .handlers import HandlerMixin
from .subscribers import SubscriberMixin
from .summon import SummonMixin
from .drive_recorder import DriveRecorder
from .car_body import CarBodyCache
from .models import ModelMixin
from .osm import OsmMixin
from .navigation import NavigationMixin
from .tesla import TeslaMixin
from .map_view import MapMixin
from .diagnostics import DiagnosticMixin
from .logs import LogMixin
from .utils import UtilMixin
from .cameras import CameraMixin
from .live import LiveMixin
from .server_views import ServerViewsMixin
from .theme_server import ServerThemeMixin
from .themes import ThemesMixin
from .hotspot import restore_hotspot_gateway
from .onroad_warning import onroad_warning_middleware
from .fathership import HotspotMixin, apply_hotspot_rules, hotspot_enabled, start_dns, stop_dns
from .constants import HOST, PORT, EXTERNAL_PORT, PITSTOP_DATA_DIR, LEAFLET_DIR

logger = logging.getLogger("pitstop")


@web.middleware
async def access_log_middleware(request, handler):
  if request.path == "/api/logs":
    return await handler(request)
  t0 = time.time()
  try:
    response = await handler(request)
    elapsed = (time.time() - t0) * 1000
    if request.path.startswith("/api/"):
      status = response.status
      msg = f"[{status}] {request.method} {request.path} ({elapsed:.0f}ms)"
      if status >= 500:
        logger.error(msg)
      elif status >= 400:
        logger.warning(msg)
      else:
        logger.info(msg)
    return response
  except web.HTTPException as ex:
    elapsed = (time.time() - t0) * 1000
    if request.path.startswith("/api/"):
      logger.warning(f"[{ex.status}] {request.method} {request.path} ({elapsed:.0f}ms)")
    raise
  except Exception as e:
    elapsed = (time.time() - t0) * 1000
    if not request.path.startswith("/api/"):
      raise
    logger.exception(f"[500] {request.method} {request.path} ({elapsed:.0f}ms)")
    # a readable answer for the page, the traceback is on the Log page
    return web.json_response({"error": f"{type(e).__name__}: {e}"[:300], "path": request.path}, status=500)


class PitStopServer(HandlerMixin, SubscriberMixin, ModelMixin, OsmMixin, NavigationMixin, TeslaMixin, MapMixin, DiagnosticMixin, LogMixin, UtilMixin,
                    HotspotMixin, CameraMixin, LiveMixin, SummonMixin, ServerViewsMixin, ServerThemeMixin, ThemesMixin):

  def __init__(self):
    self.params = Params()
    self._can_handler = CanApiHandler()
    self._running = True
    self._model_state = None
    self._device_state = None
    self._chestnut_state = None
    self._chestnut_state_valid = None
    self._diag = None
    self._gps_location = None
    self._calibration = None
    self._speed_data = {}
    self._cockpit_data = {}
    self._cockpit_live = None
    self._drive_snapshot = None
    self._drive_recorder = DriveRecorder()
    self._car_body = CarBodyCache(os.path.join(PITSTOP_DATA_DIR, "car_body.json"))
    self._cameras = {}
    self._is_engaged = False
    self._setting_gates = None
    self._panda_states = []
    self._mads_state = None
    self._boot_slot = None
    self._static_version = self._hash_static()
    try:
      os.makedirs(PITSTOP_DATA_DIR, exist_ok=True)  # not there yet on a fresh device
      test_file = os.path.join(PITSTOP_DATA_DIR, ".write_test")
      with open(test_file, "w") as f:
        f.write("test")
      os.remove(test_file)
    except Exception as e:
      raise SystemExit(f"ERROR: {PITSTOP_DATA_DIR} can't be created or written: {e}") from e
    self.tesla_setup()
    self.themes_setup()
    self.map_setup()
    for target in (
      self._model_manager_loop,
      self._device_state_loop,
      self._chestnut_state_loop,
      self._diag_loop,
      self._gps_location_loop,
      self._nav_loop,
      self._tesla_loop,
      self._map_prebuild_loop,
      self._map_route_loop,
    ):
      threading.Thread(target=target, daemon=True).start()

  def build_app(self):
    app = web.Application()
    app.middlewares.append(access_log_middleware)
    app.middlewares.append(onroad_warning_middleware(self.params))
    self.live_setup(app)  # /api/ws, and any change made here wakes the live pages

    # System
    app.router.add_get("/api/summon/ws", self.handle_summon_ws)
    app.router.add_get("/api/status", self.handle_status)
    app.router.add_get("/api/device", self.handle_device)
    app.router.add_get("/api/telemetry", self.handle_telemetry)
    app.router.add_get("/api/gpu", self.handle_gpu)
    app.router.add_get("/api/diag", self.handle_diag)
    app.router.add_get("/api/health", self.handle_health)

    # Telemetry / GPS / Storage
    app.router.add_get("/api/gps", self.handle_gps)
    app.router.add_get("/api/calibration", self.handle_calibration)
    app.router.add_get("/api/network", self.handle_network)
    app.router.add_get("/api/network/wifi-metered", self.handle_wifi_metered)
    app.router.add_put("/api/network/wifi-metered", self.handle_wifi_metered)
    app.router.add_get("/api/network/hotspot", self.handle_hotspot)
    app.router.add_put("/api/network/hotspot", self.handle_hotspot)
    app.router.add_get("/api/sunnylink", self.handle_sunnylink)
    app.router.add_get("/api/storage", self.handle_storage)
    app.router.add_get("/api/speeds", self.handle_speeds)
    app.router.add_get("/api/cockpit", self.handle_cockpit)
    app.router.add_get("/api/cockpit/live", self.handle_cockpit_live)
    app.router.add_get("/api/cockpit/camera/{name}", self.handle_cockpit_camera)

    # Params
    app.router.add_get("/api/params", self.handle_params_list)
    app.router.add_get("/api/params/{key}", self.handle_param_get)
    app.router.add_post("/api/params/{key}", self.handle_param_set)
    app.router.add_put("/api/params/{key}/bool", self.handle_param_put_bool)
    app.router.add_put("/api/params/{key}/int", self.handle_param_put_int)
    app.router.add_put("/api/params/{key}/float", self.handle_param_put_float)

    # Settings
    app.router.add_get("/api/settings/schema", self.handle_settings_schema)
    app.router.add_get("/api/settings/values", self.handle_settings_values)
    app.router.add_get("/api/settings/defaults", self.handle_settings_defaults)
    app.router.add_get("/api/capabilities", self.handle_capabilities)

    # Backup
    app.router.add_get("/api/backup", self.handle_backup_list)
    app.router.add_post("/api/backup/create", self.handle_backup_create)
    app.router.add_post("/api/backup/restore", self.handle_backup_restore)
    app.router.add_delete("/api/backup/{name}", self.handle_backup_delete)
    app.router.add_post("/api/backup/{name}/label", self.handle_backup_set_label)
    app.router.add_get("/api/backup/download/{name}", self.handle_backup_download)
    app.router.add_post("/api/backup/upload", self.handle_backup_upload)

    # Models
    app.router.add_get("/api/models", self.handle_models_list)
    app.router.add_get("/api/models/active", self.handle_models_active)
    app.router.add_post("/api/models/select", self.handle_models_select)
    app.router.add_post("/api/models/select/default", self.handle_models_select_default)
    app.router.add_get("/api/models/progress", self.handle_models_progress)
    app.router.add_post("/api/models/cancel", self.handle_models_cancel)
    app.router.add_post("/api/models/refresh", self.handle_models_refresh)
    app.router.add_delete("/api/models/cache", self.handle_models_cache_clear)
    app.router.add_get("/api/models/favorites", self.handle_models_favorites)
    app.router.add_post("/api/models/favorites", self.handle_models_favorites)
    app.router.add_delete("/api/models/{name}", self.handle_models_delete)

    # Settings favorites
    app.router.add_get("/api/settings/favorites", self.handle_settings_favorites)
    app.router.add_post("/api/settings/favorites", self.handle_settings_favorites)

    # System actions
    app.router.add_get("/api/update", self.handle_update_status)
    app.router.add_post("/api/update/check", self.handle_update_check)
    app.router.add_post("/api/system/reboot", self.handle_system_reboot)
    app.router.add_post("/api/system/restart", self.handle_system_restart)
    app.router.add_post("/api/system/restart-pitstop", self.handle_pitstop_restart)

    # CAN API
    app.router.add_get("/api/v1/status", self.handle_can_status)
    app.router.add_get("/api/v1/signals", self.handle_can_signals)
    app.router.add_post("/api/v1/signals/{name}", self.handle_can_signal_send)
    app.router.add_post("/api/v1/signals/batch", self.handle_can_batch_send)
    app.router.add_post("/api/v1/can/send", self.handle_can_raw_send)

    # Logs
    app.router.add_get("/api/logs/errors", self.handle_error_log)
    app.router.add_get("/api/logs", self.handle_logs)

    # OSM / Maps
    app.router.add_get("/api/osm/status", self.handle_osm_status)
    app.router.add_get("/api/osm/countries", self.handle_osm_countries)
    app.router.add_get("/api/osm/states", self.handle_osm_states)
    app.router.add_post("/api/osm/select", self.handle_osm_select)
    app.router.add_post("/api/osm/download", self.handle_osm_download)
    app.router.add_post("/api/osm/delete", self.handle_osm_delete)

    # Navigation (point to point, what comma connect's navigation does)
    app.router.add_get("/api/nav/status", self.handle_nav_status)
    app.router.add_post("/api/nav/destination", self.handle_nav_set_destination)
    app.router.add_delete("/api/nav/destination", self.handle_nav_clear_destination)
    app.router.add_get("/api/nav/search", self.handle_nav_search)
    app.router.add_put("/api/nav/places/{slot}", self.handle_nav_place)
    app.router.add_delete("/api/nav/places/{slot}", self.handle_nav_place)
    app.router.add_post("/api/nav/favorites", self.handle_nav_favorites)
    app.router.add_delete("/api/nav/favorites", self.handle_nav_favorites)
    app.router.add_delete("/api/nav/recents", self.handle_nav_clear_recents)
    app.router.add_post("/api/nav/token", self.handle_nav_token)
    app.router.add_post("/api/nav/routing", self.handle_nav_routing)
    app.router.add_post("/api/nav/token/test", self.handle_nav_token_test)

    # Tesla link (send to the car, follow the car's destination)
    app.router.add_get("/api/tesla/status", self.handle_tesla_status)
    app.router.add_post("/api/tesla/link", self.handle_tesla_link)
    app.router.add_delete("/api/tesla/link", self.handle_tesla_link)
    app.router.add_get("/api/tesla/cars", self.handle_tesla_cars)
    app.router.add_post("/api/tesla/destination", self.handle_tesla_destination)
    app.router.add_post("/api/tesla/import", self.handle_tesla_import)

    # Map drawn from the offline road tiles
    app.router.add_get("/api/map/coverage", self.handle_map_coverage)
    app.router.add_get("/api/map/roads", self.handle_map_roads)

    # Vehicle
    app.router.add_get("/api/vehicle", self.handle_vehicle)
    app.router.add_get("/api/vehicle/platforms", self.handle_vehicle_platforms)
    app.router.add_post("/api/vehicle/select", self.handle_vehicle_select)
    app.router.add_delete("/api/vehicle/select", self.handle_vehicle_select)
    app.router.add_get("/api/vehicle/fingerprint_diagnostics", self.handle_fingerprint_diagnostics)
    app.router.add_get("/api/vehicle/ignition_diagnostics", self.handle_ignition_diagnostics)
    app.router.add_get("/api/vehicle/overview", self.handle_vehicle_overview)
    app.router.add_get("/api/vehicle/body", self.handle_vehicle_body)

    # OpenAPI / Swagger
    app.router.add_get("/openapi.json", self.handle_openapi)
    app.router.add_get("/docs", self.handle_docs)

    # a Tesla on the hotspot checking for internet, see fathership.py
    app.router.add_get("/online/status.html", self.handle_online_status)
    app.on_startup.append(start_dns)
    app.on_cleanup.append(stop_dns)

    app.router.add_static("/vendor/leaflet/", LEAFLET_DIR)

    # themes: /themes (the manager), /api/themes, and each theme at its mount (PitStop Lite at /lite is one)
    self.theme_routes(app)

    # SPA catch-all (must be last)
    app.router.add_get("/{filename:.*}", self.handle_static)
    self.theme_catchall_routes(app)

    return app


def _setup_port_redirect():
  ipt = ["sudo", "iptables-legacy", "-t", "nat"]
  rule = ["-p", "tcp", "--dport", str(EXTERNAL_PORT), "-j", "REDIRECT", "--to-port", str(PORT)]
  for chain in (["PREROUTING"], ["OUTPUT", "-o", "lo"]):
    # drop the rule from a previous start first; that fails when there is none, which is fine
    subprocess.run(ipt + ["-D"] + chain + rule, capture_output=True)
    added = subprocess.run(ipt + ["-A"] + chain + rule, capture_output=True, text=True)
    if added.returncode != 0:
      logger.warning(f"port {EXTERNAL_PORT} redirect ({chain[0]}) failed, exit {added.returncode}: {added.stderr.strip()}")


RETRY_FIRST_S = 10
RETRY_MAX_S = 300


def _optional_step(name, fn, *args) -> None:
  """A startup step PitStop can live without: log it, don't let it keep the server down."""
  try:
    fn(*args)
  except Exception:
    logger.exception(f"{name} failed at startup, going on without it")


def serve_forever(make_app, run=web.run_app, sleep=time.sleep) -> None:
  """Run the server; if it fails, wait and try again instead of exiting, since the manager never starts it twice.
  Each new error is logged once, a repeat of the same one only counts, and the wait grows up to RETRY_MAX_S."""
  delay, last_error, repeats = RETRY_FIRST_S, None, 0
  while True:
    try:
      run(make_app(), host=HOST, port=PORT, print=lambda *a: None)
      return  # a clean stop (the manager's SIGINT)
    except Exception as e:
      error = f"{type(e).__name__}: {e}"
      if error != last_error:
        logger.exception(f"PitStop failed, trying again in {delay} s")
        last_error, repeats = error, 0
      else:
        repeats += 1
        if repeats in (10, 100):
          logger.exception(f"PitStop still failing ({repeats} times in a row): {error}")
    sleep(delay)
    delay = min(delay * 2, RETRY_MAX_S)


def main():
  run_in_background()  # first: the threads and commands started below take it over
  logger.setLevel(logging.INFO)
  handler = logging.FileHandler("/tmp/pitstop.log")
  handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s:%(name)s:%(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
  logger.addHandler(handler)

  _optional_step("port 80 redirect", _setup_port_redirect)
  server = None

  def make_app():
    nonlocal server
    if server is None:
      server = srv = PitStopServer()
      _optional_step("hotspot gateway", restore_hotspot_gateway, srv.params)
      _optional_step("hotspot rules", lambda: apply_hotspot_rules(hotspot_enabled(srv.params)))
    logger.info(f"PitStop starting on {HOST}:{PORT} (accessible at :{EXTERNAL_PORT})")
    return server.build_app()

  serve_forever(make_app)


if __name__ == "__main__":
  raise SystemExit("\n".join([
    "ERROR: pitstop.server must not be started directly.",
    "It is managed by the system manager (manager.py).",
    "For manual testing use: /usr/local/venv/bin/python3 -m pitstop.server",
  ]))
