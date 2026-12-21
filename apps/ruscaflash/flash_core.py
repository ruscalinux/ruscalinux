# -*- coding: utf-8 -*-
# flash_core.py — RuscaFlash 2.00.0 — GPL-3.0-or-later
#
# La parte di RuscaFlash senza interfaccia:
#   * le immagini: .iso e .img, anche compresse (.xz, .gz), lette a blocchi;
#   * l'impronta SHA256 attesa, da un file .sha256 o SHA256SUMS accanto
#     all'immagine o scritta a mano;
#   * la scrittura sul dispositivo, a blocchi, con avanzamento e Ferma;
#   * il controllo della copia: subito dopo la scrittura si rilegge dal
#     dispositivo **solo la lunghezza dell'immagine** e la si confronta, con
#     l'impronta SHA256, con quello che si è scritto. Non si confronta il
#     dispositivo intero (è più grande dell'immagine, e il resto contiene
#     altro), e il controllo si fa prima del primo avvio: al primo avvio
#     molti sistemi live cambiano la chiavetta (una partizione in più, la
#     tabella delle partizioni allargata), e da lì in poi l'impronta del
#     dispositivo non coincide più con quella del file, anche se la copia
#     era perfetta;
#   * i dispositivi, da UDisks2 (udisks_devices.py), con le regole che
#     decidono quali si possono scrivere (candidates()).
#
# Niente rete. Niente root: il dispositivo lo apre UDisks2, che chiede la
# password con polkit, e passa a RuscaFlash solo il descrittore del file.
import hashlib
import lzma
import os
import re
import threading
import time
import zlib

from gi.repository import GLib

BLOCK = 4 * 1024 * 1024          # 4 MiB per lettura e scrittura
SYNC_EVERY = 64 * 1024 * 1024    # fdatasync ogni 64 MiB: l'avanzamento non mente
IMAGE_EXT = (".iso", ".img", ".iso.xz", ".img.xz", ".iso.gz", ".img.gz", ".raw", ".raw.xz")
HASH_RE = re.compile(r"\b([0-9a-fA-F]{64})\b")

# I punti di montaggio che dicono «questo disco è il sistema in uso»: non si
# scrive mai su un disco che ne contiene uno. /run/live/medium è la chiavetta
# da cui si è avviata la sessione live di RuscaLinux.
SYSTEM_MOUNTS = ("/", "/boot", "/boot/efi", "/efi", "/home", "/usr", "/var", "/opt", "/srv",
                 "/run/live/medium", "/lib/live/mount/medium", "/cdrom")
SAFE_BUSES = ("usb", "sdio")


class FlashError(Exception):
    def __init__(self, key, detail=""):
        super().__init__(f"{key}: {detail}" if detail else key)
        self.key = key
        self.detail = detail


# ── immagini ────────────────────────────────────────────────────────────────
def kind(path):
    """'xz', 'gz' o 'raw'."""
    low = path.lower()
    if low.endswith(".xz"):
        return "xz"
    if low.endswith(".gz"):
        return "gz"
    return "raw"


def is_image(path):
    return path.lower().endswith(IMAGE_EXT)


def image_size(path):
    """La grandezza dell'immagine scritta: quella del file, o per un file
    compresso quella dopo la decompressione se si può sapere (xz la scrive
    nell'indice, gzip la scrive in coda modulo 4 GiB, quindi per gzip no)."""
    k = kind(path)
    if k == "raw":
        return os.path.getsize(path)
    if k == "xz":
        try:
            return _xz_uncompressed_size(path)
        except (OSError, ValueError, lzma.LZMAError):
            return None
    return None


def _xz_uncompressed_size(path):
    """Dall'indice in coda al file .xz, senza decomprimerlo (formato .xz,
    sezioni 2.1.2 e 4: footer di 12 byte, poi l'indice)."""
    def vli(buf, i):
        value, shift = 0, 0
        while True:
            b = buf[i]
            i += 1
            value |= (b & 0x7F) << shift
            if not b & 0x80:
                return value, i
            shift += 7
    with open(path, "rb") as f:
        f.seek(-12, os.SEEK_END)
        footer = f.read(12)
        if footer[10:12] != b"YZ":
            raise ValueError("non è un file .xz")
        backward = (int.from_bytes(footer[4:8], "little") + 1) * 4
        f.seek(-12 - backward, os.SEEK_END)
        index = f.read(backward)
    if index[0] != 0:
        raise ValueError("indice .xz")
    count, i = vli(index, 1)
    total = 0
    for _ in range(count):
        _unpadded, i = vli(index, i)
        size, i = vli(index, i)
        total += size
    return total


def chunks(path, on_read=None, stop=None):
    """L'immagine decompressa, a blocchi. on_read(n): byte letti dal file
    (compressi), per l'avanzamento e per l'impronta del file."""
    k = kind(path)
    dec = lzma.LZMADecompressor() if k == "xz" else \
        zlib.decompressobj(16 + zlib.MAX_WBITS) if k == "gz" else None
    with open(path, "rb") as f:
        while True:
            if stop is not None and stop.is_set():
                raise FlashError("cancelled")
            data = f.read(BLOCK)
            if not data:
                break
            if on_read:
                on_read(data)
            if dec is None:
                yield data
            else:
                out = dec.decompress(data)
                if out:
                    yield out
                if k == "gz" and dec.unused_data:      # gzip a più membri
                    rest = dec.unused_data
                    dec = zlib.decompressobj(16 + zlib.MAX_WBITS)
                    out = dec.decompress(rest)
                    if out:
                        yield out
    if k == "gz":
        out = dec.flush()
        if out:
            yield out
    if dec is not None and not dec.eof:
        raise FlashError("err_image", "truncated")   # file compresso troncato


def expected_hash(path):
    """L'impronta SHA256 del file, se accanto c'è chi la dice:
    <file>.sha256, <file>.sha256sum, SHA256SUMS, sha256sum.txt. Restituisce
    (impronta, nome del file da cui viene) o (None, None)."""
    folder, name = os.path.split(os.path.abspath(path))
    for cand in (name + ".sha256", name + ".sha256sum", "SHA256SUMS", "SHA256SUMS.txt",
                 "sha256sum.txt", "sha256sums.txt"):
        p = os.path.join(folder, cand)
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                text = f.read(1_000_000)
        except OSError:
            continue
        found = hash_for(text, name, single=cand.startswith(name))
        if found:
            return found, cand
    return None, None


def hash_for(text, name, single=False):
    """L'impronta di name in un elenco «impronta  nome» (anche «*nome» e il
    formato BSD «SHA256 (nome) = impronta»). Un file con una sola impronta
    e nessun nome vale per il file a cui è accanto (single)."""
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r"SHA256 \((.+)\) = ([0-9a-fA-F]{64})$", line)
        if m and os.path.basename(m.group(1)) == name:
            return m.group(2).lower()
        m = re.match(r"([0-9a-fA-F]{64})\s+\*?(.+)$", line)
        if m and os.path.basename(m.group(2).strip()) == name:
            return m.group(1).lower()
    if single:
        hashes = HASH_RE.findall(text)
        if len(set(h.lower() for h in hashes)) == 1:
            return hashes[0].lower()
    return None


def clean_hash(text):
    """Un'impronta scritta a mano: 64 cifre esadecimali, spazi tolti."""
    t = re.sub(r"\s+", "", text or "").lower()
    return t if re.fullmatch(r"[0-9a-f]{64}", t) else None


def ruscalinux_version(path):
    """«2.00.0» per ruscalinux-paperjet-2.00.0-amd64.iso e simili."""
    m = re.match(r"ruscalinux(?:-[a-z]+)?-(\d+\.\d+\.\d+)", os.path.basename(path).lower())
    return m.group(1) if m else None


# ── i dispositivi ───────────────────────────────────────────────────────────
def _text(value):
    """Le stringhe di UDisks2 che arrivano come array di byte con lo zero
    finale (Device, MountPoints)."""
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).rstrip(b"\0").decode("utf-8", "replace")
    if isinstance(value, (list, tuple)):
        return bytes(value).rstrip(b"\0").decode("utf-8", "replace")
    return str(value or "")


class Device:
    """Un disco intero che si può scrivere."""

    def __init__(self, block_path, drive_path, device, size, vendor, model, bus,
                 removable, partitions):
        self.block_path = block_path       # oggetto UDisks2 del blocco
        self.drive_path = drive_path
        self.device = device               # /dev/sdb
        self.size = int(size)
        self.vendor = (vendor or "").strip()
        self.model = (model or "").strip()
        self.bus = bus or ""
        self.removable = bool(removable)
        self.partitions = partitions       # [(oggetto, [punti di montaggio])]

    @property
    def name(self):
        return " ".join(x for x in (self.vendor, self.model) if x) or self.device

    @property
    def mounted(self):
        return [m for _p, mounts in self.partitions for m in mounts]

    def __repr__(self):
        return f"Device({self.device}, {self.name}, {self.size})"


def candidates(objects):
    """Dai dati di GetManagedObjects di UDisks2 (già in tipi Python), i
    dischi su cui si può scrivere: interi (non partizioni), con il supporto
    inserito, su USB o lettore di schede SD oppure rimovibili, non in sola
    lettura, non indicati da UDisks come disco di sistema, e senza nessuna
    partizione montata dove vive il sistema in uso (SYSTEM_MOUNTS), compresa
    la chiavetta da cui si è avviata la sessione live."""
    B, D = "org.freedesktop.UDisks2.Block", "org.freedesktop.UDisks2.Drive"
    P, F = "org.freedesktop.UDisks2.Partition", "org.freedesktop.UDisks2.Filesystem"
    out = []
    for path, ifaces in objects.items():
        block = ifaces.get(B)
        if not block or P in ifaces or block.get("Drive", "/") in ("/", ""):
            continue
        drive = objects.get(block["Drive"], {}).get(D)
        if not drive:
            continue
        if block.get("ReadOnly") or block.get("HintIgnore") or int(block.get("Size", 0)) <= 0:
            continue
        if block.get("CryptoBackingDevice", "/") not in ("/", ""):
            continue
        bus = drive.get("ConnectionBus", "")
        removable = drive.get("Removable") or drive.get("MediaRemovable")
        if bus not in SAFE_BUSES and not removable:
            continue
        if drive.get("Optical") or "optical" in str(drive.get("Media", "")):
            continue
        # Le partizioni di questo disco, con i loro punti di montaggio (anche
        # quelle dentro un contenitore cifrato).
        parts = []
        for ppath, pifaces in objects.items():
            part = pifaces.get(P)
            if not part or part.get("Table") != path:
                continue
            mounts = [_text(m) for m in pifaces.get(F, {}).get("MountPoints", [])]
            for cpath, cifaces in objects.items():
                cb = cifaces.get(B, {})
                if cb.get("CryptoBackingDevice") == ppath:
                    mounts += [_text(m) for m in cifaces.get(F, {}).get("MountPoints", [])]
            parts.append((ppath, mounts))
        own = [_text(m) for m in ifaces.get(F, {}).get("MountPoints", [])]
        if own:
            parts.append((path, own))
        mounts = [m for _p, ms in parts for m in ms]
        if any(m in SYSTEM_MOUNTS for m in mounts):
            continue
        if block.get("HintSystem") and bus not in SAFE_BUSES:
            continue
        out.append(Device(path, block["Drive"],
                          _text(block.get("PreferredDevice") or block.get("Device")),
                          block.get("Size", 0), drive.get("Vendor", ""), drive.get("Model", ""),
                          bus, removable, parts))
    out.sort(key=lambda d: d.device)
    return out


# ── scrittura e controllo ───────────────────────────────────────────────────
class Result:
    def __init__(self):
        self.written = 0            # byte scritti sul dispositivo
        self.file_hash = ""         # SHA256 del file così com'è (anche compresso)
        self.image_hash = ""        # SHA256 di quello che si è scritto
        self.read_hash = ""         # SHA256 di quello che si è riletto
        self.checked = False
        self.seconds = 0.0


def _write_all(fd, data):
    view = memoryview(data)
    while view:
        try:
            n = os.write(fd, view)
        except OSError as e:
            if e.errno == 28:                     # ENOSPC
                raise FlashError("err_too_small") from e
            raise FlashError("err_write", e.strerror or str(e)) from e
        if n <= 0:
            raise FlashError("err_write", "0")
        view = view[n:]


class Flasher:
    """Una scrittura alla volta, in un thread. Le callback arrivano nel thread
    dell'interfaccia:
      on_progress(fase, fatti, totale)  fase: "write", "sync", "verify";
                                        totale None se non si sa;
      on_done(error, result).
    open_write() restituisce un descrittore di file del dispositivo (da
    UDisks2, o un file nei test), o la coppia (descrittore, rileggibile).
    Se è rileggibile (o se manca open_read) il controllo rilegge con lo
    stesso descrittore; se no lo rilegge dal descrittore di open_read()."""

    def __init__(self, on_progress, on_done):
        self.on_progress = on_progress
        self.on_done = on_done
        self.stop = threading.Event()
        self.thread = None

    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def cancel(self):
        self.stop.set()

    def wait(self, timeout=None):
        if self.thread is not None:
            self.thread.join(timeout)

    def start(self, image, open_write, open_read=None, expected=None, verify=True,
              device_size=None):
        self.stop.clear()
        self.thread = threading.Thread(
            target=self._run, args=(image, open_write, open_read, expected, verify, device_size),
            daemon=True)
        self.thread.start()

    def _emit(self, fn, *args):
        GLib.idle_add(lambda: fn(*args) and False)

    def _run(self, image, open_write, open_read, expected, verify, device_size):
        result, error = Result(), None
        t0 = time.monotonic()
        try:
            result = self._flash(image, open_write, open_read, expected, verify, device_size,
                                 result)
        except FlashError as e:
            error = e
        except OSError as e:
            error = FlashError("err_write", e.strerror or str(e))
        except (lzma.LZMAError, zlib.error, EOFError) as e:
            error = FlashError("err_image", str(e))
        except GLib.Error as e:          # UDisks2: password, disco occupato
            dismissed = "NotAuthorized" in str(e) or "dismissed" in str(e).lower()
            error = FlashError("err_auth" if dismissed else "err_open", e.message)
        result.seconds = time.monotonic() - t0
        self._emit(self.on_done, error, result)

    def _flash(self, image, open_write, open_read, expected, verify, device_size, result):
        total = image_size(image)
        if total is not None and device_size and total > device_size:
            raise FlashError("err_too_small")
        compressed = kind(image) != "raw"
        file_size = os.path.getsize(image)
        file_hash, image_hash = hashlib.sha256(), hashlib.sha256()
        read_in = [0]

        def on_read(data):
            file_hash.update(data)
            read_in[0] += len(data)

        opened = open_write()
        fd, reuse = opened if isinstance(opened, tuple) else (opened, open_read is None)
        try:
            synced, last = 0, 0.0
            for data in chunks(image, on_read, self.stop):
                _write_all(fd, data)
                image_hash.update(data)
                result.written += len(data)
                if result.written - synced >= SYNC_EVERY:
                    os.fdatasync(fd)
                    synced = result.written
                now = time.monotonic()
                if now - last > 0.2:
                    last = now
                    # Per un file compresso senza grandezza nota l'avanzamento
                    # è quello del file letto.
                    if total is None:
                        self._emit(self.on_progress, "write", read_in[0], file_size)
                    else:
                        self._emit(self.on_progress, "write", result.written, total)
            if self.stop.is_set():
                raise FlashError("cancelled")
            self._emit(self.on_progress, "sync", 0, None)
            os.fsync(fd)
            result.file_hash = file_hash.hexdigest()
            result.image_hash = image_hash.hexdigest()
            if expected and expected.lower() != result.file_hash and \
                    not (compressed and expected.lower() == result.image_hash):
                # L'impronta attesa può essere quella del file compresso o
                # quella dell'immagine decompressa: vale l'una o l'altra.
                raise FlashError("err_file_hash", result.file_hash)
            if verify and reuse:
                # Si rilegge con lo stesso descrittore, aperto in lettura e
                # scrittura e in esclusiva: nel frattempo nessuno (per esempio
                # il montaggio automatico di GNOME) tocca il dispositivo.
                os.lseek(fd, 0, os.SEEK_SET)
                self._verify(fd, result)
        finally:
            os.close(fd)
        if verify and not reuse and open_read is not None:
            fd = open_read()
            try:
                self._verify(fd, result)
            finally:
                os.close(fd)
        return result

    def _verify(self, fd, result):
        try:
            # Si rilegge dal dispositivo, non dalla memoria del sistema.
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        except (OSError, AttributeError):
            pass
        h, left, done, last = hashlib.sha256(), result.written, 0, 0.0
        while left > 0:
            if self.stop.is_set():
                raise FlashError("cancelled")
            data = os.read(fd, min(BLOCK, left))
            if not data:
                raise FlashError("err_verify", "EOF")
            h.update(data)
            left -= len(data)
            done += len(data)
            now = time.monotonic()
            if now - last > 0.2:
                last = now
                self._emit(self.on_progress, "verify", done, result.written)
        result.read_hash = h.hexdigest()
        if result.read_hash != result.image_hash:
            raise FlashError("err_verify", result.read_hash)
        result.checked = True


def human_size(n, decimal_comma=False):
    """Grandezza leggibile (unità decimali, come le scrivono i produttori:
    una chiavetta da 32 GB ha 32·10⁹ byte)."""
    n = float(n)
    for unit in ("B", "kB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            text = f"{n:.0f} {unit}" if unit in ("B", "kB") or n >= 100 else f"{n:.1f} {unit}"
            return text.replace(".", ",") if decimal_comma else text
        n /= 1000
