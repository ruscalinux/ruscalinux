# -*- coding: utf-8 -*-
# models_store.py — RuscaModels 2.00.0 — GPL-3.0-or-later
#
# Il lavoro di RuscaModels senza interfaccia (si prova da solo): che cosa c'è
# nelle cartelle dei modelli, che cosa si può importare in ogni tipo, la copia
# dei file (anche di molti gigabyte) con l'avanzamento e l'interruzione, e
# l'estrazione degli zip dei modelli Vosk. Le cartelle sono quelle di
# rusca_models.py, comune a tutte le app.
import os
import shutil
import threading
import zipfile

try:
    from . import rusca_models as models
except ImportError:
    import rusca_models as models

CHUNK = 8 * 1024 * 1024
PART = ".part"

# Dove si trovano i file (le pagine si aprono nel browser: RuscaModels non
# scarica). Per ogni tipo: (titolo, chiave della descrizione, indirizzo).
GUIDES = {
    "embedding": (("Hugging Face — GGUF", "guide_embedding", "https://huggingface.co/models?library=gguf"),),
    "lora": (("Hugging Face", "guide_lora", "https://huggingface.co/models"),),
    "llm": (("Hugging Face — GGUF", "guide_llm", "https://huggingface.co/models?library=gguf"),),
    "whisper": (("whisper.cpp — ggml", "guide_whisper",
                 "https://huggingface.co/ggerganov/whisper.cpp/tree/main"),
                ("Silero VAD", "guide_vad", "https://huggingface.co/ggml-org/whisper-vad")),
    "vosk": (("Vosk", "guide_vosk", "https://alphacephei.com/vosk/models"),),
    "piper": (("Piper", "guide_piper", "https://huggingface.co/rhasspy/piper-voices/tree/main"),),
    "tts": (("Qwen3-TTS", "guide_tts",
             "https://huggingface.co/ggml-org/Qwen3-TTS-12Hz-1.7B-Base-GGUF"),),
}
# Modelli per immagini e video consigliati, con i file da mettere insieme in
# una cartella (pagine della documentazione di stable-diffusion.cpp). I ruoli
# sono quelli di file_role() di rusca_diffusion.py: il test di RuscaLLama
# controlla che questi nomi diano un modello completo.
DIFFUSION_GUIDE = (
    {"name": 'ERNIE-Image-Turbo', "desc": 'img_guide_ernie', "video": False, "files": (
        ("model", "ERNIE-Image-Turbo-Q4_K_M.gguf",
         "https://huggingface.co/unsloth/ERNIE-Image-Turbo-GGUF/tree/main"),
        ("llm", "Ministral-3-3B-Instruct-2512-Q8_0.gguf",
         "https://huggingface.co/unsloth/Ministral-3-3B-Instruct-2512-GGUF/tree/"
         "main"),
        ("vae", "vae/*.safetensors",
         "https://huggingface.co/Comfy-Org/ERNIE-Image/tree/main/vae"))},
    {"name": 'Z-Image-Turbo', "desc": 'img_guide_zimage', "video": False, "files": (
        ("model", "z_image_turbo-Q4_0.gguf",
         "https://huggingface.co/leejet/Z-Image-Turbo-GGUF/tree/main"),
        ("llm", "Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
         "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/tree/main"),
        ("vae", "ae.safetensors",
         "https://huggingface.co/Comfy-Org/z_image_turbo/tree/main/split_files/"
         "vae"))},
    {"name": 'Wan2.2-TI2V-5B', "desc": 'vid_guide_wan22', "video": True, "files": (
        ("model", "Wan2.2-TI2V-5B-Q5_K_M.gguf",
         "https://huggingface.co/QuantStack/Wan2.2-TI2V-5B-GGUF/tree/main"),
        ("t5xxl", "umt5-xxl-encoder-Q8_0.gguf",
         "https://huggingface.co/city96/umt5-xxl-encoder-gguf/tree/main"),
        ("vae", "wan2.2_vae.safetensors",
         "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/tree/main/"
         "split_files/vae"))},
    {"name": 'Wan2.1-T2V-1.3B', "desc": 'vid_guide_wan21', "video": True, "files": (
        ("model", "wan2.1_t2v_1.3B_fp16.safetensors",
         "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/tree/main/"
         "split_files/diffusion_models"),
        ("t5xxl", "umt5-xxl-encoder-Q8_0.gguf",
         "https://huggingface.co/city96/umt5-xxl-encoder-gguf/tree/main"),
        ("vae", "wan_2.1_vae.safetensors",
         "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/tree/main/"
         "split_files/vae"))},
)

# Che cosa si importa in ogni tipo: estensioni dei file e se si accettano
# cartelle intere.
RULES = {
    "embedding": {"ext": (".gguf",), "folder": False},
    "lora": {"ext": (".gguf", ".safetensors"), "folder": False},
    "llm": {"ext": (".gguf",), "folder": False},
    "whisper": {"ext": (".bin",), "folder": False},
    "vosk": {"ext": (".zip",), "folder": True},
    "piper": {"ext": (".onnx",), "folder": False},
    "tts": {"ext": (".gguf",), "folder": False},
    "diffusion": {"ext": (".safetensors", ".sft", ".gguf", ".ckpt"), "folder": True},
}
# File che accompagnano una voce Piper e non si mostrano da soli.
PIPER_SIDECARS = (".onnx.json", ".MODEL_CARD")


class ImportError_(Exception):
    """Un file che non si può importare: key è la chiave del messaggio."""

    def __init__(self, key, name=""):
        super().__init__(f"{key}: {name}")
        self.key = key
        self.name = name


# ── che cosa c'è ──────────────────────────────────────────────────────────
def is_vosk_model(path):
    return os.path.isfile(os.path.join(path, "am", "final.mdl")) and \
        os.path.isdir(os.path.join(path, "conf"))


def _hidden(name):
    return name.startswith(".") or name.endswith(PART)


def size_of(path):
    if os.path.isfile(path):
        try:
            return os.path.getsize(path)
        except OSError:
            return 0
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def note(kind, path):
    """Che cosa dire di un elemento: None se va bene, altrimenti la chiave di
    una nota («incompleto», «non riconosciuto», «proiettore visivo»…)."""
    name = os.path.basename(path)
    low = name.lower()
    if os.path.isdir(path):
        if kind == "vosk":
            return None if is_vosk_model(path) else "note_not_vosk"
        if kind in ("llm", "diffusion", "tts"):
            return None
        return "note_unknown"
    if kind == "piper":
        if not low.endswith(".onnx"):
            return "note_unknown"
        return None if os.path.isfile(path + ".json") else "note_no_json"
    if kind == "whisper" and "silero" in low:
        return "note_vad"
    if kind in ("llm", "tts") and low.startswith("mmproj"):
        return "note_mmproj"
    if not low.endswith(RULES[kind]["ext"]):
        return "note_unknown"
    return None


def entries(kind):
    """Gli elementi di un tipo, cartella per cartella: dicts con path, name,
    size, where («system», «user», «linked») e note."""
    found, seen = [], set()
    places = [(d, "system") for d in models.system_dirs(kind)]
    places += [(d, "user") for d in models.dirs(kind)[len(models.system_dirs(kind)):]]
    if kind in models.LINKABLE:
        places += [(d, "linked") for d in models.linked(kind)]
    for d, where in places:
        try:
            names = sorted(os.listdir(d), key=str.lower)
        except OSError:
            continue
        for name in names:
            path = os.path.join(d, name)
            real = os.path.realpath(path)
            if _hidden(name) or real in seen:
                continue
            if kind == "piper" and name.endswith(PIPER_SIDECARS):
                continue
            seen.add(real)
            found.append({"path": path, "name": name, "size": size_of(path),
                          "where": where, "note": note(kind, path)})
    return found


def free_space(kind):
    try:
        st = os.statvfs(models.ensure_user_dir(kind))
        return st.f_bavail * st.f_frsize
    except OSError:
        return 0


# ── che cosa si importa ───────────────────────────────────────────────────
def unique_name(folder, name):
    """name, o «name (2)», «name (3)»… se c'è già: non si sovrascrive mai."""
    if not os.path.lexists(os.path.join(folder, name)):
        return name
    stem, ext = name, ""
    for e in (".onnx", ".tar.gz") + tuple(RULES["diffusion"]["ext"]) + (".bin", ".zip"):
        if name.lower().endswith(e):
            stem, ext = name[:-len(e)], name[-len(e):]
            break
    else:
        stem, ext = os.path.splitext(name)
    n = 2
    while os.path.lexists(os.path.join(folder, f"{stem} ({n}){ext}")):
        n += 1
    return f"{stem} ({n}){ext}"


def plan(kind, paths, folder_name=None):
    """Dai file scelti dall'utente ai lavori di copia. Solleva ImportError_
    con la chiave del messaggio se qualcosa non va: niente si copia finché
    tutto non è a posto. folder_name: per i modelli per immagini in più file,
    il nome della cartella da creare (altrimenti quello del file più grande)."""
    rules = RULES[kind]
    dest_dir = models.user_dir(kind)
    jobs = []
    paths = [os.path.abspath(p) for p in paths]
    if not paths:
        return jobs
    for p in paths:
        name = os.path.basename(p.rstrip(os.sep))
        if os.path.isdir(p):
            if not rules["folder"]:
                raise ImportError_("err_no_folders", name)
            if kind == "vosk" and not is_vosk_model(p):
                raise ImportError_("err_not_vosk", name)
        elif not os.path.isfile(p):
            raise ImportError_("err_missing", name)
        elif not name.lower().endswith(rules["ext"]):
            raise ImportError_("err_wrong_type", name)
        elif kind == "piper" and not os.path.isfile(p + ".json"):
            raise ImportError_("err_voice_json", name + ".json")
        if os.path.realpath(os.path.dirname(p)) == os.path.realpath(dest_dir):
            raise ImportError_("err_already_here", name)
    files = [p for p in paths if os.path.isfile(p)]
    # Immagini e video: più file scelti insieme sono un modello in più file
    # (modello, codificatore di testo, VAE): vanno in una cartella loro.
    if kind == "diffusion" and len(files) > 1:
        main = max(files, key=size_of)
        base = folder_name or os.path.splitext(os.path.basename(main))[0]
        sub = unique_name(dest_dir, base)
        for p in files:
            jobs.append({"src": p, "dest": os.path.join(dest_dir, sub, os.path.basename(p)),
                         "type": "file", "extras": []})
        files = []
    taken = set()
    for p in paths:
        if p not in files and os.path.isfile(p):
            continue
        name = os.path.basename(p.rstrip(os.sep))
        if kind == "vosk" and p.lower().endswith(".zip"):
            jobs.append({"src": p, "dest": dest_dir, "type": "zip", "extras": []})
            continue
        new = unique_name(dest_dir, name)
        while new in taken:
            new = unique_name(dest_dir, f"_{new}")
        taken.add(new)
        dest = os.path.join(dest_dir, new)
        extras = []
        if kind == "piper":
            extras.append((p + ".json", dest + ".json"))
            card = os.path.join(os.path.dirname(p), "MODEL_CARD")
            if os.path.isfile(card):
                extras.append((card, dest[:-len(".onnx")] + ".MODEL_CARD"))
        jobs.append({"src": p, "dest": dest, "type": "dir" if os.path.isdir(p) else "file",
                     "extras": extras})
    return jobs


def job_size(job):
    if job["type"] == "zip":
        try:
            with zipfile.ZipFile(job["src"]) as z:
                return sum(i.file_size for i in z.infolist())
        except (OSError, zipfile.BadZipFile):
            return 0
    return size_of(job["src"]) + sum(size_of(s) for s, _d in job["extras"])


# ── la copia ──────────────────────────────────────────────────────────────
class Cancelled(Exception):
    pass


class Importer:
    """Copia i lavori di plan() in un thread. on_progress(fatti, totale, nome)
    e on_done(errore, destinazioni) sono chiamate dal thread: chi ha
    un'interfaccia le riporta nel suo ciclo (GLib.idle_add). Ogni file si
    scrive come «nome.part» e si rinomina alla fine: un modello a metà non
    compare mai nelle app."""

    def __init__(self, jobs, on_progress, on_done):
        self.jobs = jobs
        self.on_progress = on_progress
        self.on_done = on_done
        self._cancel = threading.Event()
        self.thread = None
        self.done = 0
        self.total = 0
        self.error_name = ""

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def cancel(self):
        self._cancel.set()

    def _run(self):
        written, error = [], None
        try:
            self.total = sum(job_size(j) for j in self.jobs) or 1
            for job in self.jobs:
                name = os.path.basename(job["src"].rstrip(os.sep))
                if job["type"] == "zip":
                    written.append(self._unzip(job["src"], job["dest"], name))
                elif job["type"] == "dir":
                    written.append(self._copy_dir(job["src"], job["dest"], name))
                else:
                    os.makedirs(os.path.dirname(job["dest"]), exist_ok=True)
                    self._copy_file(job["src"], job["dest"], name)
                    written.append(job["dest"])
                for src, dest in job["extras"]:
                    self._copy_file(src, dest, name)
        except Cancelled:
            error = "cancelled"
        except ImportError_ as e:
            error = e.key
            self.error_name = e.name
        except OSError as e:
            error = str(e)
        if error:
            for path in written:              # niente modelli a metà
                _remove(path)
        self.on_done(error, [] if error else written)

    def _tick(self, n, name):
        if self._cancel.is_set():
            raise Cancelled()
        self.done += n
        self.on_progress(self.done, self.total, name)

    def _copy_file(self, src, dest, name):
        part = dest + PART
        try:
            with open(src, "rb") as fi, open(part, "wb") as fo:
                while True:
                    buf = fi.read(CHUNK)
                    if not buf:
                        break
                    fo.write(buf)
                    self._tick(len(buf), name)
            shutil.copystat(src, part)
            os.replace(part, dest)
        except BaseException:
            _remove(part)
            raise

    def _copy_dir(self, src, dest, name):
        tmp = os.path.join(os.path.dirname(dest), "." + os.path.basename(dest) + PART)
        try:
            for root, dirs, files in os.walk(src):
                rel = os.path.relpath(root, src)
                os.makedirs(os.path.join(tmp, rel), exist_ok=True)
                dirs.sort()
                for f in sorted(files):
                    self._copy_file(os.path.join(root, f), os.path.join(tmp, rel, f), name)
            os.rename(tmp, dest)
            return dest
        except BaseException:
            _remove(tmp)
            raise

    def _unzip(self, src, dest_dir, name):
        """Estrae lo zip di un modello Vosk e tiene la cartella del modello
        (quella con am/final.mdl), con il suo nome."""
        os.makedirs(dest_dir, exist_ok=True)
        tmp = os.path.join(dest_dir, "." + name + PART)
        _remove(tmp)
        try:
            with zipfile.ZipFile(src) as z:
                root = os.path.realpath(tmp)
                for info in z.infolist():
                    target = os.path.realpath(os.path.join(tmp, info.filename))
                    if not target.startswith(root + os.sep):
                        raise ImportError_("err_bad_zip", name)      # percorsi fuori
                    if info.is_dir():
                        os.makedirs(target, exist_ok=True)
                        continue
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with z.open(info) as fi, open(target, "wb") as fo:
                        while True:
                            buf = fi.read(CHUNK)
                            if not buf:
                                break
                            fo.write(buf)
                            self._tick(len(buf), name)
            model = None
            for r, _dirs, _files in os.walk(tmp):
                if is_vosk_model(r):
                    model = r
                    break
            if model is None:
                raise ImportError_("err_not_vosk", name)
            base = os.path.basename(model) if model != tmp else os.path.splitext(name)[0]
            dest = os.path.join(dest_dir, unique_name(dest_dir, base))
            os.rename(model, dest)
            return dest
        except zipfile.BadZipFile:
            raise ImportError_("err_bad_zip", name)
        finally:
            _remove(tmp)


def _remove(path):
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        elif os.path.lexists(path):
            os.remove(path)
    except OSError:
        pass


def companions(kind, path):
    """I file che vanno via insieme a un elemento (la descrizione e la scheda
    di una voce Piper)."""
    if kind != "piper" or not path.endswith(".onnx"):
        return []
    return [p for p in (path + ".json", path[:-5] + ".MODEL_CARD") if os.path.exists(p)]
