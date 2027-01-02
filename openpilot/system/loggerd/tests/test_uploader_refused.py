import os
import tempfile
import unittest
from unittest import mock

from openpilot.system.loggerd import uploader


class Resp:
  def __init__(self, code):
    self.status_code = code
    self.request = mock.Mock(headers={"Content-Length": "4"})


class TestRefusedUpload(unittest.TestCase):
  def setUp(self):
    self.up = uploader.Uploader.__new__(uploader.Uploader)
    self.up.refusals, self.up.last_filename = {}, ""
    fd, self.fn = tempfile.mkstemp()
    os.write(fd, b"data")
    os.close(fd)
    self.addCleanup(os.remove, self.fn)
    p = mock.patch.object(uploader, "setxattr")
    self.setxattr = p.start()
    self.addCleanup(p.stop)

  def upload(self, code):
    self.up.do_upload = mock.Mock(return_value=Resp(code))
    return self.up.upload("qlog", "seg/qlog.zst", self.fn, 1, False)

  def test_success_marks_uploaded(self):
    self.assertTrue(self.upload(200))
    self.setxattr.assert_called_once()

  def test_refusal_is_retried_not_marked(self):
    for code in uploader.REFUSED_CODES:
      with self.subTest(code=code):
        self.up.refusals.clear()
        self.setxattr.reset_mock()
        self.assertFalse(self.upload(code))
        self.setxattr.assert_not_called()

  def test_given_up_after_max_refusals(self):
    results = [self.upload(401) for _ in range(uploader.MAX_REFUSALS)]
    self.assertEqual([False] * (uploader.MAX_REFUSALS - 1) + [True], results)
    self.setxattr.assert_called_once()
    self.assertEqual({}, self.up.refusals)

  def test_success_after_refusal_resets_count(self):
    self.assertFalse(self.upload(403))
    self.assertTrue(self.upload(201))
    self.assertEqual({}, self.up.refusals)

  def test_412_still_ignored_and_marked(self):
    self.assertTrue(self.upload(412))
    self.setxattr.assert_called_once()

  def test_server_error_not_marked(self):
    self.assertFalse(self.upload(500))
    self.setxattr.assert_not_called()


if __name__ == "__main__":
  unittest.main()
