/* ============ NAVIGATE ============ */
// Point to point navigation for use in the car: a full screen map with one panel (a bottom sheet on a phone held
// upright, a side panel otherwise). The destination is set the way athena sets it; a linked Tesla can send and
// receive destinations, and its own route can drive the turns.
const NV = {
  state: null,         // /api/nav/status
  tesla: null,         // /api/tesla/status
  view: 'home',        // home | place | settings
  place: null,         // the place the place view shows
  results: [],
  resultsSource: null, // offline | online
  query: '',
  refs: [],            // places the rendered buttons point at, by index
  searchTimer: null,
  searchSeq: 0,
  sendPoll: null,
  wakeLock: null,
  loginOpen: false,
  teslaBoxKey: null,
};

const NAV_ARROWS = { left: '&#8592;', right: '&#8594;', 'sharp left': '&#8601;', 'sharp right': '&#8600;', 'slight left': '&#8598;',
  'slight right': '&#8599;', straight: '&#8593;', uturn: '&#8630;' };

function stopNavPoll() {
  liveUnwatchPrefix('nav:');
  clearTimeout(NV.sendPoll);
  NV.sendPoll = null;
  nvReleaseWakeLock();
}

async function loadNavigate() {
  nvInitPanel();
  await Promise.all([refreshNav(), nvRefreshTesla()]);
  liveWatch('nav:status', '/api/nav/status', 2000, (st, code) => {
    if (code !== 200 || !st) return;
    NV.state = st;
    renderNav();
  });
  liveWatch('nav:tesla', '/api/tesla/status', 5000, (st, code) => {
    if (code !== 200 || !st) return;
    NV.tesla = st;
    renderNav();
  });
  await nvmInit(place => nvOpenPlace(place));
  renderNav();
  nvmStartView(NV.state?.places);
  nvKeepAwake();
}

async function refreshNav() {
  try {
    NV.state = await api('/api/nav/status', { silent: true });
    renderNav();
  } catch {
    document.getElementById('nv-trip').innerHTML = '<div class="nv-card nv-muted">Could not load navigation status.</div>';
  }
}

async function nvRefreshTesla() {
  try { NV.tesla = await api('/api/tesla/status', { silent: true }); } catch { NV.tesla = null; }
}

// a request whose error message is the server's own (api() turns a 4xx into a generic sentence)
async function nvCall(path, method, body) {
  try {
    const res = await fetch(path, { method, headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
                                    body: body === undefined ? undefined : JSON.stringify(body) });
    const text = await res.text();
    let data = {};
    try { data = JSON.parse(text); } catch { data = { error: text }; }
    connOk();
    return { ok: res.ok, status: res.status, data };
  } catch {
    connLost('unreachable');
    return { ok: false, status: 0, data: { error: "Can't reach the comma" } };
  }
}

/* ---- formatting ---- */
function navFmtDistance(meters) {
  if (meters == null || !isFinite(meters)) return '-';
  if (NV.state?.metric !== false) {
    if (meters < 1000) return `${Math.max(0, Math.round(meters / 10) * 10)} m`;
    return `${(meters / 1000).toFixed(meters < 10000 ? 1 : 0)} km`;
  }
  const miles = meters / 1609.344;
  if (miles < 0.1) return `${Math.max(0, Math.round(meters * 3.28084 / 50) * 50)} ft`;
  return `${miles.toFixed(miles < 10 ? 1 : 0)} mi`;
}

function navFmtDuration(seconds) {
  const m = Math.round(seconds / 60);
  if (m < 60) return `${m} min`;
  return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')}`;
}

function nvFmtSpeed(ms) {
  if (!ms) return null;
  return Math.round(ms * (NV.state?.metric !== false ? 3.6 : 2.236936));
}

function nvClock(secondsFromNow) {
  return new Date(Date.now() + secondsFromNow * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function nvMeters(a, b) {
  const r = Math.PI / 180;
  const x = (b.longitude - a.longitude) * r * Math.cos((a.latitude + b.latitude) * r / 2);
  const y = (b.latitude - a.latitude) * r;
  return Math.hypot(x, y) * 6371000;
}

function nvSamePlace(a, b) {
  return !!(a && b) && Math.abs(a.latitude - b.latitude) < 1e-4 && Math.abs(a.longitude - b.longitude) < 1e-4;
}

function navArrow(instr) {
  if (instr.maneuverType === 'arrive') return '&#9873;';
  if (['roundabout', 'rotary', 'exit roundabout'].includes(instr.maneuverType)) return '&#8635;';
  return NAV_ARROWS[instr.maneuverModifier] || '&#8593;';
}

function nvRef(place) {
  NV.refs.push(place);
  return NV.refs.length - 1;
}

function nvPlain(place) {
  const { source, ...rest } = place;
  void source;
  return rest;
}

/* ---- panel ---- */
const NV_SNAPS = ['peek', 'mid', 'full'];

function nvInitPanel() {
  const grip = document.getElementById('nv-grip');
  if (grip.dataset.ready) return;
  grip.dataset.ready = '1';
  const panel = document.getElementById('nv-panel');
  let startY = 0, startH = 0, dragging = false, moved = false;
  grip.addEventListener('pointerdown', e => {
    if (nvmSide()) return;
    dragging = true; moved = false;
    startY = e.clientY; startH = panel.getBoundingClientRect().height;
    grip.setPointerCapture(e.pointerId);
    panel.classList.add('nv-dragging');
  });
  grip.addEventListener('pointermove', e => {
    if (!dragging) return;
    const dy = e.clientY - startY;
    if (Math.abs(dy) > 4) moved = true;
    panel.style.height = `${Math.max(96, Math.min(window.innerHeight * 0.92, startH - dy))}px`;
  });
  const end = () => {
    if (!dragging) return;
    dragging = false;
    panel.classList.remove('nv-dragging');
    const h = panel.getBoundingClientRect().height;
    panel.style.height = '';
    if (!moved) { nvSnap(NV_SNAPS[(NV_SNAPS.indexOf(panel.dataset.snap) + 1) % NV_SNAPS.length]); return; }
    const frac = h / window.innerHeight;
    nvSnap(frac < 0.3 ? 'peek' : frac < 0.65 ? 'mid' : 'full');
  };
  grip.addEventListener('pointerup', end);
  grip.addEventListener('pointercancel', end);
  grip.addEventListener('keydown', e => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); nvSnap(NV_SNAPS[(NV_SNAPS.indexOf(panel.dataset.snap) + 1) % 3]); }
  });
  window.addEventListener('resize', debounce(() => NVM.map?.invalidateSize(), 150));
  document.getElementById('nav-search').addEventListener('focus', () => { if (!nvmSide()) nvSnap('full'); });
}

function nvSnap(snap) {
  document.getElementById('nv-panel').dataset.snap = snap;
  setTimeout(() => NVM.map?.invalidateSize(), 260);
}

function nvShowView(view) {
  NV.view = view;
  for (const v of ['home', 'place', 'settings']) document.getElementById('nv-view-' + v).hidden = v !== view;
  document.getElementById('nv-scroll').scrollTop = 0;
  if (view === 'place' && !nvmSide()) nvSnap('mid');
}

function nvBack() {
  NV.place = null;
  nvShowView('home');
  renderNav();
}

function nvRecenter() {
  NVM.follow = true;
  const pos = NV.state?.position;
  if (pos && NVM.map) { const z = Math.max(NVM.map.getZoom(), 15); NVM.map.setView(nvmVisibleCenter(pos, z), z); }
  else if (NVM.map) { NVM.fitKey = null; nvmUpdate(NV.state, NV.place, nvTripKey()); }
}

// keep the screen on while the map is open on a phone in the car
async function nvKeepAwake() {
  if (!('wakeLock' in navigator) || NV.wakeLock || document.visibilityState !== 'visible') return;
  try {
    NV.wakeLock = await navigator.wakeLock.request('screen');
    NV.wakeLock.addEventListener('release', () => { NV.wakeLock = null; });
  } catch { /* refused, the screen sleeps as usual */ }
}

function nvReleaseWakeLock() {
  NV.wakeLock?.release().catch(() => {});
  NV.wakeLock = null;
}

document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && currentPage === 'navigate') nvKeepAwake();
});

/* ---- rendering ---- */
function nvTripKey() {
  const d = NV.state?.destination;
  return d ? `${d.latitude.toFixed(5)},${d.longitude.toFixed(5)}|${(NV.state.route || []).length > 1}` : 'none';
}

function renderNav() {
  const s = NV.state;
  if (!s) return;
  NV.refs = [];
  nvRenderPill();
  nvRenderNotice();
  if (NV.view === 'home') {
    nvRenderTrip();
    nvRenderCar();
    nvRenderResults();
    nvRenderPlaces();
  } else if (NV.view === 'place') {
    nvRenderPlace();
  } else if (NV.view === 'settings') {
    nvRenderSettingsLive();
  }
  nvmUpdate(s, NV.view === 'place' ? NV.place : null, nvTripKey());
}

function nvRenderPill() {
  const pill = document.getElementById('nv-tesla-pill');
  const t = NV.tesla;
  pill.className = 'nv-pill';
  if (!t || !t.linked) { pill.innerHTML = '<span class="nv-dot"></span>Link a Tesla'; pill.classList.add('off'); return; }
  const name = escHtml(t.vehicle?.name || 'Tesla');
  const state = ['online', 'asleep', 'offline'].includes(t.car_state) ? t.car_state : '';
  pill.classList.add(state || 'linked');
  const sending = t.send && ['starting', 'waking', 'sending'].includes(t.send.stage);
  pill.innerHTML = `<span class="nv-dot"></span>${name}${sending ? ' &middot; sending' : state ? ` &middot; ${state}` : ''}`;
}

function nvRenderNotice() {
  const s = NV.state;
  const out = [];
  if (!s.enabled) {
    out.push(`<div class="nv-notice warn"><span>Navigation is off, openpilot won't follow a destination.</span>
      <button class="nv-btn nv-btn-sm nv-btn-primary" onclick="navEnable()">Turn on</button></div>`);
  }
  if (s.onroad && !s.position) out.push('<div class="nv-notice warn"><span>No position yet: waiting for a GPS fix.</span></div>');
  const t = NV.tesla;
  if (t?.linked && t.error) out.push(`<div class="nv-notice"><span>Tesla: ${escHtml(t.error)}</span></div>`);
  document.getElementById('nv-notice').innerHTML = out.join('');
}

function nvRouteSource() {
  const s = NV.state;
  if (s.route_from_car) return NV.tesla?.route?.state === 'line' ? "The car's route, without turns (off the offline maps)" : "The car's route";
  const off = s.offline_route;
  if (s.routing === 'offline' && off) return escHtml(off.state === 'used' ? 'Route made on the comma' : off.message || '');
  const base = { mapbox: 'Route from Mapbox', comma: 'Route from comma', osm: 'Route from OpenStreetMap',
                 offline: 'Route made on the comma' }[s.routing] || '';
  const r = NV.tesla?.route;
  if (s.destination?.source === 'tesla' && r && r.state === 'stale') return `${base} (${escHtml(r.message || '')})`;
  return base;
}

function nvRenderTrip() {
  const s = NV.state;
  const el = document.getElementById('nv-trip');
  const d = s.destination;
  if (!d) { el.innerHTML = ''; return; }
  const i = s.instruction;
  const limit = nvFmtSpeed(s.speed_limit);
  let body;
  if (i) {
    const t = NV.tesla?.trip;
    const fromCar = d.source === 'tesla' && t && nvSamePlace(t, d);
    const extra = [];
    if (fromCar && t.energy_at_arrival != null) extra.push(`<span><b>${Math.round(t.energy_at_arrival)}%</b> on arrival</span>`);
    if (fromCar && t.traffic_minutes_delay >= 1) extra.push(`<span class="nv-delay">+${Math.round(t.traffic_minutes_delay)} min traffic</span>`);
    body = `<div class="nv-maneuver">
        <div class="nv-arrow">${navArrow(i)}</div>
        <div class="nv-maneuver-main">
          <div class="nv-maneuver-dist">${navFmtDistance(i.maneuverDistance)}</div>
          <div class="nv-maneuver-text">${escHtml(i.maneuverPrimaryText || '')}</div>
          ${i.maneuverSecondaryText ? `<div class="nv-maneuver-sub">${escHtml(i.maneuverSecondaryText)}</div>` : ''}
        </div>
        ${limit ? `<div class="nv-limit" title="Speed limit">${limit}</div>` : ''}
      </div>
      <div class="nv-stats">
        <span><b>${nvClock(i.timeRemaining)}</b> arrival</span>
        <span><b>${navFmtDuration(i.timeRemaining)}</b></span>
        <span><b>${navFmtDistance(i.distanceRemaining)}</b></span>
        ${extra.join('')}
      </div>`;
  } else {
    const why = !s.enabled ? 'Turn navigation on to get a route.' : !s.onroad ? 'The route is made once the car is on.' : 'Making the route…';
    body = `<div class="nv-hint">${why}</div>`;
  }
  const t = NV.tesla;
  const canSend = t?.linked && t.send_supported && d.source !== 'tesla';
  const ref = nvRef(d);
  el.innerHTML = `<div class="nv-card nv-trip">
      <div class="nv-trip-head">
        <button class="nv-trip-dest" onclick="nvOpenPlaceRef(${ref})">
          <span class="nv-label">${d.source === 'tesla' ? 'From the car' : 'Going to'}</span>
          <span class="nv-dest-name">${escHtml(d.name)}</span>
        </button>
        <button class="nv-btn nv-btn-danger" onclick="navClearDestination()">End</button>
      </div>
      ${body}
      <div class="nv-trip-foot">
        <span class="nv-muted nv-small">${nvRouteSource()}</span>
        ${canSend ? `<button class="nv-btn nv-btn-sm" onclick="nvSendRef(${ref})">Send to car</button>` : ''}
      </div>
      ${nvSendStatus(d)}
    </div>`;
}

// the car's destination, when it is not ours, or the import button when following is off
function nvRenderCar() {
  const el = document.getElementById('nv-car');
  const t = NV.tesla;
  if (!t?.linked || !t.vehicle) { el.innerHTML = ''; return; }
  const trip = t.trip;
  const dest = NV.state.destination;
  if (trip && !nvSamePlace(trip, dest)) {
    const km = trip.km_to_arrival != null ? ` &middot; ${navFmtDistance(trip.km_to_arrival * 1000)}` : '';
    const mins = trip.minutes_to_arrival != null ? navFmtDuration(trip.minutes_to_arrival * 60) : '';
    el.innerHTML = `<div class="nv-card">
        <div class="nv-label">The car is going to</div>
        <div class="nv-row"><div class="nv-grow"><div class="nv-place-name">${escHtml(trip.name)}</div>
          <div class="nv-muted nv-small">${mins}${km}</div></div>
          <button class="nv-btn nv-btn-primary" onclick="nvImport(false)">Use it</button></div>
      </div>`;
    return;
  }
  if (!t.auto_follow && !dest) {
    el.innerHTML = `<div class="nv-card nv-row">
        <div class="nv-grow"><div class="nv-place-name">Import from the car</div>
          <div class="nv-muted nv-small">Take the destination set on the car's screen</div></div>
        <button class="nv-btn" onclick="nvImport(false)">Import</button>
      </div>`;
    return;
  }
  el.innerHTML = '';
}

function nvPlaceRow(place, icon) {
  const ref = nvRef(place);
  const pos = NV.state?.position;
  const dist = pos ? navFmtDistance(nvMeters(pos, place)) : '';
  return `<button class="nv-place" onclick="nvOpenPlaceRef(${ref})">
      <span class="nv-place-icon">${icon || '&#9679;'}</span>
      <span class="nv-place-text"><span class="nv-place-name">${escHtml(place.name)}</span>
        ${place.address ? `<span class="nv-place-addr">${escHtml(place.address)}</span>` : ''}</span>
      ${dist ? `<span class="nv-place-dist">${dist}</span>` : ''}
    </button>`;
}

function nvRenderPlaces() {
  const el = document.getElementById('nv-places');
  if (NV.query) { el.innerHTML = ''; return; }
  const p = NV.state.places;
  const quick = (slot, label, icon) => {
    const place = p[slot];
    if (!place) {
      return `<div class="nv-quick empty"><span class="nv-quick-icon">${icon}</span>
        <span class="nv-place-text"><b>${label}</b><span class="nv-place-addr">Set it from a place</span></span></div>`;
    }
    const ref = nvRef(place);
    return `<button class="nv-quick" onclick="nvGoRef(${ref})"><span class="nv-quick-icon">${icon}</span>
      <span class="nv-place-text"><b>${label}</b><span class="nv-place-addr">${escHtml(place.name)}</span></span></button>`;
  };
  const favs = p.favorites.map(f => nvPlaceRow(f, '&#9733;')).join('');
  const recents = p.recents.slice(0, 8).map(r => nvPlaceRow(r, '&#8634;')).join('');
  el.innerHTML = `<div class="nv-quick-row">${quick('home', 'Home', '&#8962;')}${quick('work', 'Work', '&#9874;')}</div>
    ${favs ? `<h3 class="nv-h">Saved</h3><div class="nv-list">${favs}</div>` : ''}
    ${recents ? `<h3 class="nv-h">Recent <button class="nv-link" onclick="navClearRecents()">Clear</button></h3><div class="nv-list">${recents}</div>` : ''}
    ${!favs && !recents ? '<p class="nv-empty">Search for a place, or tap the map.</p>' : ''}
    <button class="nv-btn nv-btn-ghost nv-wide" onclick="nvOpen('settings')">&#9881; Navigation settings</button>`;
}

/* ---- search ---- */
function nvSearchSoon() {
  const q = document.getElementById('nav-search').value.trim();
  document.getElementById('nv-search-clear').hidden = !q;
  clearTimeout(NV.searchTimer);
  if (!q) { nvClearSearch(true); return; }
  if (q.length < 3) return;
  NV.searchTimer = setTimeout(() => nvSearch(false), 350);
}

async function nvSearch(online) {
  const q = document.getElementById('nav-search').value.trim();
  if (!q) return;
  clearTimeout(NV.searchTimer);
  NV.query = q;
  const seq = ++NV.searchSeq;
  const el = document.getElementById('nv-results');
  if (online || !NV.results.length) el.innerHTML = `<p class="nv-empty">${online ? 'Searching online…' : 'Searching…'}</p>`;
  if (NV.view !== 'home') nvShowView('home');
  document.getElementById('nv-places').innerHTML = '';
  try {
    const res = await api(`/api/nav/search?q=${encodeURIComponent(q)}${online ? '&online=1' : ''}`, { silent: true });
    if (seq !== NV.searchSeq) return;
    NV.results = res.results || [];
    NV.resultsSource = res.source || (online ? 'online' : 'offline');
  } catch (e) {
    if (seq !== NV.searchSeq) return;
    NV.results = [];
    NV.resultsSource = online ? 'online' : 'offline';
    el.innerHTML = `<p class="nv-empty">${escHtml(e.message)}</p>
      ${online ? '' : '<button class="nv-btn nv-btn-ghost nv-wide" onclick="nvSearch(true)">Search online</button>'}`;
    return;
  }
  renderNav();
}

function nvRenderResults() {
  const el = document.getElementById('nv-results');
  if (!NV.query || NV.resultsSource == null) { if (!NV.query) el.innerHTML = ''; return; }
  const offline = NV.resultsSource !== 'online';
  const rows = NV.results.map(r => nvPlaceRow(r, '&#9906;')).join('');
  el.innerHTML = `<h3 class="nv-h">${offline ? 'On the offline maps' : 'Online results'}</h3>
    ${rows ? `<div class="nv-list">${rows}</div>` : `<p class="nv-empty">${offline ? 'Nothing by that name on the downloaded maps.' : 'Nothing found.'}</p>`}
    ${offline ? '<button class="nv-btn nv-btn-ghost nv-wide" onclick="nvSearch(true)">Search online</button>' : ''}`;
}

function nvClearSearch(keepFocus) {
  const input = document.getElementById('nav-search');
  input.value = '';
  document.getElementById('nv-search-clear').hidden = true;
  NV.query = '';
  NV.results = [];
  NV.resultsSource = null;
  NV.searchSeq++;
  renderNav();
  if (keepFocus !== true) input.blur();
}

/* ---- the place view ---- */
function nvOpenPlaceRef(ref) { nvOpenPlace(NV.refs[ref]); }

function nvOpenPlace(place) {
  if (!place) return;
  NV.place = place;
  nvShowView('place');
  renderNav();
  nvmShow(place);
}

function nvIsFavorite(place) {
  return (NV.state?.places.favorites || []).some(f => nvSamePlace(f, place));
}

function nvSlotOf(place) {
  const p = NV.state?.places;
  if (nvSamePlace(p?.home, place)) return 'home';
  if (nvSamePlace(p?.work, place)) return 'work';
  return null;
}

function nvRenderPlace() {
  const p = NV.place;
  const el = document.getElementById('nv-view-place');
  if (!p) { el.innerHTML = ''; return; }
  const s = NV.state;
  const t = NV.tesla;
  const pos = s.position;
  const isDest = nvSamePlace(p, s.destination);
  const fav = nvIsFavorite(p);
  const slot = nvSlotOf(p);
  const ref = nvRef(p);
  let send = '';
  if (t?.linked && t.vehicle) {
    send = t.send_supported
      ? `<button class="nv-btn nv-btn-big" onclick="nvSendRef(${ref})">&#8679; Send to ${escHtml(t.vehicle.name)}</button>`
      : '<p class="nv-muted nv-small">This car needs Tesla\'s signed commands to receive a place, PitStop can\'t send those yet.</p>';
  }
  el.innerHTML = `<div class="nv-place-head">
      <button class="nv-icon-btn" onclick="nvBack()" aria-label="Back">&#8592;</button>
      <div class="nv-grow">
        <div class="nv-place-title">${escHtml(p.name)}</div>
        ${p.address ? `<div class="nv-place-addr">${escHtml(p.address)}</div>` : ''}
        <div class="nv-muted nv-small">${pos ? `${navFmtDistance(nvMeters(pos, p))} away &middot; ` : ''}${p.latitude.toFixed(5)}, ${p.longitude.toFixed(5)}</div>
      </div>
    </div>
    <div class="nv-actions">
      ${isDest ? '<div class="nv-hint">This is where you are going now.</div>'
               : `<button class="nv-btn nv-btn-big nv-btn-primary" onclick="nvGoRef(${ref})">&#10148; Navigate here</button>`}
      ${send}
      ${nvSendStatus(p)}
      <div class="nv-action-row">
        <button class="nv-btn" onclick="${fav ? `nvUnfavoriteRef(${ref})` : `nvFavoriteRef(${ref})`}">${fav ? '&#9733; Saved' : '&#9734; Save'}</button>
        <button class="nv-btn${slot === 'home' ? ' on' : ''}" onclick="${slot === 'home' ? "navClearSlot('home')" : `nvSetSlotRef(${ref}, 'home')`}">&#8962; Home</button>
        <button class="nv-btn${slot === 'work' ? ' on' : ''}" onclick="${slot === 'work' ? "navClearSlot('work')" : `nvSetSlotRef(${ref}, 'work')`}">&#9874; Work</button>
      </div>
    </div>`;
}

// what a send to the car is doing, under the place it was for
function nvSendStatus(place) {
  const send = NV.tesla?.send;
  if (!send || !nvSamePlace(send.place, place) || Date.now() / 1000 - send.at > 120) return '';
  const busy = ['starting', 'waking', 'sending', 'sent'].includes(send.stage);
  const cls = send.stage === 'confirmed' ? 'ok' : send.stage === 'error' ? 'bad' : send.stage === 'asleep' ? 'warn' : '';
  const left = send.seconds_left ? ` (${send.seconds_left} s)` : '';
  const wake = send.stage === 'asleep' ? '<button class="nv-btn nv-btn-sm" onclick="nvSendPlace(NV.tesla.send.place, true)">Wake it and send</button>' : '';
  return `<div class="nv-send ${cls}">${busy ? '<span class="nv-spin"></span>' : ''}<span class="nv-grow">${escHtml(send.message)}${left}</span>${wake}</div>`;
}

/* ---- actions ---- */
function nvGoRef(ref) { navGoTo(NV.refs[ref]); }

async function navGoTo(place) {
  if (!place) return;
  try {
    await api('/api/nav/destination', { method: 'POST', body: JSON.stringify(nvPlain(place)) });
    toast(`Navigating to ${place.name}`, 'success');
    NV.place = null;
    document.getElementById('nav-search').value = '';
    document.getElementById('nv-search-clear').hidden = true;
    NV.query = ''; NV.results = []; NV.resultsSource = null;
    nvShowView('home');
    if (!nvmSide()) nvSnap('mid');
    NVM.fitKey = null;
    await refreshNav();
    if (NV.tesla?.also_send && NV.tesla?.send_supported) nvWatchSend();
  } catch {}
}

function nvSendRef(ref) { nvSendPlace(NV.refs[ref], true); }

async function nvSendPlace(place, wake) {
  if (!place) return;
  const r = await nvCall('/api/tesla/destination', 'POST', { ...nvPlain(place), wake: wake !== false });
  if (!r.ok) { toast(r.data.error || 'Could not send to the car', 'error'); return; }
  NV.tesla = { ...NV.tesla, send: r.data.send };
  renderNav();
  nvWatchSend();
}

// follow a send closely until it settles: the 5 s status watch is too slow for it
function nvWatchSend() {
  clearTimeout(NV.sendPoll);
  const started = Date.now();
  const tick = async () => {
    await nvRefreshTesla();
    renderNav();
    const stage = NV.tesla?.send?.stage;
    if (['starting', 'waking', 'sending', 'sent'].includes(stage) && Date.now() - started < 90000) NV.sendPoll = setTimeout(tick, 1500);
    else NV.sendPoll = null;
  };
  NV.sendPoll = setTimeout(tick, 800);
}

function nvWhen(seconds) {
  if (!seconds) return '';
  const mins = Math.round((Date.now() / 1000 - seconds) / 60);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins} min ago`;
  if (mins < 48 * 60) return `${Math.round(mins / 60)} h ago`;
  return new Date(seconds * 1000).toLocaleDateString();
}

async function nvImport(wake, useLast) {
  const r = await nvCall('/api/tesla/import', 'POST', { wake: !!wake, use_last: !!useLast });
  if (r.ok) {
    const where = r.data.trip?.name || "the car's destination";
    toast(r.data.saved ? `Navigating to ${where}, on the car's last route` : `Navigating to ${where}`, 'success');
    NVM.fitKey = null;
    await Promise.all([refreshNav(), nvRefreshTesla()]);
    renderNav();
    return;
  }
  if (r.data.asleep) {
    showModal('The car is asleep', '<p>Wake it to read its destination? It can take up to a minute.</p>', [
      { label: 'Cancel', action: '', cls: '' },
      { label: 'Wake it', action: 'nvImport(true)', cls: 'btn-primary' },
    ]);
    return;
  }
  const last = r.data.last;
  if (last) {
    // the car keeps no route now: offer the last one it gave
    const km = NV.state?.metric === false ? `${(last.km / 1.609).toFixed(1)} mi` : `${last.km} km`;
    showModal("No route on the car", `<p>${escHtml(r.data.error || '')}</p>
      <p>The last route the car gave goes to <b>${escHtml(last.name)}</b> (${escHtml(km)}, ${escHtml(nvWhen(last.at))}).</p>`, [
      { label: 'Cancel', action: '', cls: '' },
      { label: 'Use the last route', action: 'nvImport(false, true)', cls: 'btn-primary' },
    ]);
    return;
  }
  toast(r.data.error || "Could not read the car's destination", 'error');
}

function navClearDestination() {
  showModal('End navigation', '<p>Stop navigating to this destination?</p>', [
    { label: 'Keep going', action: '', cls: '' },
    { label: 'End navigation', action: 'navDoClearDestination()', cls: 'btn-danger' },
  ]);
}

async function navDoClearDestination() {
  try {
    await api('/api/nav/destination', { method: 'DELETE' });
    toast('Navigation ended', 'success');
    refreshNav();
  } catch {}
}

function nvFavoriteRef(ref) { navFavorite(NV.refs[ref]); }

async function navFavorite(place) {
  try {
    await api('/api/nav/favorites', { method: 'POST', body: JSON.stringify(nvPlain(place)) });
    toast('Saved', 'success');
    refreshNav();
  } catch {}
}

async function nvUnfavoriteRef(ref) {
  const p = NV.refs[ref];
  try {
    await api(`/api/nav/favorites?latitude=${p.latitude}&longitude=${p.longitude}`, { method: 'DELETE' });
    refreshNav();
  } catch {}
}

async function nvSetSlotRef(ref, slot) {
  try {
    await api('/api/nav/places/' + slot, { method: 'PUT', body: JSON.stringify(nvPlain(NV.refs[ref])) });
    toast(`${slot === 'home' ? 'Home' : 'Work'} saved`, 'success');
    refreshNav();
  } catch {}
}

async function navClearSlot(slot) {
  try {
    await api('/api/nav/places/' + slot, { method: 'DELETE' });
    refreshNav();
  } catch {}
}

async function navClearRecents() {
  try {
    await api('/api/nav/recents', { method: 'DELETE' });
    refreshNav();
  } catch {}
}

async function navEnable() {
  try {
    await api('/api/params/NavigationEnabled', { method: 'POST', body: JSON.stringify({ value: '1' }) });
    toast('Navigation turned on', 'success');
    refreshNav();
  } catch {}
}

/* ---- settings ---- */
function nvOpen(view) {
  if (view !== 'settings') return;
  nvShowView('settings');
  nvRenderSettings();
  if (!nvmSide()) nvSnap('full');
}

// built once per opening, so typing in its fields survives the live updates; nvRenderSettingsLive fills the rest
function nvRenderSettings() {
  const el = document.getElementById('nv-view-settings');
  const mode = localStorage.getItem(NVM_ONLINE_KEY) || 'outside';
  const opt = (v, label) => `<option value="${v}"${mode === v ? ' selected' : ''}>${label}</option>`;
  el.innerHTML = `<div class="nv-place-head">
      <button class="nv-icon-btn" onclick="nvBack()" aria-label="Back">&#8592;</button>
      <div class="nv-grow"><div class="nv-place-title">Navigation settings</div></div>
    </div>
    <section class="nv-section">
      <h3 class="nv-h">Tesla</h3>
      <div id="nv-tesla-box"></div>
    </section>
    <section class="nv-section">
      <h3 class="nv-h">Map</h3>
      <label class="nv-field">Online map pictures
        <select id="nv-online-mode" onchange="nvSetOnlineMode(this.value)">
          ${opt('outside', 'Only outside the downloaded maps')}${opt('never', 'Never, offline roads only')}${opt('always', 'Always (needs internet)')}
        </select>
      </label>
      <div id="nv-coverage" class="nv-muted nv-small"></div>
    </section>
    <section class="nv-section">
      <h3 class="nv-h">Routing</h3>
      <label class="nv-field">Routes come from
        <select id="nv-routing-choice" onchange="nvSetRouting(this.value)">
          <option value="auto">Automatic (Mapbox with a token, else comma, else OpenStreetMap)</option>
          <option value="mapbox">Mapbox (needs a token, live traffic)</option>
          <option value="comma">comma (needs comma prime)</option>
          <option value="osm">OpenStreetMap (free, no traffic)</option>
          <option value="offline">Offline, on the comma (no internet, no traffic)</option>
        </select>
      </label>
      <div id="nv-routing" class="nv-muted nv-small"></div>
      <details class="nv-advanced">
        <summary>Advanced: Mapbox token</summary>
        <p class="nv-muted nv-small">With a Mapbox token, routes not taken from the car come from Mapbox, with live traffic.</p>
        <div id="nav-token-saved" class="nv-small"></div>
        <input type="password" id="nav-token" class="nv-input" placeholder="Mapbox access token (pk.…)" autocomplete="off" spellcheck="false">
        <div class="nv-action-row">
          <button class="nv-btn nv-btn-sm" onclick="navTestToken()">Test</button>
          <button class="nv-btn nv-btn-sm nv-btn-primary" onclick="navSaveToken()">Save</button>
          <button class="nv-btn nv-btn-sm nv-btn-danger" id="nav-token-remove" onclick="navRemoveToken()">Remove</button>
        </div>
        <div class="nv-small" id="nav-token-result"></div>
        <a class="nv-link nv-small" href="https://account.mapbox.com/access-tokens/" target="_blank" rel="noopener">Get a token</a>
      </details>
    </section>`;
  NV.teslaBoxKey = null;
  nvRenderSettingsLive();
}

function nvRenderSettingsLive() {
  const s = NV.state;
  const routing = document.getElementById('nv-routing');
  if (!routing || !s) return;
  const choice = document.getElementById('nv-routing-choice');
  if (choice && document.activeElement !== choice) choice.value = s.routing_choice || 'auto';
  routing.textContent = 'Now: ' + ({
    mapbox: 'Mapbox, with your token (live traffic).',
    comma: "comma's navigation service (comma prime).",
    osm: 'the free OpenStreetMap routing service (no live traffic).',
    offline: 'the comma itself, from the offline maps (no internet, no traffic). Outside them, OpenStreetMap online.',
  }[s.routing] || s.routing);
  if (s.routing_choice === 'mapbox' && !s.mapbox_token_set) routing.textContent += ' Mapbox needs a token (Advanced, below).';
  if (s.routing_choice === 'comma' && s.routing !== 'comma') routing.textContent += ' comma refused: no comma prime.';
  if (NV.tesla?.linked) routing.textContent += " A destination from the car always follows the car's own route.";
  document.getElementById('nav-token-saved').innerHTML = s.mapbox_token_set
    ? `Saved token: <code>${escHtml(s.mapbox_token_masked)}</code>` : 'No Mapbox token saved.';
  document.getElementById('nav-token-remove').style.display = s.mapbox_token_set ? '' : 'none';
  const n = NVM.coverage ? Object.keys(NVM.coverage).length : 0;
  document.getElementById('nv-coverage').innerHTML = n
    ? `${n} map squares downloaded. <button class="nv-link" onclick="navigateTo('maps')">Manage maps</button>`
    : `No maps downloaded: the map and search need the internet. <button class="nv-link" onclick="navigateTo('maps')">Download maps</button>`;
  nvRenderTeslaBox();
}

// the Tesla account box; rebuilt only when what it shows changes, so a pasted address stays put
function nvRenderTeslaBox() {
  const box = document.getElementById('nv-tesla-box');
  const t = NV.tesla;
  if (!box) return;
  const key = JSON.stringify([t?.linked, t?.vehicle?.id, t?.auto_follow, t?.also_send, t?.send_supported, t?.region, NV.loginOpen, t?.car_state]);
  if (key === NV.teslaBoxKey) return;
  NV.teslaBoxKey = key;
  if (!t) { box.innerHTML = '<p class="nv-muted">Could not read the Tesla link.</p>'; return; }
  if (!t.linked) {
    const regions = (t.regions || ['global']).map(r => `<option value="${escHtml(r)}"${r === t.region ? ' selected' : ''}>${r === 'china' ? 'China' : 'Everywhere else'}</option>`).join('');
    box.innerHTML = `<p class="nv-muted nv-small">Link your Tesla account to send places to the car and to follow the destination set on its screen.
        The sign in stays on the comma.</p>
      <ol class="nv-steps nv-small">
        <li>Make a Tesla refresh token with a token app: <a class="nv-link" href="https://apps.apple.com/us/app/auth-app-for-tesla/id1552058613" target="_blank" rel="noopener">Auth App for Tesla</a> (iPhone),
          <a class="nv-link" href="https://play.google.com/store/apps/details?id=net.leveugle.teslatokens" target="_blank" rel="noopener">Tesla Tokens</a> (Android)
          or the <a class="nv-link" href="https://github.com/DoctorMcKay/chromium-tesla-token-generator" target="_blank" rel="noopener">Chrome token generator</a>.
          Sign in to Tesla there.</li>
        <li>Copy the <b>refresh token</b> it shows (a long text) and paste it here.</li>
      </ol>
      <label class="nv-field">Tesla account region <select id="nv-tesla-region">${regions}</select></label>
      <input type="password" id="nv-refresh-token" class="nv-input" placeholder="Refresh token" autocomplete="off" spellcheck="false">
      <button class="nv-btn nv-btn-big nv-btn-primary" onclick="nvTeslaToken()">Link with this token</button>
      <p class="nv-muted nv-small">Make a new token for PitStop rather than reusing one from Home Assistant or another app: Tesla replaces the token
        when PitStop uses it, which signs the other app out.</p>
      <details class="nv-advanced" ${NV.loginOpen ? 'open' : ''}>
        <summary>Sign in on Tesla's page instead</summary>
        <p class="nv-muted nv-small">Tesla currently refuses this sign in for apps like PitStop ("redirect_uri is not registered"). Try it if the token apps stop working.</p>
        <button class="nv-btn" onclick="nvTeslaStart()">Sign in with Tesla</button>
        <div id="nv-login-step" ${NV.loginOpen ? '' : 'hidden'}>
          <ol class="nv-steps nv-small">
            <li>Sign in on the Tesla page that just opened.</li>
            <li>Tesla then shows <b>Page Not Found</b>: that is expected.</li>
            <li>Copy that page's whole address from the address bar and paste it here.</li>
          </ol>
          <input type="url" id="nv-login-url" class="nv-input" placeholder="https://auth.tesla.com/void/callback?code=…" autocomplete="off" spellcheck="false">
          <button class="nv-btn nv-btn-primary" onclick="nvTeslaFinish()">Finish linking</button>
        </div>
      </details>`;
    return;
  }
  const v = t.vehicle;
  const carLine = v
    ? `<div class="nv-row"><span class="nv-place-icon">&#128663;</span><div class="nv-grow"><div class="nv-place-name">${escHtml(v.name)}</div>
         <div class="nv-muted nv-small">${escHtml([v.year, v.model && `Model ${v.model}`].filter(Boolean).join(' '))}${t.car_state ? ` &middot; ${escHtml(t.car_state)}` : ''}</div></div>
         <button class="nv-btn nv-btn-sm" onclick="nvTeslaCars()">Change</button></div>
       ${v.send_supported ? '' : '<p class="nv-muted nv-small">This car needs Tesla\'s signed commands to receive places, so PitStop can only read its destination.</p>'}`
    : '<p class="nv-small">Choose your car:</p>';
  box.innerHTML = `${carLine}
    <div id="nv-car-list"></div>
    <label class="nv-toggle"><input type="checkbox" ${t.auto_follow ? 'checked' : ''} onchange="nvTeslaSetting('auto_follow', this.checked)">
      <span><b>Follow the car's destination</b><span class="nv-muted nv-small">While driving, a destination set on the car's screen is used here,
        with the car's own route. Checked every 30 s (60 s on a metered hotspot); the car is never woken for it.</span></span></label>
    <label class="nv-toggle"><input type="checkbox" ${t.also_send ? 'checked' : ''} ${t.send_supported ? '' : 'disabled'} onchange="nvTeslaSetting('also_send', this.checked)">
      <span><b>Also send places to the car</b><span class="nv-muted nv-small">A place picked here goes to the car's screen too.</span></span></label>
    <div class="nv-action-row">
      <button class="nv-btn" onclick="nvImport(false)">Import the car's destination</button>
    </div>
    <details class="nv-advanced">
      <summary>Advanced: unlink</summary>
      <p class="nv-muted nv-small">PitStop forgets the Tesla sign in. Linking again needs a new token.</p>
      <div class="nv-action-row">
        <button class="nv-btn nv-btn-danger" onclick="nvTeslaSignOut()">Unlink</button>
      </div>
    </details>`;
  if (!v) nvTeslaCars();
}

async function nvTeslaStart() {
  const region = document.getElementById('nv-tesla-region')?.value || 'global';
  const tab = window.open('about:blank', '_blank');  // opened within the tap, or a popup blocker eats it
  const r = await nvCall('/api/tesla/link', 'POST', { action: 'start', region });
  if (!r.ok) { tab?.close(); toast(r.data.error || 'Could not start the sign in', 'error'); return; }
  NV.loginOpen = true;
  NV.teslaBoxKey = null;
  nvRenderTeslaBox();
  if (tab) tab.location.href = r.data.url;
  else window.location.href = r.data.url;
}

async function nvTeslaFinish() {
  const url = document.getElementById('nv-login-url').value.trim();
  if (!url) { toast('Paste the address of the Page Not Found page first', 'error'); return; }
  const r = await nvCall('/api/tesla/link', 'POST', { action: 'finish', url });
  if (!r.ok) { toast(r.data.error || 'The sign in failed', 'error'); return; }
  NV.loginOpen = false;
  toast('Tesla account linked', 'success');
  nvLinked(r.data);
}

async function nvTeslaToken() {
  const token = document.getElementById('nv-refresh-token').value.trim();
  const region = document.getElementById('nv-tesla-region')?.value || 'global';
  const r = await nvCall('/api/tesla/link', 'POST', { action: 'token', refresh_token: token, region });
  if (!r.ok) { toast(r.data.error || 'That token did not work', 'error'); return; }
  toast('Tesla account linked', 'success');
  nvLinked(r.data);
}

function nvLinked(data) {
  const { success, cars, ...status } = data;
  void success;
  NV.tesla = status;
  NV.teslaBoxKey = null;
  renderNav();
  if (cars && cars.length > 1 && !status.vehicle) nvShowCars(cars);
}

async function nvTeslaCars() {
  const list = document.getElementById('nv-car-list');
  if (list) list.innerHTML = '<p class="nv-muted nv-small">Loading the cars…</p>';
  const r = await nvCall('/api/tesla/cars', 'GET');
  if (!r.ok) { if (list) list.innerHTML = `<p class="nv-muted nv-small">${escHtml(r.data.error || 'Could not list the cars')}</p>`; return; }
  nvShowCars(r.data.cars || []);
}

function nvShowCars(cars) {
  const list = document.getElementById('nv-car-list');
  if (!list) return;
  list.innerHTML = cars.length ? `<div class="nv-list">${cars.map(c => `<button class="nv-place" onclick="nvTeslaSelect('${escHtml(String(c.id))}')">
      <span class="nv-place-icon">&#128663;</span><span class="nv-place-text"><span class="nv-place-name">${escHtml(c.name)}</span>
      <span class="nv-place-addr">${escHtml([c.year, `Model ${c.model}`, c.vin_tail].filter(Boolean).join(' · '))}</span></span></button>`).join('')}</div>`
    : '<p class="nv-muted nv-small">No car on this Tesla account.</p>';
}

async function nvTeslaSelect(id) {
  const r = await nvCall('/api/tesla/link', 'POST', { action: 'select', vehicle_id: id });
  if (!r.ok) { toast(r.data.error || 'Could not choose that car', 'error'); return; }
  nvLinked(r.data);
}

async function nvTeslaSetting(name, value) {
  const r = await nvCall('/api/tesla/link', 'POST', { action: 'settings', [name]: value });
  if (!r.ok) { toast(r.data.error || 'Could not save', 'error'); return; }
  nvLinked(r.data);
}

function nvTeslaSignOut() {
  showModal('Unlink the Tesla account', '<p>PitStop forgets the sign in. The car keeps its destination.</p>', [
    { label: 'Cancel', action: '', cls: '' },
    { label: 'Unlink', action: 'nvTeslaDoSignOut()', cls: 'btn-danger' },
  ]);
}

async function nvTeslaDoSignOut() {
  const r = await nvCall('/api/tesla/link', 'DELETE');
  if (!r.ok) { toast(r.data.error || 'Could not unlink', 'error'); return; }
  nvLinked(r.data);
}

async function nvSetRouting(choice) {
  const r = await nvCall('/api/nav/routing', 'POST', { routing: choice });
  if (!r.ok) { toast(r.data.error || 'Could not change the routing', 'error'); return; }
  NV.state = { ...NV.state, routing: r.data.routing, routing_choice: r.data.routing_choice };
  nvRenderSettingsLive();
  toast('Routing changed, used from the next route', 'success');
}

function nvSetOnlineMode(mode) {
  localStorage.setItem(NVM_ONLINE_KEY, mode);
  nvmApplyOnlineMode();
}

/* ---- Mapbox token (advanced) ---- */
function navTokenResult(ok, msg) {
  const el = document.getElementById('nav-token-result');
  el.className = 'nv-small ' + (ok ? 'nv-ok' : 'nv-bad');
  el.textContent = msg;
}

async function navTestToken() {
  const token = document.getElementById('nav-token').value.trim();
  if (!token && !NV.state?.mapbox_token_set) { navTokenResult(false, 'Enter a token first.'); return; }
  navTokenResult(true, token ? 'Testing the entered token…' : 'Testing the saved token…');
  try {
    const r = await api('/api/nav/token/test', { method: 'POST', body: JSON.stringify({ token }), silent: true });
    navTokenResult(r.ok, r.message);
  } catch (e) { navTokenResult(false, e.message); }
}

async function navSaveToken(force) {
  const input = document.getElementById('nav-token');
  const token = input.value.trim();
  if (!token) { navTokenResult(false, 'Enter a token to save.'); return; }
  navTokenResult(true, 'Testing before saving…');
  const r = await nvCall('/api/nav/token', 'POST', { token, force: !!force });
  if (r.status === 422) {
    navTokenResult(false, r.data.message);
    showModal('Token test failed', `<p>${escHtml(r.data.message || '')}</p><p>Save it anyway? Routing falls back to OpenStreetMap while Mapbox refuses it.</p>`, [
      { label: 'Cancel', action: '', cls: '' },
      { label: 'Save anyway', action: 'navSaveToken(true)', cls: 'btn-danger' },
    ]);
    return;
  }
  if (!r.ok) { navTokenResult(false, r.data.message || r.data.error || 'Could not save'); return; }
  input.value = '';
  navTokenResult(true, 'Saved. navd uses it from the next drive.');
  refreshNav();
}

async function navRemoveToken() {
  try {
    await api('/api/nav/token', { method: 'POST', body: JSON.stringify({ token: '' }) });
    navTokenResult(true, 'Token removed.');
    refreshNav();
  } catch {}
}
