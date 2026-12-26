/* ============ BACKUP ============ */
// names can come from uploaded files: handlers take an index into this list, never the name in markup
let backupList = [];
const backupName = i => (backupList[i] || {}).name;

async function loadBackups() {
  const container = document.getElementById('backup-list');
  if (!backupList.length) container.innerHTML = skeleton(3);
  try {
    backupList = await api('/api/backup', { silent: true });
    if (!backupList.length) {
      container.innerHTML = emptyNone('No backup yet. Create backup saves every setting to a file on the comma.');
      return;
    }
    container.innerHTML = '<div class="c bk-list">' + backupList.map((b, i) => `
        <div class="bk-row">
          <div class="bk-info">
            <div class="bk-name">${b.label ? escHtml(b.label) : `<code>${escHtml(b.name)}</code>`}</div>
            <div class="bk-meta">${b.label ? `<code>${escHtml(b.name)}</code> · ` : ''}${new Date(b.mtime * 1000).toLocaleString()} · ${fmtSize(b.size)}</div>
          </div>
          <div class="bk-actions">
            <button class="btn btn-sm" onclick="downloadBackup(${i})">Download</button>
            <button class="btn btn-sm" onclick="restoreBackup(${i})">Restore</button>
            ${menu('More', [[b.label ? 'Change label' : 'Add a label', `setBackupLabel(${i})`], ['Delete', `deleteBackup(${i})`, 'bad']], { right: true, small: true, aria: 'More actions' })}
          </div>
        </div>`).join('') + '</div>';
  } catch (e) {
    container.innerHTML = emptyError('Could not load the backups.', 'loadBackups()');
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
    toast('Upload did not work: ' + (e.message || e), 'error');
  }
  event.target.value = '';
}

async function createBackup() {
  try {
    const res = await api('/api/backup/create', { method: 'POST' });
    toast('Backup created: ' + res.name, 'success');
    loadBackups();
  } catch (e) { toast('Backup not created: ' + (e.message || e), 'error'); }
}

async function setBackupLabel(i) {
  const name = backupName(i);
  showModal('Backup label', `
    <p>A name to recognize <code>${escHtml(name)}</code> by. Leave empty to remove it.</p>
    <input type="text" id="backup-label-input" class="param-edit-input" placeholder="Before the winter tyres" value="${escHtml((backupList[i] || {}).label || '')}" style="margin-top:0.5rem">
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
  } catch (e) { toast('Label not saved', 'error'); }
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
  showModal('Restore this backup?', `<p><b>${escHtml(backupName(i))}</b> replaces the settings on the comma now.</p>`, [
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
  } catch (e) { if (!e.cancelled) toast('Restore did not work', 'error'); }
}

async function deleteBackup(i) {
  showModal('Delete this backup?', `<p><b>${escHtml(backupName(i))}</b> is removed from the comma. This cannot be undone.</p>`, [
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
  } catch (e) { toast('Backup not deleted', 'error'); }
}
