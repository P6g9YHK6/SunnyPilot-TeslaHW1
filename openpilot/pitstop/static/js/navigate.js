/* ============ NAVIGATE ============ */
// Point to point navigation, in place of comma connect's: the destination is set the way athena sets it.
const LEAFLET_BASE = 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/';
let navState = null;
let navPollTimer = null;
let navMap = null;
let navLayers = {};
let navRefs = [];          // places the rendered buttons point at, by index
let navResults = [];
let navFitted = false;
let navLeafletPromise = null;
let navHeld = null;        // the place a popup or menu is open for, which outlives the 2s re-render

function stopNavPoll() {
  if (navPollTimer) { clearInterval(navPollTimer); navPollTimer = null; }
}

async function loadNavigate() {
  await refreshNav(false);
  if (!navPollTimer) navPollTimer = setInterval(() => refreshNav(true), 2000);
  initNavMap();
}

async function refreshNav(silent) {
  try {
    navState = await api('/api/nav/status', { silent: true });
    renderNav();
  } catch (e) {
    if (!silent) document.querySelector('#nav-current .card-body').textContent = 'Could not load navigation status.';
  }
}

function navRef(place) {
  navRefs.push(place);
  return navRefs.length - 1;
}

function navFmtDistance(meters) {
  if (meters == null || !isFinite(meters)) return '—';
  if (navState?.metric) {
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
  return `${Math.floor(m / 60)} h ${m % 60} min`;
}

const NAV_ARROWS = { left: '&#8592;', right: '&#8594;', 'sharp left': '&#8601;', 'sharp right': '&#8600;', 'slight left': '&#8598;',
  'slight right': '&#8599;', straight: '&#8593;', uturn: '&#8630;' };

function navArrow(instr) {
  if (instr.maneuverType === 'arrive') return '&#9873;';
  if (['roundabout', 'rotary'].includes(instr.maneuverType)) return '&#8635;';
  return NAV_ARROWS[instr.maneuverModifier] || '&#8593;';
}

function navPlaceRow(place, actions) {
  const ref = navRef(place);
  const btns = actions.map(a => {
    if (a === 'go') return `<button class="btn btn-sm btn-primary" onclick="navGo(${ref})">Go</button>`;
    if (a === 'fav') return `<button class="btn btn-sm" onclick="navAddFavorite(${ref})" title="Save to favorites">&#9734;</button>`;
    if (a === 'unfav') return `<button class="btn btn-sm" onclick="navRemoveFavorite(${ref})" title="Remove from favorites">&#9733;</button>`;
    if (a === 'more') return `<button class="btn btn-sm" onclick="navPlaceMenu(${ref})" title="More">&#8943;</button>`;
    return '';
  }).join('');
  return `<div class="nav-place">
    <div class="nav-place-info" onclick="navShowOnMap(${ref})">
      <div class="nav-place-name">${escHtml(place.name)}</div>
      ${place.address ? `<div class="nav-place-addr">${escHtml(place.address)}</div>` : ''}
    </div>
    <div class="nav-place-actions">${btns}</div>
  </div>`;
}

function renderNav() {
  const s = navState;
  if (!s) return;
  navRefs = [];

  // what keeps a route from showing up
  const notices = [];
  if (!s.enabled) {
    notices.push(`<div class="nav-notice warn">Navigation is off, openpilot won't route to a destination.
      <button class="btn btn-sm btn-primary" onclick="navEnable()">Turn on</button></div>`);
  }
  if (s.onroad && !s.position) {
    notices.push('<div class="nav-notice warn">No position: neither the device nor the car has a GPS fix yet.</div>');
  }
  document.getElementById('nav-notice').innerHTML = notices.join('');

  // the current trip
  const cur = document.querySelector('#nav-current .card-body');
  if (s.destination) {
    const d = s.destination;
    const i = s.instruction;
    let trip;
    if (i) {
      const eta = new Date(Date.now() + i.timeRemaining * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      trip = `<div class="nav-maneuver">
          <div class="nav-maneuver-arrow">${navArrow(i)}</div>
          <div><div class="nav-maneuver-dist">${navFmtDistance(i.maneuverDistance)}</div>
            <div class="nav-maneuver-text">${escHtml(i.maneuverPrimaryText || '')}${i.maneuverSecondaryText ? `<span> ${escHtml(i.maneuverSecondaryText)}</span>` : ''}</div></div>
        </div>
        <div class="nav-trip-stats"><span><b>${eta}</b> arrival</span><span>${navFmtDuration(i.timeRemaining)}</span><span>${navFmtDistance(i.distanceRemaining)}</span></div>`;
    } else if (!s.onroad) {
      trip = '<div class="nav-trip-hint">The route is calculated once the car is on.</div>';
    } else if (!s.enabled) {
      trip = '<div class="nav-trip-hint">Turn navigation on to get a route.</div>';
    } else {
      trip = '<div class="nav-trip-hint">Calculating route…</div>';
    }
    cur.innerHTML = `<div class="nav-dest-label">Navigating to</div>
      <div class="nav-dest-name">${escHtml(d.name)}</div>
      ${d.address ? `<div class="nav-place-addr">${escHtml(d.address)}</div>` : ''}
      ${trip}
      <div class="nav-current-actions"><button class="btn btn-sm btn-danger" onclick="navClearDestination()">End navigation</button></div>`;
  } else {
    cur.innerHTML = `<div class="nav-dest-label">No destination</div>
      <div class="nav-trip-hint">Search for a place, pick a saved one, or tap the map.</div>`;
  }
  if (s.position) {
    cur.insertAdjacentHTML('beforeend', `<div class="nav-position">Position from the ${s.position.source === 'car' ? "car's GPS" : "device's GPS"}</div>`);
  }

  // home and work
  const p = s.places;
  const quick = (slot, label, icon) => {
    const place = p[slot];
    if (!place) return `<div class="nav-quick-item empty"><span class="nav-quick-icon">${icon}</span><div><b>${label}</b><div class="nav-place-addr">Set from a search result</div></div></div>`;
    const ref = navRef(place);
    return `<div class="nav-quick-item" onclick="navGo(${ref})" title="Navigate to ${escHtml(place.name)}">
      <span class="nav-quick-icon">${icon}</span><div><b>${label}</b><div class="nav-place-addr">${escHtml(place.name)}</div></div>
      <button class="btn btn-sm nav-quick-clear" onclick="event.stopPropagation();navClearSlot('${slot}')" title="Forget ${label}">&#10005;</button></div>`;
  };
  document.getElementById('nav-quick').innerHTML = quick('home', 'Home', '&#8962;') + quick('work', 'Work', '&#128188;');

  document.getElementById('nav-favorites').innerHTML = p.favorites.length
    ? p.favorites.map(f => navPlaceRow(f, ['go', 'unfav', 'more'])).join('')
    : '<p class="nav-empty">Star a place to keep it here.</p>';
  document.getElementById('nav-recents').innerHTML = p.recents.length
    ? p.recents.map(r => navPlaceRow(r, ['go', navIsFavorite(r) ? 'unfav' : 'fav', 'more'])).join('')
    : '<p class="nav-empty">Places you navigate to show up here.</p>';
  document.getElementById('nav-recents-clear').style.display = p.recents.length ? '' : 'none';

  if (navResults.length) renderNavResults();

  const routing = {
    mapbox: ['Mapbox (your token)', 'Routes come from Mapbox with your access token, including live traffic.'],
    comma: ['comma', "Routes come from comma's navigation service (comma prime)."],
    osm: ['OpenStreetMap', "This device has no comma prime, which comma's routing needs, so routes come from the free OpenStreetMap " +
      'routing service (no live traffic). A Mapbox access token (free tier: 100,000 routes a month) adds live traffic.'],
  }[s.routing] || [s.routing, ''];
  document.getElementById('nav-routing-name').textContent = routing[0];
  document.getElementById('nav-routing-desc').textContent = routing[1];
  document.getElementById('nav-token-saved').innerHTML = s.mapbox_token_set
    ? `Saved token: <code>${escHtml(s.mapbox_token_masked)}</code>` : 'No Mapbox token saved.';
  document.getElementById('nav-token-remove').style.display = s.mapbox_token_set ? '' : 'none';

  updateNavMap();
}

function navIsFavorite(place) {
  return (navState?.places.favorites || []).some(f => Math.abs(f.latitude - place.latitude) < 1e-5 && Math.abs(f.longitude - place.longitude) < 1e-5);
}

function renderNavResults() {
  const el = document.getElementById('nav-results');
  if (!navResults.length) { el.innerHTML = ''; return; }
  el.innerHTML = `<div class="nav-list-section"><h3>Results</h3>${navResults.map(r => navPlaceRow(r, ['go', navIsFavorite(r) ? 'unfav' : 'fav', 'more'])).join('')}</div>`;
}

async function navSearch() {
  const q = document.getElementById('nav-search').value.trim();
  if (!q) return;
  const el = document.getElementById('nav-results');
  el.innerHTML = '<p class="nav-empty">Searching…</p>';
  try {
    const res = await api('/api/nav/search?q=' + encodeURIComponent(q), { silent: true });
    navResults = res.results || [];
    if (!navResults.length) { el.innerHTML = '<p class="nav-empty">Nothing found.</p>'; return; }
    renderNav();
    navShowOnMap(navRefs.indexOf(navResults[0]));
  } catch (e) {
    let msg = e.message;
    try { msg = JSON.parse(msg).error || msg; } catch {}
    el.innerHTML = `<p class="nav-empty">${escHtml(msg)}</p>`;
  }
}

function navClearSearch() {
  document.getElementById('nav-search').value = '';
  navResults = [];
  renderNavResults();
  if (navLayers.preview) { navLayers.preview.remove(); navLayers.preview = null; }
}

function navGo(ref) { navGoTo(navRefs[ref]); }

async function navGoTo(place) {
  if (!place) return;
  try {
    await api('/api/nav/destination', { method: 'POST', body: JSON.stringify(place) });
    toast(`Navigating to ${place.name}`, 'success');
    navResults = [];
    document.getElementById('nav-search').value = '';
    renderNavResults();
    if (navLayers.preview) { navLayers.preview.remove(); navLayers.preview = null; }
    navFitted = false;
    if (navMap) navMap.closePopup();
    refreshNav(true);
  } catch {}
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
    refreshNav(true);
  } catch {}
}

function navAddFavorite(ref) { navFavorite(navRefs[ref]); }

async function navFavorite(place) {
  try {
    await api('/api/nav/favorites', { method: 'POST', body: JSON.stringify(place) });
    toast('Saved to favorites', 'success');
    refreshNav(true);
  } catch {}
}

async function navRemoveFavorite(ref) {
  const p = navRefs[ref];
  try {
    await api(`/api/nav/favorites?latitude=${p.latitude}&longitude=${p.longitude}`, { method: 'DELETE' });
    refreshNav(true);
  } catch {}
}

function navPlaceMenu(ref) {
  const p = navHeld = navRefs[ref];
  showModal(escHtml(p.name), `<p class="nav-place-addr">${escHtml(p.address || '')}</p>
    <p class="nav-place-addr">${p.latitude.toFixed(5)}, ${p.longitude.toFixed(5)}</p>`, [
    { label: 'Set as Home', action: "navSetSlot('home')", cls: '' },
    { label: 'Set as Work', action: "navSetSlot('work')", cls: '' },
    { label: 'Cancel', action: '', cls: '' },
  ]);
}

async function navSetSlot(slot) {
  try {
    await api('/api/nav/places/' + slot, { method: 'PUT', body: JSON.stringify(navHeld) });
    toast(`${slot === 'home' ? 'Home' : 'Work'} saved`, 'success');
    refreshNav(true);
  } catch {}
}

async function navClearSlot(slot) {
  try {
    await api('/api/nav/places/' + slot, { method: 'DELETE' });
    refreshNav(true);
  } catch {}
}

async function navClearRecents() {
  try {
    await api('/api/nav/recents', { method: 'DELETE' });
    refreshNav(true);
  } catch {}
}

async function navEnable() {
  try {
    await api('/api/params/NavigationEnabled', { method: 'POST', body: JSON.stringify({ value: '1' }) });
    toast('Navigation turned on', 'success');
    refreshNav(true);
  } catch {}
}

function navTokenResult(ok, msg) {
  const el = document.getElementById('nav-token-result');
  el.className = 'nav-token-result ' + (ok ? 'ok' : 'bad');
  el.textContent = msg;
}

async function navTestToken() {
  const token = document.getElementById('nav-token').value.trim();
  if (!token && !navState?.mapbox_token_set) { navTokenResult(false, 'Enter a token first.'); return; }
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
  try {
    const res = await fetch('/api/nav/token', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                                body: JSON.stringify({ token, force: !!force }) });
    const text = await res.text();
    let r = {}; try { r = JSON.parse(text); } catch { r = { message: text }; }
    if (res.status === 422) {
      navTokenResult(false, r.message);
      showModal('Token test failed', `<p>${escHtml(r.message)}</p><p>Save it anyway? Routing falls back to OpenStreetMap while Mapbox refuses it.</p>`, [
        { label: 'Cancel', action: '', cls: '' },
        { label: 'Save anyway', action: 'navSaveToken(true)', cls: 'btn-danger' },
      ]);
      return;
    }
    if (!res.ok) { navTokenResult(false, r.message || text); return; }
    input.value = '';
    navTokenResult(true, 'Saved. navd uses it from the next drive (or after a restart while driving).');
    refreshNav(true);
  } catch (e) { navTokenResult(false, e.message); }
}

async function navRemoveToken() {
  try {
    await api('/api/nav/token', { method: 'POST', body: JSON.stringify({ token: '' }) });
    navTokenResult(true, 'Token removed, routing with ' + (navState?.routing === 'comma' ? 'comma' : 'OpenStreetMap') + ' from the next drive.');
    refreshNav(true);
  } catch {}
}

/* ---- map ---- */
function loadLeaflet() {
  if (window.L) return Promise.resolve();
  if (navLeafletPromise) return navLeafletPromise;
  navLeafletPromise = new Promise((resolve, reject) => {
    const css = document.createElement('link');
    css.rel = 'stylesheet';
    css.href = LEAFLET_BASE + 'leaflet.min.css';
    document.head.appendChild(css);
    const js = document.createElement('script');
    js.src = LEAFLET_BASE + 'leaflet.min.js';
    js.onload = resolve;
    js.onerror = () => { navLeafletPromise = null; reject(new Error('leaflet')); };
    document.head.appendChild(js);
  });
  return navLeafletPromise;
}

async function initNavMap() {
  if (navMap) { navMap.invalidateSize(); return; }
  const fallback = document.getElementById('nav-map-fallback');
  try {
    await loadLeaflet();
  } catch {
    fallback.textContent = 'The map needs internet on this phone or computer. Search and saved places still work.';
    return;
  }
  fallback.style.display = 'none';
  navMap = L.map('nav-map', { zoomControl: true, attributionControl: true }).setView([46.8, 8.2], 7);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19, attribution: '&copy; OpenStreetMap contributors',
  }).addTo(navMap);
  navMap.on('click', e => navPreview({ name: `${e.latlng.lat.toFixed(5)}, ${e.latlng.lng.toFixed(5)}`, address: 'Dropped pin',
                                       latitude: e.latlng.lat, longitude: e.latlng.lng }));
  updateNavMap();
}

function navPreview(place) {
  if (!navMap) return;
  navHeld = place;
  if (navLayers.preview) navLayers.preview.remove();
  navLayers.preview = L.marker([place.latitude, place.longitude], { opacity: 0.85 }).addTo(navMap)
    .bindPopup(`<b>${escHtml(place.name)}</b><br><span class="nav-place-addr">${escHtml(place.address || '')}</span><br>
      <button class="btn btn-sm btn-primary nav-popup-btn" onclick="navGoTo(navHeld)">Navigate here</button>
      <button class="btn btn-sm nav-popup-btn" onclick="navFavorite(navHeld)">&#9734; Save</button>`).openPopup();
}

function navShowOnMap(ref) {
  const place = navRefs[ref];
  if (!place || !navMap) return;
  navPreview(place);
  navMap.setView([place.latitude, place.longitude], Math.max(navMap.getZoom(), 14));
  document.getElementById('nav-map').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function updateNavMap() {
  if (!navMap || !navState) return;
  const s = navState;

  const route = s.route || [];
  if (route.length > 1) {
    if (!navLayers.route) navLayers.route = L.polyline(route, { color: '#5b9df8', weight: 6, opacity: 0.85 }).addTo(navMap);
    else navLayers.route.setLatLngs(route);
  } else if (navLayers.route) { navLayers.route.remove(); navLayers.route = null; }

  if (s.destination) {
    const ll = [s.destination.latitude, s.destination.longitude];
    if (!navLayers.dest) navLayers.dest = L.marker(ll, { title: 'Destination' }).addTo(navMap);
    else navLayers.dest.setLatLng(ll);
    navLayers.dest.bindTooltip(escHtml(s.destination.name));
  } else if (navLayers.dest) { navLayers.dest.remove(); navLayers.dest = null; }

  if (s.position) {
    const ll = [s.position.latitude, s.position.longitude];
    if (!navLayers.pos) {
      navLayers.pos = L.circleMarker(ll, { radius: 8, color: '#fff', weight: 3, fillColor: '#3ecf8e', fillOpacity: 1 }).addTo(navMap);
    } else navLayers.pos.setLatLng(ll);
    navLayers.pos.bindTooltip(s.position.source === 'car' ? "Car (car's GPS)" : 'Car (device GPS)');
  } else if (navLayers.pos) { navLayers.pos.remove(); navLayers.pos = null; }

  if (!navFitted) {
    const pts = [...route];
    if (s.destination) pts.push([s.destination.latitude, s.destination.longitude]);
    if (s.position) pts.push([s.position.latitude, s.position.longitude]);
    if (pts.length > 1) { navMap.fitBounds(pts, { padding: [30, 30], maxZoom: 16 }); navFitted = true; }
    else if (pts.length === 1) { navMap.setView(pts[0], 14); navFitted = true; }
  }
}
