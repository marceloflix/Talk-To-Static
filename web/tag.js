// Where a line comes from: a small paper tag at the sentence, or at one piece of a sentence that Static glued together.
// The show, the episode with its year, and two places to look: the show in Wikipedia, and the whole recording at the Internet Archive.
const tag = document.createElement("div"); tag.id = "from"; tag.hidden = true; tag.setAttribute("role", "tooltip"); let at = null, clock = 0;
const later = (f, ms) => { clearTimeout(clock); clock = setTimeout(f, ms); };
export const untag = () => { clearTimeout(clock); tag.hidden = true; at?.removeAttribute("aria-describedby"); at = null; };
const link = (href, text, about) => { const a = document.createElement("a"); a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer"; a.textContent = text; a.title = about; return a; };
function open(el, f) {
  const b = document.createElement("b"), p = document.createElement("span"), s = document.createElement("small"); b.textContent = f.show; p.textContent = [f.title, f.year].filter(Boolean).join(", ");
  if (f.wiki) s.append(link(f.wiki, "Wikipedia", "Read about it")); if (f.hear) s.append(link(f.hear, f.record ? "Whole record" : "Whole episode", "Listen to it at the Internet Archive"));
  tag.replaceChildren(b, ...(p.textContent ? [p] : []), ...(s.childNodes.length ? [s] : [])); tag.hidden = false; at?.removeAttribute("aria-describedby"); at = el; el.setAttribute("aria-describedby", "from");
  const P = tag.parentNode.getBoundingClientRect(), r = el.getClientRects()[0], w = tag.offsetWidth, x = Math.max(8, Math.min(P.width - w - 8, r.left - P.left - 10));      // above the first line of the words, and never outside the paper
  tag.style.left = x + "px"; tag.style.top = r.top - P.top - tag.offsetHeight - 7 + "px"; tag.style.setProperty("--tip", Math.max(12, Math.min(w - 12, r.left - P.left - x + Math.min(r.width, 40) / 2)) + "px");
}
export function tie(el, f) {                                                 // the mouse rests on it, a finger taps it, or the keyboard comes by
  if (!f?.show) return; el.dataset.from = "";
  el.addEventListener("pointerenter", e => { if (e.pointerType === "mouse") { if (at === el) clearTimeout(clock); else later(() => open(el, f), tag.hidden ? 350 : 120); } });
  el.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") later(untag, 350); });
  el.addEventListener("click", () => { if (matchMedia("(hover: none)").matches) open(el, f); });
}
export function start(paper) {
  paper.append(tag); tag.addEventListener("pointerenter", () => clearTimeout(clock)); tag.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") later(untag, 350); });
  document.addEventListener("pointerdown", e => { if (!tag.hidden && !tag.contains(e.target) && !at?.contains(e.target)) untag(); }, true); document.addEventListener("keydown", e => { if (e.key === "Escape") untag(); }, true);
  paper.querySelector(".log").addEventListener("scroll", untag, { passive: true });
}
