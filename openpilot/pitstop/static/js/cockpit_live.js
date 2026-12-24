/* ============ COCKPIT: glass instruments and drive graphs ============
   Live data from /api/cockpit/live (4 Hz). Instruments are drawn on canvas and eased between samples;
   graphs are redrawn only when new samples arrive or the crosshair moves. */

const CK = {
  timer: null, sysTimer: null, raf: null, inflight: false, built: false,
  drive: null, data: null, channels: [], flagNames: [], live: null, stats: null, startedWall: null,
  windowS: 300, hoverT: null, chartsDirty: true, lastFrame: 0,
  shown: {}, trail: [], lane: 0, steerRange: 90,
};
const CKC = {
  white: '#e9eef6', dim: '#6d7886', faint: '#2a3340', grid: '#151c26', cyan: '#38d3ff', magenta: '#ff52dc',
  green: '#3be37e', amber: '#ffb21f', red: '#ff4545', face: '#0a0e15',
};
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
  stopCockpitPoll(true);  // a refresh reloads this page: keep the cameras open
  ckBuild();
  liveWatch('ck:live', ckLivePath(), 250, ckOnLive);
  loadCockpitSystems();
  CK.chartsDirty = true;
  CK.raf = requestAnimationFrame(ckFrame);
}

function stopCockpitPoll(keepCameras) {
  if (!keepCameras && typeof ckCamStop === 'function') ckCamStop();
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
  ['gear', 'GEAR', null], ['sla', 'LIMIT', null],
];

const CK_CHARTS = [
  { id: 'speed', name: 'Speed', speed: true, ribbon: 'engaged', series: [
    ['v', 'Speed', CKC.white], ['vSet', 'Set', CKC.cyan, { step: true, hideZero: true }],
    ['vLimit', 'Limit', CKC.magenta, { step: true }], ['vTarget', 'Target', CKC.green, { dash: [5, 4] }]] },
  { id: 'accel', name: 'Acceleration', unit: 'm/s²', zero: true, ribbon: 'pedals', series: [
    ['a', 'Actual', CKC.white], ['aTarget', 'Target', CKC.green, { dash: [5, 4] }]] },
  { id: 'steer', name: 'Steering angle', unit: '°', zero: true, series: [
    ['steer', 'Actual', CKC.white], ['steerDes', 'Commanded', CKC.magenta]] },
  { id: 'lat', name: 'Lateral accel', unit: 'm/s²', zero: true, series: [
    ['latAcc', 'Actual', CKC.white], ['latAccDes', 'Commanded', CKC.magenta]] },
  { id: 'torque', name: 'Driver torque', unit: '', zero: true, height: 80, series: [
    ['torque', 'Torque', CKC.amber, { fill: true }]] },
  { id: 'lead', name: 'Lead distance', unit: 'm', min0: true, series: [
    ['leadD', 'Distance', CKC.white], ['leadV', 'Lead speed', CKC.cyan, { speed: true, axis: 'none' }]] },
];

function ckBuild() {
  if (CK.built) return;
  CK.built = true;
  document.getElementById('ck-ann').innerHTML = CK_ANN.map(([id, label]) =>
    `<div class="ck-ann" id="ck-ann-${id}">${label}</div>`).join('');
  document.getElementById('ck-charts').innerHTML = CK_CHARTS.map(c => `
    <div class="ck-chart">
      <div class="ck-chart-head"><span class="name">${c.name}</span>
        ${c.series.map(([k, label, col]) => `<span class="leg"><i style="background:${col}"></i>${label}<b id="ck-v-${c.id}-${k}">—</b></span>`).join('')}
      </div>
      <canvas id="ck-c-${c.id}" style="height:${c.height || ''}${c.height ? 'px' : ''}"></canvas>
    </div>`).join('');
  for (const c of CK_CHARTS) {
    const cv = document.getElementById(`ck-c-${c.id}`);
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
  }
  document.querySelectorAll('#ck-window button').forEach(b => b.addEventListener('click', () => {
    document.querySelectorAll('#ck-window button').forEach(x => x.classList.toggle('on', x === b));
    CK.windowS = Number(b.dataset.w);
    CK.chartsDirty = true;
  }));
  window.addEventListener('resize', () => { CK.chartsDirty = true; });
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
    } else if (id === 'gear') {
      info = true;
      text = 'GEAR ' + (L && L.gear ? ({ park: 'P', reverse: 'R', neutral: 'N', drive: 'D' }[L.gear] || L.gear.toUpperCase()) : '—');
    } else if (id === 'sla') {
      info = true;
      const mode = L && L.speedLimit && L.speedLimit.mode;
      text = 'LIMIT ' + ({ off: 'OFF', information: 'INFO', warning: 'WARN', assist: 'ASSIST' }[mode] || '—');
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
  ckDrawG(document.getElementById('ck-i-g'));
  ckDrawTraffic(document.getElementById('ck-i-lead'), dt);
  if (CK.chartsDirty) {
    CK.chartsDirty = false;
    for (const c of CK_CHARTS) ckDrawChart(c, document.getElementById(`ck-c-${c.id}`));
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
  if (ckNum(CK.shown.latAcc) && ckNum(CK.shown.a)) {
    CK.trail.push([CK.shown.latAcc, CK.shown.a]);
    if (CK.trail.length > 75) CK.trail.shift();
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

/* ---------- instrument 1: speed tape ---------- */

function ckDrawSpeed(cv) {
  if (!cv) return;
  const { ctx, w } = ckCtx(cv);
  const S = w, f = ckSpdF(), sh = CK.shown;
  const v = ckNum(sh.v) ? sh.v * f : null;
  const center = S / 2, px = S / 70;  // pixels per unit, about 70 units visible
  const x0 = S * 0.2, x1 = S * 0.6;
  const vc = v === null ? 0 : v;

  ctx.save();
  ctx.beginPath(); ctx.rect(x0, S * 0.1, x1 - x0, S * 0.8); ctx.clip();
  const g = ctx.createLinearGradient(x0, 0, x1, 0);
  g.addColorStop(0, '#121924'); g.addColorStop(1, '#0c1119');
  ctx.fillStyle = g; ctx.fillRect(x0, 0, x1 - x0, S);
  // over the limit: the barber pole
  if (ckNum(sh.vLimit)) {
    const yl = center - (sh.vLimit * f - vc) * px;
    ctx.save();
    ctx.beginPath(); ctx.rect(x1 - 8, 0, 8, Math.max(0, yl)); ctx.clip();
    for (let y = -20; y < yl + 20; y += 12) {
      ctx.fillStyle = CKC.red; ctx.beginPath();
      ctx.moveTo(x1 - 8, y); ctx.lineTo(x1, y - 6); ctx.lineTo(x1, y); ctx.lineTo(x1 - 8, y + 6); ctx.fill();
    }
    ctx.restore();
  }
  // ticks
  const lo = Math.floor((vc - 40) / 5) * 5, hi = vc + 40;
  for (let u = Math.max(0, lo); u <= hi; u += 5) {
    const y = center - (u - vc) * px;
    const major = u % 10 === 0;
    ctx.strokeStyle = major ? '#c9d2de' : '#58626f'; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(x1 - (major ? 16 : 9), y); ctx.lineTo(x1 - 1, y); ctx.stroke();
    if (major) ckText(ctx, String(u), x1 - 22, y, { size: S * 0.042, color: '#8994a3', align: 'right' });
  }
  // speed trend: where the speed will be in 6 s at this acceleration
  if (ckNum(sh.a) && v !== null && Math.abs(sh.a) > 0.05) {
    const yt = center - sh.a * 6 * f * px;
    ctx.strokeStyle = CKC.green; ctx.lineWidth = 2.5;
    ctx.beginPath(); ctx.moveTo(x1 - 4, center); ctx.lineTo(x1 - 4, yt); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(x1 - 9, yt + (sh.a > 0 ? 6 : -6)); ctx.lineTo(x1 - 4, yt); ctx.lineTo(x1 + 1, yt + (sh.a > 0 ? 6 : -6)); ctx.stroke();
  }
  ctx.restore();

  // tape frame
  ctx.strokeStyle = '#2b3442'; ctx.lineWidth = 1; ctx.strokeRect(x0 + 0.5, S * 0.1 + 0.5, x1 - x0 - 1, S * 0.8 - 1);

  // targets: a marker beside the tape and a line across it, hollow and pinned to the edge when off the scale
  const bug = (val, color, filled) => {
    if (!ckNum(val)) return;
    let y = center - (val * f - vc) * px;
    const clipped = y < S * 0.1 || y > S * 0.9;
    y = Math.min(Math.max(y, S * 0.1), S * 0.9);
    if (!clipped) {
      ctx.globalAlpha = 0.55; ctx.strokeStyle = color; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x1, y); ctx.stroke();
      ctx.globalAlpha = 1;
    }
    const m = S * 0.035;
    ctx.fillStyle = color; ctx.strokeStyle = color; ctx.lineWidth = 2.5;
    ctx.beginPath(); ctx.moveTo(x1 + 2, y); ctx.lineTo(x1 + 2 + m * 1.4, y - m); ctx.lineTo(x1 + 2 + m * 1.4, y + m); ctx.closePath();
    if (filled && !clipped) ctx.fill(); else ctx.stroke();
  };
  bug(sh.vTarget, CKC.green, false);
  bug(sh.vLimit, CKC.magenta, true);
  if (ckNum(sh.vSet) && sh.vSet > 0) bug(sh.vSet, CKC.cyan, true);

  // current speed box
  const bh = S * 0.11, bx = x0 + S * 0.03, bw = x1 - bx - 12;
  ctx.fillStyle = '#000'; ctx.strokeStyle = CKC.white; ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(bx, center - bh / 2); ctx.lineTo(bx + bw, center - bh / 2); ctx.lineTo(bx + bw + 9, center);
  ctx.lineTo(bx + bw, center + bh / 2); ctx.lineTo(bx, center + bh / 2); ctx.closePath(); ctx.fill(); ctx.stroke();
  ckText(ctx, v === null ? '---' : String(Math.round(v)), bx + bw / 2 + 2, center + 1, { size: S * 0.075, weight: 700 });

  // header: the unit; under the tape: the target values in the colors of their markers
  ckText(ctx, ckSpdU().toUpperCase(), x0, S * 0.055, { size: S * 0.042, color: CKC.dim, align: 'left' });
  const val = (x, ok = true) => (ckNum(x) && ok ? String(Math.round(x * f)) : '---');
  const row = [['SET', val(sh.vSet, sh.vSet > 0), CKC.cyan], ['LIM', val(sh.vLimit), CKC.magenta], ['TGT', val(sh.vTarget), CKC.green]];
  row.forEach(([k, t, c], i) => {
    const cx = S * (0.13 + i * 0.29);
    ckText(ctx, k, cx, S * 0.955, { size: S * 0.036, color: CKC.dim, align: 'right' });
    ckText(ctx, t, cx + S * 0.015, S * 0.955, { size: S * 0.05, color: c, align: 'left', weight: 700 });
  });

  // the speed limit signs: the limit in use is the big one, the other source is below it
  const sl = (CK.live && CK.live.speedLimit) || {};
  const main = sl.source === 'map' ? 'map' : 'car', other = main === 'map' ? 'car' : 'map';
  const sx = S * 0.81;
  const sign = (src, sy, r, used) => {
    const lim = ckNum(sl[src]) ? Math.round(sl[src] * f) : null;
    ctx.globalAlpha = lim === null ? 0.25 : used ? 1 : 0.75;
    ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(sx, sy, r, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = '#e0242a'; ctx.lineWidth = r * 0.22; ctx.beginPath(); ctx.arc(sx, sy, r * 0.86, 0, Math.PI * 2); ctx.stroke();
    ckText(ctx, lim === null ? '--' : String(lim), sx, sy + 1, { size: r * (lim !== null && lim >= 100 ? 0.72 : 0.9), color: '#111', weight: 800 });
    ctx.globalAlpha = 1;
    ckText(ctx, src.toUpperCase(), sx, sy + r + S * 0.035, { size: S * 0.038, color: used ? CKC.magenta : CKC.dim });
  };
  sign(main, S * 0.29, S * 0.13, sl.source === main);
  sign(other, S * 0.58, S * 0.08, false);
  const ex = ckNum(sl.offset) && Math.round(sl.offset * f) ? `${sl.offset > 0 ? '+' : ''}${Math.round(sl.offset * f)}` : '';
  ckText(ctx, ex, sx, S * 0.125, { size: S * 0.038, color: CKC.dim });
}

/* ---------- instrument 2: steering ---------- */

function ckDrawSteer(cv) {
  if (!cv) return;
  const { ctx, w } = ckCtx(cv);
  const S = w, sh = CK.shown, L = CK.live;
  const cx = S / 2, cy = S * 0.52, R = S * 0.4;
  const act = ckNum(sh.steer) ? sh.steer : null, des = ckNum(sh.steerDes) ? sh.steerDes : null;
  const need = Math.max(Math.abs(act || 0), Math.abs(des || 0)) * 1.15;
  const range = [30, 90, 180, 360, 540].find(x => x >= need) || 540;
  CK.steerRange += (range - CK.steerRange) * 0.1;
  const sweep = 120 * Math.PI / 180;  // each side of straight up
  const needleAngle = deg => -Math.PI / 2 + Math.max(-1, Math.min(1, -deg / CK.steerRange)) * sweep;  // left (positive) is to the left

  // scale
  ctx.lineWidth = 2; ctx.strokeStyle = '#3a4554';
  ctx.beginPath(); ctx.arc(cx, cy, R, -Math.PI / 2 - sweep, -Math.PI / 2 + sweep); ctx.stroke();
  for (let i = -6; i <= 6; i++) {
    const a = -Math.PI / 2 + i / 6 * sweep;
    const big = i % 3 === 0;
    ctx.strokeStyle = big ? '#aab4c1' : '#4a5563'; ctx.lineWidth = big ? 2 : 1.2;
    ctx.beginPath(); ctx.moveTo(cx + Math.cos(a) * R, cy + Math.sin(a) * R);
    ctx.lineTo(cx + Math.cos(a) * (R - (big ? 10 : 6)), cy + Math.sin(a) * (R - (big ? 10 : 6))); ctx.stroke();
    if (big && i !== 0) {
      ckText(ctx, String(Math.round(Math.abs(i) / 6 * CK.steerRange)), cx + Math.cos(a) * (R + 12), cy + Math.sin(a) * (R + 12), { size: S * 0.036, color: CKC.dim });
    }
  }
  // commanded bug and actual pointer
  const marker = (deg, color, filled, inset) => {
    const a = needleAngle(deg), rr = R - inset;
    ctx.save(); ctx.translate(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr); ctx.rotate(a + Math.PI / 2);
    ctx.fillStyle = color; ctx.strokeStyle = color; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(-7, 12); ctx.lineTo(7, 12); ctx.closePath();  // tip on the arc
    if (filled) ctx.fill(); else ctx.stroke();
    ctx.restore();
  };
  if (des !== null) marker(des, CKC.magenta, false, 3);
  if (act !== null) marker(act, CKC.white, true, 3);

  // the wheel itself, turned by the real angle
  const wr = R * 0.62;
  ctx.save(); ctx.translate(cx, cy); ctx.rotate(-(act || 0) * Math.PI / 180);
  const rim = ctx.createLinearGradient(0, -wr, 0, wr);
  rim.addColorStop(0, '#4a5262'); rim.addColorStop(0.5, '#262c36'); rim.addColorStop(1, '#3a4150');
  ctx.strokeStyle = rim; ctx.lineWidth = wr * 0.2;
  ctx.beginPath(); ctx.arc(0, 0, wr, 0, Math.PI * 2); ctx.stroke();
  ctx.strokeStyle = 'rgba(255,255,255,0.08)'; ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.arc(0, 0, wr + wr * 0.08, Math.PI * 1.1, Math.PI * 1.9); ctx.stroke();
  ctx.fillStyle = '#2b313c';
  for (const a of [Math.PI / 2, Math.PI * 0.05, Math.PI * 0.95]) {  // three spokes, like the Model S wheel
    ctx.save(); ctx.rotate(a);
    ctx.beginPath(); ctx.roundRect(0, -wr * 0.09, wr * 0.92, wr * 0.18, 4); ctx.fill();
    ctx.restore();
  }
  const hub = ctx.createRadialGradient(-4, -4, 2, 0, 0, wr * 0.32);
  hub.addColorStop(0, '#3d4552'); hub.addColorStop(1, '#171b21');
  ctx.fillStyle = hub; ctx.beginPath(); ctx.arc(0, 0, wr * 0.3, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = ckFlag(L ? L.flags : 0, 'lat') ? CKC.green : '#4a5262';
  ctx.beginPath(); ctx.arc(0, -wr * 0.12, wr * 0.06, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#e04040'; ctx.fillRect(-3, -wr * 1.1, 6, wr * 0.2);  // top-dead-centre marker
  ctx.restore();

  // readouts
  const lat = ckFlag(L ? L.flags : 0, 'lat');
  ckText(ctx, lat ? 'LAT ACTIVE' : 'MANUAL', cx, S * 0.06, { size: S * 0.045, color: lat ? CKC.green : CKC.dim, weight: 700 });
  ckText(ctx, act === null ? '---°' : `${act.toFixed(1)}°`, cx - S * 0.2, S * 0.83, { size: S * 0.06, weight: 700 });
  ckText(ctx, des === null ? 'CMD ---' : `CMD ${des.toFixed(1)}°`, cx + S * 0.2, S * 0.83, { size: S * 0.045, color: CKC.magenta });
  // driver torque bar
  const tq = ckNum(sh.torque) ? sh.torque : 0;
  const bw = S * 0.7, bx = cx - bw / 2, by = S * 0.91;
  ctx.fillStyle = '#121822'; ctx.fillRect(bx, by, bw, 7);
  const scale = Math.max(3, Math.abs(tq) * 1.2);
  const tw = Math.max(-1, Math.min(1, -tq / scale)) * bw / 2;  // left torque grows left
  ctx.fillStyle = ckFlag(L ? L.flags : 0, 'override') ? CKC.amber : '#8b96a5';
  ctx.fillRect(cx + Math.min(0, tw), by, Math.abs(tw), 7);
  ctx.fillStyle = '#5a6472'; ctx.fillRect(cx - 1, by - 3, 2, 13);
  ckText(ctx, 'DRIVER TORQUE', cx, by - 9, { size: S * 0.03, color: CKC.dim });
}

/* ---------- instrument 3: G-meter ---------- */

function ckDrawG(cv) {
  if (!cv) return;
  const { ctx, w } = ckCtx(cv);
  const S = w, sh = CK.shown;
  const cx = S / 2, cy = S / 2, R = S * 0.38, MAX = 4;  // m/s² at the outer ring
  const pos = (lat, lon) => {
    const x = Math.max(-MAX, Math.min(MAX, -lat)), y = Math.max(-MAX, Math.min(MAX, lon));
    return [cx + x / MAX * R, cy - y / MAX * R];
  };
  for (let i = 1; i <= MAX; i++) {
    ctx.strokeStyle = i === MAX ? '#3a4554' : '#1f2833'; ctx.lineWidth = i === MAX ? 2 : 1;
    ctx.setLineDash(i === MAX ? [] : [3, 4]);
    ctx.beginPath(); ctx.arc(cx, cy, R * i / MAX, 0, Math.PI * 2); ctx.stroke();
  }
  ctx.setLineDash([]);
  ctx.strokeStyle = '#1f2833'; ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(cx - R, cy); ctx.lineTo(cx + R, cy); ctx.moveTo(cx, cy - R); ctx.lineTo(cx, cy + R); ctx.stroke();
  ckText(ctx, 'ACCEL', cx, cy - R - S * 0.045, { size: S * 0.034, color: CKC.dim });
  ckText(ctx, 'BRAKE', cx, cy + R + S * 0.045, { size: S * 0.034, color: CKC.dim });
  ckText(ctx, 'L', cx - R - S * 0.04, cy, { size: S * 0.034, color: CKC.dim });
  ckText(ctx, 'R', cx + R + S * 0.04, cy, { size: S * 0.034, color: CKC.dim });
  for (let i = 1; i < MAX; i++) ckText(ctx, `${(i / 9.81).toFixed(1)}g`, cx + R * i / MAX * 0.72 + 2, cy - R * i / MAX * 0.72 - 2, { size: S * 0.027, color: '#3d4856', align: 'left' });

  // trail of the last couple of seconds
  CK.trail.forEach(([lat, lon], i) => {
    const [x, y] = pos(lat, lon);
    ctx.fillStyle = `rgba(56,211,255,${(i / CK.trail.length) * 0.35})`;
    ctx.beginPath(); ctx.arc(x, y, 2.2, 0, Math.PI * 2); ctx.fill();
  });
  if (ckNum(sh.latAccDes)) {
    const [x, y] = pos(sh.latAccDes, ckNum(sh.aTarget) ? sh.aTarget : 0);
    ctx.strokeStyle = CKC.magenta; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(x, y, 8, 0, Math.PI * 2); ctx.stroke();
  }
  if (ckNum(sh.latAcc) && ckNum(sh.a)) {
    const [x, y] = pos(sh.latAcc, sh.a);
    const mag = Math.hypot(sh.latAcc, sh.a);
    const col = mag > 3 ? CKC.red : mag > 2 ? CKC.amber : CKC.white;
    ctx.shadowColor = col; ctx.shadowBlur = 12;
    ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x, y, 6, 0, Math.PI * 2); ctx.fill();
    ctx.shadowBlur = 0;
    ckText(ctx, `${(mag / 9.81).toFixed(2)} g`, S * 0.06, S * 0.06, { size: S * 0.05, align: 'left', weight: 700, color: col });
  }
  ckText(ctx, `LAT ${ckNum(sh.latAcc) ? sh.latAcc.toFixed(1) : '--'}`, S * 0.06, S * 0.94, { size: S * 0.038, align: 'left', color: CKC.dim });
  ckText(ctx, `LON ${ckNum(sh.a) ? sh.a.toFixed(1) : '--'}`, S * 0.94, S * 0.94, { size: S * 0.038, align: 'right', color: CKC.dim });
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
    const a0 = (start + (front ? i : list.length - 1 - i) * step + 1.4) * Math.PI / 180, a1 = a0 + (step - 2.8) * Math.PI / 180;
    ctx.beginPath(); ctx.arc(x, y, r1, a0, a1); ctx.arc(x, y, r0, a1, a0, true); ctx.closePath();
    if (z === 'off') {
      ctx.strokeStyle = '#3a4350'; ctx.lineWidth = 1; ctx.setLineDash([3, 3]); ctx.stroke(); ctx.setLineDash([]);
    } else {
      ctx.fillStyle = { near: CKC.red, mid: CKC.amber, far: CKC.cyan }[z] || '#1b2430'; ctx.fill();
    }
  });
}

// the car's own surroundings for the EICAS line, when openpilot shows no alert
function ckSurroundAlert(L) {
  const f = L.flags;
  for (const [bsm, blink, side] of [['bsmL', 'blinkerL', 'LEFT'], ['bsmR', 'blinkerR', 'RIGHT']]) {
    if (ckFlag(f, bsm) && ckFlag(f, blink)) return { status: 'userPrompt', text1: `BSM ${side} · LANE OCCUPIED`, text2: `Signalling ${side.toLowerCase()} with a car alongside` };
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
  const { ctx, w } = ckCtx(cv);
  const S = w, sh = CK.shown, L = CK.live, flags = L ? L.flags : 0;
  const top = S * 0.1, egoY = S * 0.8, laneW = S * 0.26, cx = S / 2;
  const lead = L && L.lead && L.lead.present ? L.lead : null;
  const dMax = lead && ckNum(lead.dRel) && lead.dRel > 75 ? 150 : 80;
  const yOf = d => egoY - S * 0.07 - Math.min(d, dMax) / dMax * (egoY - S * 0.07 - top);

  // road with scrolling lane marks
  const road = ctx.createLinearGradient(0, top, 0, S);
  road.addColorStop(0, '#0c1118'); road.addColorStop(1, '#141b25');
  ctx.fillStyle = road; ctx.fillRect(cx - laneW * 1.5, top - 10, laneW * 3, S);
  const v = ckNum(sh.v) ? sh.v : 0;
  CK.lane = (CK.lane + v * dt * (egoY - top) / dMax) % 24;
  ctx.strokeStyle = '#3c4757'; ctx.lineWidth = 2; ctx.setLineDash([12, 12]); ctx.lineDashOffset = -CK.lane;
  for (const x of [cx - laneW / 2, cx + laneW / 2]) { ctx.beginPath(); ctx.moveTo(x, top - 10); ctx.lineTo(x, S); ctx.stroke(); }
  ctx.setLineDash([]);
  ctx.strokeStyle = '#59636f';
  for (const x of [cx - laneW * 1.5, cx + laneW * 1.5]) { ctx.beginPath(); ctx.moveTo(x, top - 10); ctx.lineTo(x, S); ctx.stroke(); }
  // fade the far end
  const fade = ctx.createLinearGradient(0, top - 10, 0, top + S * 0.12);
  fade.addColorStop(0, CKC.face); fade.addColorStop(1, 'rgba(10,14,21,0)');
  ctx.fillStyle = fade; ctx.fillRect(0, top - 10, S, S * 0.13);

  // distance scale
  for (let d = 20; d < dMax; d += dMax > 100 ? 50 : 20) {
    const y = yOf(d);
    ctx.strokeStyle = '#26303d'; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(cx + laneW * 1.5, y); ctx.lineTo(cx + laneW * 1.5 + 6, y); ctx.stroke();
    ckText(ctx, `${d}`, cx + laneW * 1.5 + 9, y, { size: S * 0.032, color: '#4b5664', align: 'left' });
  }

  // blind spots: the zone beside and behind, with a car in it; red when the blinker points at it
  const bsm = (side, on, blink) => {
    if (!on) return;
    const x = cx + side * laneW, zw = laneW * 0.72, top = egoY - S * 0.07, zh = S * 0.21;
    const col = blink ? CKC.red : CKC.amber;
    ctx.fillStyle = blink ? 'rgba(255,69,69,0.28)' : 'rgba(255,178,31,0.24)';
    ctx.strokeStyle = col; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.roundRect(x - zw / 2, top, zw, zh, 8); ctx.fill(); ctx.stroke();
    ckCar(ctx, x, top + zh * 0.5, laneW * 0.38, S * 0.1, '#cfd7e2', col);
  };
  bsm(-1, ckFlag(flags, 'bsmL'), ckFlag(flags, 'blinkerL'));
  bsm(1, ckFlag(flags, 'bsmR'), ckFlag(flags, 'blinkerR'));

  // lead
  if (lead && ckNum(lead.dRel)) {
    const d = ckNum(sh.leadD) ? sh.leadD : lead.dRel;
    const y = yOf(d);
    const closing = ckNum(lead.vRel) && lead.vRel < -0.5;
    const ttc = closing ? d / -lead.vRel : Infinity;
    const col = ttc < 2.5 ? CKC.red : ttc < 5 ? CKC.amber : CKC.white;
    ctx.strokeStyle = col; ctx.globalAlpha = 0.5; ctx.setLineDash([2, 4]);
    ctx.beginPath(); ctx.moveTo(cx, egoY - S * 0.07); ctx.lineTo(cx, y + S * 0.06); ctx.stroke();
    ctx.setLineDash([]); ctx.globalAlpha = 1;
    ckCar(ctx, cx, y, laneW * 0.5, S * 0.11, lead.radar ? '#cfd7e2' : 'rgba(207,215,226,0.15)', col);
    const gap = v > 1 ? d / v : null;
    ckText(ctx, `${Math.round(d)} m`, S * 0.05, S * 0.06, { size: S * 0.055, align: 'left', weight: 700, color: col });
    ckText(ctx, gap === null ? '' : `${gap.toFixed(1)} s`, S * 0.95, S * 0.06, { size: S * 0.05, align: 'right', color: CKC.cyan });
    const dv = ckNum(lead.vRel) ? lead.vRel * ckSpdF() : null;
    ckText(ctx, dv === null ? '' : `ΔV ${dv > 0 ? '+' : ''}${dv.toFixed(0)}`, S * 0.95, S * 0.94, { size: S * 0.04, align: 'right', color: closing ? col : CKC.dim });
    ckText(ctx, lead.radar ? 'RADAR' : 'VISION', S * 0.05, S * 0.94, { size: S * 0.034, align: 'left', color: CKC.dim });
  } else {
    ckText(ctx, 'NO LEAD', cx, S * 0.32, { size: S * 0.045, color: '#3d4856', weight: 700 });
  }

  // parking sensor arcs round the ego car, only when slow or reversing
  const park = L && L.park;
  if (park && (v < 4 || L.gear === 'reverse')) {
    const cw = laneW * 0.52, ch = S * 0.13, r0 = cw * 0.74, r1 = cw * 0.92;
    ckParkArcs(ctx, park.front, cx, egoY - ch * 0.16, r0, r1, true);
    ckParkArcs(ctx, park.rear, cx, egoY + ch * 0.16, r0, r1, false);
  }

  // ego car and blinkers
  ckCar(ctx, cx, egoY, laneW * 0.52, S * 0.13, '#16324a', CKC.cyan);
  const blinkOn = Math.floor(performance.now() / 350) % 2 === 0;
  const arrow = (side) => {
    const x = cx + side * laneW * 0.48, y = egoY - S * 0.02;
    ctx.fillStyle = CKC.green; ctx.shadowColor = CKC.green; ctx.shadowBlur = 10;
    ctx.beginPath(); ctx.moveTo(x + side * 10, y); ctx.lineTo(x, y - 8); ctx.lineTo(x, y + 8); ctx.closePath(); ctx.fill();
    ctx.shadowBlur = 0;
  };
  if (blinkOn && ckFlag(flags, 'blinkerL')) arrow(-1);
  if (blinkOn && ckFlag(flags, 'blinkerR')) arrow(1);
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
    for (const s of def.series) { const el = document.getElementById(`ck-v-${def.id}-${s[0]}`); if (el) el.textContent = '—'; }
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
    el.textContent = v === null ? '—' : `${Math.abs(v) >= 100 ? v.toFixed(0) : v.toFixed(1)}${unit}`;
  }
}
