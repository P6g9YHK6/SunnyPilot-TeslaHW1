/* ============ MODELS ============ */
/* The device keeps one selected model per slot: "qcom" runs on the comma's own GPU, "chestnut" on the
   external GPU. The model manager downloads a requested model into the slot whose catalog it comes from,
   so both slots can be managed here; the list shows one slot's catalog at a time. */
const MODEL_SLOTS = {
  qcom: { label: 'On-device', sub: "the comma's own GPU" },
  chestnut: { label: 'Chestnut', sub: 'external GPU, big models' },
};
let modelsData = null;   // { active, bundles, favorites, slot }
let modelsSlot = null;   // slot picked by the user; null follows the one the device uses
let modelsProgressInterval = null;
let modelsDoneBundle = null;  // the finished download already reloaded for, so it can't loop
let modelsStatus = { is_offroad: true, offroad_mode: false, engaged: false };
let modelsStatusInterval = null;

function stopModelsProgressPoll() {
  if (modelsProgressInterval) { clearInterval(modelsProgressInterval); modelsProgressInterval = null; }
}

function modelsLocked() { return !modelsStatus.is_offroad; }
function slotsKey(active) { return Object.entries(active.slots || {}).map(([k, v]) => `${k}:${v ? v.internalName : ''}`).join(','); }
function bundleFolder(b) { return ((b.overrides || []).find(o => o.key === 'folder') || {}).value || ''; }
function splitModelName(b) {
  const name = b.displayName || b.internalName || '';
  const m = name.match(/^(.*?)\s*\(([^)]+)\)\s*$/);
  return m ? { title: m[1], date: m[2] } : { title: name, date: '' };
}
/* With the chestnut selected but not usable, the device drives on the on-device model */
function drivingSlot(active) {
  if (active.activeSource === 'chestnut' && active.chestnutAvailable === false) return 'qcom';
  return active.activeSource || 'qcom';
}

/* ---- Poll offroad state and the slots while the page is open, so a change made elsewhere (device
   screen, chestnut coming up, a download finishing) shows without reloading. ---- */
function startModelsStatusPoll() {
  if (modelsStatusInterval) return;
  modelsStatusInterval = setInterval(async () => {
    try {
      const [s, active] = await Promise.all([
        api('/api/status', { silent: true }),
        api('/api/models/active', { silent: true }),
      ]);
      const statusChanged = s.is_offroad !== modelsStatus.is_offroad || s.offroad_mode !== modelsStatus.offroad_mode || s.engaged !== modelsStatus.engaged;
      modelsStatus = s;
      if (!modelsData) return;
      const prev = modelsData.active;
      if (active.activeSource !== prev.activeSource || active.chestnutPresent !== prev.chestnutPresent ||
          active.chestnutHardwareState !== prev.chestnutHardwareState || slotsKey(active) !== slotsKey(prev)) {
        await loadModels({ quiet: true });
      } else if (statusChanged) {
        renderModelsOffroadBanner();
        updateModelsToolbar();
        renderModelList();
      }
    } catch {}
  }, 3000);
}
function stopModelsStatusPoll() {
  clearInterval(modelsStatusInterval);
  modelsStatusInterval = null;
}

function renderModelsOffroadBanner() {
  const el = document.getElementById('models-offroad-banner');
  if (!el) return;
  const s = modelsStatus;
  let cls, text, btn = '';
  if (s.offroad_mode) {
    cls = 'offroad-banner-on'; text = '&#9989; Force offroad is on: model changes unlocked';
    btn = '<button class="btn btn-sm" onclick="setForceOffroad(false)">Turn off</button>';
  } else if (s.is_offroad) {
    cls = 'offroad-banner-on'; text = '&#9989; Parked: model changes unlocked';
  } else {
    cls = 'offroad-banner-off';
    text = s.engaged ? '&#128664; Engaged: model changes are locked' : '&#128664; Onroad: model changes are locked until offroad';
    if (!s.engaged) btn = '<button class="btn btn-sm btn-primary" onclick="confirmForceOffroad()">Force offroad</button>';
  }
  el.className = `offroad-banner models-offroad-banner ${cls}`;
  el.innerHTML = `<span>${text}</span>${btn}`;
}

function confirmForceOffroad() {
  showModal('Force offroad', '<p>openpilot stops its driving functions until you turn this off again, here or on the device.</p>', [
    { label: 'Cancel', cls: '' },
    { label: 'Force offroad', action: 'setForceOffroad(true)', cls: 'btn-primary' },
  ]);
}

async function setForceOffroad(on) {
  try {
    await api('/api/params/OffroadMode/bool', { method: 'PUT', body: JSON.stringify({ value: on }) });
    modelsStatus.offroad_mode = on;
    toast(on ? 'Force offroad on, unlocking in a few seconds' : 'Force offroad off', 'success');
    renderModelsOffroadBanner();
  } catch (e) {
    toast(`Could not change force offroad: ${e.message || e}`, 'error');
  }
}

function renderModelSlots() {
  const el = document.getElementById('model-slots');
  const a = modelsData.active;
  const slots = ['qcom', 'chestnut'];
  const driving = drivingSlot(a);
  el.innerHTML = slots.map(slot => {
    const b = (a.slots || {})[slot];
    const name = b ? splitModelName(b) : { title: 'Default model', date: '' };
    const notReady = slot === 'chestnut' && (!a.chestnutPresent || a.chestnutAvailable === false);
    const badge = notReady ? '<span class="slot-badge slot-badge-warn">Not ready</span>'
      : slot === driving ? '<span class="slot-badge slot-badge-on">Driving</span>' : '<span class="slot-badge">Standby</span>';
    const meta = b ? [`Gen ${b.generation ?? '?'}`, fmtRunner(b.runner), b.environment, b.is20hz ? '20 Hz' : ''].filter(Boolean).map(escHtml).join(' &middot; ') : 'built in';
    const shown = slot === modelsData.slot;
    return `<button class="model-slot${shown ? ' shown' : ''}" onclick="switchModelSlot('${slot}')">
      <div class="model-slot-head"><span class="model-slot-label">${MODEL_SLOTS[slot].label}</span>${badge}</div>
      <div class="model-slot-sub">${MODEL_SLOTS[slot].sub}</div>
      <div class="model-slot-name">${escHtml(name.title)}</div>
      <div class="model-slot-meta">${name.date ? escHtml(name.date) + ' &middot; ' : ''}${meta}</div>
    </button>`;
  }).join('');
}

function switchModelSlot(slot) {
  if (modelsData && modelsData.slot === slot) return;
  modelsSlot = slot;
  document.getElementById('model-list').innerHTML = '<p style="color:var(--text-dim)">Loading…</p>';
  loadModels({ quiet: true });
}

function renderModelsChestnutBanner() {
  const el = document.getElementById('models-chestnut-banner');
  if (!el) return;
  const parts = [];
  const sp = modelsData.active.staticProvisioning;
  if (sp && sp.outcomes) {
    const repaired = Object.entries(sp.outcomes).filter(([, outcome]) => outcome === 'refreshed');
    if (repaired.length) {
      parts.push(`<div class="diag-alert diag-alert-warn">Your default model was auto-repaired after the last update (${escHtml(repaired.map(([kind]) => kind).join(', '))}).</div>`);
    }
    // only the optional chestnut ("big") model can end up 'failed' without blocking the update
    if (sp.outcomes.big === 'failed') {
      parts.push('<div class="diag-alert diag-alert-crit">Chestnut model is missing or incompatible with this build and must be compiled on-device (chestnut linked, parked). Driving uses the on-device model meanwhile.</div>');
    }
  }
  el.innerHTML = parts.join('');
}

function updateModelsToolbar() {
  const locked = modelsLocked();
  ['model-clear-cache-btn', 'model-use-default-btn'].forEach(id => {
    const btn = document.getElementById(id);
    if (!btn) return;
    btn.disabled = locked;
    btn.title = locked ? 'Requires offroad' : '';
  });
  const count = document.getElementById('model-cache-size');
  if (count && modelsData) {
    const n = modelsData.bundles.length, cached = modelsData.bundles.filter(b => b.isCached).length;
    const usual = [...usualTags(modelsData.bundles)].join(', ');
    count.textContent = `${n} model${n !== 1 ? 's' : ''} · ${cached} downloaded${usual ? ` · ${usual} unless noted` : ''}`;
  }
}

async function loadModels(opts = {}) {
  // the first list can take seconds while the device checks the downloaded files
  if (!modelsData) document.getElementById('model-list').innerHTML = '<p style="color:var(--text-dim)">Loading models…</p>';
  try {
    const [active, favorites, status] = await Promise.all([
      api('/api/models/active'),
      api('/api/models/favorites'),
      api('/api/status', { silent: true }),
    ]);
    modelsStatus = status;
    const slot = modelsSlot || active.activeSource || 'qcom';
    const bundles = await api(`/api/models?source=${slot}`);
    modelsData = { active, bundles: bundles || [], favorites: favorites || [], slot };

    renderModelsOffroadBanner();
    renderModelSlots();
    renderModelsChestnutBanner();
    updateModelsToolbar();
    renderModelList();
    startModelsStatusPoll();

    if (!opts.quiet) {
      checkDownloadProgress();
      if (modelsProgressInterval) clearInterval(modelsProgressInterval);
      modelsProgressInterval = setInterval(checkDownloadProgress, 2000);
    }
  } catch (e) {
    document.getElementById('model-list').innerHTML = '<p style="color:var(--text-dim)">Failed to load models.</p>';
  }
}

function renderModelList() {
  if (!modelsData) return;
  const q = (document.getElementById('model-search').value || '').toLowerCase();
  const bundles = modelsData.bundles.filter(b => !q ||
    (b.displayName || '').toLowerCase().includes(q) ||
    (b.internalName || '').toLowerCase().includes(q) ||
    bundleFolder(b).toLowerCase().includes(q));
  renderBundleList(bundles);
}

function renderBundleList(bundles) {
  const container = document.getElementById('model-list');
  if (!bundles.length) {
    container.innerHTML = `<p style="color:var(--text-dim)">${modelsData.bundles.length ? 'No model matches the search.' : 'No models available. Try refreshing.'}</p>`;
    return;
  }
  const slot = modelsData.slot;
  const selected = (modelsData.active.slots || {})[slot];
  const usual = usualTags(modelsData.bundles);
  const favSet = new Set(modelsData.favorites);
  const locked = modelsLocked();
  const lockedAttr = locked ? 'disabled title="Requires offroad"' : '';

  const folders = {};
  bundles.forEach(b => { (folders[bundleFolder(b)] ||= []).push(b); });
  // newest folders first, unnamed last
  const folderOrder = Object.keys(folders).sort((a, b) => !a ? 1 : !b ? -1 : b.localeCompare(a));

  let html = '';
  folderOrder.forEach(folder => {
    // favorites first, then newest first
    const items = folders[folder].sort((a, b) => (favSet.has(b.ref) - favSet.has(a.ref)) || (b.index - a.index));
    html += '<div class="model-folder">';
    if (folder) html += `<div class="folder-title">${escHtml(folder)}</div>`;
    items.forEach(b => {
      const isActive = !!selected && b.internalName === selected.internalName;
      const isFav = favSet.has(b.ref);
      const isCached = !!b.isCached;
      const { title, date } = splitModelName(b);
      // only what sets this model apart from the rest of the list
      const tags = modelTags(b).filter(t => !usual.has(t)).map(t => `<span class="model-tag">${escHtml(t)}</span>`).join('');
      const cachedTag = isCached ? '<span class="model-tag model-tag-ok">Downloaded</span>' : '';
      const tuning = (b.overrides || []).filter(o => o.key !== 'folder').map(o => `${escHtml(o.key)} ${escHtml(o.value)}`).join(', ');
      const files = (b.models || []).map(m => m.artifact && m.artifact.fileName).filter(Boolean)
        .map(f => `<div class="model-file">${(b.cachedFiles || []).includes(f) ? '&#10003;' : '&middot;'} ${escHtml(f)}</div>`).join('');
      const primary = isActive
        ? '<span class="model-badge active-model">Selected</span>'
        : `<button class="btn btn-sm ${isCached ? 'btn-primary' : 'btn-download'}" ${lockedAttr} onclick="selectModel(${b.index})">${isCached ? 'Select' : 'Download'}</button>`;
      const del = isCached && !isActive
        ? `<button class="btn btn-sm btn-danger model-delete-btn" ${locked ? lockedAttr : 'title="Delete from disk"'} onclick="deleteModel(${b.index})">&#128465;</button>`
        : '';
      html += `<div class="model-item${isActive ? ' model-item-active' : ''}">
        <div class="model-item-head">
          <div class="model-item-info">
            <div class="model-item-name">${escHtml(title)}</div>
            ${date ? `<div class="model-item-date">${escHtml(date)}</div>` : ''}
          </div>
          <button class="fav-btn ${isFav ? 'active' : ''}" onclick="toggleFav(${b.index}, this)" title="Favorite">${isFav ? '★' : '☆'}</button>
        </div>
        <div class="model-tags">${tags}${cachedTag}</div>
        <details class="model-details"><summary>Details</summary>
          <div class="model-detail-row"><span>Name</span><span>${escHtml(b.internalName || '')}</span></div>
          ${tuning ? `<div class="model-detail-row"><span>Tuning</span><span>${tuning}</span></div>` : ''}
          <div class="model-detail-row"><span>Ref</span><span title="${escHtml(b.ref || '')}">${escHtml((b.ref || '').slice(0, 10))}</span></div>
          ${files ? `<div class="model-files">${files}</div>` : ''}
        </details>
        <div class="model-item-actions">${primary}${del}</div>
      </div>`;
    });
    html += '</div>';
  });
  container.innerHTML = html;
}

const filterModels = debounce(() => {
  toggleSearchClear('model');
  renderModelList();
}, 200);

function modelTags(b) {
  return [`Gen ${b.generation ?? '?'}`, fmtRunner(b.runner), b.environment || '', b.is20hz ? '20 Hz' : 'not 20 Hz'].filter(Boolean);
}

/* tags most models in the list share, so a card only shows what is different about it */
function usualTags(bundles) {
  const count = {};
  bundles.forEach(b => modelTags(b).forEach(t => { count[t] = (count[t] || 0) + 1; }));
  return new Set(Object.keys(count).filter(t => count[t] > bundles.length / 2));
}

function modelByIndex(index) {
  return modelsData && modelsData.bundles.find(b => b.index === index);
}

async function refreshModelList() {
  try {
    await api('/api/models/refresh', { method: 'POST' });
  } catch { return; }
  toast('Refreshing model list…', 'info');
  let attempts = 0;
  const poll = setInterval(async () => {
    attempts++;
    try {
      const bundles = await api(`/api/models?source=${modelsData ? modelsData.slot : ''}`, { silent: true });
      if (bundles && bundles.length) {
        clearInterval(poll);
        await loadModels({ quiet: true });
        toast('Model list updated', 'success');
        return;
      }
    } catch {}
    if (attempts >= 15) clearInterval(poll);
  }, 1000);
}

function selectModel(index) {
  const b = modelByIndex(index);
  if (!b) return;
  const verb = b.isCached ? 'Select' : 'Download';
  const slot = MODEL_SLOTS[modelsData.slot].label;
  const detail = b.isCached
    ? `Already downloaded: becomes the ${slot} model now.`
    : `Downloads it, then it becomes the ${slot} model.`;
  showModal(`${verb} model`, `<p><b>${escHtml(b.displayName || b.internalName)}</b></p><p>${detail}</p>`, [
    { label: 'Cancel', cls: '' },
    { label: verb, action: `doSelectModel(${index})`, cls: 'btn-primary' },
  ]);
}

async function doSelectModel(index) {
  const b = modelByIndex(index);
  if (!b) return;
  const name = b.displayName || b.internalName;
  try {
    await api('/api/models/select', { method: 'POST', body: JSON.stringify({ index, source: modelsData.slot }) });
  } catch (e) {
    toast(`Failed to ${b.isCached ? 'select' : 'start the download of'} ${name}`, 'error');
    return;
  }
  if (b.isCached) {
    toast(`Switched to ${name}`, 'success');
    // the model manager applies it within a second or two
    setTimeout(() => loadModels({ quiet: true }), 1500);
  } else {
    toast(`Download started: ${name}`, 'info');
    window.scrollTo({ top: 0, behavior: 'smooth' });
    modelsDoneBundle = null;
    if (modelsProgressInterval) clearInterval(modelsProgressInterval);
    modelsProgressInterval = setInterval(checkDownloadProgress, 2000);
    checkDownloadProgress();
  }
}

function deleteModel(index) {
  const b = modelByIndex(index);
  if (!b) return;
  showModal('Delete model', `<p>Delete <b>${escHtml(b.displayName || b.internalName)}</b> from disk?<br>You can download it again later.</p>`, [
    { label: 'Cancel', cls: '' },
    { label: 'Delete', action: `doDeleteModel(${index})`, cls: 'btn-danger' },
  ]);
}

async function doDeleteModel(index) {
  const b = modelByIndex(index);
  if (!b) return;
  try {
    const res = await api(`/api/models/${encodeURIComponent(b.internalName)}?source=${modelsData.slot}`, { method: 'DELETE' });
    toast(`Deleted ${b.displayName || b.internalName} (${res.deleted?.length || 0} files)`, 'success');
    loadModels({ quiet: true });
  } catch (e) {
    toast(`Delete failed: ${e.message || e}`, 'error');
  }
}

function selectDefaultModel() {
  const slot = MODEL_SLOTS[modelsData ? modelsData.slot : 'qcom'].label;
  showModal('Use default model', `<p>Go back to the built-in model for the ${slot} slot?</p>`, [
    { label: 'Cancel', cls: '' },
    { label: 'Use default', action: 'doSelectDefaultModel()', cls: 'btn-primary' },
  ]);
}

async function doSelectDefaultModel() {
  try {
    await api(`/api/models/select/default?source=${modelsData.slot}`, { method: 'POST' });
    toast('Switched to the default model', 'success');
    loadModels({ quiet: true });
  } catch (e) {
    toast(`Failed: ${e.message || e}`, 'error');
  }
}

async function cancelDownload() {
  try {
    await api('/api/models/cancel', { method: 'POST' });
    toast('Download cancelled', 'info');
    document.getElementById('model-dl-progress').classList.add('hidden');
  } catch {}
}

function clearModelCache() {
  showModal('Clear model cache', '<p>Remove every downloaded model except the ones selected in each slot?</p>', [
    { label: 'Cancel', cls: '' },
    { label: 'Clear', action: 'doClearModelCache()', cls: 'btn-danger' },
  ]);
}

async function doClearModelCache() {
  try {
    await api('/api/models/cache', { method: 'DELETE' });
    toast('Clearing the model cache…', 'success');
    setTimeout(() => loadModels({ quiet: true }), 2000);
  } catch (e) {
    toast(`Failed: ${e.message || e}`, 'error');
  }
}

async function toggleFav(index, btn) {
  const b = modelByIndex(index);
  if (!b || !b.ref) return;
  let refs = [...modelsData.favorites];
  refs = refs.includes(b.ref) ? refs.filter(r => r !== b.ref) : [...refs, b.ref];
  try {
    await api('/api/models/favorites', { method: 'POST', body: JSON.stringify({ refs }) });
  } catch { return; }
  modelsData.favorites = refs;
  renderModelList();
}

async function toggleSettingsFav(key, btn) {
  if (!key) return;
  let refs = [...settingsFavorites];
  if (refs.includes(key)) { refs = refs.filter(r => r !== key); }
  else { refs.push(key); }
  await api('/api/settings/favorites', { method: 'POST', body: JSON.stringify({ refs }) });
  settingsFavorites = refs;
  renderSettingsUI();
}

async function checkDownloadProgress() {
  try {
    const progress = await api('/api/models/progress');
    if (!progress || progress.error) {
      document.getElementById('model-dl-progress').classList.add('hidden');
      return;
    }
    const sel = progress.selectedBundle;
    // selectedBundle is a plain capnp struct field, never actually null/absent in the
    // JSON - once main_thread clears it server-side (manager.py's selected_bundle = None),
    // it serializes as a present-but-default ModelBundle (internalName: ""), which is
    // truthy in JS. Check internalName instead of sel itself, or this panel never hides
    // again after the first download of the process's lifetime.
    if (!sel || !sel.internalName) {
      modelsDoneBundle = null;
      document.getElementById('model-dl-progress').classList.add('hidden');
      return;
    }
    if (sel.internalName === modelsDoneBundle) {
      // the manager can keep reporting a finished download; it was already handled
      document.getElementById('model-dl-progress').classList.add('hidden');
      return;
    }
    document.getElementById('model-dl-progress').classList.remove('hidden');
    document.getElementById('dl-bundle-name').textContent = sel.displayName || sel.internalName || '';

    const allModels = sel.models || [];
    const MODEL_TYPES = ['Supercombo','Navigation','Vision','Policy','Off-Policy','On-Policy'];
    let html = '';
    let allDone = true;
    allModels.forEach(m => {
      const dp = m.artifact && m.artifact.downloadProgress;
      const mp = m.metadata && m.metadata.downloadProgress;
      if (!dp) return;
      /* Combine artifact + metadata into one bar; metadata is a small JSON so weight 90/10 */
      const artifactPct = dp.progress || 0;
      const metaPct     = (mp && mp.progress) || 0;
      const pct         = mp ? artifactPct * 0.9 + metaPct * 0.1 : artifactPct;
      const status      = dp.status; // drive status from artifact (the large file)
      const metaStatus  = mp ? mp.status : status;
      const combinedStatus = (status >= 2 && metaStatus >= 2) ? Math.max(status, metaStatus) : Math.min(status, metaStatus);
      const eta = dp.eta || 0;
      const statusText = fmtDownloadStatus(combinedStatus);
      const isFailed = combinedStatus === 4;
      const isDone = combinedStatus >= 2;
      const isCached = combinedStatus === 3;
      if (!isDone) allDone = false;
      let fillCls = '';
      if (isDone) fillCls = isCached ? ' cached' : (isFailed ? ' failed' : ' done');
      const typeLabel = m.type !== undefined ? (MODEL_TYPES[m.type] || 'Model') : 'Model';
      html += `<div class="progress-item">
        <div class="progress-header">
          <span class="progress-type">${typeLabel}</span>
          <span class="progress-status">${statusText}${!isDone && !isFailed ? ' ' + pct.toFixed(0) + '%' + (eta ? ' ETA ' + eta + 's' : '') : ''}</span>
        </div>
        <div class="progress-bar"><div class="progress-fill${fillCls}" style="width:${Math.max(pct,2)}%"></div></div>
      </div>`;
    });
    document.getElementById('dl-progress-items').innerHTML = html;

    if (allDone && html) {
      /* Download complete: stop polling and reload the list once */
      modelsDoneBundle = sel.internalName;
      if (modelsProgressInterval) { clearInterval(modelsProgressInterval); modelsProgressInterval = null; }
      setTimeout(() => { loadModels(); }, 1000);  // not quiet: restarts the poll so the next download shows
    }
  } catch {}
}
