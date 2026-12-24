/* ============ VEHICLE: what the car reports about itself ============ */
/* /api/vehicle/body: live while the car is on, the last values (with their age) once it's off. Each card has its own
   container and only redraws when its markup changes, so the ride height buttons stay clickable while the pedals move. */
let vehicleBody = null;

const VHB_ICONS = {
  thermo: '<path d="M10 4.5a2 2 0 0 1 4 0v9.2a4 4 0 1 1-4 0z"/><path d="M12 9v7"/>',
  pedal: '<rect x="7" y="3.5" width="10" height="13" rx="2.5"/><path d="M9.5 7.5h5M9.5 10.5h5M12 16.5v4M8 20.5h8"/>',
  sonar: '<path d="M5 9a9.5 9.5 0 0 1 14 0M7.5 12a6 6 0 0 1 9 0M10 15a2.6 2.6 0 0 1 4 0"/><circle cx="12" cy="18.5" r="1"/>',
  height: '<path d="M3 17h18M6 17l1.4-4.2A2.2 2.2 0 0 1 9.5 11h5a2.2 2.2 0 0 1 2.1 1.8L18 17"/><path d="M12 3v5M9.8 5.2L12 3l2.2 2.2"/>',
  pin: '<path d="M12 21s-6.5-6-6.5-11a6.5 6.5 0 0 1 13 0c0 5-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/>',
  build: '<path d="M4 7h16M4 12h16M4 17h10"/><circle cx="18" cy="17" r="2"/>',
  lanes: '<rect x="8" y="5" width="8" height="14" rx="3"/><path d="M4 9v8M20 9v8"/>',
};
Object.assign(VH_ICONS, VHB_ICONS);

const VHB_HEIGHTS = [[0, 'Off'], [1, 'Low'], [2, 'Medium'], [3, 'High'], [4, 'Very High']];
const VHB_HEIGHT_NAME = { 0: 'none', 1: 'Low', 2: 'Medium', 3: 'High', 4: 'Very High' };
const VHB_CARDS = ['climate', 'drive', 'parking', 'blind', 'ride', 'gps', 'config'];

function loadVehicleBody() {
  liveWatch('vh:body', '/api/vehicle/body', 700, (v, st) => {
    if (st !== 200 || !v) return;
    vehicleBody = v;
    renderVehicleBody();
  });
}

function vhbAge(g) {
  if (!g || g.live) return '';
  const s = Math.round(g.ageS || 0);
  if (s < 60) return 'just now';
  const m = Math.floor(s / 60);
  if (m < 60) return `${m} min ago`;
  const h = Math.floor(m / 60);
  return h < 48 ? `${h} h ago` : `${Math.floor(h / 24)} days ago`;
}

function vhbTemp(c) {
  if (c == null) return '—';
  return vehicleBody.isMetric ? `${c.toFixed(1)}°C` : `${(c * 9 / 5 + 32).toFixed(0)}°F`;
}

function vhbCard(id, ico, title, main, body, g, extraCls = '') {
  const stamp = g == null ? '' : g.live ? '<span class="vhb-stamp live">live</span>' : `<span class="vhb-stamp">last seen ${vhbAge(g)}</span>`;
  return `<div class="vh-cap-head">${vhIcon(ico)}<div class="vhb-head-text"><div class="vh-cap-title">${title}</div>
    <div class="vh-cap-main">${main}</div></div>${stamp}</div><div class="vhb-body ${extraCls}">${body}</div>`;
}

function vhbWaiting(text) {
  return `<div class="vhb-wait">${escHtml(text)}</div>`;
}

function renderVehicleBody() {
  const sec = document.getElementById('vh-body-section');
  if (!sec || !vehicleBody) return;
  const sup = vehicleBody.supported || {};
  sec.style.display = sup.body || vehicleBody.body.seen ? '' : 'none';
  if (sec.style.display === 'none') return;
  const live = document.getElementById('vh-body-live');
  live.innerHTML = vehicleBody.onroad ? '<span class="vh-pulse"></span>Live' : 'Last known';
  live.className = 'vh-live' + (vehicleBody.onroad ? ' on' : '');
  const grid = document.getElementById('vh-body');
  if (!grid.children.length) grid.innerHTML = VHB_CARDS.map(c => `<div class="vh-cap vhb-card" id="vhb-${c}"></div>`).join('');
  const b = vehicleBody.body;
  vhSet(document.getElementById('vhb-climate'), vhbClimate(b.climate));
  vhSet(document.getElementById('vhb-drive'), vhbDrive(b.drive));
  vhSet(document.getElementById('vhb-parking'), vhbParking(b.parking));
  vhSet(document.getElementById('vhb-blind'), vhbBlind(b.parking));
  vhSet(document.getElementById('vhb-ride'), vhbRide(b.rideHeight, b.config, vehicleBody.autoHeight, sup.autoHeight));
  vhSet(document.getElementById('vhb-gps'), vhbGps(b.gps));
  vhSet(document.getElementById('vhb-config'), vhbConfig(b.config));
}

/* ---- climate ---- */
function vhbThermo(label, c) {
  // -20 to 45 C on the scale
  const pct = c == null ? 0 : Math.max(0, Math.min(100, (c + 20) / 65 * 100));
  return `<div class="vhb-temp"><span class="vhb-temp-label">${label}</span><b>${vhbTemp(c)}</b>
    <div class="vhb-thermo"><i style="left:${pct}%"></i></div></div>`;
}

function vhbClimate(g) {
  if (!g || (g.cabin == null && g.outside == null)) {
    return vhbCard('climate', 'thermo', 'Climate', '—', vhbWaiting('The cabin and outside temperatures show up once the car has been on.'), null);
  }
  const diff = g.cabin != null && g.outside != null ? g.cabin - g.outside : null;
  const note = diff == null ? '' : `<div class="vhb-note">${Math.abs(diff) < 1 ? 'Cabin at the outside temperature'
    : `Cabin ${vehicleBody.isMetric ? Math.abs(diff).toFixed(1) + '°C' : (Math.abs(diff) * 9 / 5).toFixed(0) + '°F'} ${diff > 0 ? 'warmer' : 'cooler'} than outside`}</div>`;
  return vhbCard('climate', 'thermo', 'Climate', `${vhbTemp(g.cabin)} inside`,
    vhbThermo('Inside', g.cabin) + vhbThermo('Outside', g.outside) + note, g);
}

/* ---- pedals and motor ---- */
function vhbBar(label, frac, text, cls) {
  const pct = frac == null ? 0 : Math.max(0, Math.min(1, frac)) * 100;
  return `<div class="vhb-vbar ${cls}"><div class="vhb-vbar-track"><i style="height:${pct}%"></i></div>
    <b>${text}</b><span>${label}</span></div>`;
}

function vhbDrive(g) {
  if (!g) return vhbCard('drive', 'pedal', 'Pedals and motor', '—', vhbWaiting('Live while the car is on.'), null);
  const gear = g.gear || 'unknown';
  const gears = ['park', 'reverse', 'neutral', 'drive'].map(x => `<span class="${gear === x ? 'on' : ''}">${x[0].toUpperCase()}</span>`).join('');
  const BRAKE_FULL_MM = 17;
  const torque = g.motorTorque;
  // drive torque to the right, regen to the left; 400 Nm full scale
  const tq = torque == null ? 0 : Math.max(-1, Math.min(1, torque / 400));
  const tqBar = `<div class="vhb-torque"><div class="vhb-torque-track"><i class="${tq < 0 ? 'regen' : ''}"
      style="left:${50 + Math.min(0, tq) * 50}%;width:${Math.abs(tq) * 50}%"></i><em></em></div>
    <div class="vhb-torque-scale"><span>regen</span><b>${torque == null ? '—' : `${torque.toFixed(0)} Nm`}</b><span>drive</span></div></div>`;
  const body = `<div class="vhb-drive">
      ${vhbBar('Accelerator', g.accelPedal, g.accelPedal == null ? '—' : `${(g.accelPedal * 100).toFixed(0)}%`, 'accel')}
      ${vhbBar('Brake', g.brakeStroke == null ? null : g.brakeStroke / BRAKE_FULL_MM, g.brakeStroke == null ? '—' : `${g.brakeStroke.toFixed(1)} mm`, 'brake' + (g.brakePressed ? ' pressed' : ''))}
      <div class="vhb-motor">
        <div class="vhb-gears">${gears}</div>
        ${tqBar}
        <div class="vh-cap-row"><span>Motor</span><b>${g.motorRpm == null ? '—' : `${Math.round(g.motorRpm).toLocaleString()} rpm`}</b></div>
        <div class="vh-cap-row"><span>Speed</span><b>${vhSpeed(g.vEgo)}</b></div>
      </div></div>`;
  return vhbCard('drive', 'pedal', 'Pedals and motor', gear === 'unknown' ? '—' : humanizeJs(gear), body, g);
}

/* ---- parking sensors: a fan of six wedges per bumper, wrapping round the corners ---- */
// cm, 500 nothing in range, 511 sensor off
function vhbSensorZone(cm) {
  if (cm == null || cm >= 511) return 'off';
  if (cm >= 500) return 'clear';
  if (cm < 40) return 'near';
  if (cm < 100) return 'mid';
  return 'far';
}

function vhbWedge(cx, cy, r0, r1, a0, a1) {
  const p = (r, a) => `${(cx + r * Math.cos(a * Math.PI / 180)).toFixed(1)} ${(cy + r * Math.sin(a * Math.PI / 180)).toFixed(1)}`;
  return `M${p(r1, a0)}A${r1} ${r1} 0 0 1 ${p(r1, a1)}L${p(r0, a1)}A${r0} ${r0} 0 0 0 ${p(r0, a0)}Z`;
}

const VHB_FAN_SPAN = 160;  // degrees per bumper
const VHB_BANDS = [[50, 63, 'near'], [66, 80, 'mid'], [83, 98, 'far']];

function vhbFan(list, front) {
  const step = VHB_FAN_SPAN / 6, start = front ? -90 - VHB_FAN_SPAN / 2 : 90 - VHB_FAN_SPAN / 2;
  const cells = list.length ? list : Array(6).fill(null);
  return cells.map((cm, i) => {
    const z = vhbSensorZone(cm);
    const a0 = start + (front ? i : cells.length - 1 - i) * step + 1.2, a1 = a0 + step - 2.4;
    return VHB_BANDS.map(([r0, r1, band]) => {
      const cls = z === 'off' ? 'off' : band === z ? z : '';
      return `<path class="vhb-wedge ${cls}" d="${vhbWedge(174, front ? 108 : 142, r0, r1, a0, a1)}"/>`;
    }).join('');
  }).join('');
}

function vhbNearest(list) {
  const v = (list || []).filter(c => c != null && c < 500);
  return v.length ? Math.min(...v) : null;
}

function vhbParking(g) {
  if (!g || (!g.front.length && !g.rear.length)) {
    return vhbCard('parking', 'sonar', 'Parking sensors', '—', vhbWaiting('Live while the car is on.'), null);
  }
  const svg = `<svg class="vhb-fan" viewBox="0 0 348 250" aria-hidden="true">
    ${vhbFan(g.front, true)}${vhbFan(g.rear, false)}
    <rect x="139" y="66" width="70" height="118" rx="24" class="vhb-car-top"/>
    <rect x="147" y="90" width="54" height="24" rx="6" class="vhb-glass"/><rect x="149" y="148" width="50" height="16" rx="5" class="vhb-glass"/>
  </svg>`;
  const nf = vhbNearest(g.front), nr = vhbNearest(g.rear);
  const cell = (label, cm) => `<div class="vhb-fan-read"><span>${label}</span><b class="${cm == null ? '' : vhbSensorZone(cm)}">${cm == null ? 'clear' : `${cm} cm`}</b></div>`;
  const offs = [...g.front, ...g.rear].filter(c => c >= 511).length;
  const note = offs ? `${offs} sensor${offs > 1 ? 's' : ''} off, drawn dashed.` : 'Red under 40 cm, orange under 1 m, blue up to 3 m.';
  const main = nf == null && nr == null ? 'All clear' : nr != null && (nf == null || nr <= nf) ? `Rear ${nr} cm` : `Front ${nf} cm`;
  return vhbCard('parking', 'sonar', 'Parking sensors', main,
    `${svg}<div class="vhb-fan-reads">${cell('Front', nf)}${cell('Rear', nr)}</div><div class="vhb-note">${note}</div>`, g);
}

/* ---- blind spots: the side corner sensors, red when the blinker points at an occupied lane ---- */
function vhbBlind(g) {
  if (!g || g.blindLeft == null) {
    return vhbCard('blind', 'lanes', 'Blind spots', '--', vhbWaiting('Live while the car is on.'), null);
  }
  const side = (name, occ, blink) => {
    const cls = occ && blink ? 'near' : occ ? 'mid' : 'clear';
    const text = occ && blink ? 'car, signalling' : occ ? 'car alongside' : 'clear';
    return `<div class="vhb-blind-row"><i class="${cls}"></i><span>${name}</span><b class="${cls}">${text}</b></div>`;
  };
  let main = 'Both sides clear';
  if (g.blindRight && g.blinkerRight) main = 'Car on the right, signalling';
  else if (g.blindLeft && g.blinkerLeft) main = 'Car on the left, signalling';
  else if (g.blindLeft || g.blindRight) main = `Car alongside ${g.blindLeft ? 'left' : 'right'}`;
  return vhbCard('blind', 'lanes', 'Blind spots', main,
    `${side('Left', g.blindLeft, g.blinkerLeft)}${side('Right', g.blindRight, g.blinkerRight)}
    <div class="vhb-note">From the side corner sensors, about 3 m of range.</div>`, g);
}

/* ---- air suspension and Auto Height ---- */
function vhbHeightButtons(key, value, enabled) {
  return `<div class="vhb-seg">${VHB_HEIGHTS.map(([v, label]) => `<button class="${v === value ? 'on' : ''}" ${enabled ? '' : 'disabled'}
    onclick="vhbSetHeight('${key}', ${v})">${label}</button>`).join('')}</div>`;
}

function vhbRide(g, config, ah, supported) {
  const noAir = config && config.valid && !config.airSuspension;
  if (!supported && !g) return vhbCard('ride', 'height', 'Air suspension', '—', vhbWaiting('Auto Height is for the Tesla HW1 cars.'), null);
  if (noAir) return vhbCard('ride', 'height', 'Air suspension', 'Coil springs', vhbWaiting('This car has no air suspension, so Auto Height has nothing to do.'), config);
  const picked = g && g.screen ? VHB_HEIGHT_NAME[g.screen] : null;
  // where the body sits: the last height asked for, by the driver or by Auto Height
  const level = g ? (g.autoAsked || g.screen || 0) : 0;
  const lift = { 0: 0, 7: -1, 1: 0, 2: 1, 3: 2, 4: 3 }[level] || 0;
  const svg = `<svg class="vhb-side" viewBox="0 0 220 70" aria-hidden="true">
    <g class="vhb-side-body" style="transform:translateY(${-lift * 3}px)">
      <path d="M12 44c0-6 3-9 10-10l28-5 22-14c5-3 10-4 16-4h36c8 0 13 2 18 7l14 12 22 3c7 1 11 5 11 11v4c0 2-2 4-4 4H16c-2 0-4-2-4-4z"/></g>
    <circle cx="56" cy="56" r="10"/><circle cx="166" cy="56" r="10"/>
    ${[1, 2, 3, 4].map(n => `<rect class="vhb-notch ${level === n ? 'on' : ''}" x="${200}" y="${58 - n * 11}" width="14" height="7" rx="2"/>`).join('')}
  </svg>`;
  const offroad = !vehicleBody.onroad;
  const toggle = `<label class="vhb-switch ${offroad ? '' : 'locked'}" title="${offroad ? '' : 'Park the car and turn it off to change this'}">
    <input type="checkbox" ${ah.enabled ? 'checked' : ''} ${offroad ? '' : 'disabled'} onchange="vhbSetAuto(this.checked)"><i></i>
    <span>Auto Height</span></label>`;
  const active = g && g.autoEnabled;
  const state = !ah.enabled ? 'Off'
    : active ? 'On' : 'Starts with the next drive';
  const result = g && g.autoResult ? `<div class="vhb-result ${/^Asked|^Asking/.test(g.autoResult) ? 'ok' : /^Stopped|skipped/.test(g.autoResult) ? 'warn' : ''}">${escHtml(g.autoResult)}</div>` : '';
  const body = `${svg}
    <div class="vh-cap-row"><span>Last picked on the screen</span><b>${picked || 'none this drive'}</b></div>
    <div class="vhb-auto">${toggle}<span class="vhb-auto-state">${state}</span></div>
    <div class="vhb-sub">When shifting into Park</div>${vhbHeightButtons('TeslaAutoHeightPark', ah.park, ah.enabled)}
    <div class="vhb-sub">When shifting from Park into Drive</div>${vhbHeightButtons('TeslaAutoHeightDrive', ah.drive, ah.enabled)}
    ${result}
    <div class="vhb-note">Asks the car like a tap on the screen does, only at a standstill and while sunnypilot isn't engaged.
      A height you tap on the screen always wins.</div>`;
  const main = config && config.valid ? (level ? VHB_HEIGHT_NAME[level] : 'Air suspension') : 'Air suspension';
  return vhbCard('ride', 'height', 'Ride height', main, body, g);
}

async function vhbSetAuto(on) {
  try {
    await api('/api/params/TeslaAutoHeight/bool', { method: 'PUT', body: JSON.stringify({ value: on }) });
    toast(on ? 'Auto Height on, from the next drive' : 'Auto Height off', 'success');
  } catch (e) { /* api() already showed why */ }
  livePoke('vh:body');
}

async function vhbSetHeight(key, value) {
  try {
    await api(`/api/params/${key}/int`, { method: 'PUT', body: JSON.stringify({ value }) });
  } catch (e) { /* api() already showed why */ }
  livePoke('vh:body');
}

/* ---- car GPS ---- */
function vhbGps(g) {
  if (!g || !g.valid) return vhbCard('gps', 'pin', "Car's GPS", '—', vhbWaiting("The car's own position shows up once it has a fix."), null);
  const b = g.bearing;
  const compass = `<svg class="vhb-compass" viewBox="0 0 80 80" aria-hidden="true"><circle cx="40" cy="40" r="34"/>
    <text x="40" y="15">N</text><text x="68" y="44">E</text><text x="40" y="74">S</text><text x="12" y="44">W</text>
    ${b == null ? '' : `<g style="transform:rotate(${b}deg);transform-origin:40px 40px"><path class="vhb-needle" d="M40 16l6 26h-12z"/></g>`}
    <circle cx="40" cy="40" r="3"/></svg>`;
  const lat = g.lat.toFixed(5), lon = g.lon.toFixed(5);
  const body = `<div class="vhb-gps">${compass}<div class="vhb-gps-rows">
    <div class="vh-cap-row"><span>Latitude</span><b>${lat}</b></div>
    <div class="vh-cap-row"><span>Longitude</span><b>${lon}</b></div>
    <div class="vh-cap-row"><span>Heading</span><b>${b == null ? '—' : `${Math.round(b)}°`}</b></div>
    <div class="vh-cap-row"><span>Accuracy</span><b>${g.accuracy == null ? '—' : `± ${g.accuracy.toFixed(0)} m`}</b></div>
    <a class="btn btn-sm" target="_blank" rel="noopener noreferrer"
      href="https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=17/${lat}/${lon}">Open on a map</a></div></div>`;
  return vhbCard('gps', 'pin', "Car's GPS", g.live ? 'Fix' : 'Last position', body, g);
}

/* ---- the car's build ---- */
function vhbFlag(cc) {
  if (!/^[A-Z]{2}$/.test(cc || '')) return '';
  return String.fromCodePoint(...[...cc].map(c => 0x1F1E6 + c.charCodeAt(0) - 65));
}

function vhbConfig(g) {
  if (!g || !g.valid) return vhbCard('config', 'build', 'Build', '—', vhbWaiting("The car's configuration shows up once it has been on."), null);
  const body = `<div class="vh-cap-row"><span>Drivetrain</span><b>${g.dualMotor ? 'Dual motor, all wheel drive' : 'Rear motor, rear wheel drive'}</b></div>
    <div class="vh-cap-row"><span>Suspension</span><b>${g.airSuspension ? 'Air (adjustable height)' : 'Coil springs'}</b></div>
    <div class="vh-cap-row"><span>Steering wheel</span><b>${g.rightHandDrive ? 'Right' : 'Left'}</b></div>
    <div class="vh-cap-row"><span>Market</span><b>${g.country ? `${vhbFlag(g.country)} ${escHtml(g.country)}` : '—'}</b></div>`;
  return vhbCard('config', 'build', 'Build', g.dualMotor ? 'Dual motor' : 'Rear motor', body, g);
}
