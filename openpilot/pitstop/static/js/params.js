/* ============ PARAMS: every param on the device, read and edited one at a time ============
   Values are fetched only for rows on screen, a few at a time, never all at once. */
let allParams = [];
const paramValues = {};          // key -> value text, kept while the page is open
let paramObserver = null;
const paramQueue = [];
let paramActive = 0;
const PARAM_PARALLEL = 4;

async function loadParams() {
  const container = document.getElementById('params-list');
  container.innerHTML = skeleton(6);
  try {
    allParams = Object.keys(await api('/api/params', { silent: true })).sort();
    renderParams();
  } catch (e) {
    container.innerHTML = emptyError('Could not load the list of params.', 'loadParams()');
  }
}

function renderParams() {
  const query = (document.getElementById('param-search').value || '').toLowerCase();
  const filtered = allParams.filter(k => k.toLowerCase().includes(query));
  document.getElementById('param-count').textContent = query ? `${filtered.length} of ${allParams.length}` : `${allParams.length} params`;
  const container = document.getElementById('params-list');
  paramObserver?.disconnect();
  paramQueue.length = 0;
  if (!filtered.length) { container.innerHTML = emptyNone('No param matches the search.'); return; }
  container.innerHTML = `<div class="tbl-wrap"><table class="tbl tbl-click"><thead><tr><th>Name</th><th>Value</th></tr></thead><tbody>${
    filtered.map(k => `<tr data-key="${escHtml(k)}" tabindex="0"><td><code>${escHtml(k)}</code></td><td class="pv">${k in paramValues ? escHtml(paramValues[k]) : '<span class="muted">…</span>'}</td></tr>`).join('')
  }</tbody></table></div>`;
  const rows = container.querySelectorAll('tr[data-key]');
  rows.forEach(r => {
    r.addEventListener('click', () => showParamEditor(r.dataset.key));
    r.addEventListener('keydown', e => { if (e.key === 'Enter') showParamEditor(r.dataset.key); });
  });
  if (!('IntersectionObserver' in window)) return;
  paramObserver = new IntersectionObserver(entries => entries.forEach(e => {
    if (!e.isIntersecting) return;
    paramObserver.unobserve(e.target);
    if (!(e.target.dataset.key in paramValues)) { paramQueue.push(e.target); paramPump(); }
  }), { rootMargin: '200px 0px' });
  rows.forEach(r => { if (!(r.dataset.key in paramValues)) paramObserver.observe(r); });
}

function paramPump() {
  while (paramActive < PARAM_PARALLEL && paramQueue.length) {
    const row = paramQueue.shift();
    if (!row.isConnected) continue;
    const key = row.dataset.key;
    paramActive++;
    api(`/api/params/${encodeURIComponent(key)}`, { silent: true })
      .then(p => { paramValues[key] = fmtVal(p.value); })
      .catch(() => { paramValues[key] = 'could not be read'; })
      .finally(() => {
        paramActive--;
        const cell = row.isConnected && row.querySelector('.pv');
        if (cell) cell.textContent = paramValues[key];
        paramPump();
      });
  }
}

const filterParams = debounce(() => renderParams(), 200);

async function showParamEditor(key) {
  try {
    const p = await api(`/api/params/${encodeURIComponent(key)}`);
    window._paramKey = key;
    showModal(escHtml(key),
      `<div class="param-editor-body">
        <p class="muted">Written as typed. Most params are read when openpilot starts.</p>
        <textarea id="param-edit-input" class="param-edit-input" rows="4">${escHtml(p.value ?? '')}</textarea>
      </div>`,
      [
        { label: 'Cancel', cls: '' },
        { label: 'Save', action: 'saveParamFromModal(window._paramKey)', cls: 'btn-primary' },
      ]
    );
  } catch (e) {}
}

async function saveParamFromModal(key) {
  const inp = document.getElementById('param-edit-input');
  if (!inp) return;
  try {
    await api(`/api/params/${encodeURIComponent(key)}`, { method: 'POST', body: JSON.stringify({ value: inp.value }) });
    toast(`${key} saved`, 'success');
    delete paramValues[key];
    renderParams();
  } catch (e) { toast(`${key} could not be saved`, 'error'); }
}
