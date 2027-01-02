/* ============ MAPS: the offline map data (OpenStreetMap) kept on the comma ============ */
let mapsData = null;
let mapsCountries = null;
let mapsStates = null;

async function loadMaps() {
  if (!mapsData) document.getElementById('map-installed').innerHTML = cardLoading('Map on the comma', 'map');
  try {
    const [status, countries, states] = await Promise.all([
      api('/api/osm/status', { silent: true }),
      mapsCountries ? Promise.resolve(mapsCountries) : api('/api/osm/countries', { silent: true }),
      mapsStates ? Promise.resolve(mapsStates) : api('/api/osm/states', { silent: true }),
    ]);
    mapsData = status;
    if (!mapsCountries) mapsCountries = countries;
    if (!mapsStates) mapsStates = states;
    renderMapsUI();
    pollMapProgress();
  } catch (e) {
    document.getElementById('map-installed').innerHTML = cardFailed('Map on the comma', 'map', 'Could not read the map data on the comma.', 'loadMaps()');
  }
}

const mapsName = (code, list) => (list && list[code] && list[code].full_name) || code;

function mapsProgressHtml() {
  const pr = mapsData.progress || {};
  const total = pr.total_files || 0, done = pr.downloaded_files || 0;
  const pct = total ? Math.round(done / total * 100) : 0;
  const text = mapsData.waiting_for_wifi ? 'Waiting for Wi-Fi: maps are large and not loaded over a metered network'
    : !total ? 'Starting' : `${pct} % (${done} of ${total} files)`;
  return `<div class="bar"><i style="width:${pct}%"></i></div><div class="c-text">${escHtml(text)}</div>`;
}

// the installed region on top, with what it is used for and how to remove it
function renderMapsInstalled() {
  const d = mapsData, has = d.size_bytes > 0;
  const region = d.country ? (d.country === 'US' && d.state && d.state !== 'All'
    ? `${mapsName(d.state, mapsStates)}, United States` : mapsName(d.country, mapsCountries)) : null;
  const tone = d.downloading ? pill('info', d.waiting_for_wifi ? 'Waiting for Wi-Fi' : 'Downloading') : has ? pill('ok', 'Installed') : pill('idle', 'None');
  const body = d.downloading ? mapsProgressHtml()
    : `<div>${kvText('Size', has ? fmtSize(d.size_bytes) : null)}${kvText('Last checked for updates', d.last_checked ? new Date(d.last_checked * 1000).toLocaleString() : 'never')}${kvText('Map program', d.version, 'mapd')}</div>`;
  setCard('map-installed', card({
    icon: 'map', title: 'Map on the comma', pill: tone,
    headline: escHtml(has || d.downloading ? (region || NA) : 'No map yet'),
    sub: 'Speed limits and curves from the map, offline routing, and the map on the comma screen',
    body, link: has && !d.downloading ? ['Delete the map data', 'deleteMapCountry()'] : null,
  }));
}

function renderMapsUI() {
  if (!mapsData) return;
  renderMapsInstalled();
  renderCountryList();
  const us = mapsData.country === 'US';
  document.getElementById('map-state-section').hidden = !us;
  if (us) renderStateList();
  updateMapProgress();
}

// one row per region; the installed one says so, the one loading shows its progress
function mapRow(code, name, active, onDownload) {
  return `<div class="map-row${active ? ' active' : ''}">
      <div class="map-row-info"><div class="map-row-name">${escHtml(name)}</div><code>${escHtml(code)}</code></div>
      <div class="map-row-act">${active ? (mapsData.downloading ? pill('info', 'Downloading') : pill('ok', 'Installed'))
        : `<button class="btn btn-sm" onclick="${onDownload}('${escHtml(code)}')" ${mapsData.downloading ? 'disabled' : ''}>Download</button>`}</div>
      ${active && mapsData.downloading ? `<div class="map-row-prog">${mapsProgressHtml()}</div>` : ''}
    </div>`;
}

function mapRegionList(list, query, activeCode) {
  const has = mapsData.size_bytes > 0 || mapsData.downloading;
  return Object.entries(list)
    .map(([code, v]) => ({ code, name: v.full_name || code }))
    .filter(c => !query || c.name.toLowerCase().includes(query) || c.code.toLowerCase().includes(query))
    .sort((a, b) => (has && a.code === activeCode ? -1 : has && b.code === activeCode ? 1 : a.name.localeCompare(b.name)));
}

function renderCountryList() {
  const container = document.getElementById('map-country-list');
  if (!container) return;
  if (!mapsCountries) { container.innerHTML = emptyNone('No country list.'); return; }
  const query = document.getElementById('map-country-search').value.toLowerCase().trim();
  const active = mapsData?.country || '';
  const has = mapsData.size_bytes > 0 || mapsData.downloading;
  const rows = mapRegionList(mapsCountries, query, active);
  container.innerHTML = rows.length
    ? rows.map(c => mapRow(c.code, c.name, has && c.code === active && active !== 'US', 'downloadCountry')).join('')
    : emptyNone('No country matches the search.');
}

function downloadCountry(code) {
  if (code === 'US') {
    document.getElementById('map-state-section').hidden = false;
    renderStateList();
    document.getElementById('map-state-section').scrollIntoView({ behavior: 'smooth', block: 'start' });
    document.getElementById('map-state-search').focus();
    return;
  }
  showModal(`Download ${escHtml(mapsName(code, mapsCountries))}?`,
    '<p>It replaces the map on the comma. Large countries take a while and wait for Wi-Fi.</p>',
    [
      { label: 'Cancel', cls: '' },
      { label: 'Start', action: `doDownloadCountry('${code}')`, cls: 'btn-primary' },
    ]
  );
}

async function doDownloadCountry(code) {
  try {
    await api('/api/osm/select', { method: 'POST', body: JSON.stringify({ country: code, state: null }) });
    await api('/api/osm/download', { method: 'POST' });
    toast('Download started', 'success');
    loadMaps();
  } catch (e) {
    if (!e.cancelled) toast(`Download not started: ${e.message}`, 'error');
  }
}

function filterMapCountries() {
  toggleSearchClear('map-country');
  renderCountryList();
}

function clearMapCountrySearch() {
  document.getElementById('map-country-search').value = '';
  document.getElementById('map-country-search-clear').classList.remove('visible');
  renderCountryList();
}

function renderStateList() {
  const container = document.getElementById('map-state-list');
  if (!container) return;
  if (!mapsStates) { container.innerHTML = emptyNone('No state list.'); return; }
  const query = document.getElementById('map-state-search').value.toLowerCase().trim();
  const active = mapsData?.state || '';
  const has = mapsData.size_bytes > 0 || mapsData.downloading;
  const rows = mapRegionList(mapsStates, query, active);
  container.innerHTML = rows.length
    ? rows.map(c => mapRow(c.code, c.name, has && c.code === active, 'downloadState')).join('')
    : emptyNone('No state matches the search.');
}

function downloadState(code) {
  showModal(`Download ${escHtml(mapsName(code, mapsStates))}?`,
    '<p>It replaces the map on the comma. Large states take a while and wait for Wi-Fi.</p>',
    [
      { label: 'Cancel', cls: '' },
      { label: 'Start', action: `doDownloadState('${code}')`, cls: 'btn-primary' },
    ]
  );
}

async function doDownloadState(code) {
  try {
    await api('/api/osm/select', { method: 'POST', body: JSON.stringify({ country: 'US', state: code }) });
    await api('/api/osm/download', { method: 'POST' });
    toast('Download started', 'success');
    loadMaps();
  } catch (e) {
    if (!e.cancelled) toast(`Download not started: ${e.message}`, 'error');
  }
}

function filterMapStates() {
  toggleSearchClear('map-state');
  renderStateList();
}

function clearMapStateSearch() {
  document.getElementById('map-state-search').value = '';
  document.getElementById('map-state-search-clear').classList.remove('visible');
  renderStateList();
}

function deleteMapCountry() {
  showModal('Delete the map data?',
    '<p>Speed limits from the map, offline routing and the map on the comma screen stop working until a map is downloaded again.</p>',
    [
      { label: 'Cancel', cls: '' },
      { label: 'Delete', action: 'doDeleteMapCountry()', cls: 'btn-danger' },
    ]
  );
}

async function doDeleteMapCountry() {
  try {
    await api('/api/osm/delete', { method: 'POST' });
    toast('Map data deleted', 'success');
    loadMaps();
  } catch (e) {
    if (!e.cancelled) toast(`Not deleted: ${e.message}`, 'error');
  }
}

let mapProgressInterval = null;

function stopMapProgressPoll() {
  if (mapProgressInterval) { clearInterval(mapProgressInterval); mapProgressInterval = null; }
}

function pollMapProgress() {
  if (!mapsData?.downloading) return;
  if (mapProgressInterval) return;
  mapProgressInterval = setInterval(async () => {
    try {
      const status = await api('/api/osm/status');
      const was = mapsData?.downloading;
      mapsData = status;
      if (!mapsData?.downloading) { stopMapProgressPoll(); if (was) renderMapsUI(); return; }
      updateMapProgress();
    } catch {}
  }, 2000);
}

function updateMapProgress() {
  renderMapsInstalled();
  if (mapsData?.downloading) {
    document.querySelectorAll('.map-row.active .map-row-prog').forEach(el => { el.innerHTML = mapsProgressHtml(); });
    pollMapProgress();
  }
}
