# -*- coding: utf-8 -*-
# english_voice.py — RuscaEnglish 2.00.0 — GPL-3.0-or-later
#
# «Ripeti a voce»: il microfono (pw-record di PipeWire) e Vosk
# (ruscavosk-engine: software esterno, licenza Apache 2.0) con un modello
# inglese. Si dice la frase, Vosk scrive quello che ha sentito e
# RuscaEnglish lo confronta con la frase vera, come un dettato. Si ferma da
# sé quando la frase è finita (Vosk la chiude dopo una pausa), o dopo un
# tempo massimo, o quando si preme di nuovo il pulsante.
#
# L'audio non si salva: va da pw-record a Vosk e basta.
import os
import queue
import subprocess
import threading

from gi.repository import GLib

try:
    from . import rusca_vosk as vosk
except ImportError:
    import rusca_vosk as vosk

PW_RECORD = "/usr/bin/pw-record"
RATE = 16000
BLOCK = 3200                     # 100 ms a 16 kHz, 16 bit, mono
PARTIAL_EVERY = 2                # testo parziale ogni 200 ms
EN = "en"
_RAW = {}


class VoiceError(Exception):
    def __init__(self, key, detail=""):
        super().__init__(f"{key}: {detail}" if detail else key)
        self.key = key
        self.detail = detail


def _raw_args(binary):
    """Da PipeWire 1.6, con «-» pw-record scrive il formato AU se non c'è
    --raw; prima --raw non esisteva e «-» era già grezzo (come rusca_piper
    di RuscaMark). Si chiede a --help una volta sola."""
    if binary not in _RAW:
        try:
            out = subprocess.run([binary, "--help"], capture_output=True, text=True,
                                 timeout=5).stdout
        except (OSError, subprocess.SubprocessError):
            out = ""
        _RAW[binary] = ["--raw"] if "--raw" in out else []
    return _RAW[binary]


def english_models():
    """I modelli Vosk inglesi importati con RuscaModels, dal più grande."""
    return [p for p in vosk.find_models() if vosk.model_language(p) == EN]


def missing():
    """Cosa manca per ripetere a voce: None se c'è tutto, o la chiave del
    messaggio."""
    if not os.access(PW_RECORD, os.X_OK):
        return "err_no_mic_tool"
    if not vosk.find_library():
        return "err_no_vosk"
    if not english_models():
        return "err_no_vosk_en"
    return None


def joined(texts):
    return " ".join(" ".join(t for t in texts if t).split())


class Repeater:
    """Un ascolto alla volta. Le callback arrivano nel thread
    dell'interfaccia: on_partial(testo), on_done(error, testo)."""

    def __init__(self, on_partial, on_done):
        self.on_partial = on_partial
        self.on_done = on_done
        self._rec = None                 # (percorso del modello, Recognizer)
        self._mic = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._cancel = False
        self.thread = None

    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self, model, max_ms):
        if self.running:
            return
        self._stop.clear()
        self._cancel = False
        self.thread = threading.Thread(target=self._run, args=(model, max_ms), daemon=True)
        self.thread.start()

    def stop(self):
        """Fine della frase: si tiene quello che Vosk ha sentito."""
        self._stop.set()
        self._kill_mic()

    def cancel(self):
        """Si butta via tutto (cambio di frase, chiusura)."""
        self._cancel = True
        self.stop()

    def wait(self, timeout=None):
        if self.thread is not None:
            self.thread.join(timeout)

    def close(self):
        self.cancel()
        self.wait(3)
        if self._rec is not None:
            self._rec[1].close()
            self._rec = None

    # ── interni ──────────────────────────────────────────────────────────
    def _emit(self, fn, *args):
        GLib.idle_add(lambda: fn(*args) and False)

    def _recognizer(self, model):
        """Il modello resta caricato fra una frase e l'altra: caricarlo
        costa qualche secondo."""
        if self._rec is not None and self._rec[0] != model:
            self._rec[1].close()
            self._rec = None
        if self._rec is None:
            self._rec = (model, vosk.Recognizer(model))
        else:
            self._rec[1].reset()
        return self._rec[1]

    def _kill_mic(self):
        with self._lock:
            mic = self._mic
        if mic is not None:
            try:
                mic.terminate()
            except OSError:
                pass

    def _run(self, model, max_ms):
        texts, error, heard = [], None, 0
        try:
            rec = self._recognizer(model)
            with self._lock:
                if self._stop.is_set():
                    raise VoiceError("cancelled")
                self._mic = subprocess.Popen(
                    [PW_RECORD, *_raw_args(PW_RECORD), "--rate", str(RATE), "--channels", "1",
                     "--format", "s16", "-"],
                    stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            blocks = queue.Queue()
            mic = self._mic

            def read():
                try:
                    while True:
                        data = mic.stdout.read(BLOCK)
                        if not data:
                            break
                        blocks.put(data)
                finally:
                    blocks.put(None)
            threading.Thread(target=read, daemon=True).start()
            n = 0
            limit = max(1, int(max_ms) * RATE * 2 // 1000)
            while not self._stop.is_set():
                try:
                    data = blocks.get(timeout=0.5)
                except queue.Empty:
                    continue
                if data is None:
                    break
                heard += len(data)
                n += 1
                if rec.accept(data):
                    texts.append(rec.result().get("text", ""))
                    if joined(texts):               # una frase detta: basta
                        break
                elif n % PARTIAL_EVERY == 0:
                    self._emit(self.on_partial, joined(texts + [rec.partial()]))
                if heard >= limit:
                    break
            texts.append(rec.final_result().get("text", ""))
        except vosk.VoskError as e:
            error = VoiceError(e.key, e.detail)
        except VoiceError as e:
            error = e
        except OSError as e:
            error = VoiceError("err_mic", str(e))
        finally:
            self._kill_mic()
            with self._lock:
                mic, self._mic = self._mic, None
            if mic is not None:
                try:
                    mic.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    mic.kill()
                    mic.wait()
                if mic.stdout:
                    mic.stdout.close()
        if self._cancel:
            error = VoiceError("cancelled")
        if error is None and not joined(texts) and heard == 0:
            error = VoiceError("err_mic", "pw-record")
        self._emit(self.on_partial, "")
        self._emit(self.on_done, error, joined(texts) if error is None else "")
