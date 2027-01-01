/* ============ SETTINGS WITH RULE ENGINE ============ */
let settingsSchema = null;
let settingsCapabilities = {};
let settingsParamCache = {};
let settingsStatus = { is_offroad: true, is_metric: false };
let reEvalPending = false;
let settingsSearchQuery = '';
let settingsFavorites = [];
let settingsTitles = {};
let settingsOptionLabels = {};
const OFFROAD_REASON = 'Requires offroad mode';

/* Settings that warn on hover and ask for confirmation before turning on */
const SETTING_WARNINGS = {
  LateralManeuverMode: "Replaces normal steering with a scripted test sequence once engaged, and it won't steer to follow the road. Only use it in a closed area with nothing nearby, and turn it off afterwards.",
  LongitudinalManeuverMode: "Replaces normal gas and brake control with a scripted test sequence once engaged, and it won't react to traffic. Only use it in a closed area with nothing nearby, and turn it off afterwards.",
  QuickBootToggle: "Skips the compile step at boot. After an update or any code change the device can run stale binaries, or fail to start, until this is turned off. Only use it on a checkout that's already built.",
};
/* Only one may be on at a time. The server enforces this too. */
const EXCLUSIVE_DEBUG_MODES = ['JoystickDebugMode', 'LongitudinalManeuverMode', 'LateralManeuverMode'];

function queueToggle(key, label, needsCycle) {
  queueChange(key, '1', label, needsCycle);
  if (!EXCLUSIVE_DEBUG_MODES.includes(key)) return;
  EXCLUSIVE_DEBUG_MODES.filter(mode => mode !== key && String(settingsParamCache[mode]) === '1').forEach(mode => {
    queueChange(mode, '0', settingsTitles[mode] || mode, false);
  });
}

let pendingConfirm = null;
function confirmRiskyToggle() {
  if (pendingConfirm) queueToggle(pendingConfirm.key, pendingConfirm.label, pendingConfirm.needsCycle);
  pendingConfirm = null;
}

/* ---- Pending changes queue ---- */
let pendingChanges = {};
// shape: { [key]: { oldValue, newValue, label, needsCycle } }

function fmtDuration(seconds) {
  if (seconds < 60) return `${seconds}s`;
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  if (m < 60) return `${m}m ${s}s`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h}h ${m % 60}m`;
  return `${Math.floor(h / 24)}d ${h % 24}h`;
}

function fmtPendingVal(v) {
  if (v === null || v === undefined) return NA;
  if (v === '1' || v === true) return 'On';
  if (v === '0' || v === false) return 'Off';
  return String(v);
}

function renderPendingBar() {
  const bar = document.getElementById('pending-bar');
  const entries = Object.entries(pendingChanges);
  if (!entries.length) { bar.classList.add('hidden'); return; }

  const cycleCount = entries.filter(([, e]) => e.needsCycle).length;
  const warningHtml = cycleCount
    ? pill('info', `${cycleCount} appl${cycleCount === 1 ? 'ies' : 'y'} at the next car start`)
    : '';

  const listHtml = entries.map(([key, e]) =>
    `<span class="pending-entry">${escHtml(e.label || key)}: <b>${escHtml(fmtPendingVal(shownValue(key, e.oldValue)))}</b> &#8594; <b>${escHtml(fmtPendingVal(shownValue(key, e.newValue)))}</b></span>`
  ).join('');

  bar.innerHTML = `
    <div class="pending-summary">
      <span class="pending-count">${entries.length} change${entries.length !== 1 ? 's' : ''} waiting</span>
      ${warningHtml}
      <div class="pending-list">${listHtml}</div>
    </div>
    <div class="pending-actions">
      <button class="btn btn-sm" onclick="discardPendingChanges()">Discard</button>
      <button class="btn btn-sm btn-primary" onclick="applyPendingChanges()">Apply</button>
    </div>
  `;
  bar.classList.remove('hidden');
}

async function applyPendingChanges() {
  const entries = Object.entries(pendingChanges);
  if (!entries.length) return;
  const results = await Promise.allSettled(entries.map(async ([key, e]) => {
    await api(`/api/params/${key}`, { method: 'POST', body: JSON.stringify({ value: e.newValue }) });
    return key;
  }));
  const failed = results.filter(r => r.status === 'rejected').length;
  const succeeded = results.filter(r => r.status === 'fulfilled');
  const needsCycle = succeeded.some(r => pendingChanges[r.value]?.needsCycle);
  succeeded.forEach(r => {
    const change = pendingChanges[r.value];
    if (change) settingsParamCache[r.value] = change.newValue;
    delete pendingChanges[r.value];
  });
  if (failed) {
    toast(`${failed} setting${failed !== 1 ? 's' : ''} could not be saved`, 'error');
  } else {
    toast(`${entries.length} setting${entries.length !== 1 ? 's' : ''} saved`, 'success');
  }
  if (needsCycle && !settingsStatus.is_offroad) toast('Settings that need a restart apply the next time the car starts', 'info');
  renderPendingBar();
  maybeReEval();
}

function discardPendingChanges() {
  Object.entries(pendingChanges).forEach(([key, e]) => {
    settingsParamCache[key] = e.oldValue;
  });
  pendingChanges = {};
  renderPendingBar();
  maybeReEval();
}

function queueChange(key, newValue, label, needsCycle) {
  if (!(key in pendingChanges)) {
    pendingChanges[key] = { oldValue: settingsParamCache[key], newValue, label, needsCycle: !!needsCycle };
  } else {
    pendingChanges[key].newValue = newValue;
    pendingChanges[key].needsCycle = !!needsCycle;
  }
  settingsParamCache[key] = newValue;
  renderPendingBar();
  maybeReEval();
}

/* ---- Rule evaluator ---- */
function evaluateRule(rule, caps, paramCache, status) {
  const t = rule.type;
  if (t === 'offroad_only') return !!status.is_offroad;
  if (t === 'not_engaged') return !status.engaged;
  if (t === 'capability') return caps[rule.field] === rule.equals;
  if (t === 'param') {
    const v = paramCache[rule.key];
    const eq = rule.equals;
    if (eq === true || eq === 'true') return v === '1' || v === 'true' || v === true;
    if (eq === false || eq === 'false') return v === null || v === undefined || v === '' || v === '0' || v === 'false' || v === false;
    return String(v) === String(eq);
  }
  if (t === 'param_compare') {
    const n = parseFloat(paramCache[rule.key]);
    if (isNaN(n)) return false;
    if (rule.op === '>') return n > rule.value;
    if (rule.op === '<') return n < rule.value;
    if (rule.op === '>=') return n >= rule.value;
    if (rule.op === '<=') return n <= rule.value;
    return false;
  }
  if (t === 'not') return !evaluateRule(rule.condition, caps, paramCache, status);
  if (t === 'any') return (rule.conditions || []).some(c => evaluateRule(c, caps, paramCache, status));
  if (t === 'all') return (rule.conditions || []).every(c => evaluateRule(c, caps, paramCache, status));
  return true;
}

function evaluateRules(rules, caps, paramCache, status) {
  if (!rules || !rules.length) return true;
  return rules.every(r => evaluateRule(r, caps, paramCache, status));
}

function hasOffroadOnly(rules) {
  if (!rules || !rules.length) return false;
  return rules.some(r => {
    if (r.type === 'offroad_only') return true;
    if (r.condition) return hasOffroadOnly([r.condition]);
    if (r.conditions) return hasOffroadOnly(r.conditions);
    return false;
  });
}

function explainRules(rules, caps, paramCache, status) {
  for (const r of rules || []) {
    if (evaluateRule(r, caps, paramCache, status)) continue;
    const reason = explainRule(r, caps, paramCache, status);
    if (reason) return reason;
  }
  return '';
}

/* forceDisabled is false, or the reason the item's whole section is disabled */
function getDisabledReason(item, caps, paramCache, status, forceDisabled) {
  if (item.blocked) return 'Can only be changed on the device itself';
  if (forceDisabled) return forceDisabled;
  return explainRules(item.enablement, caps, paramCache, status);
}

function settingLabel(key) {
  return `"${settingsTitles[key] || key}"`;
}

function valueLabel(key, value) {
  return settingsOptionLabels[key]?.[String(value)] ?? value;
}

function isCarIdentity(rule) {
  return rule.field === 'brand' || rule.field === 'device_type' || rule.field === 'steer_control_type';
}

function capabilityLabel(field) {
  return settingsSchema?.capability_labels?.[field] || field;
}

/* Why a rule that must NOT hold is failing: `condition` currently evaluates true */
function explainNot(condition, caps, paramCache, status) {
  const t = condition.type;
  if (t === 'capability') return isCarIdentity(condition) ? 'Not available on this car' : `Not available with ${capabilityLabel(condition.field)}`;
  if (t === 'param') {
    const eq = condition.equals;
    if (eq === true || eq === 'true') return `Requires ${settingLabel(condition.key)} off`;
    if (eq === false || eq === 'false') return `Requires ${settingLabel(condition.key)} on`;
    return `Not available when ${settingLabel(condition.key)} is ${valueLabel(condition.key, eq)}`;
  }
  if (t === 'param_compare') return `Not available when ${settingLabel(condition.key)} ${condition.op} ${valueLabel(condition.key, condition.value)}`;
  if (t === 'offroad_only') return 'Not available while offroad';
  if (t === 'not') return explainRule(condition.condition, caps, paramCache, status);
  if (t === 'any') {
    const hit = (condition.conditions || []).find(c => evaluateRule(c, caps, paramCache, status));
    return hit ? explainNot(hit, caps, paramCache, status) : '';
  }
  if (t === 'all') {
    const first = (condition.conditions || [])[0];
    return first ? explainNot(first, caps, paramCache, status) : '';
  }
  return '';
}

function explainRule(rule, caps, paramCache, status) {
  if (rule.type === 'offroad_only') return OFFROAD_REASON;
  if (rule.type === 'not_engaged') return 'Disengage first';
  if (rule.type === 'capability') return isCarIdentity(rule) ? 'Not available on this car' : `Requires ${capabilityLabel(rule.field)}`;
  if (rule.type === 'param') {
    const eq = rule.equals;
    if (eq === true || eq === 'true') return `Requires ${settingLabel(rule.key)} on`;
    if (eq === false || eq === 'false') return `Requires ${settingLabel(rule.key)} off`;
    return `Requires ${settingLabel(rule.key)} set to ${valueLabel(rule.key, eq)}`;
  }
  if (rule.type === 'param_compare') return `Requires ${settingLabel(rule.key)} ${rule.op} ${valueLabel(rule.key, rule.value)}`;
  if (rule.type === 'not') return explainNot(rule.condition, caps, paramCache, status);
  if (rule.type === 'any') {
    const reasons = rule.conditions.map(c => {
      if (evaluateRule(c, caps, paramCache, status)) return null;
      return explainRule(c, caps, paramCache, status);
    }).filter(Boolean);
    if (reasons.length === 1) return reasons[0];
    if (reasons.length > 1) return reasons.map((r, i) => (i ? r.charAt(0).toLowerCase() + r.slice(1) : r)).join(', or ');
    return '';
  }
  if (rule.type === 'all') {
    for (const c of rule.conditions) {
      if (!evaluateRule(c, caps, paramCache, status)) {
        const inner = explainRule(c, caps, paramCache, status);
        if (inner) return inner;
      }
    }
    return '';
  }
  return '';
}

/* ---- Number selector modal ---- */
let _nmKey = null, _nmVal = 0, _nmMin = -Infinity, _nmMax = Infinity, _nmStep = 1;
let _nmLabel = '', _nmNeedsCycle = false;

function openNumModal(key, val, min, max, step, label, needsCycle) {
  _nmKey = key;
  _nmVal = parseFloat(val) || 0;
  _nmMin = min !== '' && min !== undefined ? parseFloat(min) : -Infinity;
  _nmMax = max !== '' && max !== undefined ? parseFloat(max) : Infinity;
  _nmStep = parseFloat(step) || 1;
  _nmLabel = label;
  _nmNeedsCycle = !!needsCycle;

  const precision = String(_nmStep).includes('.') ? String(_nmStep).split('.')[1].length : 0;
  const fmtD = v => parseFloat(v.toFixed(precision));
  const d1 = fmtD(_nmStep), d10 = fmtD(_nmStep * 10);
  const minAttr = isFinite(_nmMin) ? `min="${_nmMin}"` : '';
  const maxAttr = isFinite(_nmMax) ? `max="${_nmMax}"` : '';

  const body = `
    <div class="num-modal">
      <input type="number" id="nm-input" class="num-input" value="${_nmVal}" step="${_nmStep}" ${minAttr} ${maxAttr} oninput="nmInputChange(this.value)">
      <div class="num-btns">
        <button class="btn btn-sm" onclick="nmStep(-10)">&#8722;${d10}</button>
        <button class="btn btn-sm" onclick="nmStep(-1)">&#8722;${d1}</button>
        <button class="btn btn-sm" onclick="nmStep(1)">+${d1}</button>
        <button class="btn btn-sm" onclick="nmStep(10)">+${d10}</button>
      </div>
    </div>`;

  showModal(label, body, [
    { label: 'Cancel', action: '', cls: '' },
    { label: 'OK', action: 'nmConfirm()', cls: 'btn-primary' },
  ]);
  setTimeout(() => document.getElementById('nm-input')?.select(), 50);
}

function nmInputChange(v) {
  const p = String(_nmStep).includes('.') ? String(_nmStep).split('.')[1].length : 0;
  _nmVal = parseFloat(parseFloat(v).toFixed(p)) || 0;
}

function nmStep(n) {
  const precision = String(_nmStep).includes('.') ? String(_nmStep).split('.')[1].length : 0;
  _nmVal = parseFloat(Math.min(_nmMax, Math.max(_nmMin, _nmVal + n * _nmStep)).toFixed(precision));
  const inp = document.getElementById('nm-input');
  if (inp) inp.value = _nmVal;
}

function nmConfirm() {
  if (_nmKey) {
    queueChange(_nmKey, keptValue(_nmKey, _nmVal), _nmLabel, _nmNeedsCycle);
  }
}

/* ---- Calibrate (camera offset) modal ---- */
let _calibKey = null, _calibSide = 'left', _calibCm = 0;
let _calibMin = -Infinity, _calibMax = Infinity, _calibStep = 0.01;
let _calibLabel = '', _calibNeedsCycle = false;

function openCalibrateModal(key, val, min, max, step, label, needsCycle) {
  _calibKey = key;
  _calibMin = min !== '' && min !== undefined ? parseFloat(min) : -Infinity;
  _calibMax = max !== '' && max !== undefined ? parseFloat(max) : Infinity;
  _calibStep = parseFloat(step) || 0.01;
  _calibLabel = label;
  _calibNeedsCycle = !!needsCycle;

  const v = parseFloat(val) || 0;
  _calibSide = v < 0 ? 'right' : 'left';
  _calibCm = Math.round(Math.abs(v) * 100);

  _calibRenderStep1();
}

function _calibRenderStep1() {
  const body = `
    <p>Is the device mounted to the left or right of center on the windshield?</p>
    <div class="calib-side-choice">
      <button class="calib-side-btn ${_calibSide === 'left' ? 'active' : ''}" onclick="_calibPickSide('left')">&#8592; Left</button>
      <button class="calib-side-btn ${_calibSide === 'right' ? 'active' : ''}" onclick="_calibPickSide('right')">Right &#8594;</button>
    </div>`;
  showModal(_calibLabel, body, [
    { label: 'Cancel', action: '', cls: '' },
  ]);
}

function _calibPickSide(side) {
  _calibSide = side;
  _calibRenderStep2();
}

function _calibRenderStep2() {
  const maxCm = Math.round(Math.max(Math.abs(_calibMin), Math.abs(_calibMax)) * 100);
  const body = `
    <button class="btn btn-sm calib-back-btn" type="button" onclick="_calibRenderStep1()">&#8592; Back</button>
    <p>How far off center is it, in centimeters?</p>
    <div class="num-modal">
      <input type="number" id="calib-input" class="num-input" value="${_calibCm}" step="1" min="0" max="${maxCm}" oninput="_calibInputChange(this.value)">
      <div class="num-btns">
        <button class="btn btn-sm" onclick="_calibNudge(-10)">&#8722;10</button>
        <button class="btn btn-sm" onclick="_calibNudge(-1)">&#8722;1</button>
        <button class="btn btn-sm" onclick="_calibNudge(1)">+1</button>
        <button class="btn btn-sm" onclick="_calibNudge(10)">+10</button>
      </div>
    </div>`;
  showModal(_calibLabel, body, [
    { label: 'Cancel', action: '', cls: '' },
    { label: 'Confirm', action: '_calibConfirm()', cls: 'btn-primary' },
  ]);
  setTimeout(() => document.getElementById('calib-input')?.select(), 50);
}

function _calibInputChange(v) {
  _calibCm = Math.max(0, Math.round(parseFloat(v) || 0));
}

function _calibNudge(n) {
  _calibCm = Math.max(0, _calibCm + n);
  const inp = document.getElementById('calib-input');
  if (inp) inp.value = _calibCm;
}

function _calibConfirm() {
  if (!_calibKey) return;
  let meters = (_calibSide === 'left' ? 1 : -1) * (_calibCm / 100);
  meters = Math.min(_calibMax, Math.max(_calibMin, meters));
  meters = Math.round(meters / _calibStep) * _calibStep;
  meters = parseFloat(meters.toFixed(2));
  queueChange(_calibKey, String(meters), _calibLabel, _calibNeedsCycle);
}

/* ---- Generic number selector modal (with callback) ---- */
let _nmCallback = null;
let _nmCbVal = 0, _nmCbMin = -Infinity, _nmCbMax = Infinity, _nmCbStep = 1;
let _nmCbSuffix = '';

function showNumberModal({title, value, min, max, step, suffix, onSave}) {
  _nmCallback = onSave;
  _nmCbVal = parseFloat(value) || 0;
  _nmCbMin = min !== undefined ? parseFloat(min) : -Infinity;
  _nmCbMax = max !== undefined ? parseFloat(max) : Infinity;
  _nmCbStep = parseFloat(step) || 1;
  _nmCbSuffix = suffix || '';

  const precision = String(_nmCbStep).includes('.') ? String(_nmCbStep).split('.')[1].length : 0;
  const fmtD = v => parseFloat(v.toFixed(precision));
  const d1 = fmtD(_nmCbStep), d10 = fmtD(_nmCbStep * 10);
  const minAttr = isFinite(_nmCbMin) ? `min="${_nmCbMin}"` : '';
  const maxAttr = isFinite(_nmCbMax) ? `max="${_nmCbMax}"` : '';

  const body = `
    <div class="num-modal">
      <input type="number" id="nmc-input" class="num-input" value="${_nmCbVal}" step="${_nmCbStep}" ${minAttr} ${maxAttr} oninput="nmcInputChange(this.value)">
      <div class="num-btns">
        <button class="btn btn-sm" onclick="nmcStep(-10)">&#8722;${d10}</button>
        <button class="btn btn-sm" onclick="nmcStep(-1)">&#8722;${d1}</button>
        <button class="btn btn-sm" onclick="nmcStep(1)">+${d1}</button>
        <button class="btn btn-sm" onclick="nmcStep(10)">+${d10}</button>
      </div>
    </div>`;

  showModal(title, body, [
    { label: 'Cancel', action: '', cls: '' },
    { label: 'OK', action: 'nmcConfirm()', cls: 'btn-primary' },
  ]);
  setTimeout(() => document.getElementById('nmc-input')?.select(), 50);
}

function nmcInputChange(v) {
  const p = String(_nmCbStep).includes('.') ? String(_nmCbStep).split('.')[1].length : 0;
  _nmCbVal = parseFloat(parseFloat(v).toFixed(p)) || 0;
}

function nmcStep(n) {
  const precision = String(_nmCbStep).includes('.') ? String(_nmCbStep).split('.')[1].length : 0;
  _nmCbVal = parseFloat(Math.min(_nmCbMax, Math.max(_nmCbMin, _nmCbVal + n * _nmCbStep)).toFixed(precision));
  const inp = document.getElementById('nmc-input');
  if (inp) inp.value = _nmCbVal;
}

function nmcConfirm() {
  if (_nmCallback) _nmCallback(_nmCbVal);
  _nmCallback = null;
}

/* ---- Build title with suffix ---- */
function buildTitle(item, paramCache) {
  let t = item.title || item.key || '';
  if (item.title_param_suffix) {
    const suffixCfg = item.title_param_suffix;
    const sv = paramCache[suffixCfg.param];
    const suffix = suffixCfg.values ? suffixCfg.values[sv] : '';
    if (suffix) t += ' ' + suffix;
  }
  return t;
}

/* ---- Build unit label ---- */
function buildUnit(item, isMetric) {
  if (!item.unit) return '';
  if (typeof item.unit === 'string') return ' ' + item.unit;
  return ' ' + (isMetric ? item.unit.metric : item.unit.imperial);
}

/* ---- Speeds follow "Use Metric System" ----
   Most speed settings are kept in the unit that is on, so only their label changes.
   LaneTurnValue is always kept in mph: with metric on it is shown and edited in km/h,
   and converted back to mph when saved. */
const KPH_PER_MPH = 1.609344;
const SPEED_KEPT_IN_MPH = new Set(['LaneTurnValue']);
const SPEED_IN_UNIT = new Set(['BlinkerMinLateralControlSpeed', 'CustomAccShortPressIncrement']);

function shownInKph(key) {
  return SPEED_KEPT_IN_MPH.has(key) && !!settingsStatus.is_metric;
}

function shownValue(key, kept) {
  const v = parseFloat(kept);
  if (!shownInKph(key) || isNaN(v)) return kept;
  return Math.round(v * KPH_PER_MPH);
}

function keptValue(key, shown) {
  if (!shownInKph(key)) return String(shown);
  return String(parseFloat((parseFloat(shown) / KPH_PER_MPH).toFixed(2)));
}

function shownItem(key, item) {
  if (!shownInKph(key)) return item;
  /* rounded inward, so a saved value never leaves the mph range */
  const kph = (x, round) => (x === undefined || x === null || x === '') ? x : round(parseFloat(x) * KPH_PER_MPH);
  return { ...item, min: kph(item.min, Math.ceil), max: kph(item.max, Math.floor), step: 1 };
}

function speedUnit(key, item, isMetric, paramCache) {
  if (SPEED_KEPT_IN_MPH.has(key) || SPEED_IN_UNIT.has(key)) return isMetric ? ' km/h' : ' mph';
  if (key === 'SpeedLimitValueOffset') {
    const type = String(paramCache.SpeedLimitOffsetType ?? '0');
    if (type === '2') return ' %';
    if (type === '1') return isMetric ? ' km/h' : ' mph';
    return '';
  }
  return buildUnit(item, isMetric);
}

/* Client-side widget overrides: force specific keys to use a friendlier
   custom editor without modifying the shared settings schema. */
const WIDGET_OVERRIDES = {
  CameraOffset: {
    widget: 'calibrate',
    title: 'Calibrate Camera Position',
    description: "Tell the device which side of center it's mounted on and how far off, so it can correct what it thinks is straight ahead.",
  },
};

/* ---- Choice and number controls ----
   A few short choices: all of them in one row, one tap. More: a button that opens the list.
   Numbers: - and + around the value, tap the value to type it. */
const SEGMENT_MAX_OPTIONS = 5;
const SEGMENT_MAX_CHARS = 34;  /* all labels together, so the row still fits a phone */
const settingsChoices = {};    /* key -> {title, choices}, for the picker */

/* Stored values can differ in format ("1.0" vs 1) */
function sameValue(a, b) {
  return a === b || (a !== '' && b !== '' && !isNaN(Number(a)) && Number(a) === Number(b));
}

function choiceControl(key, title, choices, current, enabled, needsAttest) {
  settingsChoices[key] = { title, choices };
  const sel = choices.find(c => sameValue(c.value, current));
  const totalChars = choices.reduce((n, c) => n + c.label.length, 0);
  const attest = needsAttest ? '1' : '';
  if (sel && choices.length <= SEGMENT_MAX_OPTIONS && totalChars <= SEGMENT_MAX_CHARS) {
    return `<div class="seg" role="radiogroup" aria-label="${escHtml(title)}">` + choices.map(c =>
      `<button type="button" class="seg-btn ${c === sel ? 'active' : ''}" role="radio" aria-checked="${c === sel}"
        data-param="${key}" data-value="${escHtml(c.value)}" data-attestation="${attest}" ${c.enabled ? '' : 'disabled'}>${escHtml(c.label)}</button>`
    ).join('') + `</div>`;
  }
  /* a stored value that matches no option is shown as it is */
  const shown = sel ? sel.label : (current || NA);
  return `<button type="button" class="pick-btn" data-param="${key}" data-attestation="${attest}" ${enabled ? '' : 'disabled'}>
    <span class="pick-val">${escHtml(shown)}</span><span class="pick-caret">&#9662;</span></button>`;
}

function openChoicePicker(key) {
  const c = settingsChoices[key];
  if (!c) return;
  const current = String(settingsParamCache[key] ?? '');
  const short = c.choices.every(o => o.label.length <= 8);
  const body = `<div class="pick-list ${short ? 'grid' : ''}">` + c.choices.map((o, i) => {
    const on = sameValue(o.value, current);
    return `<button type="button" class="pick-opt ${on ? 'active' : ''}" ${o.enabled ? '' : 'disabled'}
      onclick="pickChoice('${key}', ${i})">${on ? '&#10003; ' : ''}${escHtml(o.label)}</button>`;
  }).join('') + `</div>`;
  showModal(escHtml(c.title), body, [{ label: 'Cancel', action: '' }]);
  setTimeout(() => document.querySelector('.pick-opt.active')?.scrollIntoView({ block: 'center' }), 30);
}

function pickChoice(key, i) {
  const o = settingsChoices[key]?.choices[i];
  closeModal();
  if (o) queueSettingFrom(document.querySelector(`.pick-btn[data-param="${key}"]`), key, o.value);
}

/* Queue a change using the row it came from for the label and the restart badge */
function queueSettingFrom(el, key, value) {
  if (el && el.dataset.attestation === '1') {
    toast('This setting can only be changed on the device itself', 'error');
    return;
  }
  const row = el?.closest('.section-item');
  const label = row?.querySelector('.item-title')?.textContent.trim() || settingsTitles[key] || key;
  const needsCycle = !!row?.querySelector('.needs-restart');
  if (sameValue(String(settingsParamCache[key] ?? ''), value)) return;
  queueChange(key, value, label, needsCycle);
}

function stepperControl(key, title, item, value, unit, enabled) {
  const step = parseFloat(item.step) || 1;
  const v = parseFloat(value);
  const has = !isNaN(v);
  const atMin = has && item.min !== undefined && v - step < parseFloat(item.min) - 1e-9;
  const atMax = has && item.max !== undefined && v + step > parseFloat(item.max) + 1e-9;
  const dis = enabled ? '' : 'disabled';
  return `<div class="stepper" data-param="${key}" data-min="${item.min ?? ''}" data-max="${item.max ?? ''}" data-step="${step}">
    <button type="button" class="step-btn" data-dir="-1" aria-label="Decrease ${escHtml(title)}" ${dis || (atMin ? 'disabled' : '')}>&#8722;</button>
    <button type="button" class="num-edit-btn" data-param="${key}"
      data-min="${item.min ?? ''}" data-max="${item.max ?? ''}" data-step="${step}"
      data-label="${escHtml(title)}" data-needs-cycle="${item.needs_onroad_cycle ? '1' : ''}" ${dis}>${fmtVal(value)}${unit}</button>
    <button type="button" class="step-btn" data-dir="1" aria-label="Increase ${escHtml(title)}" ${dis || (atMax ? 'disabled' : '')}>+</button>
  </div>`;
}

function stepSetting(btn) {
  const box = btn.closest('.stepper');
  const key = box.dataset.param;
  const step = parseFloat(box.dataset.step) || 1;
  const min = box.dataset.min !== '' ? parseFloat(box.dataset.min) : -Infinity;
  const max = box.dataset.max !== '' ? parseFloat(box.dataset.max) : Infinity;
  const precision = String(step).includes('.') ? String(step).split('.')[1].length : 0;
  const cur = parseFloat(shownValue(key, settingsParamCache[key]));
  const next = (isNaN(cur) ? Math.max(min, 0) : cur) + Number(btn.dataset.dir) * step;
  const v = parseFloat(Math.min(max, Math.max(min, next)).toFixed(precision));
  queueSettingFrom(btn, key, keptValue(key, v));
}

/* ---- Changed from default: a dot by the title, tap it to put the default back ---- */
let settingsDefaults = {};
const DEFAULT_MARK_WIDGETS = new Set(['toggle', 'multiple_button', 'option', 'calibrate']);

function isChangedFromDefault(key) {
  if (!key || !(key in settingsDefaults)) return false;
  const v = settingsParamCache[key];
  const d = settingsDefaults[key];
  if (v === null || v === undefined || v === '') return false;
  if (d === null || d === undefined) return true;
  const bool = x => ({ 'true': '1', 'false': '0' }[String(x).toLowerCase()] ?? String(x));
  return !sameValue(bool(v), bool(d));
}

function defaultLabel(key, widget) {
  const d = settingsDefaults[key];
  if (d === null || d === undefined) return 'not set';
  if (widget === 'toggle') return ['1', 'true'].includes(String(d).toLowerCase()) ? 'On' : 'Off';
  const labels = settingsOptionLabels[key] || {};
  const hit = Object.keys(labels).find(v => sameValue(v, String(d)));
  return hit !== undefined ? labels[hit] : String(d);
}

function defaultMark(key, widget, enabled) {
  if (!DEFAULT_MARK_WIDGETS.has(widget) || !isChangedFromDefault(key)) return '';
  const label = escHtml(defaultLabel(key, widget));
  return `<button type="button" class="changed-mark" data-param="${key}" data-default-label="${label}"
    title="Changed from the default (${label})${enabled ? '. Tap to reset' : ''}" aria-label="Changed from default, default is ${label}"
    ${enabled ? '' : 'disabled'}></button>`;
}

function resetToDefault(btn) {
  const key = btn.dataset.param;
  const d = settingsDefaults[key];
  const title = settingsTitles[key] || key;
  if (d === null || d === undefined) {
    toast(`${title} has no default value to go back to`, 'error');
    return;
  }
  showModal(escHtml(title), `<p>Back to the default: <b>${btn.dataset.defaultLabel}</b>?</p>
    <p class="modal-note">It joins the pending changes, nothing is saved until you apply them.</p>`, [
    { label: 'Cancel', action: '' },
    { label: 'Reset', action: `queueSettingFrom(document.querySelector('.changed-mark[data-param="${key}"]'), '${key}', settingsDefaults['${key}'])`, cls: 'btn-primary' },
  ]);
}

/* ---- Render a single setting item ---- */
let _descId = 0;
/* settings that only act together with another one: a note under them while the other one isn't set */
const SETTING_DEPENDS = {
  TeslaSetSpeedFollowsLimit: { key: 'SpeedLimitMode', value: '3', note: 'Only acts with Speed Limit Mode set to Assist' },
};

/* What a setting means on this car, when a capability changes it */
const CAPABILITY_NOTES = {
  SpeedLimitMode: { field: 'tesla_set_speed_follow', note: 'On this car Assist is "Set Speed Follows the Speed Limit": the car\'s own set speed is moved to the limit with the cruise stalk, with or without openpilot longitudinal. No need to set 130 km/h.' },
};

function capabilityNote(key, caps) {
  const c = CAPABILITY_NOTES[key];
  if (!c || !caps || caps[c.field] !== true) return '';
  return `<div class="item-dep-note info">&#8505; ${escHtml(c.note)}</div>`;
}

function dependencyNote(key, paramCache) {
  const dep = SETTING_DEPENDS[key];
  const on = String(paramCache[key] ?? '');
  if (!dep || !(on === '1' || on.toLowerCase() === 'true')) return '';
  const cur = String(paramCache[dep.key] ?? '');
  if (cur !== '' && Number(cur) === Number(dep.value)) return '';
  const label = (settingsOptionLabels[dep.key] || {})[cur] || cur || 'not set';
  return `<div class="item-dep-note">${escHtml(dep.note)} (now: ${escHtml(label)})</div>`;
}

function renderSettingItem(item, caps, paramCache, status, depth, forceDisabled = false) {
  const key = item.key || '';
  const override = WIDGET_OVERRIDES[key];
  const title = override?.title || buildTitle(item, paramCache);
  const desc = override?.description || item.description || '';
  const widget = override?.widget || item.widget || 'toggle';
  const needsCycle   = item.needs_onroad_cycle ? '<span class="pill pill-info needs-restart" title="Applies the next time the car starts"><i></i>Needs restart</span>' : '';
  const offroadOnly  = hasOffroadOnly(item.enablement) ? pill('idle', 'Parked only', 'Can only be changed while the car is parked') : '';
  const isBlocked    = !!item.blocked;
  const blockedBadge = isBlocked ? pill('idle', 'Device only', 'Can only be changed on the comma screen') : '';
  const needsAttest  = !!item.requires_attestation;
  const warning      = SETTING_WARNINGS[key];
  const warningBadge = warning ? pill('warn', 'Warning', warning) : '';
  const vis = evaluateRules(item.visibility, caps, paramCache, status);
  const enabled = !isBlocked && !forceDisabled && evaluateRules(item.enablement, caps, paramCache, status);
  const parentChecked = paramCache[key];

  if (!vis) return '';

  let controlHtml = '';
  const idAttr = `si-${key}`;

  if (widget === 'toggle') {
    const sv = String(parentChecked || '');
    const checked = sv === '1' || sv.toLowerCase() === 'true';
    controlHtml = `<label class="toggle">
      <input type="checkbox" id="${idAttr}" data-param="${key}" data-attestation="${needsAttest ? '1' : ''}" ${checked ? 'checked' : ''} ${!enabled ? 'disabled' : ''}>
      <span class="slider"></span>
    </label>`;

  } else if (widget === 'multiple_button' || widget === 'option') {
    const opts = item.options || [];
    if (opts.length) {
      const choices = opts.map(o => ({
        value: String(o.value), label: String(o.label),
        enabled: enabled && (widget === 'option' || evaluateRules(o.enablement, caps, paramCache, status)),
      }));
      controlHtml = choiceControl(key, title, choices, String(paramCache[key] ?? ''), enabled, needsAttest);
    } else if (item.min !== undefined || item.max !== undefined) {
      const unit = speedUnit(key, item, status.is_metric, paramCache);
      controlHtml = stepperControl(key, title, shownItem(key, item), shownValue(key, paramCache[key]), unit, enabled);
    } else {
      /* option widget with no predefined choices and no range = display only */
      const unit = speedUnit(key, item, status.is_metric, paramCache);
      controlHtml = `<span class="item-value-mono">${fmtVal(shownValue(key, paramCache[key]))}${unit}</span>`;
    }

  } else if (widget === 'calibrate') {
    const v = parseFloat(paramCache[key]) || 0;
    const cm = Math.round(Math.abs(v) * 100);
    const sideLabel = cm === 0 ? 'Centered' : (v > 0 ? `${cm}cm left` : `${cm}cm right`);
    controlHtml = `<button class="calibrate-btn" data-param="${key}"
      data-min="${item.min ?? ''}" data-max="${item.max ?? ''}" data-step="${item.step ?? 1}"
      data-label="${title.replace(/'/g, "\\'")}" data-needs-cycle="${item.needs_onroad_cycle ? '1' : ''}"
      ${!enabled ? 'disabled' : ''}>${sideLabel}</button>`;

  } else if (widget === 'info') {
    controlHtml = `<span class="info-display">${fmtVal(paramCache[key])}</span>`;

  } else if (widget === 'button') {
    controlHtml = `<button class="action-btn" data-param="${key}" ${!enabled ? 'disabled' : ''}>${item.action || title}</button>`;

  } else {
    controlHtml = `<span class="item-value-mono">${fmtVal(paramCache[key])}</span>`;
  }

  const disabledReason = (!enabled || isBlocked) ? getDisabledReason(item, caps, paramCache, status, forceDisabled) : '';
  const extraClasses = `${!enabled && !isBlocked ? 'disabled' : ''} ${isBlocked ? 'blocked' : ''}`;
  /* The Offroad badge already says this one, every other reason needs spelling out */
  const reasonBadge = (disabledReason && !isBlocked && !(disabledReason === OFFROAD_REASON && offroadOnly))
    ? pill('idle', disabledReason) : '';
  const rowTitle = disabledReason ? ` title="${escHtml(disabledReason)}"` : '';
  const indentStyle = depth > 0 ? ` style="padding-left:${1.25 + depth * 1.25}rem"` : '';

  /* Collapsible description: show first 100 chars, expand on click */
  let descHtml = '';
  if (desc) {
    const stripped = desc.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
    const did = `desc-${key || (_descId++)}`;
    if (stripped.length > 120) {
      descHtml = `<div class="item-desc" id="${did}">
        <span class="desc-short">${stripped.slice(0, 120).trim()}… <button class="desc-expand" onclick="expandDesc('${did}')">more</button></span>
        <span class="desc-full hidden">${desc} <button class="desc-expand" onclick="collapseDesc('${did}')">less</button></span>
      </div>`;
    } else {
      descHtml = `<div class="item-desc">${desc}</div>`;
    }
  }

  /* Details popover (from item.details field) */
  let detailBtn = '';
  if (item.details) {
    const safeTitle = title.replace(/\\/g, '\\\\').replace(/'/g, "\\'");
    const safeDetails = item.details.replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/</g, '&lt;').replace(/>/g, '&gt;');
    detailBtn = `<button class="item-detail-btn" onclick="showModal('${safeTitle}','<p>${safeDetails}</p>',[{label:'Close',action:'',cls:'btn-primary'}])" title="More info">i</button>`;
  }

  const isFav = key && settingsFavorites.includes(key);
  const favBtn = key ? `<button class="fav-btn ${isFav ? 'active' : ''}" onclick="toggleSettingsFav('${key}', this)" title="Favorite">${isFav ? '★' : '☆'}</button>` : '';

  let html = `<div class="section-item ${extraClasses}"${indentStyle}${rowTitle}>`;
  html += `<div class="item-info"><div class="item-title">${title}${defaultMark(key, widget, enabled)}${favBtn}${detailBtn}${warningBadge}${needsCycle}${offroadOnly}${blockedBadge}${reasonBadge}</div>${descHtml}${dependencyNote(key, paramCache)}${capabilityNote(key, caps)}</div>`;
  html += `<div class="item-control">${controlHtml}</div>`;
  html += `</div>`;

  return html;
}

function expandDesc(id) {
  const el = document.getElementById(id);
  if (!el) return;
  el.querySelector('.desc-short').classList.add('hidden');
  el.querySelector('.desc-full').classList.remove('hidden');
}
function collapseDesc(id) {
  const el = document.getElementById(id);
  if (!el) return;
  el.querySelector('.desc-short').classList.remove('hidden');
  el.querySelector('.desc-full').classList.add('hidden');
}

/* ---- Render sub_items recursively ---- */
function renderSubItems(items, caps, paramCache, status, depth, forceDisabled = false) {
  if (!items) return '';
  let html = '';
  items.forEach(item => {
    html += renderSettingItem(item, caps, paramCache, status, depth, forceDisabled);
    const parentVal = paramCache[item.key];
    const parentOn = parentVal === '1' || String(parentVal).toLowerCase() === 'true';
    if (item.sub_items && parentOn) {
      html += renderSubItems(item.sub_items, caps, paramCache, status, depth + 1, forceDisabled);
    }
  });
  return html;
}

/* ---- Follow the comma live while the settings page is open (live.js) ---- */
let settingsValuesPath = null;  // the values request of the loaded page, watched so changes made elsewhere show
function startSettingsStatusPoll() {
  liveWatch('set:status', '/api/status', 1000, (s, st) => {
    if (st !== 200 || !s) return;
    if (s.is_offroad !== settingsStatus.is_offroad || s.is_metric !== settingsStatus.is_metric || s.engaged !== settingsStatus.engaged) {
      settingsStatus = s;
      maybeReEval();
    }
  });
  if (settingsValuesPath) {
    liveWatch('set:values', settingsValuesPath, 2000, (values, st) => {
      if (st !== 200 || !values) return;
      let changed = false;
      for (const k of Object.keys(settingsParamCache)) {
        const v = k in values ? values[k] : null;
        // a value the user is editing here stays as they left it
        if (k in pendingChanges || JSON.stringify(v) === JSON.stringify(settingsParamCache[k])) continue;
        settingsParamCache[k] = v;
        changed = true;
      }
      if (changed) maybeReEval();
    });
  }
}
function stopSettingsStatusPoll() {
  liveUnwatchPrefix('set:');
}

/* ---- Main settings loader ---- */
async function loadSettings() {
  startSettingsStatusPoll();
  const container = document.getElementById('settings-panels');
  try {
    const [schema, caps, status_] = await Promise.all([
      api('/api/settings/schema'),
      api('/api/capabilities'),
      api('/api/status'),
    ]);
    settingsSchema = schema;
    settingsCapabilities = caps;
    settingsStatus = status_;

    /* Collect all param keys from items + rules */
    const neededKeys = new Set();
    function walkItems(items) {
      if (!items) return;
      items.forEach(item => {
        if (item.key) {
          neededKeys.add(item.key);
          if (item.title) settingsTitles[item.key] = item.title;
          if (item.options) settingsOptionLabels[item.key] = Object.fromEntries(item.options.map(o => [String(o.value), o.label]));
        }
        if (item.title_param_suffix && item.title_param_suffix.param) neededKeys.add(item.title_param_suffix.param);
        [item.visibility, item.enablement].forEach(rules => {
          if (rules) walkRules(rules);
        });
        (item.options || []).forEach(o => {
          if (o.enablement) walkRules(o.enablement);
        });
        if (item.sub_items) walkItems(item.sub_items);
      });
    }
    function walkRules(rules) {
      rules.forEach(r => {
        if (r.type === 'param' || r.type === 'param_compare') neededKeys.add(r.key);
        if (r.condition) walkRules([r.condition]);
        if (r.conditions) walkRules(r.conditions);
      });
    }
    (schema.panels || []).forEach(p => {
      (p.sections || []).forEach(s => {
        walkItems(s.items);
        (s.sub_panels || []).forEach(sp => walkItems(sp.items));
      });
      walkItems(p.items);
      (p.sub_panels || []).forEach(sp => walkItems(sp.items));
    });
    Object.values(schema.vehicle_settings || {}).forEach(v => walkItems(v.items || v));

    /* One request for every value, stored or default, as sunnylink's getParams */
    const keys = [...neededKeys];
    const q = encodeURIComponent(keys.join(','));
    const [values, defaults] = await Promise.all([
      api(`/api/settings/values?keys=${q}`, { silent: true }).catch(() => ({})),
      api(`/api/settings/defaults?keys=${q}`, { silent: true }).catch(() => ({})),
    ]);
    settingsDefaults = defaults;
    keys.forEach(k => { settingsParamCache[k] = k in values ? values[k] : null; });
    settingsValuesPath = `/api/settings/values?keys=${q}`;
    startSettingsStatusPoll();  // now with the values watch too

    try { settingsFavorites = await api('/api/settings/favorites'); } catch { settingsFavorites = []; }

    renderSettingsUI();
  } catch (e) {
    console.error('loadSettings error:', e);
    container.innerHTML = '<p>Could not load settings schema.</p><pre style="color:var(--red);font-size:0.8rem;margin-top:0.5rem">' + escHtml(e.message) + '</pre>';
  }
}

function renderSettingsUI() {
  const schema = settingsSchema;
  if (!schema) return;  // a re-render can be queued before the schema has loaded
  const caps = settingsCapabilities;
  const pc = settingsParamCache;
  const st = settingsStatus;
  const container = document.getElementById('settings-panels');

  /* while driving, say why some settings are locked (parked needs no banner: the bar shows Parked) */
  const lockNote = document.getElementById('settings-lock');
  if (lockNote) lockNote.innerHTML = st.is_offroad ? '' : notice('info', 'Driving', 'Settings marked Parked only are locked until the car is parked.');

  function subPanelVisible(sub) {
    /* trigger_key names the param whose item opens the panel; only trigger_condition decides when it is
       available. Without one the panel is always there, like the device's Speed Limit button
       (its trigger SpeedLimitMode is an item of the panel itself, so gating on it would hide its own control). */
    if (!sub.trigger_key || sub.trigger_condition === undefined || sub.trigger_condition === null) return true;
    const val = pc[sub.trigger_key];
    if (sub.trigger_condition && typeof sub.trigger_condition === 'object')
      return evaluateRule(sub.trigger_condition, caps, pc, st);
    return String(val) === String(sub.trigger_condition);
  }

  const q = settingsSearchQuery;
  function itemMatches(item) {
    if (!q) return true;
    const title = (item.title || '').toLowerCase();
    const desc = (item.description || '').replace(/<[^>]+>/g, ' ').toLowerCase();
    const key = (item.key || '').toLowerCase();
    return title.includes(q) || desc.includes(q) || key.includes(q);
  }

  let html = '';
  const navItems = [];  /* [panel element id, label] for the section bar */

  /* Favorites panel */
  if (settingsFavorites.length) {
    const favSet = new Set(settingsFavorites);
    const favItems = [];
    function collectFav(items) {
      if (!items) return;
      items.forEach(item => {
        if (item.key && favSet.has(item.key) && evaluateRules(item.visibility, caps, pc, st)) {
          favItems.push(item);
        }
        if (item.sub_items) collectFav(item.sub_items);
      });
    }
    (schema.panels || []).forEach(p => {
      (p.sections || []).forEach(s => {
        collectFav(s.items);
        (s.sub_panels || []).forEach(sp => collectFav(sp.items));
      });
      collectFav(p.items);
      (p.sub_panels || []).forEach(sp => collectFav(sp.items));
    });
    Object.values(schema.vehicle_settings || {}).forEach(v => collectFav(v.items || v));
    if (favItems.length) {
      navItems.push(['sp-favorites', '★ Favorites']);
      let favHtml = `<div class="panel" id="sp-favorites"><div class="panel-header"><span>Favorites</span></div><div class="panel-section">`;
      favHtml += renderSubItems(favItems, caps, pc, st, 0);
      favHtml += `</div></div>`;
      html += favHtml;
    }
  }

  let totalItems = 0;
  let visibleItems = 0;
  for (const panel of schema.panels || []) {
    if (!evaluateRules(panel.visibility, caps, pc, st)) continue;
    const panelLabel = (panel.label || '').toLowerCase();
    const panelMatch = !q || panelLabel.includes(q);

    let panelHtml = '';
    for (const section of panel.sections || []) {
      if (!evaluateRules(section.visibility, caps, pc, st)) continue;
      const sectionEnabled = evaluateRules(section.enablement, caps, pc, st);
      const sectionReason = sectionEnabled ? false : (explainRules(section.enablement, caps, pc, st) || 'Not supported in this vehicle configuration');
      const sectionTitle = (section.title || '').toLowerCase();
      const sectionDesc = (section.description || '').toLowerCase();
      const sectionMatch = panelMatch || !q || sectionTitle.includes(q) || sectionDesc.includes(q);

      const sectionItems = (section.items || []).filter(itemMatches);
      const matchingSubPanels = (section.sub_panels || []).filter(sub => {
        if (!subPanelVisible(sub)) return false;
        if (sectionMatch || panelMatch) return true;
        return (sub.items || []).some(itemMatches);
      });

      if (!sectionItems.length && !matchingSubPanels.length) continue;

      const sectionCount = (section.items || []).length;
      let sectionHtml = renderSubItems(sectionItems, caps, pc, st, 0, sectionReason);
      totalItems += sectionCount;
      visibleItems += sectionItems.length;
      for (const sub of matchingSubPanels) {
        if (sub.title || sub.label) sectionHtml += `<div class="section-title">${sub.title || sub.label}</div>`;
        const subItems = (sub.items || []).filter(itemMatches);
        totalItems += (sub.items || []).length;
        visibleItems += subItems.length;
        sectionHtml += renderSubItems(subItems, caps, pc, st, 0, sectionReason);
      }
      /* Every item can be hidden on this car: don't leave a heading with nothing under it */
      if (!sectionHtml) continue;
      let sectionHead = '';
      if (section.title) sectionHead += `<div class="section-title">${section.title}</div>`;
      if (section.description) sectionHead += `<div class="section-desc">${section.description}</div>`;
      panelHtml += `<div class="panel-section">${sectionHead}${sectionHtml}</div>`;
    }
    if (!panelHtml) continue;
    const pid = `sp-${panel.id}`;
    navItems.push([pid, panel.label]);
    const pdesc = panel.description ? `<span class="panel-desc">${escHtml(panel.description)}</span>` : '';
    html += `<div class="panel" id="${pid}"><div class="panel-header"><span>${panel.label}</span>${pdesc}</div>${panelHtml}</div>`;
  }

  /* vehicle_settings: filter by current car brand if capability data available */
  const carBrand = (caps.brand || '').toLowerCase();
  for (const [brand, vs] of Object.entries(schema.vehicle_settings || {})) {
    if (carBrand && brand.toLowerCase() !== carBrand) continue;
    const items = (vs.items || vs).filter(itemMatches);
    const vsCount = (vs.items || vs).length;
    totalItems += vsCount;
    visibleItems += items.length;
    if (!items || !items.length) continue;
    navItems.push([`sp-vehicle-${brand}`, 'Vehicle']);
    html += `<div class="panel" id="sp-vehicle-${brand}"><div class="panel-header"><span>Vehicle: ${brand}</span><span class="panel-desc">Settings for this car</span></div>`;
    html += `<div class="panel-section">`;
    html += renderSubItems(items, caps, pc, st, 0);
    html += `</div></div>`;
  }

  container.innerHTML = html || (q ? '<p class="settings-empty">No setting matches your search.</p>' : '');
  renderSettingsNav(navItems);

  const countEl = document.getElementById('settings-search-count');
  if (countEl) countEl.textContent = q ? `${visibleItems} / ${totalItems}` : '';

  /* Wire up toggle events: queue change, don't apply immediately */
  container.querySelectorAll('input[type="checkbox"]').forEach(cb => {
    cb.addEventListener('change', (e) => {
      if (e.target.dataset.attestation === '1') {
        e.target.checked = !e.target.checked; // revert
        toast('This setting can only be changed on the device itself', 'error');
        return;
      }
      const key = e.target.dataset.param;
      const val = e.target.checked ? '1' : '0';
      const labelEl = e.target.closest('.section-item')?.querySelector('.item-title');
      const label = labelEl ? labelEl.textContent.trim() : key;
      const needsCycle = e.target.closest('.section-item')?.querySelector('.needs-restart') !== null;
      if (val === '1' && SETTING_WARNINGS[key]) {
        e.target.checked = false;
        pendingConfirm = { key, label, needsCycle };
        showModal(`${escHtml(settingsTitles[key] || key)}`, `<p>${escHtml(SETTING_WARNINGS[key])}</p>`, [
          { label: 'Cancel', action: '' },
          { label: 'Turn on', action: 'confirmRiskyToggle()', cls: 'btn-danger' },
        ]);
        return;
      }
      if (val === '1') queueToggle(key, label, needsCycle);
      else queueChange(key, val, label, needsCycle);
    });
  });

  container.querySelectorAll('button.changed-mark').forEach(btn => btn.addEventListener('click', () => resetToDefault(btn)));

  /* Choices: one tap in a row, or a picker for longer lists */
  container.querySelectorAll('button.seg-btn').forEach(btn => {
    btn.addEventListener('click', () => queueSettingFrom(btn, btn.dataset.param, btn.dataset.value));
  });
  container.querySelectorAll('button.pick-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      if (btn.dataset.attestation === '1') { toast('This setting can only be changed on the device itself', 'error'); return; }
      openChoicePicker(btn.dataset.param);
    });
  });

  /* Numbers: - and + step, the value opens the editor */
  container.querySelectorAll('.stepper button.step-btn').forEach(btn => {
    btn.addEventListener('click', () => stepSetting(btn));
  });
  container.querySelectorAll('button.num-edit-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const d = btn.dataset;
      openNumModal(d.param, shownValue(d.param, settingsParamCache[d.param]), d.min, d.max, d.step, d.label, d.needsCycle === '1');
    });
  });

  /* Wire up calibrate buttons */
  container.querySelectorAll('button.calibrate-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
      const key = e.target.dataset.param;
      openCalibrateModal(
        key,
        settingsParamCache[key],
        e.target.dataset.min,
        e.target.dataset.max,
        e.target.dataset.step,
        e.target.dataset.label,
        e.target.dataset.needsCycle === '1',
      );
    });
  });

  /* Wire up button events: apply immediately (one-shot action, not a setting) */
  container.querySelectorAll('button.action-btn').forEach(btn => {
    btn.addEventListener('click', async (e) => {
      const key = e.target.dataset.param;
      try {
        await api(`/api/params/${key}`, { method: 'POST', body: JSON.stringify({ value: '1' }) });
        toast(`${key}: done`, 'success');
      } catch {}
    });
  });
}

/* ---- Section bar: jump to a panel, and show the one being read ---- */
let settingsNavObserver = null;
let settingsNavActive = null;

function renderSettingsNav(items) {
  const nav = document.getElementById('settings-nav');
  if (!nav) return;
  nav.innerHTML = items.map(([id, label]) =>
    `<button type="button" class="snav-btn ${id === settingsNavActive ? 'active' : ''}" data-target="${id}">${escHtml(label)}</button>`).join('');
  nav.hidden = items.length < 2;
  nav.querySelectorAll('.snav-btn').forEach(b => b.addEventListener('click', () => {
    settingsNavActive = b.dataset.target;
    markSettingsNav();
    document.getElementById(b.dataset.target)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }));

  settingsNavObserver?.disconnect();
  if (!('IntersectionObserver' in window)) return;
  const visible = new Map();
  settingsNavObserver = new IntersectionObserver(entries => {
    entries.forEach(e => visible.set(e.target.id, e.isIntersecting ? e.boundingClientRect.top : null));
    /* the panel nearest the top of the screen */
    let best = null, bestTop = Infinity;
    visible.forEach((top, id) => { if (top !== null && Math.abs(top) < bestTop) { best = id; bestTop = Math.abs(top); } });
    if (best && best !== settingsNavActive) { settingsNavActive = best; markSettingsNav(); }
  }, { rootMargin: '-110px 0px -55% 0px' });
  items.forEach(([id]) => { const el = document.getElementById(id); if (el) settingsNavObserver.observe(el); });
}

function markSettingsNav() {
  document.querySelectorAll('#settings-nav .snav-btn').forEach(b => {
    const on = b.dataset.target === settingsNavActive;
    b.classList.toggle('active', on);
    if (on) b.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  });
}

function maybeReEval() {
  if (reEvalPending) return;
  reEvalPending = true;
  requestAnimationFrame(() => {
    reEvalPending = false;
    renderSettingsUI();
  });
}

function onSettingsSearchInput() {
  settingsSearchQuery = (document.getElementById('settings-search')?.value || '').toLowerCase().trim();
  toggleSearchClear('settings');
  renderSettingsUI();
}
function clearSettingsSearch() {
  document.getElementById('settings-search').value = '';
  settingsSearchQuery = '';
  toggleSearchClear('settings');
  renderSettingsUI();
}
function clearModelSearch() {
  document.getElementById('model-search').value = '';
  document.getElementById('model-search-clear').classList.remove('visible');
  filterModels();
}
function toggleSearchClear(prefix) {
  const inp = document.getElementById(prefix + '-search');
  const btn = document.getElementById(prefix + '-search-clear');
  if (inp && btn) btn.classList.toggle('visible', inp.value.length > 0);
}
