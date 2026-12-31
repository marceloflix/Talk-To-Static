"""The stand-in voice: it says the one word that no old show has, so that Static can finish a sentence. Optional: Set up > Stand-in voice

Static takes a real old line first, then his own sentence out of old pieces, and only then one made word in it ("Do you like" + "Puerto Rico"). Always with the sound of an old radio, so it is the same everywhere.
The voice is Kanti Tiny (https://github.com/kantiai/kanti-tts, Apache-2.0, folder voice): 250 KB, plain C, no internet, 0.06 seconds for a word. It is built the first time, that needs a C compiler; without one the switch is not there.

Every made word is checked too, no exceptions: voice/words.txt is the list of what the ears of this laptop understood (tools/made_words.py). A word that is not on it is a wish: the ears listen to it after the talk, and the next time Static can say it (library/made.json, with what you threw out).
"""
import functools, io, json, os, re, shutil, subprocess, tempfile, threading, wave, zlib
from collections import OrderedDict
from plain import plain                                  # tools/plain.py: brain.py puts that folder on the path

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voice"); EXE = os.path.join(HERE, "kanti"); SR = 24000
SRC = [os.path.join(HERE, f) for f in ("kanti.c", "engine/kt.c", "engine/g2p.c")]
ENDS = ".?,"                                             # how it is said: at the end, as a question, or in the middle of a sentence
working = threading.Lock(); tone = None

def compile():
    """-> True when the voice is there. Made once, about 3 seconds"""
    with working:
        if os.path.exists(EXE) and os.path.getmtime(EXE) >= max(map(os.path.getmtime, SRC)): return True
        cc = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
        if not cc: return False
        try: subprocess.run([cc, "-O3", "-std=c99", "-ffp-contract=off", "-I", os.path.join(HERE, "engine"), '-DKT_WEIGHTS="kt_weights.h"', *SRC, "-o", EXE + ".new", "-lm"], check=True, capture_output=True, timeout=120); os.replace(EXE + ".new", EXE); return True
        except (OSError, subprocess.SubprocessError): return False

def clean(text):
    """-> the voice itself, without the old radio"""
    f = tempfile.mktemp(".wav")
    try: subprocess.run([EXE, text, f], check=True, capture_output=True, timeout=20); return wave.open(f).readframes(10**8)
    finally:
        if os.path.exists(f): os.remove(f)

def make(text):
    """-> the sound of these words as an old radio would play it (24 kHz), as loud as the old words"""
    global tone
    import numpy as np
    if tone is None: tone = np.load(os.path.join(HERE, "old_radio.npy")).astype(float)      # from the clean voice to the colour of 250 old words (tools/made_words.py tone)
    x = np.frombuffer(clean(text), np.int16)/32768; e = np.array([x[a:a+240].std() for a in range(0, len(x)-240, 240)]); on = np.where(e > .006)[0]; x = x[max(0, on[0]*240-480):on[-1]*240+960]
    x = np.convolve(x, tone)[512:512+len(x)]; x = np.tanh(2.2*x/x.std()*.3)/2.2 + np.random.default_rng(1).normal(0, .0006, len(x))      # a little warm and rough, like a tube
    x *= .095/x.std(); x[:120] *= np.linspace(0, 1, 120); x[-240:] *= np.linspace(1, 0, 240); return x*min(1, .98/abs(x).max())

def pack(x):
    import numpy as np
    b = io.BytesIO(); w = wave.open(b, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1)*32767).astype(np.int16).tobytes()); w.close(); return b.getvalue()

@functools.lru_cache(20000)
def same(want, heard):
    """The same words, or words that sound exactly the same: "cat's" and "cats", "seen" and "scene" (then the voice says them the same way too)"""
    a, b = " ".join(plain(want)), " ".join(plain(heard))
    try: return bool(b) and (a == b or len(b) < 2*len(a)+4 and clean(a + ".") == clean(b + "."))
    except Exception: return False                       # nothing it can say ("\u03c6")

class Voice:
    def __init__(self, lib):
        self.file = os.path.join(lib, "made.json"); self.ears = None; self.ready = None; self.known, self.sounds, self.wishes = {}, OrderedDict(), []      # ears: what the server hears with, bytes -> words. known: id -> (words, end)
        try: d = json.load(open(self.file, encoding="utf-8"))
        except (OSError, ValueError): d = {}
        self.mine, self.no = d.get("ok", {}), set(d.get("no", [])); self.ok = {}
        try: self.ok = dict(l.rstrip("\n").split("\t") for l in open(os.path.join(HERE, "words.txt"), encoding="utf-8") if "\t" in l)
        except OSError: pass
    def there(self):
        if self.ready is None:
            try: self.ready = compile() and len(make("Hello.")) > 2000
            except Exception: self.ready = False         # no numpy, or it does not run on this computer
        return self.ready
    def can(self, t, end):
        """May the voice say these words with this end? -> the end it uses, or None. t: the words as tools/plain.py writes them"""
        if t in self.no: return None
        L = self.mine.get(t) or self.ok.get(t, ""); return end if end in L else "." if end == "," and "." in L else None
    HALF = re.compile(r"\b(?:a|an|the|of|to|in|on|at|for|with|and|or|but|my|your|his|her|our|their|is|are|was|were|be|i|you|we|they|he|she|it|that|this|those|these|shall|will)$")      # "plan the", "mars is": the start of something, not worth a check
    def new(self, t): return len(t) > 1 and not self.HALF.search(t) and not (t in self.no or t in self.mine or t in self.ok or re.search(r"[^a-z' ]", t))      # nobody listened to it yet
    def part(self, words, end):
        i = f"made-{zlib.crc32((words + end).encode()):08x}"; self.known[i] = (words, end); return {"id": i, "text": words, "made": True, "show": ""}
    def sound(self, i):
        """-> (the sound as a wav file, how long it is), or None"""
        if i not in self.sounds:
            if i not in self.known: return None
            try: x = make("".join(self.known[i]))
            except Exception: self.ready = False; return None
            self.sounds[i] = (pack(x), round(len(x)/SR, 3))
            while len(self.sounds) > 200: self.sounds.popitem(last=False)
        return self.sounds[i]
    def card(self, p):
        """What the page gets of a made word, like brain.card"""
        s = self.sound(p["id"]); return s and {"id": p["id"], "text": p["text"], "dur": s[1], "voice": [.02, round(s[1]-.03, 3)], "made": True, "show": "", "from": {"show": "Stand-in voice", "title": "A made word, no old show has it"}}
    def listen(self, words, end):
        """Do the ears understand it? None: nobody is listening"""
        try: heard = self.ears and self.ears(self.sound(self.part(words, end)["id"])[0])
        except Exception: heard = None
        return None if heard is None else same(words, heard)
    def could(self, x):
        """A whole made sentence that nobody checked yet, or None: too long, thrown out, or with numbers"""
        x = re.sub(r"\s+", " ", x).strip(); w = plain(x); words = x.rstrip(".!?, ")
        return self.part(words, "?" if x.endswith("?") else ".") if 2 <= len(w) <= 10 and " ".join(w) not in self.no and not re.search(r"\d", words) else None
    def sentence(self, x):
        """A whole made sentence, only when the ears understand it now"""
        if not (p := self.could(x)): return None
        words, end = self.known[p["id"]]; t = " ".join(plain(x))
        if not self.can(t, end):
            if not self.listen(words, end): return None
            self.learnt(t, end)
        return p
    def learnt(self, t, end): self.mine[t] = "".join(e for e in ENDS if e == end or e in self.mine.get(t, "")); self.keep()
    def want(self, t):
        if t not in self.wishes and self.new(t): self.wishes = [*self.wishes, t][-24:]
    def study(self, most=3, stop=lambda: False):
        """After a talk: the ears listen to a few words that were missing. The next time Static can say them. stop: somebody talks again, and Static needs the whole laptop for the answer"""
        for t in self.wishes[-most:]:
            L = [None if stop() else self.listen(t, e) for e in ENDS]
            if None in L: return                         # the ears sleep, or somebody talks: another time
            self.wishes.remove(t); self.mine[t] = "".join(e for e, ok in zip(ENDS, L) if ok); self.keep()      # "": not to be understood, so it is not tried again
    def mark(self, i, how):
        """The x or the ✓ on a made word. False: it is not one of these"""
        if i not in self.known: return False
        t = " ".join(plain(self.known[i][0])); self.no = self.no | {t} if how == "bad" else self.no - {t}; self.keep(); return True
    def keep(self):
        try:
            with open(self.file + ".new", "w", encoding="utf-8") as f: json.dump({"ok": self.mine, "no": sorted(self.no)}, f, ensure_ascii=False)
            os.replace(self.file + ".new", self.file)
        except OSError: pass
