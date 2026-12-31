"""The countdown, only when somebody asks for one: "count down", "launch a rocket to the moon". Two ways, one after the other: ten to one in old words of Static's own, or the real one of NASA (Gemini 12, November 1966), up to "ignition".
library/countdown.json: {"own": [ten clips, ten to one], "beat": seconds from one number to the next, "real": the clip}."""
import json, os, re
I = re.I; N = r"(?:ten|10|five|5|three|3|diez)"
WANT = re.compile(rf"(?<!to the )\bcount[ -]?down\b(?! (?:the|my|our|your|these|those|until|till) (?!launch|rocket|start))|\bcount (?:back(?:wards?)?(?: from {N}\b|\W*$)|from {N}\b)|\bcuenta (?:regresiva|atr[aá]s)\b|\b(?:launch|fire|start|send|lanza)\b[^.?!]{{0,25}}\b(?:rocket|space ?ship|cohete)\b|\b(?:launch|fire|lanza)\b[^.?!]{{0,25}}\b(?:to the moon|to mars|into space|a la luna)\b|^\W*(?:three|3)\W+(?:two|2)\W+(?:one|1)\b", I)
NOT = re.compile(r"\b(?:don'?t|do not|stop|no more|never|not|(?:i|we|he|she|they)(?:'\w+)?)\b (?:[\w']+ ){0,4}(?:count[ -]?down|count|launch(?:ed)?|fired|sent|started|like|love|hate|saw|watched|heard)\b|^\W*(?:what|when|who|why|how|where|which)\b(?! about)|\b(?:the|that|this|your) (?:\w+ )?(?:countdown|launch)\b (?:was|is)\b", I)
def wants(text): t = re.sub(r"(?i)^\W*(?:let'?s|let us|can we|could we|shall we|i(?:'d| would)? (?:want|need|like|love)(?: you)?(?: to)?)\b", "", text.replace("’", "'")); return bool(WANT.search(t) and not NOT.search(t))
UP = re.compile(rf"\bcount(?:ing)?\b[^.?!]{{0,40}}\b(?:forwards?|up)\b(?! with)|\bcount (?:up )?(?:from (?:one|1) )?(?:up )?to {N}\b|\bcuenta (?:de uno |del uno |del 1 )?(?:hasta|a) {N}\b", I)
def forward(text):
    """"Now can you count forward?": one to ten"""
    t = re.sub(r"(?i)^\W*(?:(?:ok|okay|and|now|so|please|let'?s|can (?:you|we)|could (?:you|we)|i(?:'d| would)? (?:want|need|like)(?: you)?(?: to)?)\b[\s,]*)+", "", text.replace("’", "'")); return bool(UP.search(t) and not NOT.search(t))
def ways(bee, up=False):
    """-> the answers he can give, each as a list of what he plays"""
    f = bee.memo and os.path.join(os.path.dirname(bee.memo), "countdown.json")
    try: d = json.load(open(f, encoding="utf-8")) if f and os.path.exists(f) else {}
    except (OSError, ValueError): d = {}
    P = [bee.single.get(i) for i in d.get("own", [])]; out = [[{"id": 0, "how": "build", "say": "Ten, nine, eight, seven, six, five, four, three, two, one.", "parts": P, "beat": d.get("beat", 1)}]] if P and all(P) else []
    if up: return [[{**out[0][0], "say": "One, two, three, four, five, six, seven, eight, nine, ten.", "parts": P[::-1]}]] if out else []
    return out + ([[{"id": d["real"], "how": "full"}]] if d.get("real") in bee.extra else [])
