/* ---------- Utilities ---------- */
function debounce(fn, ms) {
  let t; return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}
function fmtSize(bytes) {
  if (bytes >= 1024 * 1024) return (bytes / 1024 / 1024).toFixed(1) + ' MB';
  if (bytes >= 1024) return (bytes / 1024).toFixed(1) + ' KB';
  return bytes + ' B';
}

/* ---------- Navigation ---------- */
let currentPage = 'dashboard';
let _webVersion = null;

function toggleNavMenu() {
  document.getElementById('nav-links').classList.toggle('open');
}

function navigateTo(page) {
  document.getElementById('nav-links')?.classList.remove('open');
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
  document.querySelector(`.nav-btn[data-page="${page}"]`)?.classList.add('active');
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.getElementById('page-' + page)?.classList.add('active');
  currentPage = page;
  localStorage.setItem('pitstop_last_page', page);
  loadPage(page);
}

document.querySelectorAll('.nav-btn[data-page]').forEach(btn => {
  btn.addEventListener('click', () => {
    const target = btn.dataset.page;
    if (currentPage === 'settings' && Object.keys(pendingChanges).length) {
      showModal('Unsaved Changes', '<p>You have unsaved settings changes. Discard them and leave?</p>', [
        { label: 'Stay', action: '', cls: '' },
        { label: 'Discard & Leave', action: `navigateTo('${target}')`, cls: 'btn-danger' },
      ]);
      return;
    }
    navigateTo(target);
  });
});

let _pageLoaded = {};

function loadPage(name, force) {
  if (name !== 'settings') { stopSettingsStatusPoll(); discardPendingChanges(); }
  if (name !== 'dashboard') stopDashboardPoll();
  if (name !== 'models') { stopModelsProgressPoll(); stopModelsStatusPoll(); }
  if (name !== 'cockpit') stopCockpitPoll();
  if (name !== 'vehicle') stopVehiclePoll();
  if (name !== 'maps') stopMapProgressPoll();
  if (name !== 'navigate') stopNavPoll();
  if (name === 'dashboard') loadDashboard();
  else if (name === 'backup') {
    _pageLoaded[name] = true;
    loadBackups();
  }
  else if (name === 'vehicle') {
    _pageLoaded[name] = true;
    loadVehicle();
  }
  else if (name === 'maps') {
    _pageLoaded[name] = true;
    loadMaps();
  }
  else if (name === 'navigate') {
    _pageLoaded[name] = true;
    loadNavigate();
  }
  else if (name === 'cockpit') {
    _pageLoaded[name] = true;
    loadCockpit();
  }
  else if (name === 'models') {
    // its polls stop when leaving the page, so reload to restart them
    _pageLoaded[name] = true;
    loadModels();
  }
  else if (name === 'settings' && _pageLoaded[name] && !force) {
    startSettingsStatusPoll();  // keep the page as it was, but track offroad again
  }
  else if (force || !_pageLoaded[name]) {
    _pageLoaded[name] = true;
    if (name === 'settings') loadSettings();
    else if (name === 'params') loadParams();
    else if (name === 'logs') loadLogs();
  }
}

function _checkWebVersion(v) {
  if (!v) return;
  if (_webVersion === null) { _webVersion = v; return; }
  if (_webVersion !== v) {
    const banner = document.getElementById('web-version-banner');
    if (banner) banner.style.display = 'block';
  }
}

function refreshNow() {
  const btn = document.getElementById('refresh-now-btn');
  btn.classList.add('spinning');
  setTimeout(() => btn.classList.remove('spinning'), 600);
  loadPage(currentPage, true);
}

function adjFont(delta) {
  let scale = parseFloat(localStorage.getItem('pitstop_font_scale')) || 1;
  scale = Math.round(Math.min(Math.max(scale + delta, 0.7), 1.6) * 100) / 100;
  localStorage.setItem('pitstop_font_scale', scale);
  document.documentElement.style.setProperty('--font-scale', scale);
}

/* ---------- API helper ---------- */
/* ---------- Connection to the comma ---------- */
// Every request reports here, polls included, so a lost connection shows even when nobody clicked anything.
const conn = { online: true, lastOk: Date.now(), reason: '', retryTimer: null, tickTimer: null, nextRetry: 0, attempts: 0 };
const CONN_RETRY_S = 5;

function _ago(ms) {
  const s = Math.round(ms / 1000);
  if (s < 60) return `${s} s ago`;
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  return `${Math.round(s / 3600)} h ago`;
}

function _connExplain(reason) {
  if (!navigator.onLine) {
    return ['This phone or computer has no network connection.',
            'Turn Wi-Fi back on, or join the same Wi-Fi as the comma.'];
  }
  if (reason === 'timeout') {
    return ['The comma is connected but too slow to answer.',
            'It may be starting up, building, updating or very busy, or the Wi-Fi signal is weak. Give it a minute.'];
  }
  return ["Can't reach the comma.",
          'It may be off or asleep (it powers down a while after the car is switched off), rebooting, ' +
          'or this device is on a different Wi-Fi than the comma.'];
}

function _renderConnBanner() {
  const el = document.getElementById('conn-banner');
  if (!el) return;
  if (conn.online) return;
  const [title, hint] = _connExplain(conn.reason);
  const wait = Math.max(0, Math.ceil((conn.nextRetry - Date.now()) / 1000));
  el.className = 'conn-banner offline';
  el.innerHTML = `
    <div class="conn-text">
      <strong>${escHtml(title)}</strong>
      <span>${escHtml(hint)}</span>
      <span class="conn-meta">Last answer ${escHtml(_ago(Date.now() - conn.lastOk))}. ` +
      `${wait > 0 ? `Trying again in ${wait} s` : 'Trying now'} (attempt ${conn.attempts}).</span>
    </div>
    <button class="btn btn-sm" onclick="connRetryNow()">Retry now</button>`;
}

function _connScheduleRetry() {
  clearTimeout(conn.retryTimer);
  conn.nextRetry = Date.now() + CONN_RETRY_S * 1000;
  conn.retryTimer = setTimeout(connRetryNow, CONN_RETRY_S * 1000);
}

async function connRetryNow() {
  clearTimeout(conn.retryTimer);
  conn.attempts += 1;
  conn.nextRetry = 0;
  _renderConnBanner();
  try {
    const controller = new AbortController();
    const t = setTimeout(() => controller.abort(), 5000);
    const res = await fetch('/api/status', { signal: controller.signal, cache: 'no-store' });
    clearTimeout(t);
    if (res) { connOk(); return; }  // any answer, even an error, means the comma is reachable
  } catch (e) {
    conn.reason = e.name === 'AbortError' ? 'timeout' : 'unreachable';
  }
  if (!conn.online) { _connScheduleRetry(); _renderConnBanner(); }
}

function connLost(reason) {
  conn.reason = reason;
  if (conn.online) {
    conn.online = false;
    conn.attempts = 0;
    clearInterval(conn.tickTimer);
    conn.tickTimer = setInterval(_renderConnBanner, 1000);
    _connScheduleRetry();
  }
  _renderConnBanner();
}

function connOk() {
  conn.lastOk = Date.now();
  if (conn.online) return;
  conn.online = true;
  clearTimeout(conn.retryTimer);
  clearInterval(conn.tickTimer);
  const el = document.getElementById('conn-banner');
  if (el) {
    el.className = 'conn-banner restored';
    el.innerHTML = '<div class="conn-text"><strong>Connected to the comma again.</strong></div>';
    setTimeout(() => { if (conn.online) el.className = 'conn-banner hidden'; }, 3000);
  }
  loadPage(currentPage, true);
}

window.addEventListener('offline', () => connLost('unreachable'));
window.addEventListener('online', () => { if (!conn.online) connRetryNow(); });

// Turns a failed answer from the comma into a sentence that says what happened and what to do.
function _friendlyError(status, path, body) {
  let detail = (body || '').trim();
  try { const j = JSON.parse(detail); detail = j.error || j.message || detail; } catch {}
  detail = detail.replace(/^\d{3}:\s*/, '');
  if (/^<!DOCTYPE|^<html/i.test(detail) || /Internal Server Error|Server got itself in trouble/i.test(detail)) detail = '';
  const what = path.replace(/^\/api\//, '').split('?')[0];
  if (status === 404) {
    return `The comma doesn't know "${what}". It may be running older code than this page: reload the page, or update the comma.`;
  }
  if (status === 502 || status === 503 || status === 504) {
    return 'PitStop on the comma is restarting or overloaded. Try again in a few seconds.';
  }
  if (status >= 500) {
    return `PitStop hit an error on the comma while loading "${what}"${detail ? `: ${detail}` : ''}. The details are on the Log page.`;
  }
  if (status === 409) return detail || 'Not possible right now (the car may be on). Try again when the car is parked.';
  if (status === 401 || status === 403) return detail || 'The comma refused this request.';
  return detail || `The comma answered "${status}" for "${what}".`;
}

async function api(path, opts = {}) {
  const silent = opts.silent;
  const onroadConfirmed = opts._onroadConfirmed;
  const fetchOpts = { ...opts };
  delete fetchOpts.silent;
  delete fetchOpts._onroadConfirmed;
  const isFormData = fetchOpts.body instanceof FormData;
  let res;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  try {
    fetchOpts.signal = controller.signal;
    res = await fetch(path, {
      headers: { 'Accept': 'application/json', ...(fetchOpts.body && !isFormData ? { 'Content-Type': 'application/json' } : {}) },
      ...fetchOpts,
    });
  } catch (e) {
    // no answer at all: the banner explains it, a toast per request would only repeat it
    connLost(e.name === 'AbortError' ? 'timeout' : 'unreachable');
    const err = new Error(e.name === 'AbortError' ? 'The comma took too long to answer' : "Can't reach the comma");
    err.network = true;
    throw err;
  } finally {
    clearTimeout(timeout);
  }
  connOk();
  if (res.status === 428) {
    // the car is on: show the server's warning, and only go on if the driver confirms
    const body = await res.json().catch(() => ({}));
    if (body.onroad_warning && !onroadConfirmed) {
      if (!(await confirmOnroad(body.onroad_warning))) {
        const err = new Error('Cancelled');
        err.cancelled = true;
        throw err;
      }
      const headers = { ...(fetchOpts.headers || {}), 'X-PitStop-Onroad-Confirmed': '1' };
      return api(path, { ...opts, headers, _onroadConfirmed: true });
    }
  }
  if (!res.ok) {
    const text = await res.text().catch(() => '');
    const err = new Error(_friendlyError(res.status, path, text));
    err.status = res.status;
    if (!silent) toast(err.message, 'error');
    throw err;
  }
  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) return await res.json();
  return await res.text();
}

/* ---------- Toast ---------- */
function toast(msg, type = 'info') {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = 'toast ' + type;
  el.classList.remove('hidden');
  el.onclick = () => el.classList.add('hidden');
  el.title = 'Tap to dismiss';
  clearTimeout(el._timer);
  // errors stay long enough to read
  el._timer = setTimeout(() => el.classList.add('hidden'), type === 'error' ? 9000 : 3000);
}

/* ---------- Modal ---------- */
function showModal(title, body, buttons) {
  const html = `
    <div class="modal-overlay" onclick="if(event.target===this)closeModal()">
      <div class="modal-content">
        <h3>${title}</h3>
        ${body}
        <div class="modal-actions">${(buttons||[]).map(b => `<button class="btn ${b.cls||''} btn-sm" onclick="${b.action ? b.action.replace(/"/g,'&quot;') + ';' : ''}closeModal()">${b.label}</button>`).join('')}</div>
      </div>
    </div>`;
  document.getElementById('modal-container').innerHTML = html;
}

// warning before an action that can disturb a drive; resolves true when the driver goes ahead
function confirmOnroad(warning) {
  return new Promise(resolve => {
    window._onroadAnswer = ok => { window._onroadAnswer = null; resolve(ok); };
    showModal('The car is on',
      `<p class="onroad-warning">${escHtml(warning)}</p><p class="text-muted">Do it anyway?</p>`,
      [{ label: 'Cancel', action: 'window._onroadAnswer && window._onroadAnswer(false)' },
       { label: 'Do it anyway', action: 'window._onroadAnswer && window._onroadAnswer(true)', cls: 'btn-danger' }]);
    // a tap outside the dialog counts as Cancel
    document.querySelector('#modal-container .modal-overlay').addEventListener('click', e => {
      if (e.target === e.currentTarget && window._onroadAnswer) window._onroadAnswer(false);
    });
  });
}

function closeModal() {
  document.getElementById('modal-container').innerHTML = '';
}

/* ---------- Formatting ---------- */
function escHtml(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function fmtBool(v) { return v ? 'Yes' : 'No'; }
function fmtVal(v) {
  if (v === null || v === undefined) return '—';
  if (typeof v === 'boolean') return fmtBool(v);
  return String(v);
}
function fmtRunner(r) {
  const m = {0: 'SNPE', 1: 'Tinygrad', 2: 'Stock'};
  return m[r] || r;
}
function fmtDownloadStatus(s) {
  const m = {0: 'Not Downloading', 1: 'Downloading', 2: 'Downloaded', 3: 'Cached', 4: 'Failed'};
  return m[s] || s;
}
function fmtUpdateStatus(u) {
  const map = {
    checking:        { cls: 'badge-update-progress', label: 'CHECKING' },
    downloading:     { cls: 'badge-update-progress', label: 'DOWNLOADING' },
    finalizing:      { cls: 'badge-update-progress', label: 'FINALIZING' },
    ready:           { cls: 'badge-update-ready',    label: 'READY TO INSTALL' },
    failed:          { cls: 'badge-update-failed',   label: 'FAILED' },
    fetch_available: { cls: 'badge-update-progress', label: 'FETCHING' },
    up_to_date:      { cls: 'badge-update-current',  label: 'UP TO DATE' },
  };
  const s = map[u?.state] || map.up_to_date;
  const busy = ['checking', 'downloading', 'finalizing'].includes(u?.state);
  let detail = '';
  if (u?.state === 'ready' || u?.state === 'fetch_available') detail = u.description;
  else if (u?.state === 'failed') detail = u.last_exception || `${u.failed_count} failed attempt(s)`;
  else if (u?.state === 'up_to_date' && u?.last_update_time) {
    const ago = Math.max(0, Math.round((Date.now() - new Date(u.last_update_time).getTime()) / 1000));
    detail = isFinite(ago) ? `checked ${fmtDuration(ago)} ago` : '';
  }
  const checkBtn = `<button class="btn btn-sm" style="margin-left:0.4rem" onclick="checkForUpdate(this)" ${busy ? 'disabled' : ''}>Check</button>`;
  return `<span class="badge-ign ${s.cls}">${s.label}</span>` +
    (detail ? ` <span style="font-size:0.7rem;color:var(--text-dim)">${escHtml(detail)}</span>` : '') +
    checkBtn;
}

function checkForUpdate(btn) {
  if (btn) btn.disabled = true;
  api('/api/update/check', { method: 'POST' })
    .then(() => toast('Checking for updates…', 'info'))
    .catch(() => { toast('Check failed, updated may not be running', 'error'); if (btn) btn.disabled = false; })
    .finally(() => setTimeout(loadDashboard, 3000));
}
