import asyncio
import logging
import os
from typing import Any

from aiohttp import web

from openpilot.sunnypilot.models.fetcher import ModelFetcher
from openpilot.sunnypilot.models.helpers import get_active_bundle, get_selected_bundle, bundle_artifacts, _compute_hash, ACTIVE_BUNDLE_KEYS
from openpilot.sunnypilot.models.model_name import DEFAULT_MODEL
from openpilot.common.hardware.hw import Paths
from openpilot.common.hardware.usb import CHESTNUT_USABLE_STATES, CHESTNUT_STATE_LABELS, get_chestnut_hardware_state, get_usb_state
from openpilot.selfdrive.modeld.helpers import chestnut_compiled
from .base import PitStopBase

logger = logging.getLogger("pitstop")

# (path, size, mtime) -> sha256; hashing an 80 MB model takes seconds, so only rehash files that changed
_hash_cache: dict[tuple[str, int, float], str | None] = {}


def _file_matches(path: str, sha256: str) -> bool:
  try:
    st = os.stat(path)
  except OSError:
    return False
  key = (path, st.st_size, st.st_mtime)
  if key not in _hash_cache:
    _hash_cache[key] = _compute_hash(path)
  return _hash_cache[key] == sha256.lower()


def chestnut_has_model(params) -> bool:
  """A selected chestnut bundle is downloaded already compiled, so it counts like a built-in compiled big model."""
  return chestnut_compiled() or get_selected_bundle(params, "chestnut") is not None


def selected_chestnut_model(params) -> tuple[str | None, bool]:
  """The big model picked for the external GPU, and whether its file is on the comma."""
  bundle = get_selected_bundle(params, "chestnut")
  if bundle is None or not bundle.models:
    return None, False
  path = os.path.join(Paths.model_root(), bundle.models[0].artifact.fileName)
  return bundle.displayName, any(os.path.exists(p) for p in (path, path + ".chunkmanifest"))


class ModelMixin(PitStopBase):

  def _require_offroad(self):
    if not self.params.get_bool("IsOffroad"):
      raise web.HTTPConflict(text="Model changes are only allowed while the car is offroad")

  def _chestnut_present(self) -> bool:
    """VID/PID-only presence, matching deviceState.chestnutPresent - the exact
    signal ModelManagerSP.main_thread (sunnypilot/models/manager.py) uses to pick
    a bundle source. Using the firmware-string-strict
    selfdrive.modeld.helpers.chestnut_present() here instead (as this file used to)
    makes pitstop disagree with the running daemon whenever chestnut enumerates
    with mismatched/bootloader firmware - the daemon still treats chestnut as the
    active source, but pitstop would silently fall back to reporting qcom."""
    ds = self._device_state
    return bool(ds.chestnutPresent) if ds is not None else False

  def _active_source(self) -> str:
    return ModelFetcher.active_source(self._chestnut_present())

  def _source_from(self, value) -> str:
    """A slot named by the client ("qcom" or "chestnut"), or the one the device uses now. The model manager
    looks a requested ref up in both catalogs and downloads it into the matching slot, so either can be managed."""
    if value in (None, ""):
      return self._active_source()
    if value not in ModelFetcher.MODEL_SOURCES:
      raise web.HTTPBadRequest(text=f"unknown model source '{value}'")
    return value

  def _source_bundles(self, source: str):
    return ModelFetcher(self.params).get_bundles_for_source(source), source

  def _chestnut_hw(self):
    """Current chestnut hardware state, for annotating why a chestnut-sourced
    bundle isn't selectable right now (see openpilot.common.hardware.usb)."""
    try:
      usb_state = get_usb_state()
    except Exception:
      usb_state = []
    return get_chestnut_hardware_state(usb_state, self._chestnut_state, chestnut_has_model(self.params), self.params.get_bool("ChestnutActive"))

  async def _source_bundles_async(self, source: str):
    # get_bundles_for_source() does a blocking requests.get(timeout=10) on a cache miss/
    # expiry - run it off the event loop so one slow/expired fetch doesn't stall every
    # other pitstop request for up to 10s
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, self._source_bundles, source)

  @staticmethod
  def _cached_files(bundles) -> list[list[str]]:
    model_dir = Paths.model_root()
    return [[f for f, sha in bundle_artifacts(b) if _file_matches(os.path.join(model_dir, f), sha)] for b in bundles]

  async def handle_models_list(self, request):
    try:
      bundles, source = await self._source_bundles_async(self._source_from(request.query.get("source")))
      hw = self._chestnut_hw() if source == "chestnut" else None
      # informational: a chestnut model can still be downloaded and selected, it runs once the chestnut works
      unavailable_reason = CHESTNUT_STATE_LABELS[hw.state] if hw is not None and hw.state not in CHESTNUT_USABLE_STATES else None
      cached = await asyncio.get_running_loop().run_in_executor(None, self._cached_files, bundles)
      result = []
      for b, cached_files in zip(bundles, cached, strict=True):
        d = b.to_dict()
        d['source'] = source
        d['isCached'] = bool(cached_files) and len(cached_files) == len(bundle_artifacts(b))
        d['cachedFiles'] = cached_files
        if unavailable_reason is not None:
          d['unavailableReason'] = unavailable_reason
        result.append(d)
      return web.json_response(result)
    except web.HTTPException:
      raise
    except Exception as e:
      logger.exception("Failed to list models")
      return web.json_response({"error": str(e)}, status=500)

  async def handle_models_delete(self, request):
    self._require_offroad()
    name = request.match_info.get("name", "")
    if not name:
      raise web.HTTPBadRequest(text="Missing bundle name")
    source = self._source_from(request.query.get("source"))
    try:
      bundles, source = await self._source_bundles_async(source)
    except Exception as e:
      raise web.HTTPInternalServerError(text=str(e)) from e
    # short names repeat in the catalog ("PM" is two models), so a client that knows the ref sends it
    ref = request.query.get("ref")
    bundle = next((b for b in bundles if (b.ref == ref if ref else b.internalName == name)), None)
    if bundle is None:
      raise web.HTTPNotFound(text=f"Bundle '{name}' not found")
    # files can be shared, so keep whatever either slot uses
    in_use = [get_selected_bundle(self.params, s) for s in ACTIVE_BUNDLE_KEYS]
    if any(b is not None and (b.ref == bundle.ref if b.ref and bundle.ref else b.internalName == bundle.internalName) for b in in_use):
      raise web.HTTPConflict(text=f"Cannot delete '{name}': it is the currently active model")
    model_dir = Paths.model_root()
    deleted = []
    for fname, _ in bundle_artifacts(bundle):
      path = os.path.join(model_dir, fname)
      if os.path.isfile(path):
        try:
          os.remove(path)
          deleted.append(fname)
        except Exception as e:
          logger.warning(f"[MODEL] failed to remove {fname}: {e}")
    for model in getattr(bundle, 'models', []):
      artifact = getattr(model, 'artifact', None)
      if artifact and getattr(artifact, 'fileName', None) and len(getattr(artifact, 'chunks', []) or []) > 0:
        manifest = os.path.join(model_dir, artifact.fileName + '.chunkmanifest')
        if os.path.isfile(manifest):
          os.remove(manifest)
          deleted.append(artifact.fileName + '.chunkmanifest')
    logger.info(f"[MODEL] deleted {name} ({len(deleted)} files)")
    return web.json_response({"status": "ok", "deleted": deleted, "bundle": name})

  async def handle_models_active(self, request):
    source = self._active_source()
    active = get_active_bundle(self.params, chestnut=(source == "chestnut"))
    result: dict[str, Any] = active.to_dict() if active is not None else {"internalName": DEFAULT_MODEL, "displayName": DEFAULT_MODEL, "isDefault": True}

    result["activeSource"] = source
    result["chestnutPresent"] = self._chestnut_present()
    slots = {}
    for s in ACTIVE_BUNDLE_KEYS:
      b = get_selected_bundle(self.params, s)
      slots[s] = b.to_dict() if b is not None else None
    result["slots"] = slots
    if source == "chestnut":
      hw = self._chestnut_hw()
      result["chestnutHardwareState"] = hw.state.value
      result["chestnutHardwareLabel"] = CHESTNUT_STATE_LABELS[hw.state]
      result["chestnutAvailable"] = hw.state in CHESTNUT_USABLE_STATES

    return web.json_response(result)

  async def handle_models_select(self, request):
    self._require_offroad()
    try:
      body = await request.json()
    except Exception:
      raise web.HTTPBadRequest(text="Invalid JSON") from None
    index = body.get("index")
    if index is None:
      raise web.HTTPBadRequest(text="Missing 'index'")
    index = int(index)
    # validate against the catalog the client listed, so a stale index fails now instead of never downloading
    bundles, source = await self._source_bundles_async(self._source_from(body.get("source")))
    bundle = next((b for b in bundles if b.index == index), None)
    if bundle is None:
      raise web.HTTPBadRequest(text=f"index {index} not in the {source} model catalog; refresh the list and retry")
    if not bundle.ref:
      raise web.HTTPInternalServerError(text=f"Bundle '{bundle.internalName}' has no ref; cannot select")
    self.params.put("ModelManager_DownloadRef", bundle.ref)
    logger.info(f"[MODEL] selected {source} index {index} (ref={bundle.ref})")
    return web.json_response({"status": "ok", "index": index, "source": source})

  async def handle_models_select_default(self, request):
    self._require_offroad()
    source = self._source_from(request.query.get("source"))
    self.params.remove(ACTIVE_BUNDLE_KEYS[source])
    logger.info(f"[MODEL] reset to default ({source})")
    return web.json_response({"status": "ok"})

  async def handle_models_progress(self, request):
    if self._model_state is None:
      return web.json_response({"error": "no model state"}, status=503)
    state = self._model_state.to_dict()
    return web.json_response({
      "selectedBundle": state.get("selectedBundle"),
      "activeBundle": state.get("activeBundle"),
      "availableBundles": state.get("availableBundles", []),
      "activeSource": self._active_source(),
    })

  async def handle_models_cancel(self, request):
    self.params.remove("ModelManager_DownloadRef")
    logger.info("[MODEL] download cancelled")
    return web.json_response({"status": "ok"})

  async def handle_models_refresh(self, request):
    for _, suffix in ModelFetcher.MODEL_SOURCES.values():
      self.params.remove(f"ModelManager_LastSyncTime{suffix}")
    logger.info("[MODEL] refresh triggered")
    return web.json_response({"status": "ok"})

  async def handle_models_cache_clear(self, request):
    self._require_offroad()
    self.params.put_bool("ModelManager_ClearCache", True)
    logger.info("[MODEL] cache clear requested")
    return web.json_response({"status": "ok"})

  async def handle_models_favorites(self, request):
    if request.method == "GET":
      raw = self.params.get("ModelManager_Favs") or ""
      refs = [r for r in raw.split(";") if r]
      return web.json_response(refs)
    else:
      try:
        body = await request.json()
      except Exception:
        raise web.HTTPBadRequest(text="Invalid JSON") from None
      refs = body.get("refs", [])
      self.params.put("ModelManager_Favs", ";".join(refs))
      logger.info(f"[MODEL] favorites saved ({len(refs)} refs)")
      return web.json_response({"status": "ok", "count": len(refs)})
