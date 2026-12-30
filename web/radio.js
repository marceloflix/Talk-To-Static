// The radio sound: real clips joined by soft tuning. Works live and offline (for tests).
export const DEFAULTS = { noise: 0.5 };          // 0 = almost silent between clips, 1 = strong old radio

const wave = (n, up) => { const c = new Float32Array(n); for (let i = 0; i < n; i++) { const k = i / (n - 1); c[i] = 0.5 - 0.5 * Math.cos(Math.PI * (up ? k : 1 - k)); } return c; };

export const plays = { ogg: !!new Audio().canPlayType('audio/ogg; codecs="opus"') };      // iPhones before iOS 18.4 can not play the clips as they are: they get them as wav, and the records as mp3

export class Radio {
  constructor(ctx, opts = {}) {
    this.ctx = ctx; this.noise = opts.noise ?? DEFAULTS.noise; this.cache = new Map(); this.live = new Set(); this.run = 0;      // run: stop() makes it higher. What was still loading then never starts
    this.out = ctx.createDynamicsCompressor(); this.out.threshold.value = -14; this.out.ratio.value = 3; this.out.attack.value = 0.008; this.out.release.value = 0.2;
    const head = ctx.createGain(); head.gain.value = 0.74; this.out.connect(head); this.vol = ctx.createGain(); head.connect(this.vol).connect(ctx.destination); this.volume = opts.volume ?? 0.75; this.meter = ctx.createAnalyser(); this.meter.fftSize = 1024; head.connect(this.meter);
    const n = ctx.sampleRate * 3, b = ctx.createBuffer(1, n, ctx.sampleRate), d = b.getChannelData(0); let a = 0;
    for (let i = 0; i < n; i++) { const w = Math.random() * 2 - 1; a = 0.86 * a + 0.14 * w; d[i] = 0.55 * w * 0.35 + a; }   // soft, dark hiss
    this.hiss = b; this.dial = null;
    this.ready = Promise.all([fetch("snd/dial.json").then(r => { if (!r.ok) throw new Error("no dial"); return r.json(); }), fetch("snd/dial.ogg").then(r => r.arrayBuffer()).then(x => ctx.decodeAudioData(x))]).then(([j, b]) => { this.dial = { ...j, b }; }).catch(() => { });   // real recordings of old radios being tuned; without them the made-up noise still works
  }
  set volume(v) { this.vol.gain.setTargetAtTime((v / 0.75) ** 1.5, this.ctx.currentTime, 0.02); }      // 0.75 = as loud as the clips are
  // a real old radio sound under the curve that is given. No two in a row are alike: another piece, another speed, and the noise moves up or down as the needle goes
  real(t, dur, curve, kind) {
    this.used ??= []; const all = this.dial.moves.filter(m => m.kind === kind), L = all.filter(m => !this.used.includes(m)), m = L[Math.floor(Math.random() * L.length)]; this.used.push(m); if (this.used.length > 12) this.used.shift();
    const s = this.ctx.createBufferSource(), g = this.ctx.createGain(); s.buffer = this.dial.b; s.playbackRate.value = 0.82 + Math.random() * 0.4; g.gain.value = 0; let end = s;
    if (kind === "static") {
      const f = this.ctx.createBiquadFilter(), a = 450 + Math.random() * 500, b = 1500 + Math.random() * 1500; this.up = !this.up; f.type = "bandpass"; f.Q.value = 0.7; f.frequency.setValueAtTime(this.up ? a : b, t); f.frequency.exponentialRampToValueAtTime(this.up ? b : a, t + dur); s.connect(f); end = f; curve = curve.map(v => v * 1.5);
    }
    g.gain.setValueCurveAtTime(curve, t, dur); end.connect(g).connect(this.out); s.start(t, m.s + Math.random() * Math.max(0, m.d - dur * s.playbackRate.value - 0.02)); this.keep(s, t + dur + 0.02);
  }
  async load(url) {
    if (!this.cache.has(url)) {
      const get = u => fetch(u).then(r => { if (!r.ok) throw new Error("clip " + r.status); return r.arrayBuffer(); }), wav = url.replace(/ogg$/, "wav");
      const p = plays.ogg ? get(url).then(x => this.ctx.decodeAudioData(x).catch(() => { plays.ogg = false; return get(wav).then(y => this.ctx.decodeAudioData(y)); })) : get(wav).then(x => this.ctx.decodeAudioData(x));
      p.catch(() => this.cache.delete(url)); this.cache.set(url, p);
    }
    return this.cache.get(url);
  }
  give(snd) {                                                             // sounds that came along with an answer (the family link): { id: base64 }
    for (const [id, b] of Object.entries(snd)) { const u = "/clips/" + id + ".ogg"; if (this.cache.has(u)) continue; const p = this.ctx.decodeAudioData(Uint8Array.from(atob(b), c => c.charCodeAt(0)).buffer); p.catch(() => this.cache.delete(u)); this.cache.set(u, p); }
  }
  keep(node, stop) { this.live.add(node); node.onended = () => this.live.delete(node); if (stop) node.stop(stop); return node; }
  hissNode(t, end, freq, q) {
    const s = this.ctx.createBufferSource(); s.buffer = this.hiss; s.loop = true; const f = this.ctx.createBiquadFilter(); f.type = "bandpass"; f.frequency.value = freq; f.Q.value = q;
    const g = this.ctx.createGain(); g.gain.value = 0; s.connect(f).connect(g).connect(this.out); s.start(t, Math.random() * 2); this.keep(s, end); return { f, g };
  }
  // the quiet "radio is on" noise: only between the voices. It fades away when somebody speaks. gaps: [[from, a voice begins], ...]
  bed(gaps) {
    const t = gaps[0][0], end = gaps.at(-1)[1] + 0.5, { g } = this.hissNode(t, end, 1100, 0.4), v = (0.034 * this.noise + 0.002) * (this.dial ? 0.5 : 1);
    const wave = (p, top) => { p.setValueAtTime(0, t); gaps.forEach(([a, b], i) => { const up = Math.min(0.2, (b - a) / 2), next = gaps[i + 1]?.[0] ?? 1e9; p.setValueAtTime(0, a); p.linearRampToValueAtTime(top, a + up); p.setValueAtTime(top, b); p.linearRampToValueAtTime(0, Math.min(b + 0.4, (b + next) / 2)); }); };
    if (this.dial) {
      const s = this.ctx.createBufferSource(), r = this.ctx.createGain(), { s: a, d } = this.dial.bed; r.gain.value = 0; s.buffer = this.dial.b; s.loop = true; s.loopStart = a; s.loopEnd = a + d; s.connect(r).connect(this.out); s.start(t, a + Math.random() * d * 0.9); this.keep(s, end); wave(r.gain, 0.11 * this.noise + 0.004);
    }
    wave(g.gain, v);
  }
  // one gentle move of the dial: a breath of noise that swells and fades, with a faint gliding whistle
  tune(t, dur = 0.5, strength = 1) {
    const n = this.noise * strength, { f, g } = this.hissNode(t, t + dur + 0.05, 700, 0.9);
    const up = Math.random() < 0.5; f.frequency.setValueAtTime(up ? 600 : 1900, t); f.frequency.exponentialRampToValueAtTime(up ? 1900 : 650, t + dur);
    const c = new Float32Array(48); for (let i = 0; i < 48; i++) { const k = i / 47; c[i] = 0.26 * n * Math.sin(Math.PI * k) ** 1.6 * (0.82 + 0.18 * Math.sin(k * 19 + 1)); }
    if (this.dial && n > 0.03) {                           // half real radio, half soft hiss; a whistle only when he moves far
      const far = strength >= 0.7; this.real(t, dur, c.map(v => v * 3), far && Math.random() < 0.6 ? "whistle" : "static"); g.gain.setValueCurveAtTime(c.map(v => v * 0.6), t, dur); return t + dur;
    }
    g.gain.setValueCurveAtTime(c, t, dur);
    if (n > 0.05) {
      const o = this.ctx.createOscillator(), w = this.ctx.createGain(); o.type = "sine"; const a = 380 + Math.random() * 500, b = 380 + Math.random() * 700;
      o.frequency.setValueAtTime(a, t); o.frequency.exponentialRampToValueAtTime(b, t + dur);
      const e = new Float32Array(32); for (let i = 0; i < 32; i++) e[i] = 0.02 * n * Math.sin(Math.PI * i / 31) ** 2.4;
      w.gain.value = 0; w.gain.setValueCurveAtTime(e, t, dur); o.connect(w).connect(this.out); o.start(t); this.keep(o, t + dur + 0.05);
    }
    return t + dur;
  }
  // another station heard faintly while the dial moves past it: far away, thin, never clear enough to follow
  async pass(id, base = "/clips/") {
    const run = this.run, b = await this.load(base + id + ".ogg").catch(() => null); if (!b || b.duration < 1.2 || run !== this.run) return;
    const t = this.ctx.currentTime + 0.05, d = 0.55 + Math.random() * 0.4, s = this.ctx.createBufferSource(), f = this.ctx.createBiquadFilter(), g = this.ctx.createGain();
    s.buffer = b; s.playbackRate.value = 0.94 + Math.random() * 0.12; f.type = "bandpass"; f.frequency.setValueAtTime(700, t); f.frequency.linearRampToValueAtTime(1500, t + d / 2); f.frequency.linearRampToValueAtTime(800, t + d); f.Q.value = 1.6;
    const v = 0.3 * this.noise + 0.01, c = new Float32Array(32); for (let i = 0; i < 32; i++) c[i] = v * Math.sin(Math.PI * i / 31) ** 2; g.gain.value = 0; g.gain.setValueCurveAtTime(c, t, d);
    s.connect(f).connect(g).connect(this.out); s.start(t, 0.2 + Math.random() * Math.max(0, b.duration - d - 0.4)); this.keep(s, t + d + 0.03);
  }
  // where a wrong station should start slipping away: at the end of a word if we know the words, never in the first half second
  slip(c, dur) {
    const [a, b] = c.voice || [0.1, dur]; const want = a + Math.max(0.55, (b - a) * 0.62);
    if (c.words && c.words.length > 2) { const e = c.words.slice(0, -1).map(w => a + w[2]).filter(x => x > a + 0.45); if (e.length) return Math.min(b, e.reduce((p, x) => Math.abs(x - want) < Math.abs(p - want) ? x : p)); }
    return Math.min(b, want);
  }
  clip(buf, c, t, how) {
    const s = this.ctx.createBufferSource(); s.buffer = buf; const lp = this.ctx.createBiquadFilter(), hp = this.ctx.createBiquadFilter(), g = this.ctx.createGain();
    hp.type = "highpass"; hp.frequency.value = 150; lp.type = "lowpass"; lp.frequency.value = 6000; s.connect(hp).connect(lp).connect(g).connect(this.out); s.start(t);
    if (how !== "drift") { this.keep(s); return t + buf.duration; }
    const x = t + this.slip(c, buf.duration), len = 0.42;                                   // the signal slides away, it is not chopped
    lp.frequency.setValueAtTime(6000, x); lp.frequency.exponentialRampToValueAtTime(700, x + len); g.gain.setValueAtTime(1, x); g.gain.setValueCurveAtTime(wave(24, false), x + 0.01, len);
    this.keep(s, Math.min(t + buf.duration, x + len + 0.03)); return Math.min(t + buf.duration, x + len);
  }
  // a sentence glued from single words: each word starts right after the last one, with a tiny touch of the dial between stations. beat: a countdown, so many seconds from one number to the next
  glue(parts, bufs, t, beat) {
    let end = t, voiceEnd = t; const at = [], from = t + parts[0].voice[0];
    parts.forEach((p, i) => {
      if (i && beat) t = Math.max(from + i * beat, voiceEnd) - p.voice[0];
      else if (i) { this.tune(voiceEnd - 0.02, 0.11, 0.16); t = voiceEnd + 0.075 - p.voice[0]; }
      at.push(t + p.voice[0]); end = this.clip(bufs[i], p, t, "full"); voiceEnd = t + p.voice[1];
    });
    return { end, at, voiceEnd };
  }
  // plays a reply. on(event, i) is called for the dial and the text. -> { end, marks }
  async play(list, { at, on = () => {}, base = "/clips/" } = {}) {
    const run = this.run, none = () => ({ end: this.ctx.currentTime, marks: [] }); if (!list.length) return none();
    await Promise.race([this.ready, new Promise(ok => setTimeout(ok, 1500))]);      // on a slow line he does not wait long for his tuning sounds: the made-up noise does it
    const sets = list.map(c => c.parts || [c]), bufs = await Promise.all(sets.map(s => Promise.all(s.map(c => this.load(base + c.id + ".ogg"))))); if (run !== this.run) return none(); let t = (at ?? this.ctx.currentTime + 0.06); const marks = [], gaps = []; let from = t;
    t = this.tune(t, 0.42, 0.75) - 0.12;
    list.forEach((c, i) => {
      const g = c.parts && this.glue(c.parts, bufs[i], t, c.beat), end = g ? g.end : this.clip(bufs[i][0], c, t, c.how), last = i === list.length - 1, m = { i, t, how: c.how, at: g?.at }; marks.push(m); gaps.push([from, t + (sets[i][0].voice || [0.05])[0]]);
      if (last) { t = end; return; }
      const tail = sets[i].at(-1), first = sets[i + 1][0], big = c.how === "drift", d = big ? 0.62 : 0.34 + Math.random() * 0.1;
      // noise rises only after the voice has finished, and is gone before the next voice begins
      from = big ? end - 0.34 : end - Math.min(0.14, Math.max(0, buf2tail(tail, bufs[i].at(-1))));
      const over = this.tune(from, d, big ? 1 : 0.62); m.out = from; t = over - Math.min(0.1, (first.voice || [0.05])[0] * 0.8);
    });
    this.bed(gaps); marks.forEach(m => on(m)); return { end: t + 0.3, marks };
  }
  // an old record, through the same loudspeaker. -> true when it played to the end, false when somebody stopped it
  record(url) {
    const a = new Audio(plays.ogg ? url : url.replace(/ogg$/, "mp3")), s = this.ctx.createMediaElementSource(a), hp = this.ctx.createBiquadFilter(), lp = this.ctx.createBiquadFilter(), g = this.ctx.createGain(), t = this.ctx.currentTime;
    hp.type = "highpass"; hp.frequency.value = 90; lp.type = "lowpass"; lp.frequency.value = 6500; g.gain.value = 0; g.gain.setValueCurveAtTime(wave(24, true), t + 0.05, 0.9); s.connect(hp).connect(lp).connect(g).connect(this.out);
    return new Promise((ok, no) => {
      const end = v => { if (this.disc?.a === a) this.disc = null; ok(v); }; a.onended = () => end(true); a.onerror = () => { this.disc = null; no(new Error("This record does not play.")); };
      this.disc = { a, soft: on => g.gain.setTargetAtTime(on ? .16 : 1, this.ctx.currentTime, .12), stop: (fade = 0.35) => { const t = this.ctx.currentTime, v = g.gain.value; g.gain.cancelScheduledValues(0); g.gain.setValueAtTime(v, t); g.gain.linearRampToValueAtTime(0, t + fade); setTimeout(() => { a.pause(); g.disconnect(); }, fade * 1000 + 70); end(false); } }; a.play().catch(e => { if (this.disc?.a === a) { this.disc = null; no(e); } });
    });
  }
  stop() { this.run++; this.disc?.stop(); for (const n of [...this.live]) { try { n.stop(); } catch { } } this.live.clear(); }
}
function buf2tail(c, b) { return Math.max(0, b.duration - (c.voice ? c.voice[1] : b.duration)); }
