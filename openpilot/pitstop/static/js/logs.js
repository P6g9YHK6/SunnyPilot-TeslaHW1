/* ============ LOGS ============ */
let logsData  = [];
let logSource = 'swaglog';
let logLevel  = 0;
let logProc   = '';

async function loadLogs() {
  const searchEl = document.getElementById('log-search');
  const search = searchEl ? searchEl.value.trim() : '';
  const params = new URLSearchParams({ source: logSource, level: logLevel, limit: 500 });
  if (search) params.set('search', search);
  if (logProc && (logSource === 'swaglog' || logSource === 'journal')) params.set('process', logProc);
  const container = document.getElementById('logs-list');
  if (!container) return;
  container.innerHTML = '<p style="color:var(--text-muted)">Loading…</p>';
  try {
    logsData = await api('/api/logs?' + params.toString(), { silent: true });
    renderLogs(logsData);
  } catch (e) {
    container.innerHTML = `<p style="color:var(--red)">Failed to load logs: ${escHtml(e.message || String(e))}</p>`;
  }
}

function renderLogs(entries) {
  const container = document.getElementById('logs-list');
  if (!container) return;
  document.getElementById('log-count').textContent = `${entries.length} entries`;
  if (!entries.length) {
    container.innerHTML = '<p style="color:var(--text-muted)">No entries found.</p>';
    updateProcSelect([]);
    return;
  }
  updateProcSelect(entries);
  container.innerHTML = entries.map(e => {
    const dt = e.ts ? new Date(e.ts * 1000).toLocaleTimeString() : '—';
    const lvl = (e.level || 'INFO').toUpperCase();
    const lvlCls = { DEBUG:'debug', INFO:'info', WARNING:'warn', ERROR:'error', CRITICAL:'crit' }[lvl] || 'info';
    const proc = escHtml(e.process || '');
    if (e.source === 'crash') {
      const msgShort = escHtml((e.msg || '').split('\n').slice(0, 3).join(' ↵ ').slice(0, 200));
      return `<div class="log-row log-crash" onclick="this.classList.toggle('expanded')">
        <div class="log-row-head">
          <span class="log-ts">${dt}</span>
          <span class="log-badge log-badge-crit">CRASH</span>
          <span class="log-proc">${escHtml(e.filename || '')}</span>
          <span class="log-msg">${msgShort}</span>
        </div>
        <pre class="log-crash-body">${escHtml(e.msg || '')}</pre>
      </div>`;
    }
    const msgShort = escHtml((e.msg || '').slice(0, 300));
    return `<div class="log-row">
      <span class="log-ts">${dt}</span>
      <span class="log-badge log-badge-${lvlCls}">${lvl}</span>
      <span class="log-proc">${proc}</span>
      <span class="log-msg">${msgShort}</span>
    </div>`;
  }).join('');
}

function updateProcSelect(entries) {
  const sel = document.getElementById('log-proc-select');
  if (!sel) return;
  const cur = sel.value;
  const procs = [...new Set(entries.map(e => e.process).filter(Boolean))].sort();
  sel.innerHTML = '<option value="">All services</option>' +
    procs.map(p => `<option value="${escHtml(p)}"${p === cur ? ' selected' : ''}>${escHtml(p)}</option>`).join('');
}

function onLogProcChange() {
  logProc = (document.getElementById('log-proc-select')?.value || '').trim();
  loadLogs();
}

const onLogSearch = debounce(() => loadLogs(), 350);

/* Source / level button wiring */
(function initLogToolbar() {
  const srcWrap = document.getElementById('log-sources');
  const lvlWrap = document.getElementById('log-levels');
  if (srcWrap) {
    srcWrap.addEventListener('click', e => {
      const btn = e.target.closest('.log-src-btn');
      if (!btn) return;
      srcWrap.querySelectorAll('.log-src-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      logSource = btn.dataset.src;
      const showLevel = logSource === 'swaglog' || logSource === 'pitstop';
      const showProc  = logSource === 'swaglog' || logSource === 'journal';
      if (lvlWrap) lvlWrap.style.display = showLevel ? '' : 'none';
      const procWrap = document.getElementById('log-proc-wrap');
      if (procWrap) procWrap.style.display = showProc ? '' : 'none';
      logProc = '';
      const sel = document.getElementById('log-proc-select');
      if (sel) sel.value = '';
      loadLogs();
    });
  }
  if (lvlWrap) {
    lvlWrap.addEventListener('click', e => {
      const btn = e.target.closest('.log-lvl-btn');
      if (!btn) return;
      lvlWrap.querySelectorAll('.log-lvl-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      logLevel = parseInt(btn.dataset.level, 10) || 0;
      loadLogs();
    });
  }
})();
