"""From recordings with known word times, collect every clean sentence and every clean single word."""
import collections, os, re, sys, zlib, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pieces
from plain import plain
from big_library import TAGS, DARK, REAL
SR = 16000; END = (".", "?", "!")
def tag(t): return next((g for g, r in TAGS.items() if r.search(t)), "talk")
def quiet(db, limit):
    """[(from, to)] in 10 ms steps: every stretch below the limit"""
    q = np.r_[False, db < limit, False].astype(int); d = np.diff(q); return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))
def edges(db, voice, deep, need, s, first_end, last_start, e, slack):
    """Google says a word lasts until the next one starts, so both borders are places where a quiet stretch ENDS.
    -> (voice starts, quiet before, voice ends, quiet after) or None"""
    Q = [(a/100, b/100) for a, b in quiet(db, voice-deep) if (b-a)/100 >= need]; tail = len(db)/100-.02
    I = [(abs(b-s), a, b) for a, b in Q if abs(b-s) <= slack and b < first_end-.05]
    O = [(0 if a <= e <= b else abs(b-e), a, b) for a, b in Q if a > last_start+.09 and (abs(b-e) <= slack+.05 or a <= e <= b or b >= tail and a < e+.4)]
    if not I or not O: return None
    _, a0, b0 = min(I); _, a1, b1 = min(O); return (b0, b0-a0, a1, b1-a1) if a1 > b0+.1 else None
def tidy(W):
    """Same word times from either listener: a word lasts until the next one starts, unless a real pause follows."""
    W = [list(w) for w in W if w[0].strip()]
    for a, b in zip(W, W[1:]):
        if b[1]-a[2] < .6: a[2] = max(b[1], a[1]+.02)
        else: a[2] += .25
    return W
def grams(W, n):                                         # runs of words inside one sentence
    for k in range(len(W)-n+1):
        if not any(w[0][-1:] in ".?!,;:" for w in W[k:k+n-1]): yield k, " ".join(x for w in W[k:k+n] for x in plain(w[0]))
def common(ALL, least=8, most=1600):
    """The short pieces people say all the time ("I want to"), good for building sentences"""
    C = collections.Counter(g for W in ALL for n in (2, 3, 4) for g in {t for _, t in grams(W, n)}); keep = [g for g, c in C.most_common() if c >= least and not DARK.search(g) and "'" != g[:1]]
    return set(keep[:most])
def one(j, W, x, often=()):
    """-> list of cuts found in one recording"""
    W = tidy(W)
    if len(W) < 2: return []
    full = pieces.level(x.astype(np.float32)/32768); n = len(full)/100; out = []; real = j.get("kind") in REAL
    def cut(a, b, kind, need, deep, slack):
        s, e = W[a][1], W[b][2]; o0 = max(0, int((s-4)*100)); db = full[o0:int((e+4)*100)]; off = o0/100; seg = full[int(s*100):max(int(s*100)+3, int(e*100))]
        if len(seg) < 3 or len(db) < 50 or min((w[3] for w in W[a:b+1] if len(w) > 3), default=1) < (.35 if kind == "line" else .6): return
        voice, floor = np.quantile(seg, .8), np.quantile(db, .05)
        if voice-floor < 15: return                      # too noisy to understand
        E = edges(db, voice, deep, need, s-off, W[a][2]-off, W[b][1]-off, e-off, slack)
        if not E or E[0]+off < .04 or E[2]+off > n-.05 or E[2]-E[0] > (9 if real else 6.5): return
        if kind != "line" and not .4 < (E[2]-E[0])/(.13+.068*sum(len(w[0].strip(".,?!")) for w in W[a:b+1])) < 1.75: return     # too long: it holds a piece of the next word
        i, o = (E[0]+off, E[1]), (E[2]+off, E[3])
        text = " ".join(w[0] for w in W[a:b+1]).strip(); text = text[:1].upper()+text[1:] if kind == "line" else text.strip(".,?!;:\"-").strip()
        k = zlib.crc32(f"{j['id']}:{a}:{b}:{kind}".encode()) & 0x7fffffff
        out.append(dict(id=k, raw=j["id"], kind=kind, text=text, tag=tag(text) if kind == "line" else kind, show=j["show"], episode=j["episode"], group=j.get("kind", "drama"), licence=j.get("licence", ""), s=i[0], e=o[0], quiet_in=min(i[1], .5), quiet_out=min(o[1], .6),
            words=[(w[0], round(w[1]-i[0],2), round(w[2]-i[0],2)) for w in W[a:b+1]], snr=float(voice-floor)))
    first = 0
    for k, w in enumerate(W):                            # sentences
        if w[0][-1:] in END and not re.fullmatch(r"(Mr|Mrs|Ms|Dr|St|Lt|Sgt)\.", w[0]):
            t = " ".join(v[0] for v in W[first:k+1]); L = k-first+1; names = sum(v[0][:1].isupper() and not v[0].startswith("I") and not W[first+m][0][-1:] in END for m, v in enumerate(W[first+1:k+1]))
            if (first > 0 or W[0][1] > .25) and W[first][0][:1].isupper() and L <= (18 if real else 12) and not DARK.search(t) and names <= 1 and not re.search(r"\d{3}", t) and not re.search(r"(?i)\b(i|a|the|to|you|he|she|we|it|and|but|of|in|that|is|was|my|uh|um|er)\b[,.\s-]+\1\b", t): cut(first, k, "line", .08, 12, .16)
            first = k+1
    if real: return out
    for k in range(1, len(W)-1):                         # single words
        w = plain(W[k][0])
        if len(w) == 1 and not DARK.search(w[0]) and not re.search(r"\d", w[0]) and W[k][2]-W[k][1] < 1.6: cut(k, k, "word", .04, 12, .1)
    for m in (2, 3, 4):                                  # short common pieces
        for k, t in grams(W, m):
            if t in often and k > 0 and k+m < len(W): cut(k, k+m-1, "piece", .04, 12, .1)
    return out
def more(C, tried, good, least=20, n=6, goal=2):
    """Another helping: words and pieces that still have too few good copies get other copies to try. Silence around a word helps most (59% pass, against 26% without)."""
    G = collections.defaultdict(list); out = []
    for c in C:
        if c["kind"] != "line": G[(c["kind"], " ".join(plain(c["text"])))].append(c)
    for (kind, t), g in sorted(G.items(), key=lambda x: -len(x[1])):
        if not t or len(g) < least or sum(c["id"] in good for c in g) >= goal: continue
        g = sorted((c for c in g if str(c["id"]) not in tried), key=lambda c: -10*min(c["quiet_in"], c["quiet_out"], .25) - .5*c["score"]); used = set()
        out += ([c for c in g if not (c["show"] in used or used.add(c["show"]))] + g)[:n]
    seen = set(); return [c for c in out if not (c["id"] in seen or seen.add(c["id"]))]
def choose(C, lines=24000):
    """Keep the clearest few of everything that says the same thing, from different shows when possible. No show gets more than a fourteenth of all lines"""
    G = collections.defaultdict(list); good = lambda c: min(c["snr"], 35)/7 + 6*min(c["quiet_in"], .2) + 6*min(c["quiet_out"], .2) - 2*abs(np.log((c["e"]-c["s"])/(.16+.062*len(c["text"]))))
    for c in C: c["score"] = float(good(c)); G[(c["kind"], " ".join(plain(c["text"])))].append(c)
    out, L = [], []
    for (kind, t), g in G.items():
        if not t: continue
        g.sort(key=lambda c: -c["score"]); used = set(); g = [c for c in g if not (c["show"] in used or used.add(c["show"]))] + [c for c in g]; seen = set(); g = [c for c in g if not (c["id"] in seen or seen.add(c["id"]))]
        n = len(g); (L if kind == "line" else out).extend(g[:2 if kind == "line" else 3 if kind == "piece" else 5 if n >= 40 else 4 if n >= 12 else 3])
        for c in g: c["often"] = n
    use = lambda c: c["score"] + 2.5*(c["tag"] != "talk") + 2*(c["group"] == "thinker") + 1.0*(c["group"] in ("comedy", "movie", "ad")) - .15*max(0, len(c["words"])-7) - 1.5*(len(c["words"]) == 1)
    L.sort(key=use, reverse=True); had = collections.Counter(); most = max(400, lines//14); few = []
    for c in L:
        if had[c["show"]] < most and len(few) < lines: had[c["show"]] += 1; few.append(c)
    L = few; out.sort(key=lambda c: -c["often"])          # the most useful lines and the most common words come first
    k = max(1, len(out)//max(1, len(L))); return [c for i in range(max(len(L), -(-len(out)//k))) for c in L[i:i+1] + out[i*k:(i+1)*k]]
