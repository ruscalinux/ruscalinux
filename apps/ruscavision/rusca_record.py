# -*- coding: utf-8 -*-
"""
RuscaVision — registrazione di un canale con FFmpeg (senza GTK).

Copyright (C) 2026 Nunzio Curcuruto — https://www.ruscalinux.org
Licenza: GNU GPL 3.0 o successiva.

Una registrazione è un processo `/usr/bin/ffmpeg` che legge il flusso e lo
**copia** in un file, senza ricodificarlo (`-c copy`): non pesa sul
processore e la qualità è quella trasmessa. Regole:

  * FFmpeg parte senza shell, con una lista di argomenti; legge solo i
    protocolli di rete dei flussi (`-protocol_whitelist`), mai file locali,
    anche se l'elenco dei canali lo chiedesse;
  * il file si scrive come `nome.mkv.part` e si rinomina alla fine: un file
    a metà non sembra mai una registrazione finita; niente si sovrascrive
    («nome (2).mkv»);
  * «Ferma» manda `q` a FFmpeg, che chiude il file in modo pulito; se non
    risponde, dopo 8 s SIGINT e dopo 15 s SIGKILL. Quello che è già scritto
    resta;
  * MKV (predefinito) e MPEG-TS si leggono anche se la registrazione si
    interrompe a metà; MP4 no, per questo non si offre.
"""
import os
import re
import signal
import subprocess
import threading
import time

from gi.repository import GLib

import tv_store as store

FFMPEG = os.environ.get("RUSCAVISION_FFMPEG", "/usr/bin/ffmpeg")
FORMATS = {"mkv": "matroska", "ts": "mpegts"}
PROTOCOLS = "http,https,tcp,tls,crypto,rtsp,rtp,udp,rtmp,rtmps,rtmpt,rtmpts"
STOP_GRACE, STOP_KILL = 8.0, 15.0


def find_ffmpeg():
    return FFMPEG if os.path.isfile(FFMPEG) and os.access(FFMPEG, os.X_OK) else ""


def default_folder():
    return os.path.join(videos_folder(), "RuscaVision")


def videos_folder():
    videos = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS)
    return videos or GLib.get_home_dir()


def safe_name(text):
    """Nome di file dal nome del canale: niente «/», niente caratteri di
    controllo, niente punto iniziale."""
    text = re.sub(r"[/\\\x00-\x1f\x7f:*?\"<>|]+", " ", text or "")
    text = re.sub(r"\s+", " ", text).strip().lstrip(".").strip()
    return text[:80] or "RuscaVision"


def unique_path(folder, base, ext):
    path = os.path.join(folder, f"{base}.{ext}")
    n = 2
    while os.path.exists(path) or os.path.exists(path + ".part"):
        path = os.path.join(folder, f"{base} ({n}).{ext}")
        n += 1
    return path


def output_path(folder, channel_name, fmt, when=None):
    stamp = time.strftime("%Y-%m-%d %H.%M", time.localtime(when or time.time()))
    return unique_path(folder, f"{safe_name(channel_name)} — {stamp}", fmt)


def build_command(url, part, fmt="mkv", duration=None, user_agent="", referrer=""):
    """Comando di FFmpeg per registrare `url` in `part`."""
    if not store.valid_stream_url(url):
        raise ValueError("url")
    cmd = [find_ffmpeg() or FFMPEG, "-hide_banner", "-nostats", "-loglevel", "warning",
           "-progress", "pipe:1", "-protocol_whitelist", PROTOCOLS]
    scheme = store.url_scheme(url)
    if scheme in ("http", "https"):
        cmd += ["-reconnect", "1", "-reconnect_streamed", "1",
                "-reconnect_on_network_error", "1", "-reconnect_delay_max", "10",
                "-rw_timeout", "20000000"]
        if user_agent:
            cmd += ["-user_agent", user_agent]
        if referrer:
            cmd += ["-referer", referrer]
    elif scheme == "rtsp":
        cmd += ["-rtsp_transport", "tcp"]
    cmd += ["-i", url, "-c", "copy", "-max_muxing_queue_size", "4096"]
    if duration:
        cmd += ["-t", str(int(max(1, duration)))]
    cmd += ["-f", FORMATS.get(fmt, "matroska"), "-y", part]
    return cmd


def parse_progress(line, state):
    """Una riga di `-progress`: aggiorna `state` (secondi, byte); restituisce
    True a fine blocco («progress=…»)."""
    key, _sep, value = line.strip().partition("=")
    if key == "out_time_us" or key == "out_time_ms":    # out_time_ms è in µs (FFmpeg)
        try:
            state["seconds"] = max(0, int(value)) / 1_000_000
        except ValueError:
            pass
    elif key == "total_size":
        try:
            state["bytes"] = max(0, int(value))
        except ValueError:
            pass
    return key == "progress"


class RecordError(Exception):
    def __init__(self, key, detail=""):
        super().__init__(detail or key)
        self.key = key
        self.detail = detail


class Recorder:
    """Registra un canale. Le callback arrivano nel thread principale
    (con `emit`, di solito GLib.idle_add):

      on_progress(seconds, bytes)
      on_done(error_key, path, detail)   error_key None = file salvato
    """

    def __init__(self, name, url, folder, fmt="mkv", duration=None, user_agent="",
                 referrer="", on_progress=None, on_done=None, emit=GLib.idle_add):
        self.name, self.url, self.folder = name, url, folder
        self.fmt = fmt if fmt in FORMATS else "mkv"
        self.duration = duration
        self.user_agent, self.referrer = user_agent, referrer
        self.on_progress, self.on_done, self.emit = on_progress, on_done, emit
        self.proc = None
        self.path = ""
        self.part = ""
        self.started = 0.0
        self.seconds = 0.0
        self.bytes = 0
        self.stopping = False
        self.finished = False
        self._log = []
        self._lock = threading.Lock()

    def _call(self, fn, *args):
        if fn is not None:
            self.emit(lambda: fn(*args) and False)

    def start(self):
        if not find_ffmpeg():
            raise RecordError("err_no_ffmpeg")
        try:
            os.makedirs(self.folder, exist_ok=True)
        except OSError as e:
            raise RecordError("err_rec_folder", str(e))
        if not os.access(self.folder, os.W_OK):
            raise RecordError("err_rec_folder", self.folder)
        self.path = output_path(self.folder, self.name, self.fmt)
        self.part = self.path + ".part"
        cmd = build_command(self.url, self.part, self.fmt, self.duration,
                            self.user_agent, self.referrer)
        try:
            self.proc = subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                start_new_session=True, close_fds=True)
        except OSError as e:
            raise RecordError("err_no_ffmpeg", str(e))
        self.started = time.time()
        threading.Thread(target=self._read_progress, daemon=True).start()
        threading.Thread(target=self._read_log, daemon=True).start()
        threading.Thread(target=self._wait, daemon=True).start()

    @property
    def running(self):
        return self.proc is not None and not self.finished

    def _read_progress(self):
        state = {"seconds": 0.0, "bytes": 0}
        for raw in iter(self.proc.stdout.readline, b""):
            if parse_progress(raw.decode("utf-8", "replace"), state):
                self.seconds, self.bytes = state["seconds"], state["bytes"]
                self._call(self.on_progress, self.seconds, self.bytes)

    def _read_log(self):
        for raw in iter(self.proc.stderr.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip()
            if line:
                with self._lock:
                    self._log.append(line)
                    del self._log[:-40]

    def log_tail(self, n=6):
        with self._lock:
            return "\n".join(self._log[-n:])

    def stop(self):
        """Ferma la registrazione; il file già scritto si tiene."""
        if not self.running or self.stopping:
            return
        self.stopping = True
        try:
            self.proc.stdin.write(b"q")
            self.proc.stdin.flush()
        except (OSError, ValueError):
            pass
        proc = self.proc

        def escalate():
            for delay, sig in ((STOP_GRACE, signal.SIGINT), (STOP_KILL - STOP_GRACE, signal.SIGKILL)):
                time.sleep(delay)
                if proc.poll() is not None:
                    return
                try:
                    os.killpg(proc.pid, sig)
                except OSError:
                    return
        threading.Thread(target=escalate, daemon=True).start()

    def wait(self, timeout=None):
        if self.proc is None:
            return True
        try:
            self.proc.wait(timeout)
            return True
        except subprocess.TimeoutExpired:
            return False

    def _wait(self):
        code = self.proc.wait()
        time.sleep(0.2)                         # le ultime righe di log
        try:
            size = os.path.getsize(self.part)
        except OSError:
            size = 0
        error, detail = None, ""
        if size > 0:
            try:
                final = self.path
                if os.path.exists(final):        # nel frattempo è comparso un file
                    final = unique_path(self.folder, os.path.splitext(os.path.basename(final))[0],
                                        self.fmt)
                os.replace(self.part, final)
                self.path = final
            except OSError as e:
                error, detail = "err_rec_rename", str(e)
            if error is None and code != 0 and not self.stopping:
                # Il flusso si è interrotto: il file c'è, ma è più corto.
                error, detail = "err_rec_interrupted", self.log_tail()
        else:
            try:
                os.remove(self.part)
            except OSError:
                pass
            error = "err_rec_nothing"
            detail = self.log_tail() or (f"ffmpeg: {code}" if code else "")
            self.path = ""
        self.finished = True
        self._call(self.on_done, error, self.path, detail)
