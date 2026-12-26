"""Feed Static: a folder with old recordings goes in, checked clips come out, and the app uses them right away.

   pip install numpy faster-whisper        once. The program ffmpeg has to be there too
   python3 feed.py recordings              one folder per show: its name stands in the station window
   python3 feed.py recordings --real       real people (a speech, an interview): only whole sentences, never glued words

It only adds, it never removes a clip. Safe to stop: it goes on where it was, and it skips what it already knows."""
import json, multiprocessing, os, re, shutil, subprocess, sys, time, zlib
ROOT = os.path.dirname(os.path.abspath(__file__)); LIB, WORK, EARS = os.path.join(ROOT, "library"), os.path.join(ROOT, "workshop", "feed"), "ears-small.en"; sys.path.insert(0, os.path.join(ROOT, "tools"))
SOUND = (".mp3", ".ogg", ".oga", ".opus", ".wav", ".flac", ".m4a", ".aac", ".wma", ".mp4", ".webm"); PART, HOUR = 600, 6        # seconds in one part; so many parts are finished before the next ones begin
MOST = {"line": 2, "piece": 3, "word": 5}               # so many copies of the same words are enough
def load(f, other): return json.load(open(f, encoding="utf-8")) if os.path.exists(f) else other
def keep(o, f): json.dump(o, open(f + ".new", "w", encoding="utf-8"), ensure_ascii=False, indent=0); os.replace(f + ".new", f)
def only():
    """Two of me at the same time would spoil each other's work"""
    try: import fcntl; f = open(f"{WORK}/busy", "w"); fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); return f
    except ImportError: return None                      # Windows does not have this
    except OSError: sys.exit("I am already working in another window.")
def nice(t): return re.sub(r"[\s_]+", " ", t).strip()

def parts(folder, real):
    """Every recording in pieces of ten minutes"""
    out = []
    for d, _, F in sorted(os.walk(folder)):
        for f in sorted(F):
            if not f.lower().endswith(SOUND): continue
            p = os.path.join(d, f); q = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout.strip(); name = nice(os.path.splitext(f)[0])
            try: secs = float(q)
            except ValueError: print("I can not read", f); continue
            for n in range(int(max(0, secs - 5) // PART) + 1):
                out.append(dict(id=zlib.crc32(f"{f}:{os.path.getsize(p)}:{n}:{real}".encode()) & 0x7fffffff, path=p, a=n * PART, secs=min(PART, secs - n * PART), show=name if os.path.samefile(d, folder) else nice(os.path.basename(d)), episode=name, kind="talk" if real else "drama"))
    return out

def listen(J):
    """Writes down every word, with its time"""
    import listen_local; m = listen_local.best(EARS)
    for j in J: keep(listen_local.hear(m, f"{WORK}/{j['id']}.flac"), f"{WORK}/words/{j['id']}.json"); print(f"   heard: {j['episode'][:50]}, minute {j['a'] // 60} to {round((j['a'] + j['secs']) / 60)}", flush=True)

def alone(work, *a):
    """The ears run as their own program, so their memory is free again afterwards. A graphics card that does not work: then without it"""
    for _ in range(2):
        q = multiprocessing.get_context("spawn").Process(target=work, args=a); q.start(); q.join()
        if not q.exitcode: return
        os.environ["EARS"] = "cpu"
    sys.exit("The ears stopped with a problem. What was finished is safe: just start again.")

def feed(J):
    """One helping. -> the clips that are really clear"""
    import check_clips, harvest, make_clips; tmp = f"{WORK}/finished"; name = lambda c: (c["kind"], " ".join(harvest.plain(c["text"]))); C = lambda c: {k: c[k] for k in ("id", "kind", "text", "voice")}
    for j in J: subprocess.run(["ffmpeg", "-y", "-v", "fatal", "-ss", str(j["a"]), "-t", str(PART), "-i", j["path"], "-map", "0:a:0", "-ac", "1", "-ar", "48000", f"{WORK}/{j['id']}.flac"], check=True)
    if new := [j for j in J if not os.path.exists(f"{WORK}/words/{j['id']}.json")]: alone(listen, new)
    W = {j["id"]: load(f"{WORK}/words/{j['id']}.json", []) for j in J}; every = [load(f"{WORK}/words/{f}", []) for f in os.listdir(f"{WORK}/words")]; often = harvest.common(every, least=max(2, min(8, len(every) // 4)))
    found = [c for j in J for c in harvest.one(j, W[j["id"]], check_clips.decode(f"{WORK}/{j['id']}.flac"), often)]; have = {}
    for c in load(f"{LIB}/clips.json", []): have[name(c)] = have.get(name(c), 0) + 1
    cuts = [c for c in harvest.choose(found) if have.get(name(c), 0) < MOST[c["kind"]]]; print(f"   cut out {len(cuts)} sentences and words, now I listen to every single one again", flush=True)
    if not cuts: return []
    made = make_clips.build(lambda i: f"{WORK}/{i}.flac", tmp, cuts); f = [f"{WORK}/{n}.json" for n in ("heard", "tight", "even")]
    for x in f: os.path.exists(x) and os.unlink(x)
    alone(check_clips.laptop_ears, tmp, [C(c) for c in made], f[0]); P = load(f[0], {}); good = [c for c in made if check_clips.same(c["text"], P[str(c["id"])])]; ids = {c["id"] for c in good}
    if more := [c for c in made if c["kind"] != "line" and c["id"] not in ids]:      # a word that still holds the start of the next one is cut a little earlier, and has to pass again
        alone(check_clips.tighten_ears, tmp, [C(c) for c in more], f[1]); T = load(f[1], {}); more = [{**c, "earlier": T[str(c["id"])]} for c in more if T.get(str(c["id"]))]
        for c in more: check_clips.recut(tmp, c)
        if more: alone(check_clips.even_ears, tmp, [C(c) for c in more], f[2]); P = load(f[2], {}); good += [c for c in more if check_clips.same(c["text"], P[str(c["id"])])]
    print(f"   {len(good)} are clear, {len(made) - len(good)} are thrown away", flush=True); return good

def add(good):
    """Into the library. The running app takes them by itself"""
    import check_clips; os.makedirs(f"{LIB}/clips", exist_ok=True); L = load(f"{LIB}/clips.json", []); mine = {c["id"] for c in L}; tmp = f"{WORK}/finished"
    for c in good:
        if c["id"] in mine: continue
        e = c.pop("earlier", 0); shutil.copy(check_clips.recut(tmp, {**c, "earlier": e}) if e else f"{tmp}/clips/{c['id']}.ogg", f"{LIB}/clips/{c['id']}.ogg")
        if e: end = round(c["voice"][1] - e, 3); c.update(voice=[c["voice"][0], end], dur=round(end + .02, 3))
        L.append({**c, "verified": True, "fed": True})
    keep(L, f"{LIB}/clips.json")

def main():
    A = [a for a in sys.argv[1:] if not a.startswith("--")]; folder = A[0] if A else "recordings"
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"): sys.exit("The program ffmpeg is missing. Get it from ffmpeg.org, or on Linux: sudo apt install ffmpeg")
    try: import faster_whisper, numpy
    except ImportError: sys.exit("One thing is missing. Type this first: pip install numpy faster-whisper")
    if not os.path.isdir(folder): sys.exit(f'There is no folder "{folder}". Make it, put your recordings in, and start me again.')
    os.makedirs(f"{WORK}/words", exist_ok=True); busy = only(); os.environ.setdefault("CORES", str(max(2, (os.cpu_count() or 4) // 2))); J = parts(folder, "--real" in sys.argv)
    if not J: sys.exit(f'There are no recordings in "{folder}" yet (mp3, wav, ogg, flac or m4a).')
    done = set(load(f"{WORK}/done.json", [])); todo = [j for j in J if j["id"] not in done]
    if not todo: return print("Static already knows all of these.")
    if not os.path.exists(f"{ROOT}/models/{EARS}/model.bin"): print("The first time I need ears: a download of about 480 MB, only once.", flush=True); faster_whisper.download_model("small.en", output_dir=f"{ROOT}/models/{EARS}")
    ours, tone = f"{ROOT}/workshop/finished/tone.json", f"{WORK}/finished/tone.json"; os.makedirs(os.path.dirname(tone), exist_ok=True)
    if os.path.exists(ours) and not os.path.exists(tone): shutil.copy(ours, tone)      # the same tone as the clips that are already there
    t = time.time(); got = []
    for n in range(0, len(todo), HOUR):
        part = todo[n:n + HOUR]; print(f"Listening to {sum(j['secs'] for j in part) / 60:.0f} minutes of old radio ({n + len(part)} of {len(todo)} parts)", flush=True)
        good = feed(part); add(good); got += good; done |= {j["id"] for j in part}; keep(sorted(done), f"{WORK}/done.json")
        for j in part: os.unlink(f"{WORK}/{j['id']}.flac")
        for d in ("clips", "tight_even"): shutil.rmtree(f"{WORK}/finished/{d}", ignore_errors=True)
    lines = sum(c["kind"] == "line" for c in got); print(f"Done in {(time.time() - t) / 60:.0f} minutes. Static has {lines} new sentences and {len(got) - lines} new words. Say hello: http://localhost:8765")

if __name__ == "__main__": main()
