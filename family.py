"""The family link: people you choose talk to Static from their own phone or computer, while this laptop is on.
A small program from Cloudflare (cloudflared, no account) gives a secure address for a second door of the app, on port 8766. Behind that door a guest can talk, listen and
start over, and nothing else: no key, no settings, no throwing clips away. The address holds a secret word; without it the door stays shut. A new link kills the old one.
python3 family.py all: for a while guests get every option and setting that the owner has (their talk stays their own, and the owner's talks and memory stay closed). It ends when the link is turned off, or with: python3 family.py normal"""
import datetime, hmac, json, os, re, secrets, signal, subprocess, threading, time

DAY = 150             # answers a day for all guests together: about 300 of Google's 500 free questions, the rest stays for the owner
MINUTE = 12           # answers a minute for all guests together
COME = re.compile(r"^/come/([\w-]{20,})/?$")
OPEN = ("/api/say", "/api/hold", "/api/next", "/api/reset", "/api/hear", "/api/warm/ears", "/api/warm/brain")      # what a guest may ask for
FULL = "Static has talked enough for today. Come back tomorrow."
FAST = "One moment, everybody is talking at once. Try again in a minute."
SHUT = """<!DOCTYPE html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Talk to Static</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#17363c;color:#f6ecd2;font:20px/1.5 Georgia,serif;text-align:center;padding:24px;box-sizing:border-box}</style><p>Static is off the air.<br>This link does not work any more. Ask for a new one.</p>""".encode()


class Family:
    def __init__(self, file, port, program=os.path.expanduser("~/.local/bin/cloudflared")):
        self.file, self.port, self.program = file, port, program; self.guests, self.times = {}, []; self.lock = threading.Lock()
        try: self.d = json.load(open(file, encoding="utf-8"))
        except (OSError, ValueError): self.d = {}
        if self.d.get("pid") and not self.on(): self.d.update(pid=0, url="", secret="")

    def save(self):
        with open(self.file + ".new", "w", encoding="utf-8") as f: json.dump(self.d, f)
        os.chmod(self.file + ".new", 0o600); os.replace(self.file + ".new", self.file)

    # ---------- the link ----------
    def on(self):
        """Is the link program still running? It goes on when the app starts again, so the link stays the same"""
        try: return b"cloudflared" in open(f"/proc/{int(self.d.get('pid') or 0)}/cmdline", "rb").read()
        except (OSError, ValueError): return False
    def link(self): return f"{self.d['url']}/come/{self.d['secret']}" if self.d.get("url") and self.on() else ""
    def status(self): return {"there": os.path.exists(self.program), "link": self.link(), "today": self.today(), "most": DAY}
    def start(self):
        with self.lock:
            if self.link(): return self.link()
            self.halt(); log = self.file + ".log"; out = open(log, "w")
            p = subprocess.Popen([self.program, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{self.port}"], stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True); url, t = "", time.time()
            while time.time()-t < 30 and p.poll() is None:
                s = open(log, errors="ignore").read(); m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", s)
                if m and "Registered tunnel connection" in s: url = m[0]; break
                time.sleep(.3)
            if not url:
                if p.poll() is None: p.terminate()
                raise RuntimeError("I could not make a link. Is the internet on? Try again in a minute.")
            self.guests = {}; self.d.update(pid=p.pid, url=url, secret=secrets.token_urlsafe(18)); self.save(); return self.link()
    def stop(self):
        with self.lock: self.halt(); self.guests = {}; self.give(False)
    def all(self): return os.path.exists(self.file + ".all")      # a file of its own, so that it works while the app runs
    def give(self, on):
        """Every option and setting for the guests, or only talking and listening"""
        if on: open(self.file + ".all", "w").close()
        elif self.all(): os.unlink(self.file + ".all")
    def halt(self):
        if self.on():
            os.kill(self.d["pid"], signal.SIGTERM)
            for n in range(40):
                if n == 25: os.kill(self.d["pid"], signal.SIGKILL)      # off is off, also when it wants to say goodbye first
                try: os.waitpid(self.d["pid"], os.WNOHANG)
                except ChildProcessError: pass
                if not self.on(): break
                time.sleep(.1)
        self.d.update(pid=0, url="", secret=""); self.save()

    # ---------- the guests ----------
    def right(self, word): return bool(self.d.get("secret")) and hmac.compare_digest(word.encode(), self.d["secret"].encode())
    def guest(self, cookie):
        """The cookie of a guest is 'secret.name'. -> his name, or None: the door stays shut"""
        m = re.search(r"(?:^|;\s*)static=([\w-]+)\.([0-9a-f]{16})(?:;|$)", cookie or ""); return m[2] if m and self.right(m[1]) else None
    def cookie(self, name, safe): return f"static={self.d['secret']}.{name}; Path=/; Max-Age=2592000; HttpOnly; SameSite=Lax" + ("; Secure" if safe else "")
    def talk(self, name):
        """The own talk of this guest: nobody sees or hears the talk of somebody else"""
        if name not in self.guests and len(self.guests) >= 40: self.guests.pop(min(self.guests, key=lambda n: self.guests[n]["last"]))
        g = self.guests.setdefault(name, {"talk": {}, "last": 0}); g["last"] = time.time(); return g["talk"]
    def forget(self, name): self.guests.pop(name, None)
    def day(self): return str((datetime.datetime.now()-datetime.timedelta(hours=4)).date())      # Google's free questions come back at 4:00
    def today(self): return self.d.get("n", 0) if self.d.get("day") == self.day() else 0
    def may(self):
        """-> "" when there is an answer left, else why not"""
        with self.lock:
            now = time.time(); self.times = [t for t in self.times if now-t < 60]
            if self.today() >= DAY: return FULL
            if len(self.times) >= MINUTE: return FAST
            self.times.append(now); self.d.update(n=self.today()+1, day=self.day()); self.save(); return ""


if __name__ == "__main__":      # python3 family.py off: tools/work.sh pause uses it
    import sys
    f = Family(os.path.join(os.path.dirname(os.path.abspath(__file__)), "library/family.json"), 8766)
    if sys.argv[1:] == ["off"]: was = f.on(); f.stop(); print("the family link is off" if was else "", end="\n" if was else "")
    elif sys.argv[1:] in (["all"], ["normal"]): f.give(sys.argv[1] == "all"); print("guests have every option and setting, until the link is turned off" if f.all() else "guests can only talk and listen")
    else: print(f.link() or "no family link", "(with every option and setting)" if f.all() else "")
