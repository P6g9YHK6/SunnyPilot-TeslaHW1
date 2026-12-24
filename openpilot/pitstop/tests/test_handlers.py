import asyncio
import unittest

from aiohttp import web
from aiohttp.test_utils import make_mocked_request

from openpilot.pitstop.constants import STATIC_DIR
from openpilot.pitstop.handlers import HandlerMixin, mask_secret


class TestMaskSecret(unittest.TestCase):
  def test_shows_only_first_and_last(self):
    self.assertEqual("s******3", mask_secret("swordfi3"))
    self.assertEqual("**", mask_secret("ab"))
    self.assertEqual("", mask_secret(""))


class TestStatic(unittest.TestCase):
  def get(self, filename):
    req = make_mocked_request("GET", "/" + filename, match_info={"filename": filename})
    return asyncio.run(HandlerMixin.handle_static(object.__new__(HandlerMixin), req))

  def test_root_serves_the_app(self):
    res = self.get("")
    assert isinstance(res, web.FileResponse)
    self.assertEqual(f"{STATIC_DIR}/index.html", str(res._path))
    self.assertEqual("no-cache", res.headers["Cache-Control"])

  def test_outside_the_folder_is_refused(self):
    with self.assertRaises(web.HTTPForbidden):
      self.get("../" + "static2/x")
    with self.assertRaises(web.HTTPForbidden):
      self.get("../server.py")


if __name__ == "__main__":
  unittest.main()
