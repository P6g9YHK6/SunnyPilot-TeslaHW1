/* ============ BACKUP ============ */
// names can come from uploaded files: handlers take an index into this list, never the name in markup
let backupList = [];
const backupName = i => (backupList[i] || {}).name;

async function loadBackups() {
  const container = document.getElementById('backup-list');
  try {
    const backups = await api('/api/backup');
    backupList = backups;
    if (!backups.length) {
      container.innerHTML = '<p style="color:var(--text-dim)">No backups found.</p>';
      return;
    }
    let html = '';
    backups.forEach((b, i) => {
      const date = new Date(b.mtime * 1000).toLocaleString();
      const size = fmtSize(b.size);
      const label = b.label || '';
      html += `
        <div class="backup-item${label ? ' has-label' : ''}">
          <div class="info">
            <div class="name">${label ? `${escHtml(label)} <span class="backup-fname">${escHtml(b.name)}</span>` : escHtml(b.name)}</div>
            <div class="meta">${date} &middot; ${size}</div>
          </div>
          <div class="backup-actions-row">
            <button class="btn btn-sm" onclick="setBackupLabel(${i})">Label</button>
            <button class="btn btn-download btn-sm" onclick="downloadBackup(${i})">Download</button>
            <button class="btn btn-primary btn-sm" onclick="restoreBackup(${i})">Restore</button>
            <button class="btn btn-danger btn-sm" onclick="deleteBackup(${i})">Delete</button>
          </div>
        </div>`;
    });
    container.innerHTML = html;
  } catch (e) {
    container.innerHTML = '<p style="color:var(--text-dim)">Could not load backups.</p>';
  }
}

function uploadBackup() {
  document.getElementById('backup-file-input').click();
}

async function onBackupFileSelected(event) {
  const file = event.target.files?.[0];
  if (!file) return;
  const formData = new FormData();
  formData.append('file', file, file.name);
  try {
    const res = await api('/api/backup/upload', { method: 'POST', body: formData });
    toast('Backup uploaded: ' + res.name, 'success');
    loadBackups();
  } catch (e) {
    toast('Upload failed: ' + (e.message || e), 'error');
  }
  event.target.value = '';
}

async function createBackup() {
  try {
    const res = await api('/api/backup/create', { method: 'POST' });
    toast('Backup created: ' + res.name, 'success');
    loadBackups();
  } catch (e) { toast('Backup failed: ' + (e.message || e), 'error'); }
}

async function setBackupLabel(i) {
  const name = backupName(i);
  showModal('Label Backup', `
    <p>Set a label for <b>${escHtml(name)}</b></p>
    <input type="text" id="backup-label-input" class="param-edit-input" placeholder="My backup label" style="margin-top:0.5rem">
  `, [
    { label: 'Cancel', cls: '' },
    { label: 'Save', action: `doSetBackupLabel(${i})`, cls: 'btn-primary' },
  ]);
  setTimeout(() => document.getElementById('backup-label-input')?.focus(), 100);
}

async function doSetBackupLabel(i) {
  const name = backupName(i);
  const input = document.getElementById('backup-label-input');
  const label = input ? input.value.trim() : '';
  try {
    await api(`/api/backup/${encodeURIComponent(name)}/label`, {
      method: 'POST',
      body: JSON.stringify({ label }),
    });
    toast(label ? 'Label saved' : 'Label removed', 'success');
    loadBackups();
  } catch (e) { toast('Failed to save label', 'error'); }
}

async function downloadBackup(i) {
  const name = backupName(i);
  const a = document.createElement('a');
  a.href = `/api/backup/download/${encodeURIComponent(name)}`;
  a.download = name;
  a.style.display = 'none';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
}

async function restoreBackup(i) {
  showModal('Restore Backup', `<p>Restore "<b>${escHtml(backupName(i))}</b>"?<br>This will overwrite current settings.</p>`, [
    { label: 'Cancel', cls: '' },
    { label: 'Restore', action: `doRestoreBackup(${i})`, cls: 'btn-primary' },
  ]);
}

async function doRestoreBackup(i) {
  const name = backupName(i);
  try {
    const res = await api('/api/backup/restore', { method: 'POST', body: JSON.stringify({ name }) });
    toast(`Restored ${res.restored} params`, 'success');
    loadBackups();
  } catch (e) { if (!e.cancelled) toast('Restore failed', 'error'); }
}

async function deleteBackup(i) {
  showModal('Delete Backup', `<p>Delete "<b>${escHtml(backupName(i))}</b>"? This cannot be undone.</p>`, [
    { label: 'Cancel', cls: '' },
    { label: 'Delete', action: `doDeleteBackup(${i})`, cls: 'btn-danger' },
  ]);
}

async function doDeleteBackup(i) {
  const name = backupName(i);
  try {
    await api(`/api/backup/${encodeURIComponent(name)}`, { method: 'DELETE' });
    toast(`Deleted ${name}`, 'success');
    loadBackups();
  } catch (e) { toast('Delete failed', 'error'); }
}
