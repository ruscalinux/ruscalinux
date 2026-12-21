# -*- coding: utf-8 -*-
# english_translate.py — RuscaEnglish 2.00.0 — GPL-3.0-or-later
#
# «Traduci la frase»: un modello linguistico locale (ruscallama-engine,
# cioè llama.cpp: software esterno, licenza MIT) traduce la frase nella
# lingua dell'interfaccia e spiega in una riga le espressioni di tutti i
# giorni e le forme ridotte del parlato (gonna, y'know), se ci sono.
#
# Privacy (specifiche, sezione 11.1): il server è quello di rusca_engine.py
# (copia identica), ascolta solo su 127.0.0.1 con una chiave casuale; il
# modello si sceglie nelle preferenze, e finché non lo si sceglie («Nessun
# modello») il server non parte.
import threading

try:
    from . import rusca_engine as engine
except ImportError:
    import rusca_engine as engine

APP_KEY = "ruscaenglish"
CONTEXT = 4096
MAX_TOKENS = 400
# I nomi inglesi delle lingue dell'interfaccia: il modello capisce meglio
# le istruzioni in inglese.
LANG_NAMES = {
    "en": "simple English", "it": "Italian", "zh_CN": "Simplified Chinese",
    "zh_TW": "Traditional Chinese", "es": "Spanish", "hi": "Hindi", "ar": "Arabic",
    "pt_BR": "Brazilian Portuguese", "pt_PT": "European Portuguese", "ru": "Russian",
    "ja": "Japanese", "de": "German", "fr": "French", "ko": "Korean", "id": "Indonesian",
    "tr": "Turkish", "pl": "Polish", "nl": "Dutch", "uk": "Ukrainian", "cs": "Czech",
    "vi": "Vietnamese", "sv": "Swedish", "ro": "Romanian", "hu": "Hungarian", "el": "Greek",
    "fi": "Finnish",
}
NOTE = "NOTE:"


def language_name(code):
    return LANG_NAMES.get(code) or LANG_NAMES.get(code.split("_")[0], "Italian")


def request(sentence, code, before="", after=""):
    """Il corpo della richiesta: la frase, con quella prima e quella dopo
    come contesto (solo per capire, non da tradurre)."""
    lang = language_name(code)
    explain = ("Rewrite it in simple, plain English." if code == "en"
               else f"Translate it into {lang}.")
    system = (
        "You help a learner who is studying spoken English with real videos. "
        f"You get one English sentence from a transcript or subtitles. {explain} "
        "Keep the meaning and the tone; do not add anything. "
        "Answer with the translation on the first line. "
        f"Then, only if the sentence has idioms, slang, phrasal verbs or reduced spoken forms "
        f"(gonna, wanna, y'know, kinda), add one line that starts with \"{NOTE}\" and explains "
        f"them briefly in {lang}. Otherwise write nothing else.")
    parts = []
    if before:
        parts.append(f"Previous sentence (context only): {before}")
    if after:
        parts.append(f"Next sentence (context only): {after}")
    parts.append(f"Sentence: {sentence}")
    return {"messages": [{"role": "system", "content": system},
                         {"role": "user", "content": "\n".join(parts)}],
            "temperature": 0.2, "max_tokens": MAX_TOKENS,
            "chat_template_kwargs": {"enable_thinking": False}}


def split_answer(text):
    """(traduzione, nota): la nota è la riga che comincia con NOTE:."""
    lines = [l.strip() for l in (text or "").strip().splitlines() if l.strip()]
    translation, notes = [], []
    for line in lines:
        bare = line.lstrip("*_ ")
        if bare.upper().startswith(NOTE):
            notes.append(bare[len(NOTE):].strip(" *_"))
        elif notes:
            notes.append(line)
        else:
            translation.append(line)
    return " ".join(translation).strip().strip('"“”'), " ".join(notes).strip()


def server_args(threads=None):
    return ["-c", CONTEXT, "-t", threads or engine.physical_cores(), "--parallel", 1,
            "--reasoning", "off"]


class Translator:
    """Il server parte alla prima traduzione e resta acceso finché la
    finestra è aperta. on_done(error, testo) arriva nel thread
    dell'interfaccia; l'errore è un engine.EngineError."""

    def __init__(self, on_log=None):
        self.engine = engine.Engine(APP_KEY, on_log=on_log)
        self.thread = None
        self._active = False

    @property
    def running(self):
        """Una richiesta in corso. Torna falso prima che on_done arrivi: dentro
        on_done si può già fare la richiesta successiva."""
        return self._active

    def translate(self, model, gpu, body, on_done):
        from gi.repository import GLib

        self._active = True

        def run():
            try:
                if self.engine.model != model and self.engine.running:
                    self.engine.stop(wait=True)
                if not self.engine.running:
                    self.engine.start(model, server_args(), gpu)
                if not self.engine.wait_ready():
                    raise engine.EngineError("err_engine_start")
                text, error = self.engine.chat(body, timeout=300), None
            except engine.EngineError as e:
                text, error = "", e
            except OSError as e:
                text, error = "", engine.EngineError("err_http", str(e))
            except Exception as e:                  # noqa: BLE001 — mai bloccati per sempre
                text, error = "", engine.EngineError("err_http", f"{type(e).__name__}: {e}")
            self._active = False
            GLib.idle_add(lambda: on_done(error, text) and False)
        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def close(self):
        self.engine.stop(wait=True)
