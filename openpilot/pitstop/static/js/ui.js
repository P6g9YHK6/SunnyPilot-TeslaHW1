/* ============ SHARED PARTS ============
   One way to draw a status, a card, a row, an empty state and a number, used by every page.
   Status tones: ok, warn, bad, info, idle. Text values go through escHtml unless the caller passes HTML on purpose. */

const NA = '–';  // a value that is not known (en dash, shown muted)

// what the whole app follows: units and parked/driving, from /api/status (main.js starts the watch)
const APP = { metric: true, offroad: true, status: null };

/* ---------- Pills ---------- */
function pill(tone, word, title) {
  return `<span class="pill pill-${tone || 'idle'}"${title ? ` title="${escHtml(title)}"` : ''}><i></i>${escHtml(word)}</span>`;
}

/* ---------- Rows ---------- */
// label, value (HTML), and an optional raw name (a signal, param or field) shown in mono after the label
function kv(label, value, raw) {
  const v = value === null || value === undefined || value === '' ? `<span class="muted">${NA}</span>` : value;
  return `<div class="kv"><span class="kv-l">${escHtml(label)}${raw ? ` <code>${escHtml(raw)}</code>` : ''}</span><span class="kv-v">${v}</span></div>`;
}
function kvText(label, value, raw) {
  return kv(label, value === null || value === undefined || value === '' ? null : escHtml(value), raw);
}

/* ---------- Cards ----------
   card({icon, title, pill, headline, sub, stamp, body, details, link, cls, attrs})
   link: [text, onclick] ; details: HTML hidden behind a Details toggle */
function card(o) {
  const head = `<header class="c-head">
      ${o.icon ? `<span class="c-ic" aria-hidden="true">${icon(o.icon)}</span>` : ''}
      <h3>${escHtml(o.title)}</h3>
      ${o.stamp ? `<span class="c-stamp">${o.stamp}</span>` : ''}
      ${o.pill || ''}
    </header>`;
  const headline = o.headline != null ? `<div class="c-hl">${o.headline}</div>` : '';
  const sub = o.sub ? `<div class="c-sub">${o.sub}</div>` : '';
  const details = o.details ? `<details class="c-more"><summary>Details</summary><div class="c-more-body">${o.details}</div></details>` : '';
  const link = o.link ? `<button type="button" class="c-link" onclick="${o.link[1]}">${escHtml(o.link[0])} →</button>` : '';
  return `<article class="c ${o.cls || ''}"${o.attrs ? ' ' + o.attrs : ''}>${head}${headline}${sub}${o.body || ''}${details}${link}</article>`;
}

// fill a card slot (an element with an id) with a card, keeping an open Details open
function setCard(id, html) {
  const el = document.getElementById(id);
  if (!el) return;
  const open = el.querySelector('details.c-more')?.open;
  el.innerHTML = html;
  if (open) { const d = el.querySelector('details.c-more'); if (d) d.open = true; }
}

/* ---------- Empty states ---------- */
function emptyWaiting(text) { return `<div class="empty empty-wait">${escHtml(text || 'Waiting for the comma')}</div>`; }
function emptyNone(text) { return `<div class="empty">${escHtml(text)}</div>`; }
function emptyError(text, retry) {
  return `<div class="empty empty-err">${pill('bad', 'Error')} <span>${escHtml(text || 'Could not load this.')}</span>${retry ? ` <button type="button" class="btn btn-sm" onclick="${retry}">Retry</button>` : ''}</div>`;
}
function emptyStale(text, retry) {
  return `<div class="empty empty-stale">${pill('warn', 'Stale')} <span>${escHtml(text || 'Not updated for a while.')}</span>${retry ? ` <button type="button" class="btn btn-sm" onclick="${retry}">Retry</button>` : ''}</div>`;
}
function skeleton(rows) {
  return `<div class="skel" aria-busy="true" aria-label="Loading">${'<span></span>'.repeat(rows || 3)}</div>`;
}
// a card slot while its source has not answered
function cardLoading(title, ic) { return card({ title, icon: ic, body: skeleton(3) }); }
function cardFailed(title, ic, text, retry) { return card({ title, icon: ic, body: emptyError(text, retry) }); }

/* ---------- Notices (a pill, a sentence, one action) ---------- */
// action: [label, onclick] for one button, or ready markup
function notice(tone, word, text, action) {
  const act = Array.isArray(action) ? `<button class="btn btn-sm" onclick="${action[1]}">${escHtml(action[0])}</button>` : (action || '');
  return `<div class="notice notice-${tone}">${pill(tone, word)}<span class="notice-t">${escHtml(text)}</span>${act}</div>`;
}

/* ---------- Units ---------- */
function fmtSpeed(ms, digits) {
  if (ms === null || ms === undefined || !isFinite(ms)) return NA;
  const d = digits ?? 0;
  return APP.metric ? `${(ms * 3.6).toFixed(d)} km/h` : `${(ms * 2.236936).toFixed(d)} mph`;
}
function fmtTemp(c, digits) {
  if (c === null || c === undefined || !isFinite(c)) return NA;
  const d = digits ?? 0;
  return APP.metric ? `${Number(c).toFixed(d)} °C` : `${(c * 9 / 5 + 32).toFixed(d)} °F`;
}
function fmtDist(m) {
  if (m === null || m === undefined || !isFinite(m)) return NA;
  if (APP.metric) return m < 1000 ? `${Math.round(m)} m` : `${(m / 1000).toFixed(m < 10000 ? 1 : 0)} km`;
  const ft = m * 3.28084;
  return ft < 1000 ? `${Math.round(ft)} ft` : `${(m / 1609.344).toFixed(m < 16093 ? 1 : 0)} mi`;
}
function fmtLen(m, digits) {  // short lengths (lead distance, accuracy): never switched to km
  if (m === null || m === undefined || !isFinite(m)) return NA;
  return APP.metric ? `${Number(m).toFixed(digits ?? 0)} m` : `${(m * 3.28084).toFixed(digits ?? 0)} ft`;
}
function fmtDeg(v, opts) {  // opts.rad: the value is in radians
  if (v === null || v === undefined || !isFinite(v)) return NA;
  const deg = opts?.rad ? v * 180 / Math.PI : v;
  return `${deg.toFixed(opts?.digits ?? 1)}°`;
}
function fmtPct(v, digits) {
  if (v === null || v === undefined || !isFinite(v)) return NA;
  return `${Number(v).toFixed(digits ?? 0)}%`;
}
function fmtAccel(v) {
  if (v === null || v === undefined || !isFinite(v)) return NA;
  return `${v.toFixed(2)} m/s²`;
}
function fmtYesNo(v) { return v === true ? 'Yes' : v === false ? 'No' : NA; }

/* ---------- Live stamps ---------- */
// "Live" while fresh, then how long ago; ms is the epoch millis of the last answer
function stampText(ms, freshMs) {
  if (!ms) return '';
  const age = Date.now() - ms;
  if (age < (freshMs || 5000)) return '<span class="stamp-live">Live</span>';
  return `Updated ${_ago(age)}`;
}

/* ---------- Menus ---------- */
// menu(label, items): items are [text, onclick, tone?]; tone 'bad' marks a destructive item
function menu(label, items, opts) {
  return `<details class="menu${opts?.right ? ' menu-r' : ''}"><summary class="btn${opts?.small ? ' btn-sm' : ''}"${opts?.aria ? ` aria-label="${escHtml(opts.aria)}"` : ''}>${label}</summary>
    <div class="menu-list" role="menu">${items.filter(Boolean).map(([t, fn, tone]) =>
      `<button type="button" role="menuitem" class="menu-i${tone ? ' menu-' + tone : ''}" onclick="this.closest('details').open=false;${fn}">${escHtml(t)}</button>`).join('')}</div></details>`;
}
// one open menu at a time; a tap elsewhere closes it
document.addEventListener('click', e => {
  document.querySelectorAll('details.menu[open]').forEach(d => { if (!d.contains(e.target)) d.open = false; });
});

/* ---------- Icons (24 px line icons) ---------- */
const ICONS = {
  car: '<path d="M5 16h14M6.5 16l1.4-5.2A2 2 0 0 1 9.8 9.3h4.4a2 2 0 0 1 1.9 1.5L17.5 16M4 16v3h2.5v-1.5h11V19H20v-3l-1.2-1.1M8 13.5h.01M16 13.5h.01" />',
  code: '<path d="M8 8l-4 4 4 4M16 8l4 4-4 4M13.5 5l-3 14" />',
  model: '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1" />',
  device: '<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9.5" y="9.5" width="5" height="5" rx="0.5"/><path d="M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3" />',
  net: '<path d="M2.5 9a14 14 0 0 1 19 0M5.5 12.5a9.5 9.5 0 0 1 13 0M8.6 15.8a5 5 0 0 1 6.8 0" /><circle cx="12" cy="19" r="1.2"/>',
  health: '<path d="M12 21s-7.5-4.6-9.2-9.5C1.6 7.9 4 5 7 5c2 0 3.6 1.2 5 3 1.4-1.8 3-3 5-3 3 0 5.4 2.9 4.2 6.5C19.5 16.4 12 21 12 21z" /><path d="M7 12.5h2.5l1.5-2.5 2 4 1.5-1.5H17" />',
  disk: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3" />',
  map: '<path d="M9 4L3 6.5v13.5l6-2.5 6 2.5 6-2.5V4l-6 2.5L9 4zM9 4v13.5M15 6.5V20" />',
  gps: '<circle cx="12" cy="10" r="3"/><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z" />',
  camera: '<rect x="3" y="7" width="13" height="10" rx="2"/><path d="M16 11l5-3v8l-5-3z" />',
  hotspot: '<circle cx="12" cy="12" r="2"/><path d="M8.5 15.5a5 5 0 0 1 0-7M15.5 8.5a5 5 0 0 1 0 7M5.6 18.4a9 9 0 0 1 0-12.8M18.4 5.6a9 9 0 0 1 0 12.8" />',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01" />',
  gauge: '<path d="M4 17a8 8 0 1 1 16 0" /><path d="M12 17l4-5" />',
  wheel: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2"/><path d="M12 3v7M4.5 16l5.8-3M19.5 16l-5.8-3" />',
  eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3"/>',
  brain: '<path d="M9 4a3 3 0 0 0-3 3 3 3 0 0 0-2 5 3 3 0 0 0 2 5 3 3 0 0 0 3 3h0V4zM15 4a3 3 0 0 1 3 3 3 3 0 0 1 2 5 3 3 0 0 1-2 5 3 3 0 0 1-3 3h0V4z" />',
  power: '<path d="M12 3v9M6.3 6.3a8 8 0 1 0 11.4 0" />',
};
Object.assign(ICONS, {
  gear: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" />',
  search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5" />',
  home: '<path d="M3 11l9-7 9 7M5 10v10h5v-6h4v6h5V10" />',
  work: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M3 13h18" />',
  star: '<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z" />',
  recent: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5M12 7v5l3 2" />',
  pin: '<circle cx="12" cy="10" r="2.5"/><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z" />',
  locate: '<path d="M12 2l7 19-7-4-7 4z" />',
  back: '<path d="M15 5l-7 7 7 7" />',
  send: '<path d="M4 12l16-8-6 16-2.5-6.5z" />',
});

// an on/off switch; fn is called with the new value
function switchBtn(label, on, fn, disabled) {
  return `<button type="button" class="sw${on ? ' on' : ''}" role="switch" aria-checked="${!!on}" aria-label="${escHtml(label)}"${disabled ? ' disabled' : ''} onclick="${fn}(${!on})"><i></i></button>`;
}

function icon(name) {
  return `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${ICONS[name] || ''}</svg>`;
}

/* ---------- Power menu (page headers) ---------- */
function powerMenu() {
  return menu(`${icon('power')}<span>Power</span>`, [
    ['Restart openpilot', 'restartOpenpilot()'],
    ['Restart PitStop', 'restartPitstop()'],
    ['Reboot the comma', 'rebootDevice()', 'bad'],
  ], { right: true, aria: 'Power' });
}

function rebootDevice() {
  showModal('Reboot the comma', '<p>Reboot the comma now? PitStop comes back in about a minute.</p>', [
    { label: 'Cancel', cls: '' },
    { label: 'Reboot', action: "api('/api/system/reboot',{method:'POST'}).then(()=>toast('Rebooting','info'))", cls: 'btn-danger' },
  ]);
}

function restartOpenpilot() {
  showModal('Restart openpilot', '<p>Restart the openpilot processes? The comma does not reboot.</p>', [
    { label: 'Cancel', cls: '' },
    { label: 'Restart', action: "api('/api/system/restart',{method:'POST'}).then(()=>toast('Restarting openpilot','info'))", cls: 'btn-primary' },
  ]);
}

function restartPitstop() {
  showModal('Restart PitStop', '<p>Restart the PitStop web server? Driving is not affected.</p>', [
    { label: 'Cancel', cls: '' },
    { label: 'Restart', action: "api('/api/system/restart-pitstop',{method:'POST'}).then(()=>toast('Restarting PitStop','info'))", cls: 'btn-primary' },
  ]);
}

/* ---------- App status (units, parked or driving, web version) ---------- */
function startAppStatus() {
  liveWatch('app:status', '/api/status', 2000, (d, st) => {
    if (st !== 200 || !d) return;
    const changed = APP.metric !== d.is_metric || APP.offroad !== d.is_offroad;
    APP.status = d;
    APP.metric = d.is_metric !== false;
    APP.offroad = d.is_offroad !== false;
    _checkWebVersion(d.webVersion);
    renderDrivePill();
    if (changed) document.dispatchEvent(new CustomEvent('app-status'));
  });
}

function renderDrivePill() {
  const el = document.getElementById('nav-drive');
  if (!el || !APP.status) return;
  el.innerHTML = APP.offroad ? pill('ok', 'Parked', 'openpilot is offroad: every setting can be changed')
                             : pill('info', 'Driving', 'openpilot is onroad: settings marked Parked only are locked');
}
