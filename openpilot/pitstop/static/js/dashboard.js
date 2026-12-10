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
    <div class="row"><span class="label">Car</span><span class="value">${car.brand || '—'}</span></div>
    <div class="row"><span class="label">Fingerprint</span><span class="value" style="font-size:0.72rem">${car.fingerprint || '—'}</span></div>
    ${car.vin ? `<div class="row"><span class="label">VIN</span><span class="value" style="font-size:0.72rem">${car.vin}</span></div>` : ''}
    <div class="row"><span class="label">Speed</span><span class="value">${fmtMps(motion.speed_ms)}${standstillBadge}</span></div>
    <div class="row"><span class="label">Gear</span><span class="value">${motion.gear || '—'}</span></div>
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
    ${dev.thermal_status ? `<div class="row"><span class="label">Thermal</span><span class="value">${dev.thermal_status}</span></div>` : ''}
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
    <div class="row" style="margin-top:0.4rem"><span class="label">Freq Time</span><span class="value"></span></div>
    ${histHtml}` : '') + chestnutHtml;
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

async function updateLogsErrorBadge() {
  try {
    const entries = await api('/api/logs?source=swaglog&level=40&limit=50', { silent: true });
    const badge = document.getElementById('nav-logs-badge');
    if (!badge) return;
    if (entries && entries.length > 0) {
      badge.textContent = entries.length >= 50 ? '50+' : String(entries.length);
      badge.classList.remove('hidden');
    } else {
      badge.classList.add('hidden');
    }
  } catch (_) {}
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

function renderNetworkCard(n) {
  const el = document.getElementById('card-network').querySelector('.card-body');
  if (!n || !n.type) { el.textContent = 'No data'; return; }

  const sigDot = n.strength === 'great' ? 'dot-ok' : n.strength === 'good' ? 'dot-warn' : 'dot-fail';

  const cloudStr = n.last_athena_ping != null ? `${fmtDuration(n.last_athena_ping)} ago` : 'offline';

  let rows = `
    <div class="row"><span class="label">Type</span><span class="value">${n.type}</span></div>
    <div class="row"><span class="label">Signal</span><span class="value"><span class="diag-dot ${sigDot}" style="font-size:0.55rem;padding:0 0.4rem">${n.strength}</span></span></div>
    <div class="row"><span class="label">Metered</span><span class="value">${n.metered != null ? (n.metered ? 'Yes' : 'No') : '—'}</span></div>
    ${n.tech ? `<div class="row"><span class="label">Technology</span><span class="value">${n.tech}</span></div>` : ''}
    ${n.net_state ? `<div class="row"><span class="label">State</span><span class="value">${n.net_state}</span></div>` : ''}
    ${n.mac ? `<div class="row"><span class="label">MAC</span><span class="value">${n.mac}</span></div>` : ''}
    ${n.device_ip ? `<div class="row"><span class="label">Device IP</span><span class="value">${n.device_ip}</span></div>` : ''}
    ${n.gateway ? `<div class="row"><span class="label">Gateway</span><span class="value">${n.gateway}</span></div>` : ''}
    <div class="row"><span class="label">Cloud</span><span class="value">${cloudStr}</span></div>
  `;
  if (n.wwanTx || n.wwanRx) {
    rows += `
    <div class="row"><span class="label">Tx</span><span class="value">${n.wwanTx != null ? fmtSize(n.wwanTx) : '—'}</span></div>
    <div class="row"><span class="label">Rx</span><span class="value">${n.wwanRx != null ? fmtSize(n.wwanRx) : '—'}</span></div>
    `;
  }

  if (n.hotspot && n.hotspot.active) {
    rows += `
      <div class="diag-section-title" style="margin-top:0.6rem">Hotspot</div>
      <div class="row"><span class="label">Status</span><span class="value"><span class="diag-dot dot-ok" style="font-size:0.55rem;padding:0 0.4rem">ACTIVE</span></span></div>
      <div class="row"><span class="label">SSID</span><span class="value">${n.hotspot.ssid || '—'}</span></div>
      <div class="row"><span class="label">Password</span><span class="value">${n.hotspot.password || '—'}</span></div>
      <div class="row"><span class="label">Gateway</span><span class="value">${n.hotspot.gateway || '—'}</span></div>
      <div class="row"><span class="label">Clients</span><span class="value">${n.hotspot.clients != null ? n.hotspot.clients : '—'}</span></div>
    `;
  }

  el.innerHTML = rows;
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
function renderSpeedsCard(s) {
  const el = document.getElementById('card-speeds').querySelector('.card-body');
  if (!s) { el.textContent = 'No data'; return; }
  const kmh = v => v != null ? (v * 3.6).toFixed(2) : '—';
  const ms2 = v => v != null ? v.toFixed(2) : '—';
  const m = v => v != null ? v.toFixed(1) : '—';
  const grid = (fl, fr, rl, rr) => `
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
      <span>FL: ${kmh(fl)}</span><span style="text-align:right">FR: ${kmh(fr)}</span>
      <span>RL: ${kmh(rl)}</span><span style="text-align:right">RR: ${kmh(rr)}</span>
    </div>`;
  el.innerHTML = `
    <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Wheel Speeds</div>
    ${s.wheels ? grid(s.wheels.fl, s.wheels.fr, s.wheels.rl, s.wheels.rr) : '<span style="font-size:0.7rem;color:var(--text-dim)">No data</span>'}
    <hr style="margin:4px 0;border-color:var(--border)">
    <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Ego / Cruise</div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
      <span>Ego: ${kmh(s.ego?.speed)}</span><span style="text-align:right">Accel: ${ms2(s.ego?.aEgo)} m/s²</span>
      <span>Set: ${kmh(s.cruise?.setSpeed)}</span><span style="text-align:right">Cluster: ${kmh(s.cruise?.clusterSpeed)}</span>
    </div>
    <hr style="margin:4px 0;border-color:var(--border)">
    <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Plan</div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
      <span>vTarget: ${kmh(s.plan?.vTarget)}</span><span style="text-align:right">vCruise: ${kmh(s.plan?.vCruise)}</span>
      <span>vMax: ${kmh(s.plan?.vMax)}</span><span style="text-align:right">vCurvature: ${kmh(s.plan?.vCurvature)}</span>
      <span>aTarget: ${ms2(s.plan?.aTarget)}</span><span></span>
    </div>
    <hr style="margin:4px 0;border-color:var(--border)">
    <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Lead</div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
      <span>vLead: ${kmh(s.lead?.vLead)}</span><span style="text-align:right">vLeadK: ${kmh(s.lead?.vLeadK)}</span>
      <span>vRel: ${kmh(s.lead?.vRel)}</span><span style="text-align:right">dRel: ${m(s.lead?.dRel)} m</span>
    </div>
  `;
}

/* ── Speed Limits Card ── */
function renderSpeedLimitsCard(s) {
  const el = document.getElementById('card-speed-limits').querySelector('.card-body');
  if (!s) { el.textContent = 'No data'; return; }
  const kmh = v => v != null ? (v * 3.6).toFixed(1) + ' km/h' : '—';
  const m = v => v != null ? v.toFixed(0) + ' m' : '—';
  const yesno = v => v != null ? (v ? 'Yes' : 'No') : '—';
  el.innerHTML = `
    <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Car / Map</div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
      <span>Car: ${kmh(s.carSpeedLimit)}</span><span></span>
      <span>Map: ${kmh(s.map?.speedLimit)}</span><span style="text-align:right">Map Valid: ${yesno(s.map?.valid)}</span>
      <span>Ahead: ${kmh(s.map?.speedLimitAhead)}</span><span style="text-align:right">Dist: ${m(s.map?.aheadDist)}</span>
      <span>Ahead Valid: ${yesno(s.map?.aheadValid)}</span><span></span>
    </div>
    <hr style="margin:4px 0;border-color:var(--border)">
    <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Resolver</div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
      <span>Limit: ${kmh(s.limit?.speedLimit)}</span><span style="text-align:right">Final: ${kmh(s.limit?.speedLimitFinal)}</span>
      <span>Offset: ${kmh(s.limit?.speedLimitOffset)}</span><span style="text-align:right">Dist: ${m(s.limit?.distToSpeedLimit)}</span>
      <span>Valid: ${yesno(s.limit?.valid)}</span><span></span>
    </div>
    <hr style="margin:4px 0;border-color:var(--border)">
    <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">SP Targets</div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
      <span>vTarget: ${kmh(s.planSP?.vTarget)}</span><span style="text-align:right">ICBM: ${kmh(s.icbmVtarget)}</span>
      <span>SCC Vision: ${kmh(s.planSP?.sccVisionVTarget)}</span><span style="text-align:right">SCC Map: ${kmh(s.planSP?.sccMapVTarget)}</span>
      <span>SLA: ${kmh(s.planSP?.speedLimitAssistVTarget)}</span><span></span>
    </div>
  `;
}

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

function stopDashboardPoll() {}   // kept for loadPage() call-site compatibility
function stopCockpitPoll() {}     // kept for loadPage() call-site compatibility
