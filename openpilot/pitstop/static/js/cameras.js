/* Dashboard camera card: front, wide and inside cameras. Nothing is fetched until the card is opened,
   and it closes again when leaving the Dashboard or when openpilot goes offroad. Each tile can go full screen. */

const CKCAM = { on: false, timer: null, busy: {}, urls: {}, max: null };
const CKCAM_MS = 500;

function ckCamTiles() { return document.querySelectorAll('#ck-cam-grid .ck-cam'); }

function ckCamToggle() { if (CKCAM.on) ckCamStop(); else ckCamStart(); }

function ckCamStart() {
  CKCAM.on = true;
  document.getElementById('ck-cam-grid').hidden = false;
  document.getElementById('ck-cam-note').hidden = true;
  document.getElementById('ck-cam-toggle').textContent = 'Hide cameras';
  ckCamTick();
  CKCAM.timer = setInterval(ckCamTick, CKCAM_MS);
}

function ckCamStop() {
  clearInterval(CKCAM.timer);
  CKCAM.timer = null;
  if (!CKCAM.on) return;
  CKCAM.on = false;
  ckCamExitFull();
  const grid = document.getElementById('ck-cam-grid');
  if (grid) grid.hidden = true;
  const note = document.getElementById('ck-cam-note');
  if (note) note.hidden = false;
  const btn = document.getElementById('ck-cam-toggle');
  if (btn) btn.textContent = 'Show cameras';
  for (const tile of ckCamTiles()) {
    tile.querySelector('img').removeAttribute('src');
    tile.querySelector('.ck-cam-msg').textContent = 'Loading';
  }
  for (const cam in CKCAM.urls) URL.revokeObjectURL(CKCAM.urls[cam]);
  CKCAM.urls = {};
}

function ckCamFullTile() { return document.fullscreenElement || CKCAM.max; }

async function ckCamFetch(tile) {
  const cam = tile.dataset.cam;
  if (CKCAM.busy[cam]) return;
  const full = ckCamFullTile();
  // while one tile is full screen, only that one is fetched
  if (full && full !== tile) return;
  CKCAM.busy[cam] = true;
  const msg = tile.querySelector('.ck-cam-msg');
  try {
    const res = await fetch(`/api/cockpit/camera/${cam}?size=${full === tile ? 'full' : 'small'}`, { cache: 'no-store' });
    if (!CKCAM.on) return;
    if (!res.ok) {
      let text = `Camera unavailable (${res.status})`;
      try { text = (await res.json()).error || text; } catch (e) { /* not JSON */ }
      msg.textContent = text;
      return;
    }
    const url = URL.createObjectURL(await res.blob());
    if (!CKCAM.on) { URL.revokeObjectURL(url); return; }
    const img = tile.querySelector('img');
    img.src = url;
    if (CKCAM.urls[cam]) URL.revokeObjectURL(CKCAM.urls[cam]);
    CKCAM.urls[cam] = url;
    msg.textContent = '';
  } catch (e) {
    if (CKCAM.on) msg.textContent = 'No connection to the comma';
  } finally {
    CKCAM.busy[cam] = false;
  }
}

function ckCamTick() {
  if (!CKCAM.on || document.hidden) return;
  for (const tile of ckCamTiles()) ckCamFetch(tile);
}

function ckCamFull(btn) {
  const tile = btn.closest('.ck-cam');
  if (ckCamFullTile() === tile) { ckCamExitFull(); return; }
  ckCamExitFull();
  const req = tile.requestFullscreen || tile.webkitRequestFullscreen;
  if (req) {
    Promise.resolve(req.call(tile)).catch(() => ckCamMax(tile));
  } else {
    ckCamMax(tile);  // iPhone Safari has no full screen for page elements: fill the window instead
  }
  ckCamFetch(tile);
}

function ckCamMax(tile) {
  CKCAM.max = tile;
  tile.classList.add('ck-cam-max');
  tile.querySelector('button').textContent = 'Close';
}

function ckCamExitFull() {
  if (CKCAM.max) {
    CKCAM.max.classList.remove('ck-cam-max');
    CKCAM.max.querySelector('button').textContent = 'Full screen';
    CKCAM.max = null;
  }
  if (document.fullscreenElement && document.fullscreenElement.closest('#ck-cam-grid')) {
    (document.exitFullscreen || document.webkitExitFullscreen).call(document);
  }
}

document.addEventListener('fullscreenchange', () => {
  for (const tile of ckCamTiles()) {
    tile.querySelector('button').textContent = document.fullscreenElement === tile ? 'Close' : 'Full screen';
  }
});
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && CKCAM.max) ckCamExitFull(); });
