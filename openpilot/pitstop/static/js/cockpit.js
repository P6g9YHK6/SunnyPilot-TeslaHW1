/* ============ COCKPIT: systems cards under the glass panel ============
   Speed planner, driving state, learned values and driver monitoring, live while driving.
   The device, its cameras and processes are on the Dashboard; the car's own data on Vehicle. */

const CKSYS = { speeds: null, cockpit: null, health: null, timer: null };

function loadCockpitSystems() {
  for (const [id, t, ic] of CKSYS_CARDS) setCard(id, cardLoading(t, ic));
  liveWatch('ck:speeds', '/api/speeds', 1000, (d, st) => { CKSYS.speeds = st === 200 ? d : false; ckSysSoon(); });
  liveWatch('ck:sys', '/api/cockpit', 1000, (d, st) => { CKSYS.cockpit = st === 200 ? d : false; ckSysSoon(); });
  liveWatch('ck:health', '/api/health', 2000, (d, st) => { CKSYS.health = st === 200 ? d : false; ckSysSoon(); });
}

const CKSYS_CARDS = [
  ['ck-planner', 'Speed planner', 'gauge'], ['ck-state', 'Driving state', 'wheel'],
  ['ck-learned', 'Learned values', 'brain'], ['ck-driver', 'Driver monitoring', 'eye'],
];

function ckSysSoon() {
  if (CKSYS.timer) return;
  CKSYS.timer = setTimeout(() => { CKSYS.timer = null; renderCockpitSystems(); }, 60);
}

// draw one card; a failure in one never blanks the others
function ckSysCard(id, title, ic, needs, draw) {
  if (needs.some(x => x === null)) return;  // not answered yet: skeleton stays
  if (needs.some(x => x === false)) { setCard(id, cardFailed(title, ic, 'The comma did not answer.', 'loadCockpit()')); return; }
  try { setCard(id, draw()); } catch (e) {
    console.error('cockpit', id, e);
    setCard(id, cardFailed(title, ic, 'This card could not be drawn.', 'loadCockpit()'));
  }
}

function renderCockpitSystems() {
  const { speeds, cockpit, health } = CKSYS;
  ckSysCard('ck-planner', 'Speed planner', 'gauge', [speeds], () => ckPlanner(speeds));
  ckSysCard('ck-state', 'Driving state', 'wheel', [cockpit, health], () => ckState(cockpit, health));
  ckSysCard('ck-learned', 'Learned values', 'brain', [cockpit], () => ckLearned(cockpit));
  ckSysCard('ck-driver', 'Driver monitoring', 'eye', [cockpit], () => ckDriver(cockpit));
}

const ckParked = () => (APP.offroad ? '<div class="c-text">Parked: these values come live once openpilot is driving.</div>' : '');

/* speeds, the targets that set them, and the speed limit that applies */
function ckPlanner(s) {
  const lim = s.limit || {}, map = s.map || {}, plan = s.plan || {}, sp = s.planSP || {}, lead = s.lead;
  const limit = lim.speedLimitFinal || lim.speedLimit;
  const targets = kvText('Planner target', fmtSpeed(plan.vTarget, 1), 'vTarget')
    + kvText('Cruise', fmtSpeed(plan.vCruise, 1), 'vCruise')
    + kvText('Curve limit', fmtSpeed(plan.vCurvature, 1), 'vCurvature')
    + kvText('Acceleration target', fmtAccel(plan.aTarget), 'aTarget')
    + (s.icbmVtarget != null ? kvText('Cruise buttons by openpilot', fmtSpeed(s.icbmVtarget, 1), 'icbm') : '');
  const limits = kv('Speed limit', lim.valid ? `${escHtml(fmtSpeed(limit))}${lim.speedLimitOffset ? ` <span class="muted">offset ${escHtml(fmtSpeed(lim.speedLimitOffset))}</span>` : ''}` : pill('idle', 'None'), 'speedLimitFinal')
    + kvText('From the car', fmtSpeed(s.carSpeedLimit), 'carSpeedLimit')
    + kv('From the map', map.valid ? escHtml(fmtSpeed(map.speedLimit)) : pill('idle', 'None'), 'mapd')
    + (map.aheadValid ? kvText('Next limit', `${fmtSpeed(map.speedLimitAhead)} in ${fmtDist(map.aheadDist)}`) : '');
  const details = kvText('Wheel speed', fmtSpeed(s.ego?.speed, 1), 'vEgo') + kvText('Car acceleration', fmtAccel(s.ego?.aEgo), 'aEgo')
    + kvText('Dash speed', fmtSpeed(s.cruise?.clusterSpeed, 1), 'vEgoCluster') + kvText('Max speed', fmtSpeed(plan.vMax, 1), 'vMax')
    + kvText('Vision curve target', fmtSpeed(sp.sccVisionVTarget, 1), 'sccVision') + kvText('Map curve target', fmtSpeed(sp.sccMapVTarget, 1), 'sccMap')
    + kvText('Speed limit assist target', fmtSpeed(sp.speedLimitAssistVTarget, 1), 'sla')
    + kvText('Distance to the limit', fmtDist(lim.distToSpeedLimit))
    + (lead ? '<div class="kv-h">Car ahead</div>' + kvText('Distance', fmtLen(lead.dRel, 1), 'dRel') + kvText('Its speed', fmtSpeed(lead.vLead, 1), 'vLead')
      + kvText('Closing speed', fmtSpeed(lead.vRel, 1), 'vRel') : '');
  return card({
    icon: 'gauge', title: 'Speed planner',
    pill: lim.valid ? pill('info', `Limit ${fmtSpeed(limit)}`) : '',
    headline: escHtml(fmtSpeed(s.cruise?.setSpeed)), sub: 'Set speed',
    body: `${ckParked()}<div>${targets}</div><div>${limits}</div>`, details,
  });
}

/* is openpilot driving, is steering (MADS) engaged, does the panda allow it */
function ckState(c, h) {
  const sd = c.selfdriveState || {}, m = (h && h.mads) || {}, p = (h && h.pandas && h.pandas[0]) || {};
  const on = sd.enabled === true;
  const state = APP.offroad ? pill('idle', 'Parked') : on ? (sd.active ? pill('ok', 'Engaged') : pill('warn', 'Overriding')) : pill('idle', 'Not engaged');
  const madsP = m.enabled == null ? pill('idle', 'Unknown') : m.active ? pill('ok', 'Steering') : m.enabled ? pill('info', 'Ready') : pill('idle', 'Off');
  const body = kv('openpilot', state, 'selfdriveState')
    + kv('Steering (MADS)', madsP, 'mads')
    + kv('Panda allows steering', p.controls_allowed_lateral ? pill('ok', 'Yes') : pill('idle', 'No'), 'controls_allowed_lateral')
    + kv('Panda allows speed control', p.controls_allowed_longitudinal ? pill('ok', 'Yes') : pill('idle', 'No'), 'controls_allowed_longitudinal');
  const details = kvText('State', sd.state, 'state') + kvText('Active', fmtYesNo(sd.active), 'active')
    + kvText('MADS state', m.state) + kvText('Engage with cruise', fmtYesNo(m.unified_engagement))
    + kvText('On the brake', ['Stay active', 'Pause', 'Turn off'][m.steering_mode] ?? m.steering_mode);
  return card({
    icon: 'wheel', title: 'Driving state', pill: state,
    headline: APP.offroad ? 'Parked' : on ? 'openpilot driving' : 'Driver driving',
    body: `<div>${body}</div>`, details, link: ['Readiness on Vehicle', "navigateTo('vehicle')"],
  });
}

/* what openpilot has learned about this car on the road */
function ckLearned(c) {
  const lp = c.liveParameters || {}, tp = c.liveTorqueParameters || {}, ld = c.liveDelay || {}, pose = c.livePose || {};
  const vel = pose.velocityDevice || {}, acc = pose.accelerationDevice || {};
  const num = (v, d) => (v === null || v === undefined || !isFinite(v) ? null : Number(v).toFixed(d));
  const body = kvText('Steering angle offset', fmtDeg(lp.angleOffsetDeg, { digits: 2 }), 'angleOffsetDeg')
    + kvText('Steer ratio', num(lp.steerRatio, 2), 'steerRatio')
    + kvText('Tire stiffness', num(lp.stiffnessFactor, 3), 'stiffnessFactor')
    + kvText('Steering delay', ld.lateralDelay != null ? `${(ld.lateralDelay * 1000).toFixed(0)} ms` : null, 'lateralDelay')
    + kv('Sensors', lp.sensorValid == null ? null : lp.sensorValid ? pill('ok', 'Valid') : pill('warn', 'Not valid'), 'sensorValid');
  const speed = vel.x != null ? Math.hypot(vel.x, vel.y || 0, vel.z || 0) : null;
  const details = kvText('Lateral acceleration factor', num(tp.latAccelFactorFiltered, 3), 'latAccelFactorFiltered')
    + kvText('Friction', num(tp.frictionCoefficientFiltered, 3), 'frictionCoefficientFiltered')
    + kvText('Delay estimate', ld.status, 'liveDelay.status')
    + kvText('Road roll', fmtDeg(lp.roll, { rad: true, digits: 1 }), 'roll')
    + kvText('Camera speed', fmtSpeed(lp.posenetSpeed, 1), 'posenetSpeed')
    + '<div class="kv-h">Device motion</div>'
    + kvText('Speed', fmtSpeed(speed, 1), 'velocityDevice')
    + kvText('Acceleration forward, left, up', acc.x != null ? `${acc.x.toFixed(2)}, ${acc.y.toFixed(2)}, ${acc.z.toFixed(2)} m/s²` : null, 'accelerationDevice');
  return card({
    icon: 'brain', title: 'Learned values', headline: num(lp.steerRatio, 2) ?? NA, sub: 'Steer ratio learned on the road',
    body: `${ckParked()}<div>${body}</div>`, details,
  });
}

function ckDriver(c) {
  const d = c.driverMonitoringState || {};
  const aw = d.awarenessPercent;
  const tone = aw == null ? 'idle' : aw > 0.6 ? 'ok' : aw > 0.3 ? 'warn' : 'bad';
  const body = kv('Face seen', d.faceDetected == null ? null : d.faceDetected ? pill('ok', 'Yes') : pill('warn', 'No'), 'faceDetected')
    + kv('Distracted', d.isDistracted == null ? null : d.isDistracted ? pill('warn', 'Yes') : pill('ok', 'No'), 'isDistracted')
    + kvText('Wheel side', d.wheelSide ? humanizeJs(d.wheelSide) : null, 'isRHD')
    + kvText('Alert', d.alertType || (d.alertStatus ? humanizeJs(d.alertStatus) : null), 'alertType');
  return card({
    icon: 'eye', title: 'Driver monitoring', pill: aw == null ? '' : pill(tone, tone === 'ok' ? 'Attentive' : tone === 'warn' ? 'Look at the road' : 'Distracted'),
    headline: aw == null ? NA : fmtPct(aw * 100), sub: 'Awareness',
    body: `${ckParked()}<div>${body}</div>`,
  });
}
