/* ============ THEME ENGINE ============
 * Runs a client theme: PitStop serves the theme's page (or stock.html) with this script and window.PS_THEME.
 *
 * - Data: one snapshot (PS.snap) built from the live endpoints, rebuilt on every change. See psSnapshot.
 * - Events: events.js turns snapshot changes into drive events; PS.on('event', fn).
 * - Persona state: the theme's states rules (expr.js), highest priority first; PS.on('state', fn).
 * - Voice: voice.js plays the theme's clips for events; PS.on('line-start' | 'line-end', fn).
 * - Page: text bindings data-ps="path", classes data-ps-class="rule:class; rule:class", widgets data-ps-widget=
 *   media | map | subtitle | log | places | search | simulate | voice | park | readiness | alert.
 *   <body> carries data-ps-state, data-ps-talking, data-ps-onroad, data-ps-engaged for CSS.
 * Themes add their own scripts after this one and use window.PS. */
const PS = {
  theme: window.PS_THEME || {},
  data: null,           // /api/themes/<id>: manifest, media, triggers, subtitles
  raw: { live: null, nav: null, body: null, overview: null, telemetry: null },
  snap: null,
  prevSnap: null,
  state: null,
  talking: null,
  log: [],
  handlers: {},
  custom: [],
  mem: {},
  simulating: false,
  voice: null,
  media: [],
  widgets: {},
  on(name, fn) { (this.handlers[name] = this.handlers[name] || []).push(fn); },
  emit(name, detail) {
    for (const fn of this.handlers[name] || []) { try { fn(detail, this); } catch (e) { console.error(`[theme] ${name} handler`, e); } }
  },
  // themes add events: fn(prev, cur, mem) returns true, a status text, or nothing
  defineEvent(id, fn, priority) { this.custom.push({ id, fn, priority: priority ?? 2 }); },
  trigger(id, text, opts) { return this._fire({ id, text: text || '', priority: PSEvents.PRIORITY[id] ?? 2 }, Object.assign({ force: true }, opts)); },
  fmt: {},
};

const PS_LOG_MAX = 50;
const PS_ALERT_SEVERITY = { normal: 1, userPrompt: 2, critical: 3 };

/* ---------- snapshot ---------- */
function psSnapshot(raw, now) {
  const live = raw.live || {};
  const s = live.sample || {};
  const bits = live.flags | 0;
  const FLAGS = ['engaged', 'lat', 'long', 'mads', 'gas', 'brake', 'override', 'blinkerL', 'blinkerR', 'bsmL', 'bsmR', 'standstill', 'follow'];
  const f = Object.fromEntries(FLAGS.map((n, i) => [n, !!(bits & (1 << i))]));
  const nav = raw.nav || {};
  const ins = nav.instruction || null;
  const body = raw.body && raw.body.body || {};
  const status = (typeof APP !== 'undefined' && APP.status) || {};
  const alert = live.alert ? {
    text1: live.alert.text1 || '', text2: live.alert.text2 || '', status: live.alert.status || '',
    text: [live.alert.text1, live.alert.text2].filter(Boolean).join(': '), severity: PS_ALERT_SEVERITY[live.alert.status] || 1,
  } : null;
  const readiness = raw.overview && raw.overview.readiness;
  const failing = [];
  for (const g of (readiness && readiness.groups) || []) for (const c of g.checks || []) if (c.status === 'bad' || c.status === 'warn') failing.push({ label: c.label, status: c.status });
  const route = nav.route || [];
  const dev = (raw.telemetry && raw.telemetry.device) || {};
  const temp = dev.temp_c ?? null;
  const metric = live.isMetric ?? nav.metric ?? (typeof APP !== 'undefined' ? APP.metric : true);
  const lead = live.lead || { present: false };
  const speed = typeof s.v === 'number' ? s.v : 0;
  return {
    now, online: typeof conn === 'undefined' ? true : !!conn.online, metric,
    onroad: !!live.onroad, engaged: f.engaged || live.state === 'enabled' || live.state === 'overriding',
    override: f.override || live.state === 'overriding', state: live.state || '', gear: live.gear || '',
    cruise: !!live.cruiseEnabled, speed, setSpeed: live.cruiseEnabled && s.vSet ? s.vSet : null, accel: s.a ?? null,
    limit: (live.speedLimit || {}).final ?? null, limitSource: (live.speedLimit || {}).source || '',
    alert, mads: f.mads, madsState: live.madsState || '', follow: f.follow, followState: (live.follow || {}).state || '',
    gas: f.gas, brake: f.brake, standstill: f.standstill,
    blinkerL: f.blinkerL, blinkerR: f.blinkerR, bsmL: f.bsmL, bsmR: f.bsmR,
    lead: { present: !!lead.present, dRel: lead.dRel ?? null, vRel: lead.vRel ?? null, gap: lead.present && speed > 1 ? lead.dRel / speed : null },
    park: live.park || null,
    nav: {
      enabled: !!nav.enabled, destination: nav.destination || null, position: nav.position || null, places: nav.places || null,
      active: !!nav.destination, routeKey: route.length ? `${route.length}:${route[0]}:${route[route.length - 1]}` : '',
      instruction: ins ? {
        distance: ins.maneuverDistance ?? null, text: ins.maneuverPrimaryText || '', sub: ins.maneuverSecondaryText || '',
        type: ins.maneuverType || '', modifier: ins.maneuverModifier || '', distanceLeft: ins.distanceRemaining ?? null,
        timeLeft: ins.timeRemaining ?? null,
      } : null,
      speedLimit: nav.speed_limit ?? null,
    },
    body: { cabinTemp: (body.climate || {}).cabin ?? null, outsideTemp: (body.climate || {}).outside ?? null,
            rideHeight: (body.rideHeight || {}).screen ?? null, seen: !!(raw.body && raw.body.body && raw.body.body.seen) },
    device: { temp, thermal: dev.thermal_status || '', hot: ['red', 'danger', 'overheated', 'critical'].includes(dev.thermal_status),
              offroad: status.is_offroad !== false },
    readiness: { ok: failing.every(c => c.status !== 'bad'), failing },
    state_name: PS.state, talking: !!PS.talking,
  };
}

/* ---------- formatted values for data-ps ---------- */
function psSpeed(ms, metric) { return ms === null || ms === undefined ? '–' : String(Math.round(ms * (metric ? 3.6 : 2.2369363))); }
function psClock(secondsFromNow) {
  if (secondsFromNow === null || secondsFromNow === undefined) return '–';
  const d = new Date(Date.now() + secondsFromNow * 1000);
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}
function psDuration(s) {
  if (s === null || s === undefined) return '–';
  const m = Math.round(s / 60);
  return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`;
}
Object.assign(PS.fmt, {
  speed: s => psSpeed(s.speed, s.metric),
  setSpeed: s => s.setSpeed ? psSpeed(s.setSpeed, s.metric) : '–',
  limit: s => s.limit ? psSpeed(s.limit, s.metric) : '–',
  unit: s => s.metric ? 'km/h' : 'mph',
  gear: s => ({ drive: 'D', reverse: 'R', park: 'P', neutral: 'N' })[s.gear] || (s.gear ? s.gear[0].toUpperCase() : '–'),
  engagedText: s => !s.onroad ? 'Off' : s.override ? 'Override' : s.engaged ? 'Engaged' : s.cruise ? 'Cruise' : 'Ready',
  madsText: s => s.mads ? 'on' : 'off',
  lead: s => s.lead.present && s.lead.dRel !== null ? PSEvents.distText(s.lead.dRel, s.metric) : '–',
  leadRel: s => !s.lead.present ? 'no car ahead' : s.lead.vRel === null ? '' :
    Math.abs(s.lead.vRel) < 0.5 ? 'steady' : `${s.lead.vRel < 0 ? 'closing' : 'pulling away'} ${psSpeed(Math.abs(s.lead.vRel), s.metric)} ${s.metric ? 'km/h' : 'mph'}`,
  followText: s => s.follow ? 'following the limit' : (s.followState || '–'),
  'nav.turnDistance': s => s.nav.instruction && s.nav.instruction.distance !== null ? PSEvents.distText(s.nav.instruction.distance, s.metric) : '–',
  'nav.turnText': s => s.nav.instruction ? s.nav.instruction.text : (s.nav.active ? 'Route ready' : 'No route'),
  'nav.turnSub': s => s.nav.instruction ? s.nav.instruction.sub : '',
  'nav.arrival': s => s.nav.instruction ? psClock(s.nav.instruction.timeLeft) : '–',
  'nav.timeLeft': s => s.nav.instruction ? psDuration(s.nav.instruction.timeLeft) : '–',
  'nav.distanceLeft': s => s.nav.instruction ? PSEvents.distText(s.nav.instruction.distanceLeft, s.metric) : '–',
  'nav.destName': s => s.nav.destination ? s.nav.destination.name || 'Pinned place' : 'None',
  'body.cabin': s => s.body.cabinTemp === null ? '–' : `${Math.round(s.body.cabinTemp)} °C`,
  'body.outside': s => s.body.outsideTemp === null ? '–' : `${Math.round(s.body.outsideTemp)} °C`,
  'device.temp': s => s.device.temp === null ? '–' : `${Math.round(s.device.temp)} °C`,
  readinessText: s => s.readiness.failing.length ? s.readiness.failing.map(c => c.label).slice(0, 2).join(', ') : 'All systems nominal',
  stateName: () => PS.state || '',
  line: () => PS.talking ? PS.talking.text : (PS.log[0] ? PS.log[0].text : ''),
  trigger: () => PS.talking ? PS.talking.trigger : '',
});

function psValue(path, s) {
  if (PS.fmt[path]) return PS.fmt[path](s);
  const v = PSExpr.lookup(s, path.split('.'));
  if (v === null || v === undefined) return '–';
  if (typeof v === 'boolean') return v ? 'yes' : 'no';
  if (typeof v === 'number') return Number.isInteger(v) ? String(v) : v.toFixed(1);
  return typeof v === 'object' ? '' : String(v);
}

/* ---------- the loop ---------- */
function psUpdate() {
  const now = performance.now() / 1000;
  const cur = psSnapshot(PS.raw, now);
  const prev = PS.snap;
  PS.prevSnap = prev;
  PS.snap = cur;
  const events = PSEvents.detect(prev, cur, PS.mem);
  if (prev) {
    for (const c of PS.custom) {
      let r;
      try { r = c.fn(prev, cur, PS.mem); } catch (e) { console.error('[theme] event', c.id, e); }
      if (r) events.push({ id: c.id, text: typeof r === 'string' ? r : '', priority: c.priority });
    }
  }
  psPickState();
  for (const e of events.sort((a, b) => b.priority - a.priority)) PS._fire(e);
  psRender();
  PS.emit('update', cur);
}

PS._fire = function (e, opts) {
  PS.emit('event', e);
  if (!PS.voice) return false;
  return PS.voice.handle(e, opts || {});
};

function psPickState() {
  const states = PS.states || [];
  const s = Object.assign({}, PS.snap, { talking: !!PS.talking });
  let pick = null;
  for (const st of states) if (st.test(s)) { pick = st.id; break; }
  pick = pick || (PS.data && PS.data.manifest.default_state) || 'idle';
  if (pick !== PS.state) {
    const from = PS.state;
    PS.state = pick;
    document.body.dataset.psState = pick;
    PS.emit('state', { from, to: pick });
    psShowMedia();
  }
}

function psShowMedia() {
  for (const m of PS.media) {
    const talkKey = PS.talking && (PS.talking.media || 'talk');
    if (talkKey && (m.has(`${talkKey}_${PS.state}`) && m.show(`${talkKey}_${PS.state}`) || m.has(talkKey) && m.show(talkKey))) continue;
    if (!m.show(PS.state)) m.show('idle');
  }
}

/* ---------- page bindings ---------- */
function psBind() {
  PS.binds = [...document.querySelectorAll('[data-ps]')].map(el => ({ el, path: el.dataset.ps, last: null }));
  PS.classBinds = [...document.querySelectorAll('[data-ps-class]')].map(el => ({
    el, rules: el.dataset.psClass.split(';').map(x => x.trim()).filter(Boolean).map(x => {
      const i = x.lastIndexOf(':');
      return { test: PSExpr.compile(x.slice(0, i)), cls: x.slice(i + 1).trim() };
    }),
  }));
}

function psRender() {
  const s = PS.snap;
  if (!s) return;
  const b = document.body.dataset;
  b.psOnroad = s.onroad ? '1' : '0';
  b.psEngaged = s.engaged ? '1' : '0';
  b.psTalking = PS.talking ? '1' : '0';
  b.psAlert = s.alert ? String(s.alert.severity) : '0';
  for (const x of PS.binds || []) {
    const v = psValue(x.path, s);
    if (v !== x.last) { x.el.textContent = v; x.last = v; }
  }
  const sx = Object.assign({}, s, { state_name: PS.state, talking: !!PS.talking });
  for (const x of PS.classBinds || []) for (const r of x.rules) x.el.classList.toggle(r.cls, r.test(sx));
  for (const w of Object.values(PS.widgets)) if (w.render) w.render(s);
}

/* ---------- widgets ---------- */
const PS_WIDGETS = {
  media(el) {
    const m = new PSMedia(el, PS.data.media);
    m.onStateEnd = () => psShowMedia();
    PS.media.push(m);
    // the voice level as --ps-level (0 to 1), for a theme's CSS to move the face with the voice
    const tick = () => {
      el.style.setProperty('--ps-level', PS.voice && PS.talking ? PS.voice.level().toFixed(3) : '0');
      requestAnimationFrame(tick);
    };
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) requestAnimationFrame(tick);
    return {};
  },
  subtitle(el) {
    el.setAttribute('aria-live', 'polite');
    let typing = null;
    PS.on('line-start', line => {
      clearInterval(typing);
      const text = line.text || '';
      el.dataset.trigger = line.trigger;
      if (matchMedia('(prefers-reduced-motion: reduce)').matches || el.dataset.type === 'off') { el.textContent = text; return; }
      let i = 0;
      el.textContent = '';
      typing = setInterval(() => { i += 2; el.textContent = text.slice(0, i); if (i >= text.length) clearInterval(typing); }, 30);
    });
    return {};
  },
  log(el) {
    const max = parseInt(el.dataset.max || '5', 10);
    return {
      render() {
        const html = PS.log.slice(0, max).map(l => `<li><time>${escHtml(l.time)}</time> <span>${escHtml(l.text || l.trigger)}</span></li>`).join('');
        if (html !== this.last) { el.innerHTML = `<ul class="ps-log">${html}</ul>`; this.last = html; }
      },
    };
  },
  alert(el) {
    return {
      render(s) {
        el.hidden = !s.alert;
        if (s.alert) { el.textContent = s.alert.text; el.dataset.status = s.alert.status; }
      },
    };
  },
  park(el) {
    const cls = cm => cm >= 511 ? 'off' : cm >= 500 ? 'clear' : cm < 40 ? 'near' : cm < 100 ? 'close' : 'clear';
    return {
      render(s) {
        el.hidden = !s.park;
        if (!s.park) return;
        const row = (vals, label) => `<div class="ps-park-row" aria-label="${label}">${(vals || []).map(cm => `<i class="${cls(cm)}" title="${cm >= 500 ? '' : cm + ' cm'}"></i>`).join('')}</div>`;
        const html = row(s.park.front, 'Front sensors') + row(s.park.rear, 'Rear sensors');
        if (html !== this.last) { el.innerHTML = html; this.last = html; }
      },
    };
  },
  readiness(el) {
    return {
      render(s) {
        el.classList.toggle('bad', !s.readiness.ok);
        el.classList.toggle('warn', s.readiness.ok && s.readiness.failing.length > 0);
        el.textContent = PS.fmt.readinessText(s);
      },
    };
  },
  voice(el) {
    el.innerHTML = `<button type="button" class="ps-btn ps-voice-btn"></button>
      <label class="ps-vol"><span class="sr-only">Volume</span><input type="range" min="0" max="1" step="0.05"></label>`;
    const btn = el.querySelector('button'), vol = el.querySelector('input');
    vol.value = PS.voice.volume;
    const paint = () => {
      btn.textContent = !PS.voice.unlocked ? (el.dataset.wake || 'Tap to start voice') : PS.voice.muted ? 'Voice off' : 'Voice on';
      btn.setAttribute('aria-pressed', PS.voice.unlocked && !PS.voice.muted ? 'true' : 'false');
    };
    btn.onclick = () => { if (!PS.voice.unlocked) PS.voice.unlock(); else PS.voice.setMuted(!PS.voice.muted); paint(); };
    vol.oninput = () => PS.voice.setVolume(parseFloat(vol.value));
    PS.on('voice-unlocked', paint);
    paint();
    return {};
  },
  places(el) {
    const go = async place => {
      try {
        await api('/api/nav/destination', { method: 'POST', body: JSON.stringify(place), headers: { 'Content-Type': 'application/json' } });
        toast(`Destination: ${place.name || 'set'}`, 'ok');
      } catch (e) { toast(e.message || 'Could not set the destination', 'error'); }
    };
    const cancel = async () => {
      try { await api('/api/nav/destination', { method: 'DELETE' }); } catch (e) { toast(e.message || 'Could not cancel', 'error'); }
    };
    let shown = [];
    el.addEventListener('click', e => {
      const b = e.target.closest('button[data-i]');
      if (b) go(shown[+b.dataset.i]);
      else if (e.target.closest('button[data-cancel]')) cancel();
    });
    return {
      render: s => {
        const p = s.nav.places || {};
        const list = [p.home && { ...p.home, label: 'Home' }, p.work && { ...p.work, label: 'Work' },
          ...(p.favorites || []).slice(0, 4), ...(p.recents || []).slice(0, el.dataset.recents ? +el.dataset.recents : 2)].filter(Boolean);
        shown = list;
        const key = JSON.stringify([list.map(x => x.name), !!s.nav.destination]);
        if (key === el.dataset.key) return;
        el.dataset.key = key;
        el.innerHTML = list.map((x, i) => `<button type="button" class="ps-btn" data-i="${i}">${escHtml(x.label || x.name || 'Place')}</button>`).join('') +
          (s.nav.destination ? '<button type="button" class="ps-btn ps-btn-bad" data-cancel="1">Cancel route</button>' : '');
      },
    };
  },
  search(el) {
    el.innerHTML = `<form class="ps-search" role="search"><label><span class="sr-only">Search a place</span>
      <input type="search" placeholder="${escHtml(el.dataset.placeholder || 'Search a place')}" autocomplete="off"></label></form>
      <ul class="ps-results" hidden></ul>`;
    const input = el.querySelector('input'), list = el.querySelector('ul');
    let results = [];
    const run = debounce(async () => {
      const q = input.value.trim();
      if (q.length < 2) { list.hidden = true; return; }
      try {
        const d = await api(`/api/nav/search?q=${encodeURIComponent(q)}`);
        results = (d && d.results) || [];
        list.innerHTML = results.slice(0, 8).map((r, i) => `<li><button type="button" class="ps-btn" data-r="${i}">${escHtml(r.name)}<small>${escHtml(r.address || '')}</small></button></li>`).join('') ||
          '<li class="ps-dim">Nothing found</li>';
        list.hidden = false;
      } catch { list.hidden = true; }
    }, 350);
    input.addEventListener('input', run);
    el.querySelector('form').addEventListener('submit', e => { e.preventDefault(); run(); });
    list.addEventListener('click', async e => {
      const b = e.target.closest('button[data-r]');
      if (!b) return;
      const r = results[+b.dataset.r];
      list.hidden = true;
      input.value = '';
      try {
        await api('/api/nav/destination', { method: 'POST', body: JSON.stringify(r), headers: { 'Content-Type': 'application/json' } });
      } catch (err) { toast(err.message || 'Could not set the destination', 'error'); }
    });
    return {};
  },
  map(el) {
    el.classList.add('ps-map');
    el.innerHTML = '<div id="nav-map"></div><p id="nv-map-msg" class="ps-dim" hidden></p>';
    window.NV = window.NV || { state: null };
    let ready = false, fitKey = null;
    nvmInit(null).then(map => { ready = !!map; if (map) NVM.follow = true; });
    return {
      render(s) {
        if (!ready || !PS.raw.nav) return;
        NV.state = PS.raw.nav;
        const key = s.nav.destination ? `${s.nav.destination.latitude},${s.nav.destination.longitude}` : 'none';
        nvmUpdate(PS.raw.nav, null, key !== fitKey ? key : NVM.fitKey);
        fitKey = key;
      },
    };
  },
  simulate(el) {
    el.innerHTML = '<button type="button" class="ps-btn">Simulate a drive</button>';
    el.querySelector('button').onclick = () => (PS.simulating ? psSimulateStop() : psSimulate());
    return { render() { el.querySelector('button').textContent = PS.simulating ? 'Stop simulating' : 'Simulate a drive'; } };
  },
};

/* ---------- simulate: a short drive with no car, to try a theme while parked ---------- */
function psSimulateFrames() {
  const dest = { name: 'Test destination', latitude: 46.52, longitude: 6.63, source: 'pitstop' };
  const base = { onroad: true, isMetric: true, gear: 'drive', state: 'disabled', cruiseEnabled: false, madsState: 'disabled',
                 sample: { v: 8, vSet: 0 }, flags: 0, lead: { present: false }, speedLimit: { final: 13.89, source: 'map' }, follow: { state: 'idle' } };
  const bit = names => names.reduce((b, n) => b | (1 << ['engaged', 'lat', 'long', 'mads', 'gas', 'brake', 'override', 'blinkerL', 'blinkerR', 'bsmL', 'bsmR', 'standstill', 'follow'].indexOf(n)), 0);
  const ins = (d, text, left) => ({ maneuverDistance: d, maneuverPrimaryText: text, maneuverType: 'turn', maneuverModifier: 'right', distanceRemaining: left, timeRemaining: left / 12 });
  const nav = (i, extra) => Object.assign({ enabled: true, destination: dest, instruction: i, route: [[46.5, 6.6], [46.52, 6.63]], metric: true }, extra || {});
  const engaged = { state: 'enabled', cruiseEnabled: true, flags: bit(['engaged', 'lat', 'long', 'mads']), madsState: 'enabled' };
  return [
    { live: { onroad: false, isMetric: true }, nav: { enabled: true, metric: true } },
    { live: Object.assign({}, base, { gear: 'park', sample: { v: 0 } }), nav: { enabled: true, metric: true } },
    { live: base, nav: nav(null) },
    { live: Object.assign({}, base, engaged, { sample: { v: 13, vSet: 13.89 } }), nav: nav(ins(900, 'Right onto Main Street', 4200)) },
    { live: Object.assign({}, base, engaged, { sample: { v: 13.5, vSet: 13.89 } }), nav: nav(ins(280, 'Right onto Main Street', 3600)) },
    { live: Object.assign({}, base, engaged, { sample: { v: 9, vSet: 13.89 } }), nav: nav(ins(40, 'Right onto Main Street', 3400)) },
    { live: Object.assign({}, base, engaged, { sample: { v: 22, vSet: 22.22 }, speedLimit: { final: 22.22, source: 'map' } }), nav: nav(ins(2500, 'Keep left', 3000)) },
    { live: Object.assign({}, base, engaged, { sample: { v: 22, vSet: 22.22 }, speedLimit: { final: 22.22 }, lead: { present: true, dRel: 20, vRel: -4 } }), nav: nav(ins(2300, 'Keep left', 2800)) },
    { live: Object.assign({}, base, engaged, { sample: { v: 21, vSet: 22.22 }, speedLimit: { final: 22.22 }, alert: { text1: 'Take control immediately', text2: 'Test alert', status: 'critical' } }), nav: nav(ins(2100, 'Keep left', 2600)) },
    { live: Object.assign({}, base, engaged, { sample: { v: 8, vSet: 13.89 } }), nav: nav(ins(200, 'Destination on the right', 200)) },
    { live: Object.assign({}, base, { sample: { v: 1 } }), nav: nav(Object.assign(ins(10, 'Arrived', 10), { maneuverType: 'arrive' })) },
    { live: Object.assign({}, base, { gear: 'park', sample: { v: 0 } }), nav: { enabled: true, metric: true } },
    { live: { onroad: false, isMetric: true }, nav: { enabled: true, metric: true } },
  ];
}

function psSimulate() {
  PS.simulating = true;
  PS.saved = Object.assign({}, PS.raw);
  PS.mem = {};
  PS.snap = null;
  const frames = psSimulateFrames();
  let i = 0;
  const step = () => {
    if (!PS.simulating) return;
    if (i >= frames.length) { psSimulateStop(); return; }
    Object.assign(PS.raw, frames[i++]);
    psUpdate();
    PS.simTimer = setTimeout(step, 3500);
  };
  step();
}

function psSimulateStop() {
  PS.simulating = false;
  clearTimeout(PS.simTimer);
  if (PS.saved) Object.assign(PS.raw, PS.saved);
  PS.mem = {};
  PS.snap = null;
  psUpdate();
}

/* ---------- boot ---------- */
async function psBoot() {
  try {
    PS.data = await api(`/api/themes/${encodeURIComponent(PS.theme.id)}`);
  } catch (e) {
    document.body.insertAdjacentHTML('afterbegin', `<p class="ps-error">The theme could not load: ${escHtml(e.message || String(e))}</p>`);
    return;
  }
  const m = PS.data.manifest || {};
  PS.states = Object.entries(m.states || {}).map(([id, st], order) => {
    let test;
    try { test = PSExpr.compile(st.when); } catch (e) { console.error(`[theme] state ${id}: ${e.message}`); test = () => false; }
    return { id, test, priority: st.priority || 0, order };
  }).sort((a, b) => b.priority - a.priority || a.order - b.order);
  if (m.chatter_s) PS.mem.chatterS = m.chatter_s;

  PS.voice = new PSVoice(PS.data, (name, detail) => {
    if (name === 'line-start') {
      PS.talking = detail;
      const t = new Date();
      PS.log.unshift({ time: t.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }), text: detail.text, trigger: detail.trigger, clip: detail.clip });
      PS.log.length = Math.min(PS.log.length, PS_LOG_MAX);
      psPickState();
      psShowMedia();
    } else if (name === 'line-end') {
      if (PS.talking === detail) PS.talking = null;
      psPickState();
      psShowMedia();
    }
    PS.emit(name, detail);
    psRender();
  });

  for (const el of document.querySelectorAll('[data-ps-widget]')) {
    const kind = el.dataset.psWidget;
    const make = PS_WIDGETS[kind];
    if (!make) { console.warn(`[theme] no widget ${kind}`); continue; }
    try { PS.widgets[`${kind}:${Object.keys(PS.widgets).length}`] = make.call(PS_WIDGETS, el) || {}; } catch (e) { console.error(`[theme] widget ${kind}`, e); }
  }
  psBind();
  document.addEventListener('pointerdown', () => PS.voice.unlock(), { once: true });
  document.addEventListener('keydown', () => PS.voice.unlock(), { once: true });
  document.addEventListener('visibilitychange', () => { for (const x of PS.media) x.pause(document.hidden); });

  const feed = key => (d, st) => { if (PS.simulating) { PS.saved[key] = st === 200 ? d : null; return; } PS.raw[key] = st === 200 ? d : null; psUpdate(); };
  startAppStatus();
  liveWatch('ps:live', '/api/cockpit/live?max=100', 500, (d, st) => feed('live')(st === 200 && d ? d.live : null, st));
  liveWatch('ps:nav', '/api/nav/status', 1000, feed('nav'));
  liveWatch('ps:body', '/api/vehicle/body', 2000, feed('body'));
  liveWatch('ps:overview', '/api/vehicle/overview', 10000, feed('overview'));
  liveWatch('ps:telemetry', '/api/telemetry', 5000, feed('telemetry'));
  document.addEventListener('app-status', () => psUpdate());
  setInterval(() => { if (!PS.simulating) psUpdate(); }, 5000);  // connection changes and the chatter timer

  psUpdate();
  PS._fire(PSEvents.opening(new Date()));
  PS.emit('ready', PS);

  // from the theme manager: ?test=<event> plays that event's line, ?simulate=1 runs the simulated drive
  const q = new URLSearchParams(location.search);
  const test = q.get('test');
  if (test) {
    const run = () => { PS.voice.unlock(); PS.trigger(test, `Test: ${test}`); };
    const note = document.createElement('button');
    note.type = 'button';
    note.className = 'ps-btn ps-test-note';
    note.textContent = `Tap to play ${test}`;
    note.onclick = () => { run(); note.textContent = `Play ${test} again`; };
    document.body.appendChild(note);
  }
  if (q.get('simulate') === '1') psSimulate();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', psBoot);
else psBoot();
