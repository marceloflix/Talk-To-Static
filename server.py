"""Bumblebee radio. Start:  python3 server.py   then open http://localhost:8765 in Chrome."""
import atexit, base64, functools, gzip, importlib.util, json, random, os, re, shutil, signal, struct, time, subprocess, sys, tempfile, threading, urllib.error, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "tools"))
OWN = os.path.join(ROOT, ".venv", *(("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")))      # feed.py makes this one, with numpy in it: Static needs it to search by meaning
if __name__ == "__main__" and not importlib.util.find_spec("numpy") and os.path.exists(OWN) and "STATIC_AGAIN" not in os.environ:
    os.environ["STATIC_AGAIN"] = "1"
    if os.name == "nt": sys.exit(subprocess.call([OWN, os.path.abspath(__file__)]))
    os.execv(OWN, [OWN, os.path.abspath(__file__)])
import brain, family, get_brain, talks

PORT = int(os.environ.get("PORT", 8765))
LIB, RAW, WEB = (os.path.join(ROOT, d) for d in ("library", "workshop/raw", "web"))
FLAGS = os.path.join(LIB, "flags.json")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".ogg": "audio/ogg", ".svg": "image/svg+xml", ".webp": "image/webp", ".json": "application/json", ".woff2": "font/woff2", ".mp4": "video/mp4", ".wav": "audio/wav", ".mp3": "audio/mpeg"}
lock = threading.Lock()


GOOD = os.path.join(LIB, "good.json")
@functools.lru_cache(200)
def other(f, kind):
    """A sound for an iPhone from before iOS 18.4: a clip as wav (exactly as long, so the pieces still fit), a record as mp3. None: this computer has no ffmpeg"""
    try: r = subprocess.run(["ffmpeg", "-v", "error", "-threads", "1", "-i", f, "-ac", "1", *(["-ar", "16000", "-f", "s16le"] if kind == ".wav" else ["-b:a", "96k", "-f", "mp3"]), "-"], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError): return None
    if kind != ".wav" or not r.stdout: return r.stdout or None
    n = len(r.stdout); return b"RIFF" + struct.pack("<I4s4sIHHIIHH4sI", 36+n, b"WAVE", b"fmt ", 16, 1, 1, 16000, 32000, 2, 16, b"data", n) + r.stdout
def flags(f=FLAGS):                                        # what you threw out with the x; with GOOD: what you liked (the ✓)
    return json.load(open(f)) if os.path.exists(f) else []
def judge(ids, how):
    """The x, the ✓ or neither ("undo") -> True when he has to learn his clips again"""
    was = set(flags()); new = {FLAGS: was | ids if how == "bad" else was - ids, GOOD: set(flags(GOOD)) | ids if how == "good" else set(flags(GOOD)) - ids}
    for f, x in new.items():
        with open(f + ".new", "w") as o: json.dump(sorted(x), o)
        os.replace(f + ".new", f)
    bee.good = new[GOOD]; return new[FLAGS] != was


def clips():
    p = os.path.join(LIB, "clips.json"); bad = set(flags())
    return [c for c in json.load(open(p, encoding="utf-8")) if c["id"] not in bad] if os.path.exists(p) else []


bee = brain.Brain(clips(), memo=os.path.join(LIB, "meaning.npz"), diary=os.environ.get("DIARY", os.path.join(LIB, "said.json")))      # a test copy of the app gets its own DIARY
bee.good = set(flags(GOOD))
talk = talks.Talks(os.environ["DIARY"] + ".talks" if "DIARY" in os.environ else os.path.join(LIB, "talks"))      # the last 5 talks, to learn from: python3 tools/talks.py


door = family.Family(os.environ["DIARY"] + ".family" if "DIARY" in os.environ else os.path.join(LIB, "family.json"), PORT + 1)      # the link for the family
AWAY = float(os.environ.get("AWAY", 300))                  # seconds
QUIET = float(os.environ.get("QUIET", 1200))               # nobody talked to him for 20 minutes: the offline brain and the ears give their memory back (about 2 GB). The knob wakes them
def watch():
    """New clips in the library? Then he learns them right away, without a restart."""
    age = lambda: [os.path.getmtime(f) if os.path.exists(f) else 0 for f in (os.path.join(LIB, x) for x in ("clips.json", "labels.json"))]; seen = age(); new = 0
    while True:
        time.sleep(10); off = brain.local_brain.brain
        if off.last and time.time()-off.last > (AWAY if brain.settings()["model"] != brain.OFFLINE else QUIET): off.last = 0; off.stop()      # the offline brain only helped out: it goes, and its memory is free again
        try:
            ears.rest(); now = age(); new = 0 if now == seen else new or time.time()
            if now[0] != seen[0] or new and (time.time()-now[1] > 60 or time.time()-new > 900):      # new clips right away; new descriptions when they are finished, or every quarter of an hour
                with lock: bee.load(clips())
                seen, new = now, 0; print(f"new clips: {len(bee.clips)} lines, {len(bee.single)} words", flush=True)
            if bee.voice.ready and brain.settings()["voice"]:      # words that were missing in the talk, and your name: the ears listen to how the stand-in voice says them, when nobody is talking
                if (n := " ".join(brain.plain(bee.you.name() or ""))) and n not in bee.says: bee.voice.want(n)
                talks = lambda: lock.locked() or time.time()-max(ears.last, bee.spoke) < 30
                if bee.voice.wishes and not talks(): bee.voice.study(stop=talks)      # (they once listened while the offline brain was thinking: 18 seconds for an answer, not 8)
        except (OSError, ValueError): pass


def wake():
    """Starts the offline brain. A brain that was away, or whose talk just got shorter, reads the talk now and not when you wait for an answer"""
    new = not brain.local_brain.brain.up()
    if brain.local_brain.start() and (new or bee.late):
        with lock:
            bee.late = False
            if bee.history: brain.local_brain.read(bee.small("Hello"))


def arrived(name):
    """A new offline brain is here: from now on it is the one that answers"""
    brain.save_settings(brain.OFFLINE, name)
    with lock: bee.load(clips())                         # the search by meaning came along: it learns the lines now
    threading.Thread(target=wake, daemon=True).start()
fetch = get_brain.Fetch(arrived)


def wish(d): return str(d.get("text", ""))[:400], [str(x) for x in d["had"][:200]] if isinstance(d.get("had"), list) else []


def status():
    c = bee.clips.values()
    return {"faint": random.sample([x["id"] for x in c if x["dur"] > 1.6] or [0], min(12, sum(x["dur"] > 1.6 for x in c) or 1)), "clips": len(c), "words": len({x["text"].lower() for x in bee.single.values()}), "verified": sum(bool(x.get("verified")) for x in c), "key": bool(brain.key()), **brain.settings(), "models": brain.MODELS, "brains": {n: get_brain.gb(n) for n in brain.local_brain.BRAINS}, "get": fetch.status(), "standin": bool(bee.voice.ready), "ears": ears.there(), "recordings": os.path.isdir(RAW), "room": bee.room()}


class Ears:
    """The offline listener (models/ears-small.en), started the first time it is needed."""
    def __init__(self): self.p = None; self.lock = threading.Lock(); self.last = 0
    def there(self): return os.path.exists(OWN) and os.path.exists(os.path.join(ROOT, "models/ears-small.en/model.bin"))
    def start(self):
        if self.p is None or self.p.poll() is not None:
            self.p = subprocess.Popen([OWN, os.path.join(ROOT, "tools/ears.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True); self.p.stdout.readline()
    def warm(self):
        with self.lock: self.start(); self.last = time.time()
    def rest(self):
        if self.last and time.time()-self.last > QUIET and self.lock.acquire(blocking=False):
            try: self.last = 0; self.p and self.p.poll() is None and (self.p.terminate(), self.p.wait(5))
            finally: self.lock.release()
    def again(self):
        """Stop, and start fresh when it was running (also when it hangs)"""
        if self.p and self.p.poll() is None: self.p.kill(); self.p.wait(5); threading.Thread(target=self.warm, daemon=True).start()
    def hear(self, sound):
        with self.lock:
            self.last = time.time(); self.start(); f = tempfile.NamedTemporaryFile(suffix=".webm", delete=False)
            try:
                f.write(sound); f.close(); self.p.stdin.write(f.name + "\n"); self.p.stdin.flush(); return json.loads(self.p.stdout.readline() or '{"error": "The offline ears stopped."}')
            finally: os.unlink(f.name)


ears = Ears()
def understood(sound):
    """What the ears hear in a word of the stand-in voice. None: they sleep, or somebody is talking to Static"""
    if not ears.there() or ears.lock.locked() or ears.p is None or ears.p.poll() is not None: return None
    was = ears.last
    try: return ears.hear(sound).get("text")
    finally: ears.last = was                             # only people keep the ears awake


class Feed:
    """A folder with old recordings from the page: it is copied into the folder recordings, and feed.py makes the clips"""
    FOLDER = os.path.join(ROOT, "recordings"); SOUND = (".mp3", ".ogg", ".oga", ".opus", ".wav", ".flac", ".m4a", ".aac", ".wma", ".mp4", ".webm")
    def __init__(self): self.p, self.line, self.more, self.lock = None, "", False, threading.RLock(); atexit.register(self.stop)
    def on(self): return bool(self.p and self.p.poll() is None)
    def status(self): return {"on": self.on(), "line": self.line}
    def place(self, path):
        """Jack Benny/christmas.mp3 -> recordings/Jack Benny/christmas.mp3, and never outside that folder"""
        P = [x for x in (re.sub(r'[:*?"<>|\x00-\x1f]', " ", x).strip(" .") for x in re.split(r"[/\\]", path)) if x]; name, end = os.path.splitext(P[-1] if P else "")
        if not name or end.lower() not in self.SOUND: raise ValueError("This is not a recording.")
        return os.path.join(self.FOLDER, *(x[:80].strip() for x in P[:-1][P[0].lower() == "recordings":]), name[:120] + end)
    def take(self, path, stream, n):
        to = self.place(path); new = f"{to}.{threading.get_ident()}.new"; os.makedirs(os.path.dirname(to), exist_ok=True)
        if shutil.disk_usage(self.FOLDER).free < n + 1e9: raise ValueError("The disk is too full.")
        try:
            with open(new, "wb") as f:
                while n > 0 and (b := stream.read(min(n, 1 << 20))): f.write(b); n -= len(b)
            if n: raise ValueError("The recording did not arrive completely.")
            os.replace(new, to)
        finally:
            if os.path.exists(new): os.unlink(new)
    def start(self):
        with self.lock:
            self.more = True
            if not self.on(): self.line = "Getting ready…"; self.run()
    def run(self):
        self.more = False; self.p = subprocess.Popen([sys.executable, "-u", os.path.join(ROOT, "feed.py")], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, start_new_session=True); threading.Thread(target=self.follow, args=(self.p,), daemon=True).start()
    def follow(self, p):
        for l in p.stdout:
            if l.strip() and p is self.p: self.line = l.strip()[:160]
        done = p.wait() == 0
        with self.lock:
            if done and p is self.p and self.more: self.run()           # a new folder came in while it was busy
    def stop(self):
        with self.lock:
            if not self.on(): return
            p, self.p, self.more, self.line = self.p, None, False, "Stopped. Choose the folder again to go on."
        try: os.killpg(p.pid, signal.SIGTERM) if hasattr(os, "killpg") else subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True); p.wait(10)      # with its helpers
        except (OSError, subprocess.SubprocessError): pass


feed = Feed()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send(self, code, body, kind="application/json", more=()):
        b = body if isinstance(body, bytes) else json.dumps(body).encode(); part = re.match(r"bytes=(\d+)-(\d*)$", self.headers.get("Range") or "") if code == 200 and kind.startswith(("audio/", "video/")) else None
        if part and int(part[1]) < len(b): a, z = int(part[1]), min(int(part[2] or len(b)-1), len(b)-1); code, more, b = 206, [*more, ("Content-Range", f"bytes {a}-{z}/{len(b)}")], b[a:z+1]      # an iPhone asks for a record in pieces
        if len(b) > 900 and not kind.startswith(("audio/", "video/", "image/", "font/")) and "gzip" in (self.headers.get("Accept-Encoding") or ""): b = gzip.compress(b, 6); more = [*more, ("Content-Encoding", "gzip"), ("Vary", "Accept-Encoding")]
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(b)))
        for k, v in more: self.send_header(k, v)
        if kind.startswith(("audio/", "video/")): self.send_header("Accept-Ranges", "bytes")
        if kind.startswith("text/html") and not any(k == "X-Frame-Options" for k, _ in more): self.send_header("X-Frame-Options", "SAMEORIGIN")      # no other website can put this page inside its own
        if not any(k == "Cache-Control" for k, _ in more): self.send_header("Cache-Control", "no-cache")
        self.end_headers(); self.wfile.write(b)

    def local(self):
        """Only this computer's own page may talk to the server."""
        ok = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}; o = self.headers.get("Origin")
        return self.headers.get("Host") in ok and (o is None or o.split("//")[-1] in ok)

    def do_GET(self):
        if not self.local(): return self.send(403, {"error": "local only"})
        p = self.path.split("?")[0]
        if p == "/api/status": return self.send(200, status())
        if p == "/api/records": return self.send(200, bee.records.all())
        if p == "/lib.json": return self.send(200, [*bee.clips.values(), *bee.funny.values(), *bee.single.values(), *bee.extra.values()])
        if p == "/api/family": return self.send(200, door.status())
        if p == "/api/brain": return self.send(200, fetch.status())
        if p == "/api/you": return self.send(200, {"lines": bee.you.lines()})      # what Static remembers about the owner. Not for guests
        if p == "/api/feed": return self.send(200, feed.status())
        self.file(p)

    def file(self, p, more=()):
        if p.startswith("/clips/made-"):                 # a word of the stand-in voice: it is made here, never saved
            s = bee.voice.sound(p[7:].split(".")[0]); return self.send(200, s[0], "audio/wav", more) if s else self.send(404, {"error": "not found"})
        base, name = (os.path.join(LIB, "clips"), p[7:]) if p.startswith("/clips/") else (os.path.join(LIB, "music"), p[7:]) if p.startswith("/music/") else (WEB, p.lstrip("/") or "index.html")
        f = os.path.realpath(os.path.join(base, name)); f, end = os.path.splitext(f); kind = TYPES.get(end); turn = end in (".wav", ".mp3") and not os.path.isfile(f + end); f += ".ogg" if turn else end
        if not f.startswith(os.path.realpath(base) + os.sep) or not kind or not os.path.isfile(f): return self.send(404, {"error": "not found"})
        b = other(f, end) if turn else open(f, "rb").read(); self.send(200, b, kind, more) if b else self.send(404, {"error": "not found"})

    def do_POST(self):
        if self.path == "/api/hear" and self.local() and (self.headers.get("Content-Type") or "").startswith("audio/") and self.headers.get("Origin"):
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 < n < 8_000_000 or not ears.there(): return self.send(400, {"error": "I could not hear that."})
            r = ears.hear(self.rfile.read(n)); return self.send(400 if "error" in r else 200, r)
        if self.path == "/api/feed/file" and self.local() and self.headers.get("Origin") and self.headers.get("X-Path"):      # one recording. No other website can send this
            n = int(self.headers.get("Content-Length") or 0)
            try: feed.take(urllib.parse.unquote(self.headers["X-Path"]), self.rfile, n)
            except (ValueError, OSError) as e: self.close_connection = True; return self.send(400, {"error": str(e) if isinstance(e, ValueError) else "I could not save this recording."})
            return self.send(200, {})
        if self.path in ("/api/warm/ears", "/api/warm/brain") and self.local():
            if self.path.endswith("ears") and ears.there(): threading.Thread(target=ears.warm, daemon=True).start()
            if self.path.endswith("brain") and brain.settings()["model"] == brain.OFFLINE: threading.Thread(target=wake, daemon=True).start()
            return self.send(200, {})
        if not self.local() or "json" not in (self.headers.get("Content-Type") or ""): return self.send(403, {"error": "local only"})
        try:
            d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 20000)) or b"{}")
        except ValueError:
            return self.send(400, {"error": "bad request"})
        if self.path == "/api/say":
            t = str(d.get("text", "")).strip()
            if not bee.clips: return self.send(400, {"error": "No clips yet. Open Set up and feed me a folder of old radio shows."})
            if not (t or d.get("silent")): return self.send(400, {"error": "nothing to say"})
            with lock:
                brain.local_brain.SPENT.clear(); r = bee.reply(t, silent=not t, more=bool(d.get("more")), heard=bool(d.get("heard")))
                if not d.get("test"): talk.answer(t, r, str(d.get("quick") or "")[:80], brain.local_brain.steps())
            if bee.late and brain.settings()["model"] == brain.OFFLINE: threading.Thread(target=wake, daemon=True).start()
            return self.send(200, {**r, "room": bee.room()})
        if self.path == "/api/hold": return self.send(200, {"clip": bee.hold()})      # while he thinks, so without the lock
        if self.path == "/api/next":                     # the record is over and nobody said anything
            with lock: return self.send(200, bee.next_record(*wish(d)))
        if self.path == "/api/react": return self.send(200, {"clip": bee.react(str(d.get("text", ""))[:400]) if bee.clips else None})      # hands-free: a short piece at once
        if self.path == "/api/reset":                    # the red button: he forgets the talk, and the helpers on this laptop start fresh
            off = brain.local_brain.brain; off.last = 0; off.stop(); ears.again()      # first the helpers: an answer that hangs lets go of the lock
            with lock: bee.fresh(); talk.end()
            if brain.settings()["model"] == brain.OFFLINE: threading.Thread(target=off.start, daemon=True).start()
            return self.send(200, {})
        if self.path == "/api/you":                      # Set up > Forget me
            with lock: bee.you.forget(); bee.fresh()     # also what was said in this talk, as if you say "forget me"
            return self.send(200, {"lines": bee.you.lines()})
        if self.path == "/api/flag":
            L, how = d.get("ids"), d.get("how"); word = {"bad": "threw", "good": "liked", "": "undid"}.get(how)
            if word is None or not isinstance(L, list) or not 0 < len(L) < 20 or not all(type(i) in (int, str) for i in L): return self.send(400, {"error": "bad request"})
            with lock:
                for i in L:
                    if isinstance(i, str) and (bee.voice.mark(i, how) or bee.records.mark(i, how)): talk.note(**{word: bee.voice.known.get(i, [i])[0]})      # a made word, or a record
                known = {i for i in L if i in bee.clips or i in bee.funny or i in bee.single or i in flags()}
                if known:
                    talk.note(**{word: " + ".join((bee.clips.get(i) or bee.funny.get(i) or bee.single.get(i) or {"text": f"clip {i}"})["text"] for i in L if i in known)}, ids=sorted(known))
                    if judge(known, how): bee.load(clips())
            return self.send(200, status())
        if self.path == "/api/family":                   # the owner turns the link for the family on or off
            try: door.start() if d.get("on") else door.stop()
            except (RuntimeError, OSError) as e: return self.send(400, {"error": str(e) if isinstance(e, RuntimeError) else "The link program is not on this laptop."})
            return self.send(200, door.status())
        if self.path == "/api/key":
            k = str(d.get("key", "")).strip()
            if not k or any(c.isspace() for c in k): return self.send(400, {"error": "That does not look like a key."})
            try:
                brain.gemini("Answer with one word.", "Say ready.", k, timeout=20)
            except urllib.error.HTTPError as e:
                if e.code in (400, 401, 403): return self.send(400, {"error": f"Google did not accept this key ({e.code})."})
            except Exception:
                return self.send(400, {"error": "I could not reach Google. Try again."})
            brain.save_key(k); return self.send(200, status())
        if self.path == "/api/brain":                    # bring an offline brain, or stop bringing it
            try: fetch.start(str(d["get"])) if d.get("get") else fetch.stop()
            except (ValueError, OSError) as e: return self.send(400, {"error": str(e)})
            return self.send(200, fetch.status())
        if self.path == "/api/feed": feed.start() if d.get("go") else feed.stop(); return self.send(200, feed.status())
        if self.path == "/api/settings" and "voice" in d: brain.save_voice(d["voice"]); return self.send(200, status())
        if self.path == "/api/settings":
            try: brain.save_settings(d.get("model"), d.get("effort"))
            except (ValueError, TypeError) as e: return self.send(400, {"error": str(e)})
            if d.get("model") != brain.OFFLINE: brain.local_brain.brain.stop()         # it holds 2 GB of memory; it comes back by itself if the internet is gone
            return self.send(200, status())
        self.send(404, {"error": "not found"})


class Guest(H):
    """The door for the family (family.py): only with the secret word from the link, and only talking and listening"""
    SAFE = [("X-Robots-Tag", "noindex, nofollow"), ("Referrer-Policy", "no-referrer"), ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY")]
    def shut(self): self.send(403, family.SHUT, TYPES[".html"], self.SAFE)
    def name(self): return door.guest(self.headers.get("Cookie"))
    def local(self):
        """For a while a guest has every option and setting of the owner (family.py, "all"): then his page counts as the owner's own"""
        o = self.headers.get("Origin"); return door.all() and bool(self.name()) and (o is None or o.split("//")[-1] == self.headers.get("Host"))
    def carry(self, r, wav=False):
        """The sounds travel inside the answer (snd): a guest far away would lose another trip there and back to ask for them"""
        def one(i):
            if str(i).startswith("made-"): s = bee.voice.sound(i); return s and base64.b64encode(s[0]).decode()
            try: f = os.path.join(LIB, "clips", f"{int(i)}.ogg"); b = other(f, ".wav") if wav else open(f, "rb").read(); return b and base64.b64encode(b).decode()
            except (OSError, ValueError): return None    # then the page asks for it itself
        ids = [x["id"] for c in [*(r.get("play") or []), r.get("clip"), (r.get("music") or {}).get("after")] if c for x in c.get("parts") or [c]]
        with ThreadPoolExecutor(4) as ex: self.send(200, {**r, "snd": {i: b for i, b in zip(ids, ex.map(one, ids)) if b}})
    def do_GET(self):
        p = self.path.split("?")[0]; come = family.COME.match(p); name = self.name()
        if come:
            if not door.right(come[1]): return self.shut()
            page = open(os.path.join(WEB, "index.html"), "rb").read().replace(b"<head>", b'<head>\n<base href="/">', 1)
            return self.send(200, page, TYPES[".html"], [*self.SAFE, ("Set-Cookie", door.cookie(name or os.urandom(8).hex(), self.headers.get("X-Forwarded-Proto") == "https"))])
        if not name: return self.shut()
        if door.all() and p == "/api/you": return self.send(200, {"lines": []}, more=self.SAFE)      # what Static remembers about the owner stays closed
        if door.all() and p in ("/api/records", "/api/family", "/api/brain", "/api/feed"): return H.do_GET(self)
        if door.all() and p == "/api/status": return self.send(200, {**status(), "room": None}, more=self.SAFE)
        if p == "/api/status":
            s = status(); return self.send(200, {**{k: s[k] for k in ("faint", "clips", "words", "verified", "ears")}, "guest": True}, more=self.SAFE)
        if p not in ("/", "/snd/dial.json") and (p.endswith((".html", ".json")) or p.startswith("/api/")): return self.send(404, {"error": "not found"})
        if os.path.exists(os.path.join(WEB, "img/light", os.path.basename(p))) and p.startswith("/img/"): p = "/img/light/" + os.path.basename(p)      # half as heavy: the upload at home is slow
        self.file(p, [*self.SAFE, *([("Cache-Control", "private, max-age=86400")] if p.startswith(("/clips/", "/music/", "/img/", "/fonts/", "/snd/", "/trailer")) else [])])
    def do_POST(self):
        name, o = self.name(), self.headers.get("Origin"); kind = self.headers.get("Content-Type") or ""
        full = door.all()
        if not name or self.path not in family.OPEN and not full or not o or o.split("//")[-1] != self.headers.get("Host"): return self.send(403, {"error": "Not for guests."})
        if self.path == "/api/you": door.forget(name); return self.send(200, {"lines": []})      # "Forget me": his own talk, never the owner's memory
        if self.path not in family.OPEN or full and self.path == "/api/warm/brain": return H.do_POST(self)
        try: n = int(self.headers.get("Content-Length") or 0)
        except ValueError: n = -1
        if self.path == "/api/warm/brain": return self.send(200, {})
        if self.path == "/api/warm/ears":
            if ears.there(): threading.Thread(target=ears.warm, daemon=True).start()
            return self.send(200, {})
        if self.path == "/api/hear":
            if not kind.startswith("audio/") or not 0 < n < 3_000_000 or not ears.there(): return self.send(400, {"error": "I could not hear that."})
            r = ears.hear(self.rfile.read(n)); return self.send(400, {"error": "I could not hear that."}) if "error" in r else self.send(200, r)
        if "json" not in kind or not 0 <= n < 5000: return self.send(400, {"error": "bad request"})
        try: d = json.loads(self.rfile.read(n) or b"{}"); d = d if isinstance(d, dict) else {}
        except ValueError: return self.send(400, {"error": "bad request"})
        if self.path == "/api/hold": return self.carry({"clip": bee.hold()}, d.get("wav"))
        if self.path == "/api/next":
            with lock, bee.talk_of(door.talk(name), full): r = bee.next_record(*wish(d))
            return self.carry(r, d.get("wav"))
        if self.path == "/api/reset": door.forget(name); return self.send(200, {})
        t = str(d.get("text", "")).strip()[:400]
        if not (t or d.get("silent")) or not bee.clips: return self.send(400, {"error": "nothing to say"})
        no = "" if full and brain.settings()["model"] == brain.OFFLINE else door.may()      # the limit guards the owner's free questions at Google
        if no: return self.send(429, {"error": no})
        with lock, bee.talk_of(door.talk(name), full): r = bee.reply(t, silent=not t, more=bool(d.get("more"))); r = {**r, "room": bee.room()}
        self.carry(r if full else {**r, "note": "", "brain": "", "room": None}, d.get("wav"))      # what a guest says is not saved


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))      # when the app is stopped, its helpers stop too
    bee.voice.ears = understood; threading.Thread(target=bee.voice.there, daemon=True).start(); threading.Thread(target=watch, daemon=True).start()      # the stand-in voice is built the first time (3 seconds)
    s = status(); print(f"Static is on the air: http://localhost:{PORT}   ({s['clips']} clips, {'Gemini brain' if s['key'] else 'simple brain, no key yet'})", flush=True)
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", PORT+1), Guest).serve_forever, daemon=True).start()      # only the link program reaches this door
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
