"""Static's memory. Everything stays word for word: summaries by a small brain slowly make things up (research, 2026-12-29).
   the talk     everything you said since the last Reset (Brain.past). What fits is looked up by meaning and put next to the question, also when that part of the talk is long out of sight. Reset empties it
   about you    your name, job, family, animals, what you like: library/you.json, also tomorrow and after Reset. Only for the owner, never for a guest. Set up > Forget me empties it, or say \"forget me\". What was said offline never goes to Google"""
import difflib, json, os, re, threading, time
from plain import plain
I = re.I; KIN = r"wife|husband|girlfriend|boyfriend|partner|mother|mom|father|dad|sister|brother|son|daughter|boss|neighbou?r|friend|dog|cat|bird|horse|fish|rabbit|parrot|pet|baby|grandmother|grandma|grandfather|grandpa|uncle|aunt|cousin|kid|children|boy|girl|twin"
MANY = r"(?:a|an|one|two|three|four|five|six|seven|many|no|some|\d+)"
JOBS = r"(?:dj|d\.j\.|\w+(?:er|or|ist|ian|ant|man|woman|chef|cook|nurse|clerk|pilot|judge|guard|coach|student|boss))"
NOT_JOBS = r"(?:winner|loser|lover|never|ever|together|other|another|better|over|number|matter|killer|monster|sister|brother|mother|father|disaster|terror|error|human|woman|man|gentleman|giant|dreamer|sleeper|sinner|stranger|beginner)"
# what is worth remembering -> its place: a new one with the same place takes the old one's (you moved, you have another job)
ABOUT = [(rf"\bmy (?:first |real |full )?name(?:'s| is) (?!not\b)\w+|\b(?:please |just )?call me (?!back|later|when|if|at|on|again|tomorrow|tonight|crazy|a\b|an\b)\w+[.!]?$|\bme llamo \w+|\bmi nombre es \w+", "name"),
         (r"^(?-i:(?:[Hh]i|[Hh]ello|[Hh]ey)?,? ?(?:I'm|I am|i'm|i am) (?!Static|Sorry|Here|Fine|Good|Back|Home|Happy|Not|Just|Very|So)[A-Z][a-z]{2,}(?<!an)(?<!ish)(?<!ese)(?<!ic)(?<!nch)[.!]*$)", "name"),      # "I'm Oscar", but not "I'm American"
         (r"\bi (?:live|moved|just moved) (?:in|to)\b|\bvivo en\b", "home"), (r"\bi(?:'m| am| come) (?:originally )?from\b|\bi was born in\b|\bsoy de\b", "from"),
         (rf"\bi work (?:as|at|in|for|with)\b|\bmy job is\b|\bi(?:'m| am) an? (?:(?!better|bad|good|great|big|poor|terrible|real)\w+ )?(?!{NOT_JOBS}\b){JOBS}\b|\btrabajo (?:como|en|de)\b|\bsoy (?:un )?(?:dj|m[eé]dico|maestr[oa]|m[uú]sico)\b", "job"),
         (r"\bmy birthday is (?!today|tomorrow)|\bi was born on\b|\bmi cumplea[nñ]os es\b", "birthday"), (r"\bi(?:'m| am) (?:\w+[- ]){1,3}years old\b|\btengo \w+ a[nñ]os\b", "age"),
         (rf"\bmy (?:\w+ )?({KIN})(?:'s name)? (?:is|are) (?:called|named)\b|\bmy (?:\w+ )?({KIN})'s name\b|\bmi (?:perr[oa]|gat[oa]|espos[oa]|hij[oa]|herman[oa]|novi[oa]) se llama\b", "kin"),
         (rf"\bi(?:'ve got| have| have got|'ve) {MANY} (?:\w+ ){{0,2}}(?:{KIN})s?\b|\bmy (?:\w+ )?({KIN}) (?:lives|works)\b|\bi(?:'m| am) (?:married|divorced|single)\b|\btengo (?:un|una|dos|tres) (?:perr|gat|hij|herman)", ""),
         (r"\bmy favou?rite (\w+)(?: \w+)? (?:is|are)\b", "favorite"), (r"\bi(?: really| just)? (?:love|like|hate|can't stand) (?!you\b|it\b|that\b|this\b|to know|him\b|her\b|them\b|your\b|when you\b|the way you\b)\w+", ""),
         (r"\bi (?:don't|do not|never|can't) (?:eat|drink|smoke)\b|\bi(?:'m| am) (?:allergic|afraid|scared) (?:to|of)\b|\bi play (?:the )?(?:guitar|piano|drums|football|baseball|tennis|chess|violin|bass|trumpet)\b|\bi play at\b", "")]
ABOUT = [(re.compile(p, I), k) for p, k in ABOUT]; NOW = re.compile(r"\b(?:today|tonight|now|right now|yesterday|this (?:morning|evening|week)|last night|tomorrow|at the moment|hoy|ahora)\b|\?", I)
FORGET = re.compile(r"^(?:please |static,? |hey,? )*(?:forget (?:me|everything|all) ?(?:about me|you know(?: about me)?|i (?:ever )?told you)?|olvida(?:me|te de m[ií]| todo))[.! ]*$", I)
MOST, CLOSE = 40, .62                                      # so many things about you; so close in meaning is worth a reminder (measured: "What color is my car?" and "My car is red" .76, things that have nothing to do with it .50 to .60)


def about(text):
    """-> [(place, sentence)]: the sentences that say something lasting about the person, in their own words"""
    out = []; text = re.sub(r"(?i)\bd\. ?j\b\.?", "DJ", re.sub(r"(?i)\bim\b(?= )", "I'm", text))      # "im a d.j." is typed quickly
    for s in re.findall(r"[^.!?]+[.!?]*", re.sub(r"(?i),? (?:and|but|y) (?=(?:i|i'm|my|mi|soy|tengo)\b)|, (?=(?:my|i'm)\b)|(?:,| and|, and) (?=(?:what|who|how|where|you|do you|are you|can you)\b)| (?=(?:what(?:'s| is) your|and you)\b)", ". ", text.replace("’", "'"))):      # "My name is Al, and I am tired today": only the first half lasts. "My name is Al, what is yours?": the question goes, the name stays
        s = s.strip(); s = s[:1].upper() + s[1:]
        if 1 < len(plain(s)) < 18 and not NOW.search(s):
            for p, k in ABOUT:
                if m := p.search(s): out.append((" ".join([k, *(g.lower() for g in m.groups() if g)]).strip(), s.rstrip(".! ") + ".")); break
    return out


class You:
    """What lasts. file: library/you.json"""
    def __init__(self, file):
        self.file, self.lock = file, threading.Lock()
        try: self.L = json.load(open(file, encoding="utf-8")) if file and os.path.exists(file) else []
        except (OSError, ValueError): self.L = []
    def keep(self):
        if not self.file: return
        with open(self.file+".new", "w", encoding="utf-8") as f: json.dump(self.L, f, ensure_ascii=False, indent=1)
        os.replace(self.file+".new", self.file)
    def learn(self, text, out=True, heard=False):
        """out: said while Google was the brain. What you say to Static offline stays offline: it never goes to Google later. heard: it came from the microphone, not typed"""
        with self.lock:
            for place, s in about(text):
                if heard and place == "name" and (m := NAMED.search(s)) and m[1].lower() == self.name().lower(): continue      # nothing new: what you typed stays typed
                self.L = [x for x in self.L if plain(x["text"]) != plain(s) and not (place and x["place"] == place)] + [{"place": place, "text": s, "when": time.strftime("%Y-%m-%d"), "out": out, **({"heard": True} if heard and place == "name" else {})}]; self.L = self.L[-MOST:]; self.keep()
    def right(self, text):
        """The microphone heard "my name is roberta", but you typed "Roberto" once: a typed name counts more than a heard one that sounds alike -> the same words with the typed name"""
        mine = self.name(); old = next((x for x in self.L if x["place"] == "name"), {}); m = next((m for m in NAMED.finditer(text.replace("’", "'")) if difflib.SequenceMatcher(None, *map(sounds, (m[1], mine))).ratio() >= .7), None)
        if not mine or old.get("heard") or not m: return text
        return text[:m.start(1)] + mine + text[m.end(1):]
    def forget(self, text=None):
        with self.lock: self.L = [x for x in self.L if text and x["text"] != text]; self.keep()
    def lines(self, out=False): return [x["text"] for x in self.L if x.get("out") or not out]
    def name(self):
        """The name, when it is one plain word: "Hello, Johnny." is in the old shows"""
        s = next((x["text"] for x in self.L if x["place"] == "name"), ""); m = NAMED.search(s); return m[1].capitalize() if m else ""


NAMED = re.compile(r"(?i)\b(?:name(?:'s| is)|call me|llamo|nombre es|i'm|i am) (?!not\b)(\w+)")
def sounds(w): return re.sub(r"(.)\1", r"\1", re.sub(r"ph", "f", re.sub(r"[sz]|c(?=[eiy])", "s", re.sub(r"ck|q|c(?![eiyh])", "k", w.lower()))))      # "Marcela" and "Marcella" are the same
KNOWN = {}                                                 # sentence -> its meaning in numbers, so that every sentence is read only once
def recall(vectors, text, past, most=2):
    """The things the person said earlier that have to do with this, word for word, the closest first. past: their sentences, the oldest first"""
    L = [s for s in dict.fromkeys(past) if len(plain(s)) > 2 and plain(s) != plain(text) and not s.rstrip().endswith("?")][-200:]
    if not L or len(plain(text)) < 2: return []
    try:
        new = [x for x in (text, *L) if x not in KNOWN]
        for g in range(0, len(new), 40): KNOWN.update(zip(new[g:g+40], vectors(new[g:g+40])))
        V = __import__("numpy").stack([KNOWN[x] for x in (text, *L)])
    except Exception: return []
    while len(KNOWN) > 1000: KNOWN.pop(next(iter(KNOWN)))
    S = V[1:] @ V[0]; return [L[i] for i in (-S).argsort()[:most] if S[i] > CLOSE]


def clock(t=None):
    """-> "Tuesday evening, 9 o'clock": so that good night comes at night"""
    t = t or time.localtime(); h = t.tm_hour; part = "night" if h < 5 or h > 21 else "morning" if h < 12 else "afternoon" if h < 18 else "evening"; return f"{time.strftime('%A', t)} {part}, about {h % 12 or 12} o'clock"
