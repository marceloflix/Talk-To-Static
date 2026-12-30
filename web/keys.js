// The sounds of the controls: one for each kind of control, the same in the whole app. The big button, every switch, every knob or slider, every other button.
// Real recordings of real buttons (snd/keys.ogg, made by tools/make_keys.py). They follow the volume, and go past the green eye: that one shows only voices and music.
import { plays } from "./radio.js";
const KIND = { big: 0, on: 1, off: 2, tick: 3, key: 4 }, TAKES = 4, UP = .2, STEP = 4, last = {};      // four takes of each, a second apart; it comes up again at .2 s. STEP: a knob ticks every 4 of its 100
let B = null, sound, loud, held = null, ticked = 0, finger = false;
export const quiet = () => localStorage.keys !== "1";                          // off at the start, and soft
async function load() {                                                      // ready before the first press
  const get = async end => new (window.OfflineAudioContext || webkitOfflineAudioContext)(1, 1, 48000).decodeAudioData(await fetch("snd/keys." + end).then(r => { if (!r.ok) throw new Error("no keys"); return r.arrayBuffer(); }));
  B = plays.ogg ? await get("ogg").catch(() => get("wav")) : await get("wav");
}
async function play(kind, up, soft = 1) {
  if (!B || quiet()) return; const { ctx } = sound(), t = performance.now(); if (ctx.state !== "running") { await ctx.resume(); if (performance.now() - t > 250) return; }      // a sound that comes too late is worse than none
  let n = last[kind] ?? 0; if (!up || kind === "on" || kind === "off") { do n = Math.floor(Math.random() * TAKES); while (n === last[kind]); last[kind] = n; }      // never the same take twice
  const s = ctx.createBufferSource(), g = ctx.createGain(); s.buffer = B; g.gain.value = .22 * soft * Math.min(1.2, (loud() / 75) ** .75); s.connect(g).connect(ctx.destination); s.start(0, KIND[kind] * TAKES + n + (up ? UP : 0), up ? .55 : .19); played.push(kind + (up ? " up" : ""));
}
export const played = [];                                                    // what sounded, for the tests
export const down = kind => { held = kind; play(kind); }, up = () => { if (held) play(held, true); held = null; };
const flip = on => play(on ? "on" : "off", true), what = e => { const b = e.target.closest?.("button, select, input[type=checkbox]"); return !b || b.disabled || b.id === "talk" ? null : b.type === "checkbox" ? "flip" : "key"; };
export function start(get, volume) {                                         // get: the radio with its sound. The big button calls down and up itself (app.js), because the space bar presses it too
  sound = get; loud = volume; load().catch(() => {}); const on = (n, f) => document.addEventListener(n, f, { capture: true, passive: true });
  on("pointerdown", e => { const k = what(e); finger = e.pointerType === "touch"; if (!k || e.button || finger) return; k === "flip" ? play(e.target.checked ? "off" : "on") : down(k); });
  on("click", e => { if (finger && what(e) === "key") { down("key"); setTimeout(up, 70); } });      // a finger that only moves the paper presses nothing
  for (const n of ["pointerup", "pointercancel"]) on(n, () => { if (held === "key") up(); });
  on("keydown", e => { if (!e.repeat && what(e) === "key" && e.target.tagName === "BUTTON" && (e.key === "Enter" || e.key === " " && document.querySelector("dialog[open]"))) down("key"); }); on("keyup", e => { if (held === "key" && (e.key === "Enter" || e.key === " ")) up(); });
  on("change", e => { if (e.target.type === "checkbox") { const own = e.target.id === "keys"; if (own && e.target.checked) localStorage.keys = "1"; flip(e.target.checked); if (own && !e.target.checked) localStorage.keys = "0"; }      // the switch of the sounds itself is heard both ways
    else if (e.target.tagName === "SELECT" && held) up(); });
  const at = new WeakMap(); on("focusin", e => { if (e.target.type === "range" && !at.has(e.target)) at.set(e.target, +e.target.value); });
  on("input", e => { const k = e.target; if (k.type !== "range") return; const was = at.get(k), v = +k.value; if (was !== undefined && Math.abs(v - was) < STEP) return; at.set(k, v); if (performance.now() - ticked < 35) return; ticked = performance.now(); play("tick", false, .55); });
}
