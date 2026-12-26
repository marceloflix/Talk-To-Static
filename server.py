"""Bumblebee radio. Start:  python3 server.py   then open http://localhost:8765 in Chrome."""
import base64, functools, gzip, json, random, os, re, signal, struct, time, subprocess, sys, tempfile, threading, urllib.error
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import brain, family, talks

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
        except (OSError, ValueError): pass


def wish(d): return str(d.get("text", ""))[:400], [str(x) for x in d["had"][:200]] if isinstance(d.get("had"), list) else []


def status():
    c = bee.clips.values()
    return {"faint": random.sample([x["id"] for x in c if x["dur"] > 1.6] or [0], min(12, sum(x["dur"] > 1.6 for x in c) or 1)), "clips": len(c), "words": len({x["text"].lower() for x in bee.single.values()}), "verified": sum(bool(x.get("verified")) for x in c), "key": bool(brain.key()), **brain.settings(), "models": {k: v for k, v in brain.MODELS.items() if k != brain.OFFLINE or brain.local_brain.there()}, "ears": ears.there(), "recordings": os.path.isdir(RAW)}


class Ears:
    """The offline listener (models/ears-small.en), started the first time it is needed."""
    def __init__(self): self.p = None; self.lock = threading.Lock(); self.last = 0
    def there(self): return os.path.exists(os.path.join(ROOT, ".venv/bin/python")) and os.path.exists(os.path.join(ROOT, "models/ears-small.en/model.bin"))
    def start(self):
        if self.p is None or self.p.poll() is not None:
            self.p = subprocess.Popen([os.path.join(ROOT, ".venv/bin/python"), os.path.join(ROOT, "tools/ears.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True); self.p.stdout.readline()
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


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send(self, code, body, kind="application/json", more=()):
        b = body if isinstance(body, bytes) else json.dumps(body).encode(); part = re.match(r"bytes=(\d+)-(\d*)$", self.headers.get("Range") or "") if code == 200 and kind.startswith(("audio/", "video/")) else None
        if part and int(part[1]) < len(b): a, z = int(part[1]), min(int(part[2] or len(b)-1), len(b)-1); code, more, b = 206, [*more, ("Content-Range", f"bytes {a}-{z}/{len(b)}")], b[a:z+1]      # an iPhone asks for a record in pieces
        if len(b) > 900 and not kind.startswith(("audio/", "video/", "image/", "font/")) and "gzip" in (self.headers.get("Accept-Encoding") or ""): b = gzip.compress(b, 6); more = [*more, ("Content-Encoding", "gzip"), ("Vary", "Accept-Encoding")]
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(b)))
        for k, v in more: self.send_header(k, v)
        if kind.startswith(("audio/", "video/")): self.send_header("Accept-Ranges", "bytes")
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
        if p == "/lib.json": return self.send(200, [*bee.clips.values(), *bee.single.values()])
        if p == "/api/family": return self.send(200, door.status())
        self.file(p)

    def file(self, p, more=()):
        base, name = (os.path.join(LIB, "clips"), p[7:]) if p.startswith("/clips/") else (os.path.join(LIB, "music"), p[7:]) if p.startswith("/music/") else (WEB, p.lstrip("/") or "index.html")
        f = os.path.realpath(os.path.join(base, name)); f, end = os.path.splitext(f); kind = TYPES.get(end); turn = base != WEB and end in (".wav", ".mp3"); f += ".ogg" if turn else end
        if not f.startswith(os.path.realpath(base) + os.sep) or not kind or not os.path.isfile(f): return self.send(404, {"error": "not found"})
        b = other(f, end) if turn else open(f, "rb").read(); self.send(200, b, kind, more) if b else self.send(404, {"error": "not found"})

    def do_POST(self):
        if self.path == "/api/hear" and self.local() and (self.headers.get("Content-Type") or "").startswith("audio/") and self.headers.get("Origin"):
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 < n < 8_000_000 or not ears.there(): return self.send(400, {"error": "I could not hear that."})
            r = ears.hear(self.rfile.read(n)); return self.send(400 if "error" in r else 200, r)
        if self.path in ("/api/warm/ears", "/api/warm/brain") and self.local():
            if self.path.endswith("ears") and ears.there(): threading.Thread(target=ears.warm, daemon=True).start()
            if self.path.endswith("brain") and brain.settings()["model"] == brain.OFFLINE: threading.Thread(target=brain.local_brain.start, daemon=True).start()
            return self.send(200, {})
        if not self.local() or "json" not in (self.headers.get("Content-Type") or ""): return self.send(403, {"error": "local only"})
        try:
            d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 20000)) or b"{}")
        except ValueError:
            return self.send(400, {"error": "bad request"})
        if self.path == "/api/say":
            t = str(d.get("text", "")).strip()
            if not bee.clips: return self.send(400, {"error": "No clips yet. Feed me first: python3 feed.py recordings"})
            if not (t or d.get("silent")): return self.send(400, {"error": "nothing to say"})
            with lock:
                r = bee.reply(t, silent=not t, more=bool(d.get("more")))
                if not d.get("test"): talk.answer(t, r, str(d.get("quick") or "")[:80])
            return self.send(200, r)
        if self.path == "/api/hold": return self.send(200, {"clip": bee.hold()})      # while he thinks, so without the lock
        if self.path == "/api/next":                     # the record is over and nobody said anything
            with lock: return self.send(200, bee.next_record(*wish(d)))
        if self.path == "/api/react": return self.send(200, {"clip": bee.react(str(d.get("text", ""))[:400]) if bee.clips else None})      # hands-free: a short piece at once
        if self.path == "/api/reset":                    # the red button: he forgets the talk, and the helpers on this laptop start fresh
            off = brain.local_brain.brain; off.last = 0; off.stop(); ears.again()      # first the helpers: an answer that hangs lets go of the lock
            with lock: bee.fresh(); talk.end()
            if brain.settings()["model"] == brain.OFFLINE: threading.Thread(target=off.start, daemon=True).start()
            return self.send(200, {})
        if self.path == "/api/flag":
            L, how = d.get("ids"), d.get("how"); word = {"bad": "threw", "good": "liked", "": "undid"}.get(how)
            if word is None or not isinstance(L, list) or not 0 < len(L) < 20 or not all(type(i) in (int, str) for i in L): return self.send(400, {"error": "bad request"})
            with lock:
                for i in L:
                    if isinstance(i, str) and bee.records.mark(i, how): talk.note(**{word: i})      # a record
                known = {i for i in L if i in bee.clips or i in bee.single or i in flags()}
                if known:
                    talk.note(**{word: " + ".join((bee.clips.get(i) or bee.single.get(i) or {"text": f"clip {i}"})["text"] for i in L if i in known)}, ids=sorted(known))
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
    def carry(self, r, wav=False):
        """The sounds travel inside the answer (snd): a guest far away would lose another trip there and back to ask for them"""
        def one(i):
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
        if p == "/api/status":
            s = status(); return self.send(200, {**{k: s[k] for k in ("faint", "clips", "words", "verified", "ears")}, "guest": True}, more=self.SAFE)
        if p not in ("/", "/snd/dial.json") and (p.endswith((".html", ".json")) or p.startswith("/api/")): return self.send(404, {"error": "not found"})
        if os.path.exists(os.path.join(WEB, "img/light", os.path.basename(p))) and p.startswith("/img/"): p = "/img/light/" + os.path.basename(p)      # half as heavy: the upload at home is slow
        self.file(p, [*self.SAFE, *([("Cache-Control", "private, max-age=86400")] if p.startswith(("/clips/", "/music/", "/img/", "/fonts/", "/snd/", "/trailer")) else [])])
    def do_POST(self):
        name, o = self.name(), self.headers.get("Origin"); kind = self.headers.get("Content-Type") or ""
        if not name or self.path not in family.OPEN or not o or o.split("//")[-1] != self.headers.get("Host"): return self.send(403, {"error": "Not for guests."})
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
            with lock, bee.talk_of(door.talk(name)): r = bee.next_record(*wish(d))
            return self.carry(r, d.get("wav"))
        if self.path == "/api/reset": door.forget(name); return self.send(200, {})
        t = str(d.get("text", "")).strip()[:400]
        if not (t or d.get("silent")) or not bee.clips: return self.send(400, {"error": "nothing to say"})
        no = door.may()
        if no: return self.send(429, {"error": no})
        with lock, bee.talk_of(door.talk(name)): r = bee.reply(t, silent=not t, more=bool(d.get("more")))
        self.carry({**r, "note": "", "brain": ""}, d.get("wav"))      # what a guest says is not saved


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))      # when the app is stopped, its helpers stop too
    threading.Thread(target=watch, daemon=True).start()
    s = status(); print(f"Static is on the air: http://localhost:{PORT}   ({s['clips']} clips, {'Gemini brain' if s['key'] else 'simple brain, no key yet'})", flush=True)
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", PORT+1), Guest).serve_forever, daemon=True).start()      # only the link program reaches this door
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
