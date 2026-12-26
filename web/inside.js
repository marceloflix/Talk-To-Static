// What happens when all four screws are loose: the front swings open like in the film, the paper people dance, a sign says "Hello!", and it closes again as if nothing had happened. About 5 seconds. Pictures: tools/make_inside.py
const IMG = "img/inside/", clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), soft = x => { x = clamp(x); return x * x * (3 - 2 * x); }, pop = x => { x = clamp(x) - 1; return 1 + 2.9 * x ** 3 + 1.9 * x ** 2; };      // pop: a little too far, then back
// who, where on the stage (0..1), where the feet are, how tall (parts of the height), and what he does. The three at a microphone sing and stand still
const LYING = [[1, .365, .775, .4, "sneak"], [6, .553, .775, .4, "twist"], [8, .085, .985, .585, "play"], [2, .265, .985, .585, ""], [7, .46, .985, .585, "swing"], [3, .65, .985, .6, ""], [5, .8, .985, .585, "moon"], [4, .925, .985, .585, ""]];
const UPRIGHT = [[8, .14, .488, .3, "play"], [2, .375, .488, .3, ""], [1, .62, .488, .3, "sneak"], [3, .86, .488, .305, ""], [7, .14, .988, .3, "swing"], [4, .375, .988, .3, ""], [5, .635, .988, .3, "moon"], [6, .865, .988, .3, "twist"]];
const T = { door: 950, light: 350, people: 640, sign: 1250, away: 4250, close: 4400, end: 5400 }, BEAT = 440;
let got;
const load = f => { const i = new Image(); i.src = IMG + f; return i.decode().then(() => i); };
export const ready = box => got ??= Promise.all([1, 2, 3, 4, 5, 6, 7, 8].map(k => load(`p${k}.webp`)).concat(["sign", "door", upright(box) ? "back_up" : "back"].map(f => load(f + ".webp")))).catch(e => { got = null; throw e; });
const upright = box => box.offsetHeight > box.offsetWidth;
// how somebody dances: for this moment (b: beats since the start, r: how much, 0..1) and this height (v: 0 the feet, 1 the hat) how far he leans to the side, and for the whole body: x a step, y a jump, down the knees, turn 1..-1 seen from the other side
const wave = (b, k = 0) => Math.sin(Math.PI * (b + k)), dip = b => .5 - .5 * Math.cos(2 * Math.PI * b), belly = v => Math.sin(Math.PI * clamp(v / .92)) ** 1.3;
const DANCE = {
  swing: (b, v) => ({ lean: .115 * wave(b) * belly(v) - .075 * wave(b, -.18) * v * v, x: .05 * wave(b, .5), down: .06 * dip(b), turn: b > 3.4 && b < 4.9 ? Math.cos(2 * Math.PI * soft((b - 3.4) / 1.5)) : 1 }),
  play: (b, v) => ({ lean: .15 * wave(b / 2) * v + .05 * wave(b, .3) * belly(v), down: .075 * dip(b), x: -.03 * wave(b / 2) }),
  twist: (b, v) => ({ lean: .085 * wave(b) * belly(v) - .05 * wave(b, -.25) * v, down: .1 * dip(b / 2), x: .05 * wave(b / 2), y: .05 * dip(b) }),
  sneak: (b, v) => { const f = Math.floor(b / 2) % 2 ? -1 : 1, k = soft((b % 2) / .35); return { lean: .06 * wave(b, .5) * belly(v) + .06 * wave(b) * v, x: .15 * wave(b / 2, .25), down: .07 * dip(b), turn: b < 2 ? 1 : f * (2 * k - 1) }; },
  moon: (b, v) => { const k = (b / 2.2) % 1, h = 4 * k * (1 - k); return { y: .2 * h, lean: .1 * wave(b / 2.2) * v - .06 * wave(b / 1.1) * belly(v), x: .07 * wave(b / 2.2, .5), down: .09 * Math.max(0, 1 - h * 4) }; },
  "": (b, v) => ({ lean: .006 * wave(b / 2) * v }),
};
export async function open(box) {
  try { await ready(box); } catch { return true; }
  if (box.classList.contains("open")) return false;
  const front = box.querySelector(".front"), calm = matchMedia("(prefers-reduced-motion: reduce)").matches, make = (html, before) => { const t = document.createElement("template"); t.innerHTML = html; const e = t.content.firstElementChild; front[before ? "before" : "after"](e); return e; };
  const behind = make(`<div class="behind" aria-hidden="true">${box.querySelector(".body").parentElement.outerHTML}<div class="deep"><i class="back"></i><i class="dark"></i><i class="tubes"></i><canvas></canvas><div class="hello">Hello!</div><i class="edge"></i></div></div>`, true), leaf = make(`<div class="leaf" aria-hidden="true"><i></i></div>`);
  const $ = s => behind.querySelector(s), stage = $("canvas"), g = stage.getContext("2d"), dark = $(".dark"), tubes = $(".tubes"), sign = $(".hello"), people = await ready(box), all = [];
  box.classList.add("open"); const wide = 100 - 2 * parseFloat(getComputedStyle(box).getPropertyValue("--hinge"));
  // the front and its back side swing as one
  const swing = (el, flip) => { const at = a => ({ transform: `rotateY(${a}deg)${flip ? ` translateX(${wide}%) rotateY(180deg)` : ""}` }), far = -124; return el.animate(calm ? [{ opacity: flip ? 0 : 1 }, { opacity: 0, offset: .1 }, { opacity: 0, offset: .9 }, { opacity: flip ? 0 : 1 }] : [{ ...at(0), easing: "cubic-bezier(.6, 0, .2, 1)" }, { ...at(far), offset: T.door / T.end }, { ...at(far), offset: T.close / T.end, easing: "cubic-bezier(.65, 0, .25, 1)" }, at(0)], { duration: T.end, fill: "both" }); };
  all.push(swing(front), swing(leaf, true));
  // the sign drops on its two ropes, swings a little, and goes up again
  const s = (ms, y, r, easing) => ({ offset: ms / T.end, transform: `translateY(${y}%) rotate(${r}deg)`, ...(easing ? { easing } : {}) }), io = "ease-in-out";
  all.push(sign.animate([s(0, -135, 0), s(T.sign, -135, 0, "cubic-bezier(.3, 0, .5, 1)"), s(T.sign + 300, 5, 0, "ease-out"), s(T.sign + 430, 0, 2.4, io), s(T.sign + 800, 0, -1.7, io), s(T.sign + 1250, 0, 1.1, io), s(T.sign + 1750, 0, -.7, io), s(T.sign + 2300, 0, .3, io), s(T.away, 0, 0, "cubic-bezier(.5, 0, .8, .4)"), s(T.away + 330, -135, 0), s(T.end, -135, 0)], { duration: T.end, fill: "both" }));
  const clock = all[0], WHO = upright(box) ? UPRIGHT : LYING;
  const draw = () => {
    const t = +clock.currentTime || 0, W = stage.clientWidth, H = stage.clientHeight, d = Math.min(2, devicePixelRatio || 1); if (stage.width !== Math.round(W * d) || stage.height !== Math.round(H * d)) { stage.width = Math.round(W * d); stage.height = Math.round(H * d); }
    dark.style.opacity = (.95 - .87 * soft((t - T.light) / 700) + .87 * soft((t - T.close - 250) / 600)).toFixed(3); const on = soft((t - T.light - 150) / 600) * (1 - soft((t - T.close - 100) / 500)); tubes.style.opacity = (on * (.62 + .12 * Math.sin(t / 32) * Math.sin(t / 137) + .14 * dip(t / BEAT))).toFixed(3);
    g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, W, H);
    WHO.forEach(([k, x, y, z, how], i) => {
      const img = people[k - 1], up = pop((t - T.people - 75 * i) / 420) * (1 - soft((t - T.away - 30 * i) / 260)); if (up <= .01) return;      // like in a pop-up book: he stands up, and lies down again at the end
      const h = z * H, w = h * img.width / img.height, b = Math.max(0, t - T.people - 200) / BEAT + i * .5, r = calm ? 0 : soft((t - T.people - 75 * i - 300) / 400) * (1 - soft((t - T.away + 150) / 250)), dance = DANCE[how], P = dance(b, 0), X = x * W + (P.x || 0) * r * h, jump = (P.y || 0) * r * h, down = (P.down || 0) * r, turn = 1 + ((P.turn ?? 1) - 1) * r, thin = Math.sign(turn || 1) * Math.max(.06, Math.abs(turn));
      const Y = y * H, sh = g.createRadialGradient(0, 0, 0, 0, 0, 1); sh.addColorStop(0, `rgba(0,0,0,${(.72 * Math.min(1, up) * (1 - 2.4 * jump / h)).toFixed(3)})`); sh.addColorStop(1, "rgba(0,0,0,0)"); g.save(); g.translate(X, Y - h * .004); g.scale(w * .5, h * .022); g.fillStyle = sh; g.beginPath(); g.arc(0, 0, 1, 0, 7); g.fill(); g.restore();
      const n = Math.max(24, Math.min(170, Math.round(h * d / 2))), KNEE = .42, high = v => (v < KNEE ? v * (1 - down / KNEE) : v - down) * h * up; g.save(); g.translate(X, Y - jump); g.scale(thin, 1);      // line by line from the feet to the hat, each line a little further to the side: the paper bends. The knees take the bounce
      for (let j = 0; j < n; j++) { const v0 = j / n, v1 = (j + 1) / n, a = high(v1), e = high(v0), lean = dance(b, (v0 + v1) / 2).lean * r * h; g.drawImage(img, 0, (1 - v1) * img.height, img.width, img.height / n, lean - w / 2, -a, w, a - e + .7); }
      g.restore(); }); };
  let run = true; const loop = () => { if (!run) return; draw(); requestAnimationFrame(loop); }; loop();
  await Promise.race([clock.finished, new Promise(r => setTimeout(r, T.end + 1500))]).catch(() => {}); run = false; box.classList.remove("open"); all.forEach(a => a.cancel()); behind.remove(); leaf.remove(); return true;
}
