/* ============ DASHBOARD ============ */
function fmtMps(v) {
  if (v === null || v === undefined) return '—';
  return (v * 3.6).toFixed(1) + ' km/h';
}
function fmtPct(v) {
  if (v === null || v === undefined) return '—';
  return v.toFixed(1) + '%';
}
function fmtTemp(v) {
  if (v === null || v === undefined) return '—';
  return v.toFixed(1) + ' °C';
}

/* ── Status strip: the state at a glance ── */
const DASH_ICONS = {
  car: '<path d="M5 16h14M6.5 16l1.4-5.2A2 2 0 0 1 9.8 9.3h4.4a2 2 0 0 1 1.9 1.5L17.5 16M4 16v3h2.5v-1.5h11V19H20v-3l-1.2-1.1M8 13.5h.01M16 13.5h.01" />',
  code: '<path d="M8 8l-4 4 4 4M16 8l4 4-4 4M13.5 5l-3 14" />',
  model: '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1" />',
  device: '<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9.5" y="9.5" width="5" height="5" rx="0.5"/><path d="M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3" />',
  net: '<path d="M2.5 9a14 14 0 0 1 19 0M5.5 12.5a9.5 9.5 0 0 1 13 0M8.6 15.8a5 5 0 0 1 6.8 0" /><circle cx="12" cy="19" r="1.2"/>',
  health: '<path d="M12 21s-7.5-4.6-9.2-9.5C1.6 7.9 4 5 7 5c2 0 3.6 1.2 5 3 1.4-1.8 3-3 5-3 3 0 5.4 2.9 4.2 6.5C19.5 16.4 12 21 12 21z" /><path d="M7 12.5h2.5l1.5-2.5 2 4 1.5-1.5H17" />',
};
const _dashTiles = {};

function dashTile(id, icon, label, main, sub, state, onclick) {
  _dashTiles[id] = `<div class="dash-tile ${state || ''}"${onclick ? ` onclick="${onclick}"` : ''}>
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${DASH_ICONS[icon]}</svg>
    <div class="t-body"><div class="t-label">${label}</div><div class="t-main">${main}</div><div class="t-sub">${sub || '&nbsp;'}</div></div>
  </div>`;
  const el = document.getElementById('dash-strip');
  if (el) el.innerHTML = ['car', 'software', 'model', 'device', 'net', 'health'].map(k => _dashTiles[k] || '').join('');
}

function prettyFingerprint(fp) {
  if (!fp) return '';
  return fp.split('_').map(w => /^(HW\d|[A-Z]{1,2}\d*)$/.test(w) && w.length <= 3 ? w : w[0] + w.slice(1).toLowerCase()).join(' ');
}

function renderDashStrip({ device, status, telemetry, updateStatus, model, modelSlot, network, sunnylink }) {
  const car = (telemetry && telemetry.car) || {};
  const motion = (telemetry && telemetry.motion) || {};
  const offroad = status ? status.is_offroad : true;
  const speed = motion.speed_ms != null ? fmtMps(motion.speed_ms) : '';
  dashTile('car', 'car', prettyFingerprint(car.fingerprint) || 'Car',
    offroad ? 'Parked' : 'Driving', offroad ? `Ignition ${telemetry && telemetry.ignition ? 'on' : 'off'}` : speed,
    offroad ? '' : 'ok live');

  const u = updateStatus || {};
  const upd = { ready: ['Update ready', 'info'], failed: ['Update failed', 'bad'], downloading: ['Downloading update', 'info'],
                checking: ['Checking for updates', 'info'] }[u.state] || ['Up to date', 'ok'];
  dashTile('software', 'code', 'Software', escHtml((device && device.branch) || '—'),
    `${device && device.git_commit ? device.git_commit.slice(0, 8) + ' · ' : ''}${upd[0]}`, upd[1],
    "document.getElementById('card-device').scrollIntoView({behavior:'smooth'})");

  dashTile('model', 'model', 'Driving model', escHtml(model.displayName || model.internalName || 'Default model'),
    MODEL_SLOTS[modelSlot] ? MODEL_SLOTS[modelSlot].label : '', 'info', "navigateTo('models')");

  const dev = (telemetry && telemetry.device) || {};
  const th = (dev.thermal_status || '').toLowerCase();
  dashTile('device', 'device', 'Device', dev.temp_c != null ? `${dev.temp_c.toFixed(0)} °C` : '—',
    `CPU ${dev.cpu_pct != null ? dev.cpu_pct.toFixed(0) : '—'}% · RAM ${dev.memory_pct != null ? dev.memory_pct.toFixed(0) : '—'}%`,
    th === 'red' || th === 'danger' ? 'bad' : th === 'yellow' ? 'warn' : 'ok');

  const n = network || {};
  const online = !!(sunnylink && sunnylink.enabled && sunnylink.online);
  const cloud = n.last_athena_ping != null ? `cloud ${fmtDuration(n.last_athena_ping)} ago` : 'cloud offline';
  dashTile('net', 'net', 'Connection', n.type ? `${escHtml(({ wifi: 'Wi-Fi', cell: 'Cellular', ethernet: 'Ethernet' })[n.type] || n.type)}${n.strength ? ' · ' + escHtml(n.strength) : ''}` : 'Offline',
    `${cloud}${sunnylink ? ' · sunnylink ' + (online ? 'on' : 'off') : ''}`, !n.type ? 'bad' : n.last_athena_ping == null ? 'warn' : 'ok');
}

function renderHealthTile(h) {
  if (!h) { dashTile('health', 'health', 'Health', '—', 'no data', ''); return; }
  const n = h.problems.length;
  const crit = h.problems.some(p => p.severity === 'critical');
  dashTile('health', 'health', 'Health', n ? `${n} issue${n === 1 ? '' : 's'}` : 'All good',
    n ? escHtml(h.problems[0].text) : 'no problems found', n ? (crit ? 'bad' : 'warn') : 'ok',
    "document.getElementById('card-health').scrollIntoView({behavior:'smooth'})");
}

function renderTelemetryCard(t) {
  if (!t) { document.getElementById('card-telemetry').querySelector('.card-body').textContent = 'No data'; return; }
  const ign = t.ignition;
  const ignBadge = ign === null
    ? '<span class="badge-ign badge-ign-unknown">—</span>'
    : ign
      ? '<span class="badge-ign badge-ign-on">ON</span>'
      : '<span class="badge-ign badge-ign-off">OFF</span>';
  const car = t.car || {};
  const motion = t.motion || {};
  const standstillBadge = motion.standstill === true ? ' <span class="badge-ign badge-ign-off">STOPPED</span>' : '';
  document.getElementById('card-telemetry').querySelector('.card-body').innerHTML = `
    <div class="row"><span class="label">Ignition</span><span class="value">${ignBadge}</span></div>
    <div class="row"><span class="label">Car</span><span class="value">${escHtml(car.brand || '—')}</span></div>
    <div class="row"><span class="label">Fingerprint</span><span class="value" style="font-size:0.72rem">${escHtml(car.fingerprint || '—')}</span></div>
    ${car.vin ? `<div class="row"><span class="label">VIN</span><span class="value" style="font-size:0.72rem">${escHtml(car.vin)}</span></div>` : ''}
    <div class="row"><span class="label">Speed</span><span class="value">${fmtMps(motion.speed_ms)}${standstillBadge}</span></div>
  `;
}

function renderSystemCard(t, status) {
  const el = document.getElementById('card-system').querySelector('.card-body');
  if (!t) { el.textContent = 'No data'; return; }
  const dev = t.device || {};
  el.innerHTML = `
    <div class="row"><span class="label">CPU</span><span class="value">${fmtPct(dev.cpu_pct)}</span></div>
    <div class="row"><span class="label">RAM</span><span class="value">${fmtPct(dev.memory_pct)}</span></div>
    <div class="row"><span class="label">Temp</span><span class="value">${fmtTemp(dev.temp_c)}</span></div>
    ${dev.thermal_status ? `<div class="row"><span class="label">Thermal</span><span class="value">${escHtml(dev.thermal_status)}</span></div>` : ''}
    ${status ? `
    <div class="row"><span class="label">Web UI</span><span class="value">${fmtBool(status.enabled)}</span></div>
    <div class="row"><span class="label">Offroad</span><span class="value">${fmtBool(status.is_offroad)}</span></div>
    ` : ''}
    <div class="row" style="margin-top:0.5rem;display:flex;gap:0.4rem;flex-wrap:wrap">
      <button class="btn btn-sm" onclick="restartOpenpilot()">Restart OP</button>
      <button class="btn btn-sm" onclick="restartPitstop()">Restart PitStop</button>
      <button class="btn btn-sm btn-danger" onclick="rebootDevice()">Reboot</button>
    </div>
  `;
}

/* ── GPU card ── */
function fmtMhz(v) {
  if (v === null || v === undefined) return '—';
  return v + ' MHz';
}

function fmtMbps(v) {
  if (v === null || v === undefined) return '—';
  return v + ' Mbps';
}

function renderGpuCard(g) {
  const el = document.getElementById('card-gpu').querySelector('.card-body');
  if (!g) { el.textContent = 'No data'; return; }
  const st = g.status || {};
  const clk = g.clock || {};
  const badges = [];
  if (st.present) badges.push('<span class="diag-badge diag-ok">DETECTED</span>');
  else badges.push('<span class="diag-badge diag-fail">MISSING</span>');
  if (st.present && st.active) badges.push('<span class="badge-ign badge-ign-on">ACTIVE</span>');
  else if (st.present) badges.push('<span class="badge-ign badge-ign-off">IDLE</span>');
  if (st.max_mode) badges.push('<span class="badge-ign badge-ign-on" title="GPU clock set to hardware max">MAX</span>');
  if (clk.governor) badges.push('<span class="badge-ign badge-ign-unknown">' + escHtml(clk.governor) + '</span>');
  if (st.throttled) badges.push('<span class="badge-ign badge-ign-off" title="currently throttled (thermal pwrlevel)">THERMAL THROTTLED</span>');

  let rows = `
    <div class="row"><span class="label">Status</span><span class="value"><span style="display:inline-flex;gap:0.3rem;flex-wrap:wrap">${badges.join('') || '—'}</span></span></div>
    <div class="row"><span class="label">Model</span><span class="value">${escHtml(g.model || '—')}</span></div>
    <div class="row"><span class="label">Load</span><span class="value">${fmtPct(g.busy_percent)}</span></div>
    <div class="row"><span class="label">Clock</span><span class="value">${fmtMhz(clk.current_mhz)} / max ${fmtMhz(clk.max_mhz)}</span></div>
    ${clk.min_mhz != null ? `<div class="row"><span class="label">Min Clock</span><span class="value">${fmtMhz(clk.min_mhz)}</span></div>` : ''}
  `;
  if (g.power) {
    const pw = g.power;
    rows += `<div class="row"><span class="label">Pwr Level</span><span class="value">${pw.min_pwrlevel != null && pw.max_pwrlevel != null ? 'L' + pw.min_pwrlevel + '..H' + pw.max_pwrlevel : '—'}${pw.default_pwrlevel != null ? ' (def ' + pw.default_pwrlevel + ')' : ''}${pw.num_pwrlevels != null ? ' [' + pw.num_pwrlevels + ' levels]' : ''}</span></div>`;
  }
  if (g.power && g.power.reset_count != null) {
    rows += `<div class="row"><span class="label">Resets</span><span class="value">${g.power.reset_count}</span></div>`;
  }
  rows += `<div class="row"><span class="label">GPU Temp</span><span class="value">${g.temps_c && g.temps_c.length ? g.temps_c.map(t => fmtTemp(t)).join(' / ') : '—'}</span></div>`;
  if (st.thermal_pwrlevel != null && st.thermal_pwrlevel > 0) {
    rows += `<div class="row"><span class="label">Thermal Limit</span><span class="value">pwrlevel ${st.thermal_pwrlevel}</span></div>`;
  }
  rows += `<div class="row"><span class="label">Thermal</span><span class="value">${g.thermal_status || '—'}</span></div>`;

  const histHtml = (g.clocks && g.clocks.length)
    ? `<div class="gpu-hist">${g.clocks.map(c => `
        <div class="gpu-hist-row">
          <span class="gpu-hist-label">${c.mhz}</span>
          <div class="gpu-hist-track"><div class="gpu-hist-fill" style="width:${Math.min(100, c.pct)}%"></div></div>
          <span class="gpu-hist-pct">${c.pct}%</span>
        </div>`).join('')}</div>`
    : '';

let chestnutHtml = '';
  if (g.chestnut) {
    const c = g.chestnut;
    const hasState = c.gpu_usage_percent !== undefined;
    const stateBadgeCls = {
      absent: 'diag-fail', bootloader: 'badge-ign-warn', firmware_mismatch: 'diag-fail',
      uncompiled: 'badge-ign-warn', not_ready_power: 'diag-fail', not_ready_pcie: 'diag-fail',
      not_ready: 'badge-ign-warn', degraded_link: 'badge-ign-warn',
      ready: 'badge-ign-on', active: 'badge-ign-on',
    };
    // ChestnutLoading is a fresher, more specific signal than hardware_state for
    // "mid-boot" - hardware can already read READY while the big model is still
    // being loaded, so this overrides the hardware-state badge rather than adding
    // a second one.
    const badgeCls = c.loading ? 'badge-ign-warn' : (stateBadgeCls[c.hardware_state] || 'diag-fail');
    const badgeLabel = c.loading ? 'Loading' : (c.hardware_state_label || '—');
    // .diag-badge/.badge-ign are the (unstyled) base classes; .diag-fail/.diag-ok
    // and .badge-ign-on/-off/-warn/-unknown are the color modifiers - both need
    // pairing with their own base, same as every other badge in this file.
    const stateBadge = badgeCls.startsWith('diag-')
      ? `<span class="diag-badge ${badgeCls}">${escHtml(badgeLabel)}</span>`
      : `<span class="badge-ign ${badgeCls}">${escHtml(badgeLabel)}</span>`;
    // distinct from hardware_state: hardware can be fully READY/ACTIVE while the
    // model load itself still failed (BIG_MODEL_TIMEOUT exceeded, etc.)
    const modelErrorBadge = c.model_error
      ? '<div class="row"><span class="label"></span><span class="value"><span class="diag-badge diag-fail">Model Load Failed</span></span></div>' : '';
    const telemetryBadge = c.valid === false
      ? ' <span class="badge-ign badge-ign-warn" title="last telemetry sample failed/was stale">STALE</span>'
      : c.valid == null ? ' <span class="badge-ign badge-ign-unknown" title="no telemetry sample received yet">NO SAMPLE</span>' : '';
    const tempBadgeCls = { ok: '', warn: 'badge-ign badge-ign-warn', critical: 'diag-badge diag-fail' };
    const tempVal = (v, level) => {
      const cls = tempBadgeCls[level] || '';
      return cls ? `<span class="${cls}">${fmtTemp(v)}</span>` : fmtTemp(v);
    };

    let stateRows = '<div class="row"><span class="label">Chestnut eGPU</span><span class="value">' + stateBadge + telemetryBadge + '</span></div>' + modelErrorBadge;
    if (hasState) {
      stateRows += '<div class="row"><span class="label">GPU</span><span class="value">' + fmtPct(c.gpu_usage_percent) + ' @ ' + fmtMhz(c.gpu_clock_mhz) + '</span></div>'
        + '<div class="row"><span class="label">Temp</span><span class="value">' + tempVal(c.temp_c, c.temp_level) + (c.memory_temp_c != null ? ' (mem ' + tempVal(c.memory_temp_c, c.memory_temp_level) + ')' : '') + '</span></div>'
        + '<div class="row"><span class="label">Power</span><span class="value">' + (c.power_draw_w != null ? c.power_draw_w.toFixed(1) + ' W' : '—') + (c.power_limit_w != null ? ' / ' + c.power_limit_w.toFixed(1) + ' W' : '') + '</span></div>'
        + '<div class="row"><span class="label">Fan</span><span class="value">' + (c.fan_speed_rpm != null ? c.fan_speed_rpm + ' RPM' : '—') + '</span></div>'
        + '<div class="row"><span class="label">PCIe Link</span><span class="value">' + escHtml(c.pcie_link_label || '—') + '</span></div>'
        + '<div class="row"><span class="label">Supply</span><span class="value">' + (c.supply_voltage != null ? (c.supply_voltage / 1000).toFixed(2) + ' V' : '—') + (c.supply_current != null ? ' @ ' + (c.supply_current / 1000).toFixed(2) + ' A' : '')
        + (c.supply_fault ? ' <span class="diag-badge diag-fail" title="supply fault reported by the ASM2464">FAULT</span>' : '') + '</span></div>';
    }
    let usbRow = '<div class="row"><span class="label">USB Link</span><span class="value">' + (c.usb ? fmtMbps(c.usb.speed_mbps) + ' ' + (c.usb.slow ? '<span class="badge-ign badge-ign-warn" title="Chestnut USB link is slow. Check the USB cable.">SLOW</span>' : '<span class="badge-ign badge-ign-on">OK</span>') : '—') + '</span></div>';
    const usbExtras = (c.usb && c.usb.usb3_lane && c.usb.usb3_lane !== 'unknown')
      ? '<div class="row"><span class="label">USB3 Lane</span><span class="value">' + escHtml(c.usb.usb3_lane) + '</span></div>' : '';
    const usbErrors = (c.usb && c.usb.link_error_count > 0)
      ? '<div class="row"><span class="label">Link Errors</span><span class="value">' + c.usb.link_error_count + '</span></div>' : '';
    let firmwareRow = '';
    if (c.firmware) {
      const fw = c.firmware;
      const fwStatus = fw.in_progress ? `Flashing… (attempt ${fw.attempt}/${fw.max_attempts})`
        : fw.failed ? `Flash Failed (${fw.attempt}/${fw.max_attempts} attempts)`
        : fw.mismatch ? 'Update Needed'
        : 'Up to Date';
      const fwCls = fw.in_progress ? 'badge-ign badge-ign-warn' : fw.failed || fw.mismatch ? 'diag-badge diag-fail' : 'badge-ign badge-ign-on';
      firmwareRow = '<div class="row"><span class="label">Firmware</span><span class="value">'
        + escHtml(fw.detected_version || '—') + ' (expected ' + escHtml(fw.expected_version || '—') + ') '
        + `<span class="${fwCls}" title="${fw.failed && fw.last_error ? escHtml(fw.last_error) : ''}">${escHtml(fwStatus)}</span>` + '</span></div>'
        + (fw.failed && fw.last_error ? '<div class="row"><span class="label"></span><span class="value" style="color:var(--red);font-size:0.85em">' + escHtml(fw.last_error) + '</span></div>' : '');
    }
    const alertsHtml = (c.alerts && c.alerts.length)
      ? c.alerts.map(a => {
          const cls = a.severity >= 1 ? 'diag-alert-crit' : a.severity < 0 ? 'diag-alert-info' : 'diag-alert-warn';
          return `<div class="diag-alert ${cls}">${escHtml(a.text)}</div>`;
        }).join('')
      : '';
    chestnutHtml = '<hr style="margin:6px 0;border-color:var(--border)">' + stateRows + usbRow + usbExtras + usbErrors + firmwareRow + alertsHtml;
  }

  el.innerHTML = rows + (histHtml ? `
    <details class="dash-details"><summary>Time at each frequency</summary>${histHtml}</details>` : '') + chestnutHtml;
}

/* ── Diagnostic card (services / alert / error badge) ── */
function renderDiagCard(d) {
  const body = document.getElementById('card-diag').querySelector('.card-body');
  const badge = document.getElementById('diag-summary-badge');
  if (!d || !d.services) { body.textContent = 'No data'; return; }

  const ok = d.services_ok;
  badge.className = ok ? 'diag-badge diag-ok' : 'diag-badge diag-fail';
  badge.textContent = ok ? 'OK' : 'ISSUES';

  let alertHtml = '';
  if (d.alert && d.alert.text1 && d.alert.type && !d.alert.type.includes('startupNoCar')) {
    const cls = d.alert.status === 'critical' ? 'diag-alert-crit' : 'diag-alert-warn';
    alertHtml = `<div class="diag-alert ${cls}">${escHtml(d.alert.text1)}${d.alert.text2 ? ' — ' + escHtml(d.alert.text2) : ''}</div>`;
  }

  const svcRows = d.services.map(s => {
    const rowCls = !s.alive ? 'diag-row-dead' : !s.valid ? 'diag-row-warn' : '';
    const readers = s.readers != null
      ? `<span class="diag-readers${s.readers >= 14 ? ' diag-readers-hi' : ''}">${s.readers}/15</span>` : '';
    return `<div class="diag-row ${rowCls}">
      <span class="diag-svc-name">${s.name}</span>
      <span class="diag-dots">
        <span class="diag-dot ${s.valid?'dot-ok':'dot-fail'}" title="valid">V</span>
        <span class="diag-dot ${s.alive?'dot-ok':'dot-fail'}" title="alive">A</span>
      </span>
      ${readers}
    </div>`;
  }).join('');

  body.innerHTML = alertHtml + svcRows;
  updateLogsErrorBadge();
}

/* ── System Health card ── */
function renderHealthCard(h) {
  const body = document.getElementById('card-health').querySelector('.card-body');
  const badge = document.getElementById('health-summary-badge');
  if (!h) { body.textContent = 'No data'; return; }

  badge.className = h.problems.length ? 'diag-badge diag-fail' : 'diag-badge diag-ok';
  badge.textContent = h.problems.length ? `${h.problems.length} ISSUE${h.problems.length === 1 ? '' : 'S'}` : 'OK';

  const row = (label, value) => `<div class="row"><span class="label">${label}</span><span class="value">${value ?? '—'}</span></div>`;
  const yn = v => (v === undefined || v === null) ? '—' : (v ? 'Yes' : 'No');
  const section = title => `<div class="section-title" style="margin-top:0.6rem">${title}</div>`;

  const problemsHtml = h.problems.map(p =>
    `<div class="diag-alert ${p.severity === 'critical' ? 'diag-alert-crit' : 'diag-alert-warn'}">${escHtml(p.text)}</div>`).join('');

  const s = h.system;
  const agnos = s.agnos_current === s.agnos_expected ? escHtml(s.agnos_current || '—') : `${escHtml(s.agnos_current || '—')} (needs ${escHtml(s.agnos_expected || '?')})`;
  const exited = s.exited_processes.map(p => `${escHtml(p.name)} (${p.exit_code})`).join(', ');
  let html = problemsHtml + section('System')
    + row('AGNOS', agnos) + row('Boot slot', escHtml(s.boot_slot || '—'))
    + row('Checkout', `${escHtml(s.checkout)}${s.checkout_is_symlink ? ' (symlinked)' : ''}`)
    + row('Quickboot', yn(s.prebuilt)) + row('Updates disabled', yn(s.disable_updates))
    + row('Last manager exit', escHtml(s.last_manager_exit || '—')) + row('Last power drop', escHtml(s.last_power_drop || '—'))
    + row('Exited with errors', exited || 'None');

  h.pandas.forEach((p, i) => {
    html += section(h.pandas.length > 1 ? `Panda ${i + 1}` : 'Panda')
      + row('Type', escHtml(p.type)) + row('Safety mode', `${escHtml(p.safety_model)} (param ${p.safety_param})`)
      + row('Alternative experience', escHtml(p.alternative_experience_flags.join(', ') || 'None'))
      + row('Controls allowed', yn(p.controls_allowed))
      + row('Lateral allowed', yn(p.controls_allowed_lateral)) + row('Longitudinal allowed', yn(p.controls_allowed_longitudinal))
      + row('Ignition', `line ${yn(p.ignition_line)}, CAN ${yn(p.ignition_can)}`) + row('Harness', escHtml(p.harness))
      + row('Power', `${p.voltage_v} V, ${p.current_a} A`) + row('Fan power', `${p.fan_power}%`) + row('Uptime', fmtDuration(p.uptime_s))
      + row('Safety blocked TX', p.safety_tx_blocked) + row('Safety invalid RX', p.safety_rx_invalid)
      + row('Faults', escHtml(p.faults.join(', ') || 'None'));
  });

  const m = h.mads;
  const steering = ['Remain active', 'Pause', 'Disengage'][m.steering_mode] ?? m.steering_mode;
  html += section('MADS')
    + row('Setting', m.setting_on ? 'On' : 'Off') + row('State', escHtml(m.state || '—'))
    + row('Enabled / active', `${yn(m.enabled)} / ${yn(m.active)}`) + row('Stalk toggle', yn(m.stalk_toggle))
    + row('Unified engagement', yn(m.unified_engagement)) + row('On brake', escHtml(String(steering)));

  const c = h.car;
  html += section('Car')
    + row('Fingerprint', escHtml(c.fingerprint || '—')) + row('Openpilot longitudinal', yn(c.op_long))
    + row('Alpha Longitudinal setting', yn(c.alpha_setting)) + row('PCM cruise', yn(c.pcm_cruise));

  body.innerHTML = html;
}

/* ── Processes card ── */
function renderProcessesCard(d) {
  const el = document.getElementById('card-processes').querySelector('.card-body');
  if (!d || !d.processes) { el.textContent = 'No data'; return; }
  const allProcs = d.processes.sort((a, b) => {
    if (a.running !== b.running) return a.running ? -1 : 1;
    return a.name.localeCompare(b.name);
  });
  el.innerHTML = allProcs.map(p => {
    const dotCls = p.running ? 'dot-ok' : 'dot-fail';
    const label = p.running ? 'RUN' : 'DEAD';
    return `<div class="row${p.running ? '' : ' row-dead'}"><span class="label">${escHtml(p.name)}</span><span class="value"><span class="diag-dot ${dotCls}" style="font-size:0.55rem;padding:0 0.3rem">${label}</span></span></div>`;
  }).join('');
}

// the error count on the Log tab, followed live once the dashboard has drawn it
function updateLogsErrorBadge() {
  if (LIVE.watches['badge:errors']) return;
  liveWatch('badge:errors', '/api/logs?source=swaglog&level=40&limit=50', 10000, (entries, st) => {
    const badge = document.getElementById('nav-logs-badge');
    if (!badge || st !== 200) return;
    if (entries && entries.length > 0) {
      badge.textContent = entries.length >= 50 ? '50+' : String(entries.length);
      badge.classList.remove('hidden');
    } else {
      badge.classList.add('hidden');
    }
  });
}

/* ── New dashboard card renderers ── */
function renderGpsCard(g) {
  const el = document.getElementById('card-gps').querySelector('.card-body');
  if (!g || g.error) { el.innerHTML = '<div class="row"><span class="label">Fix</span><span class="value">No GPS fix</span></div>'; return; }
  el.innerHTML = `
    <div class="row"><span class="label">Fix</span><span class="value">${g.has_fix ? '<span class="diag-dot dot-ok">OK</span>' : '<span class="diag-dot dot-fail">No</span>'}</span></div>
    <div class="row"><span class="label">Lat</span><span class="value">${g.latitude != null ? g.latitude.toFixed(5) : '—'}</span></div>
    <div class="row"><span class="label">Lon</span><span class="value">${g.longitude != null ? g.longitude.toFixed(5) : '—'}</span></div>
    <div class="row"><span class="label">Speed</span><span class="value">${g.speed != null ? fmtMps(g.speed) : '—'}</span></div>
    <div class="row"><span class="label">Bearing</span><span class="value">${g.bearing != null ? g.bearing.toFixed(1) + '°' : '—'}</span></div>
    <div class="row"><span class="label">Altitude</span><span class="value">${g.altitude != null ? g.altitude.toFixed(0) + ' m' : '—'}</span></div>
    <div class="row"><span class="label">Accuracy</span><span class="value">${g.accuracy != null ? g.accuracy.toFixed(1) + ' m' : '—'}</span></div>
    <div class="row"><span class="label">Satellites</span><span class="value">${g.satellites ?? '—'}</span></div>
  `;
}

function renderCalibrationCard(c) {
  const el = document.getElementById('card-calibration').querySelector('.card-body');
  if (!c || c.error) { el.textContent = 'No data'; return; }
  const s = c.status;
  const badge = s === 'calibrated' ? '<span class="diag-dot dot-ok">Calibrated</span>' : s === 'uncalibrated' ? '<span style="color:var(--warn)">Uncalibrated</span>' : s === 'recalibrating' ? '<span style="color:var(--warn)">Recalibrating</span>' : s;
  const pct = c.percent != null ? c.percent : 0;
  el.innerHTML = `
    <div class="row"><span class="label">Status</span><span class="value">${badge}</span></div>
    ${c.percent != null ? `<div class="row"><span class="label">Progress</span><span class="value"><div class="progress-bar" style="width:100%;height:6px"><div class="progress-fill" style="width:${pct}%"></div></div></span></div>` : ''}
    <div class="row"><span class="label">Pitch</span><span class="value">${c.pitch != null ? c.pitch.toFixed(3) + ' rad' : '—'}</span></div>
    <div class="row"><span class="label">Roll</span><span class="value">${c.roll != null ? c.roll.toFixed(3) + ' rad' : '—'}</span></div>
    <div class="row"><span class="label">Yaw</span><span class="value">${c.yaw != null ? c.yaw.toFixed(3) + ' rad' : '—'}</span></div>
    <div class="row"><span class="label">Blocks</span><span class="value">${c.valid_blocks ?? '—'}</span></div>
  `;
}

/* Wi-Fi metered, like the device's "network usage": metered stops large uploads and map downloads on this Wi-Fi */
const WIFI_METERED = [['unknown', 'Auto'], ['yes', 'Metered'], ['no', 'Unmetered']];
let wifiMetered = null;
let wifiMeteredFor = null;

async function loadWifiMetered() {
  try { wifiMetered = await api('/api/network/wifi-metered', { silent: true }); } catch { wifiMetered = null; }
  renderWifiMetered();
}

function renderWifiMetered() {
  const row = document.getElementById('wifi-metered-row');
  const ctl = document.getElementById('wifi-metered-ctl');
  if (!row || !ctl) return;
  row.hidden = !(wifiMetered && wifiMetered.wifi);
  if (row.hidden) return;
  ctl.innerHTML = `<div class="seg seg-sm" role="radiogroup" aria-label="Wi-Fi usage on ${escHtml(wifiMetered.wifi)}">` +
    WIFI_METERED.map(([v, l]) => `<button type="button" class="seg-btn ${wifiMetered.metered === v ? 'active' : ''}"
      role="radio" aria-checked="${wifiMetered.metered === v}" onclick="setWifiMetered('${v}')">${l}</button>`).join('') + `</div>`;
  ctl.title = `Applies to ${wifiMetered.wifi}. Metered stops large uploads and map downloads on it; Auto uses what the network reports.`;
}

async function setWifiMetered(v) {
  try {
    wifiMetered = await api('/api/network/wifi-metered', { method: 'PUT', body: JSON.stringify({ value: v }) });
    toast(`${wifiMetered.wifi}: ${WIFI_METERED.find(m => m[0] === v)[1]}`, 'success');
  } catch {}
  renderWifiMetered();
}

/* The device's own hotspot (hotspot.py), and the Tesla keep-online answer on it (fathership.py).
   wlan0 is one radio: turning the hotspot on drops the device's Wi-Fi, so the page may lose the device until it joins the hotspot. */
let hotspot = null;
let hotspotActiveSeen = null;
let hotspotClients = null;
let hotspotShowPw = false;

async function loadHotspot() {
  try { hotspot = await api('/api/network/hotspot', { silent: true }); } catch { hotspot = null; }
  renderHotspot();
}

function hotspotSeg(label, current, fn) {
  return `<div class="seg seg-sm" role="radiogroup" aria-label="${label}">` +
    [[true, 'On'], [false, 'Off']].map(([v, l]) => `<button type="button" class="seg-btn ${current === v ? 'active' : ''}"
      role="radio" aria-checked="${current === v}" onclick="${fn}(${v})">${l}</button>`).join('') + `</div>`;
}

function renderHotspot() {
  const box = document.getElementById('hotspot-section');
  if (!box) return;
  if (!hotspot) { box.innerHTML = ''; return; }
  let html = `<div class="diag-section-title" style="margin-top:0.6rem">Hotspot</div>`;
  if (!hotspot.exists) {
    box.innerHTML = html + `<div class="row"><span class="label">Status</span><span class="value">Not set up yet, open Network on the device once</span></div>`;
    return;
  }
  const pw = hotspot.password || '';
  const pending = hotspot.pending ? ` <span class="diag-dot dot-warn" style="font-size:0.55rem;padding:0 0.4rem">${escHtml(hotspot.pending.toUpperCase())}</span>` : '';
  html += `
    <div class="row"><span class="label">Hotspot</span><span class="value">${hotspotSeg('Hotspot', hotspot.active, 'setHotspotActive')}${pending}</span></div>
    <div class="row"><span class="label">SSID</span><span class="value">${escHtml(hotspot.ssid)}</span></div>
    <div class="row"><span class="label">Password</span><span class="value">
      <span style="font-family:var(--mono, monospace)">${hotspotShowPw ? escHtml(pw) : '&bull;'.repeat(pw.length)}</span>
      <button type="button" class="btn btn-sm" onclick="hotspotShowPw=!hotspotShowPw;renderHotspot()">${hotspotShowPw ? 'Hide' : 'Show'}</button>
      <button type="button" class="btn btn-sm" onclick="editHotspotPassword()">Edit</button></span></div>
    <div class="row"><span class="label">Gateway</span><span class="value">${escHtml(hotspot.gateway)}
      <button type="button" class="btn btn-sm" onclick="editHotspotGateway()">Edit</button></span></div>
    ${hotspot.active ? `<div class="row"><span class="label">Clients</span><span class="value">${hotspotClients ?? hotspot.clients}</span></div>` : ''}
    <div class="row" title="Answers a Tesla's internet check on the hotspot, so it stays on it instead of switching to LTE, even with no data here">
      <span class="label">Keep a Tesla online</span><span class="value">${hotspotSeg('Keep a Tesla online', hotspot.tesla_online, 'setHotspotTesla')}</span></div>`;
  box.innerHTML = html;
}

async function putHotspot(body, done) {
  try {
    hotspot = await api('/api/network/hotspot', { method: 'PUT', body: JSON.stringify(body) });
    toast(done, 'success');
    /* the change itself runs after the reply, check back once it had time */
    if (hotspot.pending) setTimeout(loadHotspot, 8000);
  } catch {}
  renderHotspot();
}

function setHotspotActive(on) {
  if (!hotspot || on === hotspot.active) return;
  const wifi = wifiMetered && wifiMetered.wifi ? `<b>${escHtml(wifiMetered.wifi)}</b>` : 'its Wi-Fi';
  const body = on
    ? `<p>The device leaves ${wifi} while the hotspot is on. If this page reaches it over that Wi-Fi, it loses it: join
       <b>${escHtml(hotspot.ssid)}</b> and open <b>http://${escHtml(hotspot.gateway)}</b> to get back.</p>`
    : `<p>Everything on <b>${escHtml(hotspot.ssid)}</b> drops, and the device goes back to its saved Wi-Fi.</p>`;
  showModal(on ? 'Turn On the Hotspot' : 'Turn Off the Hotspot', body, [
    { label: 'Cancel' },
    { label: on ? 'Turn On' : 'Turn Off', cls: 'btn-primary', action: `putHotspot({active:${on}},'Hotspot ${on ? 'starting' : 'stopping'}')` },
  ]);
}

function setHotspotTesla(on) {
  if (!hotspot || on === hotspot.tesla_online) return;
  putHotspot({ tesla_online: on }, on ? 'A Tesla on the hotspot stays online' : 'Tesla internet check no longer answered');
}

const HOTSPOT_RESTART_NOTE = '<p>The hotspot is on: it restarts, and everything on it reconnects.</p>';

function editHotspotPassword() {
  showModal('Hotspot Password', `
    <input type="text" id="hotspot-pw-input" class="param-edit-input" value="${escHtml(hotspot.password || '')}"
      minlength="8" maxlength="63" autocomplete="off" spellcheck="false" style="margin-top:0.5rem">
    <p style="font-size:0.8rem;opacity:0.7">8 to 63 characters.</p>${hotspot.active ? HOTSPOT_RESTART_NOTE : ''}`, [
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
  showModal('Hotspot Gateway', `
    <input type="text" id="hotspot-gw-input" class="param-edit-input" value="${escHtml(hotspot.gateway)}"
      inputmode="decimal" autocomplete="off" spellcheck="false" style="margin-top:0.5rem">
    <p style="font-size:0.8rem;opacity:0.7">Any IPv4 address; a private one (10.x, 172.16-31.x or 192.168.x) is the usual choice.
      Devices on the hotspot get addresses in its /24, and PitStop is at http://&lt;gateway&gt; from there.
      A public address hides the real hosts of that /24 from devices on the hotspot.</p>${hotspot.active ? HOTSPOT_RESTART_NOTE : ''}`, [
    { label: 'Cancel' },
    { label: `Default (${escHtml(hotspot.default_gateway)})`, action: `saveHotspotGateway('${escHtml(hotspot.default_gateway)}')` },
    { label: 'Save', cls: 'btn-primary', action: 'saveHotspotGateway()' },
  ]);
}

function saveHotspotGateway(ip) {
  const gw = (ip || document.getElementById('hotspot-gw-input').value).trim();
  if (gw === hotspot.gateway) return;
  putHotspot({ gateway: gw }, `Hotspot gateway set to ${gw}`);
}

function renderNetworkCard(n) {
  const el = document.getElementById('card-network').querySelector('.card-body');
  if (!n || !n.type) { el.textContent = 'No data'; return; }

  const sigDot = n.strength === 'great' ? 'dot-ok' : n.strength === 'good' ? 'dot-warn' : 'dot-fail';

  const cloudStr = n.last_athena_ping != null ? `${fmtDuration(n.last_athena_ping)} ago` : 'offline';

  let rows = `
    <div class="row"><span class="label">Type</span><span class="value">${n.type}</span></div>
    <div class="row"><span class="label">Signal</span><span class="value"><span class="diag-dot ${sigDot}" style="font-size:0.68rem;padding:0.1rem 0.45rem;text-transform:uppercase">${escHtml(n.strength || '—')}</span></span></div>
    <div class="row"><span class="label">Metered</span><span class="value">${n.metered != null ? (n.metered ? 'Yes' : 'No') : '—'}</span></div>
    <div class="row" id="wifi-metered-row" hidden><span class="label">Wi-Fi usage</span><span class="value" id="wifi-metered-ctl"></span></div>
    ${n.tech ? `<div class="row"><span class="label">Technology</span><span class="value">${escHtml(n.tech)}</span></div>` : ''}
    ${n.net_state ? `<div class="row"><span class="label">State</span><span class="value">${escHtml(n.net_state)}</span></div>` : ''}
    ${n.mac ? `<div class="row"><span class="label">MAC</span><span class="value">${escHtml(n.mac)}</span></div>` : ''}
    ${n.device_ip ? `<div class="row"><span class="label">Device IP</span><span class="value">${escHtml(n.device_ip)}</span></div>` : ''}
    ${n.gateway ? `<div class="row"><span class="label">Gateway</span><span class="value">${escHtml(n.gateway)}</span></div>` : ''}
    <div class="row"><span class="label">Cloud</span><span class="value">${cloudStr}</span></div>
  `;
  if (n.wwanTx || n.wwanRx) {
    rows += `
    <div class="row"><span class="label">Tx</span><span class="value">${n.wwanTx != null ? fmtSize(n.wwanTx) : '—'}</span></div>
    <div class="row"><span class="label">Rx</span><span class="value">${n.wwanRx != null ? fmtSize(n.wwanRx) : '—'}</span></div>
    `;
  }

  rows += `<div id="hotspot-section"></div>`;

  el.innerHTML = rows;
  /* the Wi-Fi setting only changes when the connection does: fetch it once per network type */
  if (n.type !== wifiMeteredFor) { wifiMeteredFor = n.type; loadWifiMetered(); } else renderWifiMetered();
  hotspotClients = n.hotspot && n.hotspot.active ? n.hotspot.clients : null;
  const hsActive = !!(n.hotspot && n.hotspot.active);
  if (hsActive !== hotspotActiveSeen) { hotspotActiveSeen = hsActive; loadHotspot(); } else renderHotspot();
}

function renderSunnylinkCard(s) {
  const el = document.getElementById('card-sunnylink').querySelector('.card-body');
  if (!s) { el.textContent = 'No data'; return; }
  const badge = !s.enabled ? '<span class="diag-dot dot-fail" style="padding:2px 6px;font-size:0.65rem">Disabled</span>'
    : s.online ? '<span class="diag-dot dot-ok" style="padding:2px 6px;font-size:0.65rem">Online</span>'
    : '<span class="diag-dot dot-fail" style="padding:2px 6px;font-size:0.65rem">Offline</span>';
  el.innerHTML = `
    <div class="row"><span class="label">Status</span><span class="value">${badge}</span></div>
    <div class="row"><span class="label">Dongle ID</span><span class="value" style="font-size:0.72rem">${s.dongle_id || '—'}</span></div>
    <div class="row"><span class="label">Registered</span><span class="value">${s.registered ? 'Yes' : 'No'}</span></div>
    <div class="row"><span class="label">Temp Fault</span><span class="value">${s.temp_fault ? 'Yes' : 'No'}</span></div>
    <div class="row"><span class="label">Ready</span><span class="value">${s.ready ? '<span class="diag-dot dot-ok">Yes</span>' : '<span class="diag-dot dot-fail">No</span>'}</span></div>
  `;
}

function renderStorageCard(st, telemetry) {
  const el = document.getElementById('card-storage').querySelector('.card-body');
  if (!st) { el.textContent = 'No data'; return; }
  function bar(pct) { return `<div class="progress-bar" style="width:100%;height:5px"><div class="progress-fill" style="width:${Math.min(pct,100)}%"></div></div>`; }
  function fmtGb(b) { return (b / 1073741824).toFixed(1) + ' GB'; }
  function row(label, u) {
    if (!u) return '';
    return `<div class="row"><span class="label">${label}</span><span class="value">${fmtGb(u.used)} / ${fmtGb(u.total)} ${bar(u.pct)}</span></div>`;
  }
  const freePct = telemetry?.device?.free_space_pct != null ? fmtPct(telemetry.device.free_space_pct) : null;
  el.innerHTML = (freePct ? `<div class="row"><span class="label">Free</span><span class="value">${freePct}</span></div>` : '') + row('Internal', st.root) + row('Data', st.data) + row('Logs', st.logs) + row('Models', st.models) + row('Crashes', st.crashes);
}

/* ── Speeds Card ── */
/* ── Speed Limits Card ── */
/* ── Reset Web UI ── */
function resetWebUI() {
  showModal('Reset Web UI', '<p>Clear all local data (theme, auto-refresh, cached state) and reload the page?</p>', [
    { label: 'Cancel', cls: '' },
    { label: 'Reset', action: 'doResetWebUI()', cls: 'btn-danger' },
  ]);
}

function doResetWebUI() {
  localStorage.clear();
  toast('Local storage cleared. Reloading...', 'info');
  setTimeout(() => location.reload(), 500);
}

function rebootDevice() {
  showModal('Reboot Device', '<p>Reboot the device now?</p>', [
    { label: 'Cancel', cls: '' },
    { label: 'Reboot', action: "api('/api/system/reboot',{method:'POST'}).then(()=>toast('Rebooting…','info'))", cls: 'btn-danger' },
  ]);
}

function restartOpenpilot() {
  showModal('Restart openpilot', '<p>Restart openpilot processes? (onroad cycle, no reboot)</p>', [
    { label: 'Cancel', cls: '' },
    { label: 'Restart', action: "api('/api/system/restart',{method:'POST'}).then(()=>toast('Restarting…','info'))", cls: 'btn-primary' },
  ]);
}

function restartPitstop() {
  showModal('Restart PitStop', '<p>Restart the PitStop web server? (quick restart, no driving impact)</p>', [
    { label: 'Cancel', cls: '' },
    { label: 'Restart', action: "api('/api/system/restart-pitstop',{method:'POST'}).then(()=>toast('Restarting PitStop…','info'))", cls: 'btn-primary' },
  ]);
}

