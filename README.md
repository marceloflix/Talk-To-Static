<p align="center">
  <img src=".github/images/static.webp" width="960" alt="Static, an old yellow table radio on a wooden table, talks">
</p>

<h1 align="center">Talk to Static</h1>

<p align="center">
  <b>You talk. An old yellow radio answers, with real clips from old radio shows.</b><br>
  No copied voices. Every word was really on the air, in the golden days of radio.
</p>

https://github.com/user-attachments/assets/a7a0f88b-bba7-41f5-bca4-e96ff5403f79

## How it works

<img src=".github/images/how.webp" width="980" alt="Before you talk: old radio shows are cut into short clips, only the clear ones pass, and they go into Static's crate. When you talk: Static picks what fits, and answers with old lines, or with new ones cut from single words.">

<p align="center"><sub>The brain is Google Gemini. Offline, for now, it is Qwen3.5 2B: a small model that runs on the laptop itself.</sub></p>

## What Static can do

<img src=".github/images/can.webp" width="980" alt="Plays old records: just say, play some music! Learns from you: more of this, never again. Fits in your pocket: one link, and it is on your phone.">

## Try it

<img src=".github/images/try.webp" width="980" alt="1. Start the server. 2. Bring your clips, they are not in here. 3. Paste a free key from Google Gemini. 4. Say hello: hold the big knob.">

```bash
git clone https://github.com/marceloflix/Talk-To-Static
cd Talk-To-Static
python3 server.py
```

All you need is Python. Then open **http://localhost:8765** and hold the big knob.

> [!NOTE]
> **The clips are not in here.** Without them, Static is a very handsome, very quiet radio. So feed it:

## Feed Static

<img src=".github/images/feed.webp" width="980" alt="1. Collect old shows in a folder called recordings. 2. Start the tool: python3 feed.py. 3. Static has new lines: only the clear ones stay.">

```bash
pip install faster-whisper
python3 feed.py recordings
```

```
recordings/
├── Jack Benny/        ← the folder name lights up in the station window
│   └── christmas.mp3
└── Suspense/
    └── episode 12.mp3
```

- **Half an hour of radio** takes about 5 minutes, and gives Static about 100 new sentences.
- **Real people,** like a speech? Add `--real`, and Static only uses their whole sentences.
- **You need** [ffmpeg](https://ffmpeg.org). The first time, the tool also downloads its ears (480 MB).
- **Old records?** `python3 tools/music.py` brings 35 of them (about 160 MB).
- **No shows yet?** Look at the [Internet Archive](https://archive.org/details/oldtimeradio).

<p align="center"><i>"Now don't say a word to anybody."</i></p>
