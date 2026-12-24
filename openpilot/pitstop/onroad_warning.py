"""Warn before actions that can disturb a drive.

With the car on, these requests are answered 428 with a warning text instead of running. The page shows the
warning and sends the request again with CONFIRM_HEADER when the driver still wants it. Nothing is refused for
good: a warning, not a lock. Actions that would break the stack (CAN sends, the onroad restart) stay refused
in their own handlers.
"""
from aiohttp import web

CONFIRM_HEADER = "X-PitStop-Onroad-Confirmed"

STEERING_STOPS = "openpilot stops steering and the car's cruise control turns off."

WARNINGS: dict[tuple[str, str], str] = {
  ("POST", "/api/system/reboot"): f"The comma reboots now: {STEERING_STOPS} It takes about a minute to come back.",
  ("POST", "/api/system/restart-pitstop"): "PitStop restarts: this page loses its connection for a few seconds. Driving isn't affected.",
  ("POST", "/api/backup/restore"): "Restoring a backup rewrites many settings while driving; most apply at the next start.",
  ("POST", "/api/vehicle/select"): "The forced car model applies at the next start; a wrong one can stop openpilot from engaging.",
  ("DELETE", "/api/vehicle/select"): "Removing the forced car model applies at the next start.",
  ("POST", "/api/osm/download"): "Downloading and building map data uses a lot of CPU, which can lag openpilot while driving.",
  ("POST", "/api/osm/delete"): "Deleting the offline map stops the speed limits and road names from the map until it is downloaded again.",
}


def onroad_warning_middleware(params):
  @web.middleware
  async def middleware(request, handler):
    route = request.match_info.route.resource
    key = (request.method, route.canonical if route is not None else request.path)
    warning = WARNINGS.get(key)
    if warning and request.headers.get(CONFIRM_HEADER) != "1" and not params.get_bool("IsOffroad"):
      return web.json_response({"onroad_warning": warning}, status=428)
    return await handler(request)
  return middleware
