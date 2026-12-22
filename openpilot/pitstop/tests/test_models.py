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


  def test_favorites_are_read_back(self):
    s = Server(FakeParams(), chestnut_present=False)
    run(s.handle_models_favorites(post("/api/models/favorites", {"refs": ["r1", "r7"]})))
    res = run(s.handle_models_favorites(make_mocked_request("GET", "/api/models/favorites")))
    self.assertEqual(["r1", "r7"], json.loads(res.text))

  def test_delete_goes_by_ref_when_names_repeat(self):
    twins = [bundle(1, "PM", "old", "old.pkl", "a"), bundle(2, "PM", "new", "new.pkl", "b")]
    s = Server(FakeParams({"IsOffroad": True}), chestnut_present=False)

    def delete(ref):
      return run(s.handle_models_delete(make_mocked_request("DELETE", f"/api/models/PM?source=qcom&ref={ref}", match_info={"name": "PM"})))

    with tempfile.TemporaryDirectory() as d:
      for name in ("old.pkl", "new.pkl"):
        open(os.path.join(d, name), "w").close()
      with mock.patch.dict(CATALOG, {"qcom": twins}), mock.patch.object(models.Paths, "model_root", return_value=d), \
           mock.patch.object(models, "get_selected_bundle", side_effect=lambda _, source: twins[0] if source == "qcom" else None):
        self.assertEqual(["new.pkl"], json.loads(delete("new").text)["deleted"])
        with self.assertRaises(web.HTTPConflict):
          delete("old")
      self.assertEqual(["old.pkl"], os.listdir(d))

  def test_selected_chestnut_bundle_counts_as_compiled(self):
    for selected in (None, bundle(7, "BIG", "r7")):
      with mock.patch.object(models, "get_selected_bundle", return_value=selected), mock.patch.object(models, "chestnut_compiled", return_value=False):
        self.assertEqual(selected is not None, models.chestnut_has_model(FakeParams()))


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
