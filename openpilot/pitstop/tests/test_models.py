import asyncio
import hashlib
import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

from aiohttp import web
from aiohttp.test_utils import make_mocked_request

from openpilot.pitstop import models
from openpilot.pitstop.models import ModelMixin


class FakeParams:
  def __init__(self, values=None):
    self.values = dict(values or {})

  def get(self, key):
    return self.values.get(key)

  def get_bool(self, key):
    return bool(self.values.get(key))

  def put(self, key, value):
    self.values[key] = value

  def remove(self, key):
    self.values.pop(key, None)


def bundle(index, name, ref, file_name="", sha=""):
  artifact = SimpleNamespace(fileName=file_name, downloadUri=SimpleNamespace(sha256=sha), chunks=[])
  b = SimpleNamespace(index=index, internalName=name, displayName=name, ref=ref, models=[SimpleNamespace(artifact=artifact)] if file_name else [])
  b.to_dict = lambda: {"index": index, "internalName": name, "displayName": name, "ref": ref}
  return b


CATALOG = {"qcom": [bundle(1, "SMALL", "r1")], "chestnut": [bundle(7, "BIG", "r7")]}


class Server(ModelMixin):
  def __init__(self, params, chestnut_present):
    self.params = params
    self._device_state = SimpleNamespace(chestnutPresent=chestnut_present)
    self._chestnut_state = None

  def _source_bundles(self, source):
    return CATALOG[source], source


def run(coro):
  return asyncio.run(coro)


def post(path, body):
  req = make_mocked_request("POST", path)
  req.json = mock.AsyncMock(return_value=body)
  return req


class TestModelSlots(unittest.TestCase):
  def test_select_into_either_slot(self):
    # chestnut plugged in: the on-device slot can still be managed
    params = FakeParams({"IsOffroad": True})
    s = Server(params, chestnut_present=True)
    res = run(s.handle_models_select(post("/api/models/select", {"index": 1, "source": "qcom"})))
    self.assertEqual("r1", params.values["ModelManager_DownloadRef"])
    self.assertEqual("qcom", json.loads(res.text)["source"])
    run(s.handle_models_select(post("/api/models/select", {"index": 7})))  # no source: the slot in use
    self.assertEqual("r7", params.values["ModelManager_DownloadRef"])

  def test_index_must_be_in_the_named_catalog(self):
    s = Server(FakeParams({"IsOffroad": True}), chestnut_present=False)
    with self.assertRaises(web.HTTPBadRequest):
      run(s.handle_models_select(post("/api/models/select", {"index": 7, "source": "qcom"})))
    with self.assertRaises(web.HTTPBadRequest):
      run(s.handle_models_select(post("/api/models/select", {"index": 1, "source": "nope"})))

  def test_select_needs_offroad(self):
    s = Server(FakeParams({"IsOffroad": False}), chestnut_present=False)
    with self.assertRaises(web.HTTPConflict):
      run(s.handle_models_select(post("/api/models/select", {"index": 1})))

  def test_list_by_source(self):
    s = Server(FakeParams({"IsOffroad": True}), chestnut_present=True)
    with mock.patch.object(Server, "_chestnut_hw", return_value=SimpleNamespace(state=None)):
      res = run(s.handle_models_list(make_mocked_request("GET", "/api/models?source=qcom")))
    self.assertEqual([("SMALL", "qcom")], [(b["internalName"], b["source"]) for b in json.loads(res.text)])


class TestFileMatches(unittest.TestCase):
  def test_hash_is_cached_until_the_file_changes(self):
    with tempfile.TemporaryDirectory() as d:
      path = os.path.join(d, "m.pkl")
      with open(path, "wb") as f:
        f.write(b"model")
      sha = hashlib.sha256(b"model").hexdigest()
      with mock.patch.object(models, "_compute_hash", wraps=models._compute_hash) as h:
        assert models._file_matches(path, sha.upper())
        assert models._file_matches(path, sha)
        self.assertEqual(1, h.call_count)
        with open(path, "wb") as f:
          f.write(b"other content")
        assert not models._file_matches(path, sha)
        self.assertEqual(2, h.call_count)
      assert not models._file_matches(os.path.join(d, "missing"), sha)


if __name__ == "__main__":
  unittest.main()
