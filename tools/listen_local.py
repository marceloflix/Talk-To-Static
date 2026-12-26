"""First listening, on this laptop: writes down every word in every downloaded piece, with its time. Safe to stop and start again.
   .venv/bin/python tools/listen_local.py [folder] [minutes to run]      REST=0.5 rests half as long as it works, to keep the fan quiet
   EARS=cpu CORES=4 ... a second ear on the processor, next to the one on the graphics card (nearly as fast on this laptop): both take the show with the fewest hours so far (mix), and it lets go of its memory when Windows or another program needs it"""
import glob, json, os, subprocess, sys, time, numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
def libs():                                              # the graphics card libraries live inside .venv
    import ctypes, importlib.util
    for n in ("nvidia.cublas", "nvidia.cudnn", "nvidia.cublas.lib", "nvidia.cudnn.lib"):
        try: s = importlib.util.find_spec(n)
        except ModuleNotFoundError: continue
        for d in (s.submodule_search_locations or []) if s else []:
            for f in sorted(glob.glob(f"{d}/lib/*.so*") + glob.glob(f"{d}/*.so*")):
                try: ctypes.CDLL(f, mode=ctypes.RTLD_GLOBAL)
                except OSError: pass
def breaks(n): return 0 if os.path.exists(f"{ROOT}/workshop/fast") else n      # tools/work.sh fast: no breaks for the fan
def model(name="checker-turbo", device="cuda", kind="int8_float16"):
    libs(); from faster_whisper import WhisperModel; return WhisperModel(f"{ROOT}/models/{name}", device=device, compute_type=kind, cpu_threads=int(os.environ.get("CORES", 3)))
def best(name):
    """The graphics card when there is one that works, otherwise the processor: slower, same result"""
    if os.environ.get("EARS") != "cpu":
        try: m = model(name); list(m.transcribe(np.random.randn(16000).astype(np.float32)*1e-3, language="en")[0]); return m
        except Exception: pass
    return model(name, "cpu", "int8")
def sound(p):                                            # our own ffmpeg reads the file: the newest PyAV does not work with faster-whisper 1.2.1
    return np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",p,"-ac","1","-ar","16000","-f","s16le","-"],capture_output=True).stdout, np.int16).astype(np.float32)/32768
def hear(m, path, batch=6):
    from faster_whisper import BatchedInferencePipeline
    S, _ = BatchedInferencePipeline(m).transcribe(sound(path), language="en", batch_size=batch, beam_size=2, word_timestamps=True, vad_filter=True, condition_on_previous_text=False, vad_parameters=dict(min_silence_duration_ms=400, speech_pad_ms=250))
    return [(w.word.strip(), round(w.start, 3), round(w.end, 3), round(w.probability, 2)) for s in S if s.no_speech_prob < .7 for w in (s.words or [])]
def room():
    """Free memory of Windows itself in MB: other programs run on the same laptop"""
    try: return int(subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1KB)"], capture_output=True, text=True, timeout=30, cwd="/mnt/c").stdout)
    except Exception: return 9999
def free():
    """Free memory on this side (Linux) in MB. The second ear needs up to 3,300; without this look the system killed it (2026-12-26, three times, next to another session)"""
    return next(int(l.split()[1]) for l in open("/proc/meminfo") if l.startswith("MemAvailable"))//1024
def mix(J, heard):
    """The order: always the show with the fewest hours so far, so that the library never gets one-sided, also when the work stops halfway"""
    H, Q, out = {}, {}, []
    for j in J:
        H.setdefault(j["show"], 0)
        if heard(j): H[j["show"]] += j["secs"]
        else: Q.setdefault(j["show"], []).append(j)
    while Q:
        s = min(Q, key=lambda s: (H[s], s)); j = Q[s].pop(0); H[s] += j["secs"]; out.append(j)
        if not Q[s]: del Q[s]
    return out
def mine(f):
    """Two ears, one list: who writes his number here first gets the recording. The number of an ear that is gone does not count"""
    if os.path.exists(f):
        try:
            if "listen_local" in open(f"/proc/{open(f).read().strip() or 0}/cmdline").read(): return False
        except OSError: pass                               # that ear is gone
        try: os.unlink(f)
        except OSError: pass
    try: n = os.open(f, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(n, str(os.getpid()).encode()); os.close(n); return True
    except OSError: return False
if __name__ == "__main__":
    big = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/workshop/big"; stop = time.time() + 60*float(sys.argv[2]) if len(sys.argv) > 2 else 9e18
    J = json.load(open(f"{big}/jobs.json")); os.makedirs(f"{big}/words", exist_ok=True); os.makedirs(f"{big}/busy", exist_ok=True); order = mix(J, lambda j: os.path.exists(f"{big}/words/{j['id']}.json")); m = None; t = time.time(); secs = 0; idle = 0; rest = float(os.environ.get("REST", 0.4)); second = os.environ.get("EARS") == "cpu"; LOW = int(os.environ.get("LOW", 1200))
    if second:
        with open("/proc/self/oom_score_adj", "w") as f: f.write("600")      # when the memory is full anyway, this ear goes and not the work of somebody else
    while time.time() < stop:
        todo = [j for j in order if os.path.exists(f"{big}/{j['id']}.mp3") and not os.path.exists(f"{big}/words/{j['id']}.json")]
        if not todo:
            if sum(os.path.exists(f"{big}/{j['id']}.mp3") for j in J) >= len(J) or idle > 20: break
            idle += 1; time.sleep(15); continue          # wait for the download
        if second and len(todo) < 2: break                 # the last one is for the other ear
        if second and room() < LOW: subprocess.run([sys.executable, f"{ROOT}/tools/free_memory.py"], stdout=subprocess.DEVNULL); time.sleep(15)      # first give back what Linux only keeps as a copy (1.2 GB on 2026-12-26)
        if second and room() < LOW: m = None; print("Windows needs its memory, the second ear waits", flush=True); time.sleep(120); continue
        if second and free() < (900 if m else 4000): m = None; print("other programs need the memory, the second ear waits", flush=True); time.sleep(120); continue
        j = next((j for j in todo if mine(f"{big}/busy/{j['id']}")), None)
        if not j: break                                    # the other ear has the last ones
        idle = 0; m = m or (model("checker-turbo", "cpu", "int8") if second else model()); p = f"{big}/words/{j['id']}.json"
        go = time.time()
        try: W = hear(m, f"{big}/{j['id']}.mp3")
        except Exception as e:
            if "memory" in str(e).lower(): print("no room on the graphics card, trying again in a minute", flush=True); m = None; time.sleep(60); continue      # never write a show off for that
            print("problem with", j["show"], j["id"], str(e)[:120], flush=True); W = []
        f = f"{p}.{os.getpid()}"; json.dump(W, open(f, "w")); os.replace(f, p); os.unlink(f"{big}/busy/{j['id']}"); secs += j["secs"]; done = len(os.listdir(f"{big}/words"))
        print(f"{done} of {len(J)}  {secs/3600:.1f} hours heard, {secs/max(1,time.time()-t):.0f} times faster than real life  ({j['show']})", flush=True); time.sleep(breaks(rest)*(time.time()-go))
    print("LISTENING FINISHED", flush=True)
