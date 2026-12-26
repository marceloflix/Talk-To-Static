"""Two small models that run on this laptop:
   brain    answers when Google can't be reached, or when you choose "Offline"
   meaning  finds lines that MEAN the same thing, even with other words (always on, uses very little)"""
import atexit, glob, json, os, secrets, socket, subprocess, threading, time, urllib.request, zlib
ROOT = os.path.dirname(os.path.abspath(__file__)); DIR = os.path.join(ROOT, "models"); KEY = secrets.token_hex(16)      # the key: so that no web page can talk to the models
try: import numpy as np
except ImportError: np = None


def where():
    """The search by meaning is five times faster on the graphics card (0.25 instead of 1.3 seconds for one answer) and takes 400 MB of it. Only when the offline brain still fits next to it; while the laptop listens to shows it stays on the processor"""
    if os.environ.get("LEARN_ON"): return os.environ["LEARN_ON"]
    try: return "99" if int(subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout.split()[0]) > 2400 else "0"
    except Exception: return "0"


class Model:
    def __init__(self, files, port, args):
        self.files, self.port, self.args, self.p, self.lock = files, port, args, None, threading.Lock(); atexit.register(self.stop)

    def file(self): return next((f"{DIR}/{f}" for f in self.files if os.path.exists(f"{DIR}/{f}")), None)

    def program(self): return next((f for n in ("llama-server", "llama-server.exe") for f in glob.glob(f"{DIR}/brain/bin/**/{n}", recursive=True)), None)

    def there(self): return bool(self.file() and self.program())

    def up(self):
        try: return json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=1)).get("status") == "ok"
        except Exception: return False

    def start(self, wait=60):
        """Starts the model if it is not running. The very first start builds it for this graphics card and takes longer."""
        self.last = time.time()
        if self.p and self.p.poll() is None and self.up(): return True
        with self.lock:
            if not self.p or self.p.poll() is not None:
                if not self.there(): return False
                libs = {os.path.dirname(f) for f in glob.glob(f"{DIR}/brain/bin/**/*.so*", recursive=True)}; env = dict(os.environ, LD_LIBRARY_PATH=":".join([*libs, "/usr/lib/wsl/lib"]))
                with socket.socket() as q: q.bind(("127.0.0.1", 0)); self.port = q.getsockname()[1]      # always a free door, so an old helper can't be in the way
                with open(self.file()+".log", "w") as log: self.p = subprocess.Popen([self.program(), "-m", self.file(), "--host", "127.0.0.1", "--port", str(self.port), "--api-key", KEY, *(a() if callable(a) else a for a in self.args)], env=env, stdout=log, stderr=subprocess.STDOUT)
            t = time.time()
            while time.time()-t < wait:
                if self.up(): return True
                if self.p.poll() is not None: return False
                time.sleep(.2)
            return False

    def stop(self):
        if self.p and self.p.poll() is None:
            self.p.terminate()
            try: self.p.wait(2)
            except subprocess.TimeoutExpired: self.p.kill()      # it hangs and does not listen

    last = 0                                             # when it was asked something for the last time
    def post(self, path, body, timeout):
        self.last = time.time()
        q = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": "Bearer "+KEY})
        return json.load(urllib.request.urlopen(q, timeout=timeout))


DRAFTS = 8                                               # so many answers he writes at the same time; Static says the one his clips can really say
BRAINS = {"qwen": "brain/qwen.gguf", "gemma": "brain/gemma.gguf"}      # you pick one in Set up, get_brain.py downloads it
WINDOW = 4096                                            # pieces of words he can see at once. The papers allow Qwen 262,144 and Gemma 131,072, but this laptop reads only 180 a second and has a small graphics card
ROOM = 1200                                              # of these for the talk itself, about 40 turns; the rest is for his answers. Then the oldest part goes (compact in brain.py)
brain = Model(list(BRAINS.values()), 8799, ["-ngl", "99", "-c", str(WINDOW), "-np", str(DRAFTS), "-kvu", "-t", "4", "--reasoning-budget", "0"])
# EmbeddingGemma knows many languages: Spanish questions find the right line (20 of 20, the small English one 3 of 20)
meaning = Model(["meaning/gemma300.gguf"], 8798, ["--embeddings", "--pooling", "mean", "-ngl", where, "-c", "4096", "-b", "512", "-ub", "512", "-np", "8", "-t", "4"])
there, start = brain.there, brain.start
def names(): return [n for n, f in BRAINS.items() if os.path.exists(f"{DIR}/{f}")]
def size(text): return len(text)//4 + 6                  # about so many pieces, a bit too many on purpose


def use(name):
    """Which of the two small brains answers from now on. The other one goes, only one of them fits on the graphics card"""
    L = sorted(BRAINS.values(), key=lambda f: f != BRAINS.get(name, brain.files[0]))
    if L[0] != brain.files[0]: brain.files = L; brain.stop()


def talk(msgs, most, timeout, **more):
    if not brain.start(): raise OSError("the offline brain did not start")
    r = brain.post("/v1/chat/completions", {"messages": msgs, "max_tokens": most, "cache_prompt": True, "chat_template_kwargs": {"enable_thinking": False}, **more}, timeout)
    return [(c["message"].get("content") or "").split("</think>")[-1].strip() for c in r["choices"]]


def write(msgs, most=26, n=DRAFTS, timeout=45):
    """-> n different short answers to the last message, written at the same time. (Tried: a rule that only allows words he has clips for. Worse and slower: "no" was missing, so it became "noise")"""
    return talk(msgs, most, timeout, n=n, temperature=1.0, top_p=.95, stop=["\n"])


def read(msgs):
    """He reads the talk in advance, so that the next answer does not wait for it"""
    try: talk(msgs, 1, 40)
    except Exception: pass


def choose(msgs, L, timeout=20):
    """-> the best of at most 16 answers. He sees them as a list and may only write one letter: wittier than letting him write the line again, and quicker"""
    A = "ABCDEFGHIJKLMNOP"; L = L[:len(A)]; ask = "\n\n(Which reply fits best as the next line of this talk, answers what was just said and is the funniest?\n" + "\n".join(f"{a}) {t}" for a, t in zip(A, L)) + "\nWrite only the letter.)"
    out = talk([*msgs[:-1], {**msgs[-1], "content": msgs[-1]["content"]+ask}], 2, timeout, temperature=0, grammar=f"root ::= [{A[:len(L)]}]")[0]
    return L[A.index(out[0])] if out and out[0] in A[:len(L)] else L[0]


def vectors(texts, timeout=20):
    """-> one row per text; two rows point the same way when the texts mean the same"""
    r = meaning.post("/v1/embeddings", {"input": ["task: sentence similarity | query: "+t for t in texts]}, timeout)["data"]; V = np.array([d["embedding"] for d in sorted(r, key=lambda d: d["index"])], np.float32)
    V = V[:, :256]                             # the first 256 numbers are as good as all 768, and four times lighter
    return V/np.linalg.norm(V, axis=1, keepdims=True)


class Meaning:
    """Search by meaning. Prepares itself in the background; until it is ready the word search does the work."""
    def __init__(self, clips, memo, before=None):        # clips: {id: text}; before: the search until now, it goes on working while this one learns the new lines
        self.ids, self.V, self.memo, self.ready = [], None, memo.replace(".npz", "_gemma.npz"), False; self.clips = dict(clips)
        if before is not None and before.V is not None: keep = [n for n, i in enumerate(before.ids) if self.clips.get(i) == before.clips.get(i)]; self.ids, self.V = [before.ids[n] for n in keep], before.V[keep]
        if np is not None and meaning.there() and clips: threading.Thread(target=self.prepare, daemon=True).start()

    def prepare(self):
        try:
            old, mark = {}, {i: zlib.crc32(t.encode()) for i, t in self.clips.items()}      # mark: which words a row belongs to, so that changed words are learned again
            if os.path.exists(self.memo):
                with np.load(self.memo) as f:
                    for i, v, m in zip(f["ids"].tolist(), f["V"], f["mark"].tolist() if "mark" in f.files else [None]*len(f["ids"])):
                        if m is None or mark.setdefault(i, m) == m: old[i] = v
            new = [i for i in self.clips if i not in old]
            if not meaning.start(): return
            def save(ids, V):
                with open(f"{self.memo}.{os.getpid()}", "wb") as f: np.savez(f, ids=np.array(ids), V=V.astype(np.float16), mark=np.array([mark.get(i, 0) for i in ids], np.int64))
                os.replace(f"{self.memo}.{os.getpid()}", self.memo)
            for g in range(0, len(new), 64):
                old.update(zip(new[g:g+64], vectors([self.clips[i] for i in new[g:g+64]], 60).astype(np.float16)))
                if g % 1920 == 1856: save(list(old), np.stack(list(old.values()))); print(f"meaning: {g+64} of {len(new)} new lines learned", flush=True)      # nothing is lost when it is stopped
            ids = list(self.clips); V = np.stack([old[i] for i in ids]).astype(np.float32)
            if new or len(old) != len(ids): save(ids, V)
            self.ids, self.V, self.ready = ids, V, True
        except Exception as e: print("meaning search is off:", repr(e)[:200], flush=True)

    def near(self, texts, k=12):
        """-> for each text the clips that are closest in meaning: [[(id, how close), ...], ...] or None when not ready"""
        if self.V is None or not texts: return None
        ids, V = self.ids, self.V
        try: S = vectors(list(texts), 3) @ V.T
        except Exception: return None
        S = 1.032*S - .05                      # on the scale of the search before, so that all limits in brain.py stay right (measured)
        return [[(ids[i], float(s[i])) for i in np.argsort(-s)[:k]] for s in S]
