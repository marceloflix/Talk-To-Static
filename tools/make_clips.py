"""Turn chosen cuts into finished clips that all sound alike: less noise, the same tone, even words, equal loudness, soft edges."""
import gc, json, os, random, subprocess, sys, time, numpy as np
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
SR = 48000; F = np.array([160,250,400,630,1000,1600,2500,4000,5600]); LOUD = -19.0        # loudness every clip is brought to, in dB
def patient(cmd, **how):                                 # when the computer is very busy, starting a program can fail for a moment
    for n in range(8):
        try: return subprocess.run(cmd, **how)
        except BlockingIOError:
            if n == 7: raise
            time.sleep(1+n)
def load(p, af=None, x=None, rate=SR):                      # a file, or a piece of sound already in memory
    src = ["-i", p] if x is None else ["-f","s16le","-ar",str(SR),"-ac","1","-i","-"]
    r = patient(["ffmpeg","-v","error","-threads","1","-filter_threads","1",*src,*(["-af", af] if af else []),"-ac","1","-ar",str(rate),"-f","s16le","-"],input=None if x is None else x.tobytes(),capture_output=True)
    if r.returncode or not r.stdout: raise OSError(f"could not read the sound: {r.stderr.decode(errors='replace')[:120]}")
    b = r.stdout
    return np.frombuffer(b, np.int16)
OPEN = [0]
def tidy():                                              # every reader and writer leaves its helpers behind: 14,000 threads after a few thousand clips read, 31,000 after 8,054 clips made, and then no program could start any more (2026-12-25 and 27)
    OPEN[0] += 1
    if OPEN[0] % 40 == 0: gc.collect()
def read(p, rate):                                       # a finished clip
    if av is None: return load(p, rate=rate)
    tidy()
    with av.open(p) as c: r = av.AudioResampler("s16", "mono", rate); out = [q.to_ndarray()[0] for f in c.decode(audio=0) for q in r.resample(f)] + [q.to_ndarray()[0] for q in r.resample(None)]
    return np.concatenate(out)
BAND = "highpass=f=95,lowpass=f=6800"
try: import av, fractions
except ImportError: av = None                            # works without it, but then every clip needs two extra programs and takes longer
def clean(x, nr, nf):
    """Cuts off the rumble and the hiss"""
    if av is None: return load(None, f"{BAND},afftdn=nr={nr}:nf={nf:.0f}", x)
    g = av.filter.Graph(); N = [g.add_abuffer(format="s16", sample_rate=SR, layout="mono", time_base=fractions.Fraction(1, SR)), g.add("highpass", "f=95"), g.add("lowpass", "f=6800"), g.add("afftdn", f"nr={nr}:nf={nf:.0f}"), g.add("aformat", "sample_fmts=s16"), g.add("abuffersink")]
    for a, b in zip(N, N[1:]): a.link_to(b)
    g.configure(); out = []; f = av.AudioFrame.from_ndarray(np.ascontiguousarray(x)[None], format="s16", layout="mono"); f.sample_rate = SR; f.pts = 0; f.time_base = fractions.Fraction(1, SR); N[0].push(f); N[0].push(None)
    while True:
        try: out.append(N[-1].pull().to_ndarray()[0])
        except (av.BlockingIOError, av.EOFError): break
    return np.concatenate(out)
def write(y, out):
    y = y.astype(np.float32)
    if av is None: subprocess.run(["ffmpeg","-y","-v","error","-f","f32le","-ar",str(SR),"-ac","1","-i","-","-c:a","libopus","-b:a","40k",out],input=y.tobytes(),check=True); return
    tidy()
    with av.open(out, "w", format="ogg") as c:
        s = c.add_stream("libopus", rate=SR, layout="mono"); s.bit_rate = 40000; f = av.AudioFrame.from_ndarray(np.ascontiguousarray(y)[None], format="flt", layout="mono"); f.sample_rate = SR; f.pts = 0
        for q in [*s.encode(f), *s.encode(None)]: c.mux(q)
def band(x):                                             # the same range the finished clip will have, for measuring only
    n = 1 << int(np.ceil(np.log2(max(len(x), 2)))); f = np.fft.rfftfreq(n, 1/SR); return np.fft.irfft(np.fft.rfft(x, n)/np.sqrt(1+(95/np.maximum(f, 1))**4)/np.sqrt(1+(f/6800)**4), n)[:len(x)].astype(np.float32)
def frames(x, n=960): k = len(x)//n; return x[:k*n].reshape(k, n)
def rms(x): return 10*np.log10(np.mean(np.square(x), axis=-1) + 1e-9)
def voiced(x): f = frames(x); r = rms(f); return f[r > r.max()-18] if len(f) else f
def tone(v):                                             # how the voice is spread over low, middle and high, in dB
    S = np.mean(np.abs(np.fft.rfft(v*np.hanning(v.shape[1]), 4096))**2, axis=0); f = np.fft.rfftfreq(4096, 1/SR)
    b = np.array([10*np.log10(S[(f > c/1.3) & (f < c*1.3)].mean()+1e-9) for c in F]); return b - b[2:7].mean()
def ear(x):                                              # loudness as an ear hears it: lows count less, highs a bit more
    n = 1 << int(np.ceil(np.log2(max(len(x), 2)))); f = np.fft.rfftfreq(n, 1/SR)
    return np.fft.irfft(np.fft.rfft(x, n) * (f/(f+90)) * (1 + .58*f/(f+1500)), n)[:len(x)].astype(np.float32)
def loudness(x): f = frames(ear(x)); r = rms(f); return float(10*np.log10(np.mean(10**(r[r > r.max()-14]/10)))) if len(r) else -90.
def even(y, start):
    """A clip that was cut again: its voice (from "start" to the end) gets the same loudness as every other clip"""
    for _ in range(3): y = y * 10**(float(np.clip(LOUD - loudness(y[int(start*SR):]), -12, 12))/20); p = np.abs(y); y = np.where(p > .6, np.sign(y)*(.6 + .3*np.tanh((p-.6)/.3)), y)
    return y.astype(np.float32)
def look(a):
    x, s, e = a; x = band(x.astype(np.float32)/32768); v = x[int(s*SR):int(e*SR)]
    if len(v) < SR*.18 or len(voiced(v)) < 4: return None
    r = rms(frames(x)); return dict(x_noise=float(np.quantile(r, .06)), snr=float(rms(voiced(v)).mean()-np.quantile(r, .06)), tone=tone(voiced(v)), loud=loudness(v))
def make(a):
    x, out, s, e, quiet_in, quiet_out, info, target = a
    if info is None: return None
    nr = 5 if info["snr"] > 34 else 9 if info["snr"] > 25 else 14
    x = clean(x, nr, np.clip(info['x_noise'], -75, -24)).astype(np.float32)/32768
    pre = min(.14, max(.03, quiet_in*.6)); post = min(.32, max(.05, quiet_out*.6)); i, j = max(0, int((s-pre)*SR)), min(len(x), int((e+post)*SR)); y = x[i:j]; a0, b0 = int(s*SR)-i, int(e*SR)-i
    if len(y) < SR*.2 or len(voiced(y[a0:b0])) < 4: return None
    g = np.clip(.8*(target - tone(voiced(y[a0:b0]))), -8, 7); g[-2:] = np.minimum(g[-2:], 4)                    # same tone, without blowing up hiss
    n = 1 << int(np.ceil(np.log2(len(y)+SR//4))); f = np.fft.rfftfreq(n, 1/SR)
    y = np.fft.irfft(np.fft.rfft(y, n) * 10**(np.interp(np.log(np.maximum(f, 20)), np.log(F), g)/20), n)[:len(y)]
    r = rms(frames(y, 480)); top = r.max(); k = np.ones(31)/31; w = (r > top-22).astype(float)                  # even out loud and quiet words
    slow = np.convolve(np.pad(np.where(w > 0, r, 0), 15, "edge"), k, "valid")/np.maximum(np.convolve(np.pad(w, 15, "edge"), k, "valid"), .15); ref = np.median(r[w > 0]); lift = np.clip(.5*(ref-slow), -5, 5)*(np.convolve(w, np.ones(9)/9, "same"))
    y = y * 10**(np.interp(np.arange(len(y)), np.arange(len(r))*480+240, lift)/20)
    for _ in range(3):                                   # loudness and a soft limit pull at each other, so settle in a few steps
        y = y * 10**((LOUD - loudness(y[a0:b0]))/20); p = np.abs(y); y = np.where(p > .6, np.sign(y)*(.6 + .3*np.tanh((p-.6)/.3)), y)
    fi, fo = int(min(.06, pre)*SR)+1, int(min(.22, post)*SR)+1; h = lambda n: .5-.5*np.cos(np.pi*np.arange(n)/n); y[:fi] *= h(fi); y[-fo:] *= h(fo)[::-1]
    write(y, out)
    v = y[a0:b0]; return dict(dur=round(len(y)/SR,3), voice=[round(a0/SR,3), round(b0/SR,3)], peak=float(np.abs(y).max()), loud=loudness(v), tone=tone(voiced(v)))
def windows(path, C):                                     # the sound around each cut: (sound, start, end)
    x = load(path); out = []
    for c in C: o = max(0, int((c["s"]-2.2)*SR)); out.append((x[o:int((c["e"]+2.2)*SR)], c["s"]-o/SR, c["e"]-o/SR))
    return out
def looks(a): return [i for i in map(look, windows(*a)) if i]
def job(a):                                              # all clips from one recording
    path, C, lib, target = a; out = {}
    for n in range(4):                                   # an unreadable recording is not a bad clip: try again, and if it stays unreadable leave it for the next run
        try: W = windows(path, C); break
        except (OSError, MemoryError) as e:
            if n == 3: print("could not open", path, repr(e)[:120], flush=True); return {}
            time.sleep(3+5*n)
    for c, w in zip(C, W):
        try: i = look(w); r = make((w[0], f"{lib}/clips/{c['id']}.ogg", w[1], w[2], c["quiet_in"], c["quiet_out"], i, target))
        except Exception as e: print("problem with clip", c["id"], repr(e)[:120], flush=True); r = None
        out[str(c["id"])] = dict(dur=r["dur"], voice=r["voice"], peak=round(r["peak"],3), loud=round(r["loud"],2), tone=[round(float(v),1) for v in r["tone"]], was=round(i["loud"],2), was_tone=[round(float(v),1) for v in i["tone"]]) if r else None
    return out
def build(src, lib, cuts, verified=False):
    """src(raw id) -> file. cuts: [dict(id, raw, s, e, quiet_in, quiet_out, text, tag, show, episode, words, kind)] -> the finished clips (the list is saved by the checker)"""
    os.makedirs(f"{lib}/clips", exist_ok=True); memo = f"{lib}/made.json"; old = json.load(open(memo)) if os.path.exists(memo) else {}; tp = f"{lib}/tone.json"; G = {}; t = last = time.time(); done = 0
    def keep_memo(): json.dump(old, open(memo+".new","w")); os.replace(memo+".new", memo)
    for c in cuts: G.setdefault(c["raw"], []).append(c)
    with ProcessPoolExecutor(int(os.environ.get("CORES", 3)), mp_context=multiprocessing.get_context("fork"), initializer=gc.freeze) as ex:      # freeze: tidy() only looks at what a helper made itself, not at the big lists it was started with
        if os.path.exists(tp): target = np.array(json.load(open(tp)))
        else:                                            # the tone every clip is brought to: the middle of the clean half of a sample
            few = random.Random(2).sample(list(G), min(len(G), 60)); I = [i for q in ex.map(looks, [(src(r), G[r][:8]) for r in few]) for i in q]
            if not I: return []
            target = np.median([i["tone"] for i in I if i["snr"] >= np.median([k["snr"] for k in I])], axis=0); target[:2] = np.minimum(target[:2], 0); target[-2:] += 1.5; json.dump(list(target), open(tp, "w"))
        A = [(src(r), n, lib, target) for r, C in G.items() if (n := [c for c in C if str(c["id"]) not in old or (old[str(c["id"])] and not os.path.exists(f"{lib}/clips/{c['id']}.ogg"))])]; total = sum(len(a[1]) for a in A)
        for r in ex.map(job, A):
            old.update(r); done += len(r)
            if time.time()-last > 20: last = time.time(); keep_memo(); print(f"made {done} of {total} new clips, {round(time.time()-t)} s", flush=True)
    keep_memo()
    keep = ("id", "kind", "text", "tag", "show", "episode", "group", "licence", "words"); C = [dict({k: c.get(k) for k in keep}, dur=old[str(c["id"])]["dur"], voice=old[str(c["id"])]["voice"], verified=verified) for c in cuts if old.get(str(c["id"]))]
    R = [old[str(c["id"])] for c in C]; spread = lambda T: float(np.mean(np.std(T, axis=0))); q = lambda v: f"{np.quantile(v,.05):.1f} to {np.quantile(v,.95):.1f} dB"
    if R: print(f"loudness: before {q([r['was'] for r in R])}, now {q([r['loud'] for r in R])} | tone differences: before {spread([r['was_tone'] for r in R]):.1f} dB, now {spread([r['tone'] for r in R]):.1f} dB | highest peak {max(r['peak'] for r in R):.2f}", flush=True)
    return C
def save(lib, C):
    old = lambda f: json.load(open(f, encoding="utf-8")) if os.path.exists(f) else []; mine = {c["id"] for c in C}; stay = {c["id"]: c for c in [*old(f"{lib}/pieces.json"), *(c for c in old(f"{lib}/clips.json") if c.get("fed") or c.get("stay"))]}      # the small pieces of tools/own_pieces.py and everything from feed.py always stay, and what carries "stay": the numbers of the countdown and words that would be gone (30 December)
    C = C + [c for i, c in stay.items() if i not in mine and os.path.exists(f"{lib}/clips/{i}.ogg")]
    keep = {f"{c['id']}.ogg" for c in C}
    json.dump(C, open(f"{lib}/clips.json.new","w"), ensure_ascii=False, indent=0); os.replace(f"{lib}/clips.json.new", f"{lib}/clips.json")
    for f in os.listdir(f"{lib}/clips"):
        if f.endswith(".ogg") and f not in keep: os.unlink(f"{lib}/clips/{f}")     # only clips made by this tool live here
