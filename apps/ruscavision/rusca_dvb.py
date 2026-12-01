# -*- coding: utf-8 -*-
"""
RuscaVision — il digitale terrestre (DVB-T e DVB-T2), senza GTK.

Copyright (C) 2026 Nunzio Curcuruto — https://www.ruscalinux.org
Licenza: GNU GPL 3.0 o successiva.

Usa i programmi di Debian del pacchetto dvb-tools (libdvbv5):

  * dvb-fe-tool    nome del sintonizzatore e sistemi che riceve;
  * dvbv5-scan     ricerca dei canali, a partire dalle frequenze del paese
                   (pacchetto dtv-scan-tables) o di tutta l'Europa;
  * dvbv5-zap      sintonizza un canale e scrive il suo flusso MPEG-TS
                   sullo standard output (`-o -`, con PAT e PMT: `-p`).

Un sintonizzatore riceve un solo multiplex alla volta, e il dispositivo si
apre una volta sola. Per questo ogni canale sintonizzato è una **sessione**
(`Session`): un solo dvbv5-zap, il cui flusso va a più **uscite** insieme:
il lettore (una FIFO in $XDG_RUNTIME_DIR, che GStreamer legge come un file)
e le registrazioni (file .ts). Così si può guardare e registrare lo stesso
canale con un solo sintonizzatore. Un altro canale usa un sintonizzatore
libero; se non ce n'è, `Busy`.

Nessuna rete: tutto passa per il sintonizzatore e per file locali.
"""
import errno
import fcntl
import glob
import os
import re
import signal
import subprocess
import threading
import time

from gi.repository import GLib

import rusca_record as record

DVB_DIR = os.environ.get("RUSCAVISION_DVB_DIR", "/dev/dvb")
TABLES_DIR = os.environ.get("RUSCAVISION_DVB_TABLES", "/usr/share/dvb/dvb-t")
DVBV5_SCAN = os.environ.get("RUSCAVISION_DVBV5_SCAN", "/usr/bin/dvbv5-scan")
DVBV5_ZAP = os.environ.get("RUSCAVISION_DVBV5_ZAP", "/usr/bin/dvbv5-zap")
DVB_FE_TOOL = os.environ.get("RUSCAVISION_DVB_FE_TOOL", "/usr/bin/dvb-fe-tool")

TS = 188                         # un pacchetto MPEG-TS
FIFO_PIECE = TS * 21             # 3948 byte < PIPE_BUF: una scrittura è tutta o niente
READ_SIZE = FIFO_PIECE * 16
EUROPE = "europe"                # «tutte le frequenze», senza tabella del paese


def tool(path):
    return path if os.path.isfile(path) and os.access(path, os.X_OK) else ""


def tools_ok():
    return bool(tool(DVBV5_SCAN) and tool(DVBV5_ZAP))


class DvbError(Exception):
    def __init__(self, key, detail=""):
        super().__init__(detail or key)
        self.key = key
        self.detail = detail


class Busy(DvbError):
    """Tutti i sintonizzatori sono occupati; `channel` è il nome del canale
    che occupa il primo."""

    def __init__(self, channel):
        super().__init__("err_dvb_busy", channel)
        self.channel = channel


# ── Sintonizzatori ───────────────────────────────────────────────────────────
def list_adapters():
    """Sintonizzatori per il digitale terrestre: [{index, name, systems}].
    Può richiedere un secondo per sintonizzatore: da chiamare in un thread."""
    found = []
    for path in sorted(glob.glob(os.path.join(DVB_DIR, "adapter*", "frontend0"))):
        m = re.search(r"adapter(\d+)", path)
        if not m:
            continue
        index = int(m.group(1))
        name, systems = _fe_info(index)
        if systems and not systems & {"DVBT", "DVBT2"}:
            continue                     # satellite o cavo: non per il digitale terrestre
        found.append({"index": index, "name": name or f"DVB {index}",
                      "systems": systems or {"DVBT"}})
    return found


def _fe_info(index):
    exe = tool(DVB_FE_TOOL)
    if not exe:
        return _sysfs_name(index), set()
    try:
        out = subprocess.run([exe, "-a", str(index)], capture_output=True, text=True,
                             timeout=8, errors="replace").stdout
    except (OSError, subprocess.TimeoutExpired):
        return _sysfs_name(index), set()
    m = re.search(r"Device (.+?) \(/dev/", out)
    systems = set()
    tail = out.split("Supported delivery system", 1)
    if len(tail) == 2:
        systems = set(re.findall(r"\b(DVBT2|DVBT|DVBC/ANNEX_[ABC]|DVBS2|DVBS|ATSC|ISDBT|DTMB)\b",
                                 tail[1]))
    return (m.group(1).strip() if m else _sysfs_name(index)), systems


def _sysfs_name(index):
    for rel in ("device/product", "device/../product", "device/model"):
        try:
            with open(f"/sys/class/dvb/dvb{index}.frontend0/{rel}", encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            continue
    return ""


# ── Tabelle delle frequenze ──────────────────────────────────────────────────
def list_tables():
    """Tabelle di dtv-scan-tables: [(file, codice del paese, zona)]."""
    out = []
    try:
        names = sorted(os.listdir(TABLES_DIR))
    except OSError:
        return out
    for name in names:
        m = re.fullmatch(r"([a-z]{2})-(.+)", name)
        if m and os.path.isfile(os.path.join(TABLES_DIR, name)):
            code = m.group(1).upper()
            out.append((name, {"UK": "GB"}.get(code, code), m.group(2).replace("_", " ")))
    return out


def default_table(country, tables):
    """La tabella proposta: «xx-All» del paese, o la prima del paese, o
    tutte le frequenze europee."""
    mine = [t for t in tables if t[1] == country]
    for t in mine:
        if t[2].lower() == "all":
            return t[0]
    return mine[0][0] if mine else EUROPE


def europe_frequencies():
    """Banda III (canali 5–12, 7 MHz) e UHF (canali 21–69, 8 MHz)."""
    vhf = [(int((177.5 + 7 * i) * 1e6), 7000000) for i in range(8)]
    uhf = [((474 + 8 * i) * 1000000, 8000000) for i in range(49)]
    return vhf + uhf


def read_table(name):
    """Frequenze e larghezze di banda di una tabella (formato DVBV5)."""
    if name == EUROPE:
        return europe_frequencies()
    path = os.path.join(TABLES_DIR, os.path.basename(name))
    entries, cur = [], {}
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines() + ["[END]"]
    for raw in lines:
        line = raw.split("#", 1)[0].strip()
        if line.startswith("["):
            if cur.get("DELIVERY_SYSTEM", "DVBT") in ("DVBT", "DVBT2") and "FREQUENCY" in cur:
                try:
                    entry = (int(cur["FREQUENCY"]), int(cur.get("BANDWIDTH_HZ", "8000000")))
                except ValueError:
                    entry = None
                if entry and entry not in entries:
                    entries.append(entry)
            cur = {}
        elif "=" in line:
            k, v = line.split("=", 1)
            cur[k.strip().upper()] = v.strip()
    return entries


def initial_file(entries, t2=True):
    """File iniziale per dvbv5-scan: ogni frequenza in DVB-T e, se il
    sintonizzatore lo riceve, in DVB-T2; parametri in automatico (le tabelle
    hanno quelli di quando sono state scritte, e i multiplex cambiano)."""
    blocks = []
    for freq, bw in entries:
        blocks.append("[CHANNEL]\n\tDELIVERY_SYSTEM = DVBT\n"
                      f"\tFREQUENCY = {freq}\n\tBANDWIDTH_HZ = {bw}\n"
                      "\tCODE_RATE_HP = AUTO\n\tCODE_RATE_LP = AUTO\n\tMODULATION = QAM/AUTO\n"
                      "\tTRANSMISSION_MODE = AUTO\n\tGUARD_INTERVAL = AUTO\n"
                      "\tHIERARCHY = AUTO\n\tINVERSION = AUTO\n")
        if t2:
            blocks.append("[CHANNEL]\n\tDELIVERY_SYSTEM = DVBT2\n"
                          f"\tFREQUENCY = {freq}\n\tBANDWIDTH_HZ = {bw}\n"
                          "\tCODE_RATE_HP = AUTO\n\tMODULATION = QAM/AUTO\n"
                          "\tTRANSMISSION_MODE = AUTO\n\tGUARD_INTERVAL = AUTO\n"
                          "\tINVERSION = AUTO\n\tSTREAM_ID = 0\n")
    return "\n".join(blocks)


# ── Elenco dei canali (formato DVBV5) ────────────────────────────────────────
class Service:
    def __init__(self, name, keys):
        self.name = name
        self.keys = keys                  # lista di (chiave, valore), nell'ordine del file

    def get(self, key, default=""):
        for k, v in self.keys:
            if k == key:
                return v
        return default

    @property
    def radio(self):
        return not self.get("VIDEO_PID").strip()

    @property
    def lcn(self):
        """Numero del canale (LCN), se il multiplex lo trasmette."""
        m = re.match(r"\s*(\d+)", self.get("VCHANNEL") or self.get("LCN"))
        return int(m.group(1)) if m else 0


def parse_conf(text):
    """Servizi televisivi e radiofonici di un file DVBV5 (come lo scrive
    dvbv5-scan). I servizi senza audio né video (dati) si scartano."""
    services, name, keys = [], None, []

    def close():
        if name is None:
            return
        s = Service(name, keys)
        if (s.get("VIDEO_PID").strip() or s.get("AUDIO_PID").strip()) and s.get("FREQUENCY"):
            services.append(s)
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            close()
            name, keys = line[1:-1].strip(), []
        elif "=" in line and name is not None:
            k, v = line.split("=", 1)
            keys.append((k.strip().upper(), v.strip()))
    close()
    return services


def clean_name(name):
    name = re.sub(r"[\[\]\x00-\x1f\x7f]+", " ", name or "")
    return re.sub(r"\s+", " ", name).strip()[:80] or "?"


def unique_services(services):
    """Nomi unici (dvbv5-zap cerca il canale per nome): il secondo «Rai 1»
    diventa «Rai 1 (2)». Ordine: numero del canale, poi nome."""
    seen, out = set(), []
    for s in sorted(services, key=lambda s: (s.lcn or 100000, s.name.casefold())):
        base = clean_name(s.name)
        name, n = base, 2
        while name.casefold() in seen:
            name = f"{base} ({n})"
            n += 1
        seen.add(name.casefold())
        out.append(Service(name, s.keys))
    return out


def write_conf(services):
    lines = []
    for s in services:
        lines.append(f"[{s.name}]")
        lines += [f"\t{k} = {v}" for k, v in s.keys]
        lines.append("")
    return "\n".join(lines)


# ── Ricerca dei canali ───────────────────────────────────────────────────────
class Scanner:
    """dvbv5-scan su un sintonizzatore. Le callback arrivano con `emit`:

      on_progress(frequenza n, di N, servizi trovati finora)
      on_done(error_key, services, detail)
    """

    def __init__(self, adapter, table, t2, work_dir, on_progress=None, on_done=None,
                 emit=GLib.idle_add):
        self.adapter, self.table, self.t2 = adapter, table, t2
        self.work_dir = work_dir
        self.on_progress, self.on_done, self.emit = on_progress, on_done, emit
        self.proc = None
        self.cancelled = False
        self.log = []

    def _call(self, fn, *args):
        if fn is not None:
            self.emit(lambda: fn(*args) and False)

    def start(self):
        exe = tool(DVBV5_SCAN)
        if not exe:
            raise DvbError("err_no_dvb_tools")
        entries = read_table(self.table)
        if not entries:
            raise DvbError("err_dvb_table", self.table)
        os.makedirs(self.work_dir, mode=0o700, exist_ok=True)
        initial = os.path.join(self.work_dir, "scan-initial.conf")
        self.output = os.path.join(self.work_dir, "scan-result.conf")
        with open(initial, "w", encoding="utf-8") as f:
            f.write(initial_file(entries, self.t2))
        try:
            os.remove(self.output)
        except OSError:
            pass
        self.total = len(entries) * (2 if self.t2 else 1)
        cmd = [exe, "-a", str(self.adapter), "-I", "DVBV5", "-O", "DVBV5",
               "-o", self.output, initial]
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, start_new_session=True)
        except OSError as e:
            raise DvbError("err_no_dvb_tools", str(e))
        threading.Thread(target=self._run, daemon=True).start()

    def cancel(self):
        self.cancelled = True
        if self.proc is not None and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGINT)
            except OSError:
                pass

    def _run(self):
        found = 0
        for raw in iter(self.proc.stdout.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip()
            self.log.append(line)
            del self.log[:-60]
            m = re.search(r"Scanning frequency #(\d+)", line)
            if m:
                self._call(self.on_progress, min(int(m.group(1)), self.total), self.total, found)
            elif re.search(r"^\s*Service .+?, provider", line):
                found += 1
                self._call(self.on_progress, None, self.total, found)
        code = self.proc.wait()
        if self.cancelled:
            self._call(self.on_done, "cancelled", [], "")
            return
        try:
            with open(self.output, encoding="utf-8", errors="replace") as f:
                services = parse_conf(f.read())
        except OSError:
            services = []
        if services:
            self._call(self.on_done, None, unique_services(services), "")
        else:
            tail = "\n".join(self.log[-8:])
            self._call(self.on_done, "err_dvb_none" if code == 0 else "err_dvb_scan", [], tail)


# ── Sessioni: un dvbv5-zap, più uscite ───────────────────────────────────────
class FileSink:
    """Registrazione: scrive tutto il flusso in un file."""

    def __init__(self, path):
        self.path = path
        self.f = open(path, "wb")
        self.bytes = 0
        self.lock = threading.Lock()

    def write(self, data):
        with self.lock:
            if self.f is not None:
                self.f.write(data)
                self.bytes += len(data)

    def close(self):
        with self.lock:
            if self.f is not None:
                self.f.close()
                self.f = None


class FifoSink:
    """Visione: una FIFO letta dal lettore (GStreamer la apre come un file).
    Non blocca mai la sessione: se il lettore è in pausa o indietro, i
    pezzi si scartano (si torna alla diretta). Si scrive a pezzi di 3948
    byte, sotto PIPE_BUF, così un pacchetto TS non resta mai a metà."""

    def __init__(self, path):
        self.path = path
        try:
            os.remove(path)
        except OSError:
            pass
        os.mkfifo(path, 0o600)
        self.fd = None
        self.bytes = 0

    def _open(self):
        try:
            self.fd = os.open(self.path, os.O_WRONLY | os.O_NONBLOCK)
        except OSError:
            return False                 # nessuno legge ancora (ENXIO)
        try:
            fcntl.fcntl(self.fd, 1031, 1 << 20)       # F_SETPIPE_SZ: 1 MB di margine
        except OSError:
            pass
        return True

    def write(self, data):
        if self.fd is None and not self._open():
            return
        for i in range(0, len(data), FIFO_PIECE):
            try:
                self.bytes += os.write(self.fd, data[i:i + FIFO_PIECE])
            except BlockingIOError:
                return                   # lettore indietro: il resto si scarta
            except OSError as e:
                if e.errno in (errno.EPIPE, errno.EBADF):
                    self._close_fd()     # il lettore ha chiuso
                return

    def _close_fd(self):
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None

    def close(self):
        self._close_fd()
        try:
            os.remove(self.path)
        except OSError:
            pass


class Session:
    """Un canale sintonizzato su un sintonizzatore: un processo dvbv5-zap.
    Finisce da sola quando non ha più uscite."""

    def __init__(self, tuners, adapter, channel_name, conf):
        self.tuners, self.adapter, self.channel = tuners, adapter, channel_name
        self.conf = conf
        self.sinks = []
        self.lock = threading.Lock()
        self.proc = None
        self.started = threading.Event()
        self.ended = False
        self.error = None
        self.log = []
        self.on_end = []                  # callback(sessione) a fine sessione inattesa

    def start(self, previous=None):
        threading.Thread(target=self._run, args=(previous,), daemon=True).start()

    def _run(self, previous):
        # Il sintonizzatore si libera solo quando il dvbv5-zap di prima è uscito.
        if previous is not None and previous.proc is not None:
            try:
                previous.proc.wait(6)
            except subprocess.TimeoutExpired:
                pass
        if self.stopping:                 # fermata prima di partire
            self._end(None)
            return
        exe = tool(DVBV5_ZAP)
        if not exe:
            self._end("err_no_dvb_tools")
            return
        cmd = [exe, "-a", str(self.adapter), "-c", self.conf, "-I", "DVBV5", "-p", "-E",
               "-o", "-", self.channel]
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE, start_new_session=True)
        except OSError as e:
            self.log.append(str(e))
            self._end("err_no_dvb_tools")
            return
        self.started.set()
        if self.stopping:                 # fermata mentre partiva
            self.stop()
        threading.Thread(target=self._read_log, daemon=True).start()
        while True:
            data = self.proc.stdout.read1(READ_SIZE) if hasattr(self.proc.stdout, "read1") \
                else self.proc.stdout.read(READ_SIZE)
            if not data:
                break
            with self.lock:
                sinks = list(self.sinks)
            for sink in sinks:
                sink.write(data)
        self.proc.wait()
        self._end(None if self.stopping else "err_dvb_tune")

    stopping = False

    def _read_log(self):
        for raw in iter(self.proc.stderr.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip()
            if line:
                self.log.append(line)
                del self.log[:-40]

    def log_tail(self, n=6):
        return "\n".join(self.log[-n:])

    def _end(self, error):
        self.ended = True
        self.error = error
        self.started.set()
        with self.lock:
            sinks = list(self.sinks)
        for sink in sinks:                # il lettore riceve la fine del flusso
            if isinstance(sink, FifoSink):
                sink._close_fd()
        for cb in list(self.on_end):
            cb(self)

    def add(self, sink):
        with self.lock:
            self.sinks.append(sink)

    def remove(self, sink):
        with self.lock:
            if sink in self.sinks:
                self.sinks.remove(sink)
            empty = not self.sinks
        if empty:
            self.stop()

    def stop(self):
        self.stopping = True
        proc = self.proc
        if proc is None or proc.poll() is not None:
            return
        try:
            os.killpg(proc.pid, signal.SIGINT)
        except OSError:
            return

        def kill_later():
            time.sleep(3)
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    pass
        threading.Thread(target=kill_later, daemon=True).start()


class Tuners:
    """I sintonizzatori e le loro sessioni. Dal thread principale."""

    def __init__(self, conf):
        self.conf = conf                  # file dei canali (DVBV5)
        self.adapters = []                # indici dei sintonizzatori per il terrestre
        self.sessions = {}                # sintonizzatore → sessione
        self.last = {}                    # sintonizzatore → ultima sessione (anche finita)

    def session_for(self, channel_name):
        """La sessione del canale: quella già aperta, o una nuova su un
        sintonizzatore libero. Solleva Busy o DvbError."""
        for s in self.sessions.values():
            if s.channel == channel_name and not s.ended and not s.stopping:
                return s
        if not self.adapters:
            raise DvbError("err_dvb_no_tuner")
        if not tools_ok():
            raise DvbError("err_no_dvb_tools")
        for a in self.adapters:
            s = self.sessions.get(a)
            if s is None or s.ended or s.stopping:
                new = Session(self, a, channel_name, self.conf)
                self.sessions[a] = new
                new.start(previous=self.last.get(a))
                self.last[a] = new
                return new
        raise Busy(self.sessions[self.adapters[0]].channel)

    def stop_all(self):
        for s in list(self.sessions.values()):
            s.stop()


# ── Registrazione dal sintonizzatore ─────────────────────────────────────────
class DvbRecorder:
    """Registra un canale del digitale: un FileSink sulla sessione del
    canale (condivisa con la visione). Stessa interfaccia di
    rusca_record.Recorder: start(), stop(), wait(), running, seconds,
    bytes, path, started, duration, log_tail(); on_done(error, path, detail)."""

    def __init__(self, tuners, name, folder, duration=None, on_progress=None, on_done=None,
                 emit=GLib.idle_add):
        self.tuners, self.name, self.folder = tuners, name, folder
        self.duration = duration
        self.on_progress, self.on_done, self.emit = on_progress, on_done, emit
        self.session = None
        self.sink = None
        self.path = ""
        self.part = ""
        self.started = 0.0
        self.finished = False
        self.stopping = False
        self._done_event = threading.Event()

    @property
    def running(self):
        return self.sink is not None and not self.finished

    @property
    def seconds(self):
        return time.time() - self.started if self.started else 0.0

    @property
    def bytes(self):
        return self.sink.bytes if self.sink is not None else 0

    def start(self):
        try:
            os.makedirs(self.folder, exist_ok=True)
        except OSError as e:
            raise record.RecordError("err_rec_folder", str(e))
        if not os.access(self.folder, os.W_OK):
            raise record.RecordError("err_rec_folder", self.folder)
        try:
            self.session = self.tuners.session_for(self.name)
        except Busy as e:
            raise record.RecordError("err_dvb_busy", e.channel)
        except DvbError as e:
            raise record.RecordError(e.key, e.detail)
        self.path = record.output_path(self.folder, self.name, "ts")
        self.part = self.path + ".part"
        self.sink = FileSink(self.part)
        self.session.add(self.sink)
        self.session.on_end.append(self._session_ended)
        self.started = time.time()
        if self.duration:
            timer = threading.Timer(self.duration, self.stop)
            timer.daemon = True
            timer.start()

    def _session_ended(self, session):
        if not self.finished:
            self._finish(None if self.stopping else (session.error or "err_dvb_tune"),
                         session.log_tail())

    def stop(self):
        if self.finished or self.stopping:
            return
        self.stopping = True
        if self.session is not None:
            self.session.remove(self.sink)
        self._finish(None, "")

    def _finish(self, error, detail):
        if self.finished:
            return
        self.finished = True
        self.sink.close()
        size = self.sink.bytes
        if size > 0:
            final = self.path
            if os.path.exists(final):
                final = record.unique_path(self.folder,
                                           os.path.splitext(os.path.basename(final))[0], "ts")
            try:
                os.replace(self.part, final)
                self.path = final
            except OSError as e:
                error, detail = "err_rec_rename", str(e)
            if error is not None and error != "err_rec_rename":
                error = "err_rec_interrupted"
        else:
            try:
                os.remove(self.part)
            except OSError:
                pass
            error = error or "err_rec_nothing"
            if error == "err_dvb_tune":
                error = "err_rec_nothing"
            self.path = ""
        self._done_event.set()
        if self.on_done is not None:
            self.emit(lambda: self.on_done(error, self.path, detail) and False)

    def wait(self, timeout=None):
        return self._done_event.wait(timeout)

    def log_tail(self, n=6):
        return self.session.log_tail(n) if self.session is not None else ""
