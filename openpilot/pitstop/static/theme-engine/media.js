/* ============ THEME ENGINE: MEDIA ============
 * Shows a theme's media for the current persona state in one slot (the face): video, a still picture, or a
 * sequence of pictures played at a frame rate. Two layers crossfade, so a change of clip never flashes.
 * media spec (from /api/themes/<id>): {srcs: [url], loop, pick: first|random|cycle, fps, then, fade_ms}
 * - video: loops when loop is not false; with then, plays once and moves to that state
 * - pictures with fps: a frame sequence (srcs in name order); without fps: one picture, picked like a clip
 * With nothing for a state the slot keeps what it shows; with no media at all it shows a plain ring. */
class PSMedia {
  constructor(el, media) {
    this.el = el;
    this.media = media || {};
    this.state = null;
    this.src = null;
    this.cycle = {};
    this.timer = null;
    this.frameTimer = null;
    this.onStateEnd = null;
    el.classList.add('ps-media');
    this.layers = [this._layer(), this._layer()];
    this.front = 0;
    if (!Object.values(this.media).some(m => m.srcs && m.srcs.length)) {
      const ring = document.createElement('div');
      ring.className = 'ps-face-ring';
      ring.setAttribute('aria-hidden', 'true');
      ring.innerHTML = '<i></i><i></i><i></i><b></b>';
      el.appendChild(ring);
    }
  }

  _layer() {
    const box = document.createElement('div');
    box.className = 'ps-media-layer';
    box.setAttribute('aria-hidden', 'true');
    this.el.appendChild(box);
    return box;
  }

  has(state) { const m = this.media[state]; return !!(m && m.srcs && m.srcs.length); }

  show(state, force) {
    if (!this.has(state)) return false;
    if (state === this.state && !force) return true;
    this.state = state;
    const spec = this.media[state];
    const srcs = spec.srcs;
    clearInterval(this.frameTimer);
    const isPic = u => /\.(png|webp|jpe?g|gif|svg|avif)(\?|$)/i.test(u);
    if (spec.fps && srcs.length > 1 && srcs.every(isPic)) {
      this._frames(srcs, spec);
      return true;
    }
    let src;
    if (spec.pick === 'random') src = srcs[Math.floor(Math.random() * srcs.length)];
    else if (spec.pick === 'cycle') { const i = (this.cycle[state] || 0) % srcs.length; this.cycle[state] = i + 1; src = srcs[i]; }
    else src = srcs[0];
    this._swap(src, spec);
    return true;
  }

  _swap(src, spec) {
    if (src === this.src && !spec.then) return;
    this.src = src;
    const back = this.layers[1 - this.front];
    back.innerHTML = '';
    const isVideo = /\.(webm|mp4|m4v|ogv|mov)(\?|$)/i.test(src);
    let node;
    const reveal = () => this._flip(spec);
    if (isVideo) {
      node = document.createElement('video');
      node.muted = true;
      node.playsInline = true;
      node.setAttribute('playsinline', '');
      node.autoplay = true;
      node.loop = spec.loop !== false && !spec.then;
      node.preload = 'auto';
      node.oncanplay = () => { node.oncanplay = null; node.play().catch(() => {}); reveal(); };
      node.onerror = reveal;
      if (spec.then) {
        node.onended = () => {
          if (this.src !== src) return;
          const next = spec.then;
          this.state = null;
          if (this.onStateEnd) this.onStateEnd(next);
          else this.show(next);
        };
      }
      node.src = src;
    } else {
      node = document.createElement('img');
      node.alt = '';
      node.decoding = 'async';
      node.onload = reveal;
      node.onerror = reveal;
      node.src = src;
      if (spec.then && spec.hold_ms) {
        clearTimeout(this.timer);
        this.timer = setTimeout(() => { if (this.src === src) { this.state = null; (this.onStateEnd || (s => this.show(s)))(spec.then); } }, spec.hold_ms);
      }
    }
    back.appendChild(node);
  }

  _flip(spec) {
    const fade = typeof spec.fade_ms === 'number' ? spec.fade_ms : 250;
    const front = this.layers[this.front], back = this.layers[1 - this.front];
    back.style.transitionDuration = front.style.transitionDuration = `${fade}ms`;
    back.classList.add('on');
    front.classList.remove('on');
    this.front = 1 - this.front;
    setTimeout(() => {
      if (!front.classList.contains('on')) {
        const v = front.querySelector('video');
        if (v) { v.pause(); v.removeAttribute('src'); v.load(); }
        front.innerHTML = '';
      }
    }, fade + 50);
  }

  _frames(srcs, spec) {
    this.src = null;
    const back = this.layers[1 - this.front];
    back.innerHTML = '';
    const img = document.createElement('img');
    img.alt = '';
    back.appendChild(img);
    srcs.forEach(u => { const p = new Image(); p.src = u; });  // warm the cache
    let i = 0;
    img.src = srcs[0];
    this._flip(spec);
    const stateAtStart = this.state;
    this.frameTimer = setInterval(() => {
      i += 1;
      if (i >= srcs.length) {
        if (spec.then) {
          clearInterval(this.frameTimer);
          if (this.state === stateAtStart) { this.state = null; (this.onStateEnd || (s => this.show(s)))(spec.then); }
          return;
        }
        if (spec.loop === false) { clearInterval(this.frameTimer); return; }
        i = 0;
      }
      img.src = srcs[i];
    }, 1000 / Math.min(60, Math.max(1, spec.fps)));
  }

  pause(on) {
    for (const v of this.el.querySelectorAll('video')) { if (on) v.pause(); else v.play().catch(() => {}); }
  }
}
