# RuscaLinux OS Apps — test di RuscaFlash — GPL-3.0-or-later
# python3 -m unittest tests/test_ruscaflash.py   (dalla radice del repository)
#
# Le immagini, le impronte, la scrittura con il controllo della copia su un
# «dispositivo» che è un file, le regole che decidono quali dischi si
# possono scrivere, e UDisks2 vero nel protocollo: un servizio finto,
# org.freedesktop.UDisks2 sul bus di sessione (dbus-run-session), con le
# stesse firme D-Bus del vero, che passa il descrittore di un file. La
# finestra si prova da cima a fondo con quel servizio.

import gzip
import hashlib
import lzma
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(REPO, "apps", "ruscaflash")
sys.path.insert(0, APP)

import gi  # noqa: E402

from gi.repository import Gio, GLib  # noqa: E402

import flash_core as core  # noqa: E402
import udisks_devices as UD  # noqa: E402

try:
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, Gtk  # noqa: F401
    import ruscaflash as ui
except (ImportError, ValueError):
    ui = None

B, D = "org.freedesktop.UDisks2.Block", "org.freedesktop.UDisks2.Drive"
P, F = "org.freedesktop.UDisks2.Partition", "org.freedesktop.UDisks2.Filesystem"
T = "org.freedesktop.UDisks2.PartitionTable"
ROOT = "/org/freedesktop/UDisks2"


def _bytes(text):
    return list(text.encode() + b"\0")


def _disk(name, drive, size=16_000_000_000, **block):
    b = {"Device": _bytes(f"/dev/{name}"), "PreferredDevice": _bytes(f"/dev/{name}"),
         "Drive": f"{ROOT}/drives/{drive}", "Size": size, "ReadOnly": False,
         "HintIgnore": False, "HintSystem": False, "CryptoBackingDevice": "/"}
    b.update(block)
    return {B: b, T: {"Type": "dos"}}


def _part(disk, mounts=(), **block):
    return {B: {"Device": _bytes(f"/dev/{disk}1"), "Drive": f"{ROOT}/drives/x", "Size": 1000,
                "CryptoBackingDevice": "/", **block},
            P: {"Table": f"{ROOT}/block_devices/{disk}"},
            F: {"MountPoints": [_bytes(m) for m in mounts]}}


def _drive(vendor="SanDisk", model="Ultra", bus="usb", removable=True, **extra):
    return {D: {"Vendor": vendor, "Model": model, "ConnectionBus": bus,
                "Removable": removable, "MediaRemovable": removable, "Optical": False,
                "Media": "", **extra}}


def _objects(**over):
    """Un computer di prova: il disco interno con il sistema e una chiavetta."""
    objs = {
        f"{ROOT}/block_devices/sda": _disk("sda", "Internal", 500_000_000_000, HintSystem=True),
        f"{ROOT}/block_devices/sda1": _part("sda", ["/"]),
        f"{ROOT}/drives/Internal": _drive("ATA", "SSD", "", False),
        f"{ROOT}/block_devices/sdb": _disk("sdb", "Stick"),
        f"{ROOT}/block_devices/sdb1": _part("sdb", ["/media/me/FOTO"]),
        f"{ROOT}/drives/Stick": _drive(),
    }
    objs.update(over)
    return objs


class WithImages(unittest.TestCase):
    """Le stesse immagini (più di un blocco di 4 MiB) in tre forme."""

    @classmethod
    def setUpClass(cls):
        cls.data = os.urandom(core.BLOCK + 1024 * 1024 + 4321)
        cls.packed_xz = lzma.compress(cls.data, preset=0)
        cls.packed_gz = gzip.compress(cls.data, compresslevel=1)
        cls.sha = hashlib.sha256(cls.data).hexdigest()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raw = self.path("ruscalinux-paperjet-2.00.0-amd64.iso", self.data)
        self.xz = self.path("disco.img.xz", self.packed_xz)
        self.gz = self.path("disco.img.gz", self.packed_gz)

    def tearDown(self):
        self.tmp.cleanup()

    def path(self, name, data=b""):
        p = os.path.join(self.tmp.name, name)
        with open(p, "wb") as f:
            f.write(data)
        return p


class Images(WithImages):
    def test_sizes(self):
        self.assertEqual(core.image_size(self.raw), len(self.data))
        self.assertEqual(core.image_size(self.xz), len(self.data))   # dall'indice .xz
        self.assertIsNone(core.image_size(self.gz))                  # gzip non lo dice
        self.assertIsNone(core.image_size(self.path("rotto.img.xz", b"niente")))

    def test_chunks_decompress(self):
        for p in (self.raw, self.xz, self.gz):
            self.assertEqual(b"".join(core.chunks(p)), self.data, p)
        two = self.path("due.img.gz", gzip.compress(b"abc") + gzip.compress(b"def"))
        self.assertEqual(b"".join(core.chunks(two)), b"abcdef")

    def test_truncated(self):
        for name, blob in (("t.img.xz", self.packed_xz[:-5000]),
                           ("t.img.gz", self.packed_gz[:-5000])):
            with self.assertRaises(core.FlashError):
                b"".join(core.chunks(self.path(name, blob)))

    def test_expected_hash(self):
        self.assertEqual(core.expected_hash(self.raw), (None, None))
        name = os.path.basename(self.raw)
        self.path("SHA256SUMS", f"{'0' * 64}  altro.iso\n{self.sha} *{name}\n".encode())
        self.assertEqual(core.expected_hash(self.raw), (self.sha, "SHA256SUMS"))
        # Il file <nome>.sha256 viene prima, anche con la sola impronta.
        self.path(name + ".sha256", self.sha.upper().encode())
        self.assertEqual(core.expected_hash(self.raw), (self.sha, name + ".sha256"))
        self.assertEqual(core.hash_for(f"SHA256 ({name}) = {self.sha}", name), self.sha)
        self.assertIsNone(core.hash_for(f"{self.sha}  altro.iso", name))
        self.assertIsNone(core.hash_for(f"{self.sha}\n{'1' * 64}", name, single=True))

    def test_clean_hash_and_version(self):
        self.assertEqual(core.clean_hash(" " + self.sha.upper()[:32] + "\n" + self.sha[32:]),
                         self.sha)
        self.assertIsNone(core.clean_hash("abc"))
        self.assertEqual(core.ruscalinux_version(self.raw), "2.00.0")
        self.assertEqual(core.ruscalinux_version("ruscalinux-1.99.3-amd64.iso"), "1.99.3")
        self.assertIsNone(core.ruscalinux_version("debian-13.iso"))
        self.assertTrue(core.is_image(self.xz))
        self.assertFalse(core.is_image("foto.jpg"))

    def test_human_size(self):
        self.assertEqual(core.human_size(32_000_000_000), "32.0 GB")
        self.assertEqual(core.human_size(1_500_000, True), "1,5 MB")
        self.assertEqual(core.human_size(512), "512 B")


class Flashing(WithImages):
    """La scrittura vera, su un file che fa da dispositivo."""

    def device(self, size=8 * 1024 * 1024, name="dispositivo"):
        return self.path(name, b"\xa5" * size)

    def flash(self, image, open_write, open_read=None, **kw):
        out, progress = {}, []
        loop = GLib.MainLoop()
        f = core.Flasher(lambda *a: progress.append(a),
                         lambda e, r: (out.update(error=e, result=r), loop.quit()))
        f.start(image, open_write, open_read, **kw)
        GLib.timeout_add_seconds(30, loop.quit)
        loop.run()
        return out["error"], out["result"], progress, f

    def test_all_formats_written_and_checked(self):
        for image in (self.raw, self.xz, self.gz):
            dev = self.device()
            err, res, progress, _f = self.flash(image, lambda: os.open(dev, os.O_RDWR),
                                                expected=self.sha)
            self.assertIsNone(err, image)
            self.assertTrue(res.checked)
            self.assertEqual(res.written, len(self.data))
            self.assertEqual(res.read_hash, self.sha)
            with open(dev, "rb") as f:
                content = f.read()
            # Solo la lunghezza dell'immagine: il resto del dispositivo resta com'era.
            self.assertEqual(content[:len(self.data)], self.data)
            self.assertEqual(content[len(self.data):], b"\xa5" * (len(content) - len(self.data)))
            self.assertIn("sync", [p[0] for p in progress])

    def test_compressed_file_hash_accepted(self):
        with open(self.xz, "rb") as f:
            packed = hashlib.sha256(f.read()).hexdigest()
        dev = self.device()
        err, res, _p, _f = self.flash(self.xz, lambda: os.open(dev, os.O_RDWR), expected=packed)
        self.assertIsNone(err)
        self.assertEqual(res.file_hash, packed)

    def test_wrong_file_hash(self):
        dev = self.device()
        err, _r, _p, _f = self.flash(self.raw, lambda: os.open(dev, os.O_RDWR),
                                     expected="0" * 64)
        self.assertEqual(err.key, "err_file_hash")

    def test_read_back_from_another_descriptor(self):
        """Con UDisks2 senza OpenDevice: si scrive con un descrittore solo in
        scrittura e si rilegge da uno nuovo."""
        dev = self.device()
        err, res, _p, _f = self.flash(self.raw, lambda: (os.open(dev, os.O_WRONLY), False),
                                      lambda: os.open(dev, os.O_RDONLY))
        self.assertIsNone(err)
        self.assertTrue(res.checked)

    def test_bad_copy_is_caught(self):
        """Una chiavetta che non tiene quello che le si scrive."""
        dev, liar = self.device(), self.device(name="bugiardo")
        err, _r, _p, _f = self.flash(self.raw, lambda: (os.open(dev, os.O_WRONLY), False),
                                     lambda: os.open(liar, os.O_RDONLY))
        self.assertEqual(err.key, "err_verify")

    def test_without_check(self):
        dev = self.device()
        err, res, progress, _f = self.flash(self.raw, lambda: os.open(dev, os.O_RDWR),
                                            verify=False)
        self.assertIsNone(err)
        self.assertFalse(res.checked)
        self.assertNotIn("verify", [p[0] for p in progress])

    def test_too_small(self):
        dev = self.device(1024)
        err, res, _p, _f = self.flash(self.raw, lambda: os.open(dev, os.O_RDWR),
                                      device_size=1024)
        self.assertEqual(err.key, "err_too_small")
        self.assertEqual(res.written, 0)

    def test_cancel(self):
        dev = self.device()
        out = {}
        loop = GLib.MainLoop()
        f = core.Flasher(lambda *a: None, lambda e, r: (out.update(error=e), loop.quit()))

        def slow_open():
            f.cancel()                  # si ferma prima del primo blocco
            return os.open(dev, os.O_RDWR)
        f.start(self.raw, slow_open)
        loop.run()
        self.assertEqual(out["error"].key, "cancelled")

    def test_dbus_errors(self):
        def refused():
            raise GLib.Error.new_literal(Gio.dbus_error_quark(), "NotAuthorizedDismissed", 0)
        err, _r, _p, _f = self.flash(self.raw, refused)
        self.assertEqual(err.key, "err_auth")


class Candidates(unittest.TestCase):
    def names(self, objs):
        return [d.device for d in core.candidates(objs)]

    def test_stick_yes_system_no(self):
        devs = core.candidates(_objects())
        self.assertEqual([d.device for d in devs], ["/dev/sdb"])
        self.assertEqual(devs[0].name, "SanDisk Ultra")
        self.assertEqual(devs[0].mounted, ["/media/me/FOTO"])
        self.assertEqual(devs[0].size, 16_000_000_000)

    def test_usb_disk_with_the_system_is_excluded(self):
        objs = _objects(**{f"{ROOT}/block_devices/sdb1": _part("sdb", ["/home"])})
        self.assertEqual(self.names(objs), [])

    def test_live_stick_is_excluded(self):
        objs = _objects(**{f"{ROOT}/block_devices/sdb1": _part("sdb", ["/run/live/medium"])})
        self.assertEqual(self.names(objs), [])

    def test_system_inside_encrypted_partition(self):
        objs = _objects(**{
            f"{ROOT}/block_devices/sdb1": _part("sdb"),
            f"{ROOT}/block_devices/dm_0": {
                B: {"Device": _bytes("/dev/dm-0"), "Drive": "/",
                    "CryptoBackingDevice": f"{ROOT}/block_devices/sdb1"},
                F: {"MountPoints": [_bytes("/")]}}})
        self.assertEqual(self.names(objs), [])

    def test_sd_card_reader(self):
        objs = _objects(**{f"{ROOT}/block_devices/mmcblk0": _disk("mmcblk0", "SD"),
                           f"{ROOT}/drives/SD": _drive("", "SD32G", "sdio", False)})
        self.assertEqual(self.names(objs), ["/dev/mmcblk0", "/dev/sdb"])

    def test_excluded_kinds(self):
        for over in ({f"{ROOT}/block_devices/sdb": _disk("sdb", "Stick", ReadOnly=True)},
                     {f"{ROOT}/block_devices/sdb": _disk("sdb", "Stick", Size=0)},
                     {f"{ROOT}/block_devices/sdb": _disk("sdb", "Stick", HintIgnore=True)},
                     {f"{ROOT}/drives/Stick": _drive(Optical=True)},
                     {f"{ROOT}/drives/Stick": _drive(bus="", removable=False)}):
            with self.subTest(over=list(over)):
                self.assertEqual(self.names(_objects(**over)), [])

    def test_labels(self):
        self.assertEqual(UD.clean_label("Le mie foto: 2026", "vfat"), "LE MIE FOTO")
        self.assertEqual(UD.clean_label("", "exfat"), "USB")
        self.assertEqual(UD.clean_label("Archivio fotografico", "exfat"), "Archivio fotogr")


# ── UDisks2 finto sul bus di sessione ─────────────────────────────────────────
FAKE_UDISKS = r'''
import json, os, sys
from gi.repository import Gio, GLib
LOG, DEV, SIZE = sys.argv[1], sys.argv[2], int(sys.argv[3])
R = "/org/freedesktop/UDisks2"
U = "org.freedesktop.UDisks2"
XML = """<node>
<interface name="org.freedesktop.DBus.ObjectManager">
  <method name="GetManagedObjects"><arg type="a{oa{sa{sv}}}" direction="out"/></method>
  <signal name="InterfacesAdded"><arg type="o"/><arg type="a{sa{sv}}"/></signal>
  <signal name="InterfacesRemoved"><arg type="o"/><arg type="as"/></signal>
</interface>
<interface name="org.freedesktop.UDisks2.Block">
  <method name="OpenDevice"><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/><arg type="h" direction="out"/></method>
  <method name="OpenForRestore"><arg type="a{sv}" direction="in"/><arg type="h" direction="out"/></method>
  <method name="OpenForBackup"><arg type="a{sv}" direction="in"/><arg type="h" direction="out"/></method>
  <method name="Format"><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/></method>
</interface>
<interface name="org.freedesktop.UDisks2.PartitionTable">
  <method name="CreatePartitionAndFormat"><arg type="t" direction="in"/><arg type="t" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/><arg type="o" direction="out"/></method>
</interface>
<interface name="org.freedesktop.UDisks2.Filesystem">
  <method name="Unmount"><arg type="a{sv}" direction="in"/></method>
</interface>
<interface name="org.freedesktop.UDisks2.Drive">
  <method name="PowerOff"><arg type="a{sv}" direction="in"/></method>
  <method name="Eject"><arg type="a{sv}" direction="in"/></method>
</interface>
</node>"""
NODE = Gio.DBusNodeInfo.new_for_xml(XML)
IFACE = {i.name: i for i in NODE.interfaces}
mounted = ["/media/me/FOTO"]
no_open_device = os.environ.get("FAKE_NO_OPENDEVICE") == "1"

def log(*a):
    with open(LOG, "a") as f:
        f.write(json.dumps(a) + "\n")

def ay(t):
    return GLib.Variant("ay", t.encode() + b"\0")

def objects():
    stick = R + "/block_devices/sdb"
    return {
        R + "/block_devices/sda": {"org.freedesktop.UDisks2.Block": {
            "Device": ay("/dev/sda"), "Drive": GLib.Variant("o", R + "/drives/Internal"),
            "Size": GLib.Variant("t", 500 * 10**9), "HintSystem": GLib.Variant("b", True)}},
        R + "/block_devices/sda1": {
            "org.freedesktop.UDisks2.Block": {"Device": ay("/dev/sda1"),
                                              "Drive": GLib.Variant("o", R + "/drives/Internal")},
            "org.freedesktop.UDisks2.Partition": {"Table": GLib.Variant("o", R + "/block_devices/sda")},
            "org.freedesktop.UDisks2.Filesystem": {"MountPoints": GLib.Variant("aay", [b"/\0"])}},
        R + "/drives/Internal": {"org.freedesktop.UDisks2.Drive": {
            "Vendor": GLib.Variant("s", "ATA"), "Model": GLib.Variant("s", "SSD"),
            "ConnectionBus": GLib.Variant("s", ""), "Removable": GLib.Variant("b", False)}},
        stick: {"org.freedesktop.UDisks2.Block": {
                    "Device": ay("/dev/sdb"), "Drive": GLib.Variant("o", R + "/drives/Stick"),
                    "Size": GLib.Variant("t", SIZE), "ReadOnly": GLib.Variant("b", False)},
                "org.freedesktop.UDisks2.PartitionTable": {"Type": GLib.Variant("s", "dos")}},
        stick + "1": {
            "org.freedesktop.UDisks2.Block": {"Device": ay("/dev/sdb1"),
                                              "Drive": GLib.Variant("o", R + "/drives/Stick")},
            "org.freedesktop.UDisks2.Partition": {"Table": GLib.Variant("o", stick)},
            "org.freedesktop.UDisks2.Filesystem": {
                "MountPoints": GLib.Variant("aay", [m.encode() + b"\0" for m in mounted])}},
        R + "/drives/Stick": {"org.freedesktop.UDisks2.Drive": {
            "Vendor": GLib.Variant("s", "Kingston"), "Model": GLib.Variant("s", "DataTraveler"),
            "ConnectionBus": GLib.Variant("s", "usb"), "Removable": GLib.Variant("b", True)}},
    }

def handler(conn, sender, path, iface, method, params, inv):
    args = params.unpack()
    if method == "GetManagedObjects":
        inv.return_value(GLib.Variant("(a{oa{sa{sv}}})", (objects(),)))
        return
    log(path.rsplit("/", 1)[1], method, args)
    if method in ("OpenDevice", "OpenForRestore", "OpenForBackup"):
        if method == "OpenDevice" and no_open_device:
            inv.return_dbus_error("org.freedesktop.DBus.Error.UnknownMethod", "no")
            return
        if mounted:
            inv.return_dbus_error("org.freedesktop.UDisks2.Error.DeviceBusy", "mounted")
            return
        mode = {"OpenForRestore": os.O_WRONLY, "OpenForBackup": os.O_RDONLY}.get(method, os.O_RDWR)
        fd = os.open(DEV, mode)
        fds = Gio.UnixFDList.new_from_array([fd])
        inv.return_value_with_unix_fd_list(GLib.Variant("(h)", (0,)), fds)
        return
    if method == "Unmount":
        mounted.clear()
    if method == "CreatePartitionAndFormat":
        inv.return_value(GLib.Variant("(o)", (path + "1",)))
        return
    inv.return_value(None)

def acquired(conn, name):
    paths = {R: ["org.freedesktop.DBus.ObjectManager"]}
    for p, ifaces in objects().items():
        paths[p] = [i for i in ifaces if i in IFACE and i != "org.freedesktop.UDisks2.Partition"]
    for p, names in paths.items():
        for n in names:
            conn.register_object(p, IFACE[n], handler, None, None)

def name_ok(conn, name):
    log("ready")

Gio.bus_own_name(Gio.BusType.SESSION, U, Gio.BusNameOwnerFlags.NONE, acquired, name_ok, None)
GLib.MainLoop().run()
'''


def _session_bus():
    try:
        return Gio.bus_get_sync(Gio.BusType.SESSION, None)
    except GLib.Error:
        return None


class FakeUDisks:
    """Il servizio finto in un processo suo, e la connessione per parlargli."""

    def __init__(self, tmp, size, **env):
        self.log = os.path.join(tmp, "udisks.log")
        self.dev = os.path.join(tmp, "sdb")
        with open(self.dev, "wb") as f:
            f.write(b"\x5a" * size)
        script = os.path.join(tmp, "fake_udisks.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write(FAKE_UDISKS)
        self.proc = subprocess.Popen([sys.executable, script, self.log, self.dev, str(size)],
                                     env={**os.environ, **env})
        end = time.monotonic() + 10
        while time.monotonic() < end and not self.calls("ready"):
            time.sleep(0.05)
        if not self.calls("ready"):
            self.close()
            raise unittest.SkipTest("il servizio UDisks2 finto non parte")
        self.bus = _session_bus()

    def entries(self):
        import json
        try:
            with open(self.log, encoding="utf-8") as f:
                return [json.loads(line) for line in f]
        except OSError:
            return []

    def calls(self, method):
        return [e for e in self.entries() if method in e]

    def close(self):
        self.proc.terminate()
        self.proc.wait(5)


@unittest.skipIf(_session_bus() is None, "serve un bus di sessione (dbus-run-session)")
class UDisksProtocol(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fake = FakeUDisks(self.tmp.name, 4 * 1024 * 1024)
        self.ud = UD.UDisks(self.fake.bus)

    def tearDown(self):
        self.fake.close()
        self.tmp.cleanup()

    def test_list_unmount_open_write_read(self):
        devs = self.ud.devices()
        self.assertEqual([(d.device, d.name, d.mounted) for d in devs],
                         [("/dev/sdb", "Kingston DataTraveler", ["/media/me/FOTO"])])
        dev = devs[0]
        with self.assertRaises(GLib.Error):          # montata: occupata
            self.ud.open_rw(dev)
        self.ud.unmount_all(dev)
        self.assertEqual(self.fake.calls("Unmount")[0][0], "sdb1")
        fd, readable = self.ud.open_rw(dev)
        self.assertTrue(readable)
        opened = self.fake.calls("OpenDevice")[-1]
        self.assertEqual(opened[2][0], "rw")
        self.assertEqual(opened[2][1], {"flags": os.O_EXCL})
        os.write(fd, b"RUSCA")
        os.lseek(fd, 0, os.SEEK_SET)
        self.assertEqual(os.read(fd, 5), b"RUSCA")
        os.close(fd)

    def test_restore_and_power_off(self):
        dev = self.ud.devices()[0]
        self.ud.restore(dev, "vfat", "chiavetta")
        fmt = self.fake.calls("Format")[0]
        self.assertEqual((fmt[0], fmt[2][0]), ("sdb", "dos"))
        part = self.fake.calls("CreatePartitionAndFormat")[0][2]
        self.assertEqual(part[:3], [1024 * 1024, 0, "0x0c"])
        self.assertEqual((part[5], part[6]["label"]), ("vfat", "CHIAVETTA"))
        self.ud.power_off(dev)
        self.assertEqual(self.fake.calls("PowerOff")[0][0], "Stick")


@unittest.skipIf(_session_bus() is None, "serve un bus di sessione (dbus-run-session)")
class UDisksOld(unittest.TestCase):
    """Un UDisks2 senza OpenDevice: scrittura con OpenForRestore, controllo
    con OpenForBackup."""

    def test_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeUDisks(tmp, 2 * 1024 * 1024, FAKE_NO_OPENDEVICE="1")
            try:
                ud = UD.UDisks(fake.bus)
                dev = ud.devices()[0]
                ud.unmount_all(dev)
                data = os.urandom(1024 * 1024)
                image = os.path.join(tmp, "x.img")
                with open(image, "wb") as f:
                    f.write(data)
                out = {}
                loop = GLib.MainLoop()
                fl = core.Flasher(lambda *a: None,
                                  lambda e, r: (out.update(e=e, r=r), loop.quit()))
                fl.start(image, lambda: ud.open_rw(dev), lambda: ud.open_read(dev))
                loop.run()
                self.assertIsNone(out["e"])
                self.assertTrue(out["r"].checked)
                self.assertEqual(len(fake.calls("OpenForRestore")), 1)
                self.assertEqual(len(fake.calls("OpenForBackup")), 1)
            finally:
                fake.close()


@unittest.skipIf(ui is None, "GTK 4 e libadwaita non disponibili")
@unittest.skipIf(_session_bus() is None, "serve un bus di sessione (dbus-run-session)")
class Window(unittest.TestCase):
    """La finestra vera con il servizio UDisks2 finto."""

    @classmethod
    def setUpClass(cls):
        if Gdk.Display.get_default() is None:
            raise unittest.SkipTest("nessuno schermo (prova con xvfb-run)")
        Adw.init()
        cls.app = Adw.Application(application_id="org.ruscalinux.Test.RuscaFlash",
                                  flags=Gio.ApplicationFlags.NON_UNIQUE)
        cls.app.register(None)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.fake = FakeUDisks(t, 6 * 1024 * 1024)
        self.saved = (ui.CONFIG_DIR, ui.CONFIG_FILE)
        ui.CONFIG_DIR = os.path.join(t, "config")
        ui.CONFIG_FILE = os.path.join(ui.CONFIG_DIR, "settings.json")
        self.data = os.urandom(3 * 1024 * 1024 + 77)
        self.image = os.path.join(t, "ruscalinux-paperjet-2.00.0-amd64.iso")
        with open(self.image, "wb") as f:
            f.write(self.data)
        with open(self.image + ".sha256", "w") as f:
            f.write(hashlib.sha256(self.data).hexdigest() + "  " + os.path.basename(self.image))
        self.win = ui.FlashWindow(self.app, UD.UDisks(self.fake.bus))
        self.win.present()
        self.dialogs = []
        Adw.AlertDialog.present = lambda d, parent=None: self.dialogs.append(d)

    def tearDown(self):
        del Adw.AlertDialog.present
        self.win._force_close = True
        if not self.win.flasher.running:
            self.win.close()
        self.wait(lambda: False, 0.2)
        ui.CONFIG_DIR, ui.CONFIG_FILE = self.saved
        self.fake.close()
        self.tmp.cleanup()

    def wait(self, cond, seconds=20):
        ctx = GLib.MainContext.default()
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            while ctx.pending():
                ctx.iteration(False)
            if cond():
                return True
            time.sleep(0.01)
        return cond()

    def enabled(self, name):
        return self.win.lookup_action(name).get_enabled()

    def answer(self, response):
        dialog = self.dialogs.pop()
        dialog.emit("response", response)
        return dialog

    def test_write_check_and_eject(self):
        w = self.win
        self.assertEqual(w.device.device, "/dev/sdb")      # l'unica: già scelta
        self.assertFalse(self.enabled("write"))            # manca l'immagine
        w.set_image(self.image)
        self.assertIn("RuscaLinux 2.00.0", w.image_row.get_subtitle())
        self.assertEqual(w.hash_row.get_text(), hashlib.sha256(self.data).hexdigest())
        self.assertTrue(self.enabled("write"))
        w.hash_row.set_text("abc")                          # impronta non valida
        self.assertFalse(self.enabled("write"))
        w.hash_row.set_text(hashlib.sha256(self.data).hexdigest())
        w.activate_action("win.write")
        dialog = self.dialogs[-1]
        self.assertIn("/dev/sdb", dialog.get_body())
        self.assertIn("/media/me/FOTO", dialog.get_body())  # le cartelle aperte
        self.answer("write")
        self.assertTrue(self.wait(lambda: w.stack.get_visible_child_name() == "end"))
        self.assertEqual(w.end_page.get_title(), ui._("done_title"))
        self.assertTrue(w.end_page.get_description().startswith(ui._("done_checked")))
        with open(self.fake.dev, "rb") as f:
            self.assertEqual(f.read(len(self.data)), self.data)
        self.assertEqual(len(self.fake.calls("OpenDevice")), 1)   # un solo accesso
        w.activate_action("win.eject")
        self.assertTrue(self.wait(lambda: self.fake.calls("PowerOff")))
        self.assertTrue(self.wait(lambda: w.stack.get_visible_child_name() == "choose"))

    def test_cancel_confirmation_writes_nothing(self):
        self.win.set_image(self.image)
        self.win.activate_action("win.write")
        self.answer("cancel")
        self.wait(lambda: False, 0.3)
        self.assertEqual(self.fake.calls("OpenDevice"), [])
        self.assertEqual(self.win.stack.get_visible_child_name(), "choose")

    def test_too_small_device_is_not_selectable(self):
        big = os.path.join(self.tmp.name, "grande.img")
        with open(big, "wb") as f:
            f.truncate(7 * 1024 * 1024)
        self.win.set_image(big)
        self.assertFalse(self.enabled("write"))

    def test_bad_file_hash(self):
        self.win.set_image(self.image)
        self.win.hash_row.set_text("1" * 64)
        self.win.activate_action("win.write")
        self.answer("write")
        self.assertTrue(self.wait(lambda: self.win.stack.get_visible_child_name() == "end"))
        self.assertEqual(self.win.end_page.get_title(), ui._("error_title"))

    def test_restore(self):
        self.win.activate_action("win.restore")
        dialog = self.dialogs[-1]
        group = dialog.get_extra_child()
        rows = []
        child = group.get_first_child()
        stack = [child]
        while stack:                                    # trova le righe nel gruppo
            c = stack.pop()
            if c is None:
                continue
            if isinstance(c, (Adw.ComboRow, Adw.EntryRow)):
                rows.append(c)
            stack += [c.get_first_child(), c.get_next_sibling()]
        combo = next(r for r in rows if isinstance(r, Adw.ComboRow))
        entry = next(r for r in rows if isinstance(r, Adw.EntryRow))
        combo.set_selected(1)
        entry.set_text("Archivio")
        self.answer("restore")
        self.assertTrue(self.wait(lambda: self.fake.calls("CreatePartitionAndFormat")))
        part = self.fake.calls("CreatePartitionAndFormat")[0][2]
        self.assertEqual((part[2], part[5], part[6]["label"]), ("0x07", "exfat", "Archivio"))
        self.assertTrue(self.wait(lambda: not self.win.busy))
        self.assertEqual(self.win.stack.get_visible_child_name(), "choose")


class Package(unittest.TestCase):
    def test_tools_folder_and_files(self):
        with open(os.path.join(APP, "make-deb.sh"), encoding="utf-8") as f:
            mk = f.read()
        self.assertIn("Categories=GTK;GNOME;Utility;X-RuscaTools;", mk)
        self.assertIn("udisks2", mk)
        for name in ("flash_core.py", "udisks_devices.py"):
            self.assertIn(f'"$SRC_DIR/{name}"', mk)
        with open(os.path.join(APP, "ruscaflash.py"), encoding="utf-8") as f:
            self.assertIn('APP_VERSION = "2.00.0"', f.read())

    def test_no_network(self):
        """Regola 11.1: RuscaFlash non usa la rete."""
        for name in ("ruscaflash.py", "flash_core.py", "udisks_devices.py"):
            with open(os.path.join(APP, name), encoding="utf-8") as f:
                text = f.read()
            for word in ("socket", "urllib", "http.client", "requests", "Soup"):
                self.assertNotIn(word, text, name)

    def test_same_style_as_other_tools(self):
        with open(os.path.join(APP, "style.css"), "rb") as a, \
                open(os.path.join(REPO, "apps", "ruscacleaner", "style.css"), "rb") as b:
            self.assertEqual(a.read(), b.read())


if __name__ == "__main__":
    unittest.main()
