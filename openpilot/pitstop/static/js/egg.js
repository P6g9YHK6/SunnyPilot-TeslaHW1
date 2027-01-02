/* ============ EGG ============
 * Seven quick taps on the version number (Dashboard, Interceptor card) open a short moment over
 * the page: sunrise on a highway, a Model S between two lane lines that turn blue when it is
 * centered, as the HW1 cluster shows Autosteer. It steers itself first, then it is yours: drag or
 * use the arrow keys. Esc, Back or a few seconds untouched close it. It changes nothing, is hidden
 * from screen readers, and stands still when animations are off.
 * The website (gh-pages) loads this same file.
 */
(function () {
  const TAPS = 7, GAP_MS = 700, IDLE_MS = 6000, FADE_MS = 400;
  const LINE = 'Sunny with a chance of Autosteer';
  let taps = 0, lastTap = 0, open = false;

  function isVersion(el) {
    const value = el && el.closest && el.closest('.value, [data-egg]');
    if (!value) return false;
    if (value.hasAttribute('data-egg')) return true;
    const label = value.parentElement && value.parentElement.querySelector('.label');
    return !!label && label.textContent.trim() === 'Version' && !!value.closest('#card-device');
  }

  document.addEventListener('pointerup', e => {
    if (open || !isVersion(e.target)) return;
    const now = Date.now();
    taps = now - lastTap < GAP_MS ? taps + 1 : 1;
    lastTap = now;
    if (taps >= TAPS) { taps = 0; show(); }
  });

  function show() {
    open = true;
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const layer = document.createElement('div');
    layer.setAttribute('aria-hidden', 'true');
    layer.style.cssText = 'position:fixed;inset:0;z-index:2147483647;opacity:0;touch-action:none;'
      + `transition:opacity ${still ? 0 : FADE_MS}ms ease;background:#0b1220`;
    const canvas = document.createElement('canvas');
    canvas.style.cssText = 'display:block;width:100%;height:100%';
    layer.appendChild(canvas);
    document.body.appendChild(layer);
    const ctx = canvas.getContext('2d');

    // the car's place across the lane, -1 (left line) to 1 (right line), and who steers
    let x = 0.55, target = 0, mine = false, dragFrom = null, t0 = performance.now(), last = t0, idle = null, frame = 0;
    const keys = {left: false, right: false};

    function size() {
      const r = devicePixelRatio || 1;
      canvas.width = innerWidth * r; canvas.height = innerHeight * r;
      ctx.setTransform(r, 0, 0, r, 0, 0);
    }
    size();

    function poke() {
      clearTimeout(idle);
      idle = setTimeout(close, IDLE_MS);
    }

    function draw(now) {
      const w = innerWidth, h = innerHeight, horizon = h * 0.46, t = (now - t0) / 1000;
      const dt = Math.min(0.05, (now - last) / 1000); last = now;
      if (!still) {
        if (!mine) target = t < 1.6 ? 0.55 - t * 0.2 + Math.sin(t * 3) * 0.1 : 0;  // drifts, then Autosteer takes it
        if (keys.left) target -= dt * 1.6;
        if (keys.right) target += dt * 1.6;
        target = Math.max(-1.2, Math.min(1.2, target));
        x += (target - x) * Math.min(1, dt * 4);
      } else {
        x = 0;
      }
      const centered = Math.abs(x) < 0.18;

      // sky at sunrise, the sun, the ground
      const sky = ctx.createLinearGradient(0, 0, 0, horizon);
      sky.addColorStop(0, '#16233f'); sky.addColorStop(0.65, '#d9785a'); sky.addColorStop(1, '#ffc47a');
      ctx.fillStyle = sky; ctx.fillRect(0, 0, w, horizon);
      const rise = still ? 1 : Math.min(1, t / 2.5);
      const sun = Math.min(w, h) * 0.09;
      ctx.fillStyle = '#ffe3a1';
      ctx.beginPath(); ctx.arc(w / 2, horizon + sun * 0.9 - rise * sun * 1.7, sun, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#121722'; ctx.fillRect(0, horizon, w, h - horizon);

      // the road and its two lines, blue when the car is centered
      const top = w * 0.02, bottom = w * 0.9;
      ctx.fillStyle = '#1d2330';
      ctx.beginPath();
      ctx.moveTo(w / 2 - top, horizon); ctx.lineTo(w / 2 + top, horizon);
      ctx.lineTo(w / 2 + bottom, h); ctx.lineTo(w / 2 - bottom, h); ctx.fill();
      const lane = centered ? '#5b9df8' : '#8a93a3';
      ctx.lineWidth = Math.max(3, w * 0.006);
      ctx.strokeStyle = lane;
      if (centered) { ctx.shadowColor = '#5b9df8'; ctx.shadowBlur = 18; }
      for (const side of [-1, 1]) {
        ctx.beginPath();
        ctx.moveTo(w / 2 + side * top * 0.35, horizon);
        ctx.lineTo(w / 2 + side * bottom * 0.38, h);
        ctx.stroke();
      }
      ctx.shadowBlur = 0;
      // dashes rushing past on the far lanes
      ctx.fillStyle = 'rgba(255,255,255,.35)';
      for (let i = 0; i < 8; i++) {
        const p = ((still ? 0 : t * 0.9) + i / 8) % 1, y = horizon + (h - horizon) * p * p;
        const half = top + (bottom - top) * p * p;
        for (const side of [-1, 1]) ctx.fillRect(w / 2 + side * half * 0.85 - 2, y, 4, 6 + 30 * p * p);
      }

      // the car from behind, low and wide
      const carW = Math.min(w * 0.22, 260), carH = carW * 0.42, cx = w / 2 + x * w * 0.17, cy = h * 0.8;
      ctx.fillStyle = 'rgba(0,0,0,.45)';
      ctx.beginPath(); ctx.ellipse(cx, cy + carH * 0.52, carW * 0.55, carH * 0.14, 0, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#c9ced8';
      round(cx - carW / 2, cy - carH * 0.1, carW, carH * 0.6, carH * 0.18);
      ctx.fillStyle = '#aeb4c0';
      round(cx - carW * 0.36, cy - carH * 0.48, carW * 0.72, carH * 0.46, carH * 0.2);
      ctx.fillStyle = '#26303f';
      round(cx - carW * 0.3, cy - carH * 0.42, carW * 0.6, carH * 0.3, carH * 0.12);
      ctx.fillStyle = '#e0453f';
      round(cx - carW * 0.47, cy + carH * 0.06, carW * 0.2, carH * 0.09, 4);
      round(cx + carW * 0.27, cy + carH * 0.06, carW * 0.2, carH * 0.09, 4);

      // the line, then how to play
      ctx.textAlign = 'center';
      ctx.fillStyle = '#ffffff';
      ctx.font = `800 ${Math.max(22, Math.min(w * 0.045, 48))}px Inter, system-ui, sans-serif`;
      ctx.fillText(LINE, w / 2, h * 0.16);
      ctx.fillStyle = 'rgba(255,255,255,.75)';
      ctx.font = `500 ${Math.max(13, Math.min(w * 0.018, 18))}px Inter, system-ui, sans-serif`;
      ctx.fillText(still ? 'Esc or Back to close' : (centered ? 'Autosteer: drag or use the arrow keys, Esc to close' : 'Back between the lines'), w / 2, h * 0.16 + 34);

      if (!still) frame = requestAnimationFrame(draw);
    }

    function round(x0, y0, w0, h0, r) {
      ctx.beginPath();
      ctx.moveTo(x0 + r, y0); ctx.arcTo(x0 + w0, y0, x0 + w0, y0 + h0, r); ctx.arcTo(x0 + w0, y0 + h0, x0, y0 + h0, r);
      ctx.arcTo(x0, y0 + h0, x0, y0, r); ctx.arcTo(x0, y0, x0 + w0, y0, r); ctx.fill();
    }

    const onDown = e => { mine = true; dragFrom = {x: e.clientX, target}; poke(); };
    const onMove = e => {
      if (!dragFrom) return;
      target = dragFrom.target + (e.clientX - dragFrom.x) / (innerWidth * 0.17);
      poke();
    };
    const onUp = () => { dragFrom = null; };
    const onKey = e => {
      if (e.key === 'Escape') { e.preventDefault(); close(); return; }
      const k = e.key === 'ArrowLeft' ? 'left' : e.key === 'ArrowRight' ? 'right' : null;
      if (!k) return;
      e.preventDefault();
      mine = true; keys[k] = e.type === 'keydown'; poke();
    };
    const onBack = () => close(true);

    layer.addEventListener('pointerdown', onDown);
    addEventListener('pointermove', onMove);
    addEventListener('pointerup', onUp);
    addEventListener('keydown', onKey, true);
    addEventListener('keyup', onKey, true);
    addEventListener('resize', size);
    // Back closes it: one history entry, taken back off when it closes some other way
    history.pushState({pitstopEgg: true}, '');
    addEventListener('popstate', onBack);

    requestAnimationFrame(now => { last = now; draw(now); layer.style.opacity = '1'; });
    poke();

    function close(fromBack) {
      if (!open) return;
      open = false;
      clearTimeout(idle);
      removeEventListener('pointermove', onMove);
      removeEventListener('pointerup', onUp);
      removeEventListener('keydown', onKey, true);
      removeEventListener('keyup', onKey, true);
      removeEventListener('resize', size);
      removeEventListener('popstate', onBack);
      if (!fromBack && history.state && history.state.pitstopEgg) history.back();
      layer.style.opacity = '0';
      setTimeout(() => { cancelAnimationFrame(frame); layer.remove(); }, still ? 0 : FADE_MS);
    }
  }
})();
