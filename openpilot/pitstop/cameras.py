import asyncio
import io
import threading
import time

import numpy as np
from aiohttp import web

from .base import PitStopBase

# the Cockpit camera card asks for these by name
CAMERAS = {"road": "VISION_STREAM_NARROW_ROAD", "wide": "VISION_STREAM_WIDE_ROAD", "driver": "VISION_STREAM_CABIN"}
# every 2nd pixel for full screen, every 4th for the card (482 px wide on a comma 4)
STEPS = {"full": 2, "small": 4}
# a picture is reused for this long, so several open pages cost the same as one
MAX_AGE = 0.4


def frame_to_rgb(buf, step: int) -> np.ndarray:
  """Every step-th pixel of an NV12 frame as RGB. step must be even: each U/V pair covers 2x2 pixels."""
  w, h, stride = buf.width, buf.height, buf.stride
  data = np.asarray(buf.data, dtype=np.uint8)
  y = data[:buf.uv_offset].reshape(-1, stride)[:h:step, :w:step].astype(np.float32)
  uv = data[buf.uv_offset:buf.uv_offset + stride * (h // 2)].reshape(-1, stride)[:, :w]
  rows = y.shape[0]
  u = uv[::step // 2, 0::step][:rows, :y.shape[1]].astype(np.float32) - 128.
  v = uv[::step // 2, 1::step][:rows, :y.shape[1]].astype(np.float32) - 128.
  rgb = np.dstack((y + 1.13983 * v, y - 0.39465 * u - 0.58060 * v, y + 2.03211 * u))
  return rgb.clip(0, 255).astype(np.uint8)


def encode_jpeg(rgb: np.ndarray, quality: int = 70) -> bytes:
  from PIL import Image
  out = io.BytesIO()
  Image.fromarray(rgb).save(out, "JPEG", quality=quality)
  return out.getvalue()


class CameraGrabber:
  """One camera's newest frame from camerad. Connects only when a picture is asked for, so nothing runs
  while the Cockpit card is closed, and drops the connection when camerad goes away (offroad)."""

  def __init__(self, stream_name: str):
    self.stream_name = stream_name
    self.lock = threading.Lock()
    self.client = None
    self.cache: dict[int, tuple[float, bytes]] = {}

  def _connect(self) -> bool:
    if self.client is None:
      from msgq.visionipc import VisionIpcClient
      from openpilot.cereal.visionipc import VisionStreamType
      self.client = VisionIpcClient("camerad", getattr(VisionStreamType, self.stream_name), True)
    return bool(self.client.is_connected() or self.client.connect(False))

  def jpeg(self, step: int) -> bytes | None:
    with self.lock:
      hit = self.cache.get(step)
      if hit is not None and time.monotonic() - hit[0] < MAX_AGE:
        return hit[1]
      if not self._connect() or self.client is None:
        return None
      buf = self.client.recv(200)
      if buf is None:
        self.client = None  # camerad restarted or stopped: reconnect next time
        return None
      jpg = encode_jpeg(frame_to_rgb(buf, step))
      self.cache[step] = (time.monotonic(), jpg)
      return jpg


class CameraMixin(PitStopBase):
  _cameras: dict[str, CameraGrabber]

  async def handle_cockpit_camera(self, request):
    """Newest frame of one camera as a JPEG: /api/cockpit/camera/{road|wide|driver}?size=small|full."""
    name = request.match_info["name"]
    if name not in CAMERAS:
      raise web.HTTPNotFound(text=f"camera must be one of {', '.join(CAMERAS)}")
    size = request.query.get("size", "small")
    if size not in STEPS:
      raise web.HTTPBadRequest(text="size must be small or full")
    grabber = self._cameras.setdefault(name, CameraGrabber(CAMERAS[name]))
    loop = asyncio.get_running_loop()
    try:
      jpg = await loop.run_in_executor(None, grabber.jpeg, STEPS[size])
    except Exception as e:
      return web.json_response({"error": f"camera read failed: {e}"}, status=500)
    if jpg is None:
      return web.json_response({"error": "camera not running (the cameras only run while the car is on)"}, status=503)
    return web.Response(body=jpg, content_type="image/jpeg", headers={"Cache-Control": "no-store"})
