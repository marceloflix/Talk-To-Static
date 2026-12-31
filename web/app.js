import { Radio, plays } from "./radio.js";
import { start as tags, tie, untag } from "./tag.js";
import * as keys from "./keys.js";
const FLUTE = 2.52;                                                          // degrees between two grooves of the big knob
const $ = s => document.querySelector(s), box = $(".radio"), line = $("#line"), log = $("#log"), knob = $("#talk"), free = $("#free");
const post = async (url, d) => { const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...d, ...(plays.ogg ? {} : { wav: true }) }) }); const j = await r.json(); if (!r.ok) throw new Error(j.error || "Something went wrong"); if (j.snd) radio?.give(j.snd); return j; };
let ctx, radio, state = "idle", timers = [], turn = 0;
const plate = $("#show"), OFF = { idle: "Off air", listening: "Listening", thinking: "Searching", checking: "Is that right?" };
const WORD = { idle: "Hold to talk", listening: "Listening", thinking: "Searching", playing: "On air", checking: "Say it again" };
const named = (...T) => {                                                   // the station window never cuts a name off: the letters get a little smaller, or a shorter name takes over
  for (const t of T) { plate.textContent = t; plate.style.fontSize = ""; const box = plate.parentElement, k = plate.scrollWidth && (box.clientWidth - 2 * parseFloat(getComputedStyle(box).paddingLeft)) / plate.scrollWidth; if (!k || k >= 1) return; if (k > .82 || t === T.at(-1)) { plate.style.fontSize = Math.max(.7, k * .98) + "em"; return; } } };
let aired;      // the last station stays in the window, also when he is quiet again
const air = (...T) => named(...(aired = T));
const set = s => { if (state === "checking" && s !== state) { calmly(); $("#text").value = ""; $("#fix").hidden = true; } state = s; box.dataset.state = s; $("#word").textContent = WORD[s]; if (OFF[s]) named(...(s === "idle" && aired || [OFF[s]])); knob.setAttribute("aria-label", s === "listening" ? "Listening. Let go to send" : "Hold to talk"); };

// ---------- the dial: numbers and a red needle behind glass. Every show has its own place, so the needle comes back to it ----------
const A0 = -140, A1 = 140, polar = (r, d) => [r * Math.sin(d * Math.PI / 180), -r * Math.cos(d * Math.PI / 180)], NUM = [55, 60, 70, 80, 100, 120, 140, 160];
$("#plate").innerHTML = `<g class="numbers" fill="#f6ecd2" stroke="none">` + Array.from({ length: 57 }, (_, i) => { const d = A0 + i * 5, big = i % 8 === 0, [x, y] = polar(186, d), [u, v] = polar(big ? 168 : i % 4 ? 179 : 174, d); return `<path d="M${x} ${y}L${u} ${v}" stroke="#f6ecd2" stroke-width="${big ? 4 : 1.7}"/>`; }).join("")
  + NUM.map((n, i) => { const [x, y] = polar(142, A0 + i * 40); return `<text x="${x}" y="${y}" text-anchor="middle" dominant-baseline="central" font-size="29" font-weight="500">${n}</text>`; }).join("") + `<circle r="191" fill="none" stroke="#f6ecd2" stroke-width="1.2" opacity=".55"/></g>`;
const needle = $("#needle"), shade = $("#shade"), rim = $("#rim"), calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const station = c => { let h = 7; for (const x of c.show || "") h = (h * 31 + x.charCodeAt(0)) % 9973; return A0 + 6 + h / 9973 * (A1 - A0 - 12); };
let pos = -60, goal = -60, speed = 0, drawn = 999, turned = 0;

// ---------- the magic eye: a green tube. Without sound it is completely dark. With sound the light grows out of the top to both sides and closes to a ring when it is loud; it shines on the dial, and fades quickly, so that you see every syllable ----------
const cv = $("#eye"), g2 = cv.getContext("2d"), holder = cv.parentElement, wave = new Float32Array(1024); const tube = new Image(); tube.onload = () => { seen = ""; }; tube.src = "img/eye.webp"; let S = 0, lvl = 0, tail = 0, mic = 0, shown = 0, seen = "";      // lvl: how far it is open now. tail: the light that is still fading. mic: how loud you are. shown: only for the tests, without sound
new ResizeObserver(() => { S = Math.round(cv.clientWidth * (devicePixelRatio || 1)); cv.width = cv.height = S; seen = ""; }).observe(cv);
function eye() {
  const now = lvl.toFixed(2) + tail.toFixed(2); if (now === seen || !S) return; seen = now;
  const c = S / 2, R = c * GLASS * .93, top = -Math.PI / 2; g2.globalCompositeOperation = "source-over"; g2.clearRect(0, 0, S, S); if (tube.naturalWidth) g2.drawImage(tube, 0, 0, S, S);
  const glow = Math.round(lvl * 20) / 20; if (glow !== glowing) holder.style.setProperty("--glow", glowing = glow); if (tail < .015) return; g2.globalCompositeOperation = "screen";
  const fan = (from, to, f) => { g2.beginPath(); g2.arc(c, c, R, from, to); g2.arc(c, c, R * .34, to, from, true); g2.closePath(); g2.fillStyle = f; g2.fill(); }, green = k => { const g = g2.createRadialGradient(c, c, R * .3, c, c, R); g.addColorStop(0, `rgba(10,96,56,${k})`); g.addColorStop(.5, `rgba(44,214,126,${k})`); g.addColorStop(.88, `rgba(140,255,196,${k})`); g.addColorStop(1, `rgba(70,220,146,${k * .6})`); return g; };
  const h = Math.PI * Math.min(1, lvl), z = Math.PI * Math.min(1, tail), k = Math.min(1, lvl * 5), edge = Math.min(.09, h * .4); fan(top - z, top + z, green(.3 * Math.min(1, tail * 5)));
  g2.shadowColor = `rgba(80,255,170,${k})`; g2.shadowBlur = R * (.18 + .4 * lvl); fan(top - h, top + h, green(k)); if (h < 3.05) { const hot = `rgba(214,255,232,${.75 * k})`; fan(top - h, top - h + edge, hot); fan(top + h - edge, top + h, hot); } g2.shadowBlur = 0;
}
const GLASS = .62; let glowing;
let before = 0;
(function move(now = 0) {
  const dt = Math.min(.1, (now - before) / 1000 || .016); before = now;      // seconds since the last picture: the eye is as quick on every screen
  if (state === "thinking" && Math.abs(goal - pos) < 5) goal = A0 + Math.random() * (A1 - A0);
  speed += (goal - pos) * (state === "thinking" ? .005 : .022); speed *= .83; pos += speed; if (Math.abs(pos - drawn) > .02 && (state !== "thinking" || now - turned > 30)) { drawn = pos; turned = now;      // while he thinks 30 pictures a second are enough: every picture takes something from the graphics card, and with this page in front the offline brain was only half as fast (measured on 2026-12-30)
  needle.style.transform = `rotate(${pos}deg)`; shade.style.transform = `translate(1.3%, 2%) rotate(${pos}deg)`;
  rim.style.transform = `rotate(${(pos * 1.5) % FLUTE}deg)`; }            // it turns by less than one groove at a time, so the light on the knob stays where the window is
  let v = shown; if (shown) { } else if (state === "listening") { v = mic; mic *= .93; } else if (radio) { v = 0; radio.meter.getFloatTimeDomainData(wave); for (const x of wave) v += x * x; v = Math.sqrt(v / 1024); }      // his voice, a record, the tuning, or you
  v = Math.min(1, Math.max(0, v - .005) * 6.8); if (calm && v > .05) v = .7; lvl = Math.max(lvl + (v - lvl) * (1 - Math.exp(-dt / .012)), lvl * Math.exp(-dt / .056)); if (lvl < .004) lvl = 0; tail = Math.max(lvl, tail * Math.exp(-dt / .15) - .001);      // it opens at once and closes with every syllable, like in the film
  eye(); requestAnimationFrame(move);
})();

new MutationObserver(() => line.classList.toggle("long", line.textContent.length > 62)).observe(line, { childList: true, characterData: true, subtree: true });      // long lines are smaller, so the radio never moves

// ---------- sound ----------
function sound() {
  if (!ctx) { ctx = new AudioContext(); radio = new Radio(ctx, { noise: $("#noise").value / 100, volume: $("#volume").value / 100 }); }
  if (ctx.state === "suspended") ctx.resume();
  return radio;
}
const wait = (at, f) => timers.push(setTimeout(f, Math.max(0, (at - ctx.currentTime) * 1000)));
function hush() { timers.forEach(clearTimeout); timers = []; radio?.stop(); }
let faint = [], since = 9, heldTo = 0;
function searching(id, h) {                                                 // soft tuning while he thinks
  if (state !== "thinking" || id !== turn) return;
  if (h?.clip && !h.said && ctx.currentTime > h.at) return moment(id, h);
  const end = radio.tune(ctx.currentTime + 0.05, 0.5 + Math.random() * 0.4, 0.62); if (faint.length && Math.random() < 0.6) radio.pass(faint[Math.floor(Math.random() * faint.length)]); wait(end + 0.15 + Math.random() * 0.35, () => searching(id, h));
}
async function moment(id, h) {                                              // the answer takes long: he says so himself, with a real clip ("Now, just a moment, my good man.")
  const c = h.said = h.clip; since = 0; heldTo = ctx.currentTime + c.dur + 1.2; set("playing"); const p = await radio.play([c], { on: m => show(c, m) }); heldTo = p.end;
  wait(p.end, () => { if (id === turn && state === "playing") { set("thinking"); searching(id, h); } });
}

const brief = s => { s = s || "On air"; return [s, s.replace(/^Yours Truly, |,.*/, "").replace(" and ", " & ")]; };      // the whole name of the station, and a shorter one for a small window
function show(c, m) {                                                       // needle and words, in time with the sound
  wait(m.t, () => { air(...(c.parts ? ["Many stations"] : brief(c.show))); }); if (!c.parts) { wait(m.t - 0.35, () => { goal = station(c); }); return wait(m.t + 0.05, () => { line.textContent = c.text; line.classList.remove("gone"); }); }
  const w = c.text.split(/\s+/); let n = 0;
  c.parts.forEach((p, k) => { n += p.text.trim().split(/\s+/).length; const some = k === c.parts.length - 1 ? c.text : w.slice(0, n).join(" "); wait(m.at[k] - 0.1, () => { goal = station(p); }); wait(m.at[k], () => { line.textContent = some; line.classList.remove("gone"); }); });
}
let nudged = true;                                                         // he starts by himself only once, and only after you talked to him
function silent(why) {                                                     // hands-free is on and you say nothing: he asks you something, once
  if (free.checked && !nudged) { nudged = true; return say("", true); }
  set("idle"); line.classList.remove("gone"); line.textContent = why;
}
async function reaction(text, id, h) {                                      // hands-free: now and then a short piece at once ("Oh, dear."), then he thinks. Which one, or none, is decided on this laptop
  const c = (await Promise.race([post("/api/react", { text }), new Promise(ok => setTimeout(ok, 700, {}))]).catch(() => 0)).clip; if (!c || id !== turn) return ""; try { await radio.load("/clips/" + c.id + ".ogg"); } catch { return ""; }
  if (id !== turn) return ""; h.clip = c; moment(id, h); return c.text;
}
async function say(text, alone, byEar) {
  text = text.trim(); if (!text && !alone) return set("idle");
  hush(); sound(); $("#hint").hidden = true; const id = ++turn; if (!alone) { note.hidden = true; add("you", text); nudged = false; } $("#try").replaceChildren(); line.textContent = "\u00a0"; line.classList.remove("gone"); set("thinking");
  const h = { at: ctx.currentTime + (++since > 2 ? 6.5 : 8) }, quick = free.checked && !alone && !document.body.classList.contains("guest") ? await reaction(text, id, h) : ""; if (id !== turn) return; if (!quick) searching(id, h);      // "just a moment" only after 6.5 seconds, and not every time
  wait(h.at - .7, async () => { if (h.said) return; const c = (await post("/api/hold", {}).catch(() => 0)).clip; if (!c || id !== turn) return; await radio.load("/clips/" + c.id + ".ogg"); h.clip = c; });
  try {
    const r = await post("/api/say", { ...(alone ? { silent: true } : { text, heard: !!byEar }), quick, more: $("#more").checked }); if (id !== turn) return; if (r.do) obey(r.do);
    await Promise.all(r.play.flatMap(c => c.parts || [c]).map(c => radio.load("/clips/" + c.id + ".ogg"))); if (id !== turn) return;
    if (h.said && heldTo > ctx.currentTime) await new Promise(ok => setTimeout(ok, (heldTo - ctx.currentTime) * 1000)); if (id !== turn) return;      // let him finish his "just a moment"
    timers.forEach(clearTimeout); timers = []; const first = h.said ? 1 : 0, row = add("bee", "", [...(first ? [h.said] : []), ...r.play, ...(r.music ? [song(r.music)] : [])]); if (first) row.children[0].classList.add("on"); set("playing");
    const p = await radio.play(r.play, { on: m => {
      show(r.play[m.i], m); wait(m.t + 0.05, () => row.children[m.i + first]?.classList.add("on"));
      if (m.how === "drift") wait(m.out, () => { line.classList.add("gone"); });
    } });
    wait(p.end, async () => { if (id !== turn) return; if (r.music) { await evening(r.music, id, row.lastChild, text); if (id !== turn) return; } if (!free.checked) return set("idle"); wait(Math.max(p.end, ctx.currentTime) + .15 + (ctx.outputLatency || 0), () => id === turn && (free.checked ? listen() : set("idle"))); });      // the loudspeaker is a little behind: the last word must be out before he listens
    info(r.note || null).then(() => r.room && !r.note && space(r.room));
  } catch (e) { if (id === turn) { hush(); set("idle"); line.textContent = e.message; } }
}

// a simple order: the knob or the switch moves by itself, as if you did it. ("stop": the music already stopped when you talked)
function obey(d) {
  if ("volume" in d) { const v = $("#volume"); v.value = typeof d.volume === "string" ? Math.max(5, +v.value + +d.volume) : d.volume; v.dispatchEvent(new Event("input")); }
  if ("more" in d && $("#more").checked !== d.more) { $("#more").checked = d.more; $("#more").dispatchEvent(new Event("change")); }
}

// ---------- old records ----------
let night = 0;      // the turn in which the records play, also while a line announces the next one
async function evening(...a) { night = a[1]; try { await records(...a); } catch { } finally { if (night === a[1]) night = 0; } }      // a lost connection ends the music, nothing hangs
async function records(m, id, chip, wish) {                                 // you say nothing: he puts the next record on, until he played them all
  for (const had = []; ;) {
    if (!await music(m, id, chip) || id !== turn) return; had.push(m.id);
    const n = await post("/api/next", { text: wish, had }).catch(() => ({})); if (id !== turn) return; if (!n.music) { if (m.after) await word(m.after, id); return; }      // the line that says the music is over
    const row = add("bee", "", [...(n.clip ? [n.clip] : []), song(n.music)]); if (n.clip) { row.firstChild.classList.add("on"); await word(n.clip, id); } else { goal = station({ show: n.music.who }); sound(); await new Promise(ok => wait(radio.tune(ctx.currentTime + .4, .9, .5) + .1, ok)); }
    if (id !== turn) return; n.music.after = m.after; m = n.music; chip = row.lastChild;
  }
}
const word = async (c, id) => { await radio.load("/clips/" + c.id + ".ogg"); if (id !== turn) return; const p = await radio.play([c], { on: x => show(c, x) }); await new Promise(ok => wait(p.end, ok)); };
const song = m => ({ id: m.id, text: "\u266a " + m.title, show: m.who, episode: m.year, how: "full", music: m, from: { show: m.who, title: m.title, year: m.year, hear: m.source, record: true } });
async function music(m, id, chip) {                                        // it plays until it is over, or until you talk, type or press Esc: hush() stops it softly
  set("playing"); air(...brief(m.who)); goal = station({ show: m.who }); line.textContent = `${m.title}, ${m.year}`; line.classList.remove("gone"); chip?.classList.add("on");
  const shut = free.checked ? doorman(id) : null; let whole; try { whole = await radio.record("/music/" + m.id + ".ogg"); } catch (e) { if (id === turn) line.textContent = e.message; } finally { shut?.then(f => f?.()); guard?.(); }
  return whole;
}
let guard;
async function doorman(id) {                                               // hands-free: he hears that you start to talk through the music (the browser takes his own sound out of the microphone), and listens
  if (laptopEars()) return converse(id);
  let stream; try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); } catch { return; }
  if (id !== turn || !free.checked) return stream.getTracks().forEach(t => t.stop()); guard?.();
  const [level, quit] = hearing(stream), loud = through(); let run = 0;
  const shut = guard = () => { clearInterval(iv); quit(); if (guard === shut) guard = null; }, iv = setInterval(() => {
    if (id !== turn) return shut(); run = loud(level()) ? run + 1 : Math.max(0, run - 1); if (run > 9) { shut(); listen(); } }, 50); return shut;
}
const hearing = stream => {                                                // how loud is the microphone now, only in the part where voices are
  const a = ctx.createAnalyser(), lo = ctx.createBiquadFilter(), hi = ctx.createBiquadFilter(), src = ctx.createMediaStreamSource(stream), buf = new Float32Array(1024); a.fftSize = 1024; lo.type = "highpass"; lo.frequency.value = 180; hi.type = "lowpass"; hi.frequency.value = 3800; src.connect(lo).connect(hi).connect(a);
  return [() => { a.getFloatTimeDomainData(buf); let v = 0; for (const x of buf) v += x * x; return Math.sqrt(v / 1024); }, () => { src.disconnect(); stream.getTracks().forEach(t => t.stop()); }]; };
const through = () => { const L = []; let n = 0; return v => { const floor = [...L].sort((x, y) => x - y)[Math.floor(L.length * .8)] ?? 0, loud = ++n > 40 && v > Math.max(.03, floor * 3.5); if (!loud) { L.push(v); if (L.length > 100) L.shift(); } return loud; }; };      // a voice through the music: what is left of the music in the microphone is the floor

// ---------- the conversation ----------
tags($(".paper")); log.addEventListener("scroll", () => log.toggleAttribute("data-more", log.scrollTop > 3), { passive: true }); new ResizeObserver(() => { log.scrollTop = log.scrollHeight; }).observe(log);      // always at the newest words
const note = $("#notice"), away = e => { if (!note.contains(e.target)) note.hidden = true; }; for (const n of ["pointerdown", "keydown"]) document.addEventListener(n, away, true);      // no clock: it goes when you click, type or talk anywhere else
function notice(text, undo, keys = undo ? [["Undo", undo]] : []) {           // a small slip above the paper. keys: [word, what it does, crossed out]
  note.replaceChildren(text); note.hidden = false;
  for (const [t, f, out] of keys) { const b = document.createElement("button"); b.type = "button"; b.textContent = t; b.onclick = f; if (out) b.className = out === "all" ? "all" : "out"; note.append(b); }
}
function pieces(c) {                                                         // his own sentence, cut where one old recording ends and the next begins. The mouse on a piece says where it comes from (tag.js)
  const W = c.text.trim().split(/\s+/), n = c.parts.map(p => p.text.trim().split(/\s+/).length), fits = n.reduce((a, b) => a + b, 0) === W.length; let at = 0;
  return c.parts.flatMap((p, i) => { const s = document.createElement("span"); s.className = "bit"; s.textContent = fits ? W.slice(at, at += n[i]).join(" ") : p.text; tie(s, p.from); return i ? [" ", s] : [s]; });
}
function add(who, text, clips) {
  const li = document.createElement("li"); li.className = who;
  if (!clips) li.textContent = text;
  else for (const c of clips) {
    const s = document.createElement("span"); s.className = "chip " + c.how; const b = document.createElement("button"); b.type = "button"; b.append(...(c.parts ? pieces(c) : [c.text])); b.setAttribute("aria-label", `Hear it again: ${c.text}`); if (!c.parts) tie(b, c.from);
    b.onclick = async () => { hush(); sound(); const id = ++turn; if (c.music) { await evening(c.music, id, s, ""); if (id === turn) set("idle"); return; } set("playing"); try { const p = await radio.play([{ ...c, how: c.parts ? "build" : "full" }], { on: m => show(c, m) }); if (id === turn) wait(p.end, () => set("idle")); } catch { if (id === turn) { set("idle"); notice("This sound did not come. Try again."); } } };
    const x = document.createElement("button"), y = document.createElement("button"); let how = ""; const out = new Set();      // out: single pieces of his own sentence that you threw away. Your ear decides: x never again, ✓ more often. A second click, or Undo in the notice, takes it back
    const judge = async (to, one) => {                                      // one: only this piece
      const was = one ? "" : how; try { await post("/api/flag", { ids: (one ? [one] : c.parts || [c]).map(p => p.id), how: to }); } catch { return notice("That did not work. Try again."); }
      if (!one) { how = to; out.clear(); } else if (to) out.add(one); else out.delete(one); mark(); info(); notice(to === "bad" ? one ? `Thrown out: “${one.text}”. The other pieces stay.` : "Thrown out. Static never plays it again." : to ? "Good clip. Static plays it more often." : "Taken back.", to && (() => judge(was, one)));
    };
    const which = () => notice("Which piece was bad?", null, [...c.parts.map(p => [p.text, () => judge(out.has(p) ? "" : "bad", p), out.has(p)]), ["All", () => judge("bad"), "all"]]);      // a sentence of his own: one bad word does not cost the good ones
    const mark = () => { s.classList.toggle("dead", how === "bad"); s.classList.toggle("liked", how === "good"); s.querySelectorAll(".bit").forEach((e, i) => e.classList.toggle("out", out.has(c.parts[i]))); for (const [e, k, sign, does, back] of [[x, "bad", "×", c.parts ? "Something bad? Throw a piece out" : "Bad clip. Never play it again", "Thrown out. Click to take it back"], [y, "good", "✓", "Good clip. Play it more often", "You liked this one. Click to take it back"]]) { e.type = "button"; e.className = k; e.textContent = sign; e.title = how === k ? back : does; e.setAttribute("aria-label", `${e.title}: ${c.text}`); e.setAttribute("aria-pressed", how === k); e.onclick = () => k === "bad" && c.parts && how !== k ? which() : judge(how === k ? "" : k); } }; mark();
    s.append(b, x, y); li.append(s);
  }
  log.append(li); while (log.children.length > 40) log.firstChild.remove(); log.scrollTop = log.scrollHeight; return li;
}

// ---------- the room (room.js): the radio always stands on the table ----------
const EDGE = 1110 / 1800, room = () => { const r = box.getBoundingClientRect(), y = r.bottom + scrollY - r.height * (1 - parseFloat(getComputedStyle(box).getPropertyValue("--edge")) / 100), h = Math.max(innerWidth * .75, y / EDGE, (innerHeight - y) / (1 - EDGE), 500), S = document.body.style; S.setProperty("--roomh", h + "px"); S.setProperty("--tabley", y + "px"); };
new ResizeObserver(room).observe(document.body); addEventListener("resize", room); room();

// ---------- something to start with ----------
const ideas = () => { $("#try").replaceChildren(); for (const t of ["Are you there?", "Say something smart", "Tell me a secret"]) { const b = document.createElement("button"); b.type = "button"; b.textContent = t; b.onclick = () => say(t); $("#try").append(b); } }; ideas();

// ---------- you talked: your words stand on the paper first, so that you can correct them or say them again ----------
let soon = 0; function calmly() { clearTimeout(soon); $("#type button").classList.remove("soon"); }      // you touch your words: he waits until you press Send
let spoke = "";                                                            // what the ears wrote: a name you type or correct counts more than one they heard
function check(t) {
  t = t.trim(); const how = $("#after").value; if (!t || free.checked || how === "now") return say(t, false, true);      // hands-free: always at once
  set("checking"); $("#text").value = spoke = t; line.textContent = t; line.classList.remove("gone"); $("#hint").hidden = true; $("#fix").hidden = false; if (how === "wait") return;
  $("#type button").classList.add("soon"); const id = turn; soon = setTimeout(() => { if (id === turn && state === "checking") $("#type").requestSubmit(); }, 3000);
}
for (const e of ["pointerdown", "focus", "input"]) $("#text").addEventListener(e, calmly);
$("#after").value = localStorage.after || "soon"; $("#after").onchange = e => { localStorage.after = e.target.value; };

// ---------- ears ----------
const SR = window.SpeechRecognition || window.webkitSpeechRecognition; let ear, heard = "", heardAt = 0, holding = false, spoken = false;
const voices = () => { const L = []; let top = 0; return v => {             // is this a voice? The room (a fan, a microphone that turns itself up) is the quietest moment of the last second; the voice stands out from it, and is not far below its own loudest part
  L.push(v); if (L.length > 24) L.shift(); const loud = v > Math.max(.006, Math.min(...L) * 2, top * .15); if (loud && v > top) top += (v - top) * .3; return loud; }; };
let offline = null;                                                        // true when this laptop can listen by itself
const laptopEars = () => offline && (!SR || $("#ears").value === "laptop");
async function record() {                                                  // offline ears: record until you let go, or until you stop talking
  const me = ++turn; let stream; line.classList.remove("gone"); line.textContent = "I'm listening."; set("listening");
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); }
  catch { set("idle"); line.textContent = "Please allow the microphone for this page."; return; }
  if (me !== turn) return stream.getTracks().forEach(t => t.stop());
  const rec = new MediaRecorder(stream), bits = [], a = ctx.createAnalyser(), buf = new Float32Array(1024), src = ctx.createMediaStreamSource(stream); src.connect(a); a.fftSize = 1024; let spoke = 0, last = performance.now(); const t0 = last, voice = voices(); spoken = false;
  const watch = setInterval(() => { a.getFloatTimeDomainData(buf); let v = 0; for (const x of buf) v += x * x; const now = performance.now(); v = Math.sqrt(v / 1024); mic = Math.max(mic, v > .01 ? v : 0);
    if (voice(v)) { spoken = ++spoke > 2; last = now; } if (!holding && (spoken ? now - last > 1100 : now - t0 > 7000) || now - t0 > 30000) ear?.stop(); }, 50);
  rec.ondataavailable = e => bits.push(e.data);
  rec.onstop = async () => {
    clearInterval(watch); src.disconnect(); stream.getTracks().forEach(t => t.stop()); ear = null; if (me !== turn) return; if (spoke < 3) return silent("I did not hear anything."); set("thinking"); line.textContent = "\u00a0";
    try { const r = await fetch("/api/hear", { method: "POST", headers: { "Content-Type": "audio/webm" }, body: new Blob(bits) }).then(r => r.json()); if (me !== turn) return; if (r.error) throw new Error(r.error); r.text ? check(r.text) : (set("idle"), line.textContent = "I did not catch that."); }
    catch (e) { if (me === turn) { set("idle"); line.textContent = e.message; } }
  };
  ear = { stop: () => rec.state === "recording" && rec.stop(), abort: () => { turn++; rec.state === "recording" && rec.stop(); } }; rec.start();
}
// hands-free, a real talk. The microphone stays open while the laptop reads what you said so far:
// no words in it = a cough or a knock, he goes on listening. Words = he waits until you are really done, longer when the sentence sounds unfinished. music: the turn of the record that plays; your voice makes it softer, only words stop it
const OPEN = /(?:\b(?:and|but|or|so|because|the|a|an|to|of|with|for|my|your|i|is|are|was|if|when|that|like|um|uh|in|on|at|about)|,|\.\.\.|…|-)\W*$/i;
async function converse(music) {
  const me = music ?? ++turn; let stream; if (!music) { line.classList.remove("gone"); line.textContent = "\u00a0"; set("listening"); }
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); }
  catch { if (!music && me === turn) { set("idle"); line.textContent = "Please allow the microphone for this page."; } return; }
  if (me !== turn || music && !free.checked) return stream.getTracks().forEach(t => t.stop()); guard?.();
  const [level, quit] = hearing(stream), loud = music ? through() : voices(), t0 = performance.now(); let rec, bits, begun, run = 0, last = t0, read = 0, busy = false, words = "", closed = false; spoken = false;
  const fresh = () => { if (rec?.state === "recording") rec.stop(); const mine = bits = []; rec = new MediaRecorder(stream); rec.ondataavailable = e => mine.push(e.data); rec.start(); begun = performance.now(); };
  const end = () => { closed = true; clearInterval(iv); if (rec.state === "recording") rec.stop(); quit(); if (ear === mine) ear = null; if (guard === end) guard = null; };
  const hear = async () => { const B = bits; await new Promise(ok => { rec.addEventListener("dataavailable", ok, { once: true }); rec.requestData(); }); const r = await fetch("/api/hear", { method: "POST", headers: { "Content-Type": "audio/webm" }, body: new Blob(B) }).then(r => r.json()); if (r.error) throw new Error(r.error); return (r.text || "").trim(); };
  const fail = e => { if (closed) return; end(); if (!music && me === turn) { set("idle"); line.textContent = e.message; } };
  const look = async () => {                                               // what did you say so far? The microphone stays open
    const at = last; busy = true; try { const t = await hear(); if (closed || last !== at) return; words = t; read = at; if (!t) { fresh(); spoken = false; run = 0; if (music) radio.disc?.soft(false); } } catch (e) { fail(e); } finally { busy = false; } };
  const send = async () => {                                               // you are done, or you clicked
    if (closed) return; let t = words; if (!spoken) { end(); return silent("I did not hear anything."); }
    if (read !== last) { clearInterval(iv); set("thinking"); line.textContent = "\u00a0"; try { t = await hear(); } catch (e) { return fail(e); } } if (closed) return; end(); if (me !== turn) return; t ? check(t) : (set("idle"), line.textContent = "I did not catch that."); };
  const mine = { stop: send, abort: () => { if (!closed) end(); turn++; } }, iv = setInterval(() => {
    if (me !== turn) return end(); const v = level(), now = performance.now(), is = loud(v), quiet = now - last; if (!music) mic = Math.max(mic, v > .01 ? v : 0); run = is ? run + 1 : Math.max(0, run - 1); if (spoken && !busy && now - begun > 60000) return send();
    if (is && (spoken || run > 3)) { last = now; if (!spoken) { spoken = true; if (music) radio.disc?.soft(true); } return; }
    if (!spoken) { if (!run && now - begun > 3000) fresh(); if (!music && !holding && now - t0 > (nudged ? 90000 : 10000)) { end(); silent("I did not hear anything."); } return; }      // a quiet room: only the last seconds are kept. The first time he asks you something, then he listens for a minute and a half
    if (holding || busy) return; if (quiet > 700 && read !== last) look(); else if (read === last && quiet > (OPEN.test(words) ? 2600 : 1500)) send();
  }, 50);
  fresh(); if (music) { guard = end; return end; } ear = mine; line.textContent = "I'm listening.";
}
function listen() {
  wake(); warm();                                                          // after a quiet time his helpers sleep: they wake up while you talk
  if (state === "listening") return;
  hush(); sound(); turn++;
  if (offline === null && $("#ears").value === "laptop") { const me = turn; return info().catch(() => { offline = false; }).then(() => me === turn && listen()); }      // the page is just open: first ask if the laptop can listen, so that no browser starts a download
  if (laptopEars()) return free.checked ? converse() : record();
  if (!SR) { line.textContent = "I can't hear you in this browser. You can type below."; return set("idle"); }
  heard = ""; spoken = false; let wrong = false, still; ear = new SR(); ear.lang = "en-US"; ear.interimResults = true; ear.continuous = !!holding || free.checked && !/Android/.test(navigator.userAgent); const me = ear, t0 = heardAt || performance.now(); heardAt = 0;
  ear.onresult = e => { if (me !== ear) return; heard = [...e.results].map(r => r[0].transcript).join(" "); line.textContent = heard; mic = .1; spoken = !!heard.trim(); clearTimeout(still); still = setTimeout(() => { if (me === ear && !holding) ear.stop(); }, !free.checked ? 1400 : OPEN.test(heard) ? 2600 : 1700); };      // after a click he notices himself that you are done
  ear.onerror = e => { if (e.error !== "no-speech") wrong = true; if (me === ear && e.error !== "no-speech" && e.error !== "aborted") line.textContent = e.error === "not-allowed" ? "Please allow the microphone for this page." : "I could not hear you (" + e.error + ")."; };
  ear.onend = () => { if (me !== ear) return; ear = null; const t = heard; if (state === "listening") t.trim() ? check(t) : wrong ? (set("idle"), line.classList.remove("gone")) : free.checked && nudged && !holding && performance.now() - t0 < 90000 ? (set("idle"), heardAt = t0, listen()) : silent("I did not hear anything."); };      // hands-free: a quiet moment does not end the talk
  line.classList.remove("gone"); line.textContent = "I'm listening."; set("listening"); try { ear.start(); } catch { set("idle"); }
}
let down = 0;
const press = e => { if (e.button) return; e.preventDefault?.(); keys.down("big"); if (state === "listening") { holding = false; ear?.stop(); return; } holding = e.type; spoken = false; down = Date.now(); listen(); };
const release = () => { keys.up(); if (!holding) return; holding = false; const t = Date.now() - down; if (t > (spoken ? 350 : 1000)) setTimeout(() => ear?.stop(), 250); };   // you held it: letting go sends. A click (also a slow one, before you say anything): he listens until you stop talking, or until you click again
addEventListener("blur", () => { holding = false; }); knob.addEventListener("pointermove", e => { if (!e.buttons && holding === "pointerdown") holding = false; });      // the browser asked for the microphone and swallowed your letting go: then it was a click
box.addEventListener("contextmenu", e => e.preventDefault());      // a long press on a phone opens no menu
knob.addEventListener("pointerdown", e => { knob.setPointerCapture(e.pointerId); press(e); }); knob.addEventListener("pointerup", release); knob.addEventListener("pointercancel", release);
const typing = e => /INPUT|TEXTAREA/.test(e.target.tagName) && e.target.type !== "range" && e.target.type !== "checkbox" || document.querySelector("dialog[open]");
addEventListener("keydown", e => { if (e.code === "Space" && !e.repeat && !typing(e)) press(e); else if (e.code === "Space" && !typing(e)) e.preventDefault(); });
const still = () => { ear?.abort(); ear = null; turn++; hush(); set("idle"); line.classList.remove("gone"); };
addEventListener("keydown", e => { if (e.code === "Escape" && !document.querySelector("dialog[open]") && state !== "idle") { const was = state === "checking"; still(); if (was || !line.textContent.trim()) line.textContent = "Stopped."; } });      // Esc = be quiet
addEventListener("keyup", e => { if (e.code === "Space" && !typing(e)) { e.preventDefault(); release(); } });
$("#text").addEventListener("input", () => { if (radio?.disc || night && night === turn) { turn++; radio.disc ? radio.disc.stop(1.1) : hush(); set("idle"); } });      // you start to type: the music goes away softly
$("#type").onsubmit = e => { e.preventDefault(); const t = $("#text").value; if (!t.trim() && state !== "checking") return; $("#text").value = ""; ear?.abort(); say(t, false, t.trim() === spoke); spoke = ""; };

// ---------- settings ----------
function turnable(id, first, use, done) {                                  // turn it by dragging, with the wheel or with the arrow keys; two clicks put it back
  const k = $("#" + id), mark = k.parentElement.querySelector(".mark"), grips = k.parentElement.querySelectorAll(".grip"); let grab = null, shown = null, last = 0;
  const put = v => { k.value = v; k.dispatchEvent(new Event("input")); }, spin = now => {      // it glides to its place. The edge has 13 ribs: a rib moves into the place of the next one while a second copy takes over, so it turns on and on and the light stays at the top left
    const to = (k.value - 50) * 2.7; shown = shown === null || calm ? to : to + (shown - to) * Math.exp(-Math.min(50, now - last) / 55); if (Math.abs(to - shown) < .05) shown = to; last = now;
    const rib = 360 / 13, t = ((shown / rib) % 1 + 1) % 1; mark.style.transform = `rotate(${shown}deg)`; grips.forEach((g, n) => { g.style.transform = `rotate(${(t - n) * rib}deg)`; g.style.opacity = Math.min(1, 2 * (n ? t : 1 - t)); }); if (shown !== to) requestAnimationFrame(spin); else last = 0;
  }, look = () => { if (shown === null) spin(0); else if (!last) { last = performance.now(); requestAnimationFrame(spin); } k.title = `${k.getAttribute("aria-label")} ${k.value}%`; };
  k.value = localStorage[id] ?? first; look(); k.oninput = () => { localStorage[id] = k.value; look(); if (radio) use(k.value / 100); }; if (done) k.onchange = done;
  k.addEventListener("pointerdown", e => { e.preventDefault(); k.focus({ focusVisible: false }); grab = [e.clientY, e.clientX, +k.value]; k.setPointerCapture(e.pointerId); });
  k.addEventListener("pointermove", e => { if (grab) put(grab[2] + (grab[0] - e.clientY + e.clientX - grab[1]) * .6); });
  for (const n of ["pointerup", "pointercancel"]) k.addEventListener(n, () => { if (grab) { const was = grab[2]; grab = null; if (+k.value !== was) k.dispatchEvent(new Event("change")); } });
  k.addEventListener("wheel", e => { e.preventDefault(); put(+k.value - Math.sign(e.deltaY) * 5); }, { passive: false }); k.addEventListener("dblclick", () => put(first));
}
turnable("volume", 75, v => { radio.volume = v; });
{ const n = $("#noise"); n.value = localStorage.noise ?? 50; n.oninput = () => { localStorage.noise = n.value; if (radio) radio.noise = n.value / 100; }; n.onchange = () => { if (state === "idle") { sound(); radio.tune(ctx.currentTime + 0.05, 0.6, 1); } }; }      // let go, and you hear how it sounds
free.checked = localStorage.free === "1"; free.onchange = () => { localStorage.free = free.checked ? "1" : "0"; if (!free.checked) { guard?.(); if (state === "listening" && !holding) { still(); line.textContent = "\u00a0"; } } else if (radio?.disc) doorman(turn); };      // off is off: also the microphone that listens through the music
$("#keys").checked = !keys.quiet(); keys.start(sound, () => +$("#volume").value);      // the sounds of the controls (keys.js)
$("#more").checked = localStorage.talks !== "0"; $("#more").onchange = e => { localStorage.talks = e.target.checked ? "1" : "0"; };
function space(r) {                                                         // the offline brain sees only so much of a talk: how full that is. About 23 seconds for a question and its answer, measured in real talks
  $("#room-left")?.remove(); if (!r) return; const e = document.createElement("span"), m = Math.round(r.left * 23 / 60); e.id = "room-left"; e.textContent = ` · memory ${r.full}%`;
  e.title = `So much of its memory this talk takes. ${r.left ? `About ${r.left} more question${r.left > 1 ? "s" : ""} fit${r.left > 1 ? "" : "s"}${m > 1 ? `, ${m} minutes` : ""}. ` : ""}Then the oldest part goes by itself, and the talk goes on. What you say about yourself stays.`; $("#info").append(e);
}
async function info(note) {
  const s = await fetch("/api/status").then(r => r.json()); if (s.guest) guest(s); faint = s.faint?.[0] ? s.faint : []; $("#info").textContent = (note || `${s.clips} clips${s.words ? ` and ${s.words} words` : ""}${s.verified ? ` · ${s.verified} checked` : " · not checked yet"} · ${s.guest ? "you are Static's guest" : s.key || s.model === "offline" ? s.models[s.model].name + (s.model === "offline" ? ", " + EFFORT[s.effort] : "") : Object.values(s.brains).includes(0) ? "Offline" : "simple brain"}`); space(note ? null : s.room);
  const n = x => x.toLocaleString("en-US"); $("#crate").textContent = `${n(s.clips)} clips, ${n(s.words)} words`; offline = s.ears; $("#ears").disabled = !s.ears; if (s.guest) return s;
  $("#standin").hidden = !s.standin; $("#voice").checked = s.voice;          // the stand-in voice for missing words: only when this computer can make it
  if (document.activeElement !== $("#model") && document.activeElement !== $("#effort") && $("#get").hidden) brains(s); if (s.get.name && !fetching) coming();
  if (s.key) { $("#keyhead").textContent = "Gemini key"; $("#keytext").textContent = "Your key is saved on this computer. Paste a new one only if you want to change it."; } return s;
}
const chrome = /Chrome\//.test(navigator.userAgent) && (navigator.userAgentData?.brands || []).some(b => /Google Chrome|Microsoft Edge/.test(b.brand));      // other browsers have weak ears of their own, or want to download some first: there the laptop listens
if (!chrome) $("#ears").options[0].text = "The browser (may need a download)";
$("#ears").value = localStorage.ears || (chrome ? "chrome" : "laptop"); const warm = () => { if ($("#ears").value === "laptop") fetch("/api/warm/ears", { method: "POST" }).catch(() => {}); }; warm();
$("#ears").onchange = e => { localStorage.ears = e.target.value; warm(); };
const EFFORT = { qwen: "Qwen 3.5", gemma: "Gemma 4", minimal: "Minimal, fastest", low: "Low", medium: "Medium", high: "High", xhigh: "Very high, slowest" };
let known, fetching = false;                                                // what the server said last; is an offline brain on its way?
function brains(s, pick = s.get.name ? { model: "offline", effort: s.get.name } : s) {
  const m = s.models[pick.model], off = pick.model === "offline"; known = s;
  $("#model").replaceChildren(...Object.entries(s.models).map(([id, m]) => new Option(m.name, id, false, id === pick.model)));
  $("#effort").replaceChildren(...m.effort.map(e => new Option(EFFORT[e], e, false, e === pick.effort))); $("#effort").disabled = m.effort.length < 2; $("#effort").setAttribute("aria-label", off ? "Which offline brain" : "Effort");
  const name = $("#effort").value, gb = off ? s.brains[name] : 0, now = off && s.get.name === name, b = $("#get"); b.hidden = !gb && !now; b.textContent = now ? "Stop" : "Download";
  $("#about").textContent = now ? s.get.part < 100 ? `${EFFORT[name]} is coming: ${s.get.part}% of ${s.get.gb}\u00a0GB.` : `${EFFORT[name]} is nearly ready…` : gb ? `Not on this computer yet. ${gb}\u00a0GB, only once.` : gb === null ? "There is no offline brain for this kind of computer." : m.about + (off ? "." : ". Higher effort means a longer wait.");
}
$("#voice").onchange = async e => { try { await post("/api/settings", { voice: e.target.checked }); } catch (x) { $("#msg").textContent = x.message; e.target.checked = !e.target.checked; } };
$("#model").onchange = $("#effort").onchange = async () => {
  const model = $("#model").value; let effort = $("#effort").value; $("#msg").textContent = ""; if (model === "offline" && !(effort in known.brains)) effort = known.small;
  if (model === "offline" && known.brains[effort] !== 0) return brains(known, { model, effort });      // first the Download button, Static keeps the brain that works
  try { const s = await post("/api/settings", { model, effort }); brains(s, s); info(); wake(); } catch (x) { $("#msg").textContent = x.message; } };
async function coming() {                                                  // an offline brain is on its way: how far is it?
  fetching = true; let name;
  try { for (;;) { const g = await fetch("/api/brain").then(r => r.json()); known.get = g; if (!g.name) { const s = await fetch("/api/status").then(r => r.json()); brains(s, g.error || s.brains[name] ? { model: "offline", effort: name } : s); $("#msg").textContent = g.error || (s.brains[name] === 0 ? `${EFFORT[name]} is ready. Static thinks without the internet now.` : ""); break; }
    name = g.name; if ($("#effort").value === name) brains(known); await new Promise(r => setTimeout(r, 1000)); } } catch (x) { $("#msg").textContent = x.message; } fetching = false; info(); }
$("#get").onclick = async () => { const name = $("#effort").value; $("#msg").textContent = ""; try { known.get = await post("/api/brain", known.get.name === name ? { stop: true } : { get: name }); if (!fetching) coming(); } catch (x) { $("#msg").textContent = x.message; } };
$("#setup").addEventListener("close", () => { if (known) brains(known); });      // a brain you only looked at is not the one that answers
const knows = async d => { try { const L = (d ? await post("/api/you", d) : await fetch("/api/you").then(r => r.json())).lines, p = $("#you"); p.textContent = L.length ? L.slice(-2).reverse().join(" ") + (L.length > 2 ? ` And ${L.length - 2} more.` : "") : "Nothing yet. Say your name, or what you do."; p.title = L.join("\n"); $("#forget").hidden = !L.length; } catch { } };      // what lasts about you, also after Reset
$("#forget").onclick = () => knows({ forget: true }).then(() => info());
const SOUND = /\.(mp3|ogg|oga|opus|wav|flac|m4a|aac|wma|mp4|webm)$/i;
async function feeding(was) {                                              // new recordings: a folder goes in, checked clips come out (feed.py)
  try { const s = await fetch("/api/feed").then(r => r.json()); $("#feedtext").textContent = s.line || "A folder of old shows. Only clear lines stay."; $("#feed").textContent = s.on ? "Stop" : "Choose"; if (s.on) setTimeout(feeding, 2000, true); else if (was) setTimeout(info, 12000); } catch { }
}
$("#feed").onclick = async () => { if ($("#feed").textContent !== "Stop") return $("#folder").click(); try { await post("/api/feed", {}); feeding(); } catch { } };
$("#folder").onchange = async e => {
  const all = [...e.target.files].filter(f => SOUND.test(f.name)); e.target.value = ""; if (!all.length) { $("#feedtext").textContent = "There are no recordings in this folder."; return; } $("#feed").disabled = true;
  try { for (const [n, f] of all.entries()) { $("#feedtext").textContent = `Copying ${n + 1} of ${all.length}…`; const r = await fetch("/api/feed/file", { method: "POST", headers: { "X-Path": encodeURIComponent(f.webkitRelativePath || f.name) }, body: f }); if (!r.ok) throw new Error((await r.json()).error); }
    await post("/api/feed", { go: true }); feeding(); } catch (x) { $("#feedtext").textContent = x.message; } $("#feed").disabled = false;
};
function guest() { if (document.body.classList.contains("guest")) return; for (const f of ["dial.json", "dial.ogg"]) fetch("snd/" + f).then(r => r.arrayBuffer()).catch(() => {});      // his tuning sounds come while the guest still reads, not after the first tap
  document.body.classList.add("guest"); OFF.idle = "Ready"; if (state === "idle" && !aired) named(OFF.idle); $("#ears").options[1].text = "Static himself (a little slower)"; }      // somebody of the family: no key, no settings of the owner
async function family(d) {                                                 // the link for the family: on, off, copy
  const b = $("#famon"), l = $("#famlink"), t = $("#famtext"); b.disabled = true; if (d) t.textContent = d.on ? "I am making a link, this takes about ten seconds…" : "Turning it off…";
  try { const s = d ? await post("/api/family", d) : await fetch("/api/family").then(r => r.json()); l.value = s.link; l.hidden = $("#famcopy").hidden = !s.link; b.textContent = s.link ? "Turn off" : "Turn on"; b.disabled = !s.there;
    t.textContent = s.link ? `Send this link to your family. It works while this laptop is on. They had ${s.today} of ${s.most} answers today.` : s.there ? "The people you send this link to can talk to Static on their own phone." : "The link program is not on this laptop."; }
  catch (e) { t.textContent = e.message; b.disabled = false; }
}
$("#famon").onclick = () => family({ on: !$("#famlink").value }); $("#famlink").onfocus = e => e.target.select();
$("#famcopy").onclick = async () => { const l = $("#famlink"); try { await navigator.clipboard.writeText(l.value); } catch { l.select(); document.execCommand("copy"); } $("#famcopy").textContent = "Copied"; setTimeout(() => { $("#famcopy").textContent = "Copy"; }, 1600); };
const unfold = d => { clearTimeout(d.gone); d.classList.remove("out"); if (!d.open) d.showModal(); d.scrollTop = 0; d.focus(); };      // always from the top, also on a small screen
const fold = d => { if (!d.open) return; clearTimeout(d.gone); const shut = () => { d.close(); d.classList.remove("out"); }; if (calm || d.classList.contains("out")) return shut(); d.classList.add("out"); d.gone = setTimeout(shut, 190); };      // a soft fade with a little zoom, in and out. A second time closes it at once
// a scroll bar like the drawings, on a phone or in a small window: a thin ink line with a yellow slider. The mouse can pull it
for (const d of [$("#setup"), $("#how")]) {
  const bar = document.createElement("div"), b = document.createElement("i"); bar.className = "slidebar"; bar.setAttribute("aria-hidden", "true"); bar.append(b); let from = null;
  const lay = () => { const see = d.clientHeight, all = d.scrollHeight, long = see - 24, h = 46; bar.hidden = all - see < 2; bar.style.setProperty("--long", long + "px"); b.style.height = h + "px"; b.style.transform = `translateY(${(long - h) * d.scrollTop / Math.max(1, all - see)}px)`; bar.pull = (all - see) / Math.max(1, long - h); };
  const seen = new ResizeObserver(lay); for (const e of [d, ...d.children]) seen.observe(e); d.addEventListener("scroll", lay, { passive: true }); d.prepend(bar);
  b.onpointerdown = e => { from = [e.clientY, d.scrollTop]; b.setPointerCapture(e.pointerId); e.preventDefault(); }; b.onpointermove = e => { if (from) d.scrollTop = from[1] + (e.clientY - from[0]) * bar.pull; }; b.onpointerup = b.onpointercancel = () => { from = null; };
}
const setup = () => { unfold($("#setup")); if (!document.body.classList.contains("guest")) { family(); knows(); if (!$("#feed").disabled) feeding(); } }; $("#open").onclick = setup; $("#close").onclick = () => fold($("#setup"));
$("#keyform").onsubmit = async e => { e.preventDefault(); $("#msg").textContent = "Trying the key…"; try { await post("/api/key", { key: $("#key").value }); $("#key").value = ""; $("#msg").textContent = "It works. Static's brain is on."; info(); } catch (x) { $("#msg").textContent = x.message; } };
$("#ask").onclick = () => unfold($("#how")); $("#gotit").onclick = () => fold($("#how")); for (const d of [$("#setup"), $("#how"), $("#over")]) d.addEventListener("cancel", e => { e.preventDefault(); fold(d); });      // Esc
const GITHUB = "https://github.com/marceloflix/Talk-To-Static";
$("#github").onclick = () => GITHUB ? open(GITHUB, "_blank", "noopener") : notice("The GitHub page is not published yet.");
const film = $("#film video"); $("#trailer").onclick = () => { const was = state; still(); if (was !== "idle" && !line.textContent.trim()) line.textContent = "Say hello."; $("#film").showModal(); film.currentTime = 0; film.play().catch(() => {}); }; $("#film").addEventListener("close", () => film.pause()); $("#cut").onclick = () => $("#film").close();
for (const d of document.querySelectorAll("dialog")) d.addEventListener("click", e => { const r = d.getBoundingClientRect(); if (e.target === d && (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)) d.id === "film" ? d.close() : fold(d); });      // a click beside the paper closes it
if (location.hash === "#setup") setup(); else if (location.hash === "#how") unfold($("#how"));
const over = $("#over"), also = $("#also");
$("#reset").onclick = async () => {                                          // first a small paper that asks. What lasts about you stays, unless you tick it
  const L = document.body.classList.contains("guest") ? [] : (await Promise.race([fetch("/api/you").then(r => r.json()), new Promise(ok => setTimeout(ok, 400, {}))]).catch(() => ({}))).lines || [];
  also.firstChild.checked = false; also.hidden = !L.length; if (L.length) also.querySelector("small").textContent = `“${L.at(-1)}”` + (L.length > 1 ? ` and ${L.length - 1} more` : ""); if (!over.open) unfold(over);
};
$("#no").onclick = () => fold(over); $("#yes").onclick = () => { fold(over); again(!also.hidden && also.firstChild.checked); };
async function again(all) {                                                  // start over: the paper is empty, Static forgets the talk, and the helpers on this laptop start fresh
  ear?.abort(); ear = null; turn++; hush(); aired = null; set("idle"); nudged = true; log.replaceChildren(); untag(); ideas(); line.classList.remove("gone"); line.textContent = "Say hello."; $("#hint").hidden = false; goal = -60; sound(); radio.tune(ctx.currentTime + 0.05, 0.5, 0.6);
  try { await post("/api/reset", {}); if (all) await post("/api/you", {}); info(); } catch (e) { line.textContent = e.message; }
}
const wake = () => fetch("/api/warm/brain", { method: "POST" }).catch(() => {});      // the offline brain needs a few seconds to wake up; the others ignore this
$("#text").addEventListener("focus", wake); wake(); info(); window.bee = { say, silent, listen, space, disc: () => !!radio?.disc, look: (s, text, clip) => { set(s); shown = s === "playing" ? .09 : 0; if (text) line.textContent = text; if (clip) { air(...brief(clip.show)); goal = pos = station(clip); } $("#hint").hidden = s !== "idle"; }, add, get state() { return state; } };

// ---------- the four screws ----------
const screws = [...document.querySelectorAll(".screw")], loose = s => s.classList.contains("loose"), tighten = () => screws.forEach(s => s.classList.remove("loose"));
for (const s of screws) s.addEventListener("click", async () => {
  if (box.classList.contains("open") || loose(s)) return; s.classList.add("loose");      // the same screw twice does no harm
  const all = screws.every(loose), late = all && setTimeout(tighten, 15000), inside = await import("./inside.js").catch(() => null); if (!inside) return tighten(); if (!all) return inside.ready(box);
  if (await inside.open(box)) { clearTimeout(late); tighten(); } });
const harmless = e => e.type === "pointerdown" ? box.contains(e.target) && !e.target.closest("button, input, label, a") : e.type === "keydown" && e.key?.length > 1;      // a miss on the paint, or Shift
const other = e => { if (!screws.every(loose) && !harmless(e)) tighten(); };      // one screw after the other: something else in between, and they turn back
for (const n of ["pointerdown", "keydown", "blur"]) addEventListener(n, other, true); document.addEventListener("visibilitychange", other);
