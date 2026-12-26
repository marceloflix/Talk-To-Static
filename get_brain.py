"""The offline brains, brought by a button in Set up: a model, the program that runs it (llama.cpp) and the search by meaning.
Only these exact files, tried out with Static, and each one is compared with its fingerprint before it is used. When the internet stops, the next try goes on where it was"""
import hashlib, http.client, os, platform, shutil, tarfile, threading, urllib.request, zipfile
import local_brain
HUB, RUN = "https://huggingface.co/%s/resolve/%s/%s", "https://github.com/ggml-org/llama.cpp/releases/download/b13672/%s"
FILES = {      # where from, how many bytes, the fingerprint (sha256)
    "qwen": (HUB % ("unsloth/Qwen3.5-2B-GGUF", "f6d5376be1edb4d416d56da11e5397a961aca8ae", "Qwen3.5-2B-Q4_K_M.gguf"), 1280835840, "aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223"),
    "gemma": (HUB % ("unsloth/gemma-4-E2B-it-qat-GGUF", "66a399f68ddd113b06dff02fca9523e55465d11d", "gemma-4-E2B-it-qat-UD-Q2_K_XL.gguf"), 2186186784, "0a5bbc20f91f92da96ab4870fa71b356c45b8500a7b8b9c3e0eb48359b72da28"),
    "meaning": (HUB % ("ggml-org/embeddinggemma-300M-GGUF", "0f741b5a6585bd53aeb15cd1372c56f2a0f65e12", "embeddinggemma-300M-Q8_0.gguf"), 333590944, "b5ce9d77a3fc4b3b39ccb5643c36777911cc4eb46a66962eadfa3f5f60490d63")}
ENGINES = {      # the program, for every kind of computer. Vulkan works with nearly every graphics card, and without one the processor does it
    "Darwin arm": [("llama-b13672-bin-macos-arm64.tar.gz", 17906617, "12d10f66f24bdf499e1debd83312d6fd920d5d0b6cedbcf37928215218fb4bae")],
    "Linux": [("llama-b13672-bin-ubuntu-vulkan-x64.tar.gz", 29504826, "0555c3665d14186b301325e0c02ac7d9a579300b8ad8f0c856287fbbe8acf825")],
    "Linux arm": [("llama-b13672-bin-ubuntu-arm64.tar.gz", 20252308, "33cde08d59350f034a5b658cca8e19dff70105504cccad84066d3c8ca6a1330a")],
    "Windows": [("llama-b13672-bin-win-vulkan-x64.zip", 31162485, "21b14ab210f4557712955cea057d70498baff7a7be39d0bd9b971ea6e49ab41c")],
    "Windows arm": [("llama-b13672-bin-win-cpu-arm64.zip", 15593603, "dedfb59848d4830190a655669e3d91810bafd6d04e9c2c30766faa2995ccab84")],
    "WSL": [("cudart-llama-b13672-bin-ubuntu-cuda-12.8-x64.tar.gz", 594379621, "5c2abf4a8d9ea8d6ba024cd83b43d52460e451cd2db28d600c1138ae676a55c8"), ("llama-b13672-bin-ubuntu-cuda-12.8-x64.tar.gz", 255020698, "4928ade615afd9deae4fd56cf16e8ef476f9c6dfecaa9fd47966d7317c4ff18d")]}      # Linux inside Windows sees an NVIDIA card only this way


def computer():
    s, m = platform.system(), platform.machine().lower()
    if s == "Linux" and m in ("x86_64", "amd64") and "microsoft" in platform.release().lower() and shutil.which("nvidia-smi"): return "WSL"
    return s + (" arm" if m in ("arm64", "aarch64") else "" if m in ("x86_64", "amd64") and s != "Darwin" else " " + m)


def needs(name):
    """-> what is still missing for this brain: [(address, bytes, fingerprint, where it goes)]. The brain itself comes last: when it is there, everything is there. None: there is no program for this kind of computer"""
    B = local_brain; L = []
    if not B.brain.program():
        if computer() not in ENGINES: return None
        L += [(RUN % f, n, h, f"{B.DIR}/brain/bin/{'cuda' if f.startswith('cudart') else 'engine'}") for f, n, h in ENGINES[computer()]]
    if (L or name not in B.names()) and not B.meaning.file(): L.append((*FILES["meaning"], f"{B.DIR}/{B.meaning.files[0]}"))
    if name not in B.names(): L.append((*FILES[name], f"{B.DIR}/{B.BRAINS[name]}"))
    return L


def gb(name): L = needs(name); return None if L is None else max(.1, round(sum(x[1] for x in L)/1e9, 1)) if L else 0


def fingerprint(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20): h.update(b)
    return h.hexdigest()


class Stopped(Exception): pass
class Fetch:
    """One download at a time, in the background"""
    def __init__(self, arrived): self.arrived, self.name, self.got, self.all, self.error, self.halt, self.lock = arrived, "", 0, 0, "", threading.Event(), threading.Lock()
    def status(self): return {"name": self.name, "part": int(100*self.got/self.all) if self.all else 0, "gb": round(self.all/1e9, 1), "error": self.error}
    def stop(self): self.halt.set()

    def start(self, name):
        with self.lock:
            if name not in local_brain.BRAINS: raise ValueError("I don't know that brain.")
            if self.name: raise ValueError("One at a time, the other brain is still coming.")
            L = needs(name)
            if L is None: raise ValueError("There is no offline brain for this kind of computer.")
            os.makedirs(f"{local_brain.DIR}/brain/bin", exist_ok=True); self.all = sum(x[1] for x in L)
            if shutil.disk_usage(local_brain.DIR).free < self.all*1.5 + 1e9: raise ValueError(f"The disk is too full. This needs {self.all*1.5/1e9 + 1:.0f} GB of room.")
            self.name, self.got, self.error = name, 0, ""; self.halt.clear(); threading.Thread(target=self.run, args=(name, L), daemon=True).start()

    def run(self, name, L):
        try:
            before = 0
            for x in L: self.one(*x, before); before += x[1]
            self.go_on(); self.arrived(name)
        except Stopped: pass
        except ValueError as e: self.error = str(e)
        except Exception as e: self.error = "The internet stopped. Press Download again, it goes on where it was."; print("download:", repr(e)[:200], flush=True)
        finally: self.name = ""

    def go_on(self):
        if self.halt.is_set(): raise Stopped

    def one(self, url, size, sha, to, before):
        part, tries = to + ".part", 0; os.makedirs(os.path.dirname(to), exist_ok=True); have = lambda: os.path.getsize(part) if os.path.exists(part) else 0
        while (was := have()) < size:
            self.got = before + was; self.go_on(); wrong = OSError("nothing came")
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"Range": f"bytes={was}-"} if was else {}), timeout=30) as r, open(part, "ab" if r.status == 206 else "wb") as f:
                    while b := r.read(1 << 18):
                        self.go_on(); f.write(b); self.got = before + f.tell()
                        if f.tell() > size: break        # more than it should be: the fingerprint says no
            except (OSError, http.client.HTTPException) as e: wrong = e
            if have() < size:                            # it broke off: go on, but not for ever
                tries = 0 if have() > was else tries + 1
                if tries > 3: raise wrong
                self.halt.wait(1 + 3*tries)
        self.got = before + size
        if have() != size or fingerprint(part) != sha: os.unlink(part); raise ValueError("What came in was not the right file, so I threw it away. Try again.")
        self.go_on()
        if not url.endswith((".gz", ".zip")): return os.replace(part, to)
        new = f"{local_brain.DIR}/brain/unpacking"; shutil.rmtree(new, True)
        if url.endswith(".zip"):
            with zipfile.ZipFile(part) as z: z.extractall(new)
        else:
            with tarfile.open(part) as z: z.extractall(new, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
        self.go_on(); shutil.rmtree(to, True); os.replace(new, to); os.unlink(part)
