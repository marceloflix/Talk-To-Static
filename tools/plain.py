"""Compare what is said, not how it is spelled."""
import re
SAME = [l.split() for l in ("to two too","there their they're","hear here","know no","your you're yore","right write","for four fore","one won","buy by bye","see sea","its it's","whose who's","our hour","wait weight","would wood","through threw","new knew","son sun","ate eight","be bee","week weak","meet meat","piece peace","dear deer","wear where","whole hole","i eye aye","so sew","or oar","in inn","hi high","road rode","mail male","red read","blue blew","been bin","allright alright","ok okay","mister mr","missus mrs","doctor dr","gonna goingto","till til","ma'am mam","all right","oh o","cause 'cause","through thru")]
SAME = {w: g[0] for g in SAME for w in g}
NUM = {str(i): w for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
def plain(s):                                            # the words only, spelling differences that sound the same removed
    s = re.sub(r"[^a-z0-9' ]", " ", s.lower().replace("’", "'").replace("-", " ")); s = re.sub(r"\ball right\b", "alright", s); s = re.sub(r"\bo\.? ?k\b", "okay", s)
    return [SAME.get(w, w) for w in (NUM.get(w.strip("'"), w.strip("'")) for w in s.split()) if w]
