/* Live updates: one WebSocket to the comma (/api/ws) instead of every page polling.
   liveWatch(id, path, ms, onData) asks the comma to watch a JSON endpoint; onData(data, status) runs on the
   first answer and then only when the answer changes. Anything changed through PitStop shows at once.
   If the socket can't connect, the same watches fall back to plain polling, slower, so the page still works. */

const LIVE = { ws: null, open: false, watches: {}, retry: 0, timer: null };
const LIVE_FALLBACK_MIN_MS = 2000;

function _liveSend(msg) {
  if (LIVE.open) LIVE.ws.send(JSON.stringify(msg));
}

function _liveConnect() {
  clearTimeout(LIVE.timer);
  let ws;
  try {
    ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/ws`);
  } catch (e) {
    _liveClosed();
    return;
  }
  LIVE.ws = ws;
  ws.onopen = () => {
    LIVE.open = true;
    LIVE.retry = 0;
    if (typeof connOk === 'function') connOk();
    for (const [id, w] of Object.entries(LIVE.watches)) {
      _liveStopPoll(w);
      _liveSend({ watch: { id, path: w.path, ms: w.ms } });
    }
  };
  ws.onmessage = (ev) => {
    let m;
    try { m = JSON.parse(ev.data); } catch (e) { return; }
    const w = LIVE.watches[m.id];
    if (w) _liveDeliver(w, m.data, m.status);
  };
  ws.onclose = () => { if (LIVE.ws === ws) _liveClosed(); };
  ws.onerror = () => {};
}

function _liveClosed() {
  LIVE.open = false;
  LIVE.ws = null;
  if (document.hidden) return;  // reconnects when shown again
  for (const w of Object.values(LIVE.watches)) _liveStartPoll(w);
  // back off to 10 s; a hidden page waits until it is shown again
  const wait = Math.min(10000, 1000 * 2 ** LIVE.retry++);
  LIVE.timer = setTimeout(() => { if (!document.hidden) _liveConnect(); }, wait);
}

function _liveDeliver(w, data, status) {
  try { w.onData(data, status); } catch (e) { console.error('live', w.path, e); }
}

function _liveStartPoll(w) {
  if (w.poll) return;
  const tick = async () => {
    if (document.hidden || w.busy) return;
    w.busy = true;
    try {
      const res = await fetch(w.path, { cache: 'no-store', headers: { 'Accept': 'application/json' } });
      let data = null;
      try { data = await res.json(); } catch (e) { /* not JSON */ }
      const key = JSON.stringify(data) + res.status;
      if (key !== w.lastKey) { w.lastKey = key; _liveDeliver(w, data, res.status); }
      if (typeof connOk === 'function') connOk();
    } catch (e) {
      if (typeof connLost === 'function') connLost('unreachable');
    } finally {
      w.busy = false;
    }
  };
  tick();
  w.poll = setInterval(tick, Math.max(w.ms, LIVE_FALLBACK_MIN_MS));
}

function _liveStopPoll(w) {
  clearInterval(w.poll);
  w.poll = null;
  w.lastKey = null;
}

/* Watch path every ms (the comma sends only changes). The same id replaces the old watch. */
function liveWatch(id, path, ms, onData) {
  const old = LIVE.watches[id];
  if (old) _liveStopPoll(old);
  const w = { path, ms, onData, poll: null, busy: false, lastKey: null };
  LIVE.watches[id] = w;
  if (LIVE.open) _liveSend({ watch: { id, path, ms } });
  else if (!LIVE.ws) _liveStartPoll(w);
}

/* Change what an existing watch asks for (e.g. a "since" in the query) without resetting it. */
function livePath(id, path) {
  const w = LIVE.watches[id];
  if (!w || w.path === path) return;
  w.path = path;
  if (LIVE.open) _liveSend({ watch: { id, path, ms: w.ms } });
}

function liveUnwatch(id) {
  const w = LIVE.watches[id];
  if (!w) return;
  _liveStopPoll(w);
  delete LIVE.watches[id];
  _liveSend({ unwatch: id });
}

/* Stop every watch whose id starts with prefix (a page's watches when leaving it). */
function liveUnwatchPrefix(prefix) {
  for (const id of Object.keys(LIVE.watches)) if (id.startsWith(prefix)) liveUnwatch(id);
}

/* Ask for a fresh answer now, sent even if unchanged. */
function livePoke(id) {
  if (LIVE.open) _liveSend({ poke: id });
  else if (LIVE.watches[id]) { LIVE.watches[id].lastKey = null; }
}

// a page in the background asks the comma for nothing: close, and connect again when it is shown
document.addEventListener('visibilitychange', () => {
  if (document.hidden) {
    if (LIVE.ws) { const ws = LIVE.ws; LIVE.ws = null; LIVE.open = false; ws.close(); }
    clearTimeout(LIVE.timer);
  } else if (!LIVE.ws) {
    LIVE.retry = 0;
    _liveConnect();
  }
});
_liveConnect();
