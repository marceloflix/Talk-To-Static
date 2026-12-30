<p align="center">
  <img src=".github/images/static.webp" width="960" alt="Static, an old yellow table radio on a wooden table, talks">
</p>

<h1 align="center">Talk to Static</h1>

<p align="center">
  <b>You talk. An old yellow radio answers, with real clips from old radio shows.</b><br>
  No copied voices. The clips were really on the air, in the golden days of radio.
</p>

https://github.com/user-attachments/assets/477090de-e034-4e10-80fa-1a01fd6a3449

## How it works

<img src=".github/images/how.webp" width="980" alt="Before you talk: old radio shows are cut into short clips, only the clear ones pass, and they go into Static's crate. When you talk: Static picks what fits, and answers with old lines, or with new ones cut from single words.">

<img src=".github/images/brains.webp" width="980" alt="Pick a brain. Gemini: online, with a free API key. Qwen 3.5: offline, 1.6 GB. Gemma 4: offline, 2.5 GB.">

## What Static can do

<img src=".github/images/can.webp" width="980" alt="Plays old records: just say, play some music! Learns from you: more of this, never again. Fits in your pocket: one link, and it is on your phone.">

<img src=".github/images/standin.webp" width="980" alt="A word is missing? I like, from Burns and Allen, pizza, from the stand-in voice, very much, from X Minus One. And buttons and switches can click like a real radio.">

- **Remembers you:** your name, your job, your dog. One click on **Forget me**, and it's gone.
- **Shows its sources:** rest the mouse on a sentence, and a small paper tag names the show, the episode and the year, often with a link to Wikipedia.
- **Stand-in voice:** works offline, and has its own switch. Needs a C compiler, like `gcc`.
- **Knows the time of day:** say "good night" and see.

## Try it

<img src=".github/images/try.webp" width="980" alt="1. Start the server. 2. Feed Static a folder of old shows. 3. Pick a brain: a free key, or offline. 4. Say hello: hold the big knob.">

```bash
git clone https://github.com/marceloflix/Talk-To-Static
cd Talk-To-Static
python3 server.py
```

All you need is Python. Open **http://localhost:8765** and click **Set up**. Under **Which brain** you choose:

- **Online:** paste a free [Gemini API key](https://aistudio.google.com/apikey).
- **Offline:** pick Qwen or Gemma and press **Download**. Only once, then Static thinks without the internet.

> [!NOTE]
> **The clips are not in here.** Without them, Static is a very handsome, very quiet radio. So feed it:

## Feed Static

<img src=".github/images/feed.webp" width="980" alt="1. Collect old shows, one folder per show. 2. Choose the folder in Set up, Feed Static. 3. Static has new lines: only the clear ones stay.">

In **Set up**, under **Feed Static**, choose a folder with recordings. That's all: Static listens, cuts, checks, and starts using the new lines by itself.

```
Jack Benny/        ← the folder name lights up in the station window
├── christmas.mp3
└── the violin.mp3
```

- **Half an hour of radio** takes about 5 minutes, and gives Static about 100 new sentences.
- **The first time** takes longer: Static gets its tools and its ears (about 700 MB).
- **Real people,** like a speech? Put them in a folder called `Real people`, and Static only uses their whole sentences.
- **Rather type?** Put the shows in a folder called `recordings` and start `python3 feed.py`.
- **Old records?** `python3 tools/music.py` brings 35 of them (about 160 MB).
- **No shows yet?** Look at the [Internet Archive](https://archive.org/details/oldtimeradio).

<p align="center"><i>"Now don't say a word to anybody."</i></p>
