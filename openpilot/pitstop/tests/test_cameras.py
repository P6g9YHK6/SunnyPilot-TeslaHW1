import asyncio
import unittest
from typing import Any, cast
from types import SimpleNamespace

import numpy as np
from aiohttp import web
from aiohttp.test_utils import make_mocked_request

from openpilot.pitstop import cameras


def nv12(width, height, stride, y, u, v):
  """A fake camera buffer: one flat color, the U/V plane padded the way camerad aligns it."""
  uv_rows = ((height // 2) + 15) // 16 * 16
  data = np.zeros(stride * height + stride * uv_rows, dtype=np.uint8)
  data[:stride * height] = y
  uv = data[stride * height:].reshape(uv_rows, stride)
  uv[:, 0::2] = u
  uv[:, 1::2] = v
  return SimpleNamespace(width=width, height=height, stride=stride, uv_offset=stride * height, data=data)


class TestFrameToRgb(unittest.TestCase):
  def test_size_and_grey(self):
    buf = nv12(1928, 1208, 2048, 128, 128, 128)
    for step, shape in ((4, (302, 482, 3)), (2, (604, 964, 3))):
      rgb = cameras.frame_to_rgb(buf, step)
      self.assertEqual(shape, rgb.shape)
      self.assertTrue(np.all(rgb == 128))

  def test_color(self):
    # strong V and low U is red
    r, g, b = cameras.frame_to_rgb(nv12(64, 32, 64, 76, 85, 255), 4)[0, 0]
    self.assertGreater(r, 200)
    self.assertLess(g, 60)
    self.assertLess(b, 60)

  def test_jpeg(self):
    jpg = cameras.encode_jpeg(cameras.frame_to_rgb(nv12(64, 32, 64, 90, 128, 128), 2))
    self.assertEqual(b"\xff\xd8", jpg[:2])


class FakeClient:
  """Behaves like msgq's VisionIpcClient: is_connected is a method, connect(False) does not wait."""
  def __init__(self, up, frame):
    self.up, self.frame, self.connected = up, frame, False

  def is_connected(self):
    return self.connected

  def connect(self, blocking):
    self.connected = self.up
    return self.connected

  def recv(self, timeout_ms):
    return self.frame if self.connected else None


class TestGrabber(unittest.TestCase):
  def grabber(self, client):
    g = cameras.CameraGrabber("VISION_STREAM_NARROW_ROAD")
    g.client = client
    return g

  def test_connects_before_reading(self):
    client = FakeClient(True, nv12(64, 32, 64, 90, 128, 128))
    jpg = self.grabber(client).jpeg(2)
    self.assertTrue(client.connected)
    self.assertEqual(b"\xff\xd8", jpg[:2])

  def test_camera_off(self):
    g = self.grabber(FakeClient(False, None))
    self.assertIsNone(g.jpeg(2))


class FakeGrabber:
  def __init__(self, result):
    self.result = result
    self.steps = []

  def jpeg(self, step):
    self.steps.append(step)
    return self.result


class TestHandler(unittest.TestCase):
  def call(self, name, query="", result=b"\xff\xd8jpg"):
    server = cameras.CameraMixin()
    grabber = FakeGrabber(result)
    server._cameras = cast(Any, {name: grabber})
    req = make_mocked_request("GET", f"/api/cockpit/camera/{name}{query}", match_info={"name": name})
    return asyncio.run(server.handle_cockpit_camera(req)), grabber

  def test_picture(self):
    res, grabber = self.call("wide", "?size=full")
    self.assertEqual("image/jpeg", res.content_type)
    self.assertEqual("no-store", res.headers["Cache-Control"])
    self.assertEqual([2], grabber.steps)
    self.assertEqual([4], self.call("driver")[1].steps)

  def test_camera_off(self):
    self.assertEqual(503, self.call("road", result=None)[0].status)

  def test_bad_requests(self):
    with self.assertRaises(web.HTTPNotFound):
      self.call("rear")
    with self.assertRaises(web.HTTPBadRequest):
      self.call("road", "?size=huge")


if __name__ == "__main__":
  unittest.main()
