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
  teslaBoxKey: null,
  routingKey: null,
  showSaved: false,    // the Saved chip shows the saved places instead of the recent ones
  pickFor: null,       // home | work, while searching for a place to keep as one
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
    document.getElementById('nv-trip').innerHTML = emptyError('Could not read the navigation state.', 'refreshNav()');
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

function nvZoom(step) {
  if (!NVM.map) return;
  if (step > 0) NVM.map.zoomIn(); else NVM.map.zoomOut();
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
  nvRenderHead();
  nvRenderNotice();
  if (NV.view === 'home') {
    nvRenderTrip();
    nvRenderChips();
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

// the panel header: the Tesla link as a pill, and where the route comes from
function nvRenderHead() {
  const t = NV.tesla;
  let tesla = '';
  if (t?.linked) {
    const name = t.vehicle?.name || 'Tesla';
    const sending = t.send && ['starting', 'waking', 'sending'].includes(t.send.stage);
    tesla = sending ? pill('info', `${name}: sending`)
      : t.car_state === 'online' ? pill('ok', `${name}: online`)
      : t.car_state === 'asleep' ? pill('idle', `${name}: asleep`)
      : t.car_state === 'offline' ? pill('idle', `${name}: offline`) : pill('info', name);
  }
  document.getElementById('nv-tesla-pill').innerHTML = tesla;
  document.getElementById('nv-source').innerHTML = NV.state.destination ? nvRouteSource() : '';
}

function nvRenderNotice() {
  const s = NV.state;
  const out = [];
  if (!s.enabled) out.push(notice('warn', 'Off', "openpilot won't follow a destination.", ['Turn on', 'navEnable()']));
  if (s.onroad && !s.position) out.push(notice('warn', 'No position', 'Waiting for a GPS fix.'));
  const t = NV.tesla;
  if (t?.linked && t.error) out.push(notice('bad', 'Tesla', t.error));
  document.getElementById('nv-notice').innerHTML = out.join('');
}

function nvRouteSource() {
  const s = NV.state;
  const r = NV.tesla?.route;
  const changed = r?.changed_at && Date.now() / 1000 - r.changed_at < 600 ? ` · route updated from the car ${nvAgo(r.changed_at)}` : '';
  if (s.route_from_car) return (r?.state === 'line' ? "The car's route, without turns" : "The car's route") + changed;
  const off = s.offline_route;
  if (s.routing === 'offline' && off) return escHtml(off.state === 'used' ? 'Route made on the comma' : off.message || '');
  const base = { mapbox: 'Route from Mapbox', comma: 'Route from comma', osm: 'Route from OpenStreetMap',
                 offline: 'Route made on the comma' }[s.routing] || '';
  if (s.destination?.source === 'tesla' && r && r.state === 'stale') return `${base} (${escHtml(r.message || '')})`;
  return base;
}

function nvAgo(at) {
  const sec = Math.max(0, Math.round(Date.now() / 1000 - at));
  return sec < 60 ? `${sec} s ago` : `${Math.round(sec / 60)} min ago`;
}

// what to do next first, then when and how far, then where to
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
    if (fromCar && t.energy_at_arrival != null) extra.push(`<div><b>${Math.round(t.energy_at_arrival)} %</b><span>On arrival</span></div>`);
    if (fromCar && t.traffic_minutes_delay >= 1) extra.push(`<div class="nv-delay"><b>+${Math.round(t.traffic_minutes_delay)} min</b><span>Traffic</span></div>`);
    body = `<div class="nv-man">
        <div class="nv-arrow">${navArrow(i)}</div>
        <div class="nv-man-main">
          <div class="nv-man-dist">${navFmtDistance(i.maneuverDistance)}</div>
          <div class="nv-man-text">${escHtml(i.maneuverPrimaryText || '')}</div>
          ${i.maneuverSecondaryText ? `<div class="nv-man-sub">${escHtml(i.maneuverSecondaryText)}</div>` : ''}
        </div>
        ${limit ? `<div class="nv-limit" title="Speed limit">${limit}</div>` : ''}
      </div>
      <div class="nv-stats">
        <div><b>${nvClock(i.timeRemaining)}</b><span>Arrival</span></div>
        <div><b>${navFmtDuration(i.timeRemaining)}</b><span>Left</span></div>
        <div><b>${navFmtDistance(i.distanceRemaining)}</b><span>To go</span></div>
        ${extra.join('')}
      </div>`;
  } else {
    const why = !s.enabled ? 'Turn navigation on to get a route.' : !s.onroad ? 'The route is made once the car is on.' : 'Making the route';
    body = emptyWaiting(why);
  }
  const t = NV.tesla;
  const canSend = t?.linked && t.send_supported && d.source !== 'tesla';
  const ref = nvRef(d);
  el.innerHTML = `<div class="c nv-trip">
      ${body}
      <div class="nv-dest">
        <button class="nv-dest-name" onclick="nvOpenPlaceRef(${ref})">
          <span class="c-sub">${d.source === 'tesla' ? 'From the car' : 'Going to'}</span>
          <b>${escHtml(d.name)}</b>
        </button>
        ${canSend ? `<button class="btn" onclick="nvSendRef(${ref})">Send to car</button>` : ''}
        <button class="btn" onclick="navClearDestination()">End</button>
      </div>
      ${nvSendStatus(d)}
    </div>`;
}

// Home, Work and Saved beside the search
function nvRenderChips() {
  const el = document.getElementById('nv-chips');
  if (NV.query) { el.innerHTML = ''; return; }
  const p = NV.state.places;
  const slot = (key, label, ic) => {
    const place = p[key];
    if (!place) return `<button class="chip chip-empty" onclick="nvPickSlot('${key}')">${icon(ic)}Set ${label.toLowerCase()}</button>`;
    return `<button class="chip" onclick="nvGoRef(${nvRef(place)})" title="${escHtml(place.name)}">${icon(ic)}${label}</button>`;
  };
  const n = p.favorites.length;
  el.innerHTML = slot('home', 'Home', 'home') + slot('work', 'Work', 'work')
    + (n ? `<button class="chip${NV.showSaved ? ' on' : ''}" aria-pressed="${!!NV.showSaved}" onclick="nvToggleSaved()">${icon('star')}Saved <i>${n}</i></button>` : '');
}

function nvToggleSaved() { NV.showSaved = !NV.showSaved; renderNav(); }

// an empty Home or Work: search for the place, then the place view offers to keep it
function nvPickSlot(slot) {
  NV.pickFor = slot;
  const input = document.getElementById('nav-search');
  input.placeholder = `Search for ${slot}`;
  input.focus();
}

// the car's destination, as one suggestion row, only when there is one to use
function nvRenderCar() {
  const el = document.getElementById('nv-car');
  const t = NV.tesla;
  const trip = t?.linked && t.vehicle ? t.trip : null;
  if (!trip || nvSamePlace(trip, NV.state.destination) || NV.query) { el.innerHTML = ''; return; }
  const bits = [trip.minutes_to_arrival != null ? navFmtDuration(trip.minutes_to_arrival * 60) : '',
                trip.km_to_arrival != null ? navFmtDistance(trip.km_to_arrival * 1000) : ''].filter(Boolean).join(' · ');
  el.innerHTML = `<div class="lrow nv-suggest">
      <span class="lrow-ic">${icon('car')}</span>
      <span class="lrow-t"><b>The car is going to ${escHtml(trip.name)}</b>${bits ? `<span>${bits}</span>` : ''}</span>
      <button class="btn btn-primary" onclick="nvImport(false)">Use it</button>
    </div>`;
}

function nvPlaceRow(place, ic) {
  const ref = nvRef(place);
  const pos = NV.state?.position;
  const dist = pos ? navFmtDistance(nvMeters(pos, place)) : '';
  return `<button class="lrow" onclick="nvOpenPlaceRef(${ref})">
      <span class="lrow-ic">${icon(ic || 'pin')}</span>
      <span class="lrow-t"><b>${escHtml(place.name)}</b>${place.address ? `<span>${escHtml(place.address)}</span>` : ''}</span>
      ${dist ? `<span class="lrow-end">${dist}</span>` : ''}
    </button>`;
}

function nvRenderPlaces() {
  const el = document.getElementById('nv-places');
  if (NV.query) { el.innerHTML = ''; return; }
  const p = NV.state.places;
  if (NV.showSaved && p.favorites.length) {
    el.innerHTML = `<div class="sect-h"><h2>Saved</h2></div><div class="lrows">${p.favorites.map(f => nvPlaceRow(f, 'star')).join('')}</div>`;
    return;
  }
  const recents = p.recents.slice(0, 8).map(r => nvPlaceRow(r, 'recent')).join('');
  el.innerHTML = recents
    ? `<div class="sect-h"><h2>Recent</h2><button class="link-btn" onclick="navClearRecents()">Clear</button></div><div class="lrows">${recents}</div>`
    : emptyNone('Search for a place, or tap the map.');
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
  if (online || !NV.results.length) el.innerHTML = emptyWaiting(online ? 'Searching online' : 'Searching');
  if (NV.view !== 'home') nvShowView('home');
  document.getElementById('nv-places').innerHTML = '';
  document.getElementById('nv-chips').innerHTML = '';
  try {
    const res = await api(`/api/nav/search?q=${encodeURIComponent(q)}${online ? '&online=1' : ''}`, { silent: true });
    if (seq !== NV.searchSeq) return;
    NV.results = res.results || [];
    NV.resultsSource = res.source || (online ? 'online' : 'offline');
  } catch (e) {
    if (seq !== NV.searchSeq) return;
    NV.results = [];
    NV.resultsSource = online ? 'online' : 'offline';
    el.innerHTML = emptyError(e.message, online ? '' : 'nvSearch(true)');
    return;
  }
  renderNav();
}

function nvRenderResults() {
  const el = document.getElementById('nv-results');
  if (!NV.query || NV.resultsSource == null) { if (!NV.query) el.innerHTML = ''; return; }
  const offline = NV.resultsSource !== 'online';
  const rows = NV.results.map(r => nvPlaceRow(r, 'pin')).join('');
  el.innerHTML = `<div class="sect-h"><h2>${offline ? 'On the offline maps' : 'Online'}</h2>
      ${offline ? '<button class="link-btn" onclick="nvSearch(true)">Search online</button>' : ''}</div>
    ${rows ? `<div class="lrows">${rows}</div>` : emptyNone(offline ? 'Nothing by that name on the downloaded maps.' : 'Nothing found.')}`;
}

function nvClearSearch(keepFocus) {
  const input = document.getElementById('nav-search');
  input.value = '';
  document.getElementById('nv-search-clear').hidden = true;
  NV.query = '';
  NV.results = [];
  NV.resultsSource = null;
  NV.searchSeq++;
  if (keepFocus !== true) { NV.pickFor = null; input.placeholder = 'Street, coordinates or a map link'; }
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
      ? `<button class="btn nv-big" onclick="nvSendRef(${ref})">${icon('send')}Send to ${escHtml(t.vehicle.name)}</button>`
      : `<p class="c-text">This car needs Tesla's signed commands to receive a place; PitStop can't send those yet.</p>`;
  }
  const toggle = (on, label, ic, fn) => `<button class="chip${on ? ' on' : ''}" aria-pressed="${on}" onclick="${fn}">${icon(ic)}${label}</button>`;
  const pick = NV.pickFor && NV.pickFor !== slot
    ? `<button class="btn nv-big" onclick="nvSetSlotRef(${ref}, '${NV.pickFor}')">Keep as ${NV.pickFor}</button>` : '';
  el.innerHTML = `<div class="nv-sub-head">
      <button class="btn btn-icon" onclick="nvBack()" aria-label="Back">${icon('back')}</button>
      <div class="nv-grow">
        <h2>${escHtml(p.name)}</h2>
        ${p.address ? `<div class="c-sub">${escHtml(p.address)}</div>` : ''}
        <div class="c-sub">${pos ? `${navFmtDistance(nvMeters(pos, p))} away · ` : ''}<code>${p.latitude.toFixed(5)}, ${p.longitude.toFixed(5)}</code></div>
      </div>
    </div>
    <div class="nv-actions">
      ${pick}
      ${isDest ? notice('info', 'Now', 'This is the destination now.')
               : `<button class="btn btn-primary nv-big" onclick="nvGoRef(${ref})">${icon('locate')}Navigate here</button>`}
      ${send}
      ${nvSendStatus(p)}
      <div class="chips">
        ${toggle(fav, fav ? 'Saved' : 'Save', 'star', fav ? `nvUnfavoriteRef(${ref})` : `nvFavoriteRef(${ref})`)}
        ${toggle(slot === 'home', 'Home', 'home', slot === 'home' ? "navClearSlot('home')" : `nvSetSlotRef(${ref}, 'home')`)}
        ${toggle(slot === 'work', 'Work', 'work', slot === 'work' ? "navClearSlot('work')" : `nvSetSlotRef(${ref}, 'work')`)}
      </div>
    </div>`;
}

// what a send to the car is doing, under the place it was for
const NV_SEND_PILL = { starting: ['info', 'Starting'], waking: ['info', 'Waking the car'], sending: ['info', 'Sending'], sent: ['info', 'Sent'],
  confirmed: ['ok', 'On the car'], asleep: ['warn', 'Car asleep'], error: ['bad', 'Not sent'] };
function nvSendStatus(place) {
  const send = NV.tesla?.send;
  if (!send || !nvSamePlace(send.place, place) || Date.now() / 1000 - send.at > 120) return '';
  const [tone, word] = NV_SEND_PILL[send.stage] || ['info', send.stage];
  const left = send.seconds_left ? ` (${send.seconds_left} s)` : '';
  const wake = send.stage === 'asleep' ? '<button class="btn btn-sm" onclick="nvSendPlace(NV.tesla.send.place, true)">Wake it and send</button>' : '';
  return notice(tone, word, `${send.message || ''}${left}`, wake);
}

/* ---- actions ---- */
function nvGoRef(ref) { navGoTo(NV.refs[ref]); }

async function navGoTo(place) {
  if (!place) return;
  try {
    await api('/api/nav/destination', { method: 'POST', body: JSON.stringify(nvPlain(place)) });
    toast(`Navigating to ${place.name}`, 'success');
    NV.place = null;
    NV.pickFor = null;
    nvClearSearch();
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
    showModal('No route on the car', `<p>${escHtml(r.data.error || '')}</p>
      <p>The last route the car gave goes to <b>${escHtml(last.name)}</b> (${escHtml(km)}, ${escHtml(nvWhen(last.at))}).</p>`, [
      { label: 'Cancel', action: '', cls: '' },
      { label: 'Use the last route', action: 'nvImport(false, true)', cls: 'btn-primary' },
    ]);
    return;
  }
  toast(r.data.error || "Could not read the car's destination", 'error');
}

function navClearDestination() {
  showModal('End navigation?', '<p>openpilot stops following this destination.</p>', [
    { label: 'Keep going', action: '', cls: '' },
    { label: 'End', action: 'navDoClearDestination()', cls: 'btn-primary' },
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
    if (NV.pickFor === slot) { NV.pickFor = null; nvClearSearch(); nvBack(); }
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

/* ---- settings: Tesla, where routes come from, the map ---- */
function nvOpen(view) {
  if (view !== 'settings') return;
  nvShowView('settings');
  nvRenderSettings();
  if (!nvmSide()) nvSnap('full');
}

const NV_ROUTING = [
  ['auto', 'Automatic', 'The best one available: Mapbox with a token, then comma, then OpenStreetMap'],
  ['offline', 'The comma, offline', 'From the downloaded maps, no internet needed. Outside them, OpenStreetMap online'],
  ['osm', 'OpenStreetMap', 'Free online routing'],
  ['mapbox', 'Mapbox', 'Online, with live traffic'],
  ['comma', 'comma', "comma's own navigation service"],
];

// built once per opening, so typing in its fields survives the live updates; nvRenderSettingsLive fills the rest
function nvRenderSettings() {
  const el = document.getElementById('nv-view-settings');
  el.innerHTML = `<div class="nv-sub-head">
      <button class="btn btn-icon" onclick="nvBack()" aria-label="Back">${icon('back')}</button>
      <div class="nv-grow"><h2>Navigation settings</h2></div>
    </div>
    <div class="sect-h"><h2>Tesla</h2></div>
    <div id="nv-tesla-box"></div>
    <div class="sect-h"><h2>Routes come from</h2></div>
    <div class="rcards" id="nv-routing" role="radiogroup" aria-label="Routes come from"></div>
    <div id="nv-mapbox"></div>
    <div class="sect-h"><h2>Map</h2></div>
    <div class="lrows" id="nv-map-settings"></div>`;
  NV.teslaBoxKey = null;
  NV.routingKey = null;
  nvRenderSettingsLive();
}

function nvRenderSettingsLive() {
  const s = NV.state;
  const box = document.getElementById('nv-routing');
  if (!box || !s) return;
  const n = NVM.coverage ? Object.keys(NVM.coverage).length : 0;
  const key = JSON.stringify([s.routing, s.routing_choice, s.mapbox_token_set, s.prime, n > 0, s.online_map]);
  if (key !== NV.routingKey) {
    NV.routingKey = key;
    const needs = {
      offline: n ? pill('idle', 'No traffic') : pill('warn', 'No maps downloaded'),
      osm: pill('idle', 'No traffic'),
      mapbox: s.mapbox_token_set ? pill('ok', 'Live traffic') : pill('warn', 'Needs a token'),
      comma: s.prime ? pill('ok', 'comma prime') : pill('warn', 'Needs comma prime'),
      auto: pill('info', `Now: ${({ mapbox: 'Mapbox', comma: 'comma', osm: 'OpenStreetMap', offline: 'the comma' })[s.routing] || s.routing}`),
    };
    const dim = { offline: !n, comma: !s.prime };
    box.innerHTML = NV_ROUTING.map(([v, title, sub]) => {
      const on = (s.routing_choice || 'auto') === v;
      return `<button type="button" class="rcard${on ? ' on' : ''}${dim[v] ? ' dim' : ''}" role="radio" aria-checked="${on}" onclick="nvSetRouting('${v}')">
          <span class="rcard-dot"></span><span class="rcard-t"><b>${title}</b><span>${sub}</span></span>${needs[v]}</button>`;
    }).join('');
    // Mapbox token fields, under its card when it is chosen or a token is kept
    const mb = document.getElementById('nv-mapbox');
    const showToken = s.routing_choice === 'mapbox' || s.mapbox_token_set;
    if (!showToken) mb.innerHTML = '';
    else if (!mb.innerHTML) {
      mb.innerHTML = `<div class="c nv-token">
          <div class="c-text" id="nav-token-saved"></div>
          <input type="password" id="nav-token" class="nv-input" placeholder="Mapbox access token (pk.…)" autocomplete="off" spellcheck="false" aria-label="Mapbox token">
          <div class="nv-btn-row">
            <button class="btn btn-sm" onclick="navTestToken()">Test</button>
            <button class="btn btn-sm btn-primary" onclick="navSaveToken()">Save</button>
            <button class="btn btn-sm" id="nav-token-remove" onclick="navRemoveToken()">Remove</button>
            <a class="link-btn" href="https://account.mapbox.com/access-tokens/" target="_blank" rel="noopener">Get a token</a>
          </div>
          <div class="c-text" id="nav-token-result"></div>
        </div>`;
    }
    const saved = document.getElementById('nav-token-saved');
    if (saved) {
      saved.innerHTML = s.mapbox_token_set ? `Token kept on the comma: <code>${escHtml(s.mapbox_token_masked)}</code>` : 'No Mapbox token yet.';
      document.getElementById('nav-token-remove').hidden = !s.mapbox_token_set;
    }
    const mode = s.online_map || 'outside';
    const seg = [['outside', 'Outside the offline maps'], ['always', 'Always'], ['never', 'Never']]
      .map(([v, label]) => `<button class="seg-btn${mode === v ? ' active' : ''}" onclick="nvSetOnlineMode('${v}')">${label}</button>`).join('');
    document.getElementById('nv-map-settings').innerHTML = `
      <div class="lrow"><span class="lrow-ic">${icon('map')}</span>
        <span class="lrow-t"><b>Offline maps</b><span>${n ? `${n} map squares on the comma` : 'None: the map and search need the internet'}</span></span>
        <button class="btn btn-sm" onclick="navigateTo('maps')">Maps</button></div>
      <div class="lrow lrow-col"><span class="lrow-t"><b>Online map pictures</b><span>Pictures of the map from openstreetmap.org, where the offline roads are not enough</span></span>
        <div class="seg">${seg}</div></div>`;
  }
  nvRenderTeslaBox();
}

// the Tesla part of the settings; rebuilt only when what it shows changes
function nvRenderTeslaBox() {
  const box = document.getElementById('nv-tesla-box');
  const t = NV.tesla;
  if (!box) return;
  const key = JSON.stringify([t?.linked, t?.vehicle?.id, t?.auto_follow, t?.also_send, t?.send_supported, t?.car_state]);
  if (key === NV.teslaBoxKey) return;
  NV.teslaBoxKey = key;
  if (!t) { box.innerHTML = emptyError('Could not read the Tesla link.', 'nvRefreshTesla().then(renderNav)'); return; }
  if (!t.linked) {
    box.innerHTML = `<div class="lrows"><div class="lrow"><span class="lrow-ic">${icon('car')}</span>
        <span class="lrow-t"><b>Link a Tesla</b><span>Send places to the car and follow the destination set on its screen. The sign in stays on the comma.</span></span>
        <button class="btn btn-primary" onclick="nvTeslaDialog()">Link</button></div></div>`;
    return;
  }
  const v = t.vehicle;
  const car = v
    ? `<div class="lrow"><span class="lrow-ic">${icon('car')}</span>
        <span class="lrow-t"><b>${escHtml(v.name)}</b><span>${escHtml([v.year, v.model && `Model ${v.model}`, t.car_state].filter(Boolean).join(' · '))}</span></span>
        ${pill('ok', 'Linked')}<button class="btn btn-sm" onclick="nvTeslaCars()">Change</button></div>`
    : '<div class="c-text">Choose the car:</div>';
  box.innerHTML = `<div class="lrows">${car}
      <div id="nv-car-list"></div>
      <div class="lrow"><span class="lrow-t"><b>Follow the car's destination</b>
        <span>While driving, a destination set on the car's screen is used here, with the car's own route. Checked every 30 s (60 s on a metered hotspot); the car is never woken for it.</span></span>
        ${switchBtn("Follow the car's destination", t.auto_follow, "nvTeslaSetting.bind(null, 'auto_follow')")}</div>
      <div class="lrow"><span class="lrow-t"><b>Also send places to the car</b>
        <span>${t.send_supported ? "A place picked here goes to the car's screen too." : "This car needs Tesla's signed commands to receive places, so PitStop can only read its destination."}</span></span>
        ${switchBtn('Also send places to the car', t.also_send, "nvTeslaSetting.bind(null, 'also_send')", !t.send_supported)}</div>
      <div class="lrow"><span class="lrow-t"><b>The car's destination now</b><span>Take the destination set on the car's screen once</span></span>
        <button class="btn btn-sm" onclick="nvImport(false)">Import</button></div>
    </div>
    <details class="c-more"><summary>Unlink</summary>
      <p class="c-text">PitStop forgets the Tesla sign in. Linking again needs a new token.</p>
      <button class="btn btn-sm btn-danger" onclick="nvTeslaSignOut()">Unlink</button>
    </details>`;
  if (!v) nvTeslaCars();
}

// linking a Tesla: region, a token from a token app, paste it; Tesla's own sign in page stays under Advanced
function nvTeslaDialog() {
  const t = NV.tesla || {};
  const regions = (t.regions || ['global']).map(r => `<option value="${escHtml(r)}"${r === t.region ? ' selected' : ''}>${r === 'china' ? 'China' : 'Everywhere else'}</option>`).join('');
  showModal('Link a Tesla', `<ol class="steps">
      <li><b>Tesla account region</b><select id="nv-tesla-region" class="nv-input">${regions}</select></li>
      <li><b>Make a refresh token</b><span>With a token app:
        <a href="https://apps.apple.com/us/app/auth-app-for-tesla/id1552058613" target="_blank" rel="noopener">Auth App for Tesla</a> (iPhone),
        <a href="https://play.google.com/store/apps/details?id=net.leveugle.teslatokens" target="_blank" rel="noopener">Tesla Tokens</a> (Android) or the
        <a href="https://github.com/DoctorMcKay/chromium-tesla-token-generator" target="_blank" rel="noopener">Chrome token generator</a>. Sign in to Tesla there.
        Make a new token for PitStop: Tesla replaces a token when it is used, which signs out the app that made it.</span></li>
      <li><b>Paste the refresh token</b><input type="password" id="nv-refresh-token" class="nv-input" placeholder="Refresh token" autocomplete="off" spellcheck="false">
        <button class="btn btn-primary" onclick="nvTeslaToken()">Link with this token</button></li>
    </ol>
    <details class="c-more"><summary>Advanced: sign in on Tesla's page</summary>
      <p class="c-text">Tesla currently refuses this sign in for apps like PitStop ("redirect_uri is not registered"). Try it if the token apps stop working.</p>
      <button class="btn btn-sm" onclick="nvTeslaStart()">Sign in with Tesla</button>
      <div id="nv-login-step" hidden>
        <ol class="steps">
          <li><span>Sign in on the Tesla page that just opened. Tesla then shows <b>Page Not Found</b>: that is expected.</span></li>
          <li><span>Copy that page's whole address and paste it here.</span>
            <input type="url" id="nv-login-url" class="nv-input" placeholder="https://auth.tesla.com/void/callback?code=…" autocomplete="off" spellcheck="false">
            <button class="btn btn-primary" onclick="nvTeslaFinish()">Finish linking</button></li>
        </ol>
      </div>
    </details>`, [{ label: 'Close', cls: '' }]);
}

async function nvTeslaStart() {
  const region = document.getElementById('nv-tesla-region')?.value || 'global';
  const tab = window.open('about:blank', '_blank');  // opened within the tap, or a popup blocker eats it
  const r = await nvCall('/api/tesla/link', 'POST', { action: 'start', region });
  if (!r.ok) { tab?.close(); toast(r.data.error || 'Could not start the sign in', 'error'); return; }
  const step = document.getElementById('nv-login-step');
  if (step) step.hidden = false;
  if (tab) tab.location.href = r.data.url;
  else window.location.href = r.data.url;
}

async function nvTeslaFinish() {
  const url = document.getElementById('nv-login-url').value.trim();
  if (!url) { toast('Paste the address of the Page Not Found page first', 'error'); return; }
  const r = await nvCall('/api/tesla/link', 'POST', { action: 'finish', url });
  if (!r.ok) { toast(r.data.error || 'The sign in did not work', 'error'); return; }
  closeModal();
  toast('Tesla linked', 'success');
  nvLinked(r.data);
}

async function nvTeslaToken() {
  const token = document.getElementById('nv-refresh-token').value.trim();
  const region = document.getElementById('nv-tesla-region')?.value || 'global';
  const r = await nvCall('/api/tesla/link', 'POST', { action: 'token', refresh_token: token, region });
  if (!r.ok) { toast(r.data.error || 'That token did not work', 'error'); return; }
  closeModal();
  toast('Tesla linked', 'success');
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
  if (list) list.innerHTML = emptyWaiting('Loading the cars');
  const r = await nvCall('/api/tesla/cars', 'GET');
  if (!r.ok) { if (list) list.innerHTML = emptyError(r.data.error || 'Could not list the cars', 'nvTeslaCars()'); return; }
  nvShowCars(r.data.cars || []);
}

function nvShowCars(cars) {
  const list = document.getElementById('nv-car-list');
  if (!list) return;
  list.innerHTML = cars.length ? cars.map(c => `<button class="lrow" onclick="nvTeslaSelect('${escHtml(String(c.id))}')">
      <span class="lrow-ic">${icon('car')}</span><span class="lrow-t"><b>${escHtml(c.name)}</b>
      <span>${escHtml([c.year, `Model ${c.model}`, c.vin_tail].filter(Boolean).join(' · '))}</span></span></button>`).join('')
    : emptyNone('No car on this Tesla account.');
}

async function nvTeslaSelect(id) {
  const r = await nvCall('/api/tesla/link', 'POST', { action: 'select', vehicle_id: id });
  if (!r.ok) { toast(r.data.error || 'Could not choose that car', 'error'); return; }
  nvLinked(r.data);
}

async function nvTeslaSetting(name, value) {
  const r = await nvCall('/api/tesla/link', 'POST', { action: 'settings', [name]: value });
  if (!r.ok) { toast(r.data.error || 'Not saved', 'error'); return; }
  nvLinked(r.data);
}

function nvTeslaSignOut() {
  showModal('Unlink the Tesla?', '<p>PitStop forgets the sign in. The car keeps its destination.</p>', [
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
  toast('Used from the next route', 'success');
}

// kept on the comma, so every phone and computer shows the same map
async function nvSetOnlineMode(mode) {
  const r = await nvCall('/api/nav/routing', 'POST', { online_map: mode });
  if (!r.ok) { toast(r.data.error || 'Not saved', 'error'); return; }
  NV.state = { ...NV.state, online_map: r.data.online_map };
  nvmApplyOnlineMode();
  nvRenderSettingsLive();
}

/* ---- Mapbox token ---- */
function navTokenResult(ok, msg) {
  const el = document.getElementById('nav-token-result');
  if (!el) return;
  el.innerHTML = msg ? notice(ok ? 'ok' : 'bad', ok ? 'Token' : 'Token', msg) : '';
}

async function navTestToken() {
  const token = document.getElementById('nav-token').value.trim();
  if (!token && !NV.state?.mapbox_token_set) { navTokenResult(false, 'Enter a token first.'); return; }
  navTokenResult(true, token ? 'Testing the entered token' : 'Testing the saved token');
  try {
    const r = await api('/api/nav/token/test', { method: 'POST', body: JSON.stringify({ token }), silent: true });
    navTokenResult(r.ok, r.message);
  } catch (e) { navTokenResult(false, e.message); }
}

async function navSaveToken(force) {
  const input = document.getElementById('nav-token');
  const token = input.value.trim();
  if (!token) { navTokenResult(false, 'Enter a token to save.'); return; }
  navTokenResult(true, 'Testing before saving');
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
  navTokenResult(true, 'Saved. Used from the next drive.');
  refreshNav();
}

async function navRemoveToken() {
  try {
    await api('/api/nav/token', { method: 'POST', body: JSON.stringify({ token: '' }) });
    navTokenResult(true, 'Token removed.');
    refreshNav();
  } catch {}
}
