"""Where a line comes from: the show, the episode with its year, and two places to look

about(show, episode) -> {"show", "title", "year", "wiki", "hear"}. The page puts it on a small paper tag. The file names of the recordings
hold the date and the title in twenty different ways; `tidy` makes something readable out of them, or leaves the title away.
library/where.json (tools/where.py) knows the recording at the Internet Archive. It is not there for your own recordings: no link then.
"""
import json, os, re, urllib.parse

ROOT = os.path.dirname(os.path.abspath(__file__)); FILE = os.path.join(ROOT, "library/where.json")

# show in the library -> its page in Wikipedia. "" = there is none
WIKI = {"Burns and Allen": "The George Burns and Gracie Allen Show", "Screen Guild Theater": "The Screen Guild Theater", "Lux Radio Theater": "Lux Radio Theatre", "My Favorite Husband, Lucille Ball": "My Favorite Husband",
        "Jack Benny": "The Jack Benny Program", "Claudia": "Rose Franken", "Abbott and Costello": "The Abbott and Costello Show (radio program)", "Ozzie and Harriet": "The Adventures of Ozzie and Harriet",
        "Campbell Playhouse, Orson Welles": "The Campbell Playhouse (radio series)", "Fred Allen": "The Fred Allen Show", "Baby Snooks": "The Baby Snooks Show", "Stan Freberg": "The Stan Freberg Show", "Suspense": "Suspense (radio drama)",
        "You Bet Your Life, Groucho Marx": "You Bet Your Life", "An Evening With Groucho": "An Evening with Groucho", "Theater Five": "Theatre-Five", "Red Skelton": "The Red Skelton Show", "Academy Award Theater": "Academy Award (radio series)",
        "Edgar Bergen and Charlie McCarthy": "Edgar Bergen", "Dennis Day": "A Day in the Life of Dennis Day", "Phil Harris and Alice Faye": "The Phil Harris-Alice Faye Show", "Dragnet": "Dragnet (radio series)", "Old Gold Comedy Theater": "Harold Lloyd",
        "Old radio commercials": "Radio advertisement", "The Big Show": "The Big Show (NBC Radio)", "Richard Diamond": "Richard Diamond, Private Detective", "Damon Runyon Theater": "Damon Runyon", "Philip Marlowe": "The Adventures of Philip Marlowe",
        "Bob Hope": "The Pepsodent Show", "Dimension X": "Dimension X (radio program)", "Hear It Now, Edward R. Murrow": "Hear It Now", "I Can Hear It Now": "Edward R. Murrow", "Krishnamurti": "Jiddu Krishnamurti", "Hallmark Playhouse, Will Rogers": "Hallmark Playhouse",
        "Art Linkletter's House Party": "House Party (radio and TV show)", "NASA, the Gemini astronauts": "Project Gemini", "Tony Wons' Scrapbook": "", "American History": "", "Scattergood Baines": "Clarence Budington Kelland",
        "The War of the Worlds, Orson Welles": "The War of the Worlds (1938 radio drama)", "Three Sheets to the Wind, John Wayne": "Three Sheets to the Wind", "The Fabulous Dr. Tweedy, Frank Morgan": "The Fabulous Dr. Tweedy", "Box 13, Alan Ladd": "Box 13", "The Cisco Kid": "The Cisco Kid", "Alan Freed": "Alan Freed",
        **{x: x for x in ("Father Knows Best", "The Life of Riley", "Fibber McGee and Molly", "The Great Gildersleeve", "My Friend Irma", "The Aldrich Family", "X Minus One", "Easy Aces", "Screen Directors Playhouse", "Duffy's Tavern", "Ma Perkins", "Bob and Ray",
                          "Lum and Abner", "Dr. Kildare", "One Man's Family", "Life with Luigi", "Information Please", "The Halls of Ivy", "Joan Davis", "Vic and Sade", "The Mel Blanc Show", "People Are Funny", "Jimmy Durante", "Yours Truly, Johnny Dollar",
                          "CBS Radio Workshop", "Gunsmoke", "It Pays to Be Ignorant", "Milton Berle", "Our Miss Brooks", "The Six Shooter", "2000 Plus", "Alan Watts", "Quiz Kids", "Marshall McLuhan", "Aldous Huxley", "Apollo 11")}}
INSIDE = [("Destination Freedom", "Destination Freedom"), ("Cavalcade of America", "Cavalcade of America"), ("You Are There", "You Are There (franchise)"), ("March of Time", "The March of Time (radio program)")]      # American History: the show stands in the name of the episode

DATES = [r"(?<!\d)(?P<y>19[2-7]\d)[-_. ](?P<m>\d\d|xx)[-_. ]+(?P<d>\d\d|xx)", r"(?<!\d)(?P<y>[2-7]\d)[-_](?P<m>[01]\d|xx)[-_](?P<d>[0-3]\d|xx)", r"(?<!\d)(?P<y>[3-7]\d)(?P<m>[01]\d)(?P<d>[0-3]\d)(?!\d)", r"(?<=xx[-_])(?P<y>1[789]\d\d)_(?:\d{4}_)?", r"(?<=MaP)(?P<y>19[2-7]\d)", r"(?<=VS_)(?P<y>[34]\d)(?:-\d\d)?(?=_)", r"(?<!\d)(?P<y>19[2-7]\d)(?!\d)"]
US = r"(?<!\d)(?P<m>[01]\d)-(?P<d>[0-3]\d)-(?P<y>[3-7]\d)(?!\d)"      # only one show writes the month first
NOISE = r"(?i)\b\d+kb\b|\(\d+-\d+\).*|\b\d+m\d+s\b.*|\bAFRS\w*|\baka\b.*|\bstarts ?at.*|\b[0-9a-f]{16,}\b|\((?:\d+|x+|audition)\)|\b(?:ep|no)\.? ?\d+[a-z]?\b|\bvers? ?\d\b|\bxxx?\b|\(? ?#\d+.*|\bGAOR version\b"
LEAD = r"(?i)^(?:An ?Evening ?With ?Groucho|Easy ?Aces|Damon Runyon|Iptbi|VS|Commercials(?: 19xx)?(?: xx)*|AHTER|bray|uk|PAF-\w+|\d{3}pilot|\d+R|A Day in the Life of Dennis Day|Red Skelton|\d+)\b[\s:\d-]*(?:4x-)?(?:x+[-\s]*)*"

def tidy(show, episode):
    """-> (title or "", year or ""): "Fkb1953-02-19154ModernizingTheHome" -> ("Modernizing The Home", "1953")"""
    s, year = re.sub(r"aka(?=[A-Z\d]).*|afrs(?=[A-Z])", "", episode), ""
    for r in ([US] if show.startswith("Academy") else []) + DATES:
        if m := re.search(r, s): year = m["y"] if len(m["y"]) == 4 else "19" + m["y"]; s = s[m.end():] if len(s) - m.end() > 3 else s[:m.start()]; break
    if show == "American History" and year < "1935": year = ""      # there it is the year of the story, not of the recording
    s = re.sub(r"[_.]+", " ", s); s = s if " " in s.strip() else re.sub(r"(?<=[a-z])-(?=[a-zA-Z])", " ", s); s = re.sub(r"^[\s\d#-]*(?=[A-Z(])", "", s)
    s = " ".join(re.sub(r"(?<=[a-z,])(?=[A-Z])|(?<=[a-z])(?=\d)|(?<=[A-Z])(?=[A-Z][a-z])|(?<=\d)(?=[A-Z][a-z])", " ", w) if re.search(r"[a-z][A-Z].*[a-z]|[a-z]{3}\d", w) and not re.match(r"(?:Mc|Mac|O')[A-Z][a-z]+\W*$", w) else w for w in s.split())
    s = re.sub(LEAD, "", re.sub(NOISE, " ", s)); s = re.sub(r"\s+", " ", s); s = re.sub(r"\s*:?\s-+\s|(?<=\w)- ", ": ", s).strip(" -,:("); s = s if s.count("(") == s.count(")") else s.replace("(", "").replace(")", "")
    bare = lambda x: re.sub(r"[^a-z]", "", x.lower())
    if not re.search(r"[a-z]{2}", s) or len(s) < 4 or bare(s) in bare(show) or re.search(r"\d{5,}", s): s = ""
    if len(s) > 60: s = s[:60].rsplit(" ", 1)[0].rstrip(" -,:") + "…"
    return s[:1].upper() + s[1:], year

known = None
def about(show, episode):
    global known
    if known is None:
        try: known = json.load(open(FILE))
        except (OSError, ValueError): known = {}
    title, year = tidy(show, episode or ""); page = WIKI.get(show, ""); page = next((p for x, p in INSIDE if x in title), page); at = known.get(f"{show}|{episode}", "")
    return {"show": show, "title": title, "year": year, "wiki": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(page.replace(" ", "_")) if page else "", "hear": "https://archive.org/details/" + urllib.parse.quote(at) if at else ""}
