"""Static's own small judge (2026-12-29): is this old line a good answer to what you just said? A few thousandths of a second, without the internet

Gemini Neon gave thousands of pairs "what somebody says / an old line" a mark from 0 to 10. This tiny net learned from them (tools/teach_judge.py), only from the meaning of both.
On sentences it never saw it takes lines of 5.9 where the closest line gets 5.3, a random one 4.9. It helps all brains: which old lines Gemini gets to see, what Qwen and Gemma take, and what is said when nobody answers.
"""
import os
try: import numpy as np
except ImportError: np = None
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "judge.npz")

def extra(line, close):
    """What the meaning does not tell: how close the search found it (0: it is not from the search), how long it is, is it a question"""
    n = len(line.split()); return [(close-.85)*10 if 0 < close < 1.5 else 0, float(not 0 < close < 1.5), min(n, 20)/10, float(line.rstrip().endswith("?")), float(n < 3)]

def go(p, q, l, e):
    a, b = q @ p[0] * 4, l @ p[1] * 4; x = np.concatenate([a, b, a*b, np.abs(a-b), e, (q*l).sum(1, keepdims=True)], 1); return np.maximum(x @ p[2] + p[3], 0) @ p[4] + p[5][0]

class Judge:
    def __init__(self, file=FILE):
        self.nets = []
        if np is not None and os.path.exists(file):
            with np.load(file) as z: self.nets = [[z[f"{n}_{i}"] for i in range(6)] for n in range(int(z["many"]))]
    def marks(self, said, L):
        """said: the meaning of what you said. L: [(line, its meaning, how close)] -> a number for every line, about -1.5 (nonsense) to 1.5 (very good)"""
        if not self.nets or not L: return [0.]*len(L)
        q = np.repeat(np.asarray(said, np.float32)[None], len(L), 0); l = np.stack([v for _, v, _ in L]).astype(np.float32); e = np.array([extra(t, s) for t, _, s in L], np.float32)
        return (sum(go(p, q, l, e) for p in self.nets)/len(self.nets)).tolist()
