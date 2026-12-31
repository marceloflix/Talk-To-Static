"""Questions about you that Static answers from memory (memory.py), at once and without any question to Google: "What's my name?", "What do I do?", "How old am I?"

The answer is a ready-made old beginning and the missing word: "Your name is" + "Oscar". Static does not know it yet, or no old show has the word: the brain answers as always. Never a nickname, and never a name in letters: that sounded like a spelling lesson; only "DJ" is said as letters."""
import re
I = re.I; PRE = r"^\W*(?:(?:i (?:just )?(?:want|need) you to|i(?:'d| would) like you to|hey|hi|ok|okay|so|and|now|well|no|yes|yeah|but|that's smart|static|please|tell me|say|do you (?:still )?(?:know|remember)|(?:can|could|can't|will|would) you (?:please )?(?:tell me|say|remember|guess)|you (?:still )?(?:know|remember)|remember|guess|again|oye|dime|sabes|te acuerdas(?: de)?|recuerdas)\b[\s,!?.]*)*"; END = r"(?:[\s,]+(?:static|again|please|yeah|or not|por favor))*[\s.!?]*$"
A = dict(name=r"(?:what(?:'s| is| was)? my name(?: is| was)?|my name|who (?:am i|i am)|c[oó]mo me llamo|cu[aá]l es mi nombre|mi nombre|qui[eé]n soy)",
         job=r"(?:what(?:'s| is) my (?:job|work|profession)|my job|what (?:do i|i) (?:do|work)(?: as| for (?:a living|work))?|what kind of work (?:do i|i) do|(?:en|de) qu[eé] trabajo|a qu[eé] me dedico|cu[aá]l es mi trabajo|mi trabajo)",
         age=r"(?:how old (?:am i|i am)|what(?:'s| is) my age|my age|cu[aá]ntos a[nñ]os tengo|mi edad)")
WANT = re.compile(PRE + r"(?P<one>" + "|".join(A.values()) + r")(?:,? (?:and|y),? (?P<two>" + "|".join(A.values()) + "))?" + END, I)
def wants(text):
    """-> ["name", "job"]: what the person wants to hear about himself or herself, and nothing else in the sentence"""
    m = WANT.match(text.strip().replace("’", "'")); return [next(k for k, p in A.items() if re.fullmatch(p, x.strip(), I)) for x in (m["one"], m["two"]) if x] if m else []

SKIP = r"(?:(?:really|also|just|still|now|a|an|the|un|una|very|professional|good|great)\s+)*"
def job(L):
    """L: what is known about the person -> ("DJ", True: with "a"), or ("at a bank", False)"""
    for s in L:
        if m := re.search(rf"(?i)\bi(?:'m| am| work as)\s+{SKIP}(d\.?j\.?|[\w' -]+?)(?: (?:at|in|for|from|and|here|by|on|with|of)\b.*)?[.!]*$|\bmy job is\s+{SKIP}([\w' -]+?)[.!]*$|\b(?:trabajo (?:como|de)|soy)\s+{SKIP}(\w+)[.!]*$", s): what = next(g for g in m.groups() if g).strip(". "); return "DJ" if re.sub(r"\W", "", what).lower() == "dj" else what, True
        if m := re.search(r"(?i)\bi work ((?:at|in|for|with)\b[\w' -]+?)[.!]*$", s): return m[1], False
    return ("DJ", True) if any(re.search(r"(?i)\bd\.?j\b", s) for s in L) else None      # "I like to DJ."
def age(L): return next((m[1] for s in L if (m := re.search(r"(?i)\bi(?:'m| am) ([\w -]+?) years old", s))), None)

# "What is your name?"
YOURS = re.compile(r"(?:\bwhat(?:'?s| is| was)? your (?:real |first )?name(?: then)?|\bwho are you(?: then)?|\bdo you have a name|\btell me your (?:real |first )?name|\b(?:how|what) (?:do|can|should|shall) (?:i|we|they|people) call you|^\W*(?:and )?your name|\bc[oó]mo te llamas|\bcu[aá]l es tu nombre|^\W*(?:y )?qui[eé]n eres)" + END, I)
BACK = re.compile(r"(?:\bwhat(?:'?s| is| about) yours|\band yours|\btell(?:ing)? me yours|\band (?:what about )?you|\by (?:t[uú]|el tuyo))" + END, I); NAME = re.compile(r"\b(?:my name|me llamo|mi nombre)\b", I); TOLD = re.compile(r"\b(?:already|told you|ya te)\b", I)
def yours(text, before=""):
    """Does the person want to know Static's name? Also "My name is Al, and yours?". before: what the person said last"""
    t = text.strip().replace("’", "'"); return bool(YOURS.search(t) or BACK.search(t) and (NAME.search(t) or len(BACK.sub("", t).split()) < 2 and NAME.search(before)))
OTHER = re.compile(r"\bmy name(?:'s| is| was)\b|\bstatic\b|\blanguage model\b|\bA\.?I\b|\bi(?:'m| am) (?:just |only )*(?:an? )?(?:\w+ )?(?:program|code|assistant|software)\b|\bmy (?:code|programming)\b|\b(?:is|just) (?:just )?code\b|\bprocess(?:ing)? (?:information|data)\b", I)      # not in a normal answer: "I'm just a program." (an old radio does not talk like that), "My name is John.", and Static's own name only when somebody asks (a small brain that said it once says it again and again)
MEET = ("Pleased to meet you.", "I'm glad to meet you.", "I'm very happy to know you."); ASK = ("What's your name?", "What is your name?")

# "Tell me the time" (asked on 29 and 30 December 2026: "Almost half past ten" at 10:12, and "8:30" at 8:05): the real time, out of old numbers
CLOCK = re.compile(r"(?:^|[,.!?]\s*|\b(?:and|but|so|now) )" + PRE[1:] + r"(?:(?:what(?:'?s| is) )?the (?:exact |right |correct |real )?time(?: (?:it is|is it))?|what time (?:is it|it is|do you have|have you got)|what time|(?:do you )?(?:have|got|know) (?:the|what) time(?: (?:it is|is it))?|(?:qu[eé] hora es|la hora))(?:,? (?:exactly|over there|there))?(?:,? (?:right )?now)?" + END, I)
N = "twelve one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(); TENS = {2: "twenty", 3: "thirty", 4: "forty", 5: "fifty"}
def clock(h, m):
    """-> the ways to say it: "It's eight oh five." """
    t = f"{N[h % 12]} " + ("o'clock" if not m else f"oh {N[m]}" if m < 10 else N[m] if m < 20 else TENS[m//10] + (f" {N[m % 10]}" if m % 10 else "")); return [f"It's {t}.", f"It is {t}."]
