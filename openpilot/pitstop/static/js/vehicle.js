/* ============ VEHICLE ============ */
let vehicleData = null;
let vehiclePlatforms = null;
let fingerprintDiag = null;

async function loadVehicle() {
  try {
    const [vehicle, platforms] = await Promise.all([
      api('/api/vehicle'),
      api('/api/vehicle/platforms'),
    ]);
    vehicleData = vehicle;
    vehiclePlatforms = platforms;
    renderVehicleUI();
  } catch (e) {
    document.getElementById('vehicle-name').textContent = 'Error loading vehicle';
  }
  loadFingerprintDiagnostics();
  loadIgnitionDiagnostics();
}

async function loadIgnitionDiagnostics() {
  try {
    ignitionDiag = await api('/api/vehicle/ignition_diagnostics');
    renderIgnitionDiagnostics();
  } catch (e) {
    console.error('Failed to load ignition diagnostics:', e);
  }
}

function saveExpandedSteps(prefix) {
  return [...document.querySelectorAll(`[id^="${prefix}-step-"].fp-expanded`)].map(
    el => el.id.replace(`${prefix}-step-`, '')
  );
}

function restoreExpandedSteps(prefix, ids) {
  ids.forEach(id => {
    const el = document.getElementById(`${prefix}-step-${id}`);
    if (el) el.classList.add('fp-expanded');
  });
}

function renderIgnitionDiagnostics() {
  const container = document.getElementById('ignition-workflow');
  if (!container || !ignitionDiag) return;

  const { decision_tree, result, panda_info, startup_conditions, history } = ignitionDiag;

  let treeHtml = '<div class="fp-tree">';
  treeHtml += '<div class="fp-tree-title">DECISION TREE</div>';
  treeHtml += '<div class="fp-tree-branches">';
  decision_tree.forEach((branch, i) => {
    const cls = branch.status === 'winner' ? 'fp-winner' : branch.status === 'overridden' ? 'fp-overridden' : branch.status === 'failed' ? 'fp-failed' : 'fp-skipped';
    const icon = branch.status === 'winner' ? '✓' : branch.status === 'overridden' ? '→' : branch.status === 'failed' ? '✗' : '○';
    const arrow = i < decision_tree.length - 1 ? '<div class="fp-tree-arrow">↓</div>' : '';

    let detailsHtml = '';
    if (branch.details && Object.keys(branch.details).length > 0) {
      detailsHtml += '<div class="fp-step-details">';
      for (const [key, value] of Object.entries(branch.details)) {
        const displayValue = value === null ? 'null' : value === undefined ? 'N/A' : Array.isArray(value) ? value.join(', ') : String(value);
        detailsHtml += `<div class="fp-detail-row"><span class="fp-detail-key">${key}:</span><span class="fp-detail-value">${displayValue}</span></div>`;
      }
      detailsHtml += '</div>';
    }

    let winnerNotice = branch.status === 'winner' ? '<div class="fp-winner-notice">✓ THIS STEP DETERMINED THE FINAL STATE</div>' : '';
    let overrideNotice = branch.status === 'overridden' ? '<div class="fp-override-notice">OVERRIDDEN — Condition not met, fallback to next step</div>' : '';

    treeHtml += `
      <div class="fp-tree-branch ${cls}" onclick="toggleIgnitionStep(${branch.num})">
        <div class="fp-tree-branch-header">
          <span class="fp-tree-num">${branch.num}</span>
          <span class="fp-tree-icon">${icon}</span>
          <span class="fp-tree-condition">${branch.condition}</span>
          <span class="fp-step-status">${branch.status.toUpperCase()}</span>
        </div>
        <div class="fp-tree-result">${branch.result}</div>
        <div class="fp-step-content" id="ignition-step-${branch.num}">
          ${winnerNotice}
          ${overrideNotice}
          ${detailsHtml}
        </div>
      </div>
      ${arrow}
    `;
  });
  treeHtml += '</div></div>';
  document.getElementById('ignition-tree').innerHTML = treeHtml;

  let pandaInfoHtml = '';
  if (panda_info && panda_info.panda_states && panda_info.panda_states.length > 0) {
    const ps = panda_info.panda_states[0];
    pandaInfoHtml = `
      <div class="ignition-panda-info">
        <div class="panda-info-row"><span class="panda-info-label">Pandas Connected:</span><span class="panda-info-value">${panda_info.count}</span></div>
        <div class="panda-info-row"><span class="panda-info-label">Voltage:</span><span class="panda-info-value">${ps.voltage ? ps.voltage.toFixed(1) + 'V' : 'N/A'}</span></div>
        <div class="panda-info-row"><span class="panda-info-label">Temperature:</span><span class="panda-info-value">${ps.temperature ? ps.temperature + '°C' : 'N/A'}</span></div>
        <div class="panda-info-row"><span class="panda-info-label">Serial:</span><span class="panda-info-value">${ps.serial || 'N/A'}</span></div>
      </div>
    `;
  }

  let startupConditionsHtml = '';
  if (startup_conditions) {
    const conditions = [
      { key: 'Thermal', val: startup_conditions.thermal, icon: startup_conditions.thermal.blocking ? '✗' : '✓' },
      { key: 'Space', val: startup_conditions.space, icon: startup_conditions.space.blocking ? '✗' : '✓' },
      { key: 'Terms', val: startup_conditions.terms, icon: startup_conditions.terms.blocking ? '✗' : '✓' },
      { key: 'Offroad', val: startup_conditions.offroad, icon: startup_conditions.offroad.blocking ? '✗' : '✓' },
      { key: 'Panda', val: startup_conditions.panda, icon: startup_conditions.panda.blocking ? '✗' : '✓' },
    ];
    startupConditionsHtml = '<div class="ignition-startup-conditions">';
    conditions.forEach(c => {
      const val = c.val;
      const st = c.icon === '✓' ? 'ok' : 'blocking';
      let extra = '';
      if (val.status) extra = ` (${val.status})`;
      else if (val.free_pct !== undefined && val.free_pct !== null) extra = ` (${val.free_pct}% free)`;
      startupConditionsHtml += `<div class="startup-condition ${st}">${c.icon} ${c.key}: ${val.blocking ? 'BLOCKING' : 'OK'}${extra}</div>`;
    });
    startupConditionsHtml += '</div>';
  }

  let historyHtml = '';
  if (history && history.length > 0) {
    historyHtml = '<div class="ignition-history">';
    history.forEach(h => {
      historyHtml += `<div class="history-item">${h.msg.substring(0, 80)}...</div>`;
    });
    historyHtml += '</div>';
  }

  container.innerHTML = '<div class="ignition-extras">' + pandaInfoHtml + startupConditionsHtml + historyHtml + '</div>';
}

function toggleIgnitionStep(stepId) {
  const el = document.getElementById(`ignition-step-${stepId}`);
  if (el) el.closest('.fp-tree-branch')?.classList.toggle('fp-expanded');
}

let ignitionDiag = null;

async function loadFingerprintDiagnostics() {
  try {
    fingerprintDiag = await api('/api/vehicle/fingerprint_diagnostics');
    renderFingerprintDiagnostics();
  } catch (e) {
    console.error('Failed to load fingerprint diagnostics:', e);
  }
}

function renderFingerprintDiagnostics() {
  const container = document.getElementById('fingerprint-workflow');
  if (!container || !fingerprintDiag) return;

  const { decision_tree, steps, result, cached_historical } = fingerprintDiag;

  let treeHtml = '<div class="fp-tree">';
  treeHtml += '<div class="fp-tree-title">DECISION TREE</div>';
  treeHtml += '<div class="fp-tree-branches">';
  decision_tree.forEach((branch, i) => {
    const cls = branch.status === 'winner' ? 'fp-winner' : branch.status === 'overridden' ? 'fp-overridden' : branch.status === 'failed' ? 'fp-failed' : 'fp-skipped';
    const icon = branch.status === 'winner' ? '\u2713' : branch.status === 'overridden' ? '\u2192' : branch.status === 'failed' ? '\u2717' : '\u25CB';
    const arrow = i < decision_tree.length - 1 ? '<div class="fp-tree-arrow">\u2193</div>' : '';

    const step = steps.find(s => s.id === branch.num);
    const stepTitle = step ? step.title : '';
    const stepAction = step ? step.action : '';

    let detailsHtml = '';
    if (branch.details && Object.keys(branch.details).length > 0) {
      detailsHtml += '<div class="fp-step-details">';
      for (const [key, value] of Object.entries(branch.details)) {
        const displayValue = value === null ? 'null' : value === undefined ? 'N/A' : Array.isArray(value) ? value.join(', ') : String(value);
        detailsHtml += '<div class="fp-detail-row"><span class="fp-detail-key">' + key + ':</span><span class="fp-detail-value">' + displayValue + '</span></div>';
      }
      detailsHtml += '</div>';
    }

    let failureReasonsHtml = '';
    if (step && step.failure_reasons && step.failure_reasons.length > 0) {
      failureReasonsHtml += '<div class="fp-failure-reasons">';
      failureReasonsHtml += '<div class="fp-failure-header">Why it would FAIL:</div>';
      step.failure_reasons.forEach(reason => {
        failureReasonsHtml += '<div class="fp-failure-item">\u2514\u2500 ' + reason + '</div>';
      });
      failureReasonsHtml += '</div>';
    }

    let winnerNotice = branch.status === 'winner' ? '<div class="fp-winner-notice">\u2713 THIS STEP DETERMINED THE FINAL FINGERPRINT</div>' : '';
    let overrideNotice = branch.status === 'overridden' ? '<div class="fp-override-notice">OVERRIDDEN \u2014 Condition not met, fallback to next step</div>' : '';

    treeHtml += [
      '<div class="fp-tree-branch ' + cls + '" onclick="toggleFingerprintStep(' + branch.num + ')">',
      '  <div class="fp-tree-branch-header">',
      '    <span class="fp-tree-num">' + branch.num + '</span>',
      '    <span class="fp-tree-icon">' + icon + '</span>',
      '    <span class="fp-tree-condition">' + branch.condition + '</span>',
      '    <span class="fp-step-status">' + branch.status.toUpperCase() + '</span>',
      '  </div>',
      '  <div class="fp-tree-result">' + branch.result + '</div>',
      '  <div class="fp-step-content" id="fp-step-' + branch.num + '">',
      (stepTitle ? '    <div class="fp-decision-logic">Step ' + branch.num + ': ' + stepTitle.toUpperCase() + '</div>' : ''),
      (stepAction ? '    <div class="fp-action">Action: ' + stepAction + '</div>' : ''),
      '    ' + winnerNotice,
      '    ' + overrideNotice,
      '    ' + detailsHtml,
      '    ' + failureReasonsHtml,
      '  </div>',
      '</div>',
      arrow,
    ].filter(Boolean).join('\n');
  });
  treeHtml += '</div></div>';
  document.getElementById('fp-tree').innerHTML = treeHtml;

  let cachedHistoricalHtml = '';
  if (cached_historical) {
    cachedHistoricalHtml = [
      '<div class="fp-cached-historical">',
      '  <div class="fp-cached-header">\u26A0\uFE0F CACHED FINGERPRINT FROM PREVIOUS BOOT</div>',
      '  <div class="fp-cached-note">' + cached_historical.note + '</div>',
      '  <div class="fp-cached-details">',
      '    <div class="fp-cached-row"><span>Original source:</span><span>' + cached_historical.source + ' (' + cached_historical.source_step + ')</span></div>',
      '    <div class="fp-cached-row"><span>Fingerprint:</span><span>' + cached_historical.fingerprint + '</span></div>',
      '    <div class="fp-cached-row"><span>VIN:</span><span>' + (cached_historical.vin || 'N/A') + '</span></div>',
      '    <div class="fp-cached-row"><span>ECUs:</span><span>' + cached_historical.ecus + '</span></div>',
      '    <div class="fp-cached-row"><span>Fuzzy match:</span><span>' + (cached_historical.fuzzy ? 'Yes' : 'No') + '</span></div>',
      '  </div>',
      '</div>'
    ].join('\n');
  }

  let resultHtml = '';
  if (result) {
    const isSuccess = result.status !== 'mock';
    const resultIcon = isSuccess ? '\u2713' : '\u2717';
    const resultClass = isSuccess ? 'fp-success' : 'fp-failed';
    resultHtml = [
      '<div class="fp-result ' + resultClass + '">',
      '  <div class="fp-result-header">',
      '    <span class="fp-result-icon">' + resultIcon + '</span>',
      '    <span class="fp-result-title">' + (result.status === 'mock' ? 'MOCK FALLBACK' : 'FINGERPRINTED') + '</span>',
      (result.winner_branch ? '    <span class="fp-winner-badge">Step ' + result.winner_branch + ' won</span>' : ''),
      '  </div>',
      '  <div class="fp-result-summary">',
      '    ' + (result.fingerprint || 'No fingerprint') + (result.source ? ' \u2022 Source: ' + result.source : '') + (result.is_fuzzy_match !== null ? ' \u2022 Fuzzy: ' + (result.is_fuzzy_match ? 'Yes' : 'No') : ''),
      '  </div>',
      (result.vin ? '  <div class="fp-result-vin">VIN: ' + result.vin + '</div>' : ''),
      (fingerprintDiag.platform_info && fingerprintDiag.platform_info.dbc_names ? '  <div class="fp-result-dbc">DBC: ' + fingerprintDiag.platform_info.dbc_names.join(', ') + '</div>' : ''),
      '</div>'
    ].filter(Boolean).join('\n');
  }

  container.innerHTML = cachedHistoricalHtml + resultHtml;
}
function toggleFingerprintStep(stepId) {
  const el = document.getElementById(`fp-step-${stepId}`);
  if (el) el.closest('.fp-tree-branch')?.classList.toggle('fp-expanded');
}

function renderVehicleUI() {
  if (!vehicleData) return;
  const nameEl = document.getElementById('vehicle-name');
  const badgeEl = document.getElementById('vehicle-status-badge');
  const detailsEl = document.getElementById('vehicle-status-details');
  const actionsEl = document.getElementById('vehicle-actions');

  const { platform_bundle, fingerprint, status } = vehicleData;

  let displayName = 'Unrecognized Vehicle';
  let badgeText = '';
  let badgeClass = 'badge-unrecognized';

  if (status === 'manual' && platform_bundle) {
    displayName = platform_bundle.name || 'Manual Selection';
    badgeText = 'Manual';
    badgeClass = 'badge-manual';
  } else if (status === 'auto' && fingerprint) {
    displayName = fingerprint;
    badgeText = 'Auto-detected';
    badgeClass = 'badge-auto';
  }

  nameEl.textContent = displayName;
  badgeEl.textContent = badgeText;
  badgeEl.className = 'vehicle-status-badge ' + badgeClass;

  let detailsHtml = '';
  if (status === 'auto' && fingerprint) {
    detailsHtml += `<div class="detail-row"><span class="label">Fingerprint:</span><span class="value">${fingerprint}</span></div>`;
  }
  if (platform_bundle) {
    detailsHtml += `<div class="detail-row"><span class="label">Platform:</span><span class="value">${platform_bundle.platform || '—'}</span></div>`;
    detailsHtml += `<div class="detail-row"><span class="label">Make:</span><span class="value">${platform_bundle.make || '—'}</span></div>`;
    detailsHtml += `<div class="detail-row"><span class="label">Brand:</span><span class="value">${platform_bundle.brand || '—'}</span></div>`;
  }
  detailsEl.innerHTML = detailsHtml;

  let actionsHtml = '';
  if (status === 'manual' || status === 'auto') {
    actionsHtml += `<button class="btn btn-sm" onclick="openVehicleSelector()">Change Vehicle</button>`;
  }
  if (status === 'manual') {
    actionsHtml += `<button class="btn btn-sm btn-danger" onclick="removeVehicleSelection()">Remove</button>`;
  }
  if (status === 'unrecognized') {
    actionsHtml += `<button class="btn btn-sm" onclick="openVehicleSelector()">Select Vehicle</button>`;
  }
  actionsEl.innerHTML = actionsHtml;

  renderVehicleList();
}

function renderVehicleList() {
  if (!vehiclePlatforms) return;
  const container = document.getElementById('vehicle-list');
  const query = (document.getElementById('vehicle-search')?.value || '').toLowerCase();

  const makes = {};
  Object.entries(vehiclePlatforms).forEach(([name, data]) => {
    if (query && !name.toLowerCase().includes(query) && !(data.make || '').toLowerCase().includes(query) && !(data.model || '').toLowerCase().includes(query)) {
      return;
    }
    const make = data.make || 'Other';
    if (!makes[make]) makes[make] = [];
    makes[make].push({ name, ...data });
  });

  let html = '';
  const sortedMakes = Object.keys(makes).sort();
  sortedMakes.forEach(make => {
    html += `<div class="vehicle-make-group">`;
    html += `<div class="vehicle-make-header">${make}</div>`;
    makes[make].forEach(p => {
      const isCurrent = vehicleData?.platform_bundle?.name === p.name;
      html += `<div class="vehicle-item ${isCurrent ? 'current' : ''}" onclick="selectVehicle('${p.name.replace(/'/g, "\\'")}')">
        <div class="vehicle-item-name">${p.name}</div>
        <div class="vehicle-item-meta">${(p.year || []).join(', ')} ${p.package ? '— ' + p.package : ''}</div>
        ${isCurrent ? '<span class="current-badge">Current</span>' : ''}
      </div>`;
    });
    html += `</div>`;
  });

  if (!html) {
    html = '<p style="color:var(--text-dim);padding:1rem">No vehicles match your search</p>';
  }
  container.innerHTML = html;
}

const filterVehicles = debounce(() => renderVehicleList(), 200);

function clearVehicleSearch() {
  const inp = document.getElementById('vehicle-search');
  if (inp) inp.value = '';
  renderVehicleList();
  toggleSearchClear('vehicle');
}

function openVehicleSelector() {
  document.getElementById('vehicle-current').style.display = 'none';
  document.getElementById('vehicle-selector').style.display = 'block';
  clearVehicleSearch();
  if (!vehiclePlatforms) {
    api('/api/vehicle/platforms').then(p => { vehiclePlatforms = p; renderVehicleList(); });
  }
}

function closeVehicleSelector() {
  document.getElementById('vehicle-selector').style.display = 'none';
  document.getElementById('vehicle-current').style.display = 'block';
}

async function selectVehicle(platformName) {
  const vehicle = vehiclePlatforms[platformName];
  if (!vehicle) return;

  const isOffroad = vehicleData?.is_offroad;
  const offroadMsg = isOffroad
    ? 'This setting will take effect immediately.'
    : 'This setting will take effect once the device enters offroad state.';

  showModal('Confirm Vehicle Selection',
    `<p><b>${platformName}</b></p><p>${offroadMsg}</p>`,
    [
      { label: 'Cancel', cls: '' },
      { label: 'Confirm', action: `doSelectVehicle('${platformName.replace(/'/g, "\\'")}')`, cls: 'btn-primary' },
    ]
  );
}

async function doSelectVehicle(platformName) {
  try {
    await api('/api/vehicle/select', { method: 'POST', body: JSON.stringify({ platform: platformName }) });
    toast(`Selected ${platformName}`, 'success');
    closeVehicleSelector();
    loadVehicle();
  } catch (e) {
    toast(`Failed to select vehicle: ${e.message}`, 'error');
  }
}

async function removeVehicleSelection() {
  showModal('Remove Vehicle Selection', '<p>This will remove the manual vehicle selection and revert to auto-detection.</p>', [
    { label: 'Cancel', cls: '' },
    { label: 'Remove', action: 'doRemoveVehicleSelection()', cls: 'btn-danger' },
  ]);
}

async function doRemoveVehicleSelection() {
  try {
    await api('/api/vehicle/select', { method: 'DELETE' });
    toast('Vehicle selection removed', 'success');
    loadVehicle();
  } catch (e) {
    toast(`Failed to remove: ${e.message}`, 'error');
  }
}
