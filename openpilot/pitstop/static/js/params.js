/* ============ PARAMS ============ */
let allParams = [];
let paramsMetadata = {};

async function loadParams() {
  const container = document.getElementById('params-list');
  try {
    const meta = await api('/api/params');
    paramsMetadata = meta;
    allParams = Object.keys(meta).sort();
    renderParams();
  } catch (e) {
    container.innerHTML = '<p>Could not load params.</p>';
  }
}

function renderParams() {
  const query = (document.getElementById('param-search').value || '').toLowerCase();
  const filtered = allParams.filter(k => k.toLowerCase().includes(query));
  document.getElementById('param-count').textContent = `${filtered.length} / ${allParams.length}`;
  const container = document.getElementById('params-list');
  if (!filtered.length) {
    container.innerHTML = '<p style="color:var(--text-dim)">No matching params.</p>';
    return;
  }
  let html = '';
  for (const key of filtered.slice(0, 500)) {
    html += `
      <div class="param-row">
        <span class="key">${key}</span>
        <span class="val" id="pv-${key}">—</span>
        <button class="edit-btn" onclick="showParamEditor('${key}')">edit</button>
      </div>`;
  }
  container.innerHTML = html;
  for (const key of filtered.slice(0, 500)) {
    api(`/api/params/${key}`, { silent: true }).then(p => {
      const el = document.getElementById(`pv-${key}`);
      if (el) el.textContent = fmtVal(p.value);
    }).catch(() => {});
  }
}

const filterParams = debounce(() => renderParams(), 200);

async function showParamEditor(key) {
  try {
    const p = await api(`/api/params/${key}`);
    showModal(`Edit: ${key}`,
      `<div class="param-editor-body">
        <div class="param-editor-key">${key}</div>
        <textarea id="param-edit-input" class="param-edit-input" rows="4">${p.value || ''}</textarea>
      </div>`,
      [
        { label: 'Cancel', cls: '' },
        { label: 'Save', action: `saveParamFromModal('${key}')`, cls: 'btn-primary' },
      ]
    );
  } catch (e) {}
}

async function saveParamFromModal(key) {
  const inp = document.getElementById('param-edit-input');
  if (!inp) return;
  try {
    await api(`/api/params/${key}`, { method: 'POST', body: JSON.stringify({ value: inp.value }) });
    toast(`Updated ${key}`, 'success');
    renderParams();
  } catch (e) { toast(`Failed to update ${key}`, 'error'); }
}
