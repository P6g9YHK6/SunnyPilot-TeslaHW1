/* ============ COCKPIT ============ */
function _ckmph(v) {
  if (v === null || v === undefined) return '—';
  return (v * 3.6).toFixed(1) + ' km/h';
}
function _cms2(v) {
  if (v === null || v === undefined) return '—';
  return v.toFixed(2) + ' m/s²';
}
function _crad(v) {
  if (v === null || v === undefined) return '—';
  return v.toFixed(3) + ' rad';
}
function _cpct(v) {
  if (v === null || v === undefined) return '—';
  return (v * 100).toFixed(0) + '%';
}
function _cyesno(v) {
  return v === true ? 'Yes' : v === false ? 'No' : '—';
}
function _cval(v) {
  if (v === null || v === undefined) return '—';
  return String(v);
}
function _cgrid(rows) {
  return '<div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">' + rows.join('') + '</div>';
}

/* the Systems cards under the glass panel (cockpit_live.js polls them) */
// the systems cards follow /api/speeds and /api/cockpit live (live.js)
const CKSYS = { speeds: null, cockpit: null };
function loadCockpitSystems() {
  liveWatch('ck:speeds', '/api/speeds', 1000, (d, st) => { CKSYS.speeds = st === 200 ? d : null; renderCockpitSystems(); });
  liveWatch('ck:sys', '/api/cockpit', 1000, (d, st) => { CKSYS.cockpit = st === 200 ? d : null; renderCockpitSystems(); });
}

function renderCockpitSystems() {
  try {
    const { speeds, cockpit } = CKSYS;

    // Speeds card (reuses existing renderers from dashboard, but targets cockpit IDs)
    const sEl = document.getElementById('card-cockpit-speeds');
    if (sEl) {
      if (!speeds) {
        sEl.querySelector('.card-body').textContent = 'No data';
      } else {
        const kmh = v => v != null ? (v * 3.6).toFixed(2) : '—';
        const ms2 = v => v != null ? v.toFixed(2) : '—';
        const m = v => v != null ? v.toFixed(1) : '—';
        const grid = (fl, fr, rl, rr) => `
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
            <span>FL: ${kmh(fl)}</span><span style="text-align:right">FR: ${kmh(fr)}</span>
            <span>RL: ${kmh(rl)}</span><span style="text-align:right">RR: ${kmh(rr)}</span>
          </div>`;
        sEl.querySelector('.card-body').innerHTML = `
          <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Wheel Speeds</div>
          ${speeds.wheels ? grid(speeds.wheels.fl, speeds.wheels.fr, speeds.wheels.rl, speeds.wheels.rr) : '<span style="font-size:0.7rem;color:var(--text-dim)">No data</span>'}
          <hr style="margin:4px 0;border-color:var(--border)">
          <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Ego / Cruise</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
            <span>Ego: ${kmh(speeds.ego?.speed)}</span><span style="text-align:right">Accel: ${ms2(speeds.ego?.aEgo)} m/s²</span>
            <span>Set: ${kmh(speeds.cruise?.setSpeed)}</span><span style="text-align:right">Cluster: ${kmh(speeds.cruise?.clusterSpeed)}</span>
          </div>
          <hr style="margin:4px 0;border-color:var(--border)">
          <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Plan</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
            <span>vTarget: ${kmh(speeds.plan?.vTarget)}</span><span style="text-align:right">vCruise: ${kmh(speeds.plan?.vCruise)}</span>
            <span>vMax: ${kmh(speeds.plan?.vMax)}</span><span style="text-align:right">vCurvature: ${kmh(speeds.plan?.vCurvature)}</span>
            <span>aTarget: ${ms2(speeds.plan?.aTarget)}</span><span></span>
          </div>
          <hr style="margin:4px 0;border-color:var(--border)">
          <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Lead</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
            <span>vLead: ${kmh(speeds.lead?.vLead)}</span><span style="text-align:right">vLeadK: ${kmh(speeds.lead?.vLeadK)}</span>
            <span>vRel: ${kmh(speeds.lead?.vRel)}</span><span style="text-align:right">dRel: ${m(speeds.lead?.dRel)} m</span>
          </div>
        `;
      }
    }

    // Speed Limits card
    const slEl = document.getElementById('card-cockpit-speed-limits');
    if (slEl) {
      if (!speeds) {
        slEl.querySelector('.card-body').textContent = 'No data';
      } else {
        const kmh = v => v != null ? (v * 3.6).toFixed(1) + ' km/h' : '—';
        const m = v => v != null ? v.toFixed(0) + ' m' : '—';
        const yesno = v => v != null ? (v ? 'Yes' : 'No') : '—';
        slEl.querySelector('.card-body').innerHTML = `
          <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Car / Map</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
            <span>Car: ${kmh(speeds.carSpeedLimit)}</span><span></span>
            <span>Map: ${kmh(speeds.map?.speedLimit)}</span><span style="text-align:right">Map Valid: ${yesno(speeds.map?.valid)}</span>
            <span>Ahead: ${kmh(speeds.map?.speedLimitAhead)}</span><span style="text-align:right">Dist: ${m(speeds.map?.aheadDist)}</span>
            <span>Ahead Valid: ${yesno(speeds.map?.aheadValid)}</span><span></span>
          </div>
          <hr style="margin:4px 0;border-color:var(--border)">
          <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Resolver</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
            <span>Limit: ${kmh(speeds.limit?.speedLimit)}</span><span style="text-align:right">Final: ${kmh(speeds.limit?.speedLimitFinal)}</span>
            <span>Offset: ${kmh(speeds.limit?.speedLimitOffset)}</span><span style="text-align:right">Dist: ${m(speeds.limit?.distToSpeedLimit)}</span>
            <span>Valid: ${yesno(speeds.limit?.valid)}</span><span></span>
          </div>
          <hr style="margin:4px 0;border-color:var(--border)">
          <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">SP Targets</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
            <span>vTarget: ${kmh(speeds.planSP?.vTarget)}</span><span style="text-align:right">ICBM: ${kmh(speeds.icbmVtarget)}</span>
            <span>SCC Vision: ${kmh(speeds.planSP?.sccVisionVTarget)}</span><span style="text-align:right">SCC Map: ${kmh(speeds.planSP?.sccMapVTarget)}</span>
            <span>SLA: ${kmh(speeds.planSP?.speedLimitAssistVTarget)}</span><span></span>
          </div>
        `;
      }
    }

    // Live Parameters card
    const pEl = document.getElementById('card-cockpit-params');
    if (pEl) {
      if (!cockpit) {
        pEl.querySelector('.card-body').textContent = 'No data';
      } else {
        const lp = cockpit.liveParameters || {};
        const ltp = cockpit.liveTorqueParameters || {};
        const ld = cockpit.liveDelay || {};
        pEl.querySelector('.card-body').innerHTML = _cgrid([
          '<span>Angle Offset</span><span style="text-align:right">' + _crad(lp.angleOffsetDeg) + '</span>',
          '<span>Stiffness</span><span style="text-align:right">' + _cval(lp.stiffnessFactor) + '</span>',
          '<span>Steer Ratio</span><span style="text-align:right">' + _cval(lp.steerRatio) + '</span>',
          '<span>Sensors Valid</span><span style="text-align:right">' + _cyesno(lp.sensorValid) + '</span>',
          '<span>Posenet Speed</span><span style="text-align:right">' + _ckmph(lp.posenetSpeed) + '</span>',
          '<hr style="margin:4px 0;border-color:var(--border);grid-column:1/-1">',
          '<span>Lat Accel Factor</span><span style="text-align:right">' + _cval(ltp.latAccelFactorFiltered) + '</span>',
          '<span>Friction Coeff</span><span style="text-align:right">' + _cval(ltp.frictionCoefficientFiltered) + '</span>',
          '<hr style="margin:4px 0;border-color:var(--border);grid-column:1/-1">',
          '<span>Lateral Delay</span><span style="text-align:right">' + (ld.lateralDelay != null ? ld.lateralDelay.toFixed(2) + ' s' : '—') + '</span>',
          '<span>Delay Status</span><span style="text-align:right">' + _cval(ld.status) + '</span>',
        ]);
      }
    }

    // Pose / Velocity card
    const poseEl = document.getElementById('card-cockpit-pose');
    if (poseEl) {
      if (!cockpit) {
        poseEl.querySelector('.card-body').textContent = 'No data';
      } else {
        const pose = cockpit.livePose || {};
        const vel = pose.velocityDevice || {};
        const acc = pose.accelerationDevice || {};
        const velMag = (vel.x != null && vel.y != null && vel.z != null)
          ? Math.sqrt(vel.x*vel.x + vel.y*vel.y + vel.z*vel.z).toFixed(2) + ' m/s'
          : '—';
        poseEl.querySelector('.card-body').innerHTML = `
          <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Device Velocity</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
            <span>X: ${_cval(vel.x)}</span><span style="text-align:right">Y: ${_cval(vel.y)}</span>
            <span>Z: ${_cval(vel.z)}</span><span style="text-align:right">Mag: ${velMag}</span>
          </div>
          <hr style="margin:4px 0;border-color:var(--border)">
          <div style="font-size:0.75rem;font-weight:600;margin-bottom:3px">Device Acceleration</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px 12px;font-size:0.75rem">
            <span>X: ${_cms2(acc.x)}</span><span style="text-align:right">Y: ${_cms2(acc.y)}</span>
            <span>Z: ${_cms2(acc.z)}</span><span></span>
          </div>
        `;
      }
    }

    // Driver card
    const dEl = document.getElementById('card-cockpit-driver');
    if (dEl) {
      if (!cockpit) {
        dEl.querySelector('.card-body').textContent = 'No data';
      } else {
        const dms = cockpit.driverMonitoringState || {};
        dEl.querySelector('.card-body').innerHTML = _cgrid([
          '<span>Awareness</span><span style="text-align:right">' + _cpct(dms.awarenessPercent) + '</span>',
          '<span>Face Detected</span><span style="text-align:right">' + _cyesno(dms.faceDetected) + '</span>',
          '<span>Distracted</span><span style="text-align:right">' + _cyesno(dms.isDistracted) + '</span>',
          '<span>Wheel Side</span><span style="text-align:right">' + _cval(dms.wheelSide) + '</span>',
          '<span>Alert</span><span style="text-align:right">' + _cval(dms.alertStatus) + '</span>',
          '<span>Alert Type</span><span style="text-align:right">' + _cval(dms.alertType) + '</span>',
        ]);
      }
    }

    // System State card
    const stEl = document.getElementById('card-cockpit-state');
    if (stEl) {
      if (!cockpit) {
        stEl.querySelector('.card-body').textContent = 'No data';
      } else {
        const sds = cockpit.selfdriveState || {};
        const cal = cockpit.calibration || {};
        const calBadge = cal.status === 'calibrated'
          ? '<span class="diag-dot dot-ok">Calibrated</span>'
          : '<span style="color:var(--warn)">' + _cval(cal.status) + '</span>';
        const enBadge = sds.enabled
          ? '<span class="diag-dot dot-ok">ON</span>'
          : '<span class="diag-dot dot-fail">OFF</span>';
        stEl.querySelector('.card-body').innerHTML = _cgrid([
          '<span>Enabled</span><span style="text-align:right">' + enBadge + '</span>',
          '<span>Active</span><span style="text-align:right">' + _cyesno(sds.active) + '</span>',
          '<span>State</span><span style="text-align:right">' + _cval(sds.state) + '</span>',
          '<hr style="margin:4px 0;border-color:var(--border);grid-column:1/-1">',
          '<span>Calibration</span><span style="text-align:right">' + calBadge + '</span>',
          '<span>Cal %</span><span style="text-align:right">' + (cal.percent != null ? cal.percent.toFixed(0) + '%' : '—') + '</span>',
        ]);
      }
    }
  } catch (e) {
    document.querySelectorAll('#card-cockpit-speeds .card-body, #card-cockpit-speed-limits .card-body, #card-cockpit-params .card-body, #card-cockpit-pose .card-body, #card-cockpit-driver .card-body, #card-cockpit-state .card-body')
      .forEach(el => el.textContent = 'Failed to load.');
  }
}

/* The dashboard follows the comma live: each card's source is watched (live.js) and the page is drawn again
   when any of them changes. Slow or costly sources are watched less often. */
const DASH_SOURCES = {
  device: ['/api/device', 10000], caps: ['/api/capabilities', 5000], status: ['/api/status', 1000],
  activeModel: ['/api/models/active', 3000], telemetry: ['/api/telemetry', 1000], gpu: ['/api/gpu', 1000],
  diag: ['/api/diag', 2000], updateStatus: ['/api/update', 5000], gps: ['/api/gps', 1000],
  calibration: ['/api/calibration', 2000], network: ['/api/network', 5000], sunnylink: ['/api/sunnylink', 10000],
  storage: ['/api/storage', 10000], health: ['/api/health', 2000],
};
const DASH = { data: {}, timer: null };

function loadDashboard() {
  DASH.data = {};
  for (const [key, [path, ms]] of Object.entries(DASH_SOURCES)) {
    liveWatch('dash:' + key, path, ms, (data, status) => {
      DASH.data[key] = status === 200 ? data : null;
      // draw once every source has answered, then on each change (changes arriving together are drawn once)
      if (Object.keys(DASH.data).length < Object.keys(DASH_SOURCES).length || DASH.timer) return;
      DASH.timer = setTimeout(() => { DASH.timer = null; renderDashboard(DASH.data); }, 50);
    });
  }
}

function stopDashboardPoll() {
  liveUnwatchPrefix('dash:');
  clearTimeout(DASH.timer);
  DASH.timer = null;
}

function renderDashboard(d) {
  try {
    const { device, caps, status, activeModel, telemetry, gpu, diag, updateStatus, gps, calibration, network, sunnylink, storage } = d;

    _checkWebVersion(status?.webVersion);

    document.getElementById('card-device').querySelector('.card-body').innerHTML = `
      <div class="row"><span class="label">Dongle ID</span><span class="value">${device.dongle_id || '—'}</span></div>
      <div class="row"><span class="label">Serial</span><span class="value">${device.hardware_serial || '—'}</span></div>
      <div class="row"><span class="label">Version</span><span class="value">${device.version || '—'}</span></div>
      <div class="row"><span class="label">Branch</span><span class="value">${device.branch || '—'}</span></div>
      <div class="row"><span class="label">Repo</span><span class="value" style="font-size:0.72rem">${device.git_repo || '—'}</span></div>
      <div class="row"><span class="label">Commit</span><span class="value">${device.git_commit ? device.git_commit.slice(0, 8) : '—'}</span></div>
      <div class="row"><span class="label">Date</span><span class="value" style="font-size:0.72rem">${device.git_commit_date ? device.git_commit_date.split(' ').slice(0, 2).join(' ') : '—'}</span></div>
      <div class="row"><span class="label">Dirty</span><span class="value">${fmtBool(device.is_dirty)}</span></div>
      <div class="row"><span class="label">Update</span><span class="value">${fmtUpdateStatus(updateStatus)}</span></div>
    `;

    document.getElementById('card-capabilities').querySelector('.card-body').innerHTML = `
      <div class="row"><span class="label">Brand</span><span class="value">${caps.brand || '—'}</span></div>
      <div class="row"><span class="label">Device Type</span><span class="value">${caps.device_type || '—'}</span></div>
      <div class="row"><span class="label">Longitudinal</span><span class="value">${fmtBool(caps.has_longitudinal_control)}</span></div>
      <div class="row"><span class="label">Torque Allowed</span><span class="value">${fmtBool(caps.torque_allowed)}</span></div>
      <div class="row"><span class="label">Steer Type</span><span class="value">${caps.steer_control_type || '—'}</span></div>
      <div class="row"><span class="label">ICBM</span><span class="value">${fmtBool(caps.has_icbm)}</span></div>
    `;

    // the model that actually drives: a chestnut that isn't ready leaves the on-device one in charge
    const slot = drivingSlot(activeModel);
    const dm = (activeModel.slots && activeModel.slots[slot]) || { displayName: 'Default model' };
    document.getElementById('card-model').querySelector('.card-body').innerHTML = `
      <div class="row"><span class="label">Model</span><span class="value">${escHtml(dm.displayName || dm.internalName || '—')}</span></div>
      <div class="row"><span class="label">Runs on</span><span class="value">${MODEL_SLOTS[slot].label}</span></div>
      <div class="row"><span class="label">Runner</span><span class="value">${dm.runner !== undefined ? fmtRunner(dm.runner) : 'Stock'}</span></div>
      <div class="row"><span class="label">Generation</span><span class="value">${dm.generation ?? '—'}</span></div>
      <div class="row"><span class="label">Environment</span><span class="value">${escHtml(dm.environment || '—')}</span></div>
      <div class="row"><span class="label">20 Hz</span><span class="value">${dm.is20hz !== undefined ? fmtBool(dm.is20hz) : '—'}</span></div>
    `;

    renderDashStrip({ device, status, telemetry, updateStatus, model: dm, modelSlot: slot, network, sunnylink });
    renderTelemetryCard(telemetry);
    renderSystemCard(telemetry, status);
    renderGpuCard(gpu);
    renderDiagCard(diag);
    renderProcessesCard(diag);
    renderHealthCard(d.health);
    renderHealthTile(d.health);
    renderGpsCard(gps);
    renderCalibrationCard(calibration);
    renderNetworkCard(network);
    renderSunnylinkCard(sunnylink);
    renderStorageCard(storage, telemetry);
  } catch (e) {
    document.querySelectorAll('#card-device .card-body, #card-capabilities .card-body, #card-model .card-body')
      .forEach(el => el.textContent = 'Failed to load.');
  }
}
