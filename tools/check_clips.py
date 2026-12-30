"""Listen to EVERY clip with Google's transcription model, fix the cut to the exact words, and throw out anything wrong.
   python3 tools/check_clips.py <raw folder> <library folder>      (needs GEMINI_API_KEY in .env)"""
import base64, difflib, json, zlib, os, random, re, shutil, subprocess, sys, time, urllib.error, urllib.request, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import harvest, make_clips
import multiprocessing
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
SR, GAP, PER = 16000, 1.5, 20
GENTLE = int(os.environ.get("CORES", 3))                 # how many processor cores the heavy work may use
norm = lambda s: re.sub(r"[^a-z0-9' ]", " ", s.lower().replace("’", "'")).split()
def decode(p):
    b = make_clips.patient(["ffmpeg","-v","error","-threads","1","-i",p,"-af","highpass=f=90","-ac","1","-ar",str(SR),"-f","s16le","-"],capture_output=True)
    if b.returncode or not b.stdout: raise OSError(f"could not read {p}: {b.stderr.decode(errors='replace')[:120]}")
    b = b.stdout
    return np.frombuffer(b, np.int16)
def ask(x, key, rate="64k", model="gemini-transcribe-1", tries=7):
    mp3 = make_clips.patient(["ffmpeg","-v","error","-threads","1","-f","s16le","-ar",str(SR),"-ac","1","-i","-","-b:a",rate,"-f","mp3","-"],input=x.tobytes(),capture_output=True,check=True).stdout
    body = {"model":model,"store":False,"input":[{"type":"audio","data":base64.b64encode(mp3).decode(),"mime_type":"audio/mp3"}],
            "generation_config":{"transcription_config":{"language_codes":["en-US"],"mode":{"type":"verbatim","timestamp_granularities":["word"]}}}}
    q = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/interactions", json.dumps(body).encode(), {"Content-Type":"application/json","x-goog-api-key":key})
    for n in range(tries):                                   # Google is sometimes overloaded for a few minutes: be patient
        try: return words(json.load(urllib.request.urlopen(q, timeout=120)))
        except urllib.error.HTTPError as e:
            why = e.read().decode(errors="replace")[:300]
            if e.code not in (429, 500, 503) or n == tries-1 or "per day" in why: raise RuntimeError(f"Google answered {e.code}: {why}")
            print("Google says", e.code, "- waiting", why[:170].replace("\n", " ") if e.code == 429 else "", flush=True); time.sleep(min(60, 8 * 2 ** n))
def ask2(x, key):
    """The second opinion comes from a different Google model."""
    if os.environ.get("GOOGLE") == "no": raise RuntimeError("Google's second listening is switched off (GOOGLE=no)")      # for a time without internet: everything else is offline
    try: return ask(x, key, "40k", "gemini-3.5-transcribe")                   # only 25 free questions a day
    except RuntimeError as e:
        if "per day" not in str(e): raise
        return ask(x, key, "40k")
def words(r):
    out = []
    for s in r.get("steps") or r.get("outputs") or []:
        for c in s.get("content") or []:
            raw = (c.get("text") or "").encode()
            for a in c.get("annotations") or []:
                if a.get("type") == "word_info" and a.get("start_offset") and a.get("end_offset"):
                    w = a.get("text") or a.get("word") or raw[a.get("start_index", 0):a.get("end_index", 0)].decode(errors="ignore")
                    out.append((w, float(a["start_offset"].rstrip("s")), float(a["end_offset"].rstrip("s"))))
    return out
def hear(raw, key, listen=ask):
    """First listening: what is said in every recording, word by word."""
    J = [j for j in json.load(open(f"{raw}/jobs.json")) if os.path.exists(f"{raw}/{j['id']}.mp3")]; memo = f"{raw}/heard.json"
    heard = json.load(open(memo)) if os.path.exists(memo) else {}; todo = [j for j in J if str(j["id"]) not in heard]
    size = PER if len(todo) < 2000 else 40; pool = ThreadPoolExecutor(6); left = ""; done = 0
    def one(part):
        x = list(pool.map(lambda j: decode(f"{raw}/{j['id']}.mp3"), part)); pos = []; at = 0
        for v in x: pos.append(at/SR); at += len(v) + int(GAP*SR)
        W = listen(np.concatenate([np.r_[v, np.zeros(int(GAP*SR), np.int16)] for v in x]), key)
        return {str(j["id"]): [(w, round(a-p,3), round(b-p,3)) for w, a, b in W if p-.2 <= a < p+len(v)/SR+.2] for j, v, p in zip(part, x, pos)}
    parts = [todo[g:g+size] for g in range(0, len(todo), size)]
    with ThreadPoolExecutor(3) as ask3:                  # three questions to Google at a time
        for g in range(0, len(parts), 3):
            for f in [ask3.submit(one, p) for p in parts[g:g+3]]:
                try: r = f.result(); heard.update(r); done += len(r)
                except Exception as e:                   # free limit reached or no internet: keep what we have, continue another day
                    left = str(e)
            json.dump(heard, open(memo+".new", "w")); os.replace(memo+".new", memo); print(f"listened to {done} of {len(todo)}", flush=True)
            if left:
                if not heard: raise RuntimeError(left)
                print("stopped early:", left, flush=True); break
    return [j for j in J if str(j["id"]) in heard], heard, len(J)-len(heard)
def prove(lib, C, memo, key, listen=ask2, batch=150, most=230):
    """Second listening: every finished clip on its own, among strangers. It stays only if Google hears exactly what we think it says."""
    P = json.load(open(memo)) if os.path.exists(memo) else {}; todo = [c for c in C if str(c["id"]) not in P]; todo = [c for g in range(0, len(todo), 1500) for c in random.Random(4).sample(todo[g:g+1500], len(todo[g:g+1500]))]; left = ""; parts, secs = [], most
    for c in todo:                                       # most: seconds of sound in one packet. More is over Google's free limit per minute (2026-12-28)
        if secs >= most or len(parts[-1]) >= batch: parts.append([]); secs = 0
        parts[-1].append(c); secs += c.get("dur", 2)+1.1
    def one(part):
        x = [decode(f"{lib}/clips/{c['id']}.ogg") for c in part]; pos = []; at = SR//2; y = [np.zeros(SR//2, np.int16)]
        for v in x: pos.append(at/SR); y += [v, np.zeros(int(1.1*SR), np.int16)]; at += len(v)+int(1.1*SR)
        W = listen(np.concatenate(y), key); return {str(c["id"]): " ".join(w for w, a, b in W if p-.4 <= a < p+len(v)/SR+.15) for c, v, p in zip(part, x, pos)}
    with ThreadPoolExecutor(3) as ex:
        for g in range(0, len(parts), 3):
            for f in [ex.submit(one, p) for p in parts[g:g+3]]:
                try: P.update(f.result())
                except Exception as e: left = str(e)
            json.dump(P, open(memo+".new", "w")); os.replace(memo+".new", memo); print(f"second listening: {sum(map(len, parts[:g+3]))} of {len(todo)}", flush=True)
            if left: print("stopped early:", left, flush=True); break
    good, bad = [], []
    for c in C:
        if str(c["id"]) not in P: continue
        ok = same(c["text"], P[str(c["id"])])
        (good if ok else bad).append(c if ok else dict(want=c["text"], heard=P[str(c["id"])], kind=c["kind"]))
    return good, bad, sum(str(c["id"]) not in P for c in C)
def ears_of_laptop(name="ears-small.en", batch=16, most=40):
    """-> a function: (list of (key, how to get the sound)) -> what was heard in each, two batches prepared ahead while the graphics card works"""
    import listen_local; listen_local.libs(); import ctranslate2; from faster_whisper.tokenizer import Tokenizer
    m = listen_local.best(name); k = Tokenizer(m.hf_tokenizer, m.model.is_multilingual, task="transcribe", language="en"); ask = list(k.sot_sequence)+[k.no_timestamps]; n = 800*160; rest = float(os.environ.get("REST", 0))
    def feats(get): x = np.concatenate([np.zeros(4800, np.float32), get()])[:n]; return m.feature_extractor(np.pad(x, (0, n-len(x))), padding=0)[:, :800]
    def hear(J):
        with ThreadPoolExecutor(2) as ex:
            W = []
            for g in range(0, len(J)+2*batch, batch):
                if g < len(J): W.append((J[g:g+batch], [ex.submit(feats, get) for _, get in J[g:g+batch]]))
                if not W or len(W) < 3 and g < len(J): continue
                part, X = W.pop(0); go = time.time(); e = m.model.encode(ctranslate2.StorageView.from_array(np.ascontiguousarray(np.stack([f.result() for f in X]).astype(np.float32))), to_cpu=False)
                yield [(key, k.decode(r.sequences_ids[0]).strip()) for (key, _), r in zip(part, m.model.generate(e, [ask]*len(part), beam_size=1, max_length=most, suppress_blank=True))]
                time.sleep(listen_local.breaks(rest)*(time.time()-go))        # a short rest, so the fan stays quiet
    return hear
def keep(o, f): json.dump(o, open(f+".new", "w")); os.replace(f+".new", f)
def laptop_ears(lib, C, memo, where="clips"):
    """The same second listening, done by this laptop: no limit and no internet. Stricter than Google, so what it understands is really clear. memo: what it heard in each clip"""
    P = json.load(open(memo)) if os.path.exists(memo) else {}; todo = [c for c in C if str(c["id"]) not in P]; t = last = time.time(); n = 0
    for part in ears_of_laptop()([(str(c["id"]), lambda c=c: make_clips.read(f"{lib}/{where}/{c['id']}.ogg", SR).astype(np.float32)/32768) for c in todo]):
        P.update(part); n += len(part)
        if time.time()-last > 20 or n >= len(todo): last = time.time(); keep(P, memo); print(f"the laptop listened to {n} of {len(todo)} clips, {round(time.time()-t)} s", flush=True)
def even_ears(lib, C, memo): laptop_ears(lib, C, memo, "tight_even")      # the re-cut words once more, exactly as they will play: 537 of 3,046 were not clear any more (2026-12-24)
def recut(tmp, c):
    """The clip that was cut tighter, as loud as all others again (what is left can be the quiet part of the word)"""
    b = f"{tmp}/tight_even/{c['id']}.ogg"; os.makedirs(f"{tmp}/tight_even", exist_ok=True)
    if not os.path.exists(b): make_clips.write(np.concatenate([make_clips.even(shorter(make_clips.read(f"{tmp}/clips/{c['id']}.ogg", 48000).astype(np.float32)/32768, c["voice"], c["earlier"], 48000), c["voice"][0]), np.zeros(960, np.float32)]), b)
    return b
def shorter(x, voice, b, sr):
    """The clip with its end cut b seconds earlier, softly"""
    y = x[:int((voice[1]-b)*sr)].astype(np.float32); f = min(len(y)//3, int(.014*sr)); y[-f:] *= np.linspace(1, 0, f); return y
def tighten_ears(lib, C, memo):
    """Many words still hold the start of the next word ("she n-"). They are cut a little earlier until the ears understand exactly the word. memo: how much earlier, or 0 when nothing helps"""
    T = json.load(open(memo)) if os.path.exists(memo) else {}; hear = ears_of_laptop(); todo = [c for c in C if str(c["id"]) not in T]; long = {c["id"]: c["voice"][1]-c["voice"][0] for c in todo}; step = {c["id"]: .08 for c in todo}; t = last = time.time(); by = {c["id"]: c for c in todo}; won = 0
    for n in range(3):
        J = [((i, b), lambda c=by[i], b=b: shorter(make_clips.read(f"{lib}/clips/{c['id']}.ogg", SR).astype(np.float32)/32768, c["voice"], b, SR)) for i, b in step.items() if long[i]-b > max(.09, .45*long[i])]; step = {}
        for part in hear(J):
            for (i, b), h in part:
                if same(by[i]["text"], h): T[str(i)] = b; won += 1
                elif len(re.findall(r"[\w']+", h)) > len(by[i]["text"].split()) and b in (.08, .13): step[i] = round(b+.05, 2)      # still something behind it: earlier
                elif b in (.08, .04): step[i] = {.08: .04, .04: .11}[b]                                                         # a piece is missing now: a little later
            if time.time()-last > 20: last = time.time(); keep(T, memo)      # a pause loses at most 20 seconds
    for i in by: T.setdefault(str(i), 0)
    keep(T, memo); print(f"cut tighter: {won} of {len(todo)} unclear words are clear now, {round(time.time()-t)} s", flush=True)
def apart(work, C, memo, *old):
    """Runs the ears as their own program: their memory is free again before the next clips are cut (once it was not, and the computer refused to start the cutters)"""
    P = json.load(open(memo)) if os.path.exists(memo) else {}
    if any(str(c["id"]) not in P for c in C):
        q = multiprocessing.get_context("spawn").Process(target=work, args=(*old, [{k: c[k] for k in ("id", "kind", "text", "voice")} for c in C], memo)); q.start(); q.join()
        if q.exitcode: raise SystemExit(f"the laptop's ears stopped with a problem ({q.exitcode})")
        P = json.load(open(memo))
    return P
def same(want, heard):
    a, b = harvest.plain(want), harvest.plain(heard)
    return a == b if len(a) < 3 else a[0] == b[:1][0] and a[-1] == b[-1] and difflib.SequenceMatcher(None, " ".join(a), " ".join(b)).ratio() >= .88 if b else False
RULES = zlib.crc32(open(harvest.__file__, "rb").read())       # when the cutting rules change, everything is cut again
def find(a):
    """All possible clips in one recording. Remembered, so a second run only looks at what is new."""
    j, W, path, often, memo = a; f = f"{memo}/{j['id']}.json"; mark = [RULES, len(W), zlib.crc32(" ".join(sorted(often)).encode())]
    try:
        if os.path.exists(f):
            old = json.load(open(f))
            if old["mark"] == mark: return old["cuts"]
        r = harvest.one(j, W, decode(path), often); json.dump(dict(mark=mark, cuts=r), open(f+".new", "w")); os.replace(f+".new", f); return r
    except Exception as e: print("problem in", j["id"], repr(e)[:120], flush=True); return []
def collect(raw, J, heard, big):
    """Every sentence, word and common piece in all recordings. -> (cuts, where each recording is)"""
    A = [(j, heard[str(j["id"])], f"{raw}/{j['id']}.mp3") for j in J]
    if os.path.exists(f"{big}/jobs.json"):
        for j in json.load(open(f"{big}/jobs.json")):
            w = f"{big}/words/{j['id']}.json"
            if os.path.exists(w): A.append((j, json.load(open(w)), f"{big}/{j['id']}.mp3"))
    memo = f"{raw}/../cuts"; os.makedirs(memo, exist_ok=True); o = f"{memo}/often.txt"; out = []; n = 0
    if os.path.exists(o): often = set(open(o).read().split("\n"))
    else:
        often = harvest.common([W for j, W, _ in A if j.get("kind") not in harvest.REAL])
        if len(A) > 400: open(o, "w").write("\n".join(sorted(often)))
    with ProcessPoolExecutor(GENTLE, mp_context=multiprocessing.get_context("fork")) as ex:
        for r in ex.map(find, [(j, W, p, often, memo) for j, W, p in A], chunksize=2): out += r; n += 1; n % 100 or print(f"searched {n} of {len(A)} recordings, {len(out)} possible clips", flush=True)
    return out, {j["id"]: p for j, _, p in A}
def had(found, cuts, heard):
    """What passed the same check in an earlier run keeps its place: with more shows, choose() has no room for everything (once 1,350 good sentences were lost that way). Every sentence, and words and pieces up to two clear copies"""
    ok = lambda c: any(same(c["text"], h.get(str(c["id"]), "")) for h in heard); name = lambda c: (c["kind"], " ".join(harvest.plain(c["text"]))); ids = {c["id"] for c in cuts}; have, out = {}, []
    for c in cuts: have[name(c)] = have.get(name(c), 0) + ok(c)
    for c in found:
        if c["id"] not in ids and name(c)[1] and (c["kind"] == "line" or have.get(name(c), 0) < 2) and ok(c): ids.add(c["id"]); have[name(c)] = have.get(name(c), 0)+1; out.append(c)
    return out
def wanted(raw):
    """Sentences from the waiting list that were picked by hand or by meaning (workshop/raw/wanted.json, a list of ids): they are checked like all the others"""
    f = f"{raw}/wanted.json"; return set(json.load(open(f))) if os.path.exists(f) else set()
def run(raw, lib, key, listen=ask, listen2=None, say=lambda t: print(t, flush=True), big=None):
    big = big or f"{raw}/../big"; say("Listening to every recording..."); J, heard, left = hear(raw, key, listen); say("Cutting out sentences and words...")
    found, src = collect(raw, J, heard, big); cuts = harvest.choose(found); wish = wanted(raw) - {c["id"] for c in cuts}; cuts += [c for c in found if c["id"] in wish]; memo = f"{raw}/proof_laptop.json"; saved = lambda f: json.load(open(f)) if os.path.exists(f) else {}
    old = had(found, cuts, (saved(memo), saved(f"{raw}/proof.json"), saved(f"{raw}/proof_even.json"))); say(f"{len(found)} possible clips, {len(cuts)} chosen, {len(old)} more that passed before"); cuts = old + cuts
    tmp = f"{raw}/../finished"
    C = make_clips.build(src.get, tmp, cuts); say(f"Listening again to {len(C)} finished clips...")
    def store(good, last=False):
        os.makedirs(f"{lib}/clips", exist_ok=True); show = []
        for c in good:
            a, b = f"{tmp}/clips/{c['id']}.ogg", f"{lib}/clips/{c['id']}.ogg"; c["verified"] = True; e = c.get("earlier")
            if e:                                        # this one was cut tighter
                a = recut(tmp, c); end = round(c["voice"][1]-e, 3); c = {**{k: v for k, v in c.items() if k != "earlier"}, "voice": [c["voice"][0], end], "dur": round(end+.02, 3)}
            shutil.copy(a, b+".new"); os.replace(b+".new", b); show.append(c)      # whole or not at all: a pause in the middle left an empty clip (2026-12-27)
        if not last and os.path.exists(f"{lib}/clips.json"):      # in the middle of the work nothing goes away: on 30 December the library was a quarter smaller for an hour, and the app forgot those lines
            have = {c["id"] for c in show}; show += [c for c in json.load(open(f"{lib}/clips.json", encoding="utf-8")) if c["id"] not in have and os.path.exists(f"{lib}/clips/{c['id']}.ogg")]
        make_clips.save(lib, show)
    mine, extra = [], []
    def passed(X):
        P1 = apart(laptop_ears, X, memo, tmp); name = lambda c: (c["kind"], " ".join(harvest.plain(c["text"]))); out = [c for c in X if same(c["text"], P1[str(c["id"])])]; have, more = {}, []; got = {c["id"] for c in out}
        for c in out: have[name(c)] = have.get(name(c), 0)+1
        for c in X:                                      # words with fewer than two clear copies: up to four others are cut tighter
            if c["kind"] != "line" and c["id"] not in got and have.get(name(c), 0) < 2 and have.setdefault(("try", name(c)), 0) < 4: have["try", name(c)] += 1; more.append(c)
        T = {}
        for g in range(0, len(more), 800): T = apart(tighten_ears, more[g:g+800], f"{raw}/proof_tight.json", tmp)      # in portions, so nothing is lost when it is stopped
        for c in more:
            if T[str(c["id"])]: c["earlier"] = T[str(c["id"])]; recut(tmp, c)
        more = [c for c in more if c.get("earlier")]; E = apart(even_ears, more, f"{raw}/proof_even.json", tmp); out += [c for c in more if same(c["text"], E[str(c["id"])])]
        return out
    def helping(first, least, rounds):
        """Words that are still missing get other copies to try"""
        nonlocal mine, extra
        for n in range(rounds):
            X = harvest.more(found, json.load(open(memo)) if os.path.exists(memo) else {}, {c["id"] for c in mine}, least)
            if not X: break
            extra += make_clips.build(src.get, tmp, X); ids = {c["id"] for c in extra}; mine = passed(extra + [c for c in first if c["id"] not in ids]); store(mine)
            print(f"extra copies for common words, round {n+1}: {len(X)} tried, {len({' '.join(harvest.plain(c['text'])) for c in mine if c['kind'] == 'word'})} different words now", flush=True)
    if listen is ask:
        done = saved(memo); first = [c for c in C if str(c["id"]) in done] or C[:3000]; mine = passed(first); store(mine); helping(first, 20, 4)
        for g in range(3000, len(C)+3000, 3000):         # in portions, the most useful first: the app can already use the first ones
            done = json.load(open(memo))
            if g < len(C) and all(str(c["id"]) in done for c in C[:g]): continue      # nothing new in this portion
            ids = {c["id"] for c in extra}; mine = passed(extra + [c for n, c in enumerate(C) if c["id"] not in ids and (n < g or str(c["id"]) in done)]); store(mine)      # what was checked in an earlier run stays in; print(f"the laptop understood {len(mine)} of {min(g, len(C))}, they are in the library", flush=True)
        helping(C, 8, 3)
    ok = {c["id"] for c in mine}
    good, bad, left2 = prove(tmp, [c for c in C if c["id"] not in ok], f"{raw}/proof.json", key, listen2 or (ask2 if listen is ask else listen))
    good = mine + good
    if good: store(good, True)
    json.dump(bad, open(f"{raw}/rejected.json","w"), indent=0, ensure_ascii=False); kinds = lambda k: [c for c in good if c["kind"] == k]
    print(f"{len(src)} recordings -> {len(kinds('line'))} sentences, {len(kinds('word'))} word clips ({len({' '.join(harvest.plain(c['text'])) for c in kinds('word')})} different words) and {len(kinds('piece'))} short pieces passed both listenings, {len(bad)} thrown out" + (f", still to do: {left} recordings, {left2} clips" if left or left2 else "")); return good, bad, left+left2
if __name__ == "__main__":
    from brain import key
    k = key() or sys.exit("No Gemini key yet. Put GEMINI_API_KEY=... in the .env file first."); run(sys.argv[1], sys.argv[2], k)
