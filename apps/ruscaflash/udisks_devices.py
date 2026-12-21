# -*- coding: utf-8 -*-
# udisks_devices.py — RuscaFlash 2.00.0 — GPL-3.0-or-later
#
# I dispositivi, con UDisks2 sul bus di sistema: elenco, smontaggio,
# apertura del disco (polkit chiede la password: RuscaFlash non gira mai
# come root) e ripristino della chiavetta come disco normale.
import os

from gi.repository import Gio, GLib

import flash_core as core

BUS = "org.freedesktop.UDisks2"
ROOT = "/org/freedesktop/UDisks2"
I_BLOCK = BUS + ".Block"
I_FS = BUS + ".Filesystem"
I_PT = BUS + ".PartitionTable"
I_PART = BUS + ".Partition"
I_ENC = BUS + ".Encrypted"
I_DRIVE = BUS + ".Drive"
INTERACTIVE = Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION
LONG = GLib.MAXINT                  # la richiesta della password può durare


class UDisks:
    def __init__(self, connection=None):
        self.bus = connection or Gio.bus_get_sync(Gio.BusType.SYSTEM, None)

    def _call(self, path, iface, method, args, reply=None, timeout=LONG):
        res = self.bus.call_sync(BUS, path, iface, method, args,
                                 GLib.VariantType.new(reply) if reply else None,
                                 INTERACTIVE, timeout, None)
        return res.unpack() if res is not None else None

    def objects(self):
        return self._call(ROOT, "org.freedesktop.DBus.ObjectManager", "GetManagedObjects",
                          None, "(a{oa{sa{sv}}})", 5000)[0]

    def devices(self):
        """I dischi che si possono scrivere (flash_core.candidates)."""
        return core.candidates(self.objects())

    def watch(self, callback):
        """callback() quando si inserisce o si toglie qualcosa."""
        ids = [self.bus.signal_subscribe(BUS, "org.freedesktop.DBus.ObjectManager", sig,
                                         ROOT, None, Gio.DBusSignalFlags.NONE,
                                         lambda *_a: callback())
               for sig in ("InterfacesAdded", "InterfacesRemoved")]
        return lambda: [self.bus.signal_unsubscribe(i) for i in ids]

    def unmount_all(self, device):
        """Smonta le partizioni del disco e chiude quelle cifrate."""
        objs = self.objects()
        for path, _mounts in device.partitions:
            ifaces = objs.get(path, {})
            # Prima ciò che sta dentro un contenitore cifrato aperto.
            for cpath, cifaces in objs.items():
                if cifaces.get(I_BLOCK, {}).get("CryptoBackingDevice") == path and \
                        cifaces.get(I_FS, {}).get("MountPoints"):
                    self._call(cpath, I_FS, "Unmount", GLib.Variant("(a{sv})", ({},)))
            if ifaces.get(I_FS, {}).get("MountPoints"):
                self._call(path, I_FS, "Unmount", GLib.Variant("(a{sv})", ({},)))
            if I_ENC in ifaces and ifaces[I_ENC].get("CleartextDevice", "/") != "/":
                self._call(path, I_ENC, "Lock", GLib.Variant("(a{sv})", ({},)))

    def _open_fd(self, path, method, args):
        res, fds = self.bus.call_with_unix_fd_list_sync(
            BUS, path, I_BLOCK, method, args, GLib.VariantType.new("(h)"),
            INTERACTIVE, LONG, None, None)
        return fds.get(res.unpack()[0])

    def open_rw(self, device):
        """Il disco aperto in lettura e scrittura, in esclusiva: si scrive e
        poi si rilegge con lo stesso descrittore. Con un UDisks2 che non ha
        OpenDevice (prima della 2.7.3) si ripiega su OpenForRestore (solo
        scrittura): il controllo riaprirà il disco con OpenForBackup.
        Restituisce (fd, rileggibile)."""
        try:
            fd = self._open_fd(device.block_path, "OpenDevice",
                               GLib.Variant("(sa{sv})", ("rw", {
                                   "flags": GLib.Variant("i", os.O_EXCL)})))
            return fd, True
        except GLib.Error as e:
            if "UnknownMethod" not in str(e) and "flags" not in str(e).lower():
                raise
        try:
            fd = self._open_fd(device.block_path, "OpenDevice",
                               GLib.Variant("(sa{sv})", ("rw", {})))
            return fd, True
        except GLib.Error as e:
            if "UnknownMethod" not in str(e):
                raise
        fd = self._open_fd(device.block_path, "OpenForRestore",
                           GLib.Variant("(a{sv})", ({},)))
        return fd, False

    def open_read(self, device):
        return self._open_fd(device.block_path, "OpenForBackup", GLib.Variant("(a{sv})", ({},)))

    def restore(self, device, fstype="vfat", label="USB"):
        """La chiavetta torna un disco normale: una tabella delle partizioni
        nuova (MBR, la legge qualunque computer, TV o autoradio) e una sola
        partizione grande quanto il disco, FAT32 o exFAT."""
        self.unmount_all(device)
        self._call(device.block_path, I_BLOCK, "Format",
                   GLib.Variant("(sa{sv})", ("dos", {
                       "erase": GLib.Variant("s", ""),
                   })))
        part_type = "0x0c" if fstype == "vfat" else "0x07"
        label = clean_label(label, fstype)
        self._call(device.block_path, I_PT, "CreatePartitionAndFormat",
                   GLib.Variant("(ttssa{sv}sa{sv})", (
                       1024 * 1024, 0, part_type, "", {}, fstype,
                       {"label": GLib.Variant("s", label),
                        "no-block": GLib.Variant("b", False)})),
                   "(o)")

    def power_off(self, device):
        """Espelle la chiavetta in modo che si possa togliere."""
        try:
            self._call(device.drive_path, I_DRIVE, "PowerOff", GLib.Variant("(a{sv})", ({},)))
        except GLib.Error:
            self._call(device.drive_path, I_DRIVE, "Eject", GLib.Variant("(a{sv})", ({},)))


def clean_label(label, fstype):
    """L'etichetta del disco: FAT32 vuole al massimo 11 caratteri, maiuscoli
    e senza alcuni segni; exFAT 15 caratteri."""
    label = (label or "").strip()
    if fstype == "vfat":
        label = "".join(c for c in label.upper() if c not in '"*+,./:;<=>?[\\]|')[:11]
    else:
        label = label[:15]
    return label or "USB"


def is_auth_cancel(error):
    """Vero se l'utente ha chiuso la richiesta della password."""
    text = str(error)
    return "NotAuthorizedDismissed" in text or "NotAuthorizedCanceled" in text or \
        "dismissed" in text.lower()
