"""Questions about you that Static answers from memory (memory.py), at once and without any question to Google: "What's my name?", "What do I do?", "How old am I?"

The answer is a ready-made old beginning and the missing word: "Your name is" + "Oscar". Static does not know it yet, or no old show has the word: the brain answers as always. Never a nickname, and never a name in letters: that sounded like a spelling lesson; only "DJ" is said as letters."""
import re
I = re.I; PRE = r"^\W*(?:(?:hey|hi|ok|okay|so|and|now|well|no|yes|yeah|but|that's smart|static|please|tell me|say|do you (?:still )?(?:know|remember)|(?:can|could|can't|will|would) you (?:please )?(?:tell me|say|remember|guess)|you (?:still )?(?:know|remember)|remember|guess|again|oye|dime|sabes|te acuerdas(?: de)?|recuerdas)\b[\s,!?.]*)*"; END = r"(?:[\s,]+(?:static|again|please|yeah|or not|por favor))*[\s.!?]*$"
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
