"""Static's old records: when does somebody want music, and which record fits. The records themselves come from tools/music.py"""
import json, os, re, time
I = re.I
WANT = re.compile(r"\b(?:play|put on|hear|listen to|dance to|pon|ponme|ponnos|toca|tócame|escuchar|oír)\b[^.?!]{0,40}\b(?:music|songs?|tunes?|records?|jazz|blues|ragtime|waltz|opera|classical|piano|violin|orchestra|charleston|something (?:slow|fast|romantic|classical|happy|old|to dance|calm|funny|spanish|latin|cuban|hawaiian)|tango|march|rag|latino?|música|musica|canci[oó]n|algo)\b"
                  r"|\b(?:want|need|quiero|give me|how about|what about|time for) (?:some |a little |more |some more |a bit of |un poco de |más )?(?:music|jazz|blues|música|musica)\b|^(?:some |more |some more )?(?:music|música|musica),?(?: please| now| por favor)?[.!?]*$"
                  r"|\b(?:music|songs?|records?|tunes?|jazz)\b.{0,40}\b(?:do|have) you (?:got|have|get) (?:one|some|any|it|that)\b|\b(?:do|have) you (?:got|have|get) (?:any|some|a) (?:\w+ ){0,2}(?:music|songs?|records?|tunes?|jazz)\b|\bdj (?:for|with) (?:me|us)\b|\bbe (?:my|our|the) dj\b|\bsing (?:me|us|something|a song|for)\b|\b(?:dance with me|let'?s dance|shall we dance)\b|^(?:play )?(?:another|one more|otra|the next)(?: one| song| record| tune)?(?: please| por favor)?[.!]*$|^next (?:one|song|record|tune)(?: please)?[.!]*$|^play (?:it )?again\b", I)
NOT = re.compile(r"\b(?:i|we|they|people|he|she|neighbou?rs?|friend|dj|yo) (?:\w+ )?(?:play|plays|played|playing|listen|listened|heard|made|make|put|dance|danced|sing|sang|toco)\b|\b(?:my|mi) (?:own |new |last |old )?(?:music|songs?|tunes?|records?|música|canci[oó]n)\b|\b(?:don'?t|do not|stop|no more|never|no) (?:\w+ ){0,3}(?:play|music|sing|song|música)\b|\b(?:do|did|can|could|would) you (?:like|love|know|hate|dance)\b|^why\b|^who\b|^when\b", I)
OFFER = re.compile(r"(?:hear|listen to) some music|want me to sing|shall we dance|^music\?$|^dance\?$", I)      # what he asks himself
YES = re.compile(r"^(?:oh,? |well,? |hey,? |haha,? )*(?:yes|yeah|yep|yup|sure|ok|okay|please|of course|why not|go ahead|absolutely|definitely|do it|i do|i would|i'?d love|let'?s|sí|si|claro|dale|vale|bueno|por favor|play)\b(?!.*\b(?:but|(?<!why )not|no|later|pero)\b)", I)
AGAIN = re.compile(r"^(?:play )?(?:another|one more|otra|(?:the )?next)|again", I)
BEFORE = ["But now, here's a tune I wonder if you remember.", "I'll put a record on the phonograph.", "Look, I got one more song.", "How a little music makes the time fly.", "Okay, listen now.", "Oh, listen to this.", "Tune him in, engineer.", "Great title, great song, great arrangement, just for you.",
          "Now, you just sit there and listen.", "Listen, I have heard a little song.", "Instead, listen.", "Music."]
AFTER = ["Well, the music stopped.", "That's the end of the song.", "Oh, that's my favorite song.", "Well, I wonder if we haven't had enough music for one evening.", "I'd rather listen to me snoring, Johnny.", "It's the best band in the land.", "They've included my favorite number.", "I trust you enjoyed our dance.", "Not precisely a song."]

# ---------- simple orders: no brain needed, he does them at once ----------
ASK = r"^(?:(?:hey|ok|okay|static|please|por favor|can you|could you|will you|would you|now|a (?:little|bit)|un poco),? )*"; END = r"(?: a (?:little|bit)| some| more| un poco| please| por favor| static| now|,)*[.!?]*$"; IT = r"(?:it|this|that|the (?:music|volume|sound|radio|record|song)|yourself|your voice)"
NUM = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten".split())}
ORDERS = [(re.compile(ASK + p + END, I), do) for p, do in [
    (rf"(?:turn (?:{IT} )?up(?: {IT})?|(?:make {IT} |play {IT} |be |talk |speak |go )?(?:much )?louder|(?:raise|increase) (?:the )?volume|(?:more volume|volume up)|speak up|(?:m[aá]s (?:alto|duro|volumen))|s[uú]bel[eo](?: (?:el|al) volumen)?|sube (?:el )?volumen)", {"volume": "+20"}),
    (rf"(?:turn (?:{IT} )?down(?: {IT})?|(?:make {IT} |play {IT} |be |talk |speak |go )?(?:much )?(?:quieter|softer|less loud)|(?:lower|decrease) (?:the )?volume|(?:less volume|volume down)|(?:you are |you're |it is |it's |that's |that is )?(?:too|so) loud|not so loud|(?:m[aá]s bajo|menos volumen)|b[aá]jal[eo](?: (?:el|al) volumen)?|baja (?:el )?volumen)", {"volume": "-20"}),
    (r"(?:(?:set |put |turn )?(?:the )?volume (?:to |at |on )?(?P<n>\d{1,3}|" + "|".join(NUM) + r")(?: ?%| percent)?)", {"volume": "n"}),
    (rf"(?:stop|turn off|cut|kill|no more|pause|shut off|para|quita|apaga)(?: playing)?(?: (?:the|this|that|la))? (?:music|record|song|tune|m[uú]sica|canci[oó]n)|turn (?:{IT}) off|(?:the )?music off", {"stop": True}),
    (r"(?:talk|speak|say) less|(?:you )?(?:are |'re )?talk(?:ing)? too much|(?:keep it|be) short(?:er)?|short(?:er)? answers", {"more": False}), (r"talk (?:a lot )?more|say more|long(?:er)? answers", {"more": True})]]
ANSWER = {"+": ["Can't you hear me?", "Did you hear me?", "Out loud."], "-": ["Not so loud.", "Quiet, quiet.", "Very quiet.", "Oh, okay.", "Well, keep it quiet."], "=": ["As you wish.", "Okay, okay.", "Oh, okay."], "stop": ["As you wish.", "Okay, okay.", "Well, the music stopped.", "Oh, okay."], "less": ["Oh, okay.", "As you wish.", "Okay, okay."], "more": ["Oh, now you're talking."]}
def order(text, last=""):
    """ "louder", "volume 40", "stop the music", "talk less" -> (what the page must do, the lines that answer it), or None when it is just talk"""
    text = text.strip().replace("’", "'")
    if "(the record" in last and re.fullmatch(r"(?:okay,? |ok,? )?(?:please )?(?:stop|enough|that's enough|para|basta)(?: it| that| please)?[.!]*", text, I): return {"stop": True}, ANSWER["stop"]
    for r, do in ORDERS:
        if m := r.match(text):
            if do.get("volume") == "n": n = m["n"].lower(); v = NUM[n]*10 if n in NUM else int(n)*10 if int(n) <= 10 else min(100, int(n)); return {"volume": v}, ANSWER["="]
            return do, ANSWER["stop" if "stop" in do else "more" if do.get("more") else "less" if "more" in do else do["volume"][0]]


class Records:
    def __init__(self, lib): self.f, self.at, self.L = os.path.join(lib, "music.json"), 0, []
    def all(self):      # new records are there without a restart
        try:
            if os.path.getmtime(self.f) != self.at: self.at = os.path.getmtime(self.f); self.L = json.load(open(self.f, encoding="utf-8"))
        except (OSError, ValueError): pass
        return [m for m in self.L if not m.get("bad")]
    def wants(self, text, last=""):
        """last: what he played just before"""
        text = text.strip().replace("’", "'"); after = "(the record" in last
        if not self.all(): return False
        if len(text.split()) < 9 and YES.search(text) and any(OFFER.search(x.strip()) for x in last.split(" / ")): return True
        if AGAIN.search(text) and not after and not re.search(r"song|record|tune|music|jazz", text, I): return False      # "another one" means a record only right after a record
        if after and re.match(r"(?:again|next|más|otra vez)\b", text, I): return True
        known = {x for m in self.all() if isinstance(m, dict) for x in re.findall(r"[a-z]{5,}", (m["title"]+" "+m["who"]).lower())} - {"orchestra", "american", "major", "minor", "sharp", "original", "trio", "their", "march", "funeral", "entry", "laughing", "somebody", "knees", "society", "military"}
        named = re.search(r"\b(?:play|put on|hear|pon|ponme|toca)\b", text, I) and known & set(re.findall(r"[a-z]{5,}", text.lower()))      # "play Rachmaninoff"
        return bool(WANT.search(text) or named) and not NOT.search(text)
    def pick(self, text, ago, had=()):
        """ago(id): how long ago he played it. The one that is called by its name or kind, else the one he played longest ago. had: these are done -> None when nothing is left"""
        w = set(re.findall(r"[a-záéíóúñü]+", text.lower())); word = {"hawaiian": "hawaii", "latina": "latin", "latino": "latin", "cuban": "cuba", "clásica": "classical", "clasica": "classical", "lento": "slow", "alegre": "happy", "bailar": "dance", "navidad": "christmas", "sad": "slow", "quiet": "calm", "xmas": "christmas", "funny": "funny", "sleep": "calm"}; w |= {word[x] for x in w if x in word}
        d = time.localtime(); L = [m for m in self.all() if m["id"] not in had and ("christmas" not in m["tags"] or "christmas" in w or d.tm_mon == 12 and d.tm_mday < 27)]
        fits = lambda m: 3*len(w & (set(re.findall(r"[a-z]{4,}", (m["title"]+" "+m["who"]).lower())) - {"something", "song", "music", "the", "a", "in", "his", "and", "of", "we", "got", "orchestra"})) + len(w & set(m["tags"].split()))
        return max(L, key=lambda m: (fits(m), ago(m["id"]) * (1.5 if m.get("good") else 1))) if L else None      # a record you liked comes back sooner
    def mark(self, i, how):      # "bad": never again, "good", or "": neither
        self.all()
        for m in self.L:      # also the ones that are thrown out: Undo brings them back
            if m["id"] == i: m.update(bad=how == "bad", good=how == "good"); json.dump(self.L, open(self.f+".new", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(self.f+".new", self.f); self.at = os.path.getmtime(self.f); return True
