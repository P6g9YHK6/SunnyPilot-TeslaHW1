/* ============ SUMMON (Tesla HW1) ============ */
// The server pings every 150 ms; only answering while the button is down keeps the car moving.
let summonWs = null, summonHeld = null;

function loadSummon() {
  const box = document.getElementById('summon-box');
  box.innerHTML = `
    <div class="c summon">
      <p>The car drives by itself, slowly, in a straight line, as with the Tesla app. Stay next to it with a clear view all around, and let go to stop.</p>
      <label class="summon-clear"><input type="checkbox" id="summon-clear"> The way is clear and nobody is near the car</label>
      <div class="summon-btns">
        <button type="button" class="btn summon-btn" data-dir="forward" disabled>Hold for forward</button>
        <button type="button" class="btn summon-btn" data-dir="backward" disabled>Hold for backward</button>
      </div>
      <p id="summon-state" aria-live="assertive">Connecting.</p>
      <p class="muted">Needs the car on and in Park, wheels straight, cruise and steering off.</p>
    </div>`;
  box.querySelectorAll('.summon-btn').forEach(b => {
    b.addEventListener('pointerdown', e => {
      if (b.disabled || !e.isPrimary) return;
      e.preventDefault();
      b.setPointerCapture(e.pointerId);
      summonHeld = b.dataset.dir;
      b.classList.add('held');
    });
    for (const ev of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(ev, summonLetGo);
    b.addEventListener('contextmenu', e => e.preventDefault());
  });
  summonConnect();
}

function summonLetGo() {
  if (summonHeld && summonWs?.readyState === WebSocket.OPEN) summonWs.send(JSON.stringify({ hold: null }));
  summonHeld = null;
  document.querySelectorAll('.summon-btn.held').forEach(b => b.classList.remove('held'));
}

function summonConnect() {
  stopSummon();
  const ws = summonWs = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/api/summon/ws');
  ws.onmessage = e => {
    if (ws !== summonWs) return;
    const m = JSON.parse(e.data);
    if (summonHeld) ws.send(JSON.stringify({ hold: summonHeld, n: m.n }));
    const clear = document.getElementById('summon-clear').checked;
    if (!clear) summonLetGo();
    document.querySelectorAll('.summon-btn').forEach(b => { b.disabled = !m.on || m.busy || !clear; });
    document.getElementById('summon-state').textContent = !m.on ? 'The car is off.' : m.busy ? 'Another browser is using Summon.' : m.text || 'Ready.';
  };
  ws.onclose = () => {
    if (ws !== summonWs) return;
    summonLetGo();
    document.querySelectorAll('.summon-btn').forEach(b => { b.disabled = true; });
    document.getElementById('summon-state').textContent = 'No connection to the comma.';
    setTimeout(() => { if (ws === summonWs && currentPage === 'summon') summonConnect(); }, 1000);
  };
}

function stopSummon() {
  summonLetGo();
  const ws = summonWs;
  summonWs = null;
  ws?.close();
}

window.addEventListener('blur', summonLetGo);
window.addEventListener('pagehide', summonLetGo);
document.addEventListener('visibilitychange', () => { if (document.hidden) summonLetGo(); });
