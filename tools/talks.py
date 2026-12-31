"""His talks with you, to learn from: what you said, what he played, which brain answered, how long it took, and the clips you threw out (x) or liked (✓). No sound, only words, and only on this laptop.
A new talk starts after Reset or after 30 quiet minutes. Only the last 5 are kept (library/talks).
   python3 tools/talks.py [folder]      shows them, with a mark (!) where something went wrong"""
import json, os, re, sys, time
KEEP, QUIET = 5, 1800
def files(folder): return sorted(os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(".jsonl")) if os.path.isdir(folder) else []

class Talks:
    def __init__(self, folder):
        self.folder = folder; old = files(folder); self.now = old[-1] if old and time.time()-os.path.getmtime(old[-1]) < QUIET else None      # the app was only started again: the same talk goes on
    def end(self): self.now = None
    def note(self, **what):
        """Never in the way: a full disk must not cost an answer"""
        try:
            if not self.now or not os.path.exists(self.now) or time.time()-os.path.getmtime(self.now) > QUIET:
                if "you" not in what: return             # a talk begins with something you say
                os.makedirs(self.folder, exist_ok=True); self.now = os.path.join(self.folder, time.strftime("%Y-%m-%d_%H-%M-%S.jsonl"))
            with open(self.now, "a", encoding="utf-8") as f: f.write(json.dumps({"at": time.strftime("%H:%M:%S"), **what}, ensure_ascii=False) + "\n")
            for f in files(self.folder)[:-KEEP]: os.unlink(f)
        except OSError as e: print("the talk was not saved:", repr(e)[:120], flush=True)
    def answer(self, you, r, quick="", steps=None):
        self.note(you=you or "(silence)", **({"quick": quick} if quick else {}), bee=[p["text"] for p in r.get("play", [])], ids=[p.get("id") for p in r.get("play", [])], glued=[p["text"] for p in r.get("play", []) if p.get("parts")], brain=r.get("brain"), took=r.get("took"), **({"steps": steps} if steps and (r.get("took") or 0) > 7 else {}), **({"music": r["music"]["title"]} if r.get("music") else {}), **({"note": r["note"]} if r.get("note") else {}))

HUH = re.compile(r"^(what|huh|pardon|sorry|come again)\W*$|what do you mean|(do not|don'?t|didn'?t) (understand|get it|make sense)|makes? no sense|say that again|that'?s not what i|you already said|no entiendo|qué dices", re.I)
def look(T):
    """-> for every line of a talk: what went wrong there"""
    W = [[] for _ in T]; seen = {}; last = None
    for n, x in enumerate(T):
        if "threw" in x: W[n].append("thrown out")
        if "you" not in x: continue
        if x.get("took") and x["took"] > 8: W[n].append(f"slow, {x['took']} s" + "".join(f"; {k}: {v}" if k == "graphics" else f"; {k}: {v[0]} s, {v[1]} times" + (f" ({v[2]} read in {v[3]} s, then {v[4]} a second)" if v[2] else "") for k, v in (x.get("steps") or {}).items()))
        if x.get("note"): W[n].append(x["note"])
        k = re.sub(r"\W+", " ", x["you"].lower()).strip()
        if last is not None and k and x["you"] != "(silence)" and (HUH.search(x["you"]) or k == re.sub(r"\W+", " ", T[last]["you"].lower()).strip()): W[last].append("you did not understand him, or asked again")
        for b in x["bee"]:
            if b in seen: W[n].append(f"said twice: {b}")
            seen[b] = 1
        last = n
    return W
if __name__ == "__main__":
    F = files(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "../library/talks")); print(len(F), "talks saved")
    for f in F:
        T = [json.loads(l) for l in open(f, encoding="utf-8") if l.strip()]; W = look(T); print(f"\n=== {os.path.basename(f)[:-6]}   {sum('you' in x for x in T)} questions, {sum(bool(w) for w in W)} with a problem")
        for x, w in zip(T, W): print(f"{x['at']}  " + (f"x  {x['threw']}" if "threw" in x else f"✓  {x['liked']}" if "liked" in x else f"undo  {x['undid']}" if "undid" in x else f"YOU  {x['you']}\n          BEE  {'(at once: ' + x['quick'] + ')  ' if x.get('quick') else ''}{'  /  '.join(x['bee'])}   [{x['brain']}, {x['took']} s]") + "".join(f"\n       !  {y}" for y in w))
