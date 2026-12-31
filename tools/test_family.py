"""The family link, without opening it: does the door give a guest everything the page needs, and nothing else?   python3 tools/test_family.py   (5 seconds, no internet, no Google)
Written on 2026-12-25: the door had kept one small file (snd/dial.json) from the guests, and Static would have been silent for the family."""
import base64, gzip, json, os, re, sys, tempfile, threading, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
box = tempfile.TemporaryDirectory(); os.environ.update(PORT="8790", DIARY=box.name + "/d.json")
json.dump({"pid": 0, "url": "", "secret": "a-pretend-word-only-for-this-test"}, open(os.environ["DIARY"] + ".family", "w"))
import server
from http.server import ThreadingHTTPServer
bad = 0
def ok(what, good):
    global bad; bad += not good; print("ok   " if good else "WRONG", what)
clip, word = next(iter(server.bee.clips.values())), next(iter(server.bee.single.values()))
server.bee.reply = lambda *a, **k: {"play": [clip, {"id": 0, "parts": [word]}], "note": "secret", "brain": "secret"}      # he does not think here
door = ThreadingHTTPServer(("127.0.0.1", 0), server.Guest); threading.Thread(target=door.serve_forever, daemon=True).start(); U = f"http://127.0.0.1:{door.server_port}"; cookie = ""
def ask(path, body=None, **head):
    r = urllib.request.Request(U + path, None if body is None else json.dumps(body).encode(), {"Accept-Encoding": "gzip", "Cookie": cookie, **({} if body is None else {"Content-Type": "application/json", "Origin": U}), **head})
    try: r = urllib.request.urlopen(r, timeout=10)
    except urllib.error.HTTPError as e: r = e
    b = r.read(); return r.status, gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b, r.headers
ok("without the secret word the door stays shut", ask("/")[0] == 403 and ask("/come/a-wrong-word-that-is-long-enough")[0] == 403 and ask("/app.js")[0] == 403)
code, page, h = ask("/come/a-pretend-word-only-for-this-test"); cookie = (h.get("Set-Cookie") or "").split(";")[0]; ok("with it the page opens", code == 200 and b"Static" in page)
need, seen = {"app.js", "radio.js", "room.js", "style.css", "trailer.mp4"}, set()
while need - seen:      # every file that is named in the page, and in the files it names
    f = sorted(need - seen)[0]; seen.add(f); code, b, _ = ask("/" + f)
    if code != 200: ok(f"{f} comes through the door", False); continue
    if f.endswith((".js", ".css")): need |= {x for x in re.findall(r"""(?:img|snd|fonts)/[\w./-]+\.(?:webp|ogg|json|woff2|mp4|svg)""", b.decode())}
    if f == "app.js": need |= {x for x in re.findall(r"""(?:img|snd|fonts)/[\w./-]+\.(?:webp|ogg|json|woff2|mp4|svg)""", page.decode())}
ok(f"all {len(seen)} files of the page were asked for", len(seen) > 12)
code, b, _ = ask("/api/say", {"text": "hello"}); r = json.loads(b); ok("an answer brings its sounds along", code == 200 and {str(clip["id"]), str(word["id"])} <= set(r["snd"]) and base64.b64decode(r["snd"][str(clip["id"])])[:4] == b"OggS")
ok("and nothing of the owner", r["note"] == r["brain"] == "" and r["room"] is None)
s = json.loads(ask("/api/status")[1]); ok("the status says guest, without key or model", s.get("guest") and not {"key", "model", "models", "brains", "get"} & set(s))
ok("closed for guests: settings, key, family, throwing away, the lists", all(ask(p, {})[0] == 403 for p in ("/api/settings", "/api/key", "/api/family", "/api/flag", "/api/brain", "/api/feed", "/api/feed/file")) and all(ask(p)[0] == 404 for p in ("/lib.json", "/api/family", "/api/records", "/api/brain", "/api/feed", "/test.html", "/../.env", "/clips/../clips.json")))
ok("another website may not ask in his name", ask("/api/say", {"text": "x"}, Origin="https://example.com")[0] == 403)
bee, was = server.bee, server.brain.settings; server.brain.settings = lambda: {**was(), "model": server.brain.OFFLINE}
with bee.talk_of({}): one = bee.guest and bee.setting()["model"] != server.brain.OFFLINE
with bee.talk_of({}, True): two = bee.guest and bee.setting()["model"] == server.brain.OFFLINE
server.brain.settings = was; ok("a guest has Flash-Lite, a trusted one the brain that you chose, and both a talk of their own", one and two and not bee.guest and not bee.trusted)
server.door.give(True); s = json.loads(ask("/api/status")[1]); ok("for a while every option: the page is the owner's page", not s.get("guest") and {"key", "model", "models", "voice"} <= set(s))
ok("and every setting can be reached", [ask(p, {"model": "none"})[0] for p in ("/api/settings", "/api/key", "/api/flag")] == [400]*3 and all(ask(p)[0] == 200 for p in ("/api/family", "/api/brain", "/api/feed", "/api/records")))
bee.you.L, mine = [{"place": "name", "text": "My name is Zorb.", "when": "", "out": True}], bee.you.L; got = ask("/api/you"), ask("/api/you", {}); kept = [x["text"] for x in bee.you.L]; bee.you.L = mine
ok("what Static remembers about the owner stays closed, and 'Forget me' does not touch it", all(c == 200 and json.loads(b) == {"lines": []} for c, b, _ in got) and kept == ["My name is Zorb."])
ok("still nothing without the secret word, from another website, or of the talks", ask("/api/status", Cookie="")[0] == 403 and ask("/api/settings", {"model": "none"}, Cookie="")[0] == 403 and ask("/api/settings", {"model": "none"}, Origin="https://example.com")[0] == 403 and ask("/lib.json")[0] == ask("/test.html")[0] == 404)
server.door.halt = lambda: None; server.door.stop(); ok("the link is turned off: a guest is a guest again", not server.door.all() and ask("/api/settings", {"model": "none"})[0] == 403 and json.loads(ask("/api/status")[1]).get("guest"))
door.shutdown(); box.cleanup(); print("ALL GOOD" if not bad else f"{bad} WRONG"); sys.exit(bool(bad))
