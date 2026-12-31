// The living room behind Static: the light in the air, and dust that shines only where the light falls (from the film, film/video/film.js). The day itself is in style.css.
// A small picture does it: half as sharp as the screen, 20 times a second. The light of the day (style.css) moves with the same 20 pictures: by itself the browser would draw the whole window again as often as the screen can, on the graphics card that the offline brain needs. It stands still when the page is hidden, or when the computer asks for less movement.
const $ = s => document.querySelector(s), room = $("#room"), back = $("#room .back"), wall = $(".wall"), SHADE = 2205, CURTAIN = 366, cv = $("#air"), g = cv.getContext("2d"), LONG = 300, W = 160, H = 100, calm = matchMedia("(prefers-reduced-motion: reduce)");
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v)), soft = k => { k = clamp(k); return k * k * (3 - 2 * k); }, step = (p, q, v) => soft((v - p) / (q - p));

// the day begins with the time on your clock: sun until 3 PM, clouds, the lamp at 5:30 PM, evening at 7 PM, the moon after 11 PM. From there it goes on slowly
const clock = new Date(), hour = clock.getHours() + clock.getMinutes() / 60, asked = new URLSearchParams(location.search).get("day");      // ?day=0.6 begins in the evening (for a test)
const begin = asked !== null ? +asked || 0 : hour < 6 || hour >= 23 ? .79 : hour < 15 ? .03 : hour < 17.5 ? .28 : hour < 19 ? .385 : .55, born = performance.now() - begin * LONG * 1000; document.documentElement.style.setProperty("--since", `${-begin * LONG}s`);
const light = p => ({ sun: p < .5 ? 1 - step(.17, .27, p) : step(.92, 1, p), moon: step(.73, .8, p) * (1 - step(.9, .97, p)), lamp: step(.37, .382, p) * (.55 + .45 * step(.46, .55, p)) * (1 - step(.7, .78, p)) });

// where the window and the lamp are. The numbers are places in the room of the film (its wall: 2800 wide, 726 high)
const PANES = [[.455, .535], [.555, .64], [.70, .785], [.805, .885]], LAMP = [1784, 165, 330], N = W * H, angle = new Float32Array(N), far = new Float32Array(N), glow = new Float32Array(N), lit = new Float32Array(N), ray = new Float32Array(512), small = document.createElement("canvas"), sg = small.getContext("2d"); small.width = W; small.height = H; const pic = sg.createImageData(W, H);
let wide = 0, high = 0, table = 0, seen = "";
function measure() {
  const w = room.clientWidth, h = room.clientHeight, y = back.offsetHeight - 1, words = Math.min(w, wall.offsetLeft + wall.offsetWidth + 10), k = [w, h, y, words].join(); if (k === seen || !w) return; seen = k; wide = w; high = h; table = y; cv.width = Math.ceil(w / 2); cv.height = Math.ceil(h / 2);
  let s = Math.max((y + 1) / 726, w / 2800), left = (w - 2800 * s) / 2; if (left + SHADE * s < words) { s = Math.max(s, words / SHADE, (w - words) / (2800 - SHADE), (words - wall.offsetLeft) / (SHADE - CURTAIN)); left = words - SHADE * s; }      // his words never stand on the lamp or on the white curtain: in a small window these move to the side, and only their light stays
  for (const [n, v] of [["--wallx", left + "px"], ["--wallw", 2800 * s + "px auto"], ["--lampx", Math.min(102, (left + 2386 * s) / w * 100).toFixed(1) + "%"]]) room.style.setProperty(n, v);
  for (let j = 0, i = 0; j < H; j++) for (let c = 0; c < W; c++, i++) { const x = (((c + .5) / W * w - left) / s) * .957 - 500, v = (((j + .5) / H * h - y) / s + 976) * .957 - 185, dx = Math.abs(x - LAMP[0]), dn = v - LAMP[2], up = LAMP[1] - v;
    angle[i] = Math.atan2(v + 1050, x + 1100); far[i] = Math.exp(-Math.max(0, Math.hypot(x + 1100, v + 1050) - 1500) / 1500) * (1 - .45 * step(735, 900, v));
    glow[i] = dn > 0 ? step(1, .35, dx / (.78 * dn + 118)) * Math.exp(-dn / 330) * step(0, 26, dn) : up > 0 ? .8 * step(1, .3, dx / (.62 * up + 72)) * Math.exp(-up / 210) * step(0, 20, up) : 0; }
}
let q = 99; const R = () => (q = q * 16807 % 2147483647) / 2147483647, DUST = Array.from({ length: 260 }, (_, i) => ({ x: R(), y: R(), u: (R() - .35) * 15, v: (R() - .6) * 9, p: R() * 6.3, s: .25 + R() * .5, w: 1.1 + R() * 2.6, r: i < 9 ? 3 + 3.5 * R() : .65 + .8 * R() ** 2, o: i < 9 ? .12 + .12 * R() : .5 + .5 * R() }));
function draw(t, p) {
  measure(); if (!wide) return; const { sun, moon, lamp } = light(p), main = sun * (.93 + .07 * Math.sin(t * .9)) + .62 * moon, M = moon > sun ? [150, 184, 255] : [255, 232, 186], P = pic.data;
  for (let i = 0; i < 512; i++) { const a = .3 + .85 * i / 511; let m = 0; for (const [b, c] of PANES) m = Math.max(m, soft((a - b + .012) / .03) * soft((c - a + .012) / .03)); ray[i] = m * (.3 + .7 * (.5 + .5 * (.5 * Math.sin(a * 58 + t * .34) + .3 * Math.sin(a * 101 - t * .27 + 1.3) + .2 * Math.sin(a * 190 + t * .41 + 4)))); }      // the leaves outside move slowly through the light
  for (let i = 0; i < N; i++) { const b = main > .004 ? ray[clamp((angle[i] - .3) / .85 * 511, 0, 511) | 0] * far[i] * main : 0, l = glow[i] * lamp, e = b * .2 + l * .13, k = i * 4, u = e > .001 ? b * .2 / e : 0; lit[i] = Math.min(1, b + l); P[k] = M[0] * u + 255 * (1 - u); P[k + 1] = M[1] * u + 196 * (1 - u); P[k + 2] = M[2] * u + 118 * (1 - u); P[k + 3] = e * 255 + R(); }
  sg.putImageData(pic, 0, 0); g.clearRect(0, 0, cv.width, cv.height); g.globalAlpha = 1; g.imageSmoothingQuality = "high"; g.drawImage(small, 0, 0, cv.width, cv.height); g.fillStyle = moon > .5 ? "#d5e2ff" : lamp > .5 ? "#ffe3b4" : "#fff3d6";
  for (const d of DUST) { const x = (((d.x * wide + d.u * t + 16 * Math.sin(t * d.s + d.p) + 7 * Math.sin(t * d.s * 2.3 + d.p * 3)) % wide) + wide) % wide, y = (((d.y * high + d.v * t + 12 * Math.sin(t * d.s * .8 + d.p * 2) + 5 * Math.sin(t * d.s * 2.9 + d.p)) % high) + high) % high, near = lit[Math.min(H - 1, y / high * H | 0) * W + Math.min(W - 1, x / wide * W | 0)], a = d.o * (.07 + .93 * Math.min(1, near * 3)) * (.7 + .3 * Math.sin(t * d.w + d.p * 5)) * clamp(Math.min(x, wide - x, y, high - y) / 40); if (a < .012) continue; g.globalAlpha = a; g.beginPath(); g.arc(x / 2, y / 2, d.r, 0, 7); g.fill(); }
}
let paced = null; function pace(now) {      // the animations of the day stand still, and go on one step with every picture
  if (!paced || !paced.length) { paced = (document.getAnimations?.() || []).filter(a => a.animationName && a.effect?.target?.closest?.("#room, .dusk")).map(a => { a.pause(); return [a, a.currentTime ?? 0, now]; }); return; }
  for (const [a, from, at] of paced) a.currentTime = from + now - at;
}
let last = 0, film; const day = () => { film ||= $("#room .at-night").getAnimations?.()[0]; return film?.effect.getComputedTiming().progress ?? ((performance.now() - born) / 1000 / LONG) % 1; };      // the time of the wall itself: they always go together
(function go(now = 0) { if (now - last > 45 || !last) { last = now || 1; if (!calm.matches) pace(performance.now()); draw(calm.matches ? 0 : performance.now() / 1000, calm.matches ? 0 : day()); } if (!calm.matches) requestAnimationFrame(go); })(); if (calm.matches) new ResizeObserver(() => draw(0, 0)).observe(back);
