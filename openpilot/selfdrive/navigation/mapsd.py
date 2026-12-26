#!/usr/bin/env python3
import time

import numpy as np

import openpilot.cereal.messaging as messaging
from msgq.visionipc import VisionIpcServer
from openpilot.cereal.visionipc import VisionStreamType
from openpilot.common.realtime import Ratekeeper
from openpilot.common.swaglog import cloudlog
from openpilot.selfdrive.navigation.helpers import latest_position
from openpilot.selfdrive.navigation.renderer import SIZE
from openpilot.selfdrive.navigation.route import RouteTracker
from openpilot.sunnypilot.navd.offline_map import make_renderer
from openpilot.sunnypilot.system.low_priority import run_in_background

RETRY_SECONDS = 10
NO_ROUTE_PERIOD = 0.5  # without a route the map only shows the roads around the car: a couple of frames a second do
NO_ROUTE = np.empty((0, 2))


class MapsD:
  def __init__(self):
    self.renderer = None
    self.tracker = None
    self.route = np.empty((0, 2))
    self.prefetched = False
    self.retry_at = 0.0
    self.last = (np.zeros((SIZE, SIZE), dtype=np.uint8), 0)
    self.last_at = 0.0

  def update(self, sm) -> tuple[np.ndarray, int]:
    """The map frame for the latest messages: black with a zero timestamp without a usable map, never stale."""
    if sm.updated['navRoute']:
      route = np.array([(c.longitude, c.latitude) for c in sm['navRoute'].coordinates], dtype=np.float64).reshape((-1, 2))
      if not np.array_equal(route, self.route):
        self.route = route
        self.tracker = RouteTracker(route) if len(route) >= 2 else None  # progress along the route starts over
        self.prefetched = False
    now = time.monotonic()
    position = latest_position(sm)
    try:
      if position is not None and self.tracker is None and now >= self.retry_at:
        return self.update_without_route(position, now)
      if self.tracker is not None and now >= self.retry_at:
        if self.renderer is None:
          self.renderer = make_renderer()  # comma's basemap with prime, the offline roads without
        if position is not None and hasattr(self.renderer, 'preload'):
          self.renderer.preload(position.latitude, position.longitude)
        if not self.prefetched:
          # TODO: fetch the tiles more intelligently on demand
          # Every tile the route can show is fetched up front, so each render below is a cache hit.
          self.renderer.prefetch(self.route)
          self.prefetched = True
        if position is not None:
          # As in training, the map is centered on the route and headed along it, not at the GPS fix.
          image, valid = self.renderer.render(*self.tracker.snap(position.longitude, position.latitude), self.route)
          if valid:
            return image, position.log_mono_time
    except Exception:  # a failed fetch, or a corrupt cached tile
      cloudlog.exception('mapsd.render_failed')
      self.close()  # a changed archive needs a fresh reader
      self.retry_at = now + RETRY_SECONDS
    return np.zeros((SIZE, SIZE), dtype=np.uint8), 0

  def update_without_route(self, position, now: float) -> tuple[np.ndarray, int]:
    """No destination: the roads around the car, heading up, when they are on the device (the offline squares).
    comma's basemap is only drawn along a route, where its tiles are fetched up front."""
    if self.renderer is None:
      self.renderer = make_renderer()
    if not getattr(self.renderer, 'draws_without_route', False):
      return np.zeros((SIZE, SIZE), dtype=np.uint8), 0
    self.renderer.preload(position.latitude, position.longitude)
    if now - self.last_at < NO_ROUTE_PERIOD and self.last[1]:
      return self.last
    self.last_at = now
    bearing = position.bearing if position.bearing is not None else 0.0
    image, valid = self.renderer.render(position.longitude, position.latitude, bearing, NO_ROUTE)
    self.last = (image, position.log_mono_time) if valid else (np.zeros((SIZE, SIZE), dtype=np.uint8), 0)
    return self.last

  def close(self):
    if self.renderer is not None:
      self.renderer.archive.close()
    self.renderer = None
    self.prefetched = False


def main():
  run_in_background()
  rk = Ratekeeper(20.0)
  sm = messaging.SubMaster(['gpsLocation', 'gpsLocationExternal', 'carStateSP', 'navRoute'])
  server = VisionIpcServer('mapsd')
  server.create_buffers_with_sizes(VisionStreamType.VISION_STREAM_MAP, 4, SIZE, SIZE, SIZE * SIZE, SIZE, SIZE * SIZE)
  server.start_listener()
  mapsd = MapsD()
  try:
    while True:
      sm.update(0)
      image, timestamp = mapsd.update(sm)
      server.send(VisionStreamType.VISION_STREAM_MAP, image.tobytes(), rk.frame, timestamp, time.monotonic_ns())
      rk.keep_time()
  finally:
    mapsd.close()


if __name__ == '__main__':
  main()
