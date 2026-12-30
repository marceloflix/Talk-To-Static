"""The big download: a few minutes from many episodes, so the library gets as many different voices as possible.
   python3 tools/big_library.py [part of the plan, 0-1]     Safe to stop and start again: it continues where it was."""
import collections, json, os, random, re, subprocess, sys, time, urllib.parse, zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); WORK = os.path.join(ROOT, "workshop"); BIG = f"{WORK}/big"
# archive.org item: (name shown in the app, kind, MB to take, MB per episode, only files whose name matches)
PLAN = {
 # movies performed for radio
 "OTRR_Lux_Radio_Theater_Singles": ("Lux Radio Theater", "movie", 250, 4, ""), "OTRR_Screen_Directors_Playhouse_Singles": ("Screen Directors Playhouse", "movie", 90, 4, ""),
 "ScreenGuildTheater": ("Screen Guild Theater", "movie", 90, 4, ""), "OTRR_Academy_Award_Theater_Singles": ("Academy Award Theater", "movie", 50, 4, ""), "otr_campbellplayhouse": ("Campbell Playhouse, Orson Welles", "movie", 50, 4, ""),
 # comedy
 "JackBenny1": ("Jack Benny", "comedy", 90, 3, ""), "fibber-mc-gee-and-molly": ("Fibber McGee and Molly", "comedy", 100, 3, ""), "the-burns-and-allen-show-1934-09-26-2-leaving-for-america": ("Burns and Allen", "comedy", 80, 3, ""),
 "Otrr_The_Great_Gildersleeve_Singles": ("The Great Gildersleeve", "comedy", 60, 3, ""), "OTRR_Harris_Faye_Singles": ("Phil Harris and Alice Faye", "comedy", 60, 3, ""), "OTRR_Our_Miss_Brooks_Singles": ("Our Miss Brooks", "comedy", 60, 3, ""), "OTRR_Abbott_Costello_Singles": ("Abbott and Costello", "comedy", 60, 3, ""),
 # talk and quiz shows
 "you-bet-your-life-1952-02-20-160-secret-word-heart": ("You Bet Your Life, Groucho Marx", "talk", 110, 3, ""), "OTRR_An_Evening_With_Groucho_Singles": ("An Evening With Groucho", "talk", 20, 2, ""), "Information-Please": ("Information Please", "talk", 70, 3, ""),
 "PeopleAreFunny": ("People Are Funny", "talk", 40, 3, ""), "OTRR_The_Big_Show_Singles": ("The Big Show", "talk", 50, 3, ""), "01CBSNewsLinkletterHouseParty": ("Art Linkletter's House Party", "talk", 12, 12, ""),
 # robots, space, detectives, cowboys
 "OTRR_X_Minus_One_Singles": ("X Minus One", "drama", 90, 3, ""), "OTRR_Dimension_X_Singles": ("Dimension X", "drama", 50, 3, ""), "OTRR_YoursTrulyJohnnyDollar_Singles": ("Yours Truly, Johnny Dollar", "drama", 80, 3, ""), "OTRR_Philip_Marlowe_Singles": ("Philip Marlowe", "drama", 40, 3, ""),
 "OTRR_Richard_Diamond_Private_Detective_Singles": ("Richard Diamond", "drama", 50, 3, ""), "OTRR_Dragnet_Singles": ("Dragnet", "drama", 40, 3, ""), "OTRR_Gunsmoke_Singles": ("Gunsmoke", "drama", 40, 3, ""), "OTRR_The_Six_Shooter_Singles": ("The Six Shooter", "drama", 30, 3, ""), "OTRR_Suspense_Singles": ("Suspense", "drama", 50, 3, ""),
 # scientists, philosophers, history, space
 "Alan_Watts_67_Lectures": ("Alan Watts", "thinker", 110, 14, ""), "AldousHuxley-TheUltimateRevolution": ("Aldous Huxley", "thinker", 20, 20, ""),
 "InterviewOfMarshallMcluhanWithNinaSutton": ("Marshall McLuhan", "thinker", 8, 8, ""), "326KrishnamurtiNYC66": ("Krishnamurti", "thinker", 12, 12, ""), "ICanHearItNow-1933-1945": ("I Can Hear It Now", "history", 25, 25, ""), "hearitnow": ("Hear It Now, Edward R. Murrow", "history", 40, 4, ""),
 "NasaApollo11OnboardRecordings": ("Apollo 11", "history", 25, 5, ""), "OTRR_American_History_Singles": ("American History", "history", 40, 2, ""),
 # old commercials
 "RadioCommercialsShows": ("Old radio commercials", "ad", 25, 3, ""), "VintageRadioCommercials": ("Old radio commercials", "ad", 25, 3, ""),
 # the work day, 2026-12-25: funny and family shows first (weak topics were family, wishes, pets, films, computers)
 "TheLifeOfRiley": ("The Life of Riley", "comedy", 140, 3, ""), "MyFavoriteHusband": ("My Favorite Husband, Lucille Ball", "comedy", 140, 3, ""), "FatherKnowsBest45Episodes": ("Father Knows Best", "comedy", 130, 3, ""), "otr_bobandray": ("Bob and Ray", "comedy", 140, 3, ""),
 "OtrMyFriendIrma": ("My Friend Irma", "comedy", 110, 3, ""), "DuffysTavern_524": ("Duffy's Tavern", "comedy", 110, 3, ""), "AdventuresOfOzzie_Harriet": ("Ozzie and Harriet", "comedy", 100, 3, ""), "OTRR_Claudia_Singles": ("Claudia", "drama", 150, 3, ""), "EdgarBergenAndCharlieMccarthyIi": ("Edgar Bergen and Charlie McCarthy", "comedy", 200, 6, ""),
 "TheAldrichFamily": ("The Aldrich Family", "comedy", 90, 3, ""), "otr_easyaces": ("Easy Aces", "comedy", 90, 2, ""), "red-skelton-show_202008": ("Red Skelton", "comedy", 120, 4, ""), "BabySnooksOldTimeRadio": ("Baby Snooks", "comedy", 80, 3, ""), "vicandsade1": ("Vic and Sade", "comedy", 150, 5, ""), "OTRR_Mel_Blanc_Singles": ("The Mel Blanc Show", "comedy", 120, 6, ""),
 "OTRR_Halls_Of_Ivy_Singles": ("The Halls of Ivy", "comedy", 100, 3, ""), "otr_fredallen": ("Fred Allen", "comedy", 80, 3, ""), "Life_With_Luigi": ("Life with Luigi", "comedy", 70, 3, ""), "ItPaysToBeIgnorant": ("It Pays to Be Ignorant", "comedy", 60, 3, ""), "stan_freberg_show": ("Stan Freberg", "comedy", 60, 4, ""), "OTRR_Joan_Davis_Singles": ("Joan Davis", "comedy", 90, 6, ""),
 "OTRR_Day_in_the_Life_of_Dennis_Day_Singles": ("Dennis Day", "comedy", 90, 6, ""), "The_Bob_Hope_Program": ("Bob Hope", "comedy", 50, 3, ""), "TheJimmyDuranteShow": ("Jimmy Durante", "comedy", 40, 3, ""), "Milton_Berle_47-48": ("Milton Berle", "comedy", 30, 3, ""), "QuizKids": ("Quiz Kids", "talk", 40, 4, ""),
 "OTRR_Lux_Radio_Theatre_Season_12_Singles": ("Lux Radio Theater", "movie", 160, 4, ""), "OTRR_Lux_Radio_Theatre_Season_16_Singles": ("Lux Radio Theater", "movie", 160, 5, ""), "OTRR_Old_Gold_Comedy_Theater_Singles": ("Old Gold Comedy Theater", "movie", 90, 6, ""),
 "OTRR_Theater_Five_Singles": ("Theater Five", "drama", 140, 3, ""), "OTRR_Damon_Runyon_Singles": ("Damon Runyon Theater", "drama", 100, 6, ""), "OTRR_CBS_Radio_Workshop_Singles": ("CBS Radio Workshop", "drama", 60, 4, ""), "OTRR_Dr_Kildare_Singles": ("Dr. Kildare", "drama", 60, 3, ""), "OTRR_2000_Plus_Singles": ("2000 Plus", "drama", 60, 5, ""),
 # NASA, the real press talks of the astronauts, 1965 and 1966: clean voices in a room (the radio from space itself gave 4 clips out of 5 recordings)
 "3304_Gemini_6_Crew-Pre-Flight_News_Conference.wav": ("NASA, the Gemini astronauts", "history", 60, 60, ""), "3095_Gemini_12_Post_Flight_Press_Conference.wav": ("NASA, the Gemini astronauts", "history", 50, 50, ""),
 # old wisdom: country philosophers, a wise mother, a family with a grandfather
 "Lum-and-Abner-OTR": ("Lum and Abner", "comedy", 130, 3, ""), "MaPerkins021950": ("Ma Perkins", "drama", 60, 2, ""), "MaPerkins031951": ("Ma Perkins", "drama", 40, 2, ""), "OneMansFamily": ("One Man's Family", "drama", 100, 3, ""),
 "398b2a93-e5b8-4b6d-9e28-d0c78db6a19f": ("Tony Wons' Scrapbook", "thinker", 14, 14, ""), "470a1d85-747c-4758-b33f-ae5d51846798": ("Tony Wons' Scrapbook", "thinker", 14, 14, ""),
 "HallmarkPlayhouse500223AutobiographyOfWillRogers": ("Hallmark Playhouse, Will Rogers", "drama", 16, 16, ""), "ac5b24ee-a629-4c75-8f34-8a4c069082d5": ("Scattergood Baines", "comedy", 24, 24, ""),
 # a list of voices that Bumblebee uses in the films (30 December 2026): their radio plays instead of the films, whole recordings. The Cisco Kid is there for the Spanish names
 "TheWarOfTheWorldsHGWells": ("The War of the Worlds, Orson Welles", "drama", 60, 60, ""), "db3530e5-0ae5-4a75-bf74-e7855b580e86": ("Lux Radio Theater", "movie", 60, 60, ""), "7278a151-79dd-4b6b-8951-337e0c47facf": ("Lux Radio Theater", "movie", 60, 60, "16d07f365febe93c"),
 "0625be32-84b6-42df-a112-0757fae17d32": ("Lux Radio Theater", "movie", 60, 60, ""), "d54f22be-0fc5-4f9f-a219-e532431977cf": ("Lux Radio Theater", "movie", 60, 60, ""), "1c8021f6-21d7-4f07-ab30-90c156fe94bf": ("Three Sheets to the Wind, John Wayne", "drama", 60, 60, ""),
 "Fabulous_Dr_Tweedy": ("The Fabulous Dr. Tweedy, Frank Morgan", "comedy", 60, 60, "Tweedy"), "Box13": ("Box 13, Alan Ladd", "drama", 60, 60, ""), "CiscoKid": ("The Cisco Kid", "drama", 60, 60, ""), "AlanFreed-WinsNewYorkMarch231955": ("Alan Freed", "talk", 60, 60, ""),
 # Only old sound, about 1930 to 1965. So no NASA podcast, no NASA radio of the 1980s, no Sears Radio Theater (1979)
}
# files with a messy name -> what stands on the paper tag
EPISODE = {"The War of the Worlds - H G Wells.mp3": "1938-10-30 The War of the Worlds broadcast", "16d07f365febe93c": "1947-03-10 It's a Wonderful Life (James Stewart)", "55-02-22  Shane": "1955-02-22 Shane (Alan Ladd)", "648RedRiver": "1949-03-07 Red River (John Wayne)", "737SheWore": "1951-03-12 She Wore a Yellow Ribbon (John Wayne)",
           "sultans_curse": "1942-02-12 The Sultan's Curse", "As_Benjamin_Franklin_Said": "1946-07-21 As Benjamin Franklin Said", "Tweedy_Stars_Frank_Morgan": "1946-01-12 The first show", "Disapearing_Bullet": "1952-07-22 The Disappearing Bullet", "AlanFreed-WinsNewYork": "1955-03-23 WINS New York"}
# special cases: only the sound is kept from these films
FILM = {"Albert-Einstein-Speech": ("Albert Einstein", "thinker", "Real+Speech+Of+Albert+Einstein_Voice+Of+Albert+Einstein_Einstein+Was+Speaking.ogv", 137)}
REAL = ("thinker", "history", "talk")                  # real people speaking for themselves: only whole sentences, never single words glued together
TAGS = dict(greet=r"^(hello|hi|good (morning|evening|afternoon)|how do you do)\b",here=r"\b(i'm here|here i am|i'm listening|at your service|who's there|who is it)\b",bye=r"\b(good ?night|goodbye|good-bye|see you (later|tomorrow|soon)|so long|farewell)\b",
thanks=r"\b(thank you|thanks|much obliged|you're welcome|don't mention it)\b",sorry=r"\b(sorry|forgive me|my mistake|pardon|excuse me)\b",comfort=r"(don't worry|it's all right|cheer up|you'll be (all right|fine|okay)|feel better|calm down|take it easy|there, there)",
fumble=r"(not that one|that's not it|wrong (number|one|place)|not again|where is it|can't find|something's wrong|try again|trying to|my best|not my fault|i can explain|i forgot|broken|out of order)",
proud=r"(that's it|there it is|how about that|here we are|i told you|pretty good|not bad|i did it|there you are|got it|found it|how do you like)",wait=r"(just a (moment|minute|second)|one moment|wait a|hold on|let me (see|think)|patience)",
ad=r"(spark plug|auto ?-?lite|batter(y|ies)|headlight|ignition|sponsor|ladies and gentlemen|stay tuned|brought to you|cigarettes?)",car=r"\b(car|drive|driving|engine|wheel|gasoline|garage|motor|brakes|road|tires?|truck|highway)\b",music=r"\b(music|song|dance|sing|singing|radio|piano|tune|band)\b",
sleep=r"\b(sleep|sleepy|tired|bed|rest|dream)\b",food=r"\b(eat|dinner|coffee|hungry|breakfast|sandwich|lunch|supper|cake|steak|eggs)\b",weather=r"\b(rain|raining|storm|weather|cold|hot|snow|sunshine|wind)\b",danger=r"(look out|watch out|get out|run for|hurry|help!|danger|be careful|get down)",
love=r"\b(love you|kiss|beautiful|sweetheart|marry me|adore)\b",friend=r"\b(friend|friends|pal|buddy|partner|together)\b",praise=r"\b(wonderful|excellent|marvelous|splendid|brilliant|clever|well done|good work|great|fine work|congratulations|perfect)\b",angry=r"(shut up|stop it|leave me alone|you fool|idiot|how dare|ridiculous|nonsense|get lost)",
surprise=r"(good heavens|good lord|my goodness|what was that|impossible|can't believe|^really\?|holy|great scott|well, i'll be)",laugh=r"\b(funny|laugh|laughing|joke|joking|kidding)\b",me=r"^(my name is|i'm|i am|i was|i've|i feel)\b",time=r"\b(o'clock|midnight|late|tomorrow|what time|tonight)\b",work=r"\b(work|job|boss|money|office|business)\b",
dunno=r"(i don't know|i'm not sure|no idea|beats me|i wonder|maybe|perhaps)",yes=r"^(yes|yeah|sure|of course|certainly|absolutely|you bet|all right|okay|right)\b",no=r"^(no\b|never|not a chance|i'm afraid not|nothing doing|certainly not)",tell=r"(tell me|go on|what happened|interesting|i see|i understand)",ask=r"^(what|why|how|where|who|when|are you|do you|did you|can you|have you|is it|would you)\b.*\?$")
TAGS = {k: re.compile(v, re.I) for k, v in TAGS.items()}
DARK = re.compile(r"\b(murder\w*|kill\w*|corpse|dead|death|died|dying|blood|suicide|rape\w*|nazi|jap|japs|negro|whip|hang(ed)?|strangl\w*|god damn)\b", re.I)
sec = lambda x: sum(float(v)*60**i for i, v in enumerate(reversed(str(x or 0).split(":"))))
def curl(url, out, *more, tries=4, least=60):
    for n in range(tries):
        c = subprocess.run(["curl","-s","-L","-m","300","--speed-limit","3000","--speed-time","25",*more,"-o",out+".part","-w","%{http_code}",url],capture_output=True,text=True).stdout
        if c in ("200","206") and os.path.getsize(out+".part") >= least: os.replace(out+".part", out); return os.path.getsize(out)
        time.sleep(2*(n+1))
    if os.path.exists(out+".part"): os.unlink(out+".part")
    return 0
def files(item):
    os.makedirs(f"{WORK}/texts", exist_ok=True); p = f"{WORK}/texts/{item}.meta.json"
    if not os.path.exists(p) and not curl(f"https://archive.org/metadata/{item}", p, "--compressed", least=200): return [], ""
    d = json.load(open(p)); best = {}
    for f in d.get("files", []):                         # the smallest version of every episode, but nothing under 24 kbit/s
        n = f["name"]; s, l = int(f.get("size") or 0), sec(f.get("length"))
        if n.lower().endswith(".mp3") and l > 20 and s/l > 2900:
            k = re.sub(r"(_64kb|_vbr|_\d+kbps?)?\.mp3$", "", n.lower())
            if k not in best or s < best[k]["size"]: best[k] = dict(name=n, size=s, len=l)
    return sorted(best.values(), key=lambda f: f["name"]), (d.get("metadata") or {}).get("licenseurl", "")
def choose(share=1.0, seed=7):
    out = []
    with ThreadPoolExecutor(4) as ex: got = dict(zip(PLAN, ex.map(files, PLAN)))
    for item, (show, kind, mb, per, only) in PLAN.items():
        F, lic = got[item]; F = [f for f in F if re.search(only, f["name"], re.I)]; rng = random.Random(f"{seed}{item}"); rng.shuffle(F); left = mb*share*.93e6
        if not F: print("nothing found in", item, flush=True); continue
        for f in F:
            if left < 2e5: break
            rate = f["size"]/f["len"]; n = int(min(per*1e6*max(1, min(2, rate/12000)), f["size"], left)); a = 0 if n > .8*f["size"] else int(rng.uniform(.12, .85)*(f["size"]-n)); left -= n    # skip the opening music
            out.append(dict(id=zlib.crc32(f"{item}{f['name']}{a}".encode()) & 0x7fffffff, item=item, file=f["name"], show=show, kind=kind, episode=next((v for k, v in EPISODE.items() if k in f["name"]), os.path.basename(f["name"])[:-4]), licence=lic, a=a, b=a+n-1, secs=round(n/rate)))
    return out
def films():
    out = []
    for item, (show, kind, name, secs) in FILM.items():
        j = dict(id=zlib.crc32(f"{item}{name}".encode()) & 0x7fffffff, item=item, file=name, show=show, kind=kind, episode=name.rsplit(".", 1)[0].replace("+", " "), licence="", a=0, b=0, secs=secs); p = f"{BIG}/{j['id']}.mp3"; v = f"{BIG}/film.tmp"
        if not os.path.exists(p) and curl(f"https://archive.org/download/{item}/" + urllib.parse.quote(name), v):
            subprocess.run(["ffmpeg","-y","-v","error","-i",v,"-vn","-ac","1","-b:a","96k",p]); os.unlink(v)
        if os.path.exists(p): out.append(j)
    return out
def main(share=1.0):
    os.makedirs(BIG, exist_ok=True); J = choose(share) + films(); t = time.time(); jp = f"{BIG}/jobs.json"
    if share == 1: json.dump(J, open(jp+".new","w"), indent=0); os.replace(jp+".new", jp)
    todo = [j for j in J if not os.path.exists(f"{BIG}/{j['id']}.mp3")]; todo.sort(key=lambda j: zlib.crc32(str(j["id"]).encode()))
    print(f"{len(J)} pieces from {len({j['show'] for j in J})} shows, {sum(j['secs'] for j in J)/3600:.1f} hours, {sum(j['b']-j['a'] for j in J)/1e6:.0f} MB; {len(todo)} still to download", flush=True); got = bad = 0
    def go(j): return j, curl(f"https://archive.org/download/{j['item']}/" + urllib.parse.quote(j["file"]), f"{BIG}/{j['id']}.mp3", "-r", f"{j['a']}-{j['b']}", least=min(50000, j["b"]-j["a"]))
    with ThreadPoolExecutor(6) as ex:
        for k, f in enumerate(as_completed([ex.submit(go, j) for j in todo]), 1):
            j, n = f.result(); got += n; bad += not n
            if not n: print("could not get", j["show"], j["file"][:60], flush=True)
            if k % 25 == 0 or k == len(todo): print(f"{k} of {len(todo)}  {got/1e6:.0f} MB  {got/1e6/max(1,time.time()-t):.2f} MB/s  failed {bad}", flush=True)
    print("DOWNLOAD FINISHED", flush=True); return J
if __name__ == "__main__": main(float(sys.argv[1]) if len(sys.argv) > 1 else 1.0)
