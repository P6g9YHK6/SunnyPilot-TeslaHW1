/* ============ THEME ENGINE: VOICE ============
 * Plays a theme's clips for drive events: one line at a time, by priority, with cooldowns.
 * - triggers: {id: {clips: [url], cooldown_s, priority, media, chance}} from /api/themes/<id>
 * - a critical line (priority >= CUT_IN) cuts the current one; lower ones wait (only the best waiting line is kept)
 * - clips are drawn from a shuffled bag per trigger, so every clip plays before one repeats
 * - no clip for an event: its status text is shown, and spoken by the browser when speech is on
 * Audio goes through Web Audio, so the face can follow the voice level (level()). Browsers only allow sound
 * after a tap: unlock() runs on the first one. */
class PSVoice {
  constructor(theme, emit) {
    this.triggers = theme.triggers || {};
    this.subtitles = theme.subtitles || {};
    const m = theme.manifest || {};
    this.fallbackText = m.fallback_text !== false;
    this.speech = Object.assign({ enabled: false, rate: 0.95, pitch: 1, lang: '' }, m.speech || {});
    this.gapS = typeof m.voice_gap_s === 'number' ? m.voice_gap_s : 3;
    this.defaultCooldownS = typeof m.cooldown_s === 'number' ? m.cooldown_s : 15;
    this.emit = emit;
    this.bags = {};
    this.lastAt = {};
    this.current = null;
    this.waiting = null;
    this.endedAt = 0;
    this.ctx = null;
    this.gain = null;
    this.analyser = null;
    this.levelBuf = null;
    this.muted = localStorage.getItem('ps_voice_muted') === '1';
    this.volume = parseFloat(localStorage.getItem('ps_voice_volume') || '0.9');
    const sp = localStorage.getItem('ps_voice_speech');
    this.speak = sp === null ? !!this.speech.enabled : sp === '1';
    this.unlocked = false;
  }

  static CUT_IN = 8;
  static WAIT_MAX_S = 8;

  unlock() {
    if (this.unlocked) return;
    this.unlocked = true;
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) {
        this.ctx = new AC();
        this.gain = this.ctx.createGain();
        this.analyser = this.ctx.createAnalyser();
        this.analyser.fftSize = 512;
        this.levelBuf = new Uint8Array(this.analyser.fftSize);
        this.gain.connect(this.analyser).connect(this.ctx.destination);
        this._applyVolume();
        if (this.ctx.state === 'suspended') this.ctx.resume();
      }
    } catch { this.ctx = null; }
    this.emit('voice-unlocked', {});
  }

  setMuted(on) { this.muted = !!on; localStorage.setItem('ps_voice_muted', on ? '1' : '0'); this._applyVolume(); if (on) this.stop(); }
  setVolume(v) { this.volume = Math.min(1, Math.max(0, v)); localStorage.setItem('ps_voice_volume', String(this.volume)); this._applyVolume(); }
  setSpeak(on) { this.speak = !!on; localStorage.setItem('ps_voice_speech', on ? '1' : '0'); }
  _applyVolume() {
    if (this.gain) this.gain.gain.value = this.muted ? 0 : this.volume;
    if (this.current && this.current.audio && !this.gain) this.current.audio.volume = this.muted ? 0 : this.volume;
  }

  // the voice level, 0 to 1, for the face
  level() {
    if (!this.analyser || !this.current) return 0;
    this.analyser.getByteTimeDomainData(this.levelBuf);
    let sum = 0;
    for (const x of this.levelBuf) { const d = (x - 128) / 128; sum += d * d; }
    return Math.min(1, Math.sqrt(sum / this.levelBuf.length) * 4);
  }

  clipCount(id) { return ((this.triggers[id] || {}).clips || []).length; }

  // an event from events.js (or a test): {id, text, priority}
  handle(event, opts = {}) {
    const spec = this.triggers[event.id] || {};
    const now = performance.now() / 1000;
    const priority = typeof spec.priority === 'number' ? spec.priority : event.priority;
    const cooldown = typeof spec.cooldown_s === 'number' ? spec.cooldown_s : (priority >= PSVoice.CUT_IN ? 0 : this.defaultCooldownS);
    if (!opts.force) {
      if (now - (this.lastAt[event.id] ?? -1e9) < cooldown) return false;
      if (typeof spec.chance === 'number' && Math.random() > spec.chance) return false;
    }
    this.lastAt[event.id] = now;
    const clips = spec.clips || [];
    const line = { trigger: event.id, priority, text: event.text, media: spec.media || 'talk', at: now, clip: null };
    if (clips.length) {
      line.clip = this._pick(event.id, clips);
      line.text = this.subtitles[line.clip] ?? (spec.text || '');
    } else if (!this.fallbackText || !event.text) {
      return false;
    }
    this._offer(line, opts.force);
    return true;
  }

  _pick(id, clips) {
    let bag = this.bags[id];
    if (!bag || !bag.items.length || bag.size !== clips.length) {
      const items = clips.slice();
      for (let i = items.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [items[i], items[j]] = [items[j], items[i]]; }
      if (bag && bag.last && items.length > 1 && items[items.length - 1] === bag.last) items.unshift(items.pop());
      bag = this.bags[id] = { items, size: clips.length, last: bag && bag.last };
    }
    const clip = bag.items.pop();
    bag.last = clip;
    return clip;
  }

  _offer(line, force) {
    if (this.current) {
      if (force || line.priority >= PSVoice.CUT_IN && line.priority > this.current.priority) {
        this.stop();
      } else {
        if (!this.waiting || line.priority >= this.waiting.priority) this.waiting = line;
        return;
      }
    }
    const since = performance.now() / 1000 - this.endedAt;
    if (!force && line.priority < PSVoice.CUT_IN && since < this.gapS) {
      if (!this.waiting || line.priority >= this.waiting.priority) this.waiting = line;
      clearTimeout(this._gapTimer);
      this._gapTimer = setTimeout(() => this._next(), (this.gapS - since) * 1000 + 20);
      return;
    }
    this._play(line);
  }

  _next() {
    const w = this.waiting;
    this.waiting = null;
    if (!w || this.current) { if (w) this.waiting = w; return; }
    if (performance.now() / 1000 - w.at > PSVoice.WAIT_MAX_S && w.priority < PSVoice.CUT_IN) return;
    this._play(w);
  }

  _play(line) {
    this.current = line;
    this.emit('line-start', line);
    const done = () => {
      if (this.current !== line) return;
      this.current = null;
      this.endedAt = performance.now() / 1000;
      this.emit('line-end', line);
      if (this.waiting) setTimeout(() => this._next(), this.gapS * 1000);
    };
    if (line.clip) {
      if (this.muted || !this.unlocked) { setTimeout(done, 2500); return; }
      const audio = new Audio();
      audio.preload = 'auto';
      audio.crossOrigin = 'anonymous';
      audio.src = line.clip;
      line.audio = audio;
      if (this.ctx) {
        try { this.ctx.createMediaElementSource(audio).connect(this.gain); } catch { /* falls back to the element's own output */ }
      } else {
        audio.volume = this.volume;
      }
      audio.onended = done;
      audio.onerror = done;
      audio.play().catch(done);
      line.safety = setTimeout(done, 60000);
    } else if (this.speak && !this.muted && window.speechSynthesis) {
      const u = new SpeechSynthesisUtterance(line.text);
      u.rate = this.speech.rate; u.pitch = this.speech.pitch; u.volume = this.volume;
      if (this.speech.lang) u.lang = this.speech.lang;
      const voice = this.speech.voice && speechSynthesis.getVoices().find(v => v.name === this.speech.voice);
      if (voice) u.voice = voice;
      u.onend = done; u.onerror = done;
      speechSynthesis.speak(u);
      line.safety = setTimeout(done, 20000);
    } else {
      setTimeout(done, Math.min(6000, 1500 + line.text.length * 45));
    }
  }

  stop() {
    const line = this.current;
    if (!line) return;
    if (line.audio) { line.audio.onended = null; line.audio.pause(); }
    if (window.speechSynthesis && !line.clip) speechSynthesis.cancel();
    clearTimeout(line.safety);
    this.current = null;
    this.endedAt = performance.now() / 1000;
    this.emit('line-end', line);
  }
}

if (typeof module !== 'undefined') module.exports = PSVoice;
