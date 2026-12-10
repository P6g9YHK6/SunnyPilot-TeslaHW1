/* ============ MODELS ============ */
let modelsData = null;
let modelsProgressInterval = null;
let modelsDoneBundle = null;  // the finished download already reloaded for, so it can't loop
let modelsStatus = { is_offroad: true };
let modelsStatusInterval = null;

function stopModelsProgressPoll() {
  if (modelsProgressInterval) { clearInterval(modelsProgressInterval); modelsProgressInterval = null; }
}

/* ---- Poll offroad + chestnut hardware state while the Models page is active ----
   Offroad state uses the same pattern as Settings. Chestnut hardware state is
   checked here too (via the already-cheap /api/models/active) so a state change
   that happens while this page is left open - e.g. PCIe link coming up, or a
   firmware mismatch clearing - refreshes the bundle list/banner without needing
   an unrelated action (nav away/back, delete/select, download completing) to
   trigger it. Not folded into /api/status itself since that's polled by other
   pages too (Settings) that don't need the extra get_usb_state() sysfs walk. */
function startModelsStatusPoll() {
  if (modelsStatusInterval) return;
  modelsStatusInterval = setInterval(async () => {
    try {
      const [s, active] = await Promise.all([
        api('/api/status', { silent: true }),
        api('/api/models/active', { silent: true }),
      ]);
      const offroadChanged = s.is_offroad !== modelsStatus.is_offroad;
      const chestnutChanged = modelsData && (
        active.activeSource !== modelsData.active.activeSource ||
        active.chestnutHardwareState !== modelsData.active.chestnutHardwareState ||
        active.chestnutAvailable !== modelsData.active.chestnutAvailable
      );
      if (offroadChanged) {
        modelsStatus = s;
        updateModelsToolbar();
        renderModelsOffroadBanner();
      }
      if (chestnutChanged) {
        const bundles = await api('/api/models', { silent: true });
        refreshModelsData(active, bundles, modelsData.favorites);
      } else if (offroadChanged && modelsData) {
        renderBundleList(modelsData.bundles, modelsData.active, modelsData.favorites);
      }
    } catch {}
  }, 3000);
}
function stopModelsStatusPoll() {
  clearInterval(modelsStatusInterval);
  modelsStatusInterval = null;
}

function renderModelsOffroadBanner() {
  const toolbar = document.querySelector('#page-models .model-toolbar');
  if (!toolbar) return;
  let banner = document.getElementById('models-offroad-banner');
  if (!banner) {
    banner = document.createElement('div');
    banner.id = 'models-offroad-banner';
    toolbar.parentElement.insertBefore(banner, toolbar);
  }
  if (modelsStatus.is_offroad) {
    banner.className = 'offroad-banner offroad-banner-on';
    banner.innerHTML = '&#9989; Offroad &mdash; model changes unlocked';
  } else {
    banner.className = 'offroad-banner offroad-banner-off';
    banner.innerHTML = '&#128664; Onroad &mdash; <span class="badge-offroad">Offroad</span> model changes are locked until parked';
  }
}

function renderModelsChestnutBanner(active) {
  const toolbar = document.querySelector('#page-models .model-toolbar');
  if (!toolbar) return;
  let banner = document.getElementById('models-chestnut-banner');
  if (!banner) {
    banner = document.createElement('div');
    banner.id = 'models-chestnut-banner';
    toolbar.parentElement.insertBefore(banner, toolbar);
  }

  const parts = [];
  // chestnutAvailable is computed backend-side from the same CHESTNUT_USABLE_STATES
  // tuple that gates per-bundle selectability (handle_models_list) - reading it
  // here instead of re-deriving from chestnutHardwareState keeps this banner from
  // ever drifting out of sync with the buttons again (previously this excluded
  // 'degraded_link' while the backend treated it as usable, showing a red
  // "unavailable" banner over fully-enabled Select/Download buttons).
  if (active.activeSource === 'chestnut' && active.chestnutAvailable === false) {
    parts.push(`<div class="diag-alert diag-alert-warn">Chestnut models unavailable: ${escHtml(active.chestnutHardwareLabel || active.chestnutHardwareState)}</div>`);
  }
  const sp = active.staticProvisioning;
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
  banner.innerHTML = parts.join('');
}

function updateModelsToolbar() {
  const disabled = !modelsStatus.is_offroad;
  ['model-clear-cache-btn', 'model-use-default-btn'].forEach(id => {
    const btn = document.getElementById(id);
    if (!btn) return;
    btn.disabled = disabled;
    btn.title = disabled ? 'Requires offroad mode' : '';
  });
}

/* Shared by the initial page load and the status-poll's hardware-state-change
   refresh, so both paths update modelsData/the DOM identically. */
function refreshModelsData(active, bundles, favorites) {
  modelsData = { active, bundles, favorites };

  document.getElementById('active-model-name').textContent = active.displayName || active.internalName || '—';
  document.getElementById('active-model-source').textContent = active.activeSource === 'chestnut' ? 'Chestnut GPU' : 'On-Device (Qualcomm)';
  document.getElementById('active-model-runner').textContent = active.runner !== undefined ? fmtRunner(active.runner) : 'Stock';
  document.getElementById('active-model-gen').textContent = active.generation !== undefined ? active.generation : '—';
  document.getElementById('active-model-env').textContent = active.environment || '—';

  renderBundleList(bundles, active, favorites);
  renderModelsChestnutBanner(active);
}

async function loadModels() {
  try {
    const [active, bundles, favorites, status] = await Promise.all([
      api('/api/models/active'),
      api('/api/models'),
      api('/api/models/favorites'),
      api('/api/status', { silent: true }),
    ]);
    modelsStatus = status;
    refreshModelsData(active, bundles, favorites);

    updateModelsToolbar();
    renderModelsOffroadBanner();
    checkCacheSize();
    startModelsStatusPoll();

    /* Start progress polling */
    checkDownloadProgress();
    if (modelsProgressInterval) clearInterval(modelsProgressInterval);
    modelsProgressInterval = setInterval(checkDownloadProgress, 2000);
  } catch (e) {
    document.getElementById('model-list').innerHTML = '<p style="color:var(--text-dim)">Failed to load models.</p>';
  }
}

function renderBundleList(bundles, active, favorites) {
  const container = document.getElementById('model-list');
  if (!bundles || !bundles.length) {
    container.innerHTML = '<p style="color:var(--text-dim)">No models available. Try refreshing.</p>';
    return;
  }

  const activeRef = active.ref;
  const favSet = new Set(favorites || []);
  const isOffroad = modelsStatus.is_offroad;
  const lockedAttr = isOffroad ? '' : 'disabled';

  /* Group by folder from overrides */
  const folders = {};
  bundles.forEach(b => {
    const folder = b.overrides ? (b.overrides.find(o => o.key === 'folder') || {}).value || '' : '';
    if (!folders[folder]) folders[folder] = [];
    folders[folder].push(b);
  });

  /* Sort: favorites first within each folder */
  let html = '';
  const folderOrder = Object.keys(folders).sort((a, b) => {
    if (!a) return 1; if (!b) return -1;
    return a.localeCompare(b);
  });

  folderOrder.forEach(folder => {
    const items = folders[folder];
    html += `<div class="model-folder">`;
    if (folder) html += `<div class="folder-title">${folder}</div>`;
    items.forEach(b => {
      const isActive = b.ref === activeRef || b.internalName === active.internalName;
      const isFav = favSet.has(b.ref);
      const isCached = !!b.isCached;
      const safeDisplayName = (b.displayName || b.internalName).replace(/'/g,"\\'");
      const safeInternalName = (b.internalName || '').replace(/'/g,"\\'");
      const actionLabel = isCached ? 'Select' : 'Download';
      const actionCls   = isCached ? 'btn-primary' : 'btn-download';
      const deleteBtn   = isCached && !isActive
        ? `<button class="btn btn-sm btn-danger model-delete-btn" ${lockedAttr} onclick="deleteModel('${safeInternalName}', '${safeDisplayName}')" title="${isOffroad ? 'Delete from disk' : 'Requires offroad mode'}">🗑</button>`
        : '';
      const primaryAction = isActive
        ? '<span class="model-badge active-model">Active</span>'
        : b.unavailableReason
          ? `<span class="badge-reason" title="${escHtml(b.unavailableReason)}">${escHtml(b.unavailableReason)}</span>`
          : `<button class="btn btn-sm ${actionCls}" ${lockedAttr} title="${isOffroad ? '' : 'Requires offroad mode'}" onclick="selectModel(${b.index}, '${safeDisplayName}', ${isCached})">${actionLabel}</button>`;
      html += `<div class="model-item">
        <div class="model-item-info">
          <div class="model-item-name">${b.displayName || b.internalName}</div>
          <div class="model-item-meta">Gen ${b.generation || '?'} &middot; ${b.environment || '—'} &middot; ${fmtRunner(b.runner)}${b.is20hz ? ' &middot; 20Hz' : ''}${isCached ? ' &middot; <span class="meta-cached">cached</span>' : ''}</div>
        </div>
        <div class="model-item-actions">
          <button class="fav-btn ${isFav ? 'active' : ''}" onclick="toggleFav('${b.ref}', this)" title="Favorite">${isFav ? '★' : '☆'}</button>
          ${primaryAction}
          ${deleteBtn}
        </div>
      </div>`;
    });
    html += `</div>`;
  });

  container.innerHTML = html;
}

const filterModels = debounce(() => {
  if (!modelsData) return;
  toggleSearchClear('model');
  const query = document.getElementById('model-search').value.toLowerCase();
  const bundles = (modelsData.bundles || []).filter(b =>
    (b.displayName || '').toLowerCase().includes(query) ||
    (b.internalName || '').toLowerCase().includes(query)
  );
  renderBundleList(bundles, modelsData.active, modelsData.favorites);
}, 200);

async function refreshModelList() {
  await api('/api/models/refresh', { method: 'POST' });
  toast('Refreshing model list…', 'info');
  let attempts = 0;
  const poll = setInterval(async () => {
    attempts++;
    try {
      const bundles = await api('/api/models');
      if (bundles && bundles.length) {
        clearInterval(poll);
        await loadModels();
        toast('Model list updated', 'success');
      }
    } catch {}
    if (attempts >= 15) clearInterval(poll);
  }, 1000);
}

async function selectModel(index, name, isCached) {
  const verb = isCached ? 'Select' : 'Download';
  const detail = isCached
    ? 'Already cached — will switch to this model immediately.'
    : 'Not on device yet — a download will start.';
  showModal(`${verb} Model`,
    `<p><b>${name}</b></p><p>${detail}</p>`,
    [
      { label: 'Cancel', cls: '' },
      { label: verb, action: `doSelectModel(${index}, '${name.replace(/'/g,"\\'")}', ${!!isCached})`, cls: 'btn-primary' },
    ]
  );
}

async function doSelectModel(index, name, isCached) {
  try {
    await api('/api/models/select', { method: 'POST', body: JSON.stringify({ index }) });
    if (isCached) {
      toast(`Switched to ${name}`, 'success');
      loadModels();
    } else {
      toast(`Download started: ${name}`, 'info');
      /* Scroll to top so progress bar is visible */
      document.getElementById('page-models').scrollIntoView({ behavior: 'smooth', block: 'start' });
      window.scrollTo({ top: 0, behavior: 'smooth' });
      /* Start polling progress */
      modelsDoneBundle = null;
      if (modelsProgressInterval) clearInterval(modelsProgressInterval);
      modelsProgressInterval = setInterval(checkDownloadProgress, 2000);
      checkDownloadProgress();
    }
  } catch (e) {
    toast(`Failed to ${isCached ? 'select' : 'start download for'} ${name}`, 'error');
  }
}

async function deleteModel(internalName, displayName) {
  showModal('Delete Model', `<p>Delete <b>${escHtml(displayName)}</b> from disk?<br>You can re-download it later.</p>`, [
    { label: 'Cancel', action: '', cls: '' },
    { label: 'Delete', action: `doDeleteModel('${internalName.replace(/'/g,"\\'")}','${displayName.replace(/'/g,"\\'")}')`, cls: 'btn-danger' },
  ]);
}

async function doDeleteModel(internalName, displayName) {
  try {
    const res = await api(`/api/models/${encodeURIComponent(internalName)}`, { method: 'DELETE' });
    toast(`Deleted ${displayName} (${res.deleted?.length || 0} files)`, 'success');
    loadModels();
  } catch (e) {
    toast(`Delete failed: ${e.message || e}`, 'error');
  }
}

async function selectDefaultModel() {
  showModal('Use Default Model', `<p>Switch to the default built-in model?</p>`, [
    { label: 'Cancel', action: '', cls: '' },
    { label: 'Use Default', action: `api('/api/models/select/default',{method:'POST'})&&toast('Switched to default model','success')&&loadModels()`, cls: 'btn-primary' },
  ]);
}

async function cancelDownload() {
  await api('/api/models/cancel', { method: 'POST' });
  toast('Download cancelled', 'info');
  document.getElementById('model-dl-progress').classList.add('hidden');
}

async function clearModelCache() {
  showModal('Clear Model Cache', `<p>Remove all downloaded models except the active one?</p>`, [
    { label: 'Cancel', action: '', cls: '' },
    { label: 'Clear', action: `api('/api/models/cache',{method:'DELETE'})&&toast('Cache clearing triggered','success')`, cls: 'btn-danger' },
  ]);
}

async function toggleFav(ref, btn) {
  if (!ref) return;
  const current = await api('/api/models/favorites');
  let refs = current || [];
  if (refs.includes(ref)) {
    refs = refs.filter(r => r !== ref);
  } else {
    refs.push(ref);
  }
  await api('/api/models/favorites', { method: 'POST', body: JSON.stringify({ refs }) });
  btn.classList.toggle('active');
  btn.textContent = btn.classList.contains('active') ? '★' : '☆';
  if (modelsData) modelsData.favorites = refs;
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

async function checkCacheSize() {
  try {
    const [active, bundles] = await Promise.all([
      api('/api/models/active'),
      api('/api/models'),
    ]);
    /* Count models in bundle to estimate - real size would need disk check */
    document.getElementById('model-cache-size').textContent = `${bundles.length} model${bundles.length !== 1 ? 's' : ''} available`;
  } catch {}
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
      setTimeout(() => { loadModels(); }, 1000);
    }
  } catch {}
}
