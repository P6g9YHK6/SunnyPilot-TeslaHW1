/* ============ VEHICLE ============ */
let vehicleData = null;      // /api/vehicle: manual selection state, used by the selector
let vehiclePlatforms = null;
let vehicleOverview = null;  // /api/vehicle/overview
let fingerprintDiag = null;

const VH_ICONS = {
  steer: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="2.2"/><path d="M3.8 10.5l6 1.2M20.2 10.5l-6 1.2M12 14.2V20.4"/>',
  speed: '<path d="M4.5 17a8.5 8.5 0 1 1 15 0"/><path d="M12 13l4.2-4.2"/><circle cx="12" cy="13" r="1.3"/>',
  shield: '<path d="M12 3l7.5 3v5.5c0 4.6-3.2 8.2-7.5 9.5-4.3-1.3-7.5-4.9-7.5-9.5V6z"/><path d="M8.8 12.2l2.2 2.2 4.4-4.6"/>',
  body: '<path d="M3 15.5h18M5 15.5l1.6-4.8A2.5 2.5 0 0 1 9 9h6a2.5 2.5 0 0 1 2.4 1.7l1.6 4.8"/><circle cx="7.5" cy="16.5" r="1.8"/><circle cx="16.5" cy="16.5" r="1.8"/>',
  chip: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3"/>',
  link: '<path d="M9.5 14.5l5-5"/><path d="M11 6.5l1.6-1.6a4 4 0 0 1 5.6 5.6L16.6 12M13 17.5l-1.6 1.6a4 4 0 0 1-5.6-5.6L7.4 12"/>',
  person: '<circle cx="12" cy="7.5" r="3.2"/><path d="M5.5 20c.6-3.8 3.2-6 6.5-6s5.9 2.2 6.5 6"/>',
  op: '<circle cx="12" cy="12" r="8.5"/><path d="M8 12h8M12 8v8"/>',
};
const VH_GROUP_ICON = { link: 'link', steering: 'steer', speed: 'speed', cabin: 'person', openpilot: 'op' };

/* only touch the DOM when the markup changed, so open details and animations survive the poll */
function vhSet(el, html) {
  if (el && el._vhHtml !== html) { el.innerHTML = html; el._vhHtml = html; }
}

function vhIcon(name, cls = '') {
  return `<svg class="vh-ico ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${VH_ICONS[name]}</svg>`;
}

/* side view of a generic saloon, drawn once; the wheels turn while driving */
const VH_CAR_SVG = `<svg class="vh-car" viewBox="0 0 240 90" aria-hidden="true">
  <defs><linearGradient id="vhBody" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="var(--surface4)"/><stop offset="1" stop-color="var(--surface2)"/></linearGradient></defs>
  <ellipse cx="120" cy="82" rx="104" ry="5" fill="rgba(0,0,0,0.35)"/>
  <path d="M14 62c0-8 4-12 14-14l34-6 26-18c6-4 12-6 20-6h40c10 0 16 3 22 9l16 15 26 4c9 2 14 6 14 14v6c0 3-2 5-5 5H19c-3 0-5-2-5-5z"
    fill="url(#vhBody)" stroke="var(--border-mid)" stroke-width="1.2"/>
  <path d="M94 26c5-4 10-6 17-6h17v21H72z" fill="var(--accent-dim)" stroke="var(--border-mid)"/>
  <path d="M133 20h15c8 0 13 2 18 7l12 14h-45z" fill="var(--accent-dim)" stroke="var(--border-mid)"/>
  <path d="M20 58h12" stroke="var(--orange)" stroke-width="3" stroke-linecap="round" opacity="0.8"/>
  <path d="M212 56h10" stroke="var(--red)" stroke-width="3" stroke-linecap="round" opacity="0.8"/>
  <g class="vh-wheel" style="transform-origin:62px 70px"><circle cx="62" cy="70" r="13" fill="#0b0e13" stroke="var(--border-mid)" stroke-width="2"/>
    <circle cx="62" cy="70" r="6" fill="none" stroke="var(--text-muted)" stroke-width="1.5"/><path d="M62 58v24M50 70h24" stroke="var(--text-muted)" stroke-width="1.2"/></g>
  <g class="vh-wheel" style="transform-origin:184px 70px"><circle cx="184" cy="70" r="13" fill="#0b0e13" stroke="var(--border-mid)" stroke-width="2"/>
    <circle cx="184" cy="70" r="6" fill="none" stroke="var(--text-muted)" stroke-width="1.5"/><path d="M184 58v24M172 70h24" stroke="var(--text-muted)" stroke-width="1.2"/></g>
</svg>`;

async function loadVehicle() {
  stopVehiclePoll();
  api('/api/vehicle').then(v => { vehicleData = v; renderVehicleList(); }).catch(() => {});
  api('/api/vehicle/platforms').then(p => { vehiclePlatforms = p; renderVehicleList(); }).catch(() => {});
  await refreshVehicleOverview();
  loadFingerprintDiagnostics();
  loadVehicleBody();
  // details inside the readiness groups: panda and ignition in Car link, calibration in Steering
  liveWatch('vh:health', '/api/health', 2000, (h, st) => { vhExtra.health = st === 200 ? h : null; vhRenderReadinessSoon(); });
  liveWatch('vh:cal', '/api/calibration', 2000, (c, st) => { vhExtra.cal = st === 200 ? c : null; vhRenderReadinessSoon(); });
  liveWatch('vh:ign', '/api/vehicle/ignition_diagnostics', 3000, (d, st) => { vhExtra.ign = st === 200 ? d : null; vhRenderReadinessSoon(); });
  liveWatch('vh:overview', '/api/vehicle/overview', 1500, (v, st) => {
    if (st !== 200 || !v) return;
    vehicleOverview = v;
    renderVehicleHero();
    renderReadiness();
    renderCapabilities();
    renderFingerprint();
  });
}

function stopVehiclePoll() {
  liveUnwatchPrefix('vh:');
}

const vhExtra = { health: null, cal: null, ign: null, timer: null };
function vhRenderReadinessSoon() {
  if (vhExtra.timer || !vehicleOverview) return;
  vhExtra.timer = setTimeout(() => { vhExtra.timer = null; renderReadiness(); }, 80);
}

async function refreshVehicleOverview() {
  if (document.hidden) return;
  try {
    vehicleOverview = await api('/api/vehicle/overview', { silent: true });
  } catch (e) {
    if (!vehicleOverview) vhSet(document.getElementById('vh-hero'), '<div class="vh-loading">Could not load the vehicle</div>');
    return;
  }
  renderVehicleHero();
  renderReadiness();
  renderCapabilities();
  renderFingerprint();
}

function vhSpeed(ms) { return fmtSpeed(ms); }

const VH_SOURCE = { fw: 'firmware', can: 'CAN fingerprint', fixed: 'manual selection' };

function renderVehicleHero() {
  const { profile: p, readiness: r, fingerprintLog: log } = vehicleOverview;
  const el = document.getElementById('vh-hero');
  const names = p.names || [];
  const title = p.known ? (names[0] || prettyFingerprint(p.platform)) : (p.manual ? (p.bundle && p.bundle.name) || 'Manual selection' : 'No car recognized yet');
  const badges = [];
  if (p.manual) badges.push(pill('info', 'Chosen by hand'));
  else if (p.known) badges.push(pill('ok', `Recognized${p.source ? ' from its ' + (VH_SOURCE[p.source] || p.source) : ''}`));
  else badges.push(pill('warn', 'Not recognized'));
  if (p.fuzzy) badges.push(pill('warn', 'Close match', 'Matched on part of the firmware only'));
  if (p.dashcamOnly) badges.push(pill('bad', 'Dashcam only'));
  const facts = [];
  if (p.known) facts.push(['Platform', `<code>${escHtml(p.platform)}</code>`]);
  facts.push(['VIN', p.vin && !/^0+$/.test(p.vin) ? `<code>${escHtml(p.vin)}</code>` : '<span class="dim">not reported by this car</span>']);
  if (p.ecus) facts.push(['ECUs', `${p.ecus.length} answered`]);
  if (log && log.fw_query_time_ms) facts.push(['Query time', `${log.fw_query_time_ms} ms`]);
  if (names.length > 1) facts.push(['Also covers', names.slice(1).map(escHtml).join('<br>')]);

  const verdict = {
    ready: ['Ready to engage', 'ok'], parked: ['Parked', 'idle'], attention: ['Needs attention', 'warn'], blocked: ['Blocked', 'bad'],
  }[r.verdict] || [NA, 'idle'];
  const c = r.counts;
  const total = Math.max(1, c.ok + c.warn + c.bad);
  const circ = 2 * Math.PI * 40;
  const seg = (n, off, cls) => n ? `<circle class="vh-ring-seg ${cls}" cx="50" cy="50" r="40" stroke-dasharray="${(n / total) * circ} ${circ}" stroke-dashoffset="${-off / total * circ}"/>` : '';
  const ring = `<svg class="vh-ring" viewBox="0 0 100 100"><circle class="vh-ring-bg" cx="50" cy="50" r="40"/>
    ${seg(c.ok, 0, 'ok')}${seg(c.warn, c.ok, 'warn')}${seg(c.bad, c.ok + c.warn, 'bad')}</svg>`;

  const buttons = (p.manual
    ? '<button type="button" class="btn btn-sm" onclick="openVehicleSelector()">Change</button><button type="button" class="btn btn-sm" onclick="removeVehicleSelection()">Back to recognizing it</button>'
    : `<button type="button" class="btn btn-sm" onclick="openVehicleSelector()">${p.known ? 'Choose by hand' : 'Choose the car'}</button>`);

  el.className = 'vh-hero' + (r.onroad ? ' driving' : '');
  vhSet(el, `
    <div class="vh-hero-car">${VH_CAR_SVG}</div>
    <div class="vh-hero-main">
      <div class="vh-make">${escHtml(p.make || '')}</div>
      <div class="vh-name">${escHtml(title)}</div>
      <div class="vh-badges">${badges.join('')}</div>
      <div class="vh-facts">${facts.map(([k, v]) => `<div><span>${k}</span><b>${v}</b></div>`).join('')}</div>
      <div class="vh-actions">${buttons}</div>
    </div>
    <div class="vh-verdict ${verdict[1]}">
      <div class="vh-ring-wrap">${ring}<div class="vh-ring-label"><b>${c.bad || c.warn || c.ok}</b><span>${c.bad ? 'blocking' : c.warn ? 'to check' : 'checks ok'}</span></div></div>
      <div class="vh-verdict-text">${verdict[0]}</div>
      <div class="vh-verdict-sub">${r.onroad ? 'live from the car' : 'live checks start with the car'}</div>
    </div>`);
}

function renderReadiness() {
  const r = vehicleOverview.readiness;
  const live = document.getElementById('vh-live');
  live.innerHTML = r.onroad ? '<span class="stamp-live">Live</span>' : 'Live checks start with the car';
  const order = { bad: 0, warn: 1, info: 2, ok: 3, idle: 4 };
  const extra = { link: vhLinkDetails(), steering: vhCalDetails() };
  const box = document.getElementById('vh-ready');
  const open = new Set([...box.querySelectorAll('details[open]')].map(d => d.dataset.key));
  vhSet(box, r.groups.map(g => {
    const worst = g.checks.reduce((w, c) => (order[c.status] < order[w] ? c.status : w), 'idle');
    const head = worst === 'idle' && g.checks.some(c => c.status === 'ok') ? 'ok' : worst;
    const word = { ok: 'Ready', warn: 'Check', bad: 'Blocking', info: 'Info', idle: 'Waits for the car' }[head];
    const more = extra[g.id];
    return `<div class="vh-group ${head}">
      <div class="vh-group-head">${vhIcon(VH_GROUP_ICON[g.id] || 'op')}<span>${escHtml(g.title)}</span>${pill(head, word)}</div>
      ${g.checks.map(c => `<div class="vh-check ${c.status}">
        <i class="vh-dot ${c.status}"></i><span class="vh-check-label">${escHtml(c.label)}</span>
        <span class="vh-check-value">${escHtml(c.value || '')}</span>
        ${c.hint && c.status !== 'ok' ? `<div class="vh-check-hint">${escHtml(c.hint)}</div>` : ''}
      </div>`).join('')}
      ${more ? `<details class="c-more" data-key="${g.id}"><summary>${more[0]}</summary><div class="c-more-body">${more[1]}</div></details>` : ''}
    </div>`;
  }).join(''));
  box.querySelectorAll('details[data-key]').forEach(d => { if (open.has(d.dataset.key)) d.open = true; });
}

// Car link details: the panda, and how openpilot decides the car is on (ignition)
function vhLinkDetails() {
  const h = vhExtra.health, ig = vhExtra.ign;
  if (!h && !ig) return null;
  let html = '';
  (h?.pandas || []).forEach((p, i) => {
    html += `<div class="kv-h">${h.pandas.length > 1 ? `Panda ${i + 1}` : 'Panda'}</div>`
      + kvText('Type', p.type) + kvText('Harness', p.harness)
      + kv('Safety mode', `<code>${escHtml(p.safety_model)}</code> <span class="muted">param ${escHtml(p.safety_param)}</span>`)
      + kv('Controls allowed', `${p.controls_allowed ? pill('ok', 'Yes') : pill('idle', 'No')} <span class="muted">steering ${fmtYesNo(p.controls_allowed_lateral)}, speed ${fmtYesNo(p.controls_allowed_longitudinal)}</span>`)
      + kvText('Ignition', `wire ${fmtYesNo(p.ignition_line)}, CAN ${fmtYesNo(p.ignition_can)}`)
      + kvText('Power', `${p.voltage_v} V, ${p.current_a} A`)
      + kvText('Fan', `${p.fan_power}%`) + kvText('Up for', fmtDuration(p.uptime_s))
      + kv('Blocked by safety', `${p.safety_tx_blocked} sent, ${p.safety_rx_invalid} received`)
      + kv('Faults', p.faults.length ? p.faults.map(f => pill('bad', f)).join(' ') : 'None')
      + kvText('Other behaviour', p.alternative_experience_flags.join(', ') || 'None');
  });
  if (h?.mads) {
    const m = h.mads;
    html += '<div class="kv-h">Steering engagement (MADS)</div>'
      + kvText('Setting', m.setting_on ? 'On' : 'Off') + kvText('Engage with cruise', fmtYesNo(m.unified_engagement))
      + kvText('Stalk button', fmtYesNo(m.stalk_toggle))
      + kvText('On the brake', ['Stay active', 'Pause', 'Turn off'][m.steering_mode] ?? m.steering_mode);
  }
  if (ig) html += '<div class="kv-h">How openpilot sees the car on</div>' + vhIgnitionStepper(ig);
  return ['Panda and ignition', html];
}

// Steering details: the camera calibration
function vhCalDetails() {
  const c = vhExtra.cal;
  if (!c || c.error) return ['Calibration', '<div class="c-text">Calibration shows up once openpilot has run with the car on.</div>'];
  const tone = c.status === 'calibrated' ? 'ok' : 'warn';
  return ['Calibration', kv('State', pill(tone, humanizeJs(c.status || 'unknown')))
    + (c.percent != null && c.status !== 'calibrated' ? kv('Progress', `${fmtPct(c.percent)} <span class="bar" style="width:90px"><i style="width:${c.percent}%"></i></span>`) : '')
    + kvText('Pitch', fmtDeg(c.pitch, { rad: true, digits: 2 })) + kvText('Roll', fmtDeg(c.roll, { rad: true, digits: 2 }))
    + kvText('Yaw', fmtDeg(c.yaw, { rad: true, digits: 2 })) + kvText('Valid blocks', c.valid_blocks)];
}

function vhChips(list, cls = '') {
  return list && list.length ? list.map(f => `<span class="vh-chip ${cls}">${escHtml(f)}</span>`).join('') : '<span class="dim">None</span>';
}

function renderCapabilities() {
  const p = vehicleOverview.profile;
  const el = document.getElementById('vh-caps');
  if (!p.known) {
    vhSet(el, '<div class="vh-empty">Capabilities show up once the car has been recognized: turn the car on with the device connected.</div>');
    return;
  }
  const st = p.steering, lg = p.longitudinal, sf = p.safety, b = p.body;
  const row = (k, v) => `<div class="vh-cap-row"><span>${k}</span><b>${v}</b></div>`;
  const yes = v => v ? 'yes' : 'no';
  const tiles = [
    ['steer', 'Steering', st.type === 'angle' ? 'Angle control' : st.type === 'torque' ? 'Torque control' : humanizeJs(st.type), [
      row('Steers from', st.minSpeed > 0.5 ? vhSpeed(st.minSpeed) : 'standstill'),
      row('At standstill', yes(st.atStandstill)),
      st.lateralTuning ? row('Tuning', escHtml(humanizeJs(st.lateralTuning))) : '',
      st.maxLatAccel ? row('Max lateral accel', `${st.maxLatAccel.toFixed(1)} m/s²`) : '',
      st.actuatorDelay ? row('Actuator delay', `${(st.actuatorDelay * 1000).toFixed(0)} ms`) : '',
      st.nnlc ? row('Neural lateral model', escHtml(st.nnlc)) : '',
    ]],
    ['speed', 'Speed control', lg.openpilot ? 'openpilot' : "Car's cruise control", [
      row('openpilot longitudinal', lg.openpilot ? 'on' : (lg.alphaAvailable ? 'available (alpha)' : 'not available')),
      row('Engages from', lg.minEnableSpeed > 0.5 ? vhSpeed(lg.minEnableSpeed) : 'standstill'),
      row('Stop and go', yes(lg.autoResumeSng)),
      row('Radar', lg.radarUnavailable ? 'not used' : 'yes'),
      row('Cruise buttons by openpilot', yes(lg.icbmAvailable)),
    ]],
    ['shield', 'Safety', (sf.models || []).map(humanizeJs).join(' + ') || NA, [
      row('Safety param', sf.param != null ? sf.param : NA),
      row('sunnypilot param', sf.spParam != null ? sf.spParam : NA),
      `<div class="vh-cap-chips">${vhChips(p.flags.safety, 'shield')}</div>`,
    ]],
    ['body', 'Vehicle', b.mass ? `${Math.round(b.mass)} kg` : (b.wheelbase ? `${b.wheelbase.toFixed(2)} m wheelbase` : NA), [
      b.mass ? row('Wheelbase', b.wheelbase ? `${b.wheelbase.toFixed(2)} m` : NA) : '',
      row('Steer ratio', b.steerRatio ? b.steerRatio.toFixed(1) : NA),
      row('Centre of mass', b.centerToFront && b.wheelbase ? `${Math.round(b.centerToFront / b.wheelbase * 100)}% back` : NA),
      row('Transmission', escHtml(humanizeJs(b.transmission) || NA)),
      row('Device connects at', escHtml(({ fwdCamera: 'Forward camera', gateway: 'Gateway' })[b.network] || humanizeJs(b.network) || NA)),
    ]],
    ['chip', 'Car-specific features', `${p.flags.car.length + p.flags.sunnypilot.length} active`, [
      `<div class="vh-cap-sub">opendbc</div><div class="vh-cap-chips">${vhChips(p.flags.car)}</div>`,
      `<div class="vh-cap-sub">sunnypilot</div><div class="vh-cap-chips">${vhChips(p.flags.sunnypilot, 'accent')}</div>`,
    ]],
  ];
  vhSet(el, tiles.map(([ico, t, main, rows]) => `<div class="vh-cap">
    <div class="vh-cap-head">${vhIcon(ico)}<div><div class="vh-cap-title">${t}</div><div class="vh-cap-main">${escHtml(String(main))}</div></div></div>
    ${rows.join('')}</div>`).join(''));
}

const VH_ACRONYMS = new Set(['eps', 'abs', 'esp', 'ecu', 'adas', 'acc', 'can', 'mads', 'obd', 'srs', 'hvac', 'bms', 'vsa', 'hud']);

function humanizeJs(s) {
  if (!s) return '';
  const t = String(s).replace(/_/g, ' ').replace(/([a-z0-9])([A-Z])/g, '$1 $2').toLowerCase()
    .split(' ').map(w => VH_ACRONYMS.has(w) || /^hw\d$/.test(w) ? w.toUpperCase() : w).join(' ');
  return t.charAt(0).toUpperCase() + t.slice(1);
}

async function loadFingerprintDiagnostics() {
  try {
    fingerprintDiag = await api('/api/vehicle/fingerprint_diagnostics', { silent: true });
  } catch (e) {
    fingerprintDiag = null;
  }
  renderFingerprint();
}

const FP_STEPS = [
  { num: 1, title: 'Manual choice', what: 'A car picked by hand on this page wins over everything.' },
  { num: 2, title: 'Saved from last boot', what: 'The car found on an earlier boot, when nothing changed.' },
  { num: 3, title: 'Firmware query', what: 'The device asks the ECUs for their firmware versions and looks them up.' },
  { num: 4, title: 'CAN fingerprint', what: 'Which messages the car sends, compared with every known car.' },
];

function renderFingerprint() {
  const el = document.getElementById('vh-fp');
  if (!el || !vehicleOverview) return;
  const p = vehicleOverview.profile;
  const tree = (fingerprintDiag && fingerprintDiag.decision_tree) || [];
  const byNum = Object.fromEntries(tree.map(b => [b.num, b]));
  const stepper = FP_STEPS.map(s => {
    const b = byNum[s.num];
    const st = b ? b.status : 'pending';
    const label = { winner: 'Decided here', skipped: 'Skipped', overridden: 'Not needed', failed: 'No match' }[st] || 'Not run';
    return `<div class="vh-step ${st}">
      <div class="vh-step-node">${st === 'winner' ? '✓' : st === 'failed' ? '✕' : s.num}</div>
      <div class="vh-step-title">${s.title}</div>
      <div class="vh-step-state">${label}</div>
      <div class="vh-step-what">${st === 'winner' && p.platform ? `Matched <code>${escHtml(p.platform)}</code>` : st === 'failed' ? 'No known car matched' : st === 'overridden' ? 'An earlier step already found the car' : s.what}</div>
    </div>`;
  }).join('<div class="vh-step-line"></div>');

  let summary;
  if (!p.known) summary = 'No car recognized. If the car is on and connected, the harness or the car may not be supported: choose it by hand above or check the CAN link checks.';
  else if (p.manual) summary = 'This car was chosen by hand, so recognition was skipped. Go back to recognizing it if the car is supported.';
  else summary = `Recognized from its ${VH_SOURCE[p.source] || p.source || 'data'}${p.fuzzy ? ' with a fuzzy match (close but not exact firmware): if anything behaves oddly, report the firmware below' : ', exact match'}.`;

  const ecus = p.ecus || [];
  const ecuTable = ecus.length ? `<details class="vh-ecus"><summary>Firmware of ${ecus.length} ECU${ecus.length === 1 ? '' : 's'}</summary>
    <table><thead><tr><th>ECU</th><th>Address</th><th>Bus</th><th>Firmware</th></tr></thead><tbody>
    ${ecus.map(e => `<tr class="${e.logging ? 'dim' : ''}"><td>${escHtml(humanizeJs(e.ecu))}</td>
      <td><code>0x${e.address.toString(16).toUpperCase()}${e.subAddress ? ' / 0x' + e.subAddress.toString(16).toUpperCase() : ''}</code></td>
      <td>${e.bus}</td><td><code class="vh-fw">${escHtml(e.fwVersion)}</code>${e.logging ? ' <span class="vh-chip">logged only</span>' : ''}</td></tr>`).join('')}
    </tbody></table></details>` : '';

  vhSet(el, `<div class="vh-stepper">${stepper}</div><div class="vh-fp-summary">${escHtml(summary)}</div>${ecuTable}`);
}

const IGN_STEPS = { 1: 'Panda connected', 2: 'Ignition seen', 3: 'Car talking on CAN', 4: 'Ready to start' };

function vhIgnitionStepper(d) {
  const steps = (d.decision_tree || []).map(b => {
    const st = b.status;
    const tone = st === 'completed' || st === 'winner' ? 'ok' : st === 'failed' ? 'bad' : 'idle';
    const word = { completed: 'Passed', winner: 'Decided here', failed: 'Not yet', skipped: 'Waiting', overridden: 'Not needed' }[st] || humanizeJs(st);
    const det = Object.entries(b.details || {}).map(([k, v]) => kvText(humanizeJs(k), v === null || v === undefined ? null : Array.isArray(v) ? v.join(', ') : typeof v === 'boolean' ? fmtYesNo(v) : String(v))).join('');
    return `<li class="ign-step ${tone}"><div class="ign-head"><b>${b.num}. ${escHtml(IGN_STEPS[b.num] || `Step ${b.num}`)}</b>${pill(tone, word)}</div>
      <div class="c-text">${escHtml(b.result || '')}</div>${det ? `<div class="ign-det">${det}</div>` : ''}</li>`;
  }).join('');
  const sc = d.startup_conditions || {};
  const cond = [['thermal', 'Temperature'], ['space', 'Free space'], ['terms', 'Terms accepted'], ['offroad', 'Not forced offroad'], ['panda', 'Panda']]
    .filter(([k]) => sc[k]).map(([k, label]) => pill(sc[k].blocking ? 'bad' : 'ok', label + (k === 'space' && sc[k].free_pct != null ? ` ${fmtPct(sc[k].free_pct)}` : ''))).join(' ');
  return `<ol class="ign-steps">${steps}</ol>${cond ? `<div class="kv"><span class="kv-l">Startup conditions</span><span class="kv-v">${cond}</span></div>` : ''}`;
}

function renderVehicleList() {
  const container = document.getElementById('vehicle-list');
  if (!container) return;
  if (!vehiclePlatforms) { container.innerHTML = skeleton(6); return; }
  const query = (document.getElementById('vehicle-search')?.value || '').toLowerCase();
  const makes = {};
  Object.entries(vehiclePlatforms).forEach(([name, data]) => {
    if (query && !name.toLowerCase().includes(query) && !(data.make || '').toLowerCase().includes(query) && !(data.model || '').toLowerCase().includes(query)) return;
    (makes[data.make || 'Other'] ||= []).push({ name, ...data });
  });
  const current = vehicleData?.platform_bundle?.name;
  const html = Object.keys(makes).sort().map(make => `<div class="vehicle-make-group"><div class="vehicle-make-header">${escHtml(make)}</div>
    ${makes[make].map(p => `<button type="button" class="vehicle-item ${p.name === current ? 'current' : ''}" data-name="${escHtml(p.name)}" onclick="selectVehicle(this.dataset.name)">
      <span class="vehicle-item-name">${escHtml(p.name)}</span>
      <span class="vehicle-item-meta">${escHtml((p.year || []).join(', '))}${p.package ? ' · ' + escHtml(p.package) : ''}</span>
      ${p.name === current ? pill('info', 'Current') : ''}
    </button>`).join('')}</div>`).join('');
  container.innerHTML = html || emptyNone('No car matches the search.');
}

const filterVehicles = debounce(() => renderVehicleList(), 200);

function openVehicleSelector() {
  showModal('Choose the car', `
    <p class="c-text">Only needed when the car is not recognized by itself. A car chosen here wins over recognition.</p>
    <label class="srch"><span aria-hidden="true">&#8981;</span><input type="search" id="vehicle-search" placeholder="Search by make or model" oninput="filterVehicles()" autocomplete="off"></label>
    <div class="vehicle-list" id="vehicle-list"></div>`, [{ label: 'Cancel', cls: '' }]);
  document.querySelector('#modal-container .modal-content')?.classList.add('modal-wide');
  renderVehicleList();
  if (!vehiclePlatforms) api('/api/vehicle/platforms').then(p => { vehiclePlatforms = p; renderVehicleList(); }).catch(() => {});
  setTimeout(() => document.getElementById('vehicle-search')?.focus(), 50);
}

function closeVehicleSelector() { closeModal(); }

async function selectVehicle(platformName) {
  const vehicle = vehiclePlatforms[platformName];
  if (!vehicle) return;

  const offroadMsg = APP.offroad ? 'It is used from the next time the car is turned on.'
    : 'It is used once the car is turned off and on again.';
  window._vhPick = platformName;
  showModal('Use this car?', `<p><b>${escHtml(platformName)}</b></p><p>${offroadMsg}</p>`, [
    { label: 'Cancel', cls: '' },
    { label: 'Use it', action: 'doSelectVehicle(window._vhPick)', cls: 'btn-primary' },
  ]);
}

async function doSelectVehicle(platformName) {
  try {
    await api('/api/vehicle/select', { method: 'POST', body: JSON.stringify({ platform: platformName }) });
    toast(`${platformName} chosen`, 'success');
    loadVehicle();
  } catch (e) {
    if (!e.cancelled) toast(`Could not choose the car: ${e.message}`, 'error');
  }
}

async function removeVehicleSelection() {
  showModal('Back to recognizing the car', '<p>Forget the car chosen by hand and let openpilot recognize it again?</p>', [
    { label: 'Cancel', cls: '' },
    { label: 'Forget the choice', action: 'doRemoveVehicleSelection()', cls: 'btn-danger' },
  ]);
}

async function doRemoveVehicleSelection() {
  try {
    await api('/api/vehicle/select', { method: 'DELETE' });
    toast('The car is recognized by itself again', 'success');
    loadVehicle();
  } catch (e) {
    if (!e.cancelled) toast(`Could not change it: ${e.message}`, 'error');
  }
}
