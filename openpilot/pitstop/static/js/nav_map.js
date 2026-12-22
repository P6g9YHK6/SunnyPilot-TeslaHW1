/* ============ NAV MAP ============ */
// The Navigate page's map: roads drawn from the offline tiles on the comma (/api/map/roads), so it works on the
// comma's own Wi-Fi with no internet. Online map pictures fill in only where no map is downloaded.
const NVM = {
  map: null,
  roads: null,          // the offline roads layer
  online: null,         // the online pictures layer
  coverage: null,       // {"46.50_6.50": version}
  data: new Map(),      // "46.50_6.50|2" -> {roads: [...]} or a pending Promise
  layers: {},
  leaflet: null,
  follow: false,        // keep the car in view, from the show-the-car button until the map is moved by hand
  movedAt: 0,
  pending: 0,           // road requests on the way, for the loading badge
};
const NVM_TILE_DEG = 0.25;
const NVM_LEAFLET = '/vendor/leaflet/';
const NVM_ONLINE_KEY = 'pitstop_nav_online_map';  // outside | always | never
const NVM_VIEW_KEY = 'pitstop_nav_view';
const NVM_MIN_ZOOM = 9;  // further out a view holds too many squares to draw from the offline tiles

// road classes (mapd's HighwayClass numbers)
const NVM_CLASS = { motorway: 1, motorwayLink: 2, trunk: 3, trunkLink: 4, primary: 5, primaryLink: 6, secondary: 7, secondaryLink: 8,
  tertiary: 9, tertiaryLink: 10, unclassified: 11, residential: 12, livingStreet: 13 };

const NVM_PALETTES = {
  dark: { bg: '#0b0f16', label: '#c9d3e1', halo: '#0b0f16', minor: '#27303d', tertiary: '#3a4659', secondary: '#56647b', primary: '#8794aa',
          trunk: '#c79a4a', motorway: '#e39a35', route: '#5b9df8', routeCase: '#0b2a55' },
  light: { bg: '#eef1f5', label: '#2b3442', halo: '#eef1f5', minor: '#d2d8e1', tertiary: '#bcc4d0', secondary: '#9fabbc', primary: '#7c899e',
           trunk: '#d49a2e', motorway: '#e5821c', route: '#2f7be8', routeCase: '#ffffff' },
  hc: { bg: '#000000', label: '#ffffff', halo: '#000000', minor: '#5c5c5c', tertiary: '#9a9a9a', secondary: '#c8c8c8', primary: '#ffffff',
        trunk: '#ffd400', motorway: '#ffb000', route: '#00b7ff', routeCase: '#ffffff' },
};

function nvmPalette() {
  const theme = document.documentElement.dataset.theme || 'dark';
  return NVM_PALETTES[theme] || NVM_PALETTES.dark;
}

function nvmLevel(zoom) { return zoom <= 10 ? 0 : zoom <= 13 ? 1 : 2; }

function nvmTileId(lat, lon) {
  const a = Math.floor(lat / NVM_TILE_DEG) * NVM_TILE_DEG;
  const b = Math.floor(lon / NVM_TILE_DEG) * NVM_TILE_DEG;
  return `${a.toFixed(2)}_${b.toFixed(2)}`;
}

function nvmCovered(lat, lon) {
  return !!(NVM.coverage && NVM.coverage[nvmTileId(lat, lon)]);
}

// every 0.25 degree square a box touches
function nvmSquares(south, west, north, east) {
  const out = [];
  for (let a = Math.floor(south / NVM_TILE_DEG); a * NVM_TILE_DEG < north; a++) {
    for (let b = Math.floor(west / NVM_TILE_DEG); b * NVM_TILE_DEG < east; b++) {
      out.push(`${(a * NVM_TILE_DEG).toFixed(2)}_${(b * NVM_TILE_DEG).toFixed(2)}`);
      if (out.length > 400) return out;
    }
  }
  return out;
}

function nvmDecode(str) {
  const pts = [];
  let i = 0, lat = 0, lon = 0;
  while (i < str.length) {
    for (let k = 0; k < 2; k++) {
      let result = 0, shift = 0, c;
      do { c = str.charCodeAt(i++) - 63; result |= (c & 0x1f) << shift; shift += 5; } while (c >= 0x20);
      const d = (result & 1) ? ~(result >> 1) : (result >> 1);
      if (k === 0) lat += d; else lon += d;
    }
    pts.push([lat / 1e5, lon / 1e5]);
  }
  return pts;
}

async function nvmLoadCoverage() {
  try {
    const r = await fetch('/api/map/coverage');
    if (r.ok) NVM.coverage = (await r.json()).tiles || {};
  } catch { /* the comma is unreachable, the banner says so */ }
  return NVM.coverage;
}

function nvmGetRoads(id, level) {
  const key = `${id}|${level}`;
  const have = NVM.data.get(key);
  if (have) return have instanceof Promise ? have : Promise.resolve(have);
  const version = NVM.coverage?.[id];
  if (!version) return Promise.resolve(null);
  nvmPending(1);
  const p = fetch(`/api/map/roads?tile=${id}&level=${level}&v=${encodeURIComponent(version)}`)
    .then(r => r.ok ? r.json() : null)
    .then(body => {
      if (!body) { NVM.data.delete(key); return null; }
      const roads = body.roads.map(([cls, label, line]) => {
        const pts = nvmDecode(line);
        let s = 90, w = 180, n = -90, e = -180;
        for (const [a, b] of pts) { if (a < s) s = a; if (a > n) n = a; if (b < w) w = b; if (b > e) e = b; }
        return { cls, label, pts, box: [s, w, n, e] };
      });
      const entry = { roads };
      NVM.data.set(key, entry);
      if (NVM.data.size > 60) NVM.data.delete(NVM.data.keys().next().value);  // forget the oldest
      return entry;
    })
    .catch(() => { NVM.data.delete(key); return null; })
    .finally(() => nvmPending(-1));
  NVM.data.set(key, p);
  return p;
}

function nvmPending(delta) {
  NVM.pending = Math.max(0, NVM.pending + delta);
  const badge = document.getElementById('nv-map-loading');
  if (badge) badge.hidden = NVM.pending === 0;
}

// where to look when there is no trip, no car position and no view kept: home, else the downloaded maps
function nvmStartView(places) {
  if (!NVM.map || NVM.fitKey !== undefined || localStorage.getItem(NVM_VIEW_KEY)) return;
  if (places?.home) { NVM.map.setView([places.home.latitude, places.home.longitude], 13); return; }
  const ids = Object.keys(NVM.coverage || {});
  if (!ids.length) return;
  let lat = 0, lon = 0;
  for (const id of ids) { const [a, b] = id.split('_').map(Number); lat += a; lon += b; }
  NVM.map.setView([lat / ids.length + NVM_TILE_DEG / 2, lon / ids.length + NVM_TILE_DEG / 2], 11);
}

function nvmStyle(cls, zoom, pal) {
  const scale = Math.max(0.45, Math.min(2.4, Math.pow(1.35, zoom - 13)));
  const pick = {
    1: [pal.motorway, 3.6], 2: [pal.motorway, 2], 3: [pal.trunk, 3.2], 4: [pal.trunk, 1.8], 5: [pal.primary, 3], 6: [pal.primary, 1.8],
    7: [pal.secondary, 2.5], 8: [pal.secondary, 1.6], 9: [pal.tertiary, 2.1], 10: [pal.tertiary, 1.4],
  }[cls] || [pal.minor, 1.3];
  return { color: pick[0], width: pick[1] * scale };
}

// one 256 px canvas per map tile, drawn from the 0.25 degree squares under it
function nvmMakeRoadLayer() {
  const Layer = L.GridLayer.extend({
    createTile(coords, done) {
      const size = this.getTileSize();
      const ratio = window.devicePixelRatio || 1;
      const canvas = document.createElement('canvas');
      canvas.width = size.x * ratio;
      canvas.height = size.y * ratio;
      const map = this._map;
      const nw = map.unproject([coords.x * size.x, coords.y * size.y], coords.z);
      const se = map.unproject([(coords.x + 1) * size.x, (coords.y + 1) * size.y], coords.z);
      const ids = coords.z < NVM_MIN_ZOOM ? [] : nvmSquares(se.lat, nw.lng, nw.lat, se.lng).filter(id => NVM.coverage?.[id]);
      if (!ids.length) { setTimeout(() => done(null, canvas)); return canvas; }
      const level = nvmLevel(coords.z);
      Promise.all(ids.map(id => nvmGetRoads(id, level))).then(entries => {
        nvmDrawTile(canvas, ratio, coords, size, map, entries.filter(Boolean), [se.lat, nw.lng, nw.lat, se.lng]);
        done(null, canvas);
      });
      return canvas;
    },
  });
  return new Layer({ tileSize: 256, keepBuffer: 3, updateWhenZooming: false, zIndex: 2 });
}

function nvmDrawTile(canvas, ratio, coords, size, map, entries, box) {
  const ctx = canvas.getContext('2d');
  ctx.scale(ratio, ratio);
  const pal = nvmPalette();
  const zoom = coords.z;
  const ox = coords.x * size.x, oy = coords.y * size.y;
  const pad = 0.002;
  const inside = r => !(r.box[2] < box[0] - pad || r.box[0] > box[2] + pad || r.box[3] < box[1] - pad || r.box[1] > box[3] + pad);
  const project = ([a, b]) => { const p = map.project([a, b], zoom); return [p.x - ox, p.y - oy]; };
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  const drawn = [];
  for (const entry of entries) {
    for (const r of entry.roads) {   // small roads come first, so big ones end up on top
      if (!inside(r)) continue;
      const st = nvmStyle(r.cls, zoom, pal);
      const pts = r.pts.map(project);
      ctx.strokeStyle = st.color;
      ctx.lineWidth = st.width;
      ctx.beginPath();
      ctx.moveTo(pts[0][0], pts[0][1]);
      for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
      ctx.stroke();
      if (r.label && (zoom >= 15 && r.cls <= 10 || zoom >= 16)) drawn.push([r, pts]);
    }
  }
  nvmDrawLabels(ctx, drawn, size, pal, zoom);
}

// names along the longest straight bit of a road that fits inside this tile, without overlapping
function nvmDrawLabels(ctx, drawn, size, pal, zoom) {
  const boxes = [];
  ctx.font = `600 ${zoom >= 17 ? 12 : 11}px Inter, system-ui, sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  drawn.sort((a, b) => a[0].cls - b[0].cls);
  for (const [r, pts] of drawn) {
    const text = r.label;
    const w = ctx.measureText(text).width + 12;
    let best = null;
    for (let i = 1; i < pts.length; i++) {
      const [x1, y1] = pts[i - 1], [x2, y2] = pts[i];
      const len = Math.hypot(x2 - x1, y2 - y1);
      if (len < w || (best && len <= best.len)) continue;
      const cx = (x1 + x2) / 2, cy = (y1 + y2) / 2;
      if (cx - w / 2 < 2 || cx + w / 2 > size.x - 2 || cy < 8 || cy > size.y - 8) continue;
      best = { len, cx, cy, angle: Math.atan2(y2 - y1, x2 - x1) };
    }
    if (!best) continue;
    let angle = best.angle;
    if (angle > Math.PI / 2) angle -= Math.PI;
    if (angle < -Math.PI / 2) angle += Math.PI;
    const r2 = w / 2 + 4;
    if (boxes.some(([x, y]) => Math.hypot(x - best.cx, y - best.cy) < r2 + 10)) continue;
    boxes.push([best.cx, best.cy]);
    ctx.save();
    ctx.translate(best.cx, best.cy);
    ctx.rotate(angle);
    ctx.lineWidth = 3;
    ctx.strokeStyle = pal.halo;
    ctx.strokeText(text, 0, 0);
    ctx.fillStyle = pal.label;
    ctx.fillText(text, 0, 0);
    ctx.restore();
  }
}

// online pictures, only for map tiles not fully on the offline maps (or everywhere, by choice)
function nvmMakeOnlineLayer() {
  const Layer = L.TileLayer.extend({
    createTile(coords, done) {
      const mode = localStorage.getItem(NVM_ONLINE_KEY) || 'outside';
      if (mode === 'outside' && NVM.coverage && coords.z >= NVM_MIN_ZOOM) {
        const size = this.getTileSize();
        const nw = this._map.unproject([coords.x * size.x, coords.y * size.y], coords.z);
        const se = this._map.unproject([(coords.x + 1) * size.x, (coords.y + 1) * size.y], coords.z);
        const squares = nvmSquares(se.lat, nw.lng, nw.lat, se.lng);
        if (squares.length && squares.every(id => NVM.coverage[id])) {
          const empty = document.createElement('div');
          setTimeout(() => done(null, empty));
          return empty;
        }
      }
      return L.TileLayer.prototype.createTile.call(this, coords, done);
    },
  });
  return new Layer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19, zIndex: 1, className: 'nv-online-tiles', attribution: '&copy; OpenStreetMap contributors',
  });
}

function nvmLoadLeaflet() {
  if (window.L) return Promise.resolve();
  if (NVM.leaflet) return NVM.leaflet;
  NVM.leaflet = new Promise((resolve, reject) => {
    const css = document.createElement('link');
    css.rel = 'stylesheet';
    css.href = NVM_LEAFLET + 'leaflet.css';
    document.head.appendChild(css);
    const js = document.createElement('script');
    js.src = NVM_LEAFLET + 'leaflet.js';
    js.onload = resolve;
    js.onerror = () => { NVM.leaflet = null; reject(new Error('leaflet')); };
    document.head.appendChild(js);
  });
  return NVM.leaflet;
}

async function nvmInit(onPick) {
  if (NVM.map) { NVM.map.invalidateSize(); return NVM.map; }
  const msg = document.getElementById('nv-map-msg');
  try {
    await nvmLoadLeaflet();
  } catch {
    msg.hidden = false;
    msg.textContent = 'The map could not load. Search and saved places still work.';
    return null;
  }
  await nvmLoadCoverage();
  let view = null;
  try { view = JSON.parse(localStorage.getItem(NVM_VIEW_KEY)); } catch { /* none kept */ }
  const map = L.map('nav-map', { zoomControl: false, attributionControl: true, worldCopyJump: true })
    .setView(view ? [view.lat, view.lon] : [46.8, 8.2], view ? view.zoom : 8);
  map.on('moveend', debounce(() => {
    const c = map.getCenter();
    localStorage.setItem(NVM_VIEW_KEY, JSON.stringify({ lat: c.lat, lon: c.lng, zoom: map.getZoom() }));
  }, 500));
  NVM.map = map;
  L.control.zoom({ position: 'topright' }).addTo(map);
  map.attributionControl.setPrefix('');
  NVM.roads = nvmMakeRoadLayer().addTo(map);
  nvmApplyOnlineMode();
  map.on('click', e => onPick && onPick({
    name: `${e.latlng.lat.toFixed(5)}, ${e.latlng.lng.toFixed(5)}`, address: 'Dropped pin', latitude: e.latlng.lat, longitude: e.latlng.lng,
  }));
  map.on('dragstart', () => { NVM.follow = false; NVM.movedAt = Date.now(); });
  // the roads take the page's theme
  new MutationObserver(() => { nvmRestyle(); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  nvmRestyle();
  setInterval(async () => { const before = JSON.stringify(NVM.coverage); await nvmLoadCoverage();
    if (JSON.stringify(NVM.coverage) !== before) { NVM.data.clear(); NVM.roads.redraw(); NVM.online?.redraw(); } }, 300000);
  return map;
}

function nvmApplyOnlineMode() {
  if (!NVM.map) return;
  const mode = localStorage.getItem(NVM_ONLINE_KEY) || 'outside';
  if (mode === 'never') { NVM.online?.remove(); NVM.online = null; }
  else { if (!NVM.online) NVM.online = nvmMakeOnlineLayer().addTo(NVM.map); else NVM.online.redraw(); }
  NVM.roads?.setOpacity(mode === 'always' ? 0 : 1);
}

function nvmRestyle() {
  if (!NVM.map) return;
  NVM.map.getContainer().style.background = nvmPalette().bg;
  NVM.roads?.redraw();
  const pal = nvmPalette();
  NVM.layers.routeCase?.setStyle({ color: pal.routeCase });
  NVM.layers.route?.setStyle({ color: pal.route });
}

function nvmCarIcon(bearing) {
  return L.divIcon({ className: 'nv-car-icon', iconSize: [34, 34], iconAnchor: [17, 17],
    html: `<div class="nv-car" style="transform: rotate(${Math.round(bearing || 0)}deg)"><span></span></div>` });
}

function nvmPinIcon(kind) {
  return L.divIcon({ className: 'nv-pin-icon', iconSize: [30, 40], iconAnchor: [15, 38], html: `<div class="nv-pin nv-pin-${kind}"></div>` });
}

// route, car, destination and the place being looked at; fits the view once per new trip
function nvmUpdate(state, preview, fitKey) {
  const map = NVM.map;
  if (!map || !state) return;
  const pal = nvmPalette();
  const L_ = NVM.layers;
  const route = state.route || [];
  if (route.length > 1) {
    if (!L_.route) {
      L_.routeCase = L.polyline(route, { color: pal.routeCase, weight: 11, opacity: 0.9, interactive: false }).addTo(map);
      L_.route = L.polyline(route, { color: pal.route, weight: 6, opacity: 1, interactive: false }).addTo(map);
    } else { L_.routeCase.setLatLngs(route); L_.route.setLatLngs(route); }
  } else if (L_.route) { L_.route.remove(); L_.routeCase.remove(); L_.route = L_.routeCase = null; }

  const dest = state.destination;
  if (dest) {
    const ll = [dest.latitude, dest.longitude];
    if (!L_.dest) L_.dest = L.marker(ll, { icon: nvmPinIcon('dest'), interactive: false, zIndexOffset: 500 }).addTo(map);
    else L_.dest.setLatLng(ll);
  } else if (L_.dest) { L_.dest.remove(); L_.dest = null; }

  if (preview) {
    const ll = [preview.latitude, preview.longitude];
    if (!L_.preview) L_.preview = L.marker(ll, { icon: nvmPinIcon('preview'), interactive: false, zIndexOffset: 600 }).addTo(map);
    else L_.preview.setLatLng(ll);
  } else if (L_.preview) { L_.preview.remove(); L_.preview = null; }

  const pos = state.position;
  if (pos) {
    const ll = [pos.latitude, pos.longitude];
    if (!L_.car) L_.car = L.marker(ll, { icon: nvmCarIcon(pos.bearing), interactive: false, zIndexOffset: 1000 }).addTo(map);
    else { L_.car.setLatLng(ll); L_.car.setIcon(nvmCarIcon(pos.bearing)); }
  } else if (L_.car) { L_.car.remove(); L_.car = null; }

  if (fitKey !== NVM.fitKey) {
    const pts = [...route];
    if (dest) pts.push([dest.latitude, dest.longitude]);
    if (pos) pts.push([pos.latitude, pos.longitude]);
    if (pts.length > 1) { map.fitBounds(pts, nvmFitOptions()); NVM.fitKey = fitKey; }
    else if (pts.length === 1) { map.setView(pts[0], 15); NVM.fitKey = fitKey; }
  } else if (NVM.follow && pos) {
    map.panTo(nvmVisibleCenter(pos, map.getZoom()), { animate: true, duration: 0.6 });
  }
}

// the panel is a bottom sheet on phones held upright, a side panel otherwise (same query as style.css)
const NVM_SHEET_QUERY = '(max-width: 599px), (max-width: 899px) and (orientation: portrait)';
function nvmSide() { return !window.matchMedia(NVM_SHEET_QUERY).matches; }

// keep things clear of the panel that covers part of the map
function nvmFitOptions() {
  const panel = document.getElementById('nv-panel');
  const side = nvmSide();
  const pad = 40;
  if (!panel) return { padding: [pad, pad], maxZoom: 16 };
  if (side) return { paddingTopLeft: [panel.offsetWidth + pad, pad], paddingBottomRight: [pad, pad], maxZoom: 16 };
  return { paddingTopLeft: [pad, 70], paddingBottomRight: [pad, panel.offsetHeight + pad], maxZoom: 16 };
}

// the map center that puts a place in the middle of the part of the map the panel leaves visible
function nvmVisibleCenter(place, zoom) {
  const target = NVM.map.project([place.latitude, place.longitude], zoom);
  const panel = document.getElementById('nv-panel');
  if (panel && nvmSide()) target.x -= (panel.offsetWidth + 12) / 2;
  else if (panel) target.y += panel.offsetHeight / 2;
  return NVM.map.unproject(target, zoom);
}

function nvmShow(place, zoom) {
  if (!NVM.map || !place) return;
  NVM.follow = false;
  const z = zoom || Math.max(NVM.map.getZoom(), 15);
  NVM.map.setView(nvmVisibleCenter(place, z), z);
}
