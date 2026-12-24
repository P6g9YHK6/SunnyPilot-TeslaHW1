/* ============ MODELS ============ */
/* The device keeps one selected model per slot: small ("qcom") runs on the comma's own GPU, large ("chestnut")
   on the external GPU. The model manager downloads a requested model into the slot whose catalog it comes from,
   so both can be managed here whether or not the external GPU is connected. */
const MODEL_SLOTS = {
  qcom: { label: 'Small model', plural: 'small models', runs: "The comma's own GPU" },
  chestnut: { label: 'Large model', plural: 'large models', runs: 'External GPU' },
};
const MODEL_SORTS = { newest: 'Newest first', oldest: 'Oldest first', name: 'Name, A to Z', cached: 'Downloaded first' };
const MODEL_GROUPS = { folder: 'Collection', year: 'Year', none: 'No groups' };
const MODEL_ENVS = { release: 'Release', master: 'Master', development: 'Development' };
/* A filter is only offered when the list has more than one value for it */
const MODEL_FACETS = [
  { key: 'folder', label: 'Collection', of: b => bundleFolder(b) || 'Other' },
  { key: 'year', label: 'Year', of: b => modelYear(b) },
  { key: 'env', label: 'Release channel', of: b => MODEL_ENVS[b.environment] || b.environment || 'Unknown' },
  { key: 'gen', label: 'Generation', of: b => `Gen ${b.generation ?? '?'}` },
];
let modelsData = null;   // { active, bundles, favorites, slot }
let modelsSlot = null;   // slot picked by the user; null follows the one the device uses
let modelsLoadId = 0;    // only the latest load may draw
const modelsCatalog = {};  // slot -> its last list, so switching is instant
const modelsFilters = { qcom: newModelFilter(), chestnut: newModelFilter() };
const modelsOpen = {};   // group headers the user opened or closed
const modelsView = {
  sort: savedChoice('pitstop_model_sort', MODEL_SORTS, 'newest'),
  group: savedChoice('pitstop_model_group', MODEL_GROUPS, 'folder'),
};
let modelsProgressInterval = null;
let modelsDoneBundle = null;  // ref of the ended download that was already handled
let modelsStatus = { is_offroad: true, offroad_mode: false, engaged: false };
let modelsStatusInterval = null;

function stopModelsProgressPoll() {
  if (modelsProgressInterval) { clearInterval(modelsProgressInterval); modelsProgressInterval = null; }
}

function modelsLocked() { return !modelsStatus.is_offroad; }
function slotsKey(active) { return Object.entries(active.slots || {}).map(([k, v]) => `${k}:${v ? v.ref || v.internalName : ''}`).join(','); }
function bundleFolder(b) { return ((b.overrides || []).find(o => o.key === 'folder') || {}).value || ''; }
function splitModelName(b) {
  const name = b.displayName || b.internalName || '';
  const m = name.match(/^(.*?)\s*\(([^)]+)\)\s*$/);
  return m ? { title: m[1], date: m[2] } : { title: name, date: '' };
}
function newModelFilter() { return { fav: false, cached: false, folder: new Set(), year: new Set(), env: new Set(), gen: new Set() }; }
function savedChoice(key, choices, fallback) {
  const v = localStorage.getItem(key);
  return Object.hasOwn(choices, v) ? v : fallback;
}
function modelTime(b) { return Date.parse(splitModelName(b).date) || 0; }
function modelYear(b) { const t = modelTime(b); return t ? String(new Date(t).getFullYear()) : 'No date'; }
/* short names repeat in the catalog, the ref doesn't */
function sameModel(a, b) { return !!a && !!b && (a.ref && b.ref ? a.ref === b.ref : a.internalName === b.internalName); }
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
        renderModelSlots();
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

/* Which model drives. An empty large slot does not fall back to the selected small model: with the external GPU
   connected the comma then runs its built-in one. */
function modelDriver(a) {
  const small = a.slots?.qcom, large = a.slots?.chestnut;
  const name = b => `<b>${escHtml(splitModelName(b).title)}</b>`;
  const parked = modelsStatus.is_offroad;
  const verb = parked ? 'will drive' : 'is driving';
  const smallName = small ? name(small) : 'the built-in small model';
  const cap = t => t.charAt(0).toUpperCase() + t.slice(1);
  if (!a.chestnutPresent) {
    return { slot: 'qcom', text: `${cap(smallName)} ${verb}: no external GPU is connected.${large ? ` ${name(large)} takes over once it is.` : ''}` };
  }
  if (!large) return { slot: null, text: `The built-in small model ${verb}: the external GPU is connected, but no large model is selected.` };
  if (!parked && a.chestnutAvailable === false) {
    return { slot: 'qcom', text: `${cap(smallName)} is driving: the external GPU isn't ready (${escHtml(a.chestnutHardwareLabel || 'unknown state')}).` };
  }
  return { slot: 'chestnut', text: `${name(large)} ${verb} on the external GPU. ${cap(smallName)} takes over if the GPU fails.` };
}

function renderModelSlots() {
  const a = modelsData.active;
  const driver = modelDriver(a);
  document.getElementById('model-driver').innerHTML = driver.text;
  document.getElementById('model-slots').innerHTML = Object.keys(MODEL_SLOTS).map(slot => {
    const b = (a.slots || {})[slot];
    const large = slot === 'chestnut';
    const name = b ? splitModelName(b) : { title: large ? 'None selected' : 'Built-in', date: '' };
    const badge = slot === driver.slot ? `<span class="slot-badge slot-badge-on">${modelsStatus.is_offroad ? 'Will drive' : 'Driving'}</span>`
      : large && !a.chestnutPresent ? '<span class="slot-badge slot-badge-warn">GPU not connected</span>'
      : !b ? '' : large ? '<span class="slot-badge slot-badge-warn">GPU not ready</span>'
      : `<span class="slot-badge">${driver.slot ? 'Backup' : 'Not used'}</span>`;
    const shown = slot === modelsData.slot;
    return `<button class="model-slot${shown ? ' shown' : ''}" role="tab" aria-selected="${shown}" onclick="switchModelSlot('${slot}')">
      <div class="model-slot-head"><span class="model-slot-label">${MODEL_SLOTS[slot].label}</span>${badge}</div>
      <div class="model-slot-name">${escHtml(name.title)}</div>
      <div class="model-slot-meta">${name.date ? escHtml(name.date) + ' &middot; ' : ''}${MODEL_SLOTS[slot].runs}</div>
    </button>`;
  }).join('');
}

function switchModelSlot(slot) {
  if (!modelsData || modelsData.slot === slot) return;
  modelsSlot = slot;
  document.getElementById('model-search').value = '';
  toggleSearchClear('model');
  modelsData = { ...modelsData, slot, bundles: modelsCatalog[slot] || [] };
  renderModelSlots();
  updateModelsToolbar();
  if (modelsCatalog[slot]) renderModelList();
  else document.getElementById('model-list').innerHTML = '<p style="color:var(--text-dim)">Loading…</p>';
  loadModels({ quiet: true });
}

/* ---- Filter, sort and group ---- */
function modelMatches(b, skip) {
  const f = modelsFilters[modelsData.slot];
  if (f.fav && !modelsData.favorites.includes(b.ref)) return false;
  if (f.cached && !b.isCached) return false;
  if (MODEL_FACETS.some(x => x.key !== skip && f[x.key].size && !f[x.key].has(x.of(b)))) return false;
  const q = (document.getElementById('model-search').value || '').trim().toLowerCase();
  return !q || [b.displayName, b.internalName, bundleFolder(b)].some(t => (t || '').toLowerCase().includes(q));
}

function sortModels(bundles) {
  const newest = (a, b) => modelTime(b) - modelTime(a) || b.index - a.index;
  const by = {
    newest,
    oldest: (a, b) => newest(b, a),
    name: (a, b) => splitModelName(a).title.localeCompare(splitModelName(b).title, undefined, { numeric: true }) || newest(a, b),
    cached: (a, b) => !!b.isCached - !!a.isCached || newest(a, b),
  };
  return [...bundles].sort(by[modelsView.sort]);
}

/* [label, models] in the order of their first model; by name, the groups go by name too */
function groupModels(sorted) {
  const facet = MODEL_FACETS.find(x => x.key === modelsView.group);
  if (!facet) return [['', sorted]];
  const groups = new Map();
  sorted.forEach(b => { const g = facet.of(b); groups.set(g, [...(groups.get(g) || []), b]); });
  const out = [...groups];
  return modelsView.sort === 'name' ? out.sort((a, b) => a[0].localeCompare(b[0], undefined, { numeric: true })) : out;
}

function modelFacets() {
  return MODEL_FACETS.map(x => {
    const values = [...new Set(modelsData.bundles.map(x.of))]
      .sort((a, b) => ['year', 'gen'].includes(x.key) ? b.localeCompare(a, undefined, { numeric: true }) : a.localeCompare(b));
    const matching = modelsData.bundles.filter(b => modelMatches(b, x.key));
    return { ...x, values: values.map(v => ({ v, n: matching.filter(b => x.of(b) === v).length })) };
  }).filter(x => x.values.length > 1);
}

function modelFacetPicks() {
  const f = modelsFilters[modelsData.slot];
  return MODEL_FACETS.flatMap(x => [...f[x.key]].map(v => ({ key: x.key, v })));
}

function modelChip(label, on, action, attrs = '') {
  return `<button class="mdl-chip${on ? ' on' : ''}" aria-pressed="${on}" onclick="${action}" ${attrs}>${label}</button>`;
}

function updateModelsToolbar() {
  const locked = modelsLocked();
  const clear = document.getElementById('model-clear-cache-btn');
  clear.disabled = locked;
  clear.title = locked ? 'Requires offroad' : '';
  const f = modelsFilters[modelsData.slot];
  const picks = modelFacetPicks();
  const favs = modelsData.bundles.filter(b => modelsData.favorites.includes(b.ref)).length;
  const cached = modelsData.bundles.filter(b => b.isCached).length;
  document.getElementById('model-search').placeholder = `Search ${MODEL_SLOTS[modelsData.slot].plural}…`;
  document.getElementById('model-bar').innerHTML =
    modelChip(`&#9733; Favorites <i>${favs}</i>`, f.fav, "toggleModelFlag('fav')") +
    modelChip(`&#10003; Downloaded <i>${cached}</i>`, f.cached, "toggleModelFlag('cached')") +
    modelChip(`Filters${picks.length ? ` <i>${picks.length}</i>` : ''}`, picks.length > 0, 'openModelFilters()', 'aria-haspopup="dialog"') +
    modelChip(`Sort: ${MODEL_SORTS[modelsView.sort]}`, false, 'openModelSort()', 'aria-haspopup="dialog"');
  document.getElementById('model-active-filters').innerHTML = picks.map(p =>
    `<button class="mdl-chip on" data-v="${escHtml(p.v)}" onclick="toggleModelFacet('${p.key}', this.dataset.v)" aria-label="Remove filter ${escHtml(p.v)}">${escHtml(p.v)} &#10005;</button>`).join('');
}

function modelsFilterChanged() {
  updateModelsToolbar();
  renderModelList();
  if (document.getElementById('model-filter-sheet')) renderModelFilterSheet();
}
function toggleModelFlag(key) {
  const f = modelsFilters[modelsData.slot];
  f[key] = !f[key];
  modelsFilterChanged();
}
function toggleModelFacet(key, value) {
  const set = modelsFilters[modelsData.slot][key];
  if (!set.delete(value)) set.add(value);
  modelsFilterChanged();
}
function clearModelFilters() {
  modelsFilters[modelsData.slot] = newModelFilter();
  document.getElementById('model-search').value = '';
  toggleSearchClear('model');
  modelsFilterChanged();
}

function openModelFilters() {
  showModal(`Filter ${MODEL_SLOTS[modelsData.slot].plural}`, '<div class="mdl-sheet" id="model-filter-sheet"></div>', []);
  renderModelFilterSheet();
}
function renderModelFilterSheet() {
  const f = modelsFilters[modelsData.slot];
  const sheet = document.getElementById('model-filter-sheet');
  const scroll = sheet.querySelector('.mdl-sheet-body')?.scrollTop || 0;
  const n = modelsData.bundles.filter(b => modelMatches(b)).length;
  sheet.innerHTML = `<div class="mdl-sheet-body">
      <h4>Show only</h4>
      <div class="mdl-chips">${modelChip('&#9733; Favorites', f.fav, "toggleModelFlag('fav')")}${modelChip('&#10003; Downloaded', f.cached, "toggleModelFlag('cached')")}</div>
      ${modelFacets().map(x => `<h4>${x.label}</h4><div class="mdl-chips">${x.values.map(({ v, n: count }) =>
        modelChip(`${escHtml(v)} <i>${count}</i>`, f[x.key].has(v), `toggleModelFacet('${x.key}', this.dataset.v)`,
          `data-v="${escHtml(v)}"${count || f[x.key].has(v) ? '' : ' disabled'}`)).join('')}</div>`).join('')}
    </div>
    <div class="mdl-sheet-foot">
      <button class="btn" onclick="clearModelFilters()">Clear all</button>
      <button class="btn btn-primary" onclick="closeModal()">Show ${n} model${n === 1 ? '' : 's'}</button>
    </div>`;
  sheet.querySelector('.mdl-sheet-body').scrollTop = scroll;
}

function openModelSort() {
  const row = (kind, choices) => Object.entries(choices).map(([k, label]) =>
    modelChip(label, modelsView[kind] === k, `setModelView('${kind}', '${k}')`)).join('');
  showModal('Sort and group', `<div class="mdl-sheet"><div class="mdl-sheet-body">
      <h4>Sort by</h4><div class="mdl-chips">${row('sort', MODEL_SORTS)}</div>
      <h4>Group by</h4><div class="mdl-chips">${row('group', MODEL_GROUPS)}</div>
    </div>
    <div class="mdl-sheet-foot"><button class="btn btn-primary" onclick="closeModal()">Done</button></div></div>`, []);
}
function setModelView(kind, value) {
  modelsView[kind] = value;
  localStorage.setItem(`pitstop_model_${kind}`, value);
  updateModelsToolbar();
  renderModelList();
  openModelSort();
}

function toggleModelGroup(btn) {
  const open = btn.getAttribute('aria-expanded') !== 'true';
  modelsOpen[`${modelsData.slot}|${modelsView.group}|${btn.dataset.v}`] = open;
  btn.setAttribute('aria-expanded', open);
  btn.nextElementSibling.classList.toggle('hidden', !open);
}

async function loadModels(opts = {}) {
  const id = ++modelsLoadId;
  // the first list can take seconds while the device checks the downloaded files
  if (!modelsData) document.getElementById('model-list').innerHTML = '<p style="color:var(--text-dim)">Loading models…</p>';
  try {
    const [active, favorites, status] = await Promise.all([
      api('/api/models/active'),
      api('/api/models/favorites'),
      api('/api/status', { silent: true }),
    ]);
    const slot = modelsSlot || active.activeSource || 'qcom';
    const bundles = await api(`/api/models?source=${slot}`) || [];
    modelsCatalog[slot] = bundles;
    if (id !== modelsLoadId) return;
    modelsStatus = status;
    modelsData = { active, bundles, favorites: favorites || [], slot };

    renderModelsOffroadBanner();
    renderModelSlots();
    updateModelsToolbar();
    renderModelList();
    startModelsStatusPoll();
    const other = slot === 'qcom' ? 'chestnut' : 'qcom';
    if (!modelsCatalog[other]) api(`/api/models?source=${other}`, { silent: true }).then(l => { modelsCatalog[other] ||= l; }).catch(() => {});

    if (!opts.quiet) {
      checkDownloadProgress();
      if (modelsProgressInterval) clearInterval(modelsProgressInterval);
      modelsProgressInterval = setInterval(checkDownloadProgress, 2000);
    }
  } catch (e) {
    if (id === modelsLoadId) document.getElementById('model-list').innerHTML = '<p style="color:var(--text-dim)">Failed to load models.</p>';
  }
}

function renderModelList() {
  if (!modelsData) return;
  const container = document.getElementById('model-list');
  const slot = modelsData.slot;
  const f = modelsFilters[slot];
  const narrowed = f.fav || f.cached || modelFacetPicks().length > 0 || !!document.getElementById('model-search').value.trim();
  if (!modelsData.bundles.length) {
    container.innerHTML = '<p style="color:var(--text-dim)">No models available. Try refreshing the list.</p>';
    return;
  }
  const found = sortModels(modelsData.bundles.filter(b => modelMatches(b)));
  const count = `<div class="mdl-count"><span>${narrowed ? `${found.length} of ${modelsData.bundles.length}` : found.length} ${MODEL_SLOTS[slot].plural}</span>${
    narrowed ? '<button class="btn" onclick="clearModelFilters()">Clear filters</button>' : ''}</div>`;
  if (!found.length) {
    container.innerHTML = `${count}<p style="color:var(--text-dim)">No model matches these filters.</p>`;
    return;
  }
  const selected = (modelsData.active.slots || {})[slot];
  const usual = usualTags(modelsData.bundles);
  const groups = groupModels(found);
  const html = groups.map(([label, items], i) => {
    const cards = `<div class="model-folder">${items.map(b => modelCard(b, selected, usual)).join('')}</div>`;
    if (!label) return cards;
    // long lists start folded, except the first group and the one with the selected model
    const open = modelsOpen[`${slot}|${modelsView.group}|${label}`] ?? (narrowed || i === 0 || items.some(b => sameModel(b, selected)));
    return `<section class="mdl-group">
      <button class="mdl-group-head" data-v="${escHtml(label)}" aria-expanded="${open}" onclick="toggleModelGroup(this)"><span>${escHtml(label)}</span><i>${items.length}</i></button>
      <div class="${open ? '' : 'hidden'}">${cards}</div>
    </section>`;
  }).join('');
  container.innerHTML = count + (narrowed ? '' : defaultModelCard(slot, selected)) + html;
}

/* The way back to no selection, as the first entry of the list */
function defaultModelCard(slot, selected) {
  const large = slot === 'chestnut';
  const action = selected
    ? `<button class="btn" ${modelsLocked() ? 'disabled title="Requires offroad"' : ''} onclick="selectDefaultModel()">${large ? 'Use none' : 'Use built-in'}</button>`
    : '<span class="model-badge active-model">Selected</span>';
  return `<div class="model-item mdl-default${selected ? '' : ' model-item-active'}">
    <div class="model-item-info">
      <div class="model-item-name">${large ? 'No large model' : 'Built-in small model'}</div>
      <div class="model-item-date">${large ? 'The built-in small model drives, even with the GPU connected' : 'Comes with this version, nothing to download'}</div>
    </div>${action}</div>`;
}

function modelCard(b, selected, usual) {
  const isActive = sameModel(b, selected);
  const isFav = modelsData.favorites.includes(b.ref);
  const isCached = !!b.isCached;
  const locked = modelsLocked();
  const lockedAttr = locked ? 'disabled title="Requires offroad"' : '';
  const { title, date } = splitModelName(b);
  // only what sets this model apart from the rest of the list
  const tags = modelTags(b).filter(t => !usual.has(t));
  if (modelsView.group !== 'folder' && bundleFolder(b)) tags.unshift(bundleFolder(b));
  const tuning = (b.overrides || []).filter(o => o.key !== 'folder').map(o => `${escHtml(o.key)} ${escHtml(o.value)}`).join(', ');
  const files = (b.models || []).map(m => m.artifact && m.artifact.fileName).filter(Boolean)
    .map(f => `<div class="model-file">${(b.cachedFiles || []).includes(f) ? '&#10003;' : '&middot;'} ${escHtml(f)}</div>`).join('');
  const primary = isActive
    ? '<span class="model-badge active-model">Selected</span>'
    : `<button class="btn ${isCached ? 'btn-primary' : 'btn-download'}" ${lockedAttr} onclick="selectModel(${b.index})">${isCached ? 'Use' : 'Download'}</button>`;
  const del = isCached && !isActive
    ? `<button class="btn btn-danger" ${lockedAttr} onclick="deleteModel(${b.index})">Delete</button>` : '';
  return `<div class="model-item${isActive ? ' model-item-active' : ''}">
    <div class="model-item-head">
      <div class="model-item-info">
        <div class="model-item-name">${escHtml(title)}</div>
        ${date ? `<div class="model-item-date">${escHtml(date)}</div>` : ''}
      </div>
      <button class="fav-btn ${isFav ? 'active' : ''}" onclick="toggleFav(${b.index}, this)" aria-pressed="${isFav}" aria-label="Favorite">${isFav ? '★' : '☆'}</button>
    </div>
    <div class="model-tags">${tags.map(t => `<span class="model-tag">${escHtml(t)}</span>`).join('')}${isCached ? '<span class="model-tag model-tag-ok">Downloaded</span>' : ''}</div>
    <details class="model-details"><summary>Details</summary>
      <div class="model-detail-row"><span>Short name</span><span>${escHtml(b.internalName || '')}</span></div>
      <div class="model-detail-row"><span>Type</span><span>${modelTags(b).map(escHtml).join(', ')}</span></div>
      ${tuning ? `<div class="model-detail-row"><span>Tuning</span><span>${tuning}</span></div>` : ''}
      <div class="model-detail-row"><span>Ref</span><span>${escHtml((b.ref || '').slice(0, 10))}</span></div>
      ${files ? `<div class="model-files">${files}</div>` : ''}
    </details>
    <div class="model-item-actions">${primary}${del}</div>
  </div>`;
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
  const verb = b.isCached ? 'Use' : 'Download';
  const slot = MODEL_SLOTS[modelsData.slot].label.toLowerCase();
  const detail = b.isCached ? `It becomes your ${slot} now.` : `It becomes your ${slot} when the download is done. Keep the car switched off until then: switching it on stops the download.`;
  showModal(`${verb} model`, `<p><b>${escHtml(b.displayName || b.internalName)}</b></p><p>${detail}</p>`, [
    { label: 'Cancel', cls: '' },
    { label: verb, action: `doSelectModel(${index})`, cls: 'btn-primary' },
  ]);
}

function doSelectModel(index) {
  const b = modelByIndex(index);
  if (b) return requestModel(b, modelsData.slot);
}

async function requestModel(b, slot) {
  const name = b.displayName || b.internalName;
  try {
    await api('/api/models/select', { method: 'POST', body: JSON.stringify({ index: b.index, source: slot }) });
  } catch (e) {
    toast(`Failed to ${b.isCached ? 'select' : 'start the download of'} ${name}`, 'error');
    return;
  }
  modelsDoneBundle = null;
  setStoppedDownload(null);
  if (b.isCached) {
    toast(`Switched to ${name}`, 'success');
    // the model manager applies it within a second or two
    setTimeout(() => loadModels({ quiet: true }), 1500);
  } else {
    modelsStarting = { ref: b.ref, name, since: Date.now() };
    window.scrollTo({ top: 0, behavior: 'smooth' });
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
    const res = await api(`/api/models/${encodeURIComponent(b.internalName)}?source=${modelsData.slot}&ref=${encodeURIComponent(b.ref || '')}`, { method: 'DELETE' });
    toast(`Deleted ${b.displayName || b.internalName} (${res.deleted?.length || 0} files)`, 'success');
    loadModels({ quiet: true });
  } catch (e) {
    toast(`Delete failed: ${e.message || e}`, 'error');
  }
}

function selectDefaultModel() {
  const large = modelsData.slot === 'chestnut';
  const text = large ? 'The car then drives on the built-in small model while the external GPU is connected.'
    : modelsData.active.slots?.chestnut ? 'You have a large model selected, so the comma downloads and selects its standard small model as the backup.'
    : 'The car goes back to the small model that comes with this version.';
  showModal(large ? 'Use no large model' : 'Use the built-in small model', `<p>${text}</p>`, [
    { label: 'Cancel', cls: '' },
    { label: large ? 'Use none' : 'Use built-in', action: 'doSelectDefaultModel()', cls: 'btn-primary' },
  ]);
}

async function doSelectDefaultModel() {
  try {
    await api(`/api/models/select/default?source=${modelsData.slot}`, { method: 'POST' });
    toast(modelsData.slot === 'chestnut' ? 'No large model selected' : 'Switched to the built-in small model', 'success');
    loadModels({ quiet: true });
  } catch (e) {
    toast(`Failed: ${e.message || e}`, 'error');
  }
}

async function cancelDownload() {
  const dismiss = !!modelsStopped;
  modelsDoneBundle = (modelsStopped || modelsStarting)?.ref || modelsShownDownload;  // the manager can keep reporting it until the next request
  modelsStarting = null;
  setStoppedDownload(null);
  document.getElementById('model-dl-progress').classList.add('hidden');
  if (dismiss) return;
  try {
    await api('/api/models/cancel', { method: 'POST' });
    toast('Download cancelled', 'info');
  } catch {}
}

/* The request is gone once the car has been on, so it has to be made again */
async function retryDownload() {
  if (!modelsStopped || modelsLocked()) return;
  const ref = modelsStopped.ref;
  for (const slot of Object.keys(MODEL_SLOTS)) {
    try {
      modelsCatalog[slot] ||= await api(`/api/models?source=${slot}`, { silent: true });
    } catch { continue; }
    const b = modelsCatalog[slot].find(m => m.ref === ref);
    if (b) return requestModel(b, slot);
  }
  toast('This model is no longer in the list', 'error');
}

function clearModelCache() {
  showModal('Delete unused downloads', '<p>Delete every downloaded model except your selected small and large ones?</p>', [
    { label: 'Cancel', cls: '' },
    { label: 'Delete', action: 'doClearModelCache()', cls: 'btn-danger' },
  ]);
}

async function doClearModelCache() {
  try {
    await api('/api/models/cache', { method: 'DELETE' });
    toast('Deleting unused downloads…', 'success');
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
  updateModelsToolbar();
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

/* The status comes as the enum's name */
const MODEL_DL_STATUS = { notDownloading: 'Waiting', downloading: 'Downloading', downloaded: 'Downloaded', cached: 'Already downloaded', failed: 'Failed', verifying: 'Checking' };
let modelsShownDownload = null;  // ref of the download in the panel
let modelsStarting = null;       // requested here, not reported by the manager yet: { ref, name, since }
let modelsStopped = readStoppedDownload();  // cut short by the car being switched on: { ref, name, pct }

function readStoppedDownload() {
  try {
    const d = JSON.parse(localStorage.getItem('pitstop_model_stopped'));
    return d && d.ref ? d : null;
  } catch { return null; }
}
function setStoppedDownload(d) {
  modelsStopped = d;
  if (d) localStorage.setItem('pitstop_model_stopped', JSON.stringify(d));
  else localStorage.removeItem('pitstop_model_stopped');
}

function showDownloadPanel({ title, name, items = '', note = '', cancel = 'Cancel', retry = false }) {
  document.getElementById('dl-title').textContent = title;
  document.getElementById('dl-bundle-name').textContent = name;
  document.getElementById('dl-progress-items').innerHTML = items;
  document.getElementById('dl-note').textContent = note;
  document.getElementById('dl-cancel-btn').textContent = cancel;
  const btn = document.getElementById('dl-retry-btn');
  btn.classList.toggle('hidden', !retry);
  btn.disabled = modelsLocked();
  document.getElementById('model-dl-progress').classList.remove('hidden');
}

/* The model manager only runs while the car is off, and switching the car on drops the request. Its last message
   stays around after that, so an unfinished download seen with the car on is a stopped one, not a running one. */
async function checkDownloadProgress() {
  try {
    const progress = await api('/api/models/progress', { silent: true });
    const sel = progress && progress.selectedBundle && progress.selectedBundle.internalName ? progress.selectedBundle : null;
    const ref = sel && (sel.ref || sel.internalName);
    const files = ((sel && sel.models) || []).map(m => m.artifact && m.artifact.downloadProgress).filter(Boolean);
    const pct = files.length ? files[0].progress || 0 : 0;
    const failed = files.some(p => p.status === 'failed');
    const unfinished = !!sel && !failed && ref !== modelsDoneBundle && files.some(p => !['downloaded', 'cached'].includes(p.status));
    const leaving = files.some(p => p.canceling);

    if (modelsLocked()) {
      if (modelsStarting) setStoppedDownload({ ref: modelsStarting.ref, name: modelsStarting.name, pct: 0 });
      else if (unfinished && modelsStopped?.ref !== ref) setStoppedDownload({ ref, name: sel.displayName || sel.internalName, pct });
      modelsStarting = null;
    } else if (modelsStopped && unfinished && !leaving && (ref !== modelsStopped.ref || pct !== modelsStopped.pct)) {
      setStoppedDownload(null);  // this or another one was started from the comma's own screen
    }
    if (modelsStopped && modelsData && Object.values(modelsData.active.slots || {}).some(b => b && b.ref === modelsStopped.ref)) setStoppedDownload(null);

    if (modelsStopped) {
      modelsShownDownload = ref;
      showDownloadPanel({
        title: 'Download stopped', name: modelsStopped.name, cancel: 'Dismiss', retry: true,
        note: modelsLocked() ? 'The car was switched on, which stops downloads. Switch it off to try again.'
          : 'The car was switched on before it finished. Keep it off until the download is done.',
      });
      return;
    }
    if (modelsStarting) {
      if (ref === modelsStarting.ref && !leaving) modelsStarting = null;
      else if (Date.now() - modelsStarting.since < 120000) {
        showDownloadPanel({ title: 'Starting download', name: modelsStarting.name, note: 'This can take up to a minute. Keep the car switched off.' });
        return;
      } else {
        modelsStarting = null;
        toast('The comma did not start the download, try again', 'error');
      }
    }
    if (!sel || ref === modelsDoneBundle) {
      const ended = !sel && modelsShownDownload;
      if (!sel) modelsShownDownload = modelsDoneBundle = null;
      document.getElementById('model-dl-progress').classList.add('hidden');
      if (ended) loadModels({ quiet: true });  // finished or cancelled: show the new state
      return;
    }
    modelsShownDownload = ref;
    const items = files.map(p => {
      const status = p.status || 'notDownloading';
      const done = p.progress || 0;
      const text = [p.canceling ? 'Stopping' : MODEL_DL_STATUS[status] || status];
      if (status === 'downloading' && !p.canceling) {
        text.push(`${done.toFixed(0)}%`);
        if (p.speed) text.push(`${fmtSize(p.speed)}/s`);
        if (p.eta) text.push(p.eta >= 60 ? `${Math.ceil(p.eta / 60)} min left` : `${p.eta} s left`);
      }
      const cls = { downloaded: ' done', cached: ' cached', failed: ' failed' }[status] || '';
      return `<div class="progress-item">
        <div class="progress-header"><span class="progress-type">Model file</span><span class="progress-status">${text.join(' &middot; ')}</span></div>
        <div class="progress-bar"><div class="progress-fill${cls}" style="width:${Math.max(done, 2)}%"></div></div>
      </div>`;
    }).join('');
    showDownloadPanel({
      title: failed ? 'Download failed' : 'Downloading', name: sel.displayName || sel.internalName, items,
      note: failed ? 'Check the connection, then download it again from the list.' : 'Keep the car switched off until this is done.',
      cancel: failed ? 'Dismiss' : 'Cancel',
    });
  } catch {}
}
