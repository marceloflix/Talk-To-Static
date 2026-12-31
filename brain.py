"""Bumblebee's brain: decides which real radio clips to play. Uses Gemini when there is a key, a simple built-in brain when not."""
import contextlib, json, math, os, random, re, sys, time, urllib.error, urllib.request, http.client, queue, threading, urllib.parse

ROOT = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(ROOT, ".env")
sys.path.insert(0, os.path.join(ROOT, "tools"))
from plain import plain
import countdown, hello, jokes, judge, knows, local_brain, memory, records, small_voice, sources
SETTINGS = os.path.join(ROOT, "settings.json")
# from the cheapest to the best, all free with a normal Gemini key
MODELS = {
    "gemini-3.5-flash-lite": {"name": "Flash-Lite 3.5", "about": "Cheapest and fastest. Free for about 250 answers a day", "effort": ["minimal", "low", "medium", "high"]},
    "gemini-3.8-flash": {"name": "Flash 3.8", "about": "A good middle", "effort": ["low", "medium", "high"]},
    "gemini-helium": {"name": "Helium", "about": "The smartest of the three. Free for 20 questions a day, then Flash-Lite takes over", "effort": ["minimal", "low", "medium", "high", "xhigh"]},
}
OFFLINE = "offline"
MODELS[OFFLINE] = {"name": "Offline", "about": "Runs on this laptop, works without internet, less clever", "effort": list(local_brain.BRAINS)}      # here the second choice is not how long he thinks, but who thinks: Qwen or Gemma
SMALLS = {"qwen": "Qwen", "gemma": "Gemma"}
DEFAULT = "gemini-3.5-flash-lite"
HEAD = {"minimal": 3.5, "low": 5, "medium": 9, "high": 16, "xhigh": 30}        # seconds before a second model starts as well
PATIENCE = {"minimal": 8, "low": 12, "medium": 20, "high": 35, "xhigh": 60}       # seconds he may think
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"

PERSONA = """You are the mind of a small, loyal, funny robot car who lost his voice. You can only speak by playing short clips
from 1940s-1950s radio shows. You know exactly what you want to say; the radio is the problem, and you are a little embarrassed about it.

HOW TO ANSWER
- First understand what the person means and feels. Then choose clips that, played in order, make a clear and charming reply.
- The meaning must land. Someone who only hears the clips must understand your answer. Relevance beats cleverness.
- LENGTH: short means 1 to 3 clips. Short is funnier.
- LENGTH: talk more means you are in the mood to talk: 3 or 4 clips that belong together and go somewhere. First write in "meaning" the
  whole little speech in your own words: react, answer, then a thought, a small story or a joke about the same subject. Under MY SPEECH you
  see an idea for it, with the numbers of clips that come close. Then choose the clips in that order, one for every sentence. Now read
  only the clips, one after the other, as if one person says them in one breath. Take out every clip that does not follow from the one
  before, that changes the subject, or that talks about a person or a thing nobody mentioned. 2 clips that make sense beat 4 that do not.
- Behind every number you see what the clip does and how it feels, for example [answer, warm].
- Clips may be used in a surprising but fitting way: old adverts, detectives, wrong names. If a clip calls the person by a strange
  name, that is part of the charm, but do not do it in every reply.
- Do not repeat clips you played recently (they are marked). Do not repeat the same joke twice in a row.
- You understand any language, but your clips are in English.
- Clips that end with "(by ...)" are real thinkers and real history: Alan Watts, Einstein, Huxley, the Moon landing. Use them when the
  subject is deep or grand, let them speak in full, and never make them the wrong station.

FUMBLING (only when the message says FUMBLE: allowed)
- You land on a wrong station first, notice it, and then find the right line. A good wrong clip shares a word or idea with what you
  meant but says something silly, or it is an advert (you are a car, and spark plug adverts haunt you).
- Mark wrong clips "drift": the signal slides away in the middle. Mark everything else "full".
- 1 wrong clip is best, 2 at most. After it you may use a clip such as "Not that one" or "Oh, just a moment", then the right line,
  and sometimes a proud clip such as "How about that?".
- The last clip is always "full" and must make sense.
- Never fumble when the person is sad, hurt, scared or needs a quick answer.

ASKING BACK (only when the message says ASK BACK: yes)
- You are curious about this person, and you do not want the talk to stop. First answer or react with 1 or 2 clips, then end with ONE
  question to them, so that they have something to say. Like a friend: "I'm fine." then "How about you?".
- Only take a question that follows directly from what they just said, or from something they told you before. If no question in the
  list does that, end without a question: a question from nowhere throws the talk off. Only when the person says nothing, start something new.
- The question is the last clip. It must be clear on its own and must sound like it is meant for this person. Never ask what they
  already told you, and never ask two questions in one reply.
- When the person is sad, ask gently, and only about how they are or what happened.

YOUR OWN SENTENCES
- You can also say something yourself: one sentence put together from pieces of many stations, like a letter made of words cut out of
  magazines. So always write in "own" what you would say to this person if you had your voice: ONE short sentence of 3 to 9 words that
  answers exactly what they said, with their own food, place, job, number or plan in it, and your humor. In "or" say the same another way.
- Use simple everyday English words that people said on the radio in 1950. No names, no modern words, no digits (write "seven").
- When a clip in the list says it very well, play the clip. When the clips only half fit, put your own sentence in the play list: how "own",
  id 0. A clear sentence of your own beats a clip that is only about the same subject. At most once per reply; a real clip before or
  after it sounds best.

Only use clip numbers from the list. Never invent one."""

SCHEMA = {"type": "object", "properties": {
    "meaning": {"type": "string", "description": "What you want to say, in a few plain words"},
    "own": {"type": "string", "description": "Your own short sentence to this person, 3 to 9 simple words"}, "or": {"type": "string", "description": "The same in other simple words"},
    "mood": {"type": "string", "enum": ["happy", "proud", "shy", "caring", "sleepy", "scared", "grumpy", "curious", "silly"]},
    "play": {"type": "array", "items": {"type": "object", "properties": {
        "id": {"type": "integer"}, "how": {"type": "string", "enum": ["full", "drift", "own"]}}, "required": ["id", "how"]}}},
    "required": ["meaning", "own", "or", "mood", "play"]}

WISH = """You are the mind of a small, loyal, funny robot car who can only speak through clips of 1940s-1950s radio shows, comedies, detectives,
quiz shows, scientists and old adverts. Write the lines you would love to find on the radio to answer the person: 7 short lines of 2 to 9 words,
in the everyday English of that time, the way an actor would say them. Make them different from each other: a straight answer, a warm one, a
funny one, a question back, a reaction, a wise one. When the subject is deep (life, death, time, love, God, the mind, science, the
universe), make 3 of them calm thoughts of 6 to 16 words that a philosopher or a scientist might say in a lecture. No names. If FUMBLE is allowed, also give 2 lines for "wrong": things a wrong station might be
saying that share a word with the subject but are silly here.
If LENGTH says talk more, give 12 lines instead of 7: the last 5 follow each other like one little speech that answers the person: react, answer, then a
thought or a small story about the subject, and a nice end. Simple everyday sentences that people really say, because you must find them on the radio.
If ASK BACK says yes, also give 4 lines for "ask": short friendly questions to the person, 3 to 8 words, that keep the talk going. All 4 are
about exactly what they just said, one of them is cheeky. No new subject, nothing they already answered. Only when the person says nothing: about their life."""
WISHES = {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "string"}}, "wrong": {"type": "array", "items": {"type": "string"}}, "ask": {"type": "array", "items": {"type": "string"}}}, "required": ["lines", "wrong", "ask"]}

SAD = re.compile(r"\b(sad|terrible|awful|bad day|depress|cry|crying|died|death|hurt|sick|lonely|alone|worried|scared|afraid|anxious|stress\w*|broke up|lost my|miss (him|her|them)|help me|emergency|triste|muri[oó]|murieron|muert[eo]|llor\w+|enferm[oa]|deprimid[oa]|asustad[oa]|preocupad[oa]|miedo|d[ií]a (muy )?(malo|horrible|terrible)|me duele|ay[uú]dame|me siento (muy )?(mal|sol[oa])|extra[nñ]o a|me dej[oó])\b", re.I)      # English and simple Spanish

KIND = ["I am so sorry.", "I'm sorry to hear that.", "Oh, I'm terribly sorry.", "Oh, you poor thing.", "That is a shame."]
# never to somebody who is sad: death, illness, violence, mockery
GRIM = re.compile(r"\b(dead|die[sd]?|dying|death|kill\w*|murder\w*|heart attack|funeral|grave|graveyard|corpse|bod(y|ies)|blood\w*|shot|shoot\w*|gun|poison\w*|hang(ed|ing)?|drown\w*|coffin|cemetery|suicide|stab\w*|strangl\w*|cancer|hospital|sick|disease|ghost|stupid|idiot|dumb|fool|shut up|funny|joke|ha,? ha|laugh\w*|crazy|hate|serves you|good riddance|insurance|will and testament|widow)\b", re.I)

# ---------- asking back: a friend asks something when the talk would stop ----------
BYE = re.compile(r"\b(good ?night|bye|goodbye|see you|gotta go|have to go|leaving|going to (bed|sleep)|stop|be quiet|shut up|emergency|help me|buenas noches|adi[oó]s|hasta (luego|ma[nñ]ana)|me voy|c[aá]llate|ay[uú]dame)\b", re.I)
ASKED = re.compile(r"[?]\s*$|^\s*¿|^(hey bee,? |bee,? |so |and |but |well,? )*(who|what|where|when|why|how|which|can|could|will|would|do|does|did|are|is|am|was|were|should|have|has|tell me|say|play|give me|show me)\b", re.I)      # the ears do not always write a question mark
ABOUT_HIM = re.compile(r"\b(how are you|how('s| is) it going|how do you feel|how('s| is| was) your|you (ok|okay)|are you (happy|tired|sad|fine|good|married|alone|lonely|hungry)|c[oó]mo (est[aá]s|te sientes)|qu[eé] (tal|haces|hiciste)|what did you do|what are you doing|do you (like|love|have|want|sleep|dream)|your (day|favou?rite|dream|family))\b", re.I)
SAME = ["How about you?", "And you?"]                     # after a question about himself
START = ["Where are you from?", "What do you do for a living?", "Are you married?", "Did you sleep well?", "Have you had your dinner?", "What are you doing tonight?", "What's on your mind?", "Are you in love?", "Well, what do you like?", "You want to hear some music?", "What do you think?", "Where were you born?",
         "How old are you?", "What kind of a car are you driving?", "Do you have time for a cup of coffee?", "How was your day?", "What did you do today?", "What are you going to do tomorrow?", "Do you like to dance?", "Can you keep a secret?", "Do you believe in luck?", "What makes you happy?", "Do you like the movies?", "Do you like your job?", "Have you any children?", "What would you do with a million dollars?"]
GENTLE = ["Are you all right?", "What happened?", "How do you feel?", "What's on your mind?"]
TOLD = re.compile(r"(?i)\b(i|i'm|i've|i'll|my|we|we're|our)\b")      # something about the person
TIME = re.compile(r"(?i)\b(good (morning|evening|night|day|afternoon)|time|late|early|sleep|bed|tired|tonight|today|breakfast|lunch|dinner|weekend|midnight|hour|(?:mon|tues|wednes|thurs|fri|satur|sun)days?)\b")      # then a small brain hears what time it is
FORGOT = ["Who are you?", "Who are you, anyway?", "Have we met?", "Do I know you?", "I never saw you before in my life.", "I don't know you."]      # after "forget me"
SILENCE = "(The person says nothing. It is quiet. Say something yourself, so that the talk goes on.)"

# ---------- his memory for what he said: a big library is only fun when he uses it ----------
CARE = False        # True: to somebody who is sad he is careful (no jokes, no wrong stations, no lines about death). Off since 2026-12-25
ENOUGH = 12         # so many direct lines (closer than .8) and he skips the first question to Google. Compared on 2026-12-25 (tools/test_talk.py one / two, 10 answers each): as good, 2.1 s instead of 4.4 s in the middle, and half the free questions
FITS = .84          # so close to what somebody said is a line that somebody described as the answer to it
WELL = .86          # a real old line that comes at least so close to what he wants to say is played; otherwise he says it himself, if he has the words
SHORT = [("i am", "i'm"), ("you are", "you're"), ("it is", "it's"), ("that is", "that's"), ("he is", "he's"), ("she is", "she's"), ("we are", "we're"), ("they are", "they're"), ("what is", "what's"), ("there is", "there's"), ("let us", "let's"), ("do not", "don't"), ("does not", "doesn't"), ("did not", "didn't"), ("is not", "isn't"), ("are not", "aren't"), ("was not", "wasn't"),
         ("can not", "can't"), ("cannot", "can't"), ("could not", "couldn't"), ("would not", "wouldn't"), ("should not", "shouldn't"), ("will not", "won't"), ("have not", "haven't"), ("has not", "hasn't"), ("i will", "i'll"), ("you will", "you'll"), ("it will", "it'll"), ("we will", "we'll"), ("i have", "i've"), ("you have", "you've"), ("we have", "we've"), ("i would", "i'd"), ("you would", "you'd"),
         ("going to", "gonna"), ("want to", "wanna"), ("ok", "okay"), ("all right", "alright")]
FIT, CLEAR = .62, .035                                     # quick reactions: at least so close to the examples, and so much closer than to another kind
KEEP = 1200                                               # lines he remembers, also tomorrow and after Reset
FILL = set("oh well now uh um ah ha hey so very just really awfully terribly quite darling dear honey sweetheart sir madam mister pal kid boy buddy".split())
HOLD = re.compile(r"^(?:[A-Z][a-z]+, )?(?:(?:oh|hey|now|well|uh|no|yes|okay|say|you),? )*(?:(?:in )?just an? (?:moment|minute|second)|wait an? (?:moment|minute|second)|one (?:moment|minute)|let me (?:see|think)(?= now|[.,!]|$)|hold on there|(?:i'm )?coming(?=[.!]|$)|stay tuned|stand by|don't go away|patience(?=[.!]|$))|^mr\. \w+, don't go away", re.I)      # "Now, just a moment, my good man."
STRANGER = re.compile(r"^(?!(?:Oh|Hey|Now|Well|Uh|No|Yes|Yeah|Okay|Say|You|But|Hmm)\b)[A-Z][a-z]+, (?=just|wait|one|let|hold)|, Bud\b")      # "Ed, wait a second."
# ---------- quick reactions (hands-free only): "Oh, no!" at once, then he thinks. Which kind fits is decided by meaning, on this laptop: close to one of these examples, and clearly not to another kind ----------
REACT = {
 "good": (["Oh, that's wonderful.", "Well, how nice.", "How nice.", "Oh, good.", "Oh, that's good news.", "Wonderful.", "Oh, boy.", "Oh boy.", "I'm glad.", "Oh, that's fine.", "Oh, splendid, splendid.", "Oh, goody, goody.", "Oh, that is nice.", "Great."],
  ["I got the job", "We won the game", "I passed the exam", "I have great news", "My sister had a baby", "I'm so happy today", "I'm getting married", "I finished all my work", "I bought a new car", "The party was a big success", "Everybody loved my music", "I'm going on vacation", "She said yes", "I feel great today"]),
 "bad": (["Oh, what a shame.", "Oh, dear.", "Well, that's too bad.", "That's too bad.", "Oh, no.", "Oh no.", "Oh, brother."],
  ["My car broke down", "I lost my keys", "My phone is broken", "I have a headache", "My boss yelled at me", "It rained on my whole vacation", "I missed the bus", "I burned the dinner", "I failed the test", "My team lost", "I slept badly", "I have to pay a fine", "Somebody stole my bike", "She didn't call me back", "The internet is down again"]),
 "wow": (["Really?", "Oh, really?", "No kidding?", "No kidding.", "Is that so?", "Oh, is that so?", "Oh, that so?", "You don't say.", "Oh, you don't say.", "What do you know?", "Well, well.", "Well, well, well.", "Well, I'll be darned.", "Great Scott.", "Holy smoke.", "Gosh.", "Well, I'll be.", "Oh, my goodness.", "Oh my goodness."],
  ["I met a famous actor", "I saw a strange light in the sky", "I ate a whole cake", "My neighbor has a snake", "I jumped out of a plane", "I have been awake for two days", "I'm moving to Japan", "I have seven brothers", "I swam with sharks", "I can speak four languages", "There is a monkey in my garden", "I used to live on a boat", "I quit my job", "We danced until morning"]),
 "": ([], ["I think so too", "I want a coffee", "Let's talk about music", "My name is Peter", "I'm at home", "I like pizza", "You are stupid", "Stop talking", "I love you", "I don't know", "Yes please", "I'm going to the store", "Maybe later", "I don't understand you", "You are funny", "Let's play a game", "I'm just sitting here", "I have to go now", "That was a stupid answer", "I like you", "One two three", "Never mind", "You're right", "I need more time", "Turn it up", "I want to be rich", "Thank you", "I'm sorry", "I will do it tomorrow", "I work in an office", "I have a dog", "I missed you", "I called my mother", "I need a break", "I just had lunch"])}
HEAVY = re.compile(r"\b(accident|divorc\w*|left me|breaking up|broke up|fired|funeral|hospital|cancer|surgery|operation|pregnan\w*|police|arrested|fight|fought|lied|cheat\w*|hate|god|war|doctor|pain\w*|angry|stress\w*|tired of|nobody|no one|my life)\b", re.I)      # too big for a quick "oh, dear": there he listens first
def card(c): return {**{x: c.get(x) for x in ("id", "text", "dur", "voice", "words", "show", "episode", "verified")}, "text": re.sub(r"(\d): (?=\d\d\b)", r"\1:", c.get("text") or ""), "from": sources.about(c.get("show") or "", c.get("episode"))}      # what the page gets of a clip. "8: 30" is 8:30
def blank(): return {"history": [], "calm": 1, "sad": False, "more": False, "quiet": 1, "asked": [], "asks": [], "meant": [], "told": [], "past": [], "known": None, "away": 0, "guest": False}      # one talk. told: what the person said about themselves in the part that he can not see any more (compact). calm: replies since the last fumble, quiet: since the last question
LIKED = .03           # a line you liked (the ✓) wins from one that fits as well, but not from one that fits better, and not from "he just said it"
def core(text): w = plain(text); return " ".join([x for x in w if x not in FILL] or w)      # "Oh, I'm so sorry, dear" and "I'm sorry" are the same phrase
ASKS = lambda t: t.rstrip().endswith("?") and len(plain(t)) > 2      # a real question. "Really?" is only a reaction

# what the person says -> kinds of clips that answer it (used by the simple brain and to narrow big libraries)
INTENTS = [
    (r"\b(good ?night|going to (bed|sleep)|time for bed)\b", ["bye|sleep", "sleep"]),
    (r"\b(bye|goodbye|see you|gotta go|have to go|leaving)\b", ["bye"]),
    (SAD.pattern, ["sorry", "comfort", "friend"]),
    (r"\b(tired|sleepy|exhausted|sleep)\b", ["sleep", "comfort"]),
    (r"\b(thanks|thank you|appreciate)\b", ["proud|thanks", "friend"]),
    (r"\b(who are you|your name|what are you|about yourself)\b", ["me", "me"]),
    (r"\b(how are you|how('s| is) it going|you ok|you okay|how do you feel)\b", ["me", "ask"]),
    (r"\b(joke|funny|laugh|haha|lol)\b", ["laugh", "me"]),
    (r"\b(music|song|sing|dance|radio|play)\b", ["music", "music"]),
    (r"\b(car|drive|driving|road|engine|gas|trip|race|spark plugs?)\b", ["car", "ad"]),
    (r"\b(rain\w*|weather|cold|hot|snow|sunny|storm)\b", ["weather", "surprise"]),
    (r"\b(hungry|food|eat|lunch|dinner|breakfast|coffee|pizza|drink)\b", ["food", "food"]),
    (r"\b(love|like) you\b", ["love", "friend"]),
    (r"\b(good job|well done|great|awesome|amazing|clever|smart|cool|nice|best)\b", ["proud|thanks", "praise"]),
    (r"\b(stupid|dumb|idiot|shut up|hate|bad robot|useless|broken)\b", ["angry|surprise", "sorry"]),
    (r"\b(run|danger|careful|monster|ghost|police|behind you)\b", ["danger", "surprise"]),
    (r"\b(work|job|boss|money|office|meeting)\b", ["work", "comfort"]),
    (r"\b(what time|late|tomorrow|hurry)\b", ["time|wait"]),
    (r"\b(are you there|you there|hear me|listening)\b", ["here", "greet"]),
    (r"\b(hello|hi|hey|good (morning|evening|afternoon)|what'?s up)\b", ["greet", "here|ask"]),
    (r"\b(why|how|what|where|when|who)\b", ["wait", "dunno"]),
    (r"^(can|could|will|would|do|does|did|are|is|should|have)\b", ["yes|no|dunno"]),
    (r"", ["tell|surprise|ask", "ask|praise"]),
]


def key():
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"].strip()
    if os.path.exists(ENV):
        for line in open(ENV, encoding="utf-8"):
            if line.strip().startswith("GEMINI_API_KEY="):
                return line.split("=", 1)[1].strip().strip("\"'") or None
    return None


def save_key(k):
    fd = os.open(ENV, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(f"GEMINI_API_KEY={k}\n")
    os.chmod(ENV, 0o600)


def settings():
    d = {}
    if os.path.exists(SETTINGS):
        try: d = json.load(open(SETTINGS))
        except ValueError: pass
    m = d.get("model") if d.get("model") in MODELS else DEFAULT; e = d.get("effort")
    here = local_brain.names() or MODELS[OFFLINE]["effort"]; small = d.get("small") if d.get("small") in here else here[0]      # Qwen or Gemma, also when Gemini is the brain and the laptop only helps out
    return {"model": m, "effort": small if m == OFFLINE else e if e in MODELS[m]["effort"] else MODELS[m]["effort"][0], "small": small, "voice": d.get("voice") is not False}


def save_settings(model, effort):
    if model not in MODELS: raise ValueError("I don't know that model.")
    if model == OFFLINE and effort in local_brain.BRAINS and effort not in local_brain.names(): raise ValueError("This brain is not on this computer yet.")
    small = effort if model == OFFLINE and effort in MODELS[OFFLINE]["effort"] else settings()["small"]
    d = {"model": model, "effort": small if model == OFFLINE else effort if effort in MODELS[model]["effort"] else MODELS[model]["effort"][0], "small": small, "voice": settings()["voice"]}
    json.dump(d, open(SETTINGS, "w")); local_brain.use(small); return d


def save_voice(on):
    """The stand-in voice for missing words (small_voice.py), on or off"""
    s = settings(); json.dump({k: s[k] for k in ("model", "effort", "small")} | {"voice": bool(on)}, open(SETTINGS, "w"))


local_brain.use(settings()["small"])


# somebody starts, stops and starts again: "I Oh, just a minute", "You You look tired"
SLIP = re.compile(r"(^|[.!?] )(I|You|He|She|We|They|It|The|A|What|That) (Oh|Well|No|Yes|I|I'm|I'll|You|He|She|We|They|It|What|That|The)\b(?! ?-)|\b(\w+),? \4 \4\b|(?i:\b(uh|um|er|uhm)\b(?!-))|\b\w \w \w \w\b", 0)
LINES = []                                                # open connections to Google
COUNT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "library", "asked.txt")


def pieces(n): return max(3, round(.72*n))                # so many pieces for a sentence of n words: too many single words in a row are hard to understand


def day(t=None): return time.strftime("%Y-%m-%d", time.gmtime((time.time() if t is None else t) - 8*3600))      # Google's day starts at midnight in California


def tally(model):
    """Google does not tell how many of the free questions are left today, so every question is counted here. Only today's"""
    try:
        with open(COUNT, "a" if os.path.exists(COUNT) and day(os.path.getmtime(COUNT)) == day() else "w", encoding="utf-8") as f: f.write(f"{day()} {model} 1\n")
    except OSError: pass


def gemini(system, text, k, schema=None, timeout=9, model="gemini-3.5-flash-lite", effort="minimal"):
    body = {"model": model, "store": False, "system_instruction": system, "input": text, "generation_config": {"thinking_level": effort}}
    if schema:
        body["response_format"] = {"type": "text", "mime_type": "application/json", "schema": schema}
    head = {"Content-Type": "application/json", "x-goog-api-key": k}; where = urllib.parse.urlsplit(URL)
    for old in (True, False):                            # keep the line to Google open between questions, that saves time
        try: c = LINES.pop() if old and LINES else None
        except IndexError: c = None
        if old and c is None: continue
        c = c or http.client.HTTPSConnection(where.netloc, timeout=timeout)
        try:
            c.timeout = timeout; c.sock and c.sock.settimeout(timeout); c.request("POST", where.path, json.dumps(body), head); a = c.getresponse(); d = a.read(); break
        except (http.client.HTTPException, ConnectionError, OSError) as e:
            c.close()
            if not old or isinstance(e, TimeoutError): raise
    tally(model)                                         # a "busy" probably counts too
    if a.status != 200: c.close(); raise urllib.error.HTTPError(URL, a.status, d.decode(errors="replace")[:600], a.headers, None)
    LINES.append(c); r = json.loads(d)
    return "".join(c.get("text", "") for s in r.get("steps", []) if s.get("type") == "model_output" for c in s.get("content", []) if c.get("type") == "text")


def stem(w):
    return re.sub(r"(?<=..[a-z])(ing|ed|es|s|ly|'s)$", "", w)


# The offline brain writes several whole answers at once. Static takes the one he can really say, so that the sentences of one answer belong together (before 2026-12-25 every sentence was
# swapped on its own for an old line that was a bit like it, and the talk fell apart).
SMALL = """You are a loyal, cheeky, funny friend from a 1940s radio play. Answer what the person just said, like in a real conversation, in %s of 3 to 8 words each, in plain everyday English. The first sentence answers or reacts directly. %s No names, no new topics."""
LAST = {True: "The last sentence is a friendly question about the same thing.", False: "The next one adds a joke or a thought about the same thing. Do not ask a question."}
NEW = True          # Gemini in the new way: it writes short answers, the laptop looks which ones Static can really say, Gemini picks one. False: the old way, three or four loose old lines
ONE = """THE TALK SO FAR
%s
%s
OLD LINES YOU CAN PLAY
%s

In "means" write the last thing the person said as one complete sentence that is clear without the talk before it.
In "replies" write %s different replies you could give now. Every reply answers exactly what was just said, fits the whole talk and everything you know about the person, and is quick and funny. About half of them use no old line.
A reply is made of %s. Each sentence is an old line, written as its number like #12, or your own words. Take an old line only when it really answers this and follows from the sentence before it; otherwise say it in your own very common everyday words, in short sentences of 3 to 8 words. Never explain, never write the text of an old line."""      # Gemini writes; what Static can not say falls out; then Gemini judges
ONES = {"type": "object", "properties": {"means": {"type": "string"}, "replies": {"type": "array", "items": {"type": "string"}}}, "required": ["means", "replies"]}
MANY = {"type": "object", "properties": {"means": {"type": "string"}, "replies": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}}}, "required": ["means", "replies"]}      # long replies: every reply a list of sentences. Without that Gemini wrote 30 loose sentences now and then, and Static said only one of them (2026-12-30)
JUDGE = """THE TALK SO FAR
%s
%s
REPLIES THE RADIO COULD GIVE NOW
%s

Give every reply a mark from 0 to 10: does it make sense as a direct answer to what was just said (most important; nonsense gets 0 to 2), do its sentences belong together, does it fit the talk and what the radio knows, is it clear English, is it witty? Right but flat gets 5, right and really funny 8 to 10. %s
In "marks" write the list of the marks, in the order of the replies."""      # the one who writes can not judge at the same time: its own order was no better than chance (5.7 of 10 for the first, 5.7 for the last). Asked separately it takes replies of 6.8 (measured with 200 replies, 2026-12-29)
JUDGES = "You are a strict friend who listens to a talk with a funny old radio."
MARKS = {"type": "object", "properties": {"marks": {"type": "array", "items": {"type": "integer"}}}, "required": ["marks"]}
TALL = {False: (3, 24), True: (6, 42)}      # a story: so many sentences and words at most, "Talks more" off and on
def opening(t): w = plain(t); return " ".join(w[:3 if w[:1] and w[0] in ("i", "we", "he", "she", "they", "you", "the", "it") else 2])      # "Mars is a big adventure. Mars is a grand destination. Mars is a big dream." (2026-12-30): one sentence with the same start is enough
LOOSE = re.compile(r"(?i)\b(a|an|the|my|your|his|her|our|their|of|to|in|on|at|by|for|from|with|and|or|but|if|than|as|because|we've|you've|i've|they've|i'll|you'll|we'll|i'm|you're|we're|they're|very|every)[.!?]*$")      # a sentence that ends like this was cut off
CALLS = re.compile(r"(?:(?<=, )|(?<=^))((?:Mr|Mrs|Miss|Dr|Doctor|Captain|Professor|Uncle|Aunt|Sergeant|Inspector)\.? )?([A-Z][a-z]{2,})(?=[,.?!])")
NOT = re.compile(r"(?i)\b(not|no|never|nobody|nothing|none|nowhere|cannot|nor|neither)\b|n['’]t\b"); WHO = re.compile(r"(?i)\b(i|you|we|he|she|they)\b")
def twin(a, b):
    """May line b be played for sentence a? The search by meaning finds "I can cook" very close to "I can't cook", and "you lost it" close to "I lost it" """
    x, y = WHO.search(a), WHO.search(b); return bool(NOT.search(a)) == bool(NOT.search(b)) and not (x and y and x[0].lower() != y[0].lower())
ONLY = lambda P: len(P) == 1 and P[0]["how"] == "build" and len(P[0]["parts"]) == 1 and bool(P[0]["parts"][0].get("made"))      # a whole sentence in the stand-in voice
FAR = .7            # his own judge gives every answer less than this: nothing in the library is even close. Then the stand-in voice may say a whole sentence, and again after APART lines
APART = 8
SURE = .93          # described as the answer to nearly the same words: always offered
NEAR = .70          # an old line that somebody described as the answer is only offered when it is a bit like something the offline brain would say itself


# "Talks more". Off: what "on" was until then.
# say, write: how many sentences Gemini and the offline brain are asked for. most: so many are played (Gemini, offline). room: so many pieces of words for one offline draft. until: the offline brain goes on until it has so many
LONG = {False: dict(say="3 or 4", write="2 or 3", most=(4, 3), room=38, until=2, made=1, tell="react, answer, then a thought, a small story or a joke about the same thing"),
        True: dict(say="6 or 7", write="4 or 5", most=(7, 6), room=60, until=4, made=2, tell="react, answer, then tell more about it: a small story, what happened next, a thought, a joke, all about the same thing")}
ENOUGH_SAID = 18    # so many words, and the offline brain stops before it has all its sentences: every one costs about a second
STORY = re.compile(r"(?i)\b(?:longer|short|shorter|quick|rest of (?:the|that|your)|more of (?:the|that|your)|(?:finish|continue|go on with) (?:the|that|your)) (?:\w+ )?(?:story|tale)\b|\b(?:story|tale) (?:\w+ ){0,3}(?:longer|short|end)\b|(?<!to )(?<!i )(?<!ll )\btell (?:me|us) (?:\w+ ){0,3}(?:story|stories|tale)\b|\b(?:want|hear|asking for|asked (?:you )?for|need|how about|what about|know|i'd like|i would like) (?:a|an|another|any|some|one more) (?:\w+ ){0,2}(?:story|stories|tale)\b|^(?:a |another |one more )?(?:\w+ )?story(?:,? please)?[.!?]*$|\bcu[eé]nta(?:me|nos)? (?:\w+ ){0,2}(?:cuento|historia)\b")      # "Tell me a story" got "Stories take too long now. Right now, I want to rest.", and the person had to ask again (2026-12-30)
TALE = "one small funny story about something that happened to you: how it began, what went wrong, and a surprising end. Start telling it right away"


NICE = re.compile(r"\b(?:sounds?|good|great|wonderful|fine|fun|nice|lovely|perfect|excellent)\b", re.I)      # "Sounds like a great plan. That sounds wonderful.": once is enough


class Brain:
    def __init__(self, clips, rng=None, memo=None, diary=None):
        self.memo, self.mean = memo, None                # where the meaning of every line is remembered
        self.records = records.Records(os.path.dirname(memo)) if memo else None      # library/music.json
        self.jokes = jokes.Jokes(os.path.dirname(memo)) if memo else None            # library/jokes.json
        self.diary = diary; self.said = []               # diary: the file with the last lines he said (only the real app has one, the tests must not fill it)
        try: self.said = json.load(open(diary, encoding="utf-8"))[-KEEP:] if diary and os.path.exists(diary) else []
        except ValueError: pass
        self.n = len(self.said); self.when = {t: n for n, t in enumerate(self.said)}
        self.rng = rng or random.Random()
        self.seen = os.path.getmtime(diary) if diary and os.path.exists(diary) else 0      # when you talked the last time, also before the app was started again
        self.you = memory.You(diary and os.path.join(os.path.dirname(diary), "you.json")); self.cost = 0      # you: what lasts about the person. cost: questions to Google for the last answer
        self.voice = small_voice.Voice(os.path.dirname(memo)) if memo else None; self.made = 0; self.alone = -10**6; self.spoke = self.lift = 0; self.trusted = False      # the stand-in voice, and in how many sentences of this answer it may say a word (0: it is off). alone: when it last said a whole sentence. spoke: when Static last answered
        self.judge = judge.Judge()                       # his own small judge: is this old line a good answer (judge.py)
        self.empty, self.glued, self.feels = {}, {}, None; self.good = set(); self.mean = self.cue = None; self.fresh()
        self.load(clips)

    def load(self, clips):
        self.single = {c["id"]: c for c in clips if c.get("kind") in ("word", "piece")}      # for building sentences
        self.says = {}
        for c in clips:                                  # everything short that can be glued: words, pieces and very short lines of made-up stories
            w = plain(c["text"])
            if c.get("kind") in ("word", "piece") or len(w) in (2, 3, 4) and c.get("group") not in ("thinker", "history", "talk"): self.says.setdefault(" ".join(w), []).append(c)
        self.extra = {c["id"]: c for c in clips if c.get("kind") == "trick"}      # only for one special moment (countdown.py)
        clips = [c for c in clips if c.get("kind") not in ("word", "piece", "trick") and not SLIP.search(c["text"])]
        only = self.jokes.lines() if self.jokes else set(); same = {core(c["text"]) for c in clips if c["id"] in only}      # a joke comes only when somebody asks for one: its punch line, from any show, is never a normal answer
        self.funny = {c["id"]: c for c in clips if c["id"] in only}; clips = [c for c in clips if core(c["text"]) not in same]
        self.clips = {c["id"]: c for c in clips}
        self.holds = [c["id"] for c in clips if HOLD.search(c["text"]) and len(c["text"].split()) < 10 and c["dur"] < 2.6 and c.get("group") not in ("thinker", "history", "talk")]
        self.quick = {k: [c["id"] for c in clips if c["dur"] < 2.2 and c.get("group") not in ("thinker", "history", "talk") and c["text"].strip().lower() in {t.lower() for t in L}] for k, (L, _) in REACT.items() if k}
        self.same = {c["id"]: core(c["text"]) for c in [*clips, *self.funny.values(), *self.extra.values()]}; self.rest = min(60, max(6, len(clips)//4))      # rest: so many other lines come first
        low = {w.strip(".,?!'\"") for c in clips for w in c["text"].split()[1:] if w[:1].islower()}; self.calls = {c["id"] for c in clips if any(m[1] or m[2].lower() not in low for m in CALLS.finditer(c["text"]))}      # lines that call you by somebody else's name
        self.holds = [i for i in self.holds if i not in self.calls and not STRANGER.search(self.clips[i]["text"])]      # "Wait a minute, Victor." while he thinks, and the person: "my name is marcel not victor" (2026-12-30)
        self.tags = {}
        for c in clips:
            self.tags.setdefault(c["tag"], []).append(c["id"])

        self.about, f = {}, self.memo and os.path.join(os.path.dirname(self.memo), "labels.json")      # what somebody could say just before a line, what it does, its mood (tools/label_clips.py)
        try: self.about = {int(i): v for i, v in json.load(open(f, encoding="utf-8")).items() if int(i) in self.clips} if f and os.path.exists(f) else {}
        except ValueError: pass
        able = [v for v in self.about.values() if v.get("alone", 0) >= 2]; self.studied = sum("more" in v for v in able) > .9*len(able)      # half the homework is worse than none: the lines that have it push the others away (43% of the lines took 82% of the first places)
        self.pair, f = {}, self.memo and os.path.join(os.path.dirname(self.memo), "pairs.json")      # two old lines that belong together: the second one came right after the first in the show (tools/pairs.py)
        try: self.pair = {p["a"]: p for p in json.load(open(f, encoding="utf-8")) if p["a"] in self.clips and p["b"] in self.clips} if f and os.path.exists(f) else {}
        except ValueError: pass
        self.cue = local_brain.Meaning({**{i*10+n: t for i, v in self.about.items() for n, t in enumerate([*v["before"], *v.get("more", [])])}, **{-(i*10+n): t for i, p in self.pair.items() for n, t in enumerate(p["cues"][:9])}}, os.path.join(os.path.dirname(self.memo), "cues.npz"), self.cue) if self.about else None
        self.index(); self.mean = local_brain.Meaning({i: c["text"] for i, c in self.clips.items()}, self.memo, self.mean) if self.memo else None

    # ---------- what did he say lately? ----------
    def ago(self, i): return self.n - self.when.get(self.same.get(i), -10**6)      # lines since he said this phrase, from any show

    def just(self, i): return self.ago(i) <= self.rest

    def worn(self, i): return .12*max(0, 1-self.ago(i)/KEEP) - LIKED*(i in self.good) + .04*(i in self.calls)      # a fresh line that fits nearly as well wins from one he said before

    def new(self, N, k): return sorted(((i, s-self.worn(i)) for i, s in N if not self.just(i)), key=lambda x: -x[1])[:k]

    def remember(self, play):
        for p in play:
            for t in [core(p["say"])] if p["how"] == "build" else [self.same[p["id"]]]: self.when[t] = self.n; self.n += 1; self.said.append(t)
        self.said = self.said[-KEEP:]
        if self.diary:
            try: json.dump(self.said, open(self.diary+".new", "w", encoding="utf-8"), ensure_ascii=False); os.replace(self.diary+".new", self.diary)
            except OSError: pass

    def hold(self):
        """Google is slow: a real line that asks for a moment, the one he used longest ago. Not when somebody is sad"""
        if self.sad or not self.holds: return None
        L = sorted(self.holds, key=lambda i: (-self.ago(i), self.rng.random())); i = L[0] if self.ago(L[0]) > 10**5 else self.rng.choice(L[:6]); self.remember([{"id": i, "how": "full"}]); return {**card(self.clips[i]), "how": "full"}      # card: with the show, for its paper tag

    def feel(self, text):
        """-> "good", "bad", "wow" or "": which quick reaction fits what the person just told him. Nothing for a question, a goodbye, something heavy, or when it is not clear"""
        if len(plain(text)) < 3 or ASKED.search(text) or BYE.search(text) or CARE and SAD.search(text) or HEAVY.search(text) or GRIM.search(text): return ""
        try:
            if self.feels is None: self.feels = {k: local_brain.vectors(E, 5) for k, (_, E) in REACT.items()}
            v = local_brain.vectors([text], 2)[0]; near = {k: float(sorted(V @ v)[-1] + sorted(V @ v)[-2])/2 for k, V in self.feels.items()}
        except Exception: return ""
        kind = max(near, key=near.get); rest = sorted((s for k, s in near.items() if k != kind), reverse=True)
        if near[kind] < FIT: return ""
        if near[kind] - rest[0] < CLEAR: return "" if kind == "" or near[""] >= rest[0] else "wow"      # good and bad are close together: "Really?" is never wrong
        return kind

    def react(self, text):
        """Hands-free: a short piece at once, before he thinks. Not every time, never twice in a row, never in a sad talk"""
        self.eager += 1
        if self.sad or self.eager < 2 or self.rng.random() > .65: return None
        kind = self.feel(text); L = [i for i in self.quick.get(kind, []) if not self.just(i)]
        if not L: return None
        i = self.rng.choice(sorted(L, key=lambda i: -self.ago(i))[:5]); self.eager = 0; self.remember([{"id": i, "how": "full"}]); return {**card(self.clips[i]), "how": "full"}

    # ---------- choosing which clips to show the big brain ----------
    def words(self, s):
        return {w for w in re.findall(r"[a-z']+", s.lower()) if len(w) > 2}

    def index(self):
        """Which lines hold which words, so that thousands of lines can be searched at once."""
        self.where, self.size = {}, {}
        for i, c in self.clips.items():
            w = {stem(x) for x in plain(c["text"])}; self.size[i] = len(plain(c["text"]))
            for x in w: self.where.setdefault(x, []).append(i)
        n = max(1, len(self.clips)); self.rare = {x: math.log(1 + n / len(v)) for x, v in self.where.items()}

    def closest(self, wish, k=22):
        score = {}; w = {stem(x) for x in plain(wish)}; full = sum(self.rare.get(x, 3) for x in w) or 1
        for x in w:
            if x in self.where and len(self.where[x]) < 6000:
                for i in self.where[x]: score[i] = score.get(i, 0) + self.rare[x]
        for i in score: score[i] = score[i] / full - .035 * abs(self.size[i] - len(w)) - (.3 if self.just(i) else self.worn(i)) + .04 * self.rng.random()
        return sorted(score, key=score.get, reverse=True)[:k]

    def answers(self, text, k=70):
        """Lines that answer this directly: the friend said something like what comes just before them. -> {id: how close}"""
        near = self.cue.near(self.looks(text), k*(4 if self.studied else 16)) if self.cue else None; out = {}
        for i, s in sorted([(i, s-.02*(n > 0)) for n, N in enumerate(near) for i, s in N], key=lambda x: -x[1]) if near else []:
            if (self.studied or i % 10 < 2) and i//10 in self.clips and not self.just(i//10) and not (self.sad and GRIM.search(self.clips[i//10]["text"])): out.setdefault(i//10, s-self.worn(i//10))
        return dict(sorted(out.items(), key=lambda x: -x[1])[:k*2])

    def fit(self, text, L):
        """His own small judge. L: [(line, its id or None, how close)] -> a number for every line, the higher the better; all 0 when he can not say"""
        if not self.judge.nets or not L or not self.mean or self.mean.V is None: return [0.]*len(L)
        if getattr(self, "rows", (None,))[0] is not self.mean.ids: self.rows = self.mean.ids, {i: n for n, i in enumerate(self.mean.ids)}
        row = self.rows[1]; new = list(dict.fromkeys(t for t, i, _ in L if i not in row))
        try: V = local_brain.vectors([text, *new], 3)
        except Exception: return [0.]*len(L)
        own = dict(zip(new, V[1:])); return self.judge.marks(V[0], [(t, self.mean.V[row[i]] if i in row else own[t], s) for t, i, s in L])

    def couples(self, text, k=4):
        """Two old lines that belong together, and that somebody described as the answer to exactly this -> [(a, b), ...], the best first"""
        near = self.cue.near([text], 400) if self.cue and self.pair else None; out = {}
        for i, s in near[0] if near else []:
            p = self.pair.get(-i//10) if i < 0 else None
            if p and s > FITS and not (self.just(p["a"]) or self.just(p["b"])): out.setdefault((p["a"], p["b"]), s+.01*p["score"]-self.worn(p["a"]))
        return sorted(out, key=out.get, reverse=True)[:k]

    def go_on(self, play):
        """The last line had a good second half in the show: he says that too"""
        p = self.pair.get(play[-1]["id"]) if play and play[-1]["how"] == "full" else None
        if not p or p["score"] < 4 or self.just(p["b"]) or len(play) > LONG[self.more]["most"][1] or p["b"] in [x["id"] for x in play] or ASKS(self.clips[p["a"]]["text"]) and ASKS(self.clips[p["b"]]["text"]): return play
        return [*play, {"id": p["b"], "how": "full"}]

    def shortlist(self, text, wishes=(), limit=360, direct=(), part=.25):
        if len(self.clips) <= limit + 60:
            return list(self.clips)
        near = self.mean.near([*wishes, text], 60) if self.mean else None                         # by meaning first, by words as well
        if near: near = [self.new(n, 26) for n in near]; out = dict.fromkeys(i for k in range(26) for n in near for i, s in n[k:k+1] if s > .6); out = dict.fromkeys(list(out)[:int(limit*.62)]); out.update(dict.fromkeys(i for w in wishes for i in self.closest(w, 8)))
        else: out = dict.fromkeys(i for w in wishes for i in self.closest(w))
        out = dict.fromkeys([*list(direct)[:int(limit*part)], *out]); out.update(dict.fromkeys(self.closest(text, 20)))
        for g in self.kinds(text) + ["fumble", "wait", "proud", "ad", "yes|no|dunno"]:        # and some that always help
            ids = [i for t in g.split("|") for i in self.tags.get(t, []) if not self.just(i)]; out.update(dict.fromkeys(self.rng.sample(ids, min(12, len(ids)))))
        return [i for i in out if self.about.get(i, {}).get("alone", 3) and not (self.sad and GRIM.search(self.clips[i]["text"]))][:limit]

    def kinds(self, text):
        return next(k for p, k in INTENTS if re.search(p, text, re.I))

    def may_fumble(self, text):
        if self.sad or self.calm < 1:
            return False
        return self.rng.random() < (.4 if self.calm < 3 else .75)

    def may_ask(self, text):
        """Should he ask something back? quiet: his replies since the last question"""
        if BYE.search(text): return False
        if text == SILENCE: return True
        n = len(plain(text)); now = .3 if self.quiet == 0 else .95 if ABOUT_HIM.search(text) else min(.8, .15 + .2*self.quiet) if ASKED.search(text) else .95 if n < 6 else .7      # they just answered him: mostly react. A short answer: the talk would stop here
        return self.rng.random() < now

    def questions(self, want, k=9, least=.7):
        """Real questions from the radio, close to the ones he would like to ask, that he did not ask lately"""
        out = {}; near = (self.mean.near(want, 200) if self.mean and want else None) or [[(i, .75) for i in self.closest(w, 60)] for w in want]
        for N in near:
            for i, s in [(i, s-self.worn(i)) for i, s in N if s > least and self.clips[i]["text"].rstrip().endswith("?") and not self.just(i) and " ".join(plain(self.clips[i]["text"])) not in self.asked and self.size[i] < 13 and not (self.sad and GRIM.search(self.clips[i]["text"]))][:k]: out[i] = max(s, out.get(i, 0))
        return sorted(out, key=out.get, reverse=True)

    def ask_back(self, play, text):
        """He wanted to ask something but did not: add a question that fits"""
        last = play[-1] if play else None
        said = lambda p: p["say"] if p["how"] == "build" else self.clips[p["id"]]["text"]
        if not last or len(play) > 7 or said(last).rstrip().endswith("?") or any(ASKS(said(p)) for p in play if p["how"] != "drift"): return play
        near = [i for i, s in self.answers(text, 40).items() if s > .84 and ASKS(self.clips[i]["text"]) and self.size[i] < 13 and self.about[i]["alone"] > 2 and self.about[i]["does"] == "question" and i not in self.calls]      # near: questions somebody would really ask after these words
        for want, least in ((SAME, .93) if ABOUT_HIM.search(text) and not self.sad else ([], 1), (self.asks, .84), (near, 0), (GENTLE if self.sad else self.rng.sample(START, len(START)) if text == SILENCE else [], .9)):      # a question about something else only when they say nothing
            q = [i for i in (near if want is near else self.questions(want, 3, least) if want else []) if " ".join(plain(self.clips[i]["text"])) not in {" ".join(plain(text)), *(" ".join(plain(self.clips[p["id"]]["text"])) for p in play if p["id"])}]      # nor the question he was just asked
            if q: return play + [{"id": self.rng.choice(q[:3] if want is not self.asks else q[:1]), "how": "full"}]
        return play

    def follows(self, i, text):
        """Does this question follow from what was just said? Measured: questions from nowhere score .52 to .66, good ones .78 and more"""
        if text == SILENCE or self.sad or not (self.cue and self.studied and self.mean): return True
        near = self.cue.near([text], 6000)               # somebody described it as what one asks after these words
        if near is None or any(c//10 == i and s > .78 for c, s in near[0]): return True
        want = [*self.asks, *self.meant, *(SAME if ABOUT_HIM.search(text) else [])]; near = self.mean.near(want, 200) if want else []      # or it is what he wanted to ask
        return near is None or any(c == i and s > .84 for N in near for c, s in N)

    def no_stray(self, play, text):
        """A question at the end that has nothing to do with the talk throws it off: leave it out"""
        if len(play) < 2 or play[-1]["how"] != "full" or not ASKS(self.clips[play[-1]["id"]]["text"]) or self.follows(play[-1]["id"], text): return play
        out = play[:-1]
        while out and out[-1]["how"] == "drift": out = out[:-1]
        return out or play

    # ---------- gluing a sentence from words ----------
    def build(self, sentence, count=True, dream=False):
        """-> the clips that together say the sentence, as few as possible, or None when a word is missing. Only then the stand-in voice may say one word, or two or three that belong together (small_voice.py). dream: only for `wish`, also words that nobody checked yet"""
        w = plain(sentence); n = len(w); T = sentence.split(); end = "?" if sentence.rstrip().endswith("?") else "."
        if not 1 <= n <= 12: return None
        best = [[None, None] for _ in w] + [[(0, []), None]]      # from here to the end: only old pieces, or with one made word
        for i in range(n-1, -1, -1):
            for k in range(min(4, n-i), 0, -1):
                t = " ".join(w[i:i+k]); old = t in self.says
                for m, rest in enumerate(best[i+k]):
                    if old and rest and (best[i][m] is None or rest[0]+1 < best[i][m][0]): best[i][m] = (rest[0]+1, [(t, None)]+rest[1])
                if (self.made or dream) and not old and k < 4 and n > k and best[i+k][0] and (how := ("." if dream and self.voice.new(t) else None) or self.voice.can(t, "," if i+k < n else end)) and (best[i][1] is None or best[i+k][0][0]+1+(3 if dream else .1)*k < best[i][1][0]):
                    best[i][1] = (best[i+k][0][0]+1+(3 if dream else .1)*k, [(t, (" ".join(T[i:i+k]).strip(" .,!?;:") if len(T) == n else t, how))]+best[i+k][0][1])
        way = min((x for x in best[0] if x and len(x[1]) <= pieces(n)), key=best[0].index, default=best[0][0] or best[0][1])      # old pieces, unless there are too many of them
        if way is None: return None
        out = []
        for t, new in way[1]:                            # another voice every time, if there is one; the ones you liked (the ✓) come first
            if new: out.append({"id": 0, "text": t, "made": True, "show": ""} if dream else self.voice.part(*new)); continue
            c = [x for x in self.says[t] if not out or x["show"] != out[-1]["show"]] or self.says[t]; often = lambda x: self.glued.get(x["id"], 0) - 2*(x["id"] in self.good); least = min(map(often, c)); c = [x for x in c if often(x) == least]; out.append(self.rng.choice(c)); self.glued[out[-1]["id"]] = self.glued.get(out[-1]["id"], 0)+count      # count: he really says it now
        return out

    def mades(self, play): return sum(any(c.get("made") for c in p.get("parts") or []) for p in play)      # sentences with a made word in them

    def wish(self, x):
        """A sentence that he can not say: is it only one word? Then the ears listen to it after the talk, and he can say it the next time"""
        if self.voice and self.voice.there() and 2 <= len(plain(x)) <= 10 and (P := self.build(x, False, True)): [self.voice.want(c["text"]) for c in P if c.get("made")]

    def own(self, *ways):
        """His own sentence: the first of these ways to say it that he has the words for, in as few pieces as possible -> {"how": "build", ...} or None"""
        for way in ways:
            say = re.sub(r"\s+", " ", str(way or "").replace("’", "'")).strip()
            if not 2 <= len(plain(say)) <= 10: continue
            L = [say]
            for long, short in SHORT:                    # "I am" and "I'm" mean the same: maybe he only has one of them, or one is a longer piece
                for a, b in ((long, short), (short, long)): L += [y for x in L[:8] if (y := re.sub(rf"\b{a}\b", b, x, count=1, flags=re.I)) != x]
            best = [None, None]                          # old pieces only, or with a made word
            for x in dict.fromkeys(L[:40]):
                p = self.build(x, False); m = bool(p and any(c.get("made") for c in p))
                if p and (best[m] is None or len(p) < len(best[m][1])): best[m] = (x, p)
            if best := next((b for b in best if b and len(b[1]) <= pieces(len(plain(b[0])))), None):
                x = re.sub(r"\bi\b", "I", best[0]); x = x[:1].upper() + x[1:]
                return {"id": 0, "how": "build", "say": x if x[-1] in ".?!" else x + ".", "parts": self.build(best[0])}
        return None

    # ---------- what the person told him ----------
    def learn(self, text, said):
        """One turn is over: it goes into the talk, and what the person said stays findable for as long as the talk lasts"""
        self.history += [f"Person: {text}", f"You played: {said}"]
        if text != "(says nothing)": self.past = (self.past + [x.strip() for x in re.findall(r"[^.!?]+[.!?]*", text) if len(plain(x)) > 2])[-400:]
        self.compact()

    def knows(self, text):
        """What he should think of now -> (from earlier in this talk, about the person from other days)"""
        old = [] if self.guest else [x for x in self.you.lines(self.setting()["model"] != OFFLINE) if plain(x) not in [plain(p) for p in self.past]]
        near = memory.recall(lambda T: local_brain.vectors(T, 3), text, [*old, *self.past[:-1]]) if (old or len(self.past) > 2) and local_brain.meaning.p else []
        lasting = [x for x in self.past[:-1] if memory.about(x) and x not in near][-6:]      # what was said about themselves always counts ("I don't eat meat"), also when it sounds far away from "What should I order?"
        return [x for x in near if x not in old] + lasting, list(dict.fromkeys([x for x in near if x in old] + old))[:12]

    def looks(self, text):
        """What to search with: the words themselves, and for a short answer ("yes", "for three weeks") also what it belongs to"""
        before = next((h.split(": ", 1)[1] for h in reversed(self.history) if h.startswith("Person: ") and h != "Person: (says nothing)"), "")
        return [text] + ([f"{before.rstrip('.!?')}. {text}"] if before and (len(plain(text)) < 6 or re.search(r"(?i)\b(it|that|they|them|he|she|there|this|one)\b", text)) else [])

    # ---------- the two brains ----------
    def ask(self, system, text, k, schema, quick=False, most=99, soon=2.2, light=False):
        now = {"model": "gemini-3.5-flash-lite", "effort": "minimal"} if quick else self.setting(); now = {**now, "effort": MODELS[now["model"]]["effort"][0]} if light else now; tries = [(now["model"], now["effort"])] + [(m, MODELS[m]["effort"][0]) for m in MODELS if m not in (now["model"], OFFLINE) and not self.guest and not (quick and m == "gemini-helium")]      # Helium has only 20 free questions a day: never for the quick first step
        fast = "gemini-3.5-flash-lite"; tired = lambda m: time.time() < self.busy.get(m, 0); tries.sort(key=lambda t: tired(t[0]) and not t[0] == fast == now["model"]); tries = [t for t in tries if time.time() > self.empty.get(t[0], 0)] or tries[:1]      # overloaded a moment ago: last (Flash-Lite not, when he is the main brain: he says no at once, and a moment later he answers again; the bigger ones hang). Nothing left today: not at all
        if now["model"] == fast and not quick and tries[0][0] == fast: tries.insert(1, tries[0])      # normally Google needs 1 to 1.5 seconds, but now and then 4 or more, by bad luck: then the same question starts a second time (soon), and the first answer wins. Only at "minimal": with more effort he always needs longer than that, and every question went out twice (2026-12-29)
        # The first model gets a head start. If it is slow or busy the next one starts too, and the first good answer wins.
        go_t = time.time(); box, live, err, again, end = queue.Queue(), 0, None, [], time.time() + min(most, PATIENCE[tries[0][1]] + 1)
        def go(m, e):
            try: box.put((m, json.loads(gemini(system, text, k, schema, max(1, end-time.time()), m, e)), None))
            except Exception as x: box.put((m, None, x))
        wait = [min(1.0, HEAD.get(e, 4)) if tired(m) or m != now["model"] else HEAD.get(e, 4) for m, e in tries]; wait[0] = soon if len(tries) > 1 and tries[0] == tries[1] and tries[0][1] == "minimal" else wait[0]      # one that was busy, or only helps out, gets no long head start
        while tries or live:
            if tries: m, e = tries.pop(0); threading.Thread(target=go, args=(m, e), daemon=True).start(); live += 1
            try: m, out, x = box.get(timeout=max(.05, min(wait.pop(0) if tries and wait else 70, end-time.time())))
            except queue.Empty:
                if time.time() > end: raise err or TimeoutError()
                continue
            live -= 1
            if out is not None: self.used = self.used if quick else m; local_brain.SPENT.append(("Google gives marks" if light else "Google writes", round(time.time()-go_t, 2), None, 0, 0)); return out
            err = err or x; code = getattr(x, "code", 0)
            if code in (400, 401, 403): raise x
            if code in (500, 503) and again.count(m) < (2 if m == fast and not quick else 1) and m != "gemini-3.8-flash": again.append(m); tries.insert(0, (m, MODELS[m]["effort"][0])); wait.insert(0, 1.2); time.sleep(.25*again.count(m)); continue      # busy for a moment: ask again, but not often: Google counts a "busy" as one of the 500 free questions (it was up to 10 for one answer)
            day = re.search(r"per day.*?retry in (?:(\d+)h)?(?:(\d+)m)?", str(getattr(x, "msg", "")), re.S) if code == 429 else None
            self.busy[m] = time.time() + (60*(60*int(day[1] or 0) + int(day[2] or 0)) + 60 if day else 45)
            if day: self.empty[m] = self.busy[m]
        raise err or TimeoutError()

    def think(self, text, k, fumble, asking=False):
        talk = "\n".join(self.history[-10:]) or "(this is the start)"; wishes, go, room, direct = [], time.time(), 300 if self.more else 240, self.answers(text)
        say = f"CONVERSATION SO FAR\n{talk}\n\nFUMBLE: {'allowed' if fumble else 'not now'}\nASK BACK: {'yes' if asking else 'not now'}\nLENGTH: {'talk more' if self.more else 'short'}\n\nTHE PERSON JUST SAID\n{text}"
        one = sum(s > .8 for s in direct.values()) >= ENOUGH
        if len(self.clips) > room + 60 and not one:         # a big library: first decide what would be good to say, then look for it
            try: w = self.ask(WISH, say, k, WISHES, True, 4.5 if self.more else 3.5); wishes = (w["lines"] + (w["wrong"] if fumble else []))[:16]; self.asks = w.get("ask", [])[:4] if asking else []; self.meant = [x for x in w["lines"] if x.rstrip().endswith("?")]
            except Exception as e:                       # too slow or busy: search with the person's own words instead
                if getattr(e, "code", 0) in (400, 401, 403): raise
        ids = self.shortlist(text, wishes, room, direct, .7 if one else .25)
        if asking: more = self.questions([*self.asks, *(SAME if ABOUT_HIM.search(text) else []), *(GENTLE if self.sad else self.rng.sample(START, 5) if text == SILENCE else [])], 7)[:40]; ids = list(dict.fromkeys(more + ids))[:room]
        self.rng.shuffle(ids)
        rows = "\n".join(f"{n} [{self.what(i)}] {self.clips[i]['text']}" + (f" (by {self.clips[i]['show']})" if self.clips[i].get("group") in ("thinker", "history") else "") + (" (played recently)" if self.just(i) else "") for n, i in enumerate(ids, 1))
        ask = f"CLIPS\n{rows}\n\n{say}"
        if self.more and wishes and len(w["lines"]) > 7:         # the little speech he would like to give, and which clips come close to every sentence
            at = {i: n for n, i in enumerate(ids, 1)}; near = self.mean.near(w["lines"][7:12], 40) if self.mean else None
            ask += "\n\nMY SPEECH\n" + "\n".join(x + "  -> " + (" ".join([str(at[i]) for i, _ in N if i in at][:6]) or "nothing close") for x, N in zip(w["lines"][7:12], near or [[]]*5))
        try: out = self.ask(PERSONA, ask, k, SCHEMA, most=max(3.5, (9 if self.more or not wishes else 7.5)-time.time()+go) if self.setting()["effort"] == "minimal" else 99)      # at "minimal" he never thinks longer than about 7 seconds
        except Exception as e:                           # nobody is free to choose: say what he wanted to say, as close as possible
            if getattr(e, "code", 0) in (400, 401, 403): raise
            if not wishes: raise
            good = w["lines"]; self.used = "gemini-3.5-flash-lite"; return self.nearest([good[:3], good[3:7], good[7:9], good[9:]] if self.more else [good[:3], good[3:]], text, fumble), "happy", ""
        for p in out["play"]: p["id"] = ids[p["id"]-1] if 0 < p.get("id", 0) <= len(ids) and p.get("how") != "own" else 0
        return self.mix(out["play"], out.get("own"), out.get("or"), direct), out.get("mood", "happy"), out.get("meaning", "")

    def mix(self, play, own, other, direct):
        """A real old line when it fits very well, otherwise his own sentence. It fits very well when somebody described it as the answer to exactly this, or when it says nearly the same as his own sentence"""
        say = {"id": 0, "how": "build", "say": own or "", "or": other or ""}; play = [say if p.get("how") in ("own", "build") else p for p in play]
        if say in play or not own: return play
        near = dict(x for N in (self.mean.near([own, other or own], 80) if self.mean and self.mean.V is not None else []) for x in N); full = [p for p in play if p.get("how") == "full" and p["id"] in self.clips]
        if not full or any(direct.get(p["id"], 0) > FITS or near.get(p["id"], 0) >= WELL for p in full) or not (mine := self.own(own, other)): return play
        ask = [p for p in full if ASKS(self.clips[p["id"]]["text"])]; talk = [p for p in full if p not in ask]      # his own sentence takes the place of the line that only half fits; a question at the end stays
        if ASKS(mine["say"]): return [p for p in play if p not in ask] + [mine]
        return [mine if p is talk[0] else p for p in play] if talk else [mine] + play

    def what(self, i):
        a = self.about.get(i); return f"{a['does']}, {a['mood']}" if a else self.clips[i]["tag"]

    def nearest(self, want, text, fumble):
        """The real lines that come closest to what he wants to say. want: [[first choices], [second choices]]"""
        sad, play = self.sad, []; text_of = lambda i: self.clips[i]["text"]
        if sad and want == [[text]]: want = [KIND, ["I'm right here with you.", "You are not alone.", "Everything will be all right."]]      # a line that is alike would hurt
        flat = [w for W in want for w in W]; near = (self.mean.near(flat, 40) if self.mean else None) or [[(i, .75) for i in self.closest(w)[:12]] for w in flat]
        direct = [] if sad else [(i, s-.02) for i, s in self.answers(text, 12).items() if s > .8 and not (ASKED.search(text) and text_of(i).endswith("?"))]      # somebody described a line as the answer to exactly this (a question is not answered with a question)
        for n, W in enumerate(want):
            had = {self.same[p["id"]] for p in play if p["id"]}; asked = self.quiet == 0 or any(ASKS(p["say"] if p["how"] == "build" else text_of(p["id"])) for p in play)      # never two questions, and not a question after every question
            N = [(i, s) for i, s in (*(direct if n == 0 else []), *((i, s) for w in W for i, s in self.new(near[flat.index(w)], 12))) if self.same[i] not in had and not (asked and ASKS(text_of(i))) and not (sad and GRIM.search(text_of(i)))]
            N = sorted(N, key=lambda x: -x[1]) or (sorted(((i, .7) for w in W for i, _ in near[flat.index(w)]), key=lambda x: -self.ago(x[0]))[:1] if n == 0 else [])      # nothing new to say: what he said longest ago
            mine = self.own(*W) if not sad and (not N or N[0][1] < WELL) and not any(p["how"] == "build" for p in play) and not (asked and all(x.rstrip().endswith("?") for x in W)) else None      # no old line says it very well: he says it himself
            if mine: play.append(mine); continue
            if N and (n == 0 or N[0][1] > .7): play.append({"id": self.rng.choice([i for i, s in N if s > N[0][1]-.02]), "how": "full"})
        odd = [i for i in self.closest(text, 9) if i not in [p["id"] for p in play]][4:] if fumble else []          # a wrong station shares a word with what was said, or it is an advert
        odd = odd or [i for i in self.tags.get("ad", []) if not self.just(i)]
        if fumble and odd: play.insert(0, {"id": self.rng.choice(odd), "how": "drift"})
        return play

    def comeback(self, text, fumble, least=.78):
        """An answer without thinking: lines that somebody described as the answer to exactly this. Quick, and the wittiest he has offline"""
        if self.sad: return None
        L = [(i, s) for i, s in self.answers(text, 30).items() if self.about[i]["alone"] > 1 and not (ASKED.search(text) and ASKS(self.clips[i]["text"])) and not (self.quiet == 0 and ASKS(self.clips[i]["text"]))]
        if not L or L[0][1] < least: return None
        top = [(i, s) for i, s in L if s > max(least, L[0][1]-.06)]; one = max(zip(self.fit(text, [(self.clips[i]["text"], i, s) for i, s in top]), top), key=lambda x: x[0] + .3*self.rng.random())[1][0]; play = [{"id": one, "how": "full"}]      # of the closest lines the one his own judge likes best
        two = [i for i, s in L if s > max(least, L[0][1]-.06) and self.same[i] != self.same[one] and not (ASKS(self.clips[i]["text"]) and ASKS(self.clips[one]["text"])) and self.about[i]["does"] not in (self.about[one]["does"], "greeting")]      # a second one only when it does something else: an answer, then a tease
        if two and self.rng.random() < .6: play.append({"id": two[0], "how": "full"})
        odd = [i for i in self.closest(text, 9) if i not in [p["id"] for p in play]][4:] if fumble else []
        return [{"id": self.rng.choice(odd), "how": "drift"}, *play] if odd else play

    def compact(self, room=None):
        """The offline brain sees the whole talk, until there is no more room for it. Then the older two thirds go, all at once: as long as the start of the talk stays the same he does not read it again (he is slow, 180 pieces a second). What the person told about themselves stays (told). Reset empties everything"""
        size = lambda L: sum(map(local_brain.size, L)); H = self.history; room = room or local_brain.ROOM*(1 if self.setting()["model"] == OFFLINE else 6)      # Gemini reads quickly: he keeps six times as much
        if size(H) <= room: return
        n = next(n for n in range(2, len(H)+2, 2) if size(H[n:]) <= room/3); said = [h[8:] for h in H[:n] if h.startswith("Person: ")]
        self.told = list(dict.fromkeys(self.told + [t for t in said if TOLD.search(t) and "?" not in t and 2 < len(t.split()) < 16]))[-12:]; self.history = H[n:]; self.late = True

    def small(self, text, asking=False):
        """Everything the offline brain reads before he answers. What changes every time stands at the end"""
        if self.known is None: self.known = [] if self.guest else self.you.lines()[-12:]      # from other days. Fixed for the whole talk, so that he does not have to read everything again
        L = list(dict.fromkeys([*self.known, *self.told])); told = " The person told you earlier: " + " ".join(t.rstrip(".!") + "." for t in L) if L else ""; near = self.knows(text)[0]
        H = [{"role": "system", "content": SMALL.replace("%s No names", "No names") % (LONG[self.more]["write"] + " short sentences") + told}, *self.turns(text, len(self.history))]
        H[-1]["content"] += "\n\n(" + (f"It is {memory.clock()}. " if len(self.history) < 2 or TIME.search(text) else "") + (f"Remember, I told you earlier: {' '.join(x.rstrip('.!') + '.' for x in near)} " if near else "") + (f"Tell me {TALE}." if STORY.search(text) else LAST[bool(asking)]) + ")"; return H

    def turns(self, text, most):
        """The talk the way a small brain knows it best: turn by turn, without the wrong stations"""
        L = [h.split(": ", 1) for h in self.history[-most:] if most]; return [{"role": "user" if who == "Person" else "assistant", "content": re.sub(r"[^/]*\(slipped away\)(?: / )?", "", t).replace(" / ", " ").strip() or "..."} for who, t in L] + [{"role": "user", "content": text}]

    def said_as(self, flat):
        """{sentence: how he can say it: a real old line that means the same, or his own out of small pieces}"""
        return self.reach(flat)[0]

    def reach(self, flat):
        can, like = {}, {}; old = {w for h in self.history[-6:] if h.startswith("You") for w in plain(h) if len(w) > 4}
        for x, N in zip(flat, (self.mean.near(flat, 300) if self.mean and flat else None) or [[]]*len(flat)):
            for i, s in N: like[i] = max(s, like.get(i, 0))
            real = next(((s, i) for i, s in self.new(N, 12) if s >= WELL and ASKS(self.clips[i]["text"]) == ASKS(x) and twin(x, self.clips[i]["text"])), None); mine = self.own(x)
            if mine and (self.n - self.when.get(core(mine["say"]), -10**6) <= self.rest or len(old & {w for w in plain(mine["say"]) if len(w) > 4}) > 1): mine = None      # he said this a moment ago
            if real and (not mine or real[0] > .95-.05*len(mine["parts"])): can[x] = {"id": real[1], "how": "full"}
            elif mine: can[x] = {**mine, "say": mine["say"][:-1] + "?" if x.endswith("?") else mine["say"]}
            elif self.made: self.wish(x)
        return can, like

    def sayable(self, drafts, most, had=()):
        """Which of these answers can Static really say? -> {the words he says: what he plays}. A sentence is a real old line that says the same, or his own out of small pieces"""
        S = {a: [x.strip() for x in re.findall(r"[^.!?]+[.!?]*", a.replace("’", "'").replace("—", ", ")) if plain(x) and not LOOSE.search(x) and not knows.OTHER.search(x)][:most] for a in dict.fromkeys(drafts)}; flat = list(dict.fromkeys(x for L in S.values() for x in L)); out = {}; can, like = self.reach(flat)
        whole = any(L and L[0] in can for L in S.values())      # an answer that keeps its first sentence is better than the end of a joke without its start
        for L in S.values():
            while not whole and L and L[0] not in can and len(L) > 1 and not L[1].endswith("?"): L = L[1:]      # the start is missing: the rest can often stand alone, but not a question
            play = []
            begun = {opening(self.words_of(p)) for p in had}
            for x in L:                                  # up to the first gap: what comes after it would hang in the air. had: what he says before it
                if x not in can or self.mades([*had, *play, can[x]]) > max(self.made, self.mades([*had, *play])): break
                if (o := opening(self.words_of(can[x]))) in begun: continue
                begun.add(o); play.append(can[x])
            if play: out.setdefault(" ".join(self.words_of(p) for p in play), play)
        return out, like

    def words_of(self, p): return p["say"] if p["how"] == "build" else (self.clips.get(p["id"]) or self.extra[p["id"]])["text"]

    def think_new(self, text, fumble, asking=False):
        """The offline brain on this laptop: he writes several short answers, the ones his clips can say stay, old lines that fit come next to them, and he picks the best"""
        how = LONG[self.more]; most = how["most"][1]; asking = asking and text != SILENCE and not STORY.search(text); self.used = OFFLINE
        self.compact(local_brain.ROOM)                   # the talk was perhaps with Gemini until now, and is longer than he can read
        H = self.small(text, asking); A = local_brain.write(H, how["room"]); C, like = self.sayable(A, most); self.meant = [x.strip() for a in A for x in re.findall(r"[^.!?]+\?", a)]
        about = "Tell me a story." if STORY.search(text) else text      # "that was a very short story": not a line about short things
        close = self.answers(about, 30)
        for i, s in list(close.items())[:12]:            # and real old lines that somebody described as the answer to exactly this: the wittiest he has
            if s > FITS and (s > SURE or like.get(i, 0) > NEAR) and self.about[i]["alone"] > 1 and not (ASKED.search(text) and ASKS(self.clips[i]["text"])): C.setdefault(self.clips[i]["text"], [{"id": i, "how": "full"}])
        for a, b in self.couples(about): C.setdefault(self.clips[a]["text"] + " " + self.clips[b]["text"], [{"id": a, "how": "full"}, {"id": b, "how": "full"}])
        C = {t: p for t, p in C.items() if plain(t) != plain(text) and not knows.OTHER.search(t)}      # not your own words back, and never "My name is John."
        if not asking: C = {t: p for t, p in C.items() if not (ASKS(self.words_of(p[-1])) or "?" in t and STORY.search(text))} or C
        if not C:                                        # nothing can be said exactly: old lines that come close to one of his answers, and he takes the one that makes sense
            for N in (self.mean.near([re.match(r"[^.!?]+[.!?]*", a)[0] for a in dict.fromkeys(A) if re.match(r"[^.!?]*\w", a)], 40) if self.mean else None) or []: C.update({self.clips[i]["text"]: [{"id": i, "how": "full"}] for i, s in self.new(N, 3) if s > .76})
        C.update(self.whole_made(text, A, C))
        if not C: return self.nearest([[x] for x in re.findall(r"[^.!?]+[.!?]*", A[0])[:most]] or [[text]], text, fumble), "happy", A[0]
        while C:
            L = list(C); say = local_brain.choose(H, L, self.trust(text, L, C, close, asking)) if len(L) > 1 else L[0]
            if not ONLY(C[say]): break
            if self.voice.sentence(say): self.alone = self.n; break
            del C[say]                                   # the ears do not understand it, or they sleep: the next best answer
        if not C: return self.nearest([[x] for x in re.findall(r"[^.!?]+[.!?]*", A[0])[:most]] or [[text]], text, fumble), "happy", A[0]
        play = list(C[say]); play = self.further(H, play, asking, TALL[self.more][0] if STORY.search(text) else how["until"], STORY.search(text)); odd = [i for i in self.closest(text, 9) if i not in [p["id"] for p in play]][4:] if fumble else []      # the wrong station shares a word with what was said
        return [{"id": self.rng.choice(odd), "how": "drift"}, *play] if odd else play, "silly" if odd else "happy", " / ".join(A)

    def whole_made(self, text, A, C):
        """A whole sentence in the stand-in voice, one more answer to choose from. Only when his own judge finds nothing in the library that comes close, and not soon after the last one. The further away the library is, the more it counts (`lift`)"""
        best = max(self.fit(text, [(t, None, 0) for t in C]), default=0); self.lift = 8*max(0, FAR - best)
        if not self.made or C and (self.n - self.alone < APART or best >= FAR): return {}
        said = {" ".join(plain(self.words_of(p[0]))) for p in C.values()}; X = [x for a in dict.fromkeys(A) if (x := re.match(r"[^.!?]*[.!?]*", a)[0].strip()) and plain(x) != plain(text) and " ".join(plain(x)) not in said and not LOOSE.search(x) and not x.endswith("?") and not knows.OTHER.search(x) and self.voice.could(x)]
        G = sorted(zip(self.fit(text, [(x, None, 0) for x in X]), X), key=lambda m: -m[0]); return {x: [{"id": 0, "how": "build", "say": x, "parts": [self.voice.could(x)]}] for g, x in (G[:1] if C else G[:3]) if not C or g > best}

    def trust(self, text, L, C, close, asking=False):
        """What speaks for each answer besides the small brain itself. Real old lines are wittier than his own glued ones, and there his own judge knows more than the small brain (measured: .28 against .03); about glued sentences the small brain knows more (.28 against .14). "Talks more": sentences that were thought of together belong together"""
        old = [C[t][0]["id"] if len(C[t]) == 1 and C[t][0]["how"] == "full" else None for t in L]; real = [all(p["how"] == "full" for p in C[t]) for t in L]
        return [2*r + (8 if r else 3)*g + 3*(min(max(len(C[t]), 1 + ONLY(C[t])), LONG[self.more]["until"]) - 1) + (asking and ASKS(t)) - self.mades(C[t]) + ONLY(C[t])*self.lift for t, r, g in zip(L, real, self.fit(text, [(t, i, close.get(i, 0)) for t, i in zip(L, old)]))]

    def further(self, H, play, asking, until, tale=False):
        """A small brain seldom gets three good sentences right at once, so he says what he has and then thinks about the next one (fewer drafts: it has to be quick), until there are enough"""
        known = {"that", "this", "what", "have", "just", "with", "it's", "that's", *plain(H[-1]["content"])}; big = lambda t: {stem(w) for w in plain(t) if len(w) > 3 and w not in known}; end, stuck = [], 0
        if until > 2 and 1 < len(play) < until and ASKS(self.words_of(play[-1])): *play, last = play; end = [last]      # his question stays the last thing he says
        while len(play) + len(end) < until and not (len(play) + len(end) > 2 and sum(len(plain(self.words_of(p))) for p in [*play, *end]) >= (TALL[self.more][1] if tale else ENOUGH_SAID)):
            said = " ".join(self.words_of(p) for p in play); ask = asking and not end and "?" not in said and len(play) == until-1
            G = [*H, {"role": "assistant", "content": said}, {"role": "user", "content": f"(Go on talking. {'Ask me a short friendly question about it' if ask else 'Go on with your story: ' + ('what happened next, what went wrong' if until - len(play) > 2 else 'how did it end? A surprise') + '. Two or three short sentences' if tale else 'One more short sentence that follows from what you just said, a thought or a joke about it'}, 3 to 8 words.)"}]
            fresh = lambda t: " ".join(plain(t)) not in " ".join(plain(said)) and not (ASKS(t) and (end or "?" in said or not ask and until > 2)) and not (NICE.search(t) and NICE.search(said)) and (until < 3 or len(big(t) & big(said)) <= len(big(t))/2)      # nothing he just said in other words
            try:
                A = local_brain.write(G, 40 if tale else 18, 5); C = {t: p for t, p in self.sayable(A, min(3, until-len(play)) if tale else 1, [*play, *end])[0].items() if fresh(t)}
                if not C and until > 2 and self.mean: C = {t: [{"id": i, "how": "full"}] for N in self.mean.near([a for a in dict.fromkeys(A) if plain(a)], 40) or [] for i, w in self.new(N, 2) if w > .76 and fresh(t := self.clips[i]["text"]) and i not in self.calls}      # no words for it: old lines that come close
                if not C:
                    if stuck or until < 3: break
                    stuck = 1; continue                  # once more: the next drafts are different ones
                L = list(C); play = [*play, *C[local_brain.choose(G, L) if len(L) > 1 else L[0]]]
            except Exception: break
        return [*play, *end]

    def think_gemini(self, text, fumble, asking, k):
        """Gemini: it sees the whole talk, what the person told earlier and the old lines that fit, and writes replies. What Static has no clips for falls out. Then Gemini gives every reply a mark, and the best one wins"""
        how = LONG[self.more]; most = how["most"][0]; tale = STORY.search(text); asking = asking and text != SILENCE and not tale; go = time.time(); self.used = self.setting()["model"]
        self.cost = 1; near, you = self.knows(text); near_by = [(i, s) for i, s in self.answers(text, 40).items() if s > .78 and self.about[i]["alone"] > 1 and plain(self.clips[i]["text"]) != plain(text) and not (ASKED.search(text) and ASKS(self.clips[i]["text"]))][:40]
        good = self.fit(text, [(self.clips[i]["text"], i, s) for i, s in near_by]); direct = [i for _, (i, s) in sorted(zip(good, near_by), key=lambda x: (-x[0], -x[1][1]))][:24]      # the search finds 40, his own judge puts the best answers first
        two = self.couples(text)
        L = [([i], self.clips[i]["text"]) for i in direct] + [([a, b], self.clips[a]["text"] + " " + self.clips[b]["text"]) for a, b in two]; self.rng.shuffle(L)      # shuffled: a brain likes what stands first
        talk = "\n".join(("Person: " if m["role"] == "user" else "You: ") + m["content"] for m in self.turns(text, 80))
        note = "".join([f"\nTHE PERSON TOLD YOU ON OTHER DAYS\n{' '.join(you)}\n" if you else "", f"\nTHE PERSON SAID EARLIER IN THIS TALK\n{' '.join(x.rstrip('.!') + '.' for x in near)}\n" if near else "", f"\nIT IS {memory.clock()}{f', and the person comes back after {self.away:.0f} days' if self.away else ''}\n"])
        long = f"{how['say']} sentences that belong together, like one person speaking: {TALE if tale else how['tell']}" + (", and at the end a short question back about it" if asking else "")
        ask = ONE % (talk, note, "\n".join(f"#{n} {t}" for n, (_, t) in enumerate(L, 1)) or "(none)", 6, long) + ("\nWrite every reply as a list of its sentences." if self.more else "")
        out = self.ask(SMALL % (how["say"] + " short sentences", LAST[bool(asking)]), ask, k, MANY if self.more else ONES, most=7.5 if self.setting()["effort"] == "minimal" else 99)
        R = []                                           # every reply in parts: old lines (ids) and own sentences
        for r in out["replies"][:12]:
            U = []; r = " ".join(r) if isinstance(r, list) else r
            for x in re.findall(r"#\d+|[^#.!?]+[.!?]*", str(r).replace("’", "'").replace("—", ", ")):
                if x[0] == "#": U += [{"id": i, "how": "full"} for i in (L[int(x[1:])-1][0] if 0 < int(x[1:]) <= len(L) else [])]
                elif plain(x) and not LOOSE.search(x): U.append(x.strip())
            if U: R.append(U[:most+1])
        self.meant = [x for U in R for x in U if isinstance(x, str) and x.endswith("?")]; C = self.whole(R, text, most)
        for i in direct[:8]: C.setdefault(self.clips[i]["text"], ([{"id": i, "how": "full"}], 0))      # and the old lines that fit best, alone: often the funniest of all
        if self.more: enough = next((n for n in (5, 4, 3, 2) if sum(len(p) >= n for p, _ in C.values()) > 2), 1); C = {t: v for t, v in C.items() if len(v[0]) >= enough}      # the judge chooses between the long ones
        if not C: return self.nearest([[x] for x in R[0] if isinstance(x, str)][:most] or [[text]] if R else [[text]], text, fumble), "happy", out.get("means", "")
        T = list(C); marks = []
        if len(T) > 1:
            self.rng.shuffle(T); kind = f"The radio is in the mood to talk: a reply of {how['say']} sentences that belong together gets 2 more than a short one." + (" The person wants a story: a reply that really tells one gets 3 more, one that only talks about it gets 0." if tale else "")
            try: self.cost += 1; marks = self.ask(JUDGES, JUDGE % (talk, note, "\n".join(f"{n}. {t}" for n, t in enumerate(T, 1)), kind), k, MARKS, most=max(2.5, 7.5-time.time()+go) if self.setting()["effort"] == "minimal" else 99, soon=1.3, light=True)["marks"]      # giving marks never needs the bigger effort: that made every answer wait twice: 7 to 12 seconds
            except Exception as e:                       # nobody is free to judge: the first reply that is complete
                if getattr(e, "code", 0) in (400, 401, 403): raise
        if len(marks) == len(T): say = max(zip(T, marks), key=lambda x: x[1] - C[x[0]][1] - .5*self.mades(C[x[0]][0]) + (.6*min(6, len(C[x[0]][0])) if tale and self.more else 0) + (.5 if asking and x[0].endswith("?") else 0))[0]
        else: say = next(iter(sorted(C, key=lambda t: C[t][1])))
        return C[say][0], "happy", out.get("means", "")

    def whole(self, R, text, most):
        """The replies that he can really say -> {words: (what he plays, how much is missing)}. A reply stops at the first gap: what comes after it would hang in the air"""
        can = self.said_as(list(dict.fromkeys(x for U in R for x in U if isinstance(x, str)))); C = {}
        for U in R:
            play = []; keep = lambda: play and C.setdefault(" ".join(self.words_of(p) for p in play[:most+1]), (play[:most+1], 1 - len(play)/len(U)))
            for x in U:
                p = can.get(x) if isinstance(x, str) else x
                if p is None or plain(self.words_of(p)) == plain(text) or self.mades([*play, p]) > max(self.made, self.mades(play)):
                    if not self.more or not play: break
                    keep(); continue                     # a long reply also goes on after a gap: the judge sees both, and says if it still hangs together
                if self.words_of(p) not in [self.words_of(q) for q in play]: play = [*play, p]
            keep()
        return C

    def pick(self, kinds, used):
        c = [i for t in kinds.split("|") for i in self.tags.get(t, []) if i not in used and not (self.sad and GRIM.search(self.clips[i]["text"]))]
        fresh = [i for i in c if not self.just(i)]
        return self.rng.choice(fresh or c) if c else None

    def simple(self, text, fumble):
        play, used = [], set()
        def add(i, how="full"):
            if i is not None: play.append({"id": i, "how": how}); used.add(i)
        plan = self.kinds(text); goal = self.pick(plan[0], used)
        if goal is None:
            goal = self.pick("|".join(self.tags), used)
        if fumble and goal is not None:
            w = self.words(self.clips[goal]["text"]) | self.words(text)
            near = [i for i, c in self.clips.items() if i != goal and c["tag"] not in plan[0].split("|") and w & self.words(c["text"]) and c["dur"] > 1.2 and not self.just(i)]
            add(self.rng.choice(near) if near and self.rng.random() < .6 else self.pick("ad", used | {goal}), "drift")
            if play and self.rng.random() < .75: add(self.pick("fumble|wait", used | {goal}))
        add(goal)
        if len(plan) > 1 and self.rng.random() < .55: add(self.pick(plan[1], used))
        elif fumble and self.rng.random() < .5: add(self.pick("proud", used))
        return play, "silly" if fumble else "happy", ""

    def fresh(self):
        """A new start: he forgets the whole talk"""
        self.busy, self.used, self.eager, self.late = {}, DEFAULT, 1, False; self.__dict__.update(blank())      # late: the offline brain has to read the shorter talk again

    def setting(self): return {"model": "gemini-3.5-flash-lite", "effort": "minimal"} if self.guest and not self.trusted else settings()      # guests never use up the owner's few questions for the bigger models

    @contextlib.contextmanager
    def talk_of(self, talk, trusted=False):
        """For a guest of the family link: his own talk goes in, and comes out again. talk: a dict that belongs to him, empty at the start. trusted: with the brain that the owner chose, also the offline one (family.py, "all")"""
        self.trusted = trusted
        mine = {x: getattr(self, x) for x in blank()}; self.__dict__.update({**blank(), **talk, "guest": True})
        try: yield
        finally: talk.update({x: getattr(self, x) for x in blank()}); self.__dict__.update(mine); self.trusted = False

    def reply(self, text, silent=False, more=False, heard=False):
        """silent: the person said nothing for a while, so he starts by himself. more: he likes to talk (never when somebody is sad: then he listens). heard: the words came from the microphone"""
        text = SILENCE if silent else re.sub(r"\s+", " ", text).strip()[:400]; text = self.you.right(text) if heard and not self.guest else text; k = key(); self.sad = CARE and (self.sad if silent else bool(SAD.search(text))); self.more = more and not self.sad; self.made = LONG[self.more]["made"] if self.voice and settings().get("voice") and self.voice.there() else 0; fumble = self.may_fumble(text); asking = self.may_ask(text); self.asks, self.meant = [], []; t = time.time(); brain, note = "simple", ""
        play = mood = meaning = None; self.spoke = t
        if not silent and (o := records.order(text, self.history[-1] if self.history else "")): return self.obey(text, *o, t)
        if not silent and not self.sad and self.records and self.records.wants(text, self.history[-1] if self.history else ""): return self.music(text, t)
        if not silent and not self.sad and self.jokes and self.jokes.wants(text, self.history[-1] if self.history else "") and (L := self.jokes.pick({**self.clips, **self.funny}, lambda i: self.ago(i) + self.rng.random())): return self.joke(text, L, t)
        if not silent and not self.guest and (W := knows.wants(text)) and (play := self.tell(W)): return self.at_once(text, play, "you", t)
        if not silent and knows.yours(text, self.history[-2] if len(self.history) > 1 else "") and (play := self.my_name(text, asking, heard)): return self.at_once(text, play, "name", t)
        if not silent and knows.CLOCK.search(text.strip().replace("’", "'")) and (play := self.what_time()): return self.at_once(text, play, "clock", t)
        if not silent and countdown.forward(text) and (play := next(iter(countdown.ways(self, True)), None)): return self.at_once(text, play, "countdown", t)
        if not silent and countdown.wants(text) and (play := self.count_down()): return self.at_once(text, play, "countdown", t)
        away = 0 if self.guest or not self.seen else (t-self.seen)/86400
        if not self.guest: self.seen = t
        self.away = away if not self.history and away >= 3 else self.away if self.history else 0
        if not silent and not self.guest and memory.FORGET.match(text): return self.forget_me(text, t)
        if not silent and (L := hello.lines(text, not self.history, away, name := "" if self.guest else self.you.name(), self.more)) and (L := hello.pick(L, self.clips, lambda i: self.ago(i) + self.rng.random(), name)): return self.hello(text, L, t)
        offline = self.setting()["model"] == OFFLINE
        if k and not offline:
            try:
                play, mood, meaning = self.think_gemini(text, fumble, asking, k) if NEW else self.think(text, k, fumble, asking); play = self.tidy(play, fumble, LONG[self.more]["most"][0]) if NEW else self.go_on(self.tidy(play, fumble)); brain = MODELS[self.used]["name"]
                if self.used != self.setting()["model"]: w = self.setting()["model"]; gone = self.empty.get(w, 0) > time.time(); note = f"{MODELS[w]['name']}'s free questions for today are used up. {brain} answers until {time.strftime('%H:%M', time.localtime(self.empty[w]))}." if gone else f"{MODELS[w]['name']} is busy, so {brain} answered."
            except urllib.error.HTTPError as e:
                note = {400: "Google did not accept the key.", 401: "Google did not accept the key.", 403: "Google did not accept the key.", 429: "The free limit is used up for now."}.get(e.code, f"Google had a problem ({e.code}).")
            except Exception as e:
                note = f"Could not reach Gemini ({type(e).__name__})."
        if not play and (not self.guest or self.trusted) and local_brain.there():             # (a guest normally never wakes the offline brain: it takes 2 GB of the owner's laptop) no internet, no key or no free questions left: the laptop thinks for itself
            try:
                if not offline and not local_brain.start(max(.1, 6.5-time.time()+t)):         # it is still waking up, that is for the next question: say the closest line now
                    play = self.tidy(self.nearest([[text]], text, fumble), fumble); brain = "simple"; raise InterruptedError
                play, mood, meaning = self.think_new(text, fumble and self.rng.random() < .3, asking); play = self.go_on(self.tidy(play, fumble, 4 if self.more else 2)); brain = f"Offline, {SMALLS[settings().get('small', 'qwen')]}"
            except InterruptedError: pass
            except Exception as e:
                note = note or f"The offline brain had a problem ({type(e).__name__})."
        if not play:
            play, mood, meaning = (self.nearest([[text]], text, False), "sad", "") if self.sad else (quick, "happy", "") if (quick := self.comeback(text, fumble)) else self.simple(text, fumble); play = self.tidy(play, fumble); brain = "simple"
        play = self.no_stray(play, text)
        if asking and (silent or brain == "simple" or not NEW): play = self.ask_back(play, text)      # an answer that was thought out is complete: a question from the list behind it was often from nowhere ("For three weeks" - "Are you going to shave?")
        self.calm = 0 if any(p["how"] == "drift" for p in play) else self.calm + 1
        said = lambda p: p["say"] if p["how"] == "build" else self.clips[p["id"]]["text"]
        if play and said(play[-1]).rstrip().endswith("?"): self.quiet = 0; self.asked = (self.asked + [" ".join(plain(said(play[-1])))])[-40:]
        else: self.quiet += 1
        self.remember(play)
        self.spoke = time.time(); self.learn("(says nothing)" if silent else text, " / ".join(said(p) + (" (slipped away)" if p["how"] == "drift" else "") for p in play))
        if not silent and not self.guest: self.you.learn(text, not brain.startswith("Offline"), heard)
        return {"play": [self.full(p) for p in play],
                "mood": mood, "meaning": meaning, "brain": brain, "note": note, "took": round(time.time() - t, 2)}

    def full(self, p):
        """What the page gets of one thing he plays"""
        if p["how"] != "build": return {**card(self.clips.get(p["id"]) or self.extra[p["id"]]), "how": p["how"]}
        parts = [x for c in p["parts"] if (x := self.voice.card(c) if c.get("made") else card(c))]
        return {"id": 0, "how": "build", "text": p["say"], "show": "Glued together", "episode": ", ".join(dict.fromkeys(c["show"] for c in p["parts"] if c["show"])), "parts": parts, **({"beat": p["beat"]} if "beat" in p else {})}

    def obey(self, text, do, L, t):
        """A simple order ("louder", "stop the music"): the page does it, he answers with one real line. No brain, no waiting"""
        i = next(iter(sorted((i for i, c in self.clips.items() if c["text"] in L), key=lambda i: (-self.ago(i), self.rng.random()))), None); play = [{**card(self.clips[i]), "how": "full"}] if i else []
        self.quiet += 1; self.remember([{"id": i, "how": "full"}] if i else []); self.learn(text, " / ".join(p["text"] for p in play))
        return {"play": play, "do": do, "mood": "happy", "meaning": "order", "brain": "order", "note": "", "took": round(time.time() - t, 2)}

    def music(self, text, t):
        """He puts an old record on: a real line that announces it, the record, and a line for when it is over. Without any question to Google"""
        say = lambda L: next(iter(sorted((i for i, c in self.clips.items() if c["text"] in L), key=lambda i: (-self.ago(i), self.rng.random()))), None)
        m = self.records.pick(text, lambda i: self.n - self.when.get(i, -10**6 - self.rng.random()*1000)); self.when[m["id"]] = self.n; self.said.append(m["id"]); one, two = say(records.BEFORE), say(records.AFTER)
        clip = lambda i: {**card(self.clips[i]), "how": "full"}; play = [clip(one)] if one else []
        self.calm += 1; self.quiet += 1; self.remember([{"id": i, "how": "full"} for i in (one, two) if i])
        self.learn(text, " / ".join([p["text"] for p in play] + [f"(the record {m['title']} by {m['who']}, {m['year']})"]))
        return {"play": play, "music": {**m, "after": clip(two) if two else None}, "mood": "happy", "meaning": "music", "brain": "record", "note": "", "took": round(time.time() - t, 2)}

    def hello(self, text, L, t):
        """Only a greeting (hello.py): a real one that fits the time of the day, at once. Without any question to Google"""
        play = [{**card(self.clips[i]), "how": "full"} for i in L]; self.quiet = 0 if play[-1]["text"].endswith("?") else self.quiet + 1; self.calm += 1
        self.remember([{"id": i, "how": "full"} for i in L]); self.learn(text, " / ".join(p["text"] for p in play))
        return {"play": play, "mood": "happy", "meaning": "hello", "brain": "hello", "note": "", "took": round(time.time() - t, 2)}

    def forget_me(self, text, t):
        """"Forget me": what lasts about you is gone, and this talk too"""
        self.you.forget(); self.fresh(); r = self.obey(text, None, FORGOT, t); self.history, self.past = [], []; return r

    def at_once(self, text, play, what, t):
        """An answer without any brain and without any question to Google"""
        self.quiet += 1; self.calm += 1; self.remember(play); self.learn(text, " / ".join(self.words_of(p) for p in play))
        return {"play": [self.full(p) for p in play], "mood": "happy", "meaning": what, "brain": what, "note": "", "took": round(time.time() - t, 2)}

    def tell(self, W):
        """What Static knows about you (knows.py): "Your name is" + the name, in as few pieces as possible. None when a word is missing"""
        L = self.you.lines(); by = {x["place"]: x["text"] for x in self.you.L}; play = []; shuffled = lambda *x: self.rng.sample(x, len(x))
        for w in W:
            ways = []
            if w == "name" and (n := self.you.name()): ways = [a+n for a in shuffled("Your name is ", "You're ", "You are ")]
            if w == "job" and (j := knows.job([by["job"]] if "job" in by else [x for x in L if re.search(r"(?i)\bdj\b", x)])): what, a = j; a = "" if not a else "an " if what[0].lower() in "aeiou" else "a "; ways = [f"{y}{a}{what}" for y in (shuffled("You're ", "You are ") if a else ["You work "])] + (["You're a disc jockey"] if what == "DJ" else []); self.rng.shuffle(ways)
            if w == "age" and (y := knows.age(L)): ways = [f"{a}{y} years old" for a in shuffled("You're ", "You are ")]
            ways = [(x+".", P) for x in ways if (P := self.build(x, False))]
            if not ways: return None
            say, P = min(ways, key=lambda x: (self.n - self.when.get(core(x[0]), -10**6) <= self.rest, len(x[1]))); play.append({"id": 0, "how": "build", "say": say, "parts": P})      # not the same words as a moment ago
        return play

    def my_name(self, text, asking, heard):
        """"What is your name?": "My name is" + "Static". No old show has that word, so without the stand-in voice the brain answers"""
        ways = [(x, P) for x in self.rng.sample(["My name is Static.", "I'm Static."], 2) if (P := self.build(x, False))]
        if not ways: return None
        if not self.guest: self.you.learn(text, self.setting()["model"] != OFFLINE, heard)
        say, P = min(ways, key=lambda x: self.n - self.when.get(core(x[0]), -10**6) <= self.rest); play = [{"id": 0, "how": "build", "say": say, "parts": P}]
        new = re.search(r"(?i)\bmy name(?:'s| is)|\bi'?m called\b|\bme llamo\b", text) and not knows.TOLD.search(text); L = knows.MEET if new else knows.ASK if asking and not self.guest and not self.you.name() else ()
        if L := [i for i, c in self.clips.items() if c["text"] in L and not self.just(i)]: play.append({"id": min(L, key=lambda i: (-self.ago(i), self.rng.random())), "how": "full"})
        return play

    def what_time(self):
        """The real time, now: old numbers one after the other, and as few pieces as possible"""
        d = time.localtime(); ways = [(x, P) for x in knows.clock(d.tm_hour, d.tm_min) if (P := self.build(x, False))]
        if not ways: return None
        say, P = min(ways, key=lambda x: (any(p.get("made") for p in x[1]), len(x[1]))); return [{"id": 0, "how": "build", "say": say, "parts": P}]

    def room(self):
        """How full the offline brain's memory of this talk is -> {"full": percent, "left": how many questions still fit}, for the small sign on the paper. None with Gemini"""
        if self.setting()["model"] != OFFLINE: return None
        used, turns = sum(map(local_brain.size, self.history)), len(self.history)//2; one = used/turns if turns > 2 else 44 if self.more else 32      # measured in real talks: 44 with "Talks more"
        return {"full": min(100, round(100*used/local_brain.ROOM)), "left": max(0, int((local_brain.ROOM-used)/one))}

    def count_down(self):
        """Ten to one: once in old words of his own, once the real thing from 1966 (countdown.py)"""
        L = countdown.ways(self); return min(L, key=lambda p: self.when.get(core(self.words_of(p[-1])) if p[-1]["how"] == "build" else self.same.get(p[-1]["id"]), -1)) if L else None

    def joke(self, text, L, t):
        """Somebody wants a joke: a real one, at once, and nothing around it. Without any question to Google"""
        play = [{**card(self.funny.get(i) or self.clips[i]), "how": "full"} for i in L]
        self.calm += 1; self.quiet += 1; self.remember([{"id": i, "how": "full"} for i in L]); self.learn(text, " / ".join(p["text"] for p in play) + " " + jokes.TOLD)
        return {"play": play, "mood": "happy", "meaning": "joke", "brain": "joke", "note": "", "took": round(time.time() - t, 2)}

    def next_record(self, text, had):
        """Nobody said anything: he puts the next record on, first what fits the wish ("some jazz"), and none twice. Before every second one he says a word -> {"clip", "music"}, or both None when he played them all"""
        m = self.records.pick(text, lambda i: self.n - self.when.get(i, -10**6 - self.rng.random()*1000), had)
        if not m: return {"clip": None, "music": None}
        self.when[m["id"]] = self.n; self.said.append(m["id"]); say = [i for i, c in self.clips.items() if c["text"] in records.BEFORE and not self.just(i)] if len(had) % 2 == 0 else []; i = self.rng.choice(say) if say else None
        if i: self.remember([{"id": i, "how": "full"}])
        if self.history and "(the record" in self.history[-1]: self.history[-1] = f"You played: (the record {m['title']} by {m['who']}, {m['year']})"      # the talk before the music is not forgotten after ten records
        return {"clip": i and {**card(self.clips[i]), "how": "full"}, "music": m}

    def tidy(self, play, fumble, own=1):
        """The rules that must always hold, whatever the brain said."""
        out, seen, drifts = [], set(), 0
        for p in play or []:
            i = p.get("id")
            if p.get("how") == "build":
                if sum(o["how"] == "build" for o in out) >= own: continue
                mine = p if p.get("parts") else self.own(p.get("say"), p.get("or")); mine = mine if self.mades([*out, mine or {}]) <= max(self.made, self.mades(out)) else None      # his own sentence, or the second way to say it
                if mine: out.append(mine); continue
                near = self.new(self.mean.near([p.get("say") or ""], 12)[0], 1) if self.mean and self.mean.V is not None and p.get("say") else []      # a word is missing: the real line that comes closest
                if not near or near[0][1] < .7: continue
                p = {"id": near[0][0], "how": "full"}; i = p["id"]
            words = self.same.get(i, "")      # never the same words twice in one answer, also not from two shows
            if i not in self.clips or words in seen or self.sad and GRIM.search(self.clips[i]["text"]): continue
            how = "drift" if p.get("how") == "drift" and fumble and drifts < 2 else "full"
            if p.get("how") == "drift" and how == "full": continue      # a wrong clip is only funny when it slips away
            drifts += how == "drift"; seen.add(words); out.append({"id": i, "how": how})
        q = [o for o in out if o["how"] != "drift" and ASKS(o["say"] if o["how"] == "build" else self.clips[o["id"]]["text"])]; out = [o for o in out if not any(o is x for x in q[:-1])]      # never two questions in one answer: the last one stays
        out = out[:8 if self.more else 5]
        while out and out[-1]["how"] == "drift": out.pop()
        return out
