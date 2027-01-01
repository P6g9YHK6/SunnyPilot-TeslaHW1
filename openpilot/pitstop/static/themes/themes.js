/* ============ THEMES ============
 * The theme manager at /themes: installed themes (included and the user's), upload, delete, the page at /,
 * media conversion, and a look inside one theme: its states, media, triggers and unmapped clips. */
const TH = { list: [], default: null, ffmpeg: false, open: null };

async function thLoad() {
  try {
    const d = await api('/api/themes');
    TH.list = d.themes || [];
    TH.default = d.default;
    TH.ffmpeg = !!d.ffmpeg;
    document.getElementById('th-folder').textContent = d.folder || '/data/pitstop/themes';
    thRender();
    if (TH.open) thShow(TH.open);
  } catch (e) {
    document.getElementById('th-list').innerHTML = emptyError(e.message || 'Themes could not load', 'thLoad()');
  }
}

function thRender() {
  const box = document.getElementById('th-list');
  if (!TH.list.length) { box.innerHTML = emptyNone('No themes yet'); return; }
  box.innerHTML = TH.list.map(t => {
    const tone = !t.ok ? 'bad' : t.active ? 'ok' : 'warn';
    const word = !t.ok ? 'Errors' : t.active ? 'Ready' : 'Not served';
    const msgs = [...t.errors.map(m => `<li class="err">${escHtml(m)}</li>`), ...t.warnings.map(m => `<li class="warn">${escHtml(m)}</li>`)].join('');
    const isDefault = TH.default === t.id;
    const actions = [
      t.ok && t.active ? `<a class="btn btn-sm btn-primary" href="/${encodeURIComponent(t.mount)}/">Open</a>` : '',
      t.ok && t.kind === 'client' ? `<button type="button" class="btn btn-sm" onclick="thShow('${escHtml(t.id)}')">Look inside</button>` : '',
      t.ok && t.kind === 'client' ? `<button type="button" class="btn btn-sm" onclick="thDefault('${escHtml(t.id)}', ${!isDefault})">${isDefault ? 'Stop opening at /' : 'Open at /'}</button>` : '',
      !t.builtin && TH.ffmpeg && t.kind === 'client' ? `<button type="button" class="btn btn-sm" onclick="thConvert('${escHtml(t.id)}')">Convert media</button>` : '',
      !t.builtin ? `<button type="button" class="btn btn-sm btn-danger" onclick="thDelete('${escHtml(t.id)}')">Delete</button>` : '',
    ].join('');
    return card({
      title: t.name,
      pill: pill(tone, word) + (t.builtin ? pill('info', 'Included') : '') + (isDefault ? pill('info', 'Opens at /') : ''),
      sub: `${escHtml(t.description || '')}`,
      body: `<div class="kv-list">${kvText('Address', `/${t.mount}`)}${kvText('Kind', t.kind === 'server' ? 'Server pages, no script' : 'Live page')}
             ${kvText('Folder', t.id)}${kvText('Files', String(t.files))}</div>
             ${msgs ? `<ul class="th-msgs">${msgs}</ul>` : ''}<div class="th-actions">${actions}</div>`,
    });
  }).join('');
}

async function thShow(id) {
  TH.open = id;
  const box = document.getElementById('th-detail');
  box.innerHTML = cardLoading('Inside the theme');
  let d;
  try { d = await api(`/api/themes/${encodeURIComponent(id)}`); } catch (e) { box.innerHTML = cardFailed('Inside the theme', null, e.message); return; }
  const m = d.manifest || {};
  const states = Object.entries(m.states || {}).map(([sid, s]) =>
    `<tr><td><code>${escHtml(sid)}</code></td><td><code>${escHtml(s.when || '')}</code></td><td class="n">${escHtml(String(s.priority || 0))}</td></tr>`).join('');
  const media = Object.entries(d.media || {}).map(([sid, spec]) => {
    const src = (spec.srcs || [])[0];
    if (!src) return `<figure><div class="empty">none</div><figcaption>${escHtml(sid)}</figcaption></figure>`;
    const el = /\.(webm|mp4|m4v|ogv|mov)$/i.test(src) ? `<video src="${escHtml(src)}" muted loop autoplay playsinline></video>` : `<img src="${escHtml(src)}" alt="">`;
    return `<figure>${el}<figcaption>${escHtml(sid)} (${spec.srcs.length})</figcaption></figure>`;
  }).join('');
  const ids = [...new Set([...PSEvents.IDS, ...Object.keys(d.triggers || {})])];
  const triggers = ids.map(tid => {
    const tr = (d.triggers || {})[tid] || {};
    const n = (tr.clips || []).length;
    const known = PSEvents.IDS.includes(tid);
    return `<tr><td><code>${escHtml(tid)}</code>${known ? '' : ' <span class="pill pill-warn">theme event</span>'}</td>
      <td class="n">${n}</td><td class="n">${tr.cooldown_s ?? ''}</td><td class="n">${tr.priority ?? PSEvents.PRIORITY[tid] ?? ''}</td>
      <td><a class="btn btn-sm" href="/${encodeURIComponent(d.mount)}/?test=${encodeURIComponent(tid)}">Test</a></td></tr>`;
  }).join('');
  const counts = d.counts || {};
  const unmapped = (d.unmapped || []).slice(0, 200).map(u => `<li><code>${escHtml(u.replace(`/${d.mount}/`, ''))}</code></li>`).join('');
  box.innerHTML = card({
    title: `Inside ${d.name}`,
    sub: `${counts.audio || 0} voice clips, ${counts.mapped || 0} mapped to events. <a href="/${encodeURIComponent(d.mount)}/?simulate=1">Open with a simulated drive</a>`,
    body: `<h4>States</h4>${states ? `<table class="th-table"><tr><th>State</th><th>When</th><th>Priority</th></tr>${states}</table>` : emptyNone('No states: the theme shows idle')}
      <h4>Media</h4><div class="th-media">${media || emptyNone('No media: the engine shows a plain ring')}</div>
      <h4>Events</h4><table class="th-table"><tr><th>Event</th><th>Clips</th><th>Cooldown s</th><th>Priority</th><th></th></tr>${triggers}</table>
      <details class="c-more"${unmapped ? '' : ' hidden'}><summary>Clips not mapped to an event (${(d.unmapped || []).length})</summary>
        <div class="c-more-body"><ul>${unmapped}</ul></div></details>`,
  });
}

async function thReload() {
  try { await api('/api/themes/reload', { method: 'POST' }); toast('Themes reloaded', 'ok'); } catch (e) { toast(e.message, 'error'); }
  thLoad();
}

async function thDefault(id, on) {
  try {
    await api(`/api/themes/${encodeURIComponent(id)}/default`, { method: 'POST', body: JSON.stringify({ on }), headers: { 'Content-Type': 'application/json' } });
    toast(on ? 'This theme now opens at /' : 'PitStop opens at / again', 'ok');
  } catch (e) { toast(e.message, 'error'); }
  thLoad();
}

function thDelete(id) {
  showModal('Delete the theme?', `<p>The folder <code>${escHtml(id)}</code> and all its files are removed from the comma.</p>`,
    [{ label: 'Cancel' }, { label: 'Delete', cls: 'btn-danger', action: `thDeleteNow('${escHtml(id)}')` }]);
}

async function thDeleteNow(id) {
  try { await api(`/api/themes/${encodeURIComponent(id)}`, { method: 'DELETE' }); toast('Theme deleted', 'ok'); } catch (e) { toast(e.message, 'error'); }
  if (TH.open === id) { TH.open = null; document.getElementById('th-detail').innerHTML = ''; }
  thLoad();
}

async function thConvert(id) {
  toast('Converting, this can take a while', 'info');
  try {
    const r = await api(`/api/themes/${encodeURIComponent(id)}/convert`, { method: 'POST' });
    toast(`${r.converted} files converted${r.failed.length ? `, ${r.failed.length} failed` : ''}`, r.failed.length ? 'error' : 'ok');
  } catch (e) { toast(e.message, 'error'); }
  thLoad();
}

document.getElementById('th-upload').addEventListener('submit', e => {
  e.preventDefault();
  const file = document.getElementById('th-file').files[0];
  if (!file) return;
  const progress = document.getElementById('th-progress');
  const form = new FormData();
  form.append('file', file);
  const xhr = new XMLHttpRequest();  // fetch has no upload progress
  xhr.open('POST', '/api/themes/upload');
  xhr.upload.onprogress = ev => { if (ev.lengthComputable) progress.textContent = `Uploading ${Math.round(ev.loaded / ev.total * 100)}%`; };
  xhr.onload = () => {
    if (xhr.status === 200) {
      progress.textContent = 'Installed';
      toast('Theme installed', 'ok');
      e.target.reset();
    } else {
      progress.textContent = '';
      toast(xhr.responseText || `Upload failed (${xhr.status})`, 'error');
    }
    thLoad();
  };
  xhr.onerror = () => { progress.textContent = ''; toast('Upload failed: the comma did not answer', 'error'); };
  xhr.upload.onload = () => { progress.textContent = 'Unpacking and checking'; };
  xhr.send(form);
});

thLoad();
