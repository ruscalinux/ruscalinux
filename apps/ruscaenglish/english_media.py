# -*- coding: utf-8 -*-
# english_media.py — RuscaEnglish 2.00.0 — GPL-3.0-or-later
#
# Lavori di FFmpeg (software esterno, LGPL/GPL) per RuscaEnglish:
#   * i sottotitoli dentro il video (MKV, MP4): quali ci sono, letti da ciò
#     che FFmpeg scrive aprendo il file (senza ffprobe, come RuscaDubbing),
#     e il testo di quello inglese, convertito in WebVTT;
#   * lo spezzone audio di una frase, per le parole da ripassare.
# FFmpeg legge solo file locali (-protocol_whitelist file) e non usa la rete.
import os
import re
import subprocess
import threading

from gi.repository import GLib

try:
    from . import rusca_whisper as whisper
except ImportError:
    import rusca_whisper as whisper

# Sottotitoli fatti di testo: si possono leggere. Quelli fatti di immagini
# (Blu-ray, DVD, DVB) no: servirebbe un OCR.
TEXT_CODECS = {"subrip", "srt", "ass", "ssa", "webvtt", "mov_text", "text", "ttml",
               "microdvd", "sami", "realtext", "subviewer", "subviewer1", "stl", "mpl2"}
_STREAM = re.compile(r"Stream #\d+:\d+(?:\[[^\]]*\])?(?:\((\w+)\))?: Subtitle: (\w+)"
                     r"(.*)")
EN_CODES = {"en", "eng"}
UNKNOWN = {"", "und", "unk", "mis", "zxx"}
EXTRACT_TIMEOUT = 600            # s: un film lungo su un disco lento
CLIP_TIMEOUT = 60
CLIP_PAD_MS = 250


class MediaError(Exception):
    def __init__(self, key, detail=""):
        super().__init__(f"{key}: {detail}" if detail else key)
        self.key = key
        self.detail = detail


def _ffmpeg():
    path = whisper.find_ffmpeg()
    if not path:
        raise MediaError("err_no_ffmpeg")
    return path


def subtitle_streams(path, ffmpeg=None):
    """I sottotitoli del file: [{"n", "lang", "codec", "text", "forced"}]; n
    conta solo i sottotitoli (per -map 0:s:n)."""
    ffmpeg = ffmpeg or _ffmpeg()
    r = subprocess.run([ffmpeg, "-hide_banner", "-nostdin", "-protocol_whitelist", "file",
                        "-i", path], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       errors="replace", timeout=60)
    out = []
    for m in _STREAM.finditer(r.stderr):
        codec = m.group(2).lower()
        out.append({"n": len(out), "lang": (m.group(1) or "").lower(), "codec": codec,
                    "text": codec in TEXT_CODECS, "forced": "forced" in m.group(3).lower()})
    return out


def pick_stream(streams):
    """Il sottotitolo da usare: inglese prima, poi senza lingua; solo testo,
    mai quelli «forced» (hanno solo le scritte, non il parlato)."""
    usable = [s for s in streams if s["text"] and not s["forced"]]
    for wanted in (EN_CODES, UNKNOWN):
        for s in usable:
            if s["lang"] in wanted:
                return s
    return None


class Job:
    """Un comando di FFmpeg in un thread, che si può fermare. on_done arriva
    nel thread dell'interfaccia: on_done(error, result)."""

    def __init__(self):
        self._proc = None
        self._lock = threading.Lock()
        self._cancelled = False
        self.thread = None

    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def _run(self, cmd, timeout):
        with self._lock:
            if self._cancelled:
                raise MediaError("cancelled")
            self._proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                          stderr=subprocess.PIPE)
        try:
            out, err = self._proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            self._proc.kill()
            self._proc.communicate()
            raise MediaError("err_ffmpeg", "timeout")
        finally:
            with self._lock:
                code, self._proc = self._proc.returncode, None
        if self._cancelled:
            raise MediaError("cancelled")
        if code != 0:
            lines = err.decode("utf-8", "replace").strip().splitlines()
            raise MediaError("err_ffmpeg", lines[-1] if lines else str(code))
        return out

    def start(self, work, on_done):
        self._cancelled = False

        def run():
            try:
                result, error = work(), None
            except MediaError as e:
                result, error = None, e
            except (OSError, subprocess.SubprocessError) as e:
                result, error = None, MediaError("err_ffmpeg", str(e))
            GLib.idle_add(lambda: on_done(error, result) and False)
        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def cancel(self):
        with self._lock:
            self._cancelled = True
            if self._proc is not None:
                try:
                    self._proc.kill()
                except OSError:
                    pass

    def wait(self, timeout=None):
        if self.thread is not None:
            self.thread.join(timeout)


def find_embedded(job, path, on_done):
    """Cerca nel file un sottotitolo inglese di testo e lo legge. on_done(
    error, (testo WebVTT, flusso)) o (None, None) se non ce n'è."""
    def work():
        ffmpeg = _ffmpeg()
        stream = pick_stream(subtitle_streams(path, ffmpeg))
        if stream is None:
            return None
        data = job._run([ffmpeg, "-hide_banner", "-nostdin", "-protocol_whitelist", "file",
                         "-i", path, "-map", f"0:s:{stream['n']}", "-f", "webvtt", "-"],
                        EXTRACT_TIMEOUT)
        return data.decode("utf-8", "replace"), stream
    job.start(work, on_done)


def clip_command(ffmpeg, media, start_ms, end_ms, out):
    """Lo spezzone di una frase: solo audio, mono, Opus in Ogg (piccolo)."""
    start = max(0, int(start_ms) - CLIP_PAD_MS)
    length = int(end_ms) + CLIP_PAD_MS - start
    return [ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-protocol_whitelist",
            "file", "-ss", f"{start / 1000:.3f}", "-i", media, "-t", f"{length / 1000:.3f}",
            "-vn", "-sn", "-dn", "-ac", "1", "-ar", "24000", "-c:a", "libopus", "-b:a", "32k",
            "-y", out]


def cut_clip(job, media, start_ms, end_ms, out, on_done):
    """on_done(error, out). Il file si scrive accanto e poi si rinomina."""
    def work():
        os.makedirs(os.path.dirname(out), mode=0o700, exist_ok=True)
        tmp = out + ".part.ogg"
        try:
            job._run(clip_command(_ffmpeg(), media, start_ms, end_ms, tmp), CLIP_TIMEOUT)
            os.chmod(tmp, 0o600)
            os.replace(tmp, out)
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        return out
    job.start(work, on_done)
