/* ============ MAPS ============ */
let mapsData = null;
let mapsCountries = null;
let mapsStates = null;

async function loadMaps() {
  try {
    const [status, countries, states] = await Promise.all([
      api('/api/osm/status'),
      mapsCountries ? Promise.resolve(mapsCountries) : api('/api/osm/countries'),
      mapsStates ? Promise.resolve(mapsStates) : api('/api/osm/states'),
    ]);
    mapsData = status;
    if (!mapsCountries) mapsCountries = countries;
    if (!mapsStates) mapsStates = states;
    renderMapsUI();
    pollMapProgress();
  } catch (e) {
    document.getElementById('map-version').textContent = 'Error loading';
  }
}

function renderMapsUI() {
  if (!mapsData) return;

  document.getElementById('map-version').textContent = mapsData.version || 'Unknown';

  const sizeBytes = mapsData.size_bytes || 0;
  let sizeText = '0 B';
  if (sizeBytes >= 1024 * 1024 * 1024) {
    sizeText = (sizeBytes / (1024 * 1024 * 1024)).toFixed(2) + ' GB';
  } else if (sizeBytes >= 1024 * 1024) {
    sizeText = (sizeBytes / (1024 * 1024)).toFixed(2) + ' MB';
  }
  document.getElementById('map-size').textContent = sizeText;

  renderCountryList();

  if (mapsData?.country === 'US') {
    document.getElementById('map-state-section').style.display = '';
    renderStateList();
  } else {
    document.getElementById('map-state-section').style.display = 'none';
  }

  if (mapsData.last_checked) {
    const dt = new Date(mapsData.last_checked * 1000);
    document.getElementById('map-last-checked').textContent = dt.toLocaleString();
  } else {
    document.getElementById('map-last-checked').textContent = 'Never';
  }

  updateMapProgress();
}

function countryFlag(code) {
  if (!code || code.length !== 2) return '';
  const OFFSET = 0x1F1E6 - 65;
  return String.fromCodePoint(code.charCodeAt(0) + OFFSET, code.charCodeAt(1) + OFFSET);
}

function renderCountryList() {
  const container = document.getElementById('map-country-list');
  if (!container) return;
  if (!mapsCountries) { container.innerHTML = '<p style="color:var(--text-dim)">No countries available.</p>'; return; }

  const query = document.getElementById('map-country-search').value.toLowerCase().trim();
  const active = mapsData?.country || '';
  const hasMaps = mapsData?.size_bytes > 0;

  const sorted = Object.entries(mapsCountries)
    .map(([code, data]) => ({ code, full_name: data.full_name }))
    .sort((a, b) => {
      if (a.code === active && hasMaps) return -1;
      if (b.code === active && hasMaps) return 1;
      return a.full_name.localeCompare(b.full_name);
    });

  const filtered = !query ? sorted
    : sorted.filter(c => c.full_name.toLowerCase().includes(query) || c.code.toLowerCase().includes(query));

  if (!filtered.length) {
    container.innerHTML = '<p style="color:var(--text-dim)">No matching countries.</p>';
    return;
  }

  container.innerHTML = filtered.map(c => {
    const isActive = c.code === active && hasMaps;
    const flag = countryFlag(c.code);
    return `<div class="model-item map-item ${isActive ? 'selected' : ''}">
      <div class="model-item-info">
        <div class="model-item-name"><span class="map-flag">${flag}</span> ${c.full_name}</div>
        <div class="model-item-meta">${c.code}</div>
      </div>
      <div class="model-item-actions">
        ${isActive
          ? `<button class="btn btn-sm btn-danger" onclick="deleteMapCountry()">Delete</button>`
          : `<button class="btn btn-sm btn-primary" onclick="downloadCountry('${c.code}')">Download</button>`
        }
      </div>
    </div>`;
  }).join('');
}

function downloadCountry(code) {
  if (code === 'US') {
    document.getElementById('map-state-section').style.display = '';
    renderStateList();
    document.getElementById('map-state-search').focus();
    toast('Select a state below to download', 'info');
    return;
  }
  showModal('Download Map',
    '<p>Download offline map data for this region? This might take a while.</p>',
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
    toast('Map download started', 'success');
    loadMaps();
  } catch (e) {
    if (!e.cancelled) toast(`Failed: ${e.message}`, 'error');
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
  if (!mapsStates) { container.innerHTML = '<p style="color:var(--text-dim)">No states available.</p>'; return; }

  const query = document.getElementById('map-state-search').value.toLowerCase().trim();
  const activeState = mapsData?.state || '';
  const hasMaps = mapsData?.size_bytes > 0;

  const sorted = Object.entries(mapsStates)
    .map(([code, data]) => ({ code, full_name: data.full_name }))
    .sort((a, b) => {
      if (a.code === activeState && hasMaps) return -1;
      if (b.code === activeState && hasMaps) return 1;
      return a.full_name.localeCompare(b.full_name);
    });

  const filtered = !query ? sorted
    : sorted.filter(s => s.full_name.toLowerCase().includes(query) || s.code.toLowerCase().includes(query));

  if (!filtered.length) {
    container.innerHTML = '<p style="color:var(--text-dim)">No matching states.</p>';
    return;
  }

  container.innerHTML = filtered.map(s => {
    const isActive = s.code === activeState && hasMaps;
    return `<div class="model-item map-item ${isActive ? 'selected' : ''}">
      <div class="model-item-info">
        <div class="model-item-name">${s.full_name}</div>
        <div class="model-item-meta">${s.code}</div>
      </div>
      <div class="model-item-actions">
        ${isActive
          ? `<button class="btn btn-sm btn-danger" onclick="deleteMapCountry()">Delete</button>`
          : `<button class="btn btn-sm btn-primary" onclick="downloadState('${s.code}')">Download</button>`
        }
      </div>
    </div>`;
  }).join('');
}

function downloadState(code) {
  showModal('Download Map',
    '<p>Download offline map data for this state? This might take a while.</p>',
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
    toast('Map download started', 'success');
    loadMaps();
  } catch (e) {
    if (!e.cancelled) toast(`Failed: ${e.message}`, 'error');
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
  showModal('Delete Maps',
    '<p>Delete all downloaded offline map data?</p>',
    [
      { label: 'Cancel', cls: '' },
      { label: 'Delete', action: 'doDeleteMapCountry()', cls: 'btn-danger' },
    ]
  );
}

async function doDeleteMapCountry() {
  try {
    await api('/api/osm/delete', { method: 'POST' });
    toast('Maps deleted', 'success');
    loadMaps();
  } catch (e) {
    if (!e.cancelled) toast(`Failed to delete: ${e.message}`, 'error');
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
      mapsData = status;
      updateMapProgress();
      if (!mapsData?.downloading) stopMapProgressPoll();
    } catch {}
  }, 2000);
}

function updateMapProgress() {
  const progressSection = document.getElementById('map-progress');
  const progressFill = document.getElementById('map-progress-fill');
  const progressText = document.getElementById('map-progress-text');
  const downloadSection = document.getElementById('map-download-section');

  if (mapsData?.downloading) {
    progressSection.style.display = 'block';
    downloadSection.style.display = 'none';

    const progress = mapsData.progress || {};
    const total = progress.total_files || 0;
    const done = progress.downloaded_files || 0;
    let pct = 0;
    if (total > 0) pct = Math.round((done / total) * 100);

    progressFill.style.width = pct + '%';
    if (mapsData.waiting_for_wifi) progressText.textContent = 'Waiting for Wi-Fi (maps are large, not downloaded on a metered network)';
    else if (!total) progressText.textContent = 'Starting download...';
    else progressText.textContent = `${pct}% (${done}/${total} files)`;

    pollMapProgress();
  } else {
    progressSection.style.display = 'none';
    downloadSection.style.display = 'block';
  }
}
