"""library/where.json: from which recording at the Internet Archive every episode came. The little tag on the paper links to it (sources.py)

python3 tools/where.py    after every bigger library. Only episodes that are in the library, and only recordings that are really still there
"""
import collections, json, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); load = lambda f: json.load(open(f)) if os.path.exists(f) else []
def files(item):
    for _ in range(3):
        try: return item, {f["name"] for f in json.load(urllib.request.urlopen(f"https://archive.org/metadata/{item}", timeout=25)).get("files", [])}
        except Exception as e: err = e
    return item, print("no answer:", item, err)
if __name__ == "__main__":
    want = {(c["show"], c["episode"]) for c in load("library/clips.json") if not c.get("fed")}; J = {(j["show"], j["episode"]): (j["item"], j.get("file") or j["episode"] + ".mp3") for f in ("workshop/raw/jobs.json", "workshop/big/jobs.json") for j in load(f) if (j["show"], j["episode"]) in want}
    with ThreadPoolExecutor(6) as ex: there = dict(ex.map(files, {i for i, _ in J.values()}))
    out = {f"{s}|{e}": f"{i}/{f}" if f in there[i] else i for (s, e), (i, f) in J.items() if there[i]}
    json.dump(out, open("library/where.json", "w"), ensure_ascii=False, indent=0); print(f"{len(out)} of {len(want)} episodes have a link, {sum('/' in x for x in out.values())} of them to exactly that recording"); print("without:", collections.Counter(s for s, e in want if f"{s}|{e}" not in out))
