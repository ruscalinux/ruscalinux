# -*- coding: utf-8 -*-
# stanza_voice.py — RuscaEnglish 2.00.0 — GPL-3.0-or-later
#
# «La stanza»: le voci dei personaggi. Piper (ruscapiper-engine, software
# esterno, licenza GPL-3.0) dice le battute; si scrive un WAV solo per tutta
# la scena, con una pausa fra le battute, e si tengono i tempi di ogni
# battuta: così la scena si ascolta frase per frase nella pagina
# dell'ascolto, senza trascriverla.
#
# Si parla con ruscapiper-stream con lo stesso protocollo di rusca_piper.py
# di RuscaMark e RuscaLLisse (il test lo confronta): qui basta l'audio, senza
# riproduzione, fonemi né Markdown, quindi non si copia quel modulo (che
# porterebbe con sé speech_text.py e rusca_markdown.py).
import array
import json
import os
import struct
import subprocess
import threading
import wave

from gi.repository import GLib

try:
    from . import rusca_models as models
except ImportError:
    import rusca_models as models

STREAM = os.environ.get("RUSCAPIPER_STREAM", "/usr/lib/ruscapiper-engine/ruscapiper-stream")
VOICE_DIRS = models.dirs("piper")
FLAG_LAST, FLAG_ERROR = 1, 2
HEADER = struct.Struct("<4s6I")          # "RPSC" id flags frequenza campioni fonemi allineamenti
RATE = 22050
GAP_MS = 1100                # pausa fra due battute: più di JOIN_GAP_MS, così due
                             # battute di personaggi diversi non si uniscono in una frase
LEAD_MS = 300                # silenzio all'inizio


class PiperError(Exception):
    def __init__(self, key, detail=""):
        super().__init__(f"{key}: {detail}" if detail else key)
        self.key = key
        self.detail = detail


def available():
    """C'è ruscapiper-engine?"""
    return os.access(STREAM, os.X_OK)


def _language(onnx):
    try:
        with open(onnx + ".json", encoding="utf-8") as f:
            lang = json.load(f).get("language") or {}
        return (lang.get("family") or lang.get("code") or "").split("_")[0]
    except (OSError, ValueError, AttributeError):
        return ""


def english_voices():
    """Le voci Piper inglesi importate con RuscaModels (un .onnx con accanto
    il suo .onnx.json)."""
    out = []
    for d in tuple(VOICE_DIRS):
        if not os.path.isdir(d):
            continue
        for root, _dirs, files in os.walk(d):
            for name in sorted(files):
                p = os.path.join(root, name)
                if (name.endswith(".onnx") and os.path.isfile(p + ".json") and p not in out
                        and (name.startswith("en_") or _language(p) == "en")):
                    out.append(p)
    return out


def _read_exact(f, n):
    data = b""
    while len(data) < n:
        part = f.read(n - len(data))
        if not part:
            raise EOFError("ruscapiper-stream si è fermato")
        data += part
    return data


class StreamVoice:
    """Una voce caricata in ruscapiper-stream: una battuta → audio a 16 bit."""

    def __init__(self, onnx):
        self.rate = 22050
        try:
            with open(onnx + ".json", encoding="utf-8") as f:
                self.rate = int(json.load(f)["audio"]["sample_rate"])
        except (OSError, ValueError, KeyError, TypeError):
            pass
        self.proc = subprocess.Popen([STREAM, "--voice", onnx], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        magic, _version = struct.unpack("<4sI", _read_exact(self.proc.stdout, 8))
        if magic != b"RPS1":
            self.close()
            raise PiperError("err_piper", "ruscapiper-stream")
        self._id = 0

    def synthesize(self, text, length_scale=1.0):
        self._id += 1
        clean = " ".join(text.replace("\t", " ").split())
        self.proc.stdin.write(f"{self._id}\t{length_scale:.3f}\t{clean}\n".encode("utf-8"))
        self.proc.stdin.flush()
        pcm = []
        while True:
            magic, _cid, flags, rate, n_s, n_ph, n_al = HEADER.unpack(
                _read_exact(self.proc.stdout, HEADER.size))
            if magic != b"RPSC":
                raise PiperError("err_piper", "ruscapiper-stream")
            pcm.append(_read_exact(self.proc.stdout, n_s * 2))
            _read_exact(self.proc.stdout, (n_ph + n_al) * 4)      # fonemi: non servono
            if rate:
                self.rate = rate
            if flags & FLAG_ERROR:
                raise PiperError("err_piper", clean[:80])
            if flags & FLAG_LAST:
                return b"".join(pcm)

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()
            self.proc.wait()


def assign(chars, voices):
    """id del personaggio → voce: la prima delle preferite che c'è, diversa
    da quelle già prese se possibile; altrimenti la prima voce libera, o la
    prima in assoluto."""
    out, taken = {}, set()
    for c in chars:
        names = {v: os.path.basename(v) for v in voices}
        pick = None
        for want in c.get("voices", []):
            for v in voices:
                if want in names[v] and v not in taken:
                    pick = v
                    break
            if pick:
                break
        if pick is None:
            free = [v for v in voices if v not in taken]
            pick = (free or voices or [None])[0]
        out[c["id"]] = pick
        if pick:
            taken.add(pick)
    return out


def _resample(pcm, src, dst):
    """Ricampionamento lineare a 16 bit, mono (voci a 16 e 22,05 kHz in un
    solo file)."""
    if src == dst or not pcm:
        return pcm
    a = array.array("h")
    a.frombytes(pcm)
    n = int(len(a) * dst / src)
    out = array.array("h", bytes(2 * n))
    step = src / dst
    for i in range(n):
        x = i * step
        j = int(x)
        k = min(j + 1, len(a) - 1)
        f = x - j
        out[i] = int(a[j] * (1 - f) + a[k] * f)
    return out.tobytes()


class Renderer:
    """Una scena alla volta, in un thread. on_done(error, segmenti) arriva nel
    thread dell'interfaccia; i segmenti sono (inizio, fine, battuta) in ms,
    come le righe di Whisper. on_progress(fatte, totale)."""

    def __init__(self, on_progress=None):
        self.on_progress = on_progress or (lambda done, total: None)
        self.thread = None
        self._cancel = threading.Event()

    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def cancel(self):
        self._cancel.set()

    def wait(self, timeout=None):
        if self.thread is not None:
            self.thread.join(timeout)

    def render(self, lines, voices, paces, out, on_done):
        """lines: [(id, battuta)]; voices: id → .onnx; paces: id → velocità."""
        self._cancel.clear()

        def run():
            try:
                result, error = self._render(lines, voices, paces, out), None
            except PiperError as e:
                result, error = None, e
            except (OSError, RuntimeError, EOFError, ValueError, struct.error) as e:
                result, error = None, PiperError("err_piper", str(e))
            GLib.idle_add(lambda: on_done(error, result) and False)
        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def _render(self, lines, voices, paces, out):
        if not available():
            raise PiperError("err_no_piper", STREAM)
        loaded = {}
        segments = []
        os.makedirs(os.path.dirname(out), mode=0o700, exist_ok=True)
        tmp = out + ".part"
        try:
            with wave.open(tmp, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(RATE)
                pos = LEAD_MS * RATE // 1000
                w.writeframes(b"\0\0" * pos)
                for i, (cid, said) in enumerate(lines):
                    if self._cancel.is_set():
                        raise PiperError("cancelled")
                    onnx = voices.get(cid)
                    if not onnx:
                        raise PiperError("err_no_voice", cid or "")
                    if onnx not in loaded:
                        loaded[onnx] = StreamVoice(onnx)
                    voice = loaded[onnx]
                    pcm = voice.synthesize(said, paces.get(cid, 1.0))
                    pcm = _resample(pcm, int(voice.rate), RATE)
                    start = pos * 1000 // RATE
                    w.writeframes(pcm)
                    pos += len(pcm) // 2
                    segments.append((start, pos * 1000 // RATE, said))
                    gap = GAP_MS * RATE // 1000
                    w.writeframes(b"\0\0" * gap)
                    pos += gap
                    GLib.idle_add(lambda d=i + 1: self.on_progress(d, len(lines)) and False)
            os.chmod(tmp, 0o600)
            os.replace(tmp, out)
        finally:
            for v in loaded.values():
                v.close()
            try:
                os.unlink(tmp)
            except OSError:
                pass
        return segments
