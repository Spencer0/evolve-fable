// Synthesised sound: every effect and the music are made with WebAudio.
import { clamp } from './util.js';

export class Audio {
  constructor() {
    this.ctx = null; this.on = true; this.musicOn = true;
    this.last = {};
    this.listener = { x: 0, z: 0, dist: 20 };
    this.noteT = 0; this.step = 0; this.age = 1; this.night = 0; this.tension = 0;
  }
  unlock() {
    if (this.ctx) { if (this.ctx.state === 'suspended') this.ctx.resume(); return; }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const c = this.ctx = new AC();
    this.master = c.createGain(); this.master.gain.value = 0.7;
    const comp = c.createDynamicsCompressor();
    this.master.connect(comp); comp.connect(c.destination);
    this.sfx = c.createGain(); this.sfx.gain.value = 0.9; this.sfx.connect(this.master);
    this.music = c.createGain(); this.music.gain.value = 0.32; this.music.connect(this.master);
    // a short echo for the music
    const d = c.createDelay(1); d.delayTime.value = 0.36;
    const fb = c.createGain(); fb.gain.value = 0.32;
    const lp = c.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 1800;
    this.music.connect(d); d.connect(lp); lp.connect(fb); fb.connect(d); lp.connect(this.master);
    const len = c.sampleRate;
    this.noiseBuf = c.createBuffer(1, len, c.sampleRate);
    const ch = this.noiseBuf.getChannelData(0);
    for (let i = 0; i < len; i++) ch[i] = Math.random() * 2 - 1;
    // wind bed
    const w = c.createBufferSource(); w.buffer = this.noiseBuf; w.loop = true;
    const wf = c.createBiquadFilter(); wf.type = 'bandpass'; wf.frequency.value = 500; wf.Q.value = 0.6;
    this.wind = c.createGain(); this.wind.gain.value = 0.012;
    w.connect(wf); wf.connect(this.wind); this.wind.connect(this.master); w.start();
    this.windF = wf;
  }
  setOn(v) { this.on = v; if (this.master) this.master.gain.value = v ? 0.7 : 0; }

  tone(f0, f1, dur, type = 'sine', vol = 0.2, delay = 0, dest) {
    const c = this.ctx, t = c.currentTime + delay;
    const o = c.createOscillator(), g = c.createGain();
    o.type = type;
    o.frequency.setValueAtTime(f0, t);
    if (f1 !== f0) o.frequency.exponentialRampToValueAtTime(Math.max(20, f1), t + dur);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(vol, t + 0.008);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); g.connect(dest || this.sfx);
    o.start(t); o.stop(t + dur + 0.02);
  }
  noise(dur, freq, q = 1, vol = 0.2, delay = 0, type = 'bandpass', f1) {
    const c = this.ctx, t = c.currentTime + delay;
    const s = c.createBufferSource(); s.buffer = this.noiseBuf; s.loop = true;
    const f = c.createBiquadFilter(); f.type = type; f.frequency.setValueAtTime(freq, t); f.Q.value = q;
    if (f1) f.frequency.exponentialRampToValueAtTime(f1, t + dur);
    const g = c.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(vol, t + 0.005);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    s.connect(f); f.connect(g); g.connect(this.sfx);
    s.start(t, Math.random()); s.stop(t + dur + 0.02);
  }

  play(name, x, z) {
    if (!this.ctx || !this.on) return;
    let v = 1;
    if (x !== undefined) {
      const d = Math.hypot(x - this.listener.x, z - this.listener.z);
      v = clamp(1.25 - d / (this.listener.dist * 2.2 + 30), 0, 1);
      if (v <= 0.02) return;
    }
    const now = this.ctx.currentTime;
    const gap = { chat: 0.25, hit: 0.05, chop: 0.06, mine: 0.06, hammer: 0.06, forage: 0.08, drop: 0.08, select: 0.04, born: 0.3, die: 0.1, mobdie: 0.1, splash: 0.2 }[name] || 0.03;
    if (this.last[name] && now - this.last[name] < gap) return;
    this.last[name] = now;
    const r = () => 0.92 + Math.random() * 0.16;
    const T = (a, b, d, ty, vol, de) => this.tone(a, b, d, ty, vol * v, de);
    const N = (d, f, q, vol, de, ty, f1) => this.noise(d, f, q, vol * v, de, ty, f1);
    switch (name) {
      case 'select': T(660 * r(), 880, 0.07, 'sine', 0.08); break;
      case 'command': T(520, 420, 0.08, 'triangle', 0.1); break;
      case 'deny': T(180, 120, 0.16, 'square', 0.05); break;
      case 'ui': T(740, 990, 0.06, 'sine', 0.07); break;
      case 'place': N(0.12, 300, 1, 0.25); T(140, 90, 0.14, 'sine', 0.2); break;
      case 'chop': N(0.07, 900 * r(), 2, 0.3); T(190 * r(), 110, 0.09, 'triangle', 0.16); break;
      case 'mine': N(0.05, 2600 * r(), 4, 0.25); T(900 * r(), 600, 0.05, 'square', 0.04); break;
      case 'hammer': N(0.05, 1500 * r(), 3, 0.22); T(260 * r(), 160, 0.07, 'triangle', 0.14); break;
      case 'forage': N(0.09, 3200 * r(), 1.5, 0.1); break;
      case 'drop': T(300, 190, 0.09, 'sine', 0.1); break;
      case 'hit': N(0.08, 500 * r(), 1, 0.3); T(150 * r(), 70, 0.12, 'sawtooth', 0.12); break;
      case 'throw': N(0.16, 1200, 1, 0.1, 0, 'bandpass', 400); break;
      case 'zap': T(1800, 300, 0.16, 'sawtooth', 0.08); break;
      case 'die': T(420, 130, 0.5, 'sine', 0.16); T(310, 100, 0.6, 'triangle', 0.08, 0.05); break;
      case 'mobdie': T(260 * r(), 70, 0.35, 'sawtooth', 0.1); N(0.2, 300, 1, 0.12); break;
      case 'born': T(660, 990, 0.12, 'sine', 0.12); T(990, 1320, 0.16, 'sine', 0.1, 0.1); break;
      case 'chat': T(500 * r(), 640 * r(), 0.06, 'triangle', 0.05); T(600 * r(), 520 * r(), 0.07, 'triangle', 0.05, 0.07); break;
      case 'splash': N(0.3, 1400, 0.8, 0.14, 0, 'bandpass', 500); break;
      case 'crash': N(0.5, 220, 0.7, 0.4, 0, 'lowpass', 80); T(90, 40, 0.4, 'sine', 0.3); break;
      case 'built': [523, 659, 784].forEach((f, i) => T(f, f, 0.22, 'triangle', 0.12, i * 0.08)); break;
      case 'research': T(440, 660, 0.2, 'sine', 0.1); break;
      case 'tech': [659, 784, 988, 1319].forEach((f, i) => T(f, f, 0.3, 'sine', 0.11, i * 0.09)); break;
      case 'hero': [392, 523, 659, 784].forEach((f, i) => T(f, f, 0.3, 'sawtooth', 0.06, i * 0.1)); break;
      case 'port': [392, 587, 784, 1175].forEach((f, i) => T(f, f, 0.6, 'sine', 0.12, i * 0.14)); break;
      case 'evolve': for (let i = 0; i < 16; i++) T(220 * Math.pow(2, i / 6), 220 * Math.pow(2, (i + 1) / 6), 0.5, 'sine', 0.07, 1.6 + i * 0.3); [523, 659, 784, 1047, 1319].forEach((f, i) => T(f, f, 1.4, 'triangle', 0.12, 7.0 + i * 0.06)); break;
      case 'horn': T(146, 150, 0.9, 'sawtooth', 0.12); T(110, 112, 1.1, 'sawtooth', 0.1, 0.1); break;
      case 'thunder': N(1.6, 120, 0.5, 0.6, 0.1, 'lowpass', 50); N(0.15, 2500, 0.5, 0.3); break;
      case 'launch': N(4.5, 200, 0.5, 0.45, 0, 'lowpass', 900); break;
      default: break;
    }
  }

  // Sparse music: a pentatonic line that brightens with each age and hushes at night.
  update(dt, st) {
    if (!this.ctx || !this.on) return;
    this.age = st.age; this.night = st.night; this.tension = st.tension;
    this.wind.gain.value = 0.01 + st.rain * 0.05 + clamp(st.zoom / 300, 0, 1) * 0.02;
    this.windF.frequency.value = st.rain > 0.3 ? 1800 : 420;
    if (!this.musicOn) return;
    this.noteT -= dt;
    if (this.noteT > 0) return;
    const scales = [[0, 2, 4, 7, 9], [0, 3, 5, 7, 10], [0, 2, 5, 7, 9], [0, 2, 4, 7, 11]];
    const sc = this.tension > 0.5 ? scales[1] : scales[(this.age + (this.night > 0.5 ? 1 : 0)) % 2 === 0 ? 2 : 0];
    const root = [0, 196, 196, 174.6, 196, 220, 196, 233, 220, 246.9, 261.6][this.age] * (this.night > 0.5 ? 0.75 : 1);
    const beat = this.tension > 0.5 ? 0.24 : 0.5 + (this.night > 0.5 ? 0.25 : 0);
    this.noteT = beat * (Math.random() < 0.3 ? 2 : 1);
    this.step++;
    const phrase = Math.floor(this.step / 8);
    if ((phrase % 4 === 3 && this.tension < 0.5) || Math.random() < 0.25) return;
    const deg = sc[Math.floor(Math.random() * sc.length)] + 12 * Math.floor(Math.random() * 2);
    const f = root * Math.pow(2, deg / 12);
    const type = this.age <= 3 ? 'sine' : this.age <= 6 ? 'triangle' : this.age <= 8 ? 'triangle' : 'sine';
    this.tone(f, f, this.age >= 9 ? 1.6 : 0.9, type, 0.11, 0, this.music);
    if (this.age >= 9) this.tone(f * 1.5, f * 1.5, 1.8, 'sine', 0.04, 0.02, this.music);
    if (this.step % 8 === 0) this.tone(root / 2, root / 2, 2.4, 'sine', 0.13, 0, this.music);
    if (this.tension > 0.5 && this.step % 2 === 0) this.noise(0.08, 160, 1, 0.2);
  }
}
