"""Offline ears: turns what you say into text on this laptop. The server starts it when needed and sends it one file name per line."""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import listen_local as l
def say(m, x):
    S, _ = m.transcribe(x, language="en", beam_size=1, vad_filter=True, condition_on_previous_text=False, without_timestamps=True, initial_prompt="Hey Static, how are you?")
    return " ".join(s.text.strip() for s in S if s.no_speech_prob < .7).strip()
try: m = l.model("ears-small.en", "cuda", "int8_float16"); say(m, np.zeros(16000, np.float32) + 1e-4*np.random.randn(16000).astype(np.float32))
except Exception: m = l.model("ears-small.en", "cpu", "int8")               # no free graphics card: slower, same result
print("ready", flush=True)
for line in sys.stdin:
    try: print(json.dumps({"text": say(m, l.sound(line.strip()))}), flush=True)
    except Exception as e: print(json.dumps({"error": f"{type(e).__name__}: {e}"[:200]}), flush=True)
