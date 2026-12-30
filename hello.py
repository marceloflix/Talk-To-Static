"""Hello, good morning, good night: Static knows what time it is, how long you were away, and your name when an old show has it ("Hello, Johnny.")

Only for a greeting and nothing else ("Hi!", "Good night, Static"), with real old lines, at once and without any question to Google. Everything else goes to the brain, which also knows the time (memory.clock).
"""
import re, time
from plain import plain
HER = r"(?:[\s,]+(?:static|there|my friend|old friend|buddy|pal|radio|again|everybody|man))*[\s.!?,]*$"
HI = re.compile(r"(?i)^\W*(?:(?:oh|well|hey|hi|hello)[\s,]+)*(?:hi+|hello+|hey+|hiya|howdy|greetings|good (morning|afternoon|evening|day)|morning|hola|buen(?:os|as) (?:d[ií]as|tardes)|i'?m (?:back|home)|it'?s me)" + HER)
BYE = re.compile(r"(?i)^\W*(?:(?:oh|well|ok|okay|alright|all right)[\s,]+)*(?:(good night|nighty night|i(?:'m| am) going to (?:bed|sleep)|time for bed|sleep well|buenas noches)|bye(?:[- ]?bye)?|goodbye|good bye|so long|see you(?: later| tomorrow| soon)?|i have to go(?: now)?|i(?:'ve| have) got to go(?: now)?|talk to you (?:later|tomorrow)|adi[oó]s|hasta (?:luego|ma[nñ]ana))" + HER)

BACK = ["Well, where have you been?", "Where have you been?", "Yeah, where have you been?", "Well, where have you been living, in a tree or something?", "What took you so long?", "It's so long since you've been over here.", "I'm so glad you have come back.", "Forgot all about me."]
MORNING = ["Good morning.", "Ah, good morning.", "Oh, good morning.", "Good morning, good morning.", "Hey, good morning, good morning."]
DAY, EVENING, ANY = ["Good afternoon."], ["Good evening."], ["Hello there.", "Hello out there.", "Hello.", "Hello, hello.", "Oh, hello.", "Well, hello."]
LATE = ["Even in the middle of the night?", "No, not at this hour."]
GLAD = ["Gee, I'm glad to see you.", "Glad to see you.", "Glad to see you anytime.", "I'm so glad you could come.", "Oh, I'm so glad you dropped in."]      # only with "Talks more"
SLEPT = ["Did you sleep well?", "How did you sleep last night?", "Well, how do you feel this morning?", "You want breakfast or you want to go back to sleep?", "Did you have a good night, kid?"]
HOW = ["How are you?", "How do you feel?", "How are you doing?", "What's new?", "What do you know?", "What do you know for sure?", "How's business, old kid, old friend, old buddy?", "So nice to see you."]
NIGHT = ["Good night, pal.", "Good night, all.", "Good night.", "Good night, everybody.", "Good night, and thanks a lot.", "Good night, you charming people."]
MORROW = ["Sleep well.", "I'll see you in the morning.", "I'll see you tomorrow."]
DREAMS = ["And pleasant dreams.", "Pleasant dreams.", "Good night, you're going to bed."]
GONE = ["So long.", "Well, so long.", "So long, kid.", "So long, folks.", "Well, so long, partner.", "So long, bud.", "Okay, so long."]

def lines(text, first, away=0, name="", more=False, now=None):
    """-> the parts of the answer, each a list of old lines to choose from, or None when it is not (only) a greeting. first: the talk begins. away: days since the last talk"""
    h = (now or time.localtime()).tm_hour; morning, noon, late = 5 <= h < 12, 12 <= h < 18, h < 5
    if m := BYE.match(text): return [NIGHT, DREAMS, *([MORROW] if more else [])] if m[1] else [NIGHT] if h >= 21 or late else [GONE]
    m = HI.match(text)
    if not m or not first: return None
    said = (m[1] or "").lower()
    if said in ("morning", "afternoon", "evening") and said != ("morning" if morning or late else "afternoon" if noon else "evening"): return None      # "Good morning" at eight in the evening: the brain may make fun of it
    hi = MORNING if morning else DAY + ANY if noon else ANY if late else EVENING + ANY
    if name: hi = [x for w in ("Good morning" if morning else "Good evening" if not noon and not late else "Hello", "Hello", "Hi", "Hey") for x in (f"{w}, {name}.", f"Oh, {w.lower()}, {name}.")] + hi
    if away >= 3: return [BACK, GLAD, HOW] if more else [BACK, HOW]
    return [hi, *([GLAD] if more else []), LATE if late else SLEPT if morning else HOW]

def pick(parts, clips, ago, name=""):
    """-> ids. A line with your name comes first, otherwise the one that was not said for the longest time"""
    by = {}
    for i, c in clips.items(): by.setdefault(" ".join(plain(c["text"])), []).append(i)
    out = []
    for L in parts:
        have = [(bool(name) and name.lower() in x.lower() and n < 8, ago(i), i) for n, x in enumerate(L) for i in by.get(" ".join(plain(x)), [])]
        if have: out.append(max(have)[2])
    return out
