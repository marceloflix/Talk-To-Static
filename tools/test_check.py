"""Test the checker without a key: a pretend listener returns known word times, some of them wrong on purpose."""
import json, os, shutil, subprocess, sys, tempfile, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_clips as c
D = tempfile.mkdtemp(); raw, lib = D+"/raw", D+"/lib"; os.makedirs(raw); rng = np.random.default_rng(3); SR = c.SR; J = []; truth = {}
LINES = ["Wait a minute.", "How about that?", "Good night, old friend.", "That's it."]
for n in range(24):
    text = LINES[n % 4]; W = [("Well,", .5, .8), ("sir.", .85, 1.2)]; t = 1.2 + rng.uniform(.4, 1.2); i0 = len(W)
    for w in text.split(): W.append((w, round(t,3), round(t+.28,3))); t += .36
    t += rng.uniform(.3, .8); W += [("Yes,", round(t,3), round(t+.3,3)), ("Tom.", round(t+.36,3), round(t+.7,3))]; x = rng.normal(0, .002, int((t+1.5)*SR))
    for w, a, b in W: k = np.arange(int(a*SR), int(b*SR)); x[k] += .25*np.sin(2*np.pi*(180+40*(n%5))*k/SR)*np.hanning(len(k))**.3
    subprocess.run(["ffmpeg","-y","-v","error","-f","s16le","-ar",str(SR),"-ac","1","-i","-","-b:a","128k",f"{raw}/{n}.mp3"], input=(x*32000).astype(np.int16).tobytes(), check=True)
    J.append(dict(id=n, text=text, tag="t", show="s", episode="e")); truth[n] = (W[i0][1], W[i0+len(text.split())-1][2])
    # like the real listener, each word is reported as lasting until the next one starts
    J[-1]["_W"] = [(w, a, W[k+1][1] if k+1 < len(W) and W[k+1][1]-b < .1 else b+.05) for k, (w, a, b) in enumerate(W)]
json.dump([{k: v for k, v in j.items() if k != "_W"} for j in J], open(raw+"/jobs.json","w"))
size = lambda g: sum(len(c.decode(f"{raw}/{j['id']}.mp3")) + int(c.GAP*SR) for j in g); GROUPS = {size(J[i:i+c.PER]): J[i:i+c.PER] for i in range(0, len(J), c.PER)}
def fake(x, key):                                        # questions can arrive in any order, so recognise them by their length
    p = 0; out = []
    for j in GROUPS[len(x)]: out += [(w, a+p, b+p) for w, a, b in j["_W"]]; p += len(c.decode(f"{raw}/{j['id']}.mp3"))/SR + c.GAP
    return out
def tired(x, key):
    if GROUPS[len(x)][0] is not J[0]: raise RuntimeError("free limit used up")
    return fake(x, key)
class Second:                                            # knows every finished clip by its sound length, and mishears three of them on purpose
    ids = set()
    def __call__(self, x, key): return self.answer.pop(len(x))
real_prove = c.prove
def prove(lib2, C, memo, key, listen, batch=150):
    s = Second(); s.answer = {}; import random; P = json.load(open(memo)) if os.path.exists(memo) else {}; T = [q for q in C if str(q["id"]) not in P]; T = [q for g in range(0, len(T), 1500) for q in random.Random(4).sample(T[g:g+1500], len(T[g:g+1500]))]; wrong = Second.ids = Second.ids or {q["id"] for q in T[:3]}
    for g in range(0, len(T), batch):
        at = SR//2; W = []
        for q in T[g:g+batch]:
            n = len(c.decode(f"{lib2}/clips/{q['id']}.ogg")); w = ["banana"] if q["id"] in wrong else q["text"].split(); W += [(v, (at+n*k/len(w))/SR, (at+n*(k+1)/len(w))/SR) for k, v in enumerate(w)]; at += n+int(1.1*SR)
        s.answer[at] = W
    return real_prove(lib2, C, memo, key, s, batch)
c.prove = prove
C, bad, left = c.run(raw, lib, "none", tired); assert left == 4, left                                         # stops early...
C, bad, left = c.run(raw, lib, "none", fake); assert left == 0, left                                          # ...and finishes later
assert len(bad) >= 3 and not Second.ids & {q["id"] for q in C}, bad                                            # misheard clips are thrown out
assert sorted(os.listdir(lib+"/clips")) == sorted(f"{q['id']}.ogg" for q in C) and all(q["verified"] for q in C)
lines = {q["text"] for q in C if q["kind"] == "line"}; assert len(lines & set(LINES)) >= 3, lines
real = c.harvest.choose; c.harvest.choose = lambda F: [q for q in real(F) if q["kind"] != "line"]; again, _, _ = c.run(raw, lib, "none", fake); c.harvest.choose = real      # new shows take every place on the list: what passed before stays
assert {q["id"] for q in again if q["kind"] == "line"} >= {q["id"] for q in C if q["kind"] == "line"} and not Second.ids & {q["id"] for q in again}, "good sentences got lost"
err = []
for q in C:                                              # a clip must hold its words and little else
    want = sum(1 for _ in q["text"].split())*.36-.08; err.append((q["voice"][1]-q["voice"][0]-want, q["text"]))
assert max(abs(e) for e, _ in err) < .22, sorted(err, key=lambda e: -abs(e[0]))[:5]
demo = {"steps":[{"type":"model_output","content":[{"type":"text","text":"Hello world","annotations":[{"type":"word_info","text":"Hello","start_offset":"0.100s","end_offset":"0.400s"},{"type":"word_info","text":"world","start_offset":"0.500s","end_offset":"0.800s"}]}]}]}
assert c.words(demo) == [("Hello",.1,.4),("world",.5,.8)]
print("checker OK: continues after an early stop, misheard clips thrown out, every kept clip holds its words and little else"); shutil.rmtree(D)
