/* ============ COCKPIT: glass instruments and drive graphs ============
   Live data from /api/cockpit/live (4 Hz). Instruments are drawn on canvas and eased between samples;
   graphs are redrawn only when new samples arrive or the crosshair moves. */

const CK = {
  timer: null, sysTimer: null, raf: null, inflight: false, built: false,
  drive: null, data: null, channels: [], flagNames: [], live: null, stats: null, startedWall: null,
  windowS: 300, hoverT: null, chartsDirty: true, lastFrame: 0,
  shown: {}, lane: 0, chartId: 'speed',
};
// the glass panel stays dark in every theme; its status colours follow the theme tokens
const CKC = {
  white: '#e9eef6', dim: '#6d7886', faint: '#2a3340', grid: '#151c26', cyan: '#38d3ff', magenta: '#ff52dc',
  green: '#3be37e', amber: '#ffb21f', red: '#ff4545', face: '#0a0e15',
};
function ckThemeColors() {
  const css = getComputedStyle(document.documentElement);
  const tok = (name, fallback) => css.getPropertyValue(name).trim() || fallback;
  CKC.green = tok('--green', CKC.green);
  CKC.amber = tok('--orange', CKC.amber);
  CKC.red = tok('--red', CKC.red);
}
const CK_MONO = 'ui-monospace, "SF Mono", "DejaVu Sans Mono", Menlo, Consolas, monospace';

function ckMetric() { return CK.live ? CK.live.isMetric !== false : true; }
function ckSpdF() { return ckMetric() ? 3.6 : 2.236936; }
function ckSpdU() { return ckMetric() ? 'km/h' : 'mph'; }
function ckFlag(flags, name) {
  const i = CK.flagNames.indexOf(name);
  return i >= 0 && !!(flags & (1 << i));
}
function ckNum(x) { return typeof x === 'number' && isFinite(x); }
function ckClock(s) {
  if (!ckNum(s)) return '--:--:--';
  s = Math.max(0, Math.floor(s));
  return [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60].map(n => String(n).padStart(2, '0')).join(':');
}

/* ---------- lifecycle ---------- */

function loadCockpit() {
  stopCockpitPoll();
  ckThemeColors();
  ckBuild();
  liveWatch('ck:live', ckLivePath(), 250, ckOnLive);
  loadCockpitSystems();
  CK.chartsDirty = true;
  CK.raf = requestAnimationFrame(ckFrame);
}

function stopCockpitPoll() {
  liveUnwatchPrefix('ck:');
  if (CK.raf) cancelAnimationFrame(CK.raf);
  CK.raf = null;
}

function ckLivePath() {
  let url = '/api/cockpit/live?max=2000';
  const t = CK.data && CK.data.t;
  if (CK.drive !== null && t && t.length) url += `&drive=${CK.drive}&since=${t[t.length - 1]}`;
  return url;
}

function ckOnLive(res, status) {
  try {
    if (status !== 200 || !res) throw new Error('no data');
    const rec = res.recording;
    CK.live = res.live;
    CK.flagNames = rec.flags;
    CK.channels = rec.channels;
    CK.stats = rec.stats;
    CK.startedWall = rec.startedWall;
    if (rec.full || !CK.data || rec.driveId !== CK.drive) {
      CK.data = rec.data;
      CK.drive = rec.driveId;
    } else if (rec.data.t.length) {
      // an answer may still be for the previous "since": keep only samples we don't have yet
      const last = CK.data.t.length ? CK.data.t[CK.data.t.length - 1] : -Infinity;
      const from = rec.data.t.findIndex(x => x > last);
      if (from >= 0) for (const c of rec.channels) CK.data[c].push(...rec.data[c].slice(from));
      const n = CK.data.t.length;
      if (n > 30000) {  // keep the browser light on long drives: halve, but keep the newest sample
        for (const c of rec.channels) CK.data[c] = CK.data[c].filter((_, i) => i % 2 === 0 || i === n - 1);
      }
    }
    if (rec.full || rec.data.t.length) CK.chartsDirty = true;
    livePath('ck:live', ckLivePath());
  } catch (e) {
    CK.live = null;
  }
  ckRenderDom();
}

/* ---------- static DOM: annunciators, charts ---------- */

const CK_ANN = [
  // id, label, color, blink
  ['engaged', 'ENGAGED', 'green'], ['lat', 'LAT', 'green'], ['long', 'LONG', 'green'], ['mads', 'MADS', 'cyan'],
  ['cruise', 'CRUISE', 'cyan'], ['follow', 'FOLLOW', 'green'],
  ['gas', 'GAS', 'amber'], ['brake', 'BRAKE', 'amber'], ['override', 'OVERRIDE', 'amber'],
  ['blinkerL', '◀ TURN', 'green', true], ['blinkerR', 'TURN ▶', 'green', true],
  ['bsmL', 'BSM L', 'amber'], ['bsmR', 'BSM R', 'amber'], ['parkF', 'PARK F', null], ['parkR', 'PARK R', null],
  ['standstill', 'STOPPED', 'cyan'],
];
const CK_ANN_GROUPS = [
  ['System', ['engaged', 'lat', 'long', 'mads', 'cruise', 'follow']],
  ['Driver', ['gas', 'brake', 'override', 'standstill']],
  ['Around', ['blinkerL', 'blinkerR', 'bsmL', 'bsmR', 'parkF', 'parkR']],
];

const CK_CHARTS = [
  { id: 'speed', name: 'Speed', tab: 'SPEED', speed: true, ribbon: 'engaged', series: [
    ['v', 'Speed', CKC.white], ['vSet', 'Set', CKC.cyan, { step: true, hideZero: true }],
    ['vLimit', 'Limit', CKC.red, { step: true, dash: [6, 5] }], ['vTarget', 'Target', CKC.green, { dash: [5, 4] }]] },
  { id: 'accel', name: 'Acceleration', tab: 'ACCEL', unit: 'm/s²', zero: true, ribbon: 'pedals', series: [
    ['a', 'Actual', CKC.white], ['aTarget', 'Target', CKC.green, { dash: [5, 4] }]] },
  { id: 'steer', name: 'Steering angle', tab: 'STEER', unit: '°', zero: true, series: [
    ['steer', 'Actual', CKC.white], ['steerDes', 'Commanded', CKC.magenta]] },
  { id: 'lat', name: 'Lateral accel', tab: 'LAT ACC', unit: 'm/s²', zero: true, series: [
    ['latAcc', 'Actual', CKC.white], ['latAccDes', 'Commanded', CKC.magenta]] },
  { id: 'torque', name: 'Driver torque', tab: 'TORQUE', unit: '', zero: true, series: [
    ['torque', 'Torque', CKC.amber, { fill: true }]] },
  { id: 'lead', name: 'Lead distance', tab: 'LEAD', unit: 'm', min0: true, series: [
    ['leadD', 'Distance', CKC.white], ['leadV', 'Lead speed', CKC.cyan, { speed: true, axis: 'none' }]] },
];

function ckBuild() {
  if (CK.built) return;
  CK.built = true;
  const label = id => (CK_ANN.find(a => a[0] === id) || [id, id])[1];
  document.getElementById('ck-ann').innerHTML = CK_ANN_GROUPS.map(([name, ids]) => `
    <div class="ck-ann-group" style="flex:${ids.length}"><div class="ck-ann-label">${name}</div>
      <div class="ck-ann-row" style="grid-template-columns:repeat(${ids.length},minmax(0,1fr))">
        ${ids.map(id => `<div class="ck-ann" id="ck-ann-${id}">${label(id)}</div>`).join('')}</div></div>`).join('');
  // one chart at a time, picked with the tabs
  const tabs = document.getElementById('ck-chart-tabs');
  tabs.innerHTML = CK_CHARTS.map(c => `<button data-c="${c.id}" class="${c.id === CK.chartId ? 'on' : ''}">${c.tab}</button>`).join('');
  tabs.querySelectorAll('button').forEach(b => b.addEventListener('click', () => {
    CK.chartId = b.dataset.c;
    tabs.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b));
    ckChartLegend();
    CK.chartsDirty = true;
  }));
  ckChartLegend();
  const cv = document.getElementById('ck-chart');
  const move = e => {
    const m = cv._map;
    if (!m) return;
    const r = cv.getBoundingClientRect();
    const x = e.clientX - r.left;
    CK.hoverT = (x >= m.padL && x <= m.padL + m.pw) ? m.t0 + (x - m.padL) / m.pw * (m.t1 - m.t0) : null;
    CK.chartsDirty = true;
  };
  cv.addEventListener('pointermove', move);
  cv.addEventListener('pointerdown', move);
  cv.addEventListener('pointerleave', () => { CK.hoverT = null; CK.chartsDirty = true; });
  document.querySelectorAll('#ck-window button').forEach(b => b.addEventListener('click', () => {
    document.querySelectorAll('#ck-window button').forEach(x => x.classList.toggle('on', x === b));
    CK.windowS = Number(b.dataset.w);
    CK.chartsDirty = true;
  }));
  window.addEventListener('resize', () => { CK.chartsDirty = true; });
}

function ckChartDef() { return CK_CHARTS.find(c => c.id === CK.chartId) || CK_CHARTS[0]; }

function ckChartLegend() {
  const c = ckChartDef();
  document.getElementById('ck-chart-legend').innerHTML = c.series.map(([k, label, col]) =>
    `<span class="leg"><i style="background:${col}"></i>${label}<b id="ck-v-${c.id}-${k}">${NA}</b></span>`).join('');
}

/* ---------- DOM parts: status, EICAS, annunciators, summary ---------- */

function ckRenderDom() {
  const L = CK.live;
  const status = document.getElementById('ck-status');
  if (!status) return;
  if (!L) {
    status.textContent = 'No data';
    status.className = 'ck-chip';
  } else {
    status.textContent = L.onroad ? 'Recording' : 'Parked';
    status.className = 'ck-chip' + (L.onroad ? ' live' : '');
  }
  document.getElementById('ck-clock').textContent = ckClock(L && L.onroad ? L.t : CK.stats && CK.stats.duration);

  const eicas = document.getElementById('ck-eicas');
  const a = L && L.alert;
  if (a && (a.text1 || a.text2)) {
    eicas.className = 'ck-eicas ' + (a.status || 'normal');
    eicas.innerHTML = `${escHtml(a.text1 || a.text2)}${a.text1 && a.text2 ? `<small>${escHtml(a.text2)}</small>` : ''}`;
  } else if (L && L.onroad && ckSurroundAlert(L)) {
    const s = ckSurroundAlert(L);
    eicas.className = 'ck-eicas ' + s.status;
    eicas.innerHTML = `${escHtml(s.text1)}<small>${escHtml(s.text2)}</small>`;
  } else {
    eicas.className = 'ck-eicas';
    eicas.innerHTML = `<span class="ck-eicas-msg">${L && L.onroad ? 'NO MESSAGES' : 'STANDBY'}</span>`;
  }

  const flags = L ? L.flags : 0;
  for (const [id, label, color, blink] of CK_ANN) {
    const el = document.getElementById(`ck-ann-${id}`);
    if (!el) continue;
    let on = false, text = label, col = color, info = false;
    if (id === 'cruise') on = !!(L && L.cruiseEnabled);
    else if (id === 'follow') {
      const st = L && L.follow && L.follow.state;
      const assist = L && L.speedLimit && L.speedLimit.mode === 'assist';
      if (st === 'increasing') { on = true; text = 'FOLLOW ▲'; }
      else if (st === 'decreasing') { on = true; text = 'FOLLOW ▼'; }
      else if (st === 'holding' && assist) { on = true; col = 'cyan'; text = 'FOLLOW'; }
      else if (L && !assist) { text = 'FOLLOW OFF'; }
    } else if (id === 'parkF' || id === 'parkR') {
      const cm = ckParkNearest(L && L.park && L.park[id === 'parkF' ? 'front' : 'rear']);
      if (cm != null) { on = true; text = `${label} ${cm}`; col = { near: 'red', mid: 'amber', far: 'cyan' }[ckParkZone(cm)]; }
    } else if (id === 'bsmL' || id === 'bsmR') {
      on = ckFlag(flags, id);
      if (on && ckFlag(flags, id === 'bsmL' ? 'blinkerL' : 'blinkerR')) col = 'red';
    } else on = ckFlag(flags, id);
    el.textContent = text;
    el.className = 'ck-ann' + (info ? ' info' : '') + (on ? ` on ${col}` : '') + (on && blink ? ' blink' : '');
  }

  document.getElementById('ck-gear').textContent =
    'GEAR ' + (L && L.gear ? ({ park: 'P', reverse: 'R', neutral: 'N', drive: 'D' }[L.gear] || L.gear.toUpperCase()) : '--');
  const mode = L && L.speedLimit && L.speedLimit.mode;
  document.getElementById('ck-sla').textContent = 'LIMIT ' + ({ off: 'OFF', information: 'INFO', warning: 'WARN', assist: 'ASSIST' }[mode] || '--');

  const s = CK.stats;
  const sum = document.getElementById('ck-summary');
  if (s) {
    const f = ckSpdF(), u = ckSpdU();
    const dist = ckMetric() ? `${(s.distance / 1000).toFixed(1)} km` : `${(s.distance / 1609.344).toFixed(1)} mi`;
    const pct = s.duration > 0 ? Math.round(100 * s.engagedTime / s.duration) : 0;
    const tiles = [
      [ckClock(s.duration), 'Drive time'], [dist, 'Distance'], [`${(s.avgSpeed * f).toFixed(0)} ${u}`, 'Average'],
      [`${(s.maxSpeed * f).toFixed(0)} ${u}`, 'Top speed'], [`${pct}%`, 'Engaged'],
      [String(s.disengagements), 'Disengagements'], [`${(s.maxLatAcc / 9.81).toFixed(2)} g`, 'Peak lateral'],
    ];
    document.getElementById('ck-top-dist').textContent = dist;
    document.getElementById('ck-top-eng').textContent = `${pct}% engaged`;
    document.getElementById('ck-top-dis').textContent = `${s.disengagements} disengaged`;
    sum.innerHTML = tiles.map(([v, l]) => `<div class="ck-stat"><b>${v}</b><span>${l}</span></div>`).join('');
  }
  const title = document.getElementById('ck-charts-title');
  if (L && L.onroad) title.textContent = 'Current drive';
  else if (CK.data && CK.data.t.length && CK.startedWall) {
    title.textContent = 'Last drive · ' + new Date(CK.startedWall * 1000).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' });
  } else title.textContent = 'No drive recorded since PitStop started';
}

/* ---------- animation loop ---------- */

function ckFrame(ts) {
  CK.raf = requestAnimationFrame(ckFrame);
  if (ts - CK.lastFrame < 30) return;  // ~30 fps is plenty and kinder to phones
  const dt = Math.min((ts - CK.lastFrame) / 1000, 0.2);
  CK.lastFrame = ts;
  ckEase(dt);
  ckDrawSpeed(document.getElementById('ck-i-speed'));
  ckDrawSteer(document.getElementById('ck-i-steer'));
  ckDrawTraffic(document.getElementById('ck-i-lead'), dt);
  if (CK.chartsDirty) {
    CK.chartsDirty = false;
    ckDrawChart(ckChartDef(), document.getElementById('ck-chart'));
  }
}

function ckEase(dt) {
  const s = CK.live && CK.live.sample;
  const k = 1 - Math.pow(0.001, dt);  // settles in about a second, smooth between 4 Hz samples
  const keys = ['v', 'a', 'vSet', 'vLimit', 'vTarget', 'steer', 'steerDes', 'torque', 'latAcc', 'latAccDes', 'aTarget', 'leadD'];
  for (const key of keys) {
    const target = s ? s[key] : null;
    if (!ckNum(target)) { CK.shown[key] = null; continue; }
    const cur = CK.shown[key];
    CK.shown[key] = ckNum(cur) ? cur + (target - cur) * k : target;
  }
}

function ckCtx(cv) {
  const r = cv.getBoundingClientRect();
  const d = window.devicePixelRatio || 1;
  const W = Math.max(1, Math.round(r.width * d)), H = Math.max(1, Math.round(r.height * d));
  if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
  const ctx = cv.getContext('2d');
  ctx.setTransform(d, 0, 0, d, 0, 0);
  ctx.clearRect(0, 0, r.width, r.height);
  return { ctx, w: r.width, h: r.height };
}

function ckText(ctx, text, x, y, { size = 12, color = CKC.white, align = 'center', weight = 600, base = 'middle' } = {}) {
  ctx.font = `${weight} ${size}px ${CK_MONO}`;
  ctx.fillStyle = color;
  ctx.textAlign = align;
  ctx.textBaseline = base;
  ctx.fillText(text, x, y);
}

/* ---------- instruments: drawn in a fixed design space, scaled to fit their canvas ---------- */

function ckSpace(cv, W, H) {
  const { ctx, w, h } = ckCtx(cv);
  const k = Math.min(w / W, h / H);
  ctx.translate((w - W * k) / 2, (h - H * k) / 2);
  ctx.scale(k, k);
  return ctx;
}

function ckTri(ctx, x, y, a, len, half, color) {
  // a triangle with its tip at (x, y), pointing along angle a
  ctx.fillStyle = color;
  ctx.beginPath(); ctx.moveTo(x, y);
  ctx.lineTo(x - len * Math.cos(a) - half * Math.sin(a), y - len * Math.sin(a) + half * Math.cos(a));
  ctx.lineTo(x - len * Math.cos(a) + half * Math.sin(a), y - len * Math.sin(a) - half * Math.cos(a));
  ctx.closePath(); ctx.fill();
}

/* ---------- instrument 1: speed arc ---------- */

function ckDrawSpeed(cv) {
  if (!cv) return;
  const ctx = ckSpace(cv, 344, 290);
  const f = ckSpdF(), sh = CK.shown, L = CK.live, MAX = ckMetric() ? 160 : 100;
  const cx = 172, cy = 210, R = 130;
  const arcAngle = u => Math.PI + Math.max(0, Math.min(1, u / MAX)) * Math.PI;
  const at = (u, r) => [cx + r * Math.cos(arcAngle(u)), cy + r * Math.sin(arcAngle(u))];
  const val = x => (ckNum(x) ? x * f : null);
  const v = val(sh.v), lim = val(sh.vLimit), tgt = val(sh.vTarget), set = ckNum(sh.vSet) && sh.vSet > 0 ? sh.vSet * f : null;
  const sl = (L && L.speedLimit) || {};

  ctx.lineWidth = 12; ctx.strokeStyle = '#1f2833';
  ctx.beginPath(); ctx.arc(cx, cy, R, Math.PI, 2 * Math.PI); ctx.stroke();
  if (v !== null) {
    ctx.strokeStyle = lim !== null && v > lim + 2 ? CKC.amber : CKC.white;
    ctx.beginPath(); ctx.arc(cx, cy, R, Math.PI, arcAngle(v)); ctx.stroke();
  }
  const step = MAX / 8;
  for (let i = 0; i <= 8; i++) {
    const [x0, y0] = at(i * step, 120), [x1, y1] = at(i * step, 110);
    ctx.strokeStyle = '#4b5664'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
    if (i % 2 === 0) { const [lx, ly] = at(i * step, 96); ckText(ctx, String(i * step), lx, ly, { size: 11, color: CKC.dim, weight: 500 }); }
  }
  // the limit in use is a solid red tick, the other source's sign a dashed one
  const tick = (u, color, dashed) => {
    if (u === null) return;
    const [x0, y0] = at(u, 122), [x1, y1] = at(u, 146);
    ctx.strokeStyle = color; ctx.lineWidth = dashed ? 2.5 : 4; ctx.setLineDash(dashed ? [3, 2] : []);
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke(); ctx.setLineDash([]);
  };
  const used = sl.source === 'map' ? 'map' : sl.source === 'car' ? 'car' : null;
  const other = used === 'map' ? 'car' : used === 'car' ? 'map' : null;
  if (other) tick(val(sl[other]), '#ffa0a0', true);
  tick(lim, CKC.red, false);
  if (set !== null) { const [x, y] = at(set, 132); ckTri(ctx, x, y, arcAngle(set) + Math.PI, 10, 5, CKC.cyan); }
  if (tgt !== null) { const [x, y] = at(tgt, 122); ckTri(ctx, x, y, arcAngle(tgt), 10, 5, CKC.green); }

  ckText(ctx, v === null ? '---' : String(Math.round(v)), cx, 178, { size: 60, weight: 700 });
  ckText(ctx, ckSpdU().toUpperCase(), cx, 222, { size: 11, color: CKC.dim, weight: 500 });
  ckText(ctx, 'SPEED', 16, 24, { size: 11, color: CKC.dim, align: 'left', weight: 500 });
  const st = L && L.follow && L.follow.state;
  const follow = { increasing: 'FOLLOW ▲', decreasing: 'FOLLOW ▼', holding: 'FOLLOW HOLD' }[st];
  if (follow) ckText(ctx, follow, 328, 24, { size: 12, color: CKC.green, align: 'right', weight: 700 });

  ctx.fillStyle = CKC.grid; ctx.fillRect(16, 240, 312, 1);
  const num = x => (x === null ? '---' : String(Math.round(x)));
  ckText(ctx, 'SET', 16, 254, { size: 10, color: CKC.dim, align: 'left', weight: 500 });
  ckText(ctx, num(set), 16, 276, { size: 20, color: CKC.cyan, align: 'left', weight: 700 });
  ckText(ctx, 'TARGET', 328, 254, { size: 10, color: CKC.dim, align: 'right', weight: 500 });
  ckText(ctx, num(tgt), 328, 276, { size: 20, color: CKC.green, align: 'right', weight: 700 });
  // the sign in use, then both sources: the one in use bright with a red dot, the other one dimmer
  ctx.globalAlpha = lim === null ? 0.3 : 1;
  ctx.fillStyle = '#f4f6f9'; ctx.beginPath(); ctx.arc(128, 263, 20, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = CKC.red; ctx.lineWidth = 5; ctx.beginPath(); ctx.arc(128, 263, 17.5, 0, Math.PI * 2); ctx.stroke();
  ckText(ctx, lim === null ? '--' : num(lim), 128, 264, { size: lim !== null && lim >= 100 ? 12 : 14, color: '#0a0e15', weight: 800 });
  ctx.globalAlpha = 1;
  const rows = used === 'car' ? ['car', 'map'] : ['map', 'car'];
  rows.forEach((src, i) => {
    const y = 254 + i * 22, on = src === used, x = val(sl[src]);
    if (on) { ctx.fillStyle = CKC.red; ctx.beginPath(); ctx.arc(158, y, 3, 0, Math.PI * 2); ctx.fill(); }
    ckText(ctx, `${src.toUpperCase()} ${x === null ? '--' : Math.round(x)}`, 166, y, { size: 13, color: on ? '#ffffff' : '#b4bdc9', align: 'left', weight: on ? 700 : 500 });
  });
}

/* ---------- instrument 2: steering, torque and sideways G ---------- */

function ckDrawSteer(cv) {
  if (!cv) return;
  const ctx = ckSpace(cv, 344, 290);
  const sh = CK.shown, L = CK.live, fl = L ? L.flags : 0;
  const lat = ckFlag(fl, 'lat'), over = ckFlag(fl, 'override');
  const act = ckNum(sh.steer) ? sh.steer : null, des = ckNum(sh.steerDes) ? sh.steerDes : null;
  const cx = 172, cy = 124, R = 72, rim = lat ? CKC.green : '#4a5262';

  ckText(ctx, 'STEER', 16, 24, { size: 11, color: CKC.dim, align: 'left', weight: 500 });
  ckText(ctx, lat ? 'LAT ACTIVE' : 'MANUAL', 328, 24, { size: 12, color: lat ? CKC.green : CKC.dim, align: 'right', weight: 700 });
  if (des !== null) {  // the angle openpilot wants: a cyan marker pointing at the rim
    const a = -Math.PI / 2 - des * Math.PI / 180;
    ckTri(ctx, cx + (R + 7) * Math.cos(a), cy + (R + 7) * Math.sin(a), a + Math.PI, 11, 5, CKC.cyan);
  }
  ctx.save(); ctx.translate(cx, cy); ctx.rotate(-(act || 0) * Math.PI / 180);
  ctx.strokeStyle = rim; ctx.lineWidth = 9;
  ctx.beginPath(); ctx.arc(0, 0, R, 0, Math.PI * 2); ctx.stroke();
  ctx.lineWidth = 7;
  ctx.beginPath(); ctx.moveTo(-R, 0); ctx.lineTo(-15, 0); ctx.moveTo(15, 0); ctx.lineTo(R, 0); ctx.moveTo(0, 15); ctx.lineTo(0, R); ctx.stroke();
  ctx.fillStyle = lat ? '#0e2418' : '#171b21'; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.arc(0, 0, 15, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  ctx.fillStyle = CKC.white; ctx.fillRect(-2, -R - 6, 4, 14);  // top-dead-centre marker
  ctx.restore();
  ckText(ctx, act === null ? '---°' : `${act.toFixed(1)}°`, 16, 118, { size: 20, align: 'left', weight: 700 });
  ckText(ctx, des === null ? '' : `want ${des.toFixed(1)}°`, 16, 142, { size: 11, color: CKC.cyan, align: 'left', weight: 500 });

  ctx.fillStyle = CKC.grid; ctx.fillRect(16, 214, 312, 1);
  const bar = (label, y, frac, color, text) => {  // grows left for left (positive) values
    ckText(ctx, label, 16, y, { size: 10, color: CKC.dim, align: 'left', weight: 500 });
    ctx.fillStyle = '#151c26'; ctx.beginPath(); ctx.roundRect(100, y - 4, 200, 8, 4); ctx.fill();
    const wv = -Math.max(-1, Math.min(1, frac)) * 100;
    if (Math.abs(wv) > 0.5) { ctx.fillStyle = color; ctx.beginPath(); ctx.roundRect(200 + Math.min(0, wv), y - 4, Math.abs(wv), 8, 4); ctx.fill(); }
    ctx.fillStyle = '#59636f'; ctx.fillRect(199, y - 8, 2, 16);
    ckText(ctx, text, 328, y, { size: 11, align: 'right' });
  };
  const tq = ckNum(sh.torque) ? sh.torque : null;
  bar('TORQUE', 232, tq === null ? 0 : tq / Math.max(3, Math.abs(tq) * 1.2), over ? CKC.amber : CKC.cyan, tq === null ? '--' : tq.toFixed(1));
  const g = ckNum(sh.latAcc) ? sh.latAcc / 9.81 : null;
  bar('LAT G', 266, g === null ? 0 : g, Math.abs(g || 0) > 0.3 ? CKC.amber : CKC.white, g === null ? '--' : Math.abs(g).toFixed(2));
}

/* ---------- instrument 4: traffic ---------- */

// parking sensors, cm: 500 nothing in range, 511 off
function ckParkZone(cm) {
  if (cm == null || cm >= 511) return 'off';
  if (cm >= 500) return 'clear';
  return cm < 40 ? 'near' : cm < 100 ? 'mid' : 'far';
}

function ckParkNearest(list) {
  const v = (list || []).filter(c => c < 500);
  return v.length ? Math.min(...v) : null;
}

const CK_PARK_SPAN = 130;  // degrees per bumper

function ckParkArcs(ctx, list, x, y, r0, r1, front) {
  if (!list || !list.length) return;
  const step = CK_PARK_SPAN / list.length, start = (front ? -90 : 90) - CK_PARK_SPAN / 2;
  list.forEach((cm, i) => {
    const z = ckParkZone(cm);
    if (z === 'off') return;
    const a0 = (start + (front ? i : list.length - 1 - i) * step + 1.4) * Math.PI / 180, a1 = a0 + (step - 2.8) * Math.PI / 180;
    ctx.beginPath(); ctx.arc(x, y, r1, a0, a1); ctx.arc(x, y, r0, a1, a0, true); ctx.closePath();
    ctx.fillStyle = { near: CKC.red, mid: CKC.amber, far: CKC.cyan }[z] || '#2a3546'; ctx.fill();
  });
}

// the car's own surroundings for the EICAS line, when openpilot shows no alert
function ckSurroundAlert(L) {
  const f = L.flags;
  for (const [bsm, blink, side] of [['bsmL', 'blinkerL', 'LEFT'], ['bsmR', 'blinkerR', 'RIGHT']]) {
    if (ckFlag(f, bsm) && ckFlag(f, blink)) return { status: 'userPrompt', text1: `BSM ${side} · LANE OCCUPIED`, text2: `Turn signal ${side.toLowerCase()} with a car alongside` };
  }
  const nf = ckParkNearest(L.park && L.park.front), nr = ckParkNearest(L.park && L.park.rear);
  const n = [nf, nr].filter(x => x != null);
  if (n.length && Math.min(...n) < 40) {
    const rear = nr != null && (nf == null || nr <= nf);
    return { status: 'critical', text1: `${rear ? 'REAR' : 'FRONT'} OBSTACLE ${Math.min(...n)} CM`, text2: 'Closest parking sensor under 40 cm' };
  }
  return null;
}

function ckCar(ctx, x, y, w, h, body, outline) {
  ctx.save(); ctx.translate(x, y);
  ctx.fillStyle = body; ctx.strokeStyle = outline; ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.roundRect(-w / 2, -h / 2, w, h, w * 0.35); ctx.fill(); ctx.stroke();
  ctx.fillStyle = 'rgba(10,14,21,0.85)';
  ctx.beginPath(); ctx.roundRect(-w * 0.36, -h * 0.28, w * 0.72, h * 0.2, 3); ctx.fill();  // windscreen
  ctx.beginPath(); ctx.roundRect(-w * 0.34, h * 0.22, w * 0.68, h * 0.13, 3); ctx.fill();  // rear window
  ctx.restore();
}

function ckDrawTraffic(cv, dt) {
  if (!cv) return;
  const ctx = ckSpace(cv, 464, 290);
  const sh = CK.shown, L = CK.live, flags = L ? L.flags : 0;
  const cx = 282, laneW = 100, egoY = 230, top = 16, egoFront = egoY - 58;  // the front fan ends there
  const lead = L && L.lead && L.lead.present ? L.lead : null;
  const dMax = lead && ckNum(lead.dRel) && lead.dRel > 75 ? 150 : 80;
  const yOf = d => egoFront - Math.min(d, dMax) / dMax * (egoFront - top);

  // road with scrolling lane marks
  ctx.fillStyle = '#0f151e'; ctx.fillRect(cx - laneW * 1.5, 0, laneW * 3, 290);
  const v = ckNum(sh.v) ? sh.v : 0;
  CK.lane = (CK.lane + v * dt * (egoFront - top) / dMax) % 24;
  ctx.strokeStyle = '#3c4757'; ctx.lineWidth = 2; ctx.setLineDash([12, 12]); ctx.lineDashOffset = -CK.lane;
  for (const x of [cx - laneW / 2, cx + laneW / 2]) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 290); ctx.stroke(); }
  ctx.setLineDash([]); ctx.lineDashOffset = 0;
  ctx.strokeStyle = '#59636f';
  for (const x of [cx - laneW * 1.5, cx + laneW * 1.5]) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 290); ctx.stroke(); }
  const fade = ctx.createLinearGradient(0, 0, 0, 40);
  fade.addColorStop(0, CKC.face); fade.addColorStop(1, 'rgba(10,14,21,0)');
  ctx.fillStyle = fade; ctx.fillRect(cx - laneW * 1.5, 0, laneW * 3, 40);

  // distance scale
  for (let d = dMax > 100 ? 50 : 20; d < dMax; d += dMax > 100 ? 50 : 20) {
    const y = yOf(d);
    ctx.fillStyle = '#4b5664'; ctx.fillRect(434, y - 1, 6, 2);
    ckText(ctx, `${d}`, 444, y, { size: 10, color: CKC.dim, align: 'left', weight: 500 });
  }

  // blind spots: the zone beside and behind, with a car in it; red when the blinker points at it
  const bsm = (side, on, blink) => {
    if (!on) return;
    const x = cx + side * laneW, col = blink ? CKC.red : CKC.amber;
    ctx.fillStyle = blink ? 'rgba(255,69,69,0.28)' : 'rgba(255,178,31,0.24)';
    ctx.strokeStyle = col; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.roundRect(x - 40, 186, 80, 98, 10); ctx.fill(); ctx.stroke();
    ckCar(ctx, x, 232, 40, 64, '#cfd7e2', col);
  };
  const bl = ckFlag(flags, 'bsmL'), br = ckFlag(flags, 'bsmR'), kl = ckFlag(flags, 'blinkerL'), kr = ckFlag(flags, 'blinkerR');
  bsm(-1, bl, kl);
  bsm(1, br, kr);

  // lead, with its numbers in the left column
  ckText(ctx, 'TRAFFIC', 16, 24, { size: 11, color: CKC.dim, align: 'left', weight: 500 });
  if (lead && ckNum(lead.dRel)) {
    const d = ckNum(sh.leadD) ? sh.leadD : lead.dRel;
    const y = yOf(d);
    const closing = ckNum(lead.vRel) && lead.vRel < -0.5;
    const ttc = closing ? d / -lead.vRel : Infinity;
    const col = ttc < 2.5 ? CKC.red : ttc < 5 ? CKC.amber : CKC.white;
    ctx.strokeStyle = col; ctx.globalAlpha = 0.5; ctx.lineWidth = 2; ctx.setLineDash([3, 5]);
    ctx.beginPath(); ctx.moveTo(cx, egoFront); ctx.lineTo(cx, y); ctx.stroke();
    ctx.setLineDash([]); ctx.globalAlpha = 1;
    ckCar(ctx, cx, y - 31, 48, 62, lead.radar ? '#cfd7e2' : 'rgba(207,215,226,0.15)', col);
    const gap = v > 1 ? d / v : null;
    const dv = ckNum(lead.vRel) ? lead.vRel * ckSpdF() : null;
    ckText(ctx, `${Math.round(d)} m`, 16, 62, { size: 30, align: 'left', weight: 700, color: col });
    ckText(ctx, gap === null ? '' : `${gap.toFixed(1)} s`, 16, 94, { size: 18, align: 'left', color: CKC.cyan });
    ckText(ctx, dv === null ? '' : `ΔV ${dv > 0 ? '+' : ''}${dv.toFixed(0)}`, 16, 118, { size: 12, align: 'left', color: closing ? col : CKC.dim, weight: 500 });
  } else {
    ckText(ctx, 'NO LEAD', 16, 62, { size: 16, align: 'left', color: '#3d4856', weight: 700 });
  }

  // parking sensors round the ego car; the ones the car turns off at speed are not drawn
  const park = L && L.park;
  if (park) {
    ckParkArcs(ctx, park.front, cx, 210, 30, 38, true);
    ckParkArcs(ctx, park.rear, cx, 250, 30, 38, false);
  }
  ckCar(ctx, cx, egoY, 48, 68, '#16324a', CKC.cyan);
  const blinkOn = Math.floor(performance.now() / 350) % 2 === 0;
  const arrow = side => {
    const x = cx + side * 32, y = egoY - 12;
    ctx.fillStyle = CKC.green; ctx.shadowColor = CKC.green; ctx.shadowBlur = 10;
    ctx.beginPath(); ctx.moveTo(x + side * 10, y); ctx.lineTo(x, y - 8); ctx.lineTo(x, y + 8); ctx.closePath(); ctx.fill();
    ctx.shadowBlur = 0;
  };
  if (blinkOn && kl) arrow(-1);
  if (blinkOn && kr) arrow(1);

  // what is round the car, bottom left
  const lines = [];
  if (bl) lines.push(['BSM L', kl ? CKC.red : CKC.amber]);
  if (br) lines.push(['BSM R', kr ? CKC.red : CKC.amber]);
  for (const [k, side] of [['front', 'F'], ['rear', 'R']]) {
    const cm = ckParkNearest(park && park[k]);
    if (cm != null) lines.push([`PARK ${side} ${cm} cm`, { near: CKC.red, mid: CKC.amber, far: CKC.cyan }[ckParkZone(cm)]]);
  }
  if (lead) lines.push([lead.radar ? 'RADAR' : 'VISION', CKC.dim]);
  lines.slice(-4).reverse().forEach(([t, c], i) => ckText(ctx, t, 16, 274 - i * 22, { size: 11, align: 'left', color: c, weight: 600 }));
}

/* ---------- strip charts ---------- */

function ckBisect(arr, x) {
  let lo = 0, hi = arr.length;
  while (lo < hi) { const m = (lo + hi) >> 1; if (arr[m] < x) lo = m + 1; else hi = m; }
  return lo;
}

function ckNiceStep(span, target) {
  const raw = span / target, p = Math.pow(10, Math.floor(Math.log10(raw)));
  return [1, 2, 2.5, 5, 10].map(m => m * p).find(s => s >= raw) || 10 * p;
}

function ckDrawChart(def, cv) {
  if (!cv) return;
  const { ctx, w, h } = ckCtx(cv);
  const D = CK.data;
  const f = ckSpdF();
  const valOf = (s, i) => {
    let x = D[s[0]][i];
    if (x === null || x === undefined) return null;
    if (s[3] && s[3].hideZero && x === 0) return null;
    if (def.speed || (s[3] && s[3].speed)) x *= f;
    return x;
  };
  if (!D || !D.t || D.t.length < 2) {
    ckText(ctx, 'NO DATA YET: DRIVE TO RECORD', w / 2, h / 2, { size: 11, color: '#3d4856' });
    for (const s of def.series) { const el = document.getElementById(`ck-v-${def.id}-${s[0]}`); if (el) el.textContent = NA; }
    return;
  }
  const t = D.t, n = t.length, tEnd = t[n - 1];
  const t0 = CK.windowS ? tEnd - CK.windowS : t[0];
  const t1 = CK.windowS ? tEnd : Math.max(tEnd, t[0] + 1);
  const i0 = Math.max(0, ckBisect(t, t0) - 1);
  const padL = 40, padR = 6, padT = 9, padB = 16;
  const pw = w - padL - padR, ph = h - padT - padB;
  cv._map = { t0, t1, padL, pw };
  const X = tt => padL + (tt - t0) / (t1 - t0) * pw;

  const step = Math.max(1, Math.floor((n - i0) / (pw * 1.5)));
  let lo = Infinity, hi = -Infinity;
  for (const s of def.series) {
    if (s[3] && s[3].axis === 'none') continue;
    for (let i = i0; i < n; i += step) { const v = valOf(s, i); if (v !== null) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }
  }
  if (!isFinite(lo)) { lo = 0; hi = 1; }
  if (def.zero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
  if (def.min0) lo = 0;
  const minSpan = def.speed ? 10 : def.id === 'steer' ? 10 : 1;
  if (hi - lo < minSpan) { const m = (hi + lo) / 2; lo = def.min0 || (def.speed && m < minSpan / 2) ? Math.max(0, m - minSpan / 2) : m - minSpan / 2; hi = lo + minSpan; }
  const pad = (hi - lo) * 0.08; hi += pad; if (!def.min0 && !(def.speed && lo <= 0)) lo -= pad;
  const Y = v => padT + (1 - (v - lo) / (hi - lo)) * ph;

  // grid
  const ys = ckNiceStep(hi - lo, Math.max(2, Math.floor(ph / 32)));
  ctx.lineWidth = 1;
  for (let v = Math.ceil(lo / ys) * ys; v <= hi; v += ys) {
    const y = Math.round(Y(v)) + 0.5;
    ctx.strokeStyle = Math.abs(v) < 1e-9 ? '#2c3644' : CKC.grid;
    ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(w - padR, y); ctx.stroke();
    ckText(ctx, (Math.abs(ys) < 1 ? v.toFixed(1) : String(Math.round(v))), padL - 5, y, { size: 9.5, color: CKC.dim, align: 'right', weight: 500 });
  }
  const xs = ckNiceStep(t1 - t0, Math.max(2, Math.floor(pw / 90)));
  const xStep = [10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600].find(s => s >= xs) || 3600;
  for (let tt = Math.ceil(t0 / xStep) * xStep; tt <= t1; tt += xStep) {
    const x = Math.round(X(tt)) + 0.5;
    ctx.strokeStyle = CKC.grid; ctx.beginPath(); ctx.moveTo(x, padT); ctx.lineTo(x, padT + ph); ctx.stroke();
    ckText(ctx, ckClock(tt).replace(/^00:/, ''), x, h - 6, { size: 9, color: '#4b5664', weight: 500 });
  }

  // state ribbon along the top
  if (def.ribbon) {
    for (let i = i0; i < n - 1; i++) {
      const fl = D.flags[i];
      let col = null;
      if (def.ribbon === 'engaged') {
        col = ckFlag(fl, 'override') ? CKC.amber : ckFlag(fl, 'lat') && ckFlag(fl, 'long') ? CKC.green
          : ckFlag(fl, 'lat') || ckFlag(fl, 'engaged') ? CKC.cyan : null;
      } else {
        col = ckFlag(fl, 'brake') ? CKC.red : ckFlag(fl, 'gas') ? CKC.green : null;
      }
      if (!col) continue;
      const xa = X(Math.max(t[i], t0)), xb = X(t[i + 1]);
      if (xb < padL) continue;
      ctx.fillStyle = col; ctx.globalAlpha = 0.85; ctx.fillRect(xa, 1, Math.max(1, xb - xa), 4);
      ctx.globalAlpha = 0.05; ctx.fillRect(xa, padT, Math.max(1, xb - xa), ph);
      ctx.globalAlpha = 1;
    }
  }

  // series
  ctx.save(); ctx.beginPath(); ctx.rect(padL, padT - 2, pw, ph + 4); ctx.clip();
  for (const s of def.series) {
    if (s[3] && s[3].axis === 'none') continue;
    const opt = s[3] || {};
    ctx.strokeStyle = s[2]; ctx.lineWidth = s[0] === def.series[0][0] ? 1.8 : 1.5;
    ctx.setLineDash(opt.dash || []);
    ctx.beginPath();
    let pen = false, lastY = 0;
    for (let i = i0; i < n; i += (i + step < n ? step : 1)) {
      const v = valOf(s, i);
      if (v === null) { pen = false; continue; }
      const x = X(t[i]), y = Y(v);
      if (!pen) { ctx.moveTo(x, y); pen = true; }
      else if (opt.step) { ctx.lineTo(x, lastY); ctx.lineTo(x, y); }
      else ctx.lineTo(x, y);
      lastY = y;
    }
    ctx.stroke();
    if (opt.fill) {
      ctx.lineTo(X(t[n - 1]), Y(0)); ctx.lineTo(X(t[i0]), Y(0)); ctx.closePath();
      ctx.globalAlpha = 0.15; ctx.fillStyle = s[2]; ctx.fill(); ctx.globalAlpha = 1;
    }
  }
  ctx.setLineDash([]);
  ctx.restore();

  // crosshair and legend values
  let idx = n - 1;
  if (CK.hoverT !== null && CK.hoverT >= t0 && CK.hoverT <= t1) {
    idx = Math.min(n - 1, ckBisect(t, CK.hoverT));
    const x = X(t[idx]);
    ctx.strokeStyle = 'rgba(56,211,255,0.7)'; ctx.setLineDash([3, 3]);
    ctx.beginPath(); ctx.moveTo(x, padT); ctx.lineTo(x, padT + ph); ctx.stroke(); ctx.setLineDash([]);
    for (const s of def.series) {
      if (s[3] && s[3].axis === 'none') continue;
      const v = valOf(s, idx);
      if (v === null) continue;
      ctx.fillStyle = s[2]; ctx.beginPath(); ctx.arc(x, Y(v), 3, 0, Math.PI * 2); ctx.fill();
    }
    ckText(ctx, ckClock(t[idx]), Math.min(Math.max(x, padL + 24), w - padR - 24), padT + 6, { size: 9.5, color: CKC.cyan });
  }
  for (const s of def.series) {
    const el = document.getElementById(`ck-v-${def.id}-${s[0]}`);
    if (!el) continue;
    const v = valOf(s, idx);
    const unit = def.speed || (s[3] && s[3].speed) ? ` ${ckSpdU()}` : def.unit ? ` ${def.unit}` : '';
    el.textContent = v === null ? NA : `${Math.abs(v) >= 100 ? v.toFixed(0) : v.toFixed(1)}${unit}`;
  }
}
