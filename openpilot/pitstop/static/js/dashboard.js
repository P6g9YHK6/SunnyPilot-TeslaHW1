/* ============ DASHBOARD: the comma itself ============
   Software, driving model, hardware, connection and processes. The car lives on Vehicle, driving on Cockpit.
   Each source is watched live (live.js); a card is drawn as soon as the sources it needs have answered,
   so one slow or failing endpoint never holds the page back. */

const DASH_SOURCES = {
  device: ['/api/device', 10000], update: ['/api/update', 5000], health: ['/api/health', 2000],
  model: ['/api/models/active', 3000], telemetry: ['/api/telemetry', 1000], gpu: ['/api/gpu', 2000],
  diag: ['/api/diag', 2000], gps: ['/api/gps', 2000], network: ['/api/network', 5000],
  sunnylink: ['/api/sunnylink', 10000], storage: ['/api/storage', 10000],
};

// card slot -> the sources it needs (all must have answered) and how to draw it
const DASH_CARDS = {
  'dc-software': [['device', 'update', 'health'], dashSoftware, 'Software', 'code'],
  'dc-model': [['model'], dashModel, 'Driving model', 'model'],
  'dc-compute': [['telemetry', 'gpu'], dashCompute, 'Compute', 'device'],
  'dc-storage': [['storage', 'telemetry'], dashStorage, 'Storage', 'disk'],
  'dc-gps': [['gps'], dashGps, 'Device GPS', 'gps'],
  'dc-net': [['network', 'sunnylink'], dashNetwork, 'Connection', 'net'],
  'dc-proc': [['diag'], dashProcesses, 'Processes', 'list'],
};

// sources whose error answer is a normal state, drawn by the card itself
const DASH_SOFT_ERRORS = { gps: [503] };

const DASH = { src: {}, timer: null, dirty: new Set() };

function loadDashboard() {
  stopDashboardPoll();
  DASH.src = {};
  document.getElementById('dash-power').innerHTML = powerMenu();
  for (const [id, [, , title, ic]] of Object.entries(DASH_CARDS)) setCard(id, cardLoading(title, ic));
  dashCameras();
  for (const [key, [path, ms]] of Object.entries(DASH_SOURCES)) {
    liveWatch('dash:' + key, path, ms, (data, status) => {
      DASH.src[key] = { data, status, ok: status === 200 || (DASH_SOFT_ERRORS[key] || []).includes(status) };
      DASH.dirty.add(key);
      if (!DASH.timer) DASH.timer = setTimeout(dashFlush, 60);  // answers arriving together are drawn once
    });
  }
}

function stopDashboardPoll() {
  liveUnwatchPrefix('dash:');
  clearTimeout(DASH.timer);
  DASH.timer = null;
  DASH.dirty.clear();
  if (typeof ckCamStop === 'function') ckCamStop();
}

function dashFlush() {
  DASH.timer = null;
  const dirty = DASH.dirty;
  DASH.dirty = new Set();
  for (const [id, [needs, draw, title, ic]] of Object.entries(DASH_CARDS)) {
    if (!needs.some(k => dirty.has(k))) continue;
    if (!needs.every(k => DASH.src[k])) continue;  // still loading: the skeleton stays
    const failed = needs.filter(k => !DASH.src[k].ok);
    if (failed.length) {
      setCard(id, cardFailed(title, ic, `The comma did not answer for ${failed.map(k => DASH_SOURCES[k][0].replace('/api/', '')).join(', ')}.`, 'loadDashboard()'));
      continue;
    }
    try {
      setCard(id, draw(...needs.map(k => DASH.src[k].data)));
    } catch (e) {
      console.error('dashboard', id, e);
      setCard(id, cardFailed(title, ic, 'This card could not be drawn.', 'loadDashboard()'));
    }
  }
  if (dirty.has('network')) dashHotspotFollow();
  dashStrip();
  dashAttention();
  dashStamp();
}

const _d = k => (DASH.src[k] && DASH.src[k].ok ? DASH.src[k].data : null);

function dashStamp() {
  const el = document.getElementById('dash-stamp');
  if (el) el.innerHTML = conn.online ? '<span class="stamp-live">Live</span>' : pill('bad', 'Offline');
}

/* ── Attention bar: what needs a look, from /api/health and the current openpilot alert ── */
function dashAttention() {
  const el = document.getElementById('dash-attention');
  if (!el) return;
  const out = [];
  const h = _d('health');
  for (const p of (h && h.problems) || []) {
    out.push(notice(p.severity === 'critical' ? 'bad' : 'warn', p.severity === 'critical' ? 'Problem' : 'Warning', p.text));
  }
  const a = _d('diag')?.alert;
  if (a && a.text1 && a.type && !a.type.includes('startupNoCar')) {
    out.push(notice(a.status === 'critical' ? 'bad' : 'warn', 'openpilot', [a.text1, a.text2].filter(Boolean).join(': ')));
  }
  el.innerHTML = out.join('');
}

/* ── Status strip: one tile per area, each linking to where its details live ── */
function dashTile(ic, label, main, sub, tone, onclick) {
  return `<button type="button" class="dash-tile ${tone || ''}"${onclick ? ` onclick="${onclick}"` : ' disabled'}>
    ${icon(ic).replace('width="18" height="18"', 'width="30" height="30"')}
    <span class="t-body"><span class="t-label">${escHtml(label)}</span><span class="t-main">${main}</span><span class="t-sub">${sub || '&nbsp;'}</span></span>
  </button>`;
}

function prettyFingerprint(fp) {
  if (!fp) return '';
  return fp.split('_').map(w => /^(HW\d|[A-Z]{1,2}\d*)$/.test(w) && w.length <= 3 ? w : w[0] + w.slice(1).toLowerCase()).join(' ');
}

function dashScroll(id) { return `document.getElementById('${id}').scrollIntoView({behavior:'smooth',block:'center'})`; }

function dashStrip() {
  const el = document.getElementById('dash-strip');
  if (!el) return;
  const t = _d('telemetry'), dev = _d('device'), up = _d('update'), m = _d('model'), n = _d('network'), sl = _d('sunnylink'), h = _d('health');
  const tiles = [];
  const car = (t && t.car) || {};
  tiles.push(dashTile('car', prettyFingerprint(car.fingerprint) || 'Car', APP.offroad ? 'Parked' : 'Driving',
    APP.offroad ? `Ignition ${t && t.ignition ? 'on' : 'off'}` : fmtSpeed(t?.motion?.speed_ms), APP.offroad ? '' : 'ok live', "navigateTo('vehicle')"));
  const upd = { ready: ['Update ready', 'info'], failed: ['Update failed', 'bad'], downloading: ['Downloading update', 'info'],
                checking: ['Checking for updates', 'info'] }[up?.state] || ['Up to date', 'ok'];
  tiles.push(dashTile('code', 'Software', escHtml(dev?.branch || NA), `${dev?.git_commit ? dev.git_commit.slice(0, 8) + ' · ' : ''}${upd[0]}`,
    dev ? upd[1] : '', dashScroll('dc-software')));
  if (m) {
    const slot = drivingSlot(m);
    const dm = (m.slots && m.slots[slot]) || {};
    tiles.push(dashTile('model', 'Driving model', escHtml(dm.displayName || dm.internalName || 'Built-in model'),
      MODEL_SLOTS[slot] ? MODEL_SLOTS[slot].label : '', 'info', "navigateTo('models')"));
  } else tiles.push(dashTile('model', 'Driving model', NA, '', '', "navigateTo('models')"));
  const d = (t && t.device) || {};
  const th = (d.thermal_status || '').toLowerCase();
  tiles.push(dashTile('device', 'Compute', fmtTemp(d.temp_c), `CPU ${fmtPct(d.cpu_pct)} · RAM ${fmtPct(d.memory_pct)}`,
    !t ? '' : th === 'red' || th === 'danger' ? 'bad' : th === 'yellow' ? 'warn' : 'ok', dashScroll('dc-compute')));
  const cloud = n?.last_athena_ping != null ? `cloud ${fmtDuration(n.last_athena_ping)} ago` : 'cloud offline';
  tiles.push(dashTile('net', 'Connection', n?.type ? escHtml(({ wifi: 'Wi-Fi', cell: 'Cellular', ethernet: 'Ethernet' })[n.type] || n.type) : 'Offline',
    n ? `${cloud}${sl ? ' · sunnylink ' + (sl.enabled && sl.online ? 'on' : 'off') : ''}` : '',
    !n ? '' : !n.type ? 'bad' : n.last_athena_ping == null ? 'warn' : 'ok', dashScroll('dc-net')));
  if (h) {
    const k = h.problems.length, crit = h.problems.some(p => p.severity === 'critical');
    tiles.push(dashTile('health', 'Health', k ? `${k} problem${k === 1 ? '' : 's'}` : 'All good', k ? escHtml(h.problems[0].text) : 'Nothing to look at',
      k ? (crit ? 'bad' : 'warn') : 'ok', k ? "document.getElementById('dash-attention').scrollIntoView({behavior:'smooth'})" : ''));
  } else tiles.push(dashTile('health', 'Health', NA, '', ''));
  el.innerHTML = tiles.join('');
}

/* ── Software: version, update, and the system facts from /api/health ── */
function dashSoftware(dev, up, health) {
  const st = { checking: ['info', 'Checking'], downloading: ['info', 'Downloading'], finalizing: ['info', 'Finishing'],
               fetch_available: ['info', 'Fetching'], ready: ['info', 'Ready to install'], failed: ['bad', 'Failed'] }[up?.state] || ['ok', 'Up to date'];
  const busy = ['checking', 'downloading', 'finalizing'].includes(up?.state);
  let upDetail = '';
  if (up?.state === 'ready' || up?.state === 'fetch_available') upDetail = up.description;
  else if (up?.state === 'failed') upDetail = up.last_exception || `${up.failed_count} failed tries`;
  else if (up?.last_update_time) {
    const ago = Math.round((Date.now() - new Date(up.last_update_time).getTime()) / 1000);
    if (isFinite(ago) && ago >= 0) upDetail = `checked ${fmtDuration(ago)} ago`;
  }
  const s = (health && health.system) || {};
  const agnosOk = !s.agnos_expected || s.agnos_current === s.agnos_expected;
  const exited = (s.exited_processes || []).map(p => `${p.name} (${p.exit_code})`).join(', ');
  const body = kvText('Version', dev.version)
    + kv('Commit', dev.git_commit ? `<code>${escHtml(dev.git_commit.slice(0, 8))}</code>${dev.is_dirty ? ' ' + pill('warn', 'Local changes') : ''}` : null)
    + kvText('Commit date', dev.git_commit_date ? dev.git_commit_date.split(' ').slice(0, 2).join(' ') : null)
    + kv('Update', `${pill(st[0], st[1])}${upDetail ? ` <span class="muted">${escHtml(upDetail)}</span>` : ''}`)
    + kv('AGNOS', `${escHtml(s.agnos_current || NA)}${agnosOk ? '' : ' ' + pill('bad', `Needs ${s.agnos_expected}`)}`);
  const details = kvText('Repository', dev.git_repo)
    + kv('Dongle ID', dev.dongle_id ? `<code>${escHtml(dev.dongle_id)}</code>` : null)
    + kv('Serial', dev.hardware_serial ? `<code>${escHtml(dev.hardware_serial)}</code>` : null)
    + kvText('Boot slot', s.boot_slot)
    + kv('Checkout', s.checkout ? `<code>${escHtml(s.checkout)}</code>${s.checkout_is_symlink ? ' <span class="muted">(link)</span>' : ''}` : null)
    + kvText('Quickboot', fmtYesNo(s.prebuilt))
    + kvText('Updates turned off', fmtYesNo(s.disable_updates))
    + kvText('Last manager exit', s.last_manager_exit || 'None')
    + kvText('Last power drop', s.last_power_drop || 'None')
    + kvText('Exited with errors', exited || 'None');
  return card({
    icon: 'code', title: 'Software', pill: exited ? pill('warn', 'Process errors') : '',
    headline: escHtml(dev.branch || NA), sub: escHtml(dev.git_repo || ''),
    body: `<div>${body}</div><div class="c-actions"><button type="button" class="btn btn-sm" onclick="checkForUpdate(this)" ${busy ? 'disabled' : ''}>Check for updates</button></div>`,
    details,
  });
}

function checkForUpdate(btn) {
  if (btn) btn.disabled = true;
  api('/api/update/check', { method: 'POST' })
    .then(() => toast('Checking for updates', 'info'))
    .catch(() => { toast('Could not start the check: the updater may not be running', 'error'); if (btn) btn.disabled = false; });
}

/* ── Driving model: which one drives, on which GPU ── */
function dashModel(m) {
  const slot = drivingSlot(m);
  const dm = (m.slots && m.slots[slot]) || {};
  const other = slot === 'chestnut' ? 'qcom' : 'chestnut';
  const om = m.slots && m.slots[other];
  const fallback = m.activeSource === 'chestnut' && slot === 'qcom';
  const body = kvText('Runs on', MODEL_SLOTS[slot].runs)
    + kvText('Runner', dm.runner !== undefined ? fmtRunner(dm.runner) : 'Stock')
    + kvText('Generation', dm.generation)
    + kvText('Release channel', dm.environment)
    + kvText('20 Hz', dm.is20hz !== undefined ? fmtYesNo(dm.is20hz) : null)
    + (om ? kvText(MODEL_SLOTS[other].label, om.displayName || om.internalName || 'Built-in') : '');
  return card({
    icon: 'model', title: 'Driving model',
    pill: fallback ? pill('warn', 'Large model not ready') : pill('ok', 'Drives'),
    headline: escHtml(dm.displayName || dm.internalName || 'Built-in model'), sub: escHtml(MODEL_SLOTS[slot].label),
    body: `<div>${body}</div>`, link: ['Models', "navigateTo('models')"],
  });
}

/* ── Compute: the comma, its GPU and the external GPU ── */
function dashChestnut(c) {
  const tone = { ready: 'ok', active: 'ok', bootloader: 'warn', uncompiled: 'warn', not_ready: 'warn', degraded_link: 'warn' }[c.hardware_state] || 'bad';
  const state = c.loading ? pill('info', 'Loading the model') : pill(tone, c.hardware_state_label || 'Unknown');
  const hot = lvl => (lvl === 'critical' ? ' ' + pill('bad', 'Hot') : lvl === 'warn' ? ' ' + pill('warn', 'Warm') : '');
  let rows = kv('State', state + (c.model_error ? ' ' + pill('bad', 'Model failed to load') : '')
    + (c.valid === false ? ' ' + pill('warn', 'Stale') : c.valid == null ? ' ' + pill('idle', 'No reading yet') : ''));
  if (c.gpu_usage_percent !== undefined && c.powered !== false) {
    rows += kvText('Load', `${fmtPct(c.gpu_usage_percent)} at ${c.gpu_clock_mhz ?? NA} MHz`)
      + kv('Temperature', escHtml(fmtTemp(c.temp_c)) + hot(c.temp_level) + (c.memory_temp_c != null ? ` <span class="muted">memory ${escHtml(fmtTemp(c.memory_temp_c))}</span>${hot(c.memory_temp_level)}` : ''))
      + kvText('Power', c.power_draw_w != null ? `${c.power_draw_w.toFixed(1)} W${c.power_limit_w ? ' of ' + c.power_limit_w.toFixed(0) + ' W' : ''}` : null)
      + kvText('Fan', c.fan_speed_rpm != null ? `${c.fan_speed_rpm} rpm` : null);
  }
  rows += kv('USB link', c.usb ? `${c.usb.speed_mbps} Mbps ${c.usb.slow ? pill('warn', 'Slow, check the cable') : pill('ok', 'Good')}` : null)
    + kvText('PCIe link', c.pcie_link_label);
  if (c.firmware) {
    const fw = c.firmware;
    const fwp = fw.in_progress ? pill('info', `Flashing, try ${fw.attempt} of ${fw.max_attempts}`) : fw.failed ? pill('bad', 'Flash failed')
      : fw.mismatch ? pill('warn', 'Update needed') : pill('ok', 'Up to date');
    rows += kv('Firmware', `<code>${escHtml(fw.detected_version || NA)}</code> ${fwp}`);
    if (fw.failed && fw.last_error) rows += `<div class="c-text" style="color:var(--red)">${escHtml(fw.last_error)}</div>`;
  }
  const more = (c.usb && c.usb.usb3_lane && c.usb.usb3_lane !== 'unknown' ? kvText('USB3 lane', c.usb.usb3_lane) : '')
    + (c.usb && c.usb.link_error_count ? kvText('Link errors', c.usb.link_error_count) : '')
    + kv('Supply', c.supply_voltage != null ? `${(c.supply_voltage / 1000).toFixed(2)} V${c.supply_current != null ? ', ' + (c.supply_current / 1000).toFixed(2) + ' A' : ''}${c.supply_fault ? ' ' + pill('bad', 'Fault') : ''}` : null);
  const alerts = (c.alerts || []).map(a => notice(a.severity >= 1 ? 'bad' : a.severity < 0 ? 'info' : 'warn', 'External GPU', a.text)).join('');
  return { rows, more, alerts };
}

function dashCompute(t, g) {
  const d = t.device || {};
  const th = (d.thermal_status || '').toLowerCase();
  const thTone = th === 'red' || th === 'danger' ? 'bad' : th === 'yellow' ? 'warn' : 'ok';
  const st = g.status || {}, clk = g.clock || {};
  const device = `<div class="kv-h">The comma</div>`
    + kv('CPU', `${fmtPct(d.cpu_pct)} ${dashBar(d.cpu_pct)}`)
    + kv('Memory', `${fmtPct(d.memory_pct)} ${dashBar(d.memory_pct)}`)
    + kv('Temperature', `${escHtml(fmtTemp(d.temp_c))} ${pill(thTone, { ok: 'Normal', green: 'Normal', yellow: 'Warm', red: 'Hot', danger: 'Too hot' }[th] || 'Unknown')}`);
  const gpuState = !st.present ? pill('bad', 'Missing') : st.throttled ? pill('warn', 'Throttled by heat') : st.active ? pill('ok', 'Busy') : pill('idle', 'Idle');
  const gpu = `<div class="kv-h">GPU <span class="muted" style="text-transform:none;letter-spacing:0">${escHtml(g.model || '')}</span></div>`
    + kv('State', gpuState + (st.max_mode ? ' ' + pill('info', 'Max clock') : ''))
    + kvText('Load', fmtPct(g.busy_percent))
    + kvText('Clock', clk.current_mhz != null ? `${clk.current_mhz} MHz of ${clk.max_mhz ?? NA}` : null)
    + kvText('Temperature', g.temps_c && g.temps_c.length ? g.temps_c.map(v => fmtTemp(v)).join(' / ') : null);
  let ext = '', more = '', alerts = '';
  if (g.chestnut) {
    const c = dashChestnut(g.chestnut);
    ext = `<div class="kv-h">External GPU</div>${c.rows}`;
    more = c.more;
    alerts = c.alerts;
  }
  const hist = (g.clocks || []).filter(c => c.pct > 0);
  const details = kvText('Governor', clk.governor)
    + kvText('Minimum clock', clk.min_mhz != null ? `${clk.min_mhz} MHz` : null)
    + (g.power ? kvText('Power levels', `${g.power.min_pwrlevel} to ${g.power.max_pwrlevel} of ${g.power.num_pwrlevels} (default ${g.power.default_pwrlevel})`) : '')
    + (g.power && g.power.reset_count != null ? kvText('GPU resets', g.power.reset_count) : '')
    + (st.thermal_pwrlevel > 0 ? kvText('Heat limit', `power level ${st.thermal_pwrlevel}`) : '')
    + (hist.length ? `<div class="kv-h">Time at each clock</div>` + hist.map(c => kv(`${c.mhz} MHz`, `${fmtPct(c.pct)} ${dashBar(c.pct)}`)).join('') : '')
    + (more ? `<div class="kv-h">External GPU</div>${more}` : '');
  return card({
    icon: 'device', title: 'Compute', pill: pill(thTone, thTone === 'ok' ? 'Cool' : thTone === 'warn' ? 'Warm' : 'Hot'),
    headline: escHtml(fmtTemp(d.temp_c)), sub: `CPU ${fmtPct(d.cpu_pct)} · memory ${fmtPct(d.memory_pct)}`,
    body: `${alerts}<div class="c-cols"><div>${device}${gpu}</div>${ext ? `<div>${ext}</div>` : ''}</div>`, details,
  });
}

function dashBar(pct) {
  if (pct === null || pct === undefined || !isFinite(pct)) return '';
  const tone = pct >= 90 ? ' bad' : pct >= 75 ? ' warn' : '';
  return `<span class="bar${tone}" style="width:70px"><i style="width:${Math.min(100, Math.max(0, pct))}%"></i></span>`;
}

/* ── Storage ── */
function dashStorage(st, t) {
  const gb = b => `${(b / 1073741824).toFixed(1)} GB`;
  const free = t?.device?.free_space_pct;
  const row = (label, u) => (u ? kv(label, `${gb(u.used)} of ${gb(u.total)} ${dashBar(u.pct)}`) : '');
  // logs, models and crashes are folders on the data partition: same numbers, shown once
  const tone = free == null ? 'idle' : free < 5 ? 'bad' : free < 15 ? 'warn' : 'ok';
  return card({
    icon: 'disk', title: 'Storage', pill: pill(tone, tone === 'ok' ? 'Enough space' : tone === 'idle' ? 'Unknown' : 'Low on space'),
    headline: free != null ? `${fmtPct(free)} free` : NA, sub: st.data ? `${gb(st.data.free)} free on the data partition` : '',
    body: `<div>${row('System', st.root)}${row('Data', st.data)}</div>`,
  });
}

/* ── Device GPS: the comma's own receiver (the car's GPS is on Vehicle) ── */
function dashGps(g) {
  const fix = g && !g.error && g.has_fix;
  if (!fix) {
    const sats = g && !g.error && g.satellites != null ? g.satellites : null;
    return card({
      icon: 'gps', title: 'Device GPS', cls: 'c-bad', pill: pill('bad', 'Not working'),
      headline: 'No fix', sub: 'Position, speed, heading and altitude are hidden until it has one.',
      body: `<div>${kvText('Satellites seen', sats)}${kvText('Since PitStop started', 'No fix')}</div>
        <div class="c-text">The comma's GPS has not had a fix on this car. The car's own GPS works and is what navigation uses.</div>`,
      link: ["Car's GPS on Vehicle", "navigateTo('vehicle')"],
    });
  }
  return card({
    icon: 'gps', title: 'Device GPS', pill: pill('ok', 'Fix'),
    headline: `${g.latitude.toFixed(5)}, ${g.longitude.toFixed(5)}`, sub: `${g.satellites ?? NA} satellites`,
    body: `<div>${kvText('Accuracy', fmtLen(g.accuracy, 1))}${kvText('Speed', fmtSpeed(g.speed, 1))}${kvText('Heading', fmtDeg(g.bearing, { digits: 0 }))}${kvText('Altitude', fmtLen(g.altitude))}</div>`,
  });
}

/* ── Connection: network, cloud, sunnylink; the hotspot has its own card ── */
const WIFI_METERED = [['unknown', 'Auto'], ['yes', 'Metered'], ['no', 'Unmetered']];
let wifiMetered = null;
let wifiMeteredFor = null;

function dashNetwork(n, s) {
  const type = n.type ? ({ wifi: 'Wi-Fi', cell: 'Cellular', ethernet: 'Ethernet' })[n.type] || n.type : 'Offline';
  const sig = { great: 'ok', good: 'ok', moderate: 'warn', poor: 'bad' }[n.strength] || 'idle';
  if (n.type !== wifiMeteredFor) { wifiMeteredFor = n.type; setTimeout(loadWifiMetered, 0); }
  const slPill = !s.enabled ? pill('idle', 'Turned off') : s.online ? pill('ok', 'Online') : pill('warn', 'Offline');
  const body = kv('Signal', n.strength ? pill(sig, n.strength[0].toUpperCase() + n.strength.slice(1)) : null)
    + kv('comma cloud', n.last_athena_ping != null ? `${pill('ok', 'Connected')} <span class="muted">${fmtDuration(n.last_athena_ping)} ago</span>` : pill('warn', 'Offline'))
    + kv('sunnylink', slPill + (s.temp_fault ? ' ' + pill('warn', 'Temporary fault') : ''))
    + kv('Metered', n.metered != null ? fmtYesNo(n.metered) : null)
    + `<div class="kv" id="wifi-metered-row" ${wifiMetered && wifiMetered.wifi ? '' : 'hidden'}><span class="kv-l">Wi-Fi usage</span><span class="kv-v" id="wifi-metered-ctl">${wifiMeteredCtl()}</span></div>`;
  const details = kvText('IP address', n.device_ip) + kvText('Gateway', n.gateway) + kv('MAC', n.mac ? `<code>${escHtml(n.mac)}</code>` : null)
    + (n.tech ? kvText('Technology', n.tech) : '') + (n.net_state ? kvText('Cell state', n.net_state) : '')
    + (n.wwanTx || n.wwanRx ? kvText('Cellular sent', fmtSize(n.wwanTx || 0)) + kvText('Cellular received', fmtSize(n.wwanRx || 0)) : '')
    + kvText('sunnylink registered', fmtYesNo(s.registered)) + kvText('sunnylink ready', fmtYesNo(s.ready));
  return card({
    icon: 'net', title: 'Connection', pill: !n.type ? pill('bad', 'Offline') : n.last_athena_ping == null ? pill('warn', 'No cloud') : pill('ok', 'Online'),
    headline: escHtml(type), sub: n.device_ip ? escHtml(n.device_ip) : '', body: `<div>${body}</div>`, details,
  });
}

async function loadWifiMetered() {
  try { wifiMetered = await api('/api/network/wifi-metered', { silent: true }); } catch { wifiMetered = null; }
  renderWifiMetered();
}

function wifiMeteredCtl() {
  if (!wifiMetered || !wifiMetered.wifi) return '';
  return `<div class="seg seg-sm" role="radiogroup" aria-label="Wi-Fi usage on ${escHtml(wifiMetered.wifi)}" title="Applies to ${escHtml(wifiMetered.wifi)}. Metered stops large uploads and map downloads on it; Auto uses what the network reports.">` +
    WIFI_METERED.map(([v, l]) => `<button type="button" class="seg-btn ${wifiMetered.metered === v ? 'active' : ''}"
      role="radio" aria-checked="${wifiMetered.metered === v}" onclick="setWifiMetered('${v}')">${l}</button>`).join('') + '</div>';
}

function renderWifiMetered() {
  const row = document.getElementById('wifi-metered-row');
  const ctl = document.getElementById('wifi-metered-ctl');
  if (!row || !ctl) return;
  row.hidden = !(wifiMetered && wifiMetered.wifi);
  ctl.innerHTML = wifiMeteredCtl();
}

async function setWifiMetered(v) {
  try {
    wifiMetered = await api('/api/network/wifi-metered', { method: 'PUT', body: JSON.stringify({ value: v }) });
    toast(`${wifiMetered.wifi}: ${WIFI_METERED.find(m => m[0] === v)[1]}`, 'success');
  } catch {}
  renderWifiMetered();
}

/* ── Hotspot (hotspot.py) and the Tesla keep-online answer on it (fathership.py).
   wlan0 is one radio: turning the hotspot on drops the comma's Wi-Fi, so the page may lose it until it joins the hotspot. */
let hotspot = null;
let hotspotActiveSeen = null;
let hotspotClients = null;
let hotspotShowPw = false;

function dashHotspotFollow() {
  const n = _d('network');
  if (!n) return;
  hotspotClients = n.hotspot && n.hotspot.active ? n.hotspot.clients : null;
  const active = !!(n.hotspot && n.hotspot.active);
  if (active !== hotspotActiveSeen) { hotspotActiveSeen = active; loadHotspot(); } else renderHotspot();
}

async function loadHotspot() {
  try { hotspot = await api('/api/network/hotspot', { silent: true }); } catch { hotspot = null; }
  renderHotspot();
}

const hotspotSwitch = (label, on, fn) => switchBtn(label, on, fn);

function renderHotspot() {
  if (!document.getElementById('dc-hotspot')) return;
  if (!hotspot) { setCard('dc-hotspot', card({ icon: 'hotspot', title: 'Hotspot', body: emptyWaiting('Reading the hotspot') })); return; }
  if (!hotspot.exists) {
    setCard('dc-hotspot', card({ icon: 'hotspot', title: 'Hotspot', pill: pill('idle', 'Not set up'),
      body: '<div class="c-text">Open Network on the comma screen once to create it.</div>' }));
    return;
  }
  const pw = hotspot.password || '';
  const body = kv('Hotspot', hotspotSwitch('Hotspot', hotspot.active, 'setHotspotActive') + (hotspot.pending ? ' ' + pill('info', hotspot.pending[0].toUpperCase() + hotspot.pending.slice(1)) : ''))
    + kv('Password', `<code>${hotspotShowPw ? escHtml(pw) : '•'.repeat(pw.length)}</code>
        <button type="button" class="btn btn-sm" onclick="hotspotShowPw=!hotspotShowPw;renderHotspot()">${hotspotShowPw ? 'Hide' : 'Show'}</button>
        <button type="button" class="btn btn-sm" onclick="editHotspotPassword()">Edit</button>`)
    + kv('Address', `<code>${escHtml(hotspot.gateway)}</code> <button type="button" class="btn btn-sm" onclick="editHotspotGateway()">Edit</button>`)
    + (hotspot.active ? kvText('Connected devices', hotspotClients ?? hotspot.clients) : '')
    + kv('Keep a Tesla on it', hotspotSwitch('Keep a Tesla on the hotspot', hotspot.tesla_online, 'setHotspotTesla'));
  setCard('dc-hotspot', card({
    icon: 'hotspot', title: 'Hotspot', pill: hotspot.active ? pill('ok', 'On') : pill('idle', 'Off'),
    headline: escHtml(hotspot.ssid), body: `<div>${body}</div><div class="c-text">Keep a Tesla on it answers the car's internet check, so it stays on the hotspot instead of switching to LTE.</div>`,
  }));
}

async function putHotspot(body, done) {
  try {
    hotspot = await api('/api/network/hotspot', { method: 'PUT', body: JSON.stringify(body) });
    toast(done, 'success');
    if (hotspot.pending) setTimeout(loadHotspot, 8000);  // the change runs after the reply: check back once it had time
  } catch {}
  renderHotspot();
}

function setHotspotActive(on) {
  if (!hotspot || on === hotspot.active) return;
  const wifi = wifiMetered && wifiMetered.wifi ? `<b>${escHtml(wifiMetered.wifi)}</b>` : 'its Wi-Fi';
  const body = on
    ? `<p>The comma leaves ${wifi} while the hotspot is on. If this page reaches it over that Wi-Fi, it loses it: join
       <b>${escHtml(hotspot.ssid)}</b> and open <b>http://${escHtml(hotspot.gateway)}</b> to get back.</p>`
    : `<p>Everything on <b>${escHtml(hotspot.ssid)}</b> drops, and the comma goes back to its saved Wi-Fi.</p>`;
  showModal(on ? 'Turn on the hotspot' : 'Turn off the hotspot', body, [
    { label: 'Cancel' },
    { label: on ? 'Turn on' : 'Turn off', cls: 'btn-primary', action: `putHotspot({active:${on}},'Hotspot ${on ? 'starting' : 'stopping'}')` },
  ]);
}

function setHotspotTesla(on) {
  if (!hotspot || on === hotspot.tesla_online) return;
  putHotspot({ tesla_online: on }, on ? 'A Tesla on the hotspot stays on it' : 'The Tesla internet check is no longer answered');
}

const HOTSPOT_RESTART_NOTE = '<p>The hotspot is on: it restarts, and everything on it reconnects.</p>';

function editHotspotPassword() {
  showModal('Hotspot password', `
    <input type="text" id="hotspot-pw-input" class="param-edit-input" value="${escHtml(hotspot.password || '')}"
      minlength="8" maxlength="63" autocomplete="off" spellcheck="false" style="margin-top:0.5rem">
    <p class="c-text">8 to 63 characters.</p>${hotspot.active ? HOTSPOT_RESTART_NOTE : ''}`, [
    { label: 'Cancel' },
    { label: 'Save', cls: 'btn-primary', action: 'saveHotspotPassword()' },
  ]);
}

function saveHotspotPassword() {
  const pw = document.getElementById('hotspot-pw-input').value;
  if (pw === hotspot.password) return;
  if (pw.length < 8 || pw.length > 63) { toast('The password needs 8 to 63 characters', 'error'); return; }
  putHotspot({ password: pw }, 'Hotspot password changed');
}

function editHotspotGateway() {
  showModal('Hotspot address', `
    <input type="text" id="hotspot-gw-input" class="param-edit-input" value="${escHtml(hotspot.gateway)}"
      inputmode="decimal" autocomplete="off" spellcheck="false" style="margin-top:0.5rem">
    <p class="c-text">Any IPv4 address; a private one (10.x, 172.16-31.x or 192.168.x) is the usual choice.
      Devices on the hotspot get addresses in its /24, and PitStop is at http://&lt;address&gt; from there.
      A public address hides the real hosts of that /24 from devices on the hotspot.</p>${hotspot.active ? HOTSPOT_RESTART_NOTE : ''}`, [
    { label: 'Cancel' },
    { label: `Default (${escHtml(hotspot.default_gateway)})`, action: `saveHotspotGateway('${escHtml(hotspot.default_gateway)}')` },
    { label: 'Save', cls: 'btn-primary', action: 'saveHotspotGateway()' },
  ]);
}

function saveHotspotGateway(ip) {
  const gw = (ip || document.getElementById('hotspot-gw-input').value).trim();
  if (gw === hotspot.gateway) return;
  putHotspot({ gateway: gw }, `Hotspot address set to ${gw}`);
}

/* ── Cameras (cameras.js): the encoder only runs while openpilot is onroad ── */
function dashCameras() {
  const el = document.getElementById('dc-cameras');
  if (!el) return;
  const btn = document.getElementById('ck-cam-toggle');
  const note = document.getElementById('ck-cam-note');
  const st = document.getElementById('dc-cam-pill');
  if (!btn || !note || !st) return;
  const off = APP.offroad;
  if (off && CKCAM.on) ckCamStop();
  btn.disabled = off;
  el.classList.toggle('c-off', off);
  st.innerHTML = off ? pill('idle', 'Car off') : CKCAM.on ? pill('ok', 'Showing') : pill('info', 'Ready');
  if (!CKCAM.on) {
    note.textContent = off ? 'The cameras can only be shown while openpilot is running, with the car on.'
                           : 'Off. Show cameras to see the front, wide and inside cameras.';
  }
}
document.addEventListener('app-status', () => { if (currentPage === 'dashboard') { dashCameras(); dashStrip(); } });

/* ── Processes: what the manager runs, and the services openpilot talks over ── */
function dashProcesses(d) {
  const procs = (d.processes || []).slice().sort((a, b) => {
    const r = p => (p.should_run && !p.running ? 0 : p.running ? 1 : 2);
    return r(a) - r(b) || a.name.localeCompare(b.name);
  });
  // like health.py: only a process that should run and exited with an error code is a problem
  const state = p => (p.should_run && !p.running ? (p.exit_code ? pill('bad', `Crashed, code ${p.exit_code}`) : pill('warn', 'Not running yet'))
    : p.running ? pill('ok', 'Running') : p.exit_code ? pill('warn', `Exited, code ${p.exit_code}`) : pill('idle', 'Not needed now'));
  const running = procs.filter(p => p.running).length;
  const broken = procs.filter(p => p.should_run && !p.running && p.exit_code).length;
  const svc = d.services || [];
  const svcBad = svc.filter(s => !s.alive || !s.valid).length;
  const procTable = `<div class="tbl-wrap"><table class="tbl"><thead><tr><th scope="col">Process</th><th scope="col">State</th></tr></thead><tbody>
    ${procs.map(p => `<tr><td><code>${escHtml(p.name)}</code></td><td>${state(p)}</td></tr>`).join('')}</tbody></table></div>`;
  const svcTable = svc.length ? `<div class="tbl-wrap"><table class="tbl"><thead><tr><th scope="col">Service</th><th scope="col">Alive</th><th scope="col">Valid</th><th scope="col" class="num">Readers</th></tr></thead><tbody>
    ${svc.map(s => `<tr><td><code>${escHtml(s.name)}</code></td><td>${s.alive ? pill('ok', 'Yes') : pill(APP.offroad ? 'idle' : 'bad', 'No')}</td>
      <td>${s.valid ? pill('ok', 'Yes') : pill(APP.offroad ? 'idle' : 'warn', 'No')}</td><td class="num">${s.readers != null ? `${s.readers} of 15` : NA}</td></tr>`).join('')}</tbody></table></div>` : '';
  return card({
    icon: 'list', title: 'Processes', cls: 'dash-proc',
    pill: broken ? pill('bad', `${broken} crashed`) : pill('ok', 'No crashes'),
    headline: `${running} running`, sub: `of ${procs.length} processes${APP.offroad ? ', the car is off so most are stopped' : ''}`,
    body: procTable,
    details: svc.length ? `<p class="c-text">Messages openpilot depends on. Parked, they are not sent, so No is normal then.${svcBad && !APP.offroad ? ` ${svcBad} have a problem while driving.` : ''}</p>${svcTable}` : '',
  });
}

/* the error count on the Logs tab (and the Tools menu), from the last 50 openpilot errors */
function updateLogsErrorBadge() {
  if (LIVE.watches['badge:errors']) return;
  liveWatch('badge:errors', '/api/logs?source=swaglog&level=40&limit=50', 10000, (entries, st) => {
    if (st !== 200) return;
    const n = entries ? entries.length : 0;
    for (const id of ['nav-logs-badge', 'nav-tools-badge']) {
      const b = document.getElementById(id);
      if (!b) continue;
      b.textContent = n >= 50 ? '50+' : String(n);
      b.classList.toggle('hidden', !n);
      b.title = `${n >= 50 ? 'At least 50' : n} openpilot errors in the log`;
    }
  });
}

/* ── Reset web UI (view menu) ── */
function resetWebUI() {
  showModal('Reset web UI', '<p>Forget everything this browser saved for PitStop (theme, text size, last page, filters) and reload?</p>', [
    { label: 'Cancel', cls: '' },
    { label: 'Reset', action: 'doResetWebUI()', cls: 'btn-danger' },
  ]);
}

function doResetWebUI() {
  localStorage.clear();
  toast('Cleared. Reloading', 'info');
  setTimeout(() => location.reload(), 500);
}
