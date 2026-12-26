"""Static's old records: real music that was recorded up to 1925 (free in the USA) from the Internet Archive.
   python3 tools/music.py          downloads what is missing (about 4 MB a record), checks every record and puts it into library/music
   To add one: a line in RECORDS (archive id, file, title, who plays, year, words that call it). Not in git: library/music"""
import json, os, re, subprocess, sys, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import feed; feed.tools(); import numpy as np      # the same tools as for the shows
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); RAW, LIB = f"{ROOT}/workshop/music", f"{ROOT}/library/music"
RECORDS = [
 ("EDIS-SRP-0192-13", "EDIS-SRP-0192-13.mp3", "Prelude in C sharp minor", "Sergei Rachmaninoff", 1919, "classical piano rachmaninoff slow"),
 ("rhapblue11924", "rhapblue11924_vbr.mp3", "Rhapsody in Blue", "George Gershwin and Paul Whiteman", 1924, "jazz classical piano orchestra gershwin"),
 ("charleston1925", "charleston1925_vbr.mp3", "Charleston", "Golden Gate Orchestra", 1925, "jazz dance fast party happy"),
 ("EDIS-SRP-0197-09", "EDIS-SRP-0197-09.mp3", "Moonlight Sonata", "Bellini Ensemble Unique", 1924, "classical slow calm beethoven sleep"),
 ("EDIS-SRP-0197-06", "EDIS-SRP-0197-06.mp3", "Ride of the Valkyries", "American Symphony Orchestra", 1921, "classical orchestra wagner loud"),
 ("WilliamHReitz", "WilliamHReitz-DillPicklesRagXylophoneSolo.mp3", "Dill Pickles Rag", "William Reitz, xylophone", 1922, "ragtime funny fast happy xylophone"),
 ("BensonOrchestraofChicago", "BensonOrchestraofChicago-AintWeGotFun.mp3", "Ain't We Got Fun", "Benson Orchestra of Chicago", 1921, "jazz dance happy party"),
 ("CarusoHandel", "CarusoHandel-OmbraMaiFu.mp3", "Ombra mai fu", "Enrico Caruso", 1920, "opera classical voice handel slow singer"),
 ("edison-51246_01_9173", "cusb_ed_51246_01_9173_0a.mp3", "The Jelly Roll Blues", "The Original Memphis Five", 1923, "jazz blues dance"),
 ("FritzKreisler", "FritzKreisler-PoorButterfly.mp3", "Poor Butterfly", "Fritz Kreisler, violin", 1917, "violin slow love romantic classical"),
 ("original-dixieland-jazz-band-tiger-rag-victor-18472-b", "Original Dixieland Jazz Band - Tiger Rag - Victor 18472-B.mp3", "Tiger Rag", "Original Dixieland Jazz Band", 1918, "jazz dance fast party"),
 ("Whispering_137", "Whispering.mp3", "Whispering", "Paul Whiteman and his Orchestra", 1920, "dance love romantic slow"),
 ("78_la-paloma-the-dove_vincent-lopez-and-his-hotel-pennsylvania-orchestra-yradier", "LA PALOMA (THE DOVE) - VINCENT LOPEZ AND HIS HOTEL PENNSYLVANIA ORCHESTRA.mp3", "La Paloma", "Vincent Lopez Orchestra", 1922, "spanish latin tango dance paloma"),
 ("78_blue-danube-waltz_paramount-symphony-orchestra-strauss_gbia0404903a", "Blue Danube Waltz - Paramount Symphony Orchestra.mp3", "The Blue Danube", "Paramount Symphony Orchestra", 1917, "waltz classical orchestra strauss dance"),
 ("78_beautiful-ohio_fritz-kreisler-mary-earl_gbia0010965a", "Beautiful Ohio - Fritz Kreisler - Mary Earl.mp3", "Beautiful Ohio", "Fritz Kreisler, violin", 1919, "violin slow love romantic waltz calm"),
 ("78_caprice-viennois_fritz-kreisler-george-falkenstein-kreisler_gbia0295132a", "Caprice Viennois - Fritz Kreisler - George Falkenstein.mp3", "Caprice Viennois", "Fritz Kreisler, violin", 1910, "violin slow romantic classical"),
 ("78_thais-meditation_mischa-elman-josef-bonime-massenet_gbia0290544a", "Thais - Meditation - Mischa Elman - Josef Bonime.mp3", "Meditation from Thais", "Mischa Elman, violin", 1919, "violin slow calm romantic classical sleep"),
 ("78_till-we-meet-again_rudy-wiedoeft-george-hamilton-green-richard-a-whiting_gbia0334381b", "TILL WE MEET AGAIN - RUDY WIEDOEFT & GEORGE HAMILTON GREEN.mp3", "Till We Meet Again", "Rudy Wiedoeft and George Hamilton Green", 1919, "waltz slow love romantic saxophone xylophone"),
 ("paramount-20001-a-dardanella", "Paramount 20001A - Dardanella - 3.0  CT 800N-16 EQ.mp3", "Dardanella", "Selvin's Novelty Orchestra", 1919, "dance happy party love"),
 ("78_kiss-me-again_old-homestead-trio-victor-herbert_gbia0440194a", "Kiss Me Again - Old Homestead Trio - Victor Herbert.mp3", "Kiss Me Again", "Old Homestead Trio", 1920, "slow love romantic waltz calm"),
 ("loc-jukebox-68570-linger-awhile", "jukebox-68570_linger-awhile.mp3", "Linger Awhile", "Paul Whiteman and his Orchestra", 1923, "jazz dance happy love"),
 ("silent1912", "silent1912.mp3", "Silent Night", "Elizabeth Spencer and trio", 1912, "christmas"),
 # the work day, 2026-12-25
 ("78_society-blues_kid-orys-sunshine-orchestra-papa-mutt-carey-kid-ory-dink-johnson-fre_gbia0215087b", "SOCIETY BLUES - KID ORY'S SUNSHINE ORCHESTRA.mp3", "Society Blues", "Kid Ory's Sunshine Orchestra", 1922, "jazz blues dance party"),
 ("78_bees-knees_the-original-memphis-five-lopez-and-lewis_gbia0278930a", "BEE'S KNEES - The Original Memphis Five - Lopez and Lewis.mp3", "Bee's Knees", "The Original Memphis Five", 1922, "jazz dance fast happy party"),
 ("78_it-had-to-be-you_marion-harris-phil-ohman-isham-jones-gus-kahn_gbia3004828a", "IT HAD TO BE YOU - MARION HARRIS - Phil Ohman.mp3", "It Had to Be You", "Marion Harris", 1924, "love romantic slow singer voice"),
 ("78_aloha-oe-farewell-to-thee_alma-gluck-and-orpheus-quartet-queen-liliuokalani_gbia0290540a", "Aloha Oe (Farewell to Thee) - Alma Gluck and Orpheus Quartet.mp3", "Aloha Oe", "Alma Gluck and the Orpheus Quartet", 1917, "hawaii beach slow calm singer voice summer"),
 ("78_my-honalulu-hula-girl_louise-ferera--geenus-trio_gbia0000460a", "My Honalulu Hula Girl - Louise, Ferera & Geenus Trio.mp3", "My Honolulu Hula Girl", "Louise, Ferera and Greenus", 1918, "hawaii beach guitar calm summer"),
 ("78_entry-of-the-gladiators-march_julius-fucik_gbia0178682a", "Entry of the Gladiators March - Julius Fucik.mp3", "Entry of the Gladiators", "a military band", 1914, "circus clown funny fast happy"),
 ("78_funiculi-funicula_vessellas-italian-band-denza_gbia3033472b", "Funiculi-Funicula - Vessella's Italian Band.mp3", "Funiculi, Funicula", "Vessella's Italian Band", 1913, "italian happy fast party"),
 ("78_turkish-march_mischa-elman-josef-bonime-beethoven-leopold-auer_gbia0197702a", "Turkish March - Mischa Elman - Josef Bonime.mp3", "Turkish March", "Mischa Elman, violin", 1919, "violin classical beethoven fast"),
 ("78_habanera-love-is-like-a-wood-bird_geraldine-farrar-bizet_gbia0044238a", "Habanera (Love is Like a Wood Bird) - Geraldine Farrar.mp3", "Habanera from Carmen", "Geraldine Farrar", 1914, "opera classical carmen bizet voice singer"),
 ("78_tu-habanera-to-you-a-song-of-havana_alma-gluck-sanchez-fuentes_gbia0030468b", "Tu-Habanera (To You-A Song of Havana) - Alma Gluck.mp3", "Tu", "Alma Gluck", 1911, "spanish latin cuba havana slow voice singer"),
 ("78_a-cuba_tito-schipa-schipa_gbia0021677b", "A Cuba - Tito Schipa - Schipa.mp3", "A Cuba", "Tito Schipa", 1925, "spanish latin cuba voice singer"),
 ("78_la-percanta-esta-triste_carlos-gardel-v-greco_gbia0041338b", "La Percanta Esta Triste - Carlos Gardel - V. Greco.mp3", "La percanta está triste", "Carlos Gardel", 1921, "spanish latin tango guitar voice singer"),
 ("shreveport-stomp-jelly-roll-morton-1924", "Shreveport Stomp - Jelly Roll Morton (1924).mp3", "Shreveport Stomp", "Jelly Roll Morton", 1924, "jazz piano fast happy ragtime"),
 ("loc-jukebox-62411-funeral-march-of-a-marionette", "jukebox-62411_funeral-march-of-a-marionette.mp3", "Funeral March of a Marionette", "Victor Symphony Orchestra", 1922, "classical orchestra funny spooky"),
 ("78_the-okeh-laughing-record_gbia0046783a", "The Okeh Laughing Record.mp3", "The Laughing Record", "somebody who can not stop", 1922, "funny laughing happy"),
 ("78_corn-on-the-cob_cliff-hess-banta--hess-with-selvins-orchestra_gbia0000417b", "Corn on The Cob - Cliff Hess - Banta & Hess with Selvin's Orchestra.mp3", "Corn on the Cob", "Cliff Hess and Selvin's Orchestra", 1923, "piano dance fast happy"),
]
def sound(p): return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", "24000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
def fetch(i, f):
    p = f"{RAW}/{i[:60]}.mp3"
    if not os.path.exists(p):
        with urllib.request.urlopen(urllib.request.Request(f"https://archive.org/download/{i}/{urllib.parse.quote(f)}", headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r, open(p+".new", "wb") as o:
            while b := r.read(65536): o.write(b)
        os.replace(p+".new", p)
    return p
def check(x):
    """-> (what is wrong, or "", the numbers). A record must be music from the first to the last second, not cut off, not only noise"""
    n = 12000; L = np.sqrt((x[:len(x)//n*n].reshape(-1, n)**2).mean(1)) + 1e-6; dB = 20*np.log10(L); on = dB > np.percentile(dB, 90)-26; loud, soft = np.percentile(dB, 90), np.percentile(dB, 5); hole = max((len(m) for m in re.findall("0+", "".join("1" if o else "0" for o in on[4:-8]))), default=0)/2
    F = np.abs(np.fft.rfft(x[:len(x)//4096*4096].reshape(-1, 4096)*np.hanning(4096), axis=1)); F = F[F.sum(1) > np.median(F.sum(1))*.3]; tone = float(np.median(F[:, 30:700].max(1)/F[:, 30:700].mean(1)))      # music has clear tones, noise has none
    num = {"seconds": round(len(x)/24000), "loud": round(float(loud), 1), "range": round(float(loud-soft), 1), "hole": hole, "tone": round(tone, 1), "clipped": round(float((np.abs(x) > .995).mean())*100, 3)}
    return "; ".join(w for w, bad in (("too short or too long", not 60 < num["seconds"] < 330), (f"{hole} s of silence in the middle", hole > 2.5), ("only noise", tone < 5), ("clipped", num["clipped"] > .5)) if bad), num
if __name__ == "__main__":
    os.makedirs(RAW, exist_ok=True); os.makedirs(LIB, exist_ok=True); J = f"{ROOT}/library/music.json"; old = {m["id"]: m for m in json.load(open(J, encoding="utf-8"))} if os.path.exists(J) else {}; new = []
    def save(L): json.dump(L, open(J+".new", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(J+".new", J)
    for i, f, title, who, year, tags in RECORDS:
        k = "m" + re.sub(r"[^a-z0-9]", "", title.lower())[:24]; assert year <= 1925
        try: x = sound(fetch(i, f))
        except OSError as e: print("NOT THERE", title, e, flush=True); old.get(k) and new.append(old[k]); continue
        bad, num = check(x)
        if bad: print("NO  ", title, bad, num, flush=True); continue
        a = np.abs(x); q = np.nonzero(a > a.max()*.05)[0]; s, e = max(0, q[0]/24000-.15), min(len(x)/24000, q[-1]/24000+.4)      # without the quiet groove before and after
        if not os.path.exists(f"{LIB}/{k}.ogg"):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{s:.2f}", "-to", f"{e:.2f}", "-i", fetch(i, f), "-ac", "1", "-ar", "48000", "-af", f"highpass=f=70,loudnorm=I=-20:TP=-2:LRA=9,afade=t=in:d=0.25,afade=t=out:st={e-s-1.2:.2f}:d=1.2", "-ar", "48000", "-c:a", "libopus", "-b:a", "72k", "-f", "ogg", f"{LIB}/{k}.new"], check=True); os.replace(f"{LIB}/{k}.new", f"{LIB}/{k}.ogg")
        new.append({**{x: True for x in ("bad", "good") if old.get(k, {}).get(x)}, "id": k, "title": title, "who": who, "year": year, "tags": tags, "dur": round(e-s, 1), "source": f"https://archive.org/details/{i}", "licence": f"recorded in {year}: free in the USA (sound recordings up to 1925)"}); print("good", title, num, flush=True); save(new + [m for k, m in old.items() if k not in {x["id"] for x in new}])      # he can play the first ones at once
    save(new); print(len(new), "of", len(RECORDS), "records are ready", flush=True)
