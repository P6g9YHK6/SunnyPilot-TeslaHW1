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
  container.innerHTML = skeleton(8);
  try {
    logsData = await api('/api/logs?' + params.toString(), { silent: true });
    renderLogs(logsData);
  } catch (e) {
    container.innerHTML = emptyError(`Could not load this log: ${e.message || e}`, 'loadLogs()');
  }
}

const LOG_TONE = { DEBUG: ['idle', 'Debug'], INFO: ['info', 'Info'], WARNING: ['warn', 'Warning'], ERROR: ['bad', 'Error'], CRITICAL: ['bad', 'Critical'] };

// every row opens to the whole message; the closed row shows its first line
function renderLogs(entries) {
  const container = document.getElementById('logs-list');
  if (!container) return;
  document.getElementById('log-count').textContent = `${entries.length} line${entries.length === 1 ? '' : 's'}`;
  updateProcSelect(entries);
  if (!entries.length) { container.innerHTML = emptyNone('Nothing in this log for these filters.'); return; }
  container.innerHTML = entries.map(e => {
    const when = e.ts ? new Date(e.ts * 1000).toLocaleTimeString() : NA;
    const crash = e.source === 'crash';
    const [tone, word] = crash ? ['bad', 'Crash'] : (LOG_TONE[(e.level || 'INFO').toUpperCase()] || LOG_TONE.INFO);
    const who = crash ? e.filename : e.process;
    const msg = e.msg || '';
    const first = msg.split('\n')[0];
    return `<details class="log-row${crash ? ' log-crash' : ''}"><summary>
        <span class="log-ts">${when}</span>${pill(tone, word)}
        <span class="log-proc">${escHtml(who || '')}</span>
        <span class="log-msg">${escHtml(first)}</span>
      </summary><pre class="log-full">${escHtml(msg)}</pre></details>`;
  }).join('');
}

function updateProcSelect(entries) {
  const sel = document.getElementById('log-proc-select');
  if (!sel) return;
  const cur = sel.value;
  const procs = [...new Set(entries.map(e => e.process).filter(Boolean))].sort();
  sel.innerHTML = '<option value="">All processes</option>' +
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
