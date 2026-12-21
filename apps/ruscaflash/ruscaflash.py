#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# RuscaFlash 2.00.0 — GPL-3.0-or-later — © 2026 Nunzio Curcuruto
#
# Scrive un'immagine di avvio (la ISO di RuscaLinux, o qualunque .iso o .img,
# anche compressa .xz o .gz) su una chiavetta USB o una scheda SD, controlla
# la copia e, quando la chiavetta serve di nuovo per i file, la riporta a
# disco normale (FAT32 o exFAT).
#
#   * Solo da un file: RuscaFlash non scarica niente e non usa la rete.
#   * Non gira come root: il disco lo apre UDisks2, e la password la chiede
#     polkit, la finestra di sistema di GNOME.
#   * Solo dischi USB e schede SD, mai il disco del sistema in uso né la
#     chiavetta da cui si è avviata la sessione live (flash_core.candidates).
#   * Il controllo della copia rilegge solo la lunghezza dell'immagine, subito
#     dopo averla scritta: vedi flash_core.py, in testa.
import json
import os
import sys
import threading
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

BASE_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, BASE_DIR)

import flash_core as core  # noqa: E402

try:
    import udisks_devices
except ImportError:          # pragma: no cover
    udisks_devices = None

APP_ID = "org.ruscalinux.RuscaFlash"
APP_NAME = "RuscaFlash"
APP_VERSION = "2.00.0"
STYLE_SRC = os.path.join(BASE_DIR, "style.css")
ICON_SRC = os.path.join(BASE_DIR, "ruscaflash.svg")
LANG_DIR = os.path.join(BASE_DIR, "lang")
CONFIG_DIR = os.path.join(GLib.get_user_config_dir(), "ruscaflash")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")
DEFAULTS = {"folder": "", "verify": True, "width": 560, "height": 720, "maximized": False}
BIG_DISK = 256 * 1000 ** 3       # oltre: «controlla che non sia il disco dei backup»
DECIMAL_COMMA = {"it", "de", "fr", "es", "pt", "ru", "uk", "pl", "cs", "nl", "sv", "ro",
                 "hu", "el", "fi", "id", "tr", "vi"}


# ── Traduzioni dell'interfaccia (lang/xx.json, ripiego en.json) ──────────────
LANG_ALIASES = {"zh_HK": "zh_TW", "zh_MO": "zh_TW", "zh_SG": "zh_CN", "zh": "zh_CN",
                "pt": "pt_BR", "sk": "cs"}


def _load_strings():
    def read(code):
        try:
            with open(os.path.join(LANG_DIR, f"{code}.json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}
    strings = read("en")
    for name in GLib.get_language_names():
        base = name.split(".")[0].split("@")[0]
        lang = base.split("_")[0]
        for code in (base, LANG_ALIASES.get(base), lang, LANG_ALIASES.get(lang)):
            if not code:
                continue
            if code in ("C", "POSIX", "en"):
                return strings, "en"
            data = read(code)
            if data:
                strings.update(data)
                return strings, code
    return strings, "en"


_STRINGS, LANG = _load_strings()


def _(key, **fields):
    text = _STRINGS.get(key, key)
    try:
        return text.format(**fields) if fields else text
    except (KeyError, IndexError, ValueError):
        return text


def size_text(n):
    return core.human_size(n, LANG.split("_")[0] in DECIMAL_COMMA)


def theme_has_icon(name=APP_ID):
    display = Gdk.Display.get_default()
    return display is not None and Gtk.IconTheme.get_for_display(display).has_icon(name)


def ensure_icon():
    dest = os.path.join(GLib.get_user_data_dir(), "icons", "hicolor", "scalable",
                        "apps", f"{APP_ID}.svg")
    if os.path.exists(dest) or not os.path.isfile(ICON_SRC):
        return
    try:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(ICON_SRC, "rb") as s, open(dest, "wb") as d:
            d.write(s.read())
    except OSError:
        pass


def apply_style():
    if os.path.isfile(STYLE_SRC):
        provider = Gtk.CssProvider()
        provider.load_from_path(STYLE_SRC)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def load_settings():
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            data = json.load(f)
        for k, v in data.items():
            if k in cfg and isinstance(v, type(cfg[k])):
                cfg[k] = v
    except (OSError, ValueError, AttributeError):
        pass
    return cfg


def save_settings(cfg):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        tmp = CONFIG_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        os.replace(tmp, CONFIG_FILE)
    except OSError:
        pass


def error_text(err):
    """Il messaggio di un FlashError, con il dettaglio tecnico se c'è."""
    if err.key == "err_file_hash":
        return _("err_file_hash")
    text = _(err.key)
    return f"{text}\n\n{err.detail}" if err.detail and err.key in ("err_write", "err_open",
                                                                  "err_image") else text


def show_about_dialog(parent, tr, app_id, app_name, version, description, has_icon,
                      components=()):
    """Finestra «Informazioni» comune alle RuscaLinux OS Apps (sezioni 3.10 e 12)."""
    def open_uri(_row, uri):
        def done(launcher, result):
            try:
                launcher.launch_finish(result)
            except GLib.Error:
                pass
        Gtk.UriLauncher.new(uri).launch(parent, None, done)

    nav = Adw.NavigationView()

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                  margin_top=12, margin_bottom=24, margin_start=24, margin_end=24)
    icon = Gtk.Image(icon_name=app_id if has_icon else "application-x-executable",
                     pixel_size=128, margin_bottom=12)
    icon.add_css_class("icon-dropshadow")
    box.append(icon)
    for text, css in ((app_name, "title-1"), (version, "dim-label"),
                      (description, "body")):
        label = Gtk.Label(label=text, wrap=True, justify=Gtk.Justification.CENTER)
        label.add_css_class(css)
        box.append(label)

    links = Adw.PreferencesGroup(margin_top=18)
    for title, subtitle, uri in (
            (tr("about_website"), "www.ruscalinux.org", "https://www.ruscalinux.org/"),
            (tr("about_support"), "info@ruscalinux.org", "mailto:info@ruscalinux.org"),
            (tr("about_license"), "GNU GPL 3.0", "https://www.gnu.org/licenses/gpl-3.0.html")):
        row = Adw.ActionRow(title=title, subtitle=subtitle, activatable=True)
        row.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
        row.connect("activated", open_uri, uri)
        links.add(row)
    note_row = Adw.ActionRow(title=tr("dev_note_title"), activatable=True)
    note_row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
    links.add(note_row)
    box.append(links)

    if components:
        ext = Adw.PreferencesGroup(title=tr("about_components"), margin_top=12)
        for name, licence, uri in components:
            row = Adw.ActionRow(title=name, subtitle=licence, activatable=True)
            row.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
            row.connect("activated", open_uri, uri)
            ext.add(row)
        box.append(ext)

    copyright_label = Gtk.Label(label="© 2026 Nunzio Curcuruto", margin_top=12)
    copyright_label.add_css_class("caption")
    copyright_label.add_css_class("dim-label")
    box.append(copyright_label)

    scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                  propagate_natural_height=True, child=box)
    view = Adw.ToolbarView(content=scroller)
    view.add_top_bar(Adw.HeaderBar(show_title=False))
    nav.add(Adw.NavigationPage(title=app_name, child=view))

    note_label = Gtk.Label(label=tr("ai_note"), wrap=True, xalign=0, valign=Gtk.Align.START,
                           margin_top=12, margin_bottom=24, margin_start=24, margin_end=24)
    note_label.add_css_class("body")
    note_view = Adw.ToolbarView(content=note_label)
    note_view.add_top_bar(Adw.HeaderBar())
    note_page = Adw.NavigationPage(title=tr("dev_note_title"), child=note_view)
    note_row.connect("activated", lambda _row: nav.push(note_page))

    Adw.Dialog(title=app_name, content_width=420, child=nav).present(parent)


# ── Finestra principale ──────────────────────────────────────────────────────
class FlashWindow(Adw.ApplicationWindow):
    """Tre pagine: la scelta (immagine, dispositivo, controllo), il lavoro
    (avanzamento) e la fine (fatto o errore). Il pulsante «Scrivi» sta nella
    barra in basso, sempre visibile."""

    def __init__(self, app, backend=None):
        super().__init__(application=app, title=APP_NAME)
        self.cfg = load_settings()
        self.set_default_size(self.cfg["width"], self.cfg["height"])
        self.set_size_request(360, 400)
        if self.cfg["maximized"]:
            self.maximize()
        if theme_has_icon():
            self.set_icon_name(APP_ID)
        self.backend = backend
        if self.backend is None and udisks_devices is not None:
            try:
                self.backend = udisks_devices.UDisks()
            except GLib.Error:
                self.backend = None
        self.image = None
        self.image_size = None
        self.devices = []
        self.device = None
        self.flasher = core.Flasher(self._on_progress, self._on_done)
        self.busy = False
        self._force_close = False
        self._inhibit = 0
        self._started = 0.0
        self._unwatch = None
        self._refresh_source = 0

        for name, callback in (("open", lambda *_a: self.choose_image()),
                               ("refresh", lambda *_a: self.refresh_devices()),
                               ("write", lambda *_a: self.ask_write()),
                               ("restore", lambda *_a: self.ask_restore()),
                               ("shortcuts", lambda *_a: self.show_shortcuts()),
                               ("about", lambda *_a: self.show_about()),
                               ("back", lambda *_a: self.go_back()),
                               ("eject", lambda *_a: self.eject()),
                               ("stop", lambda *_a: self.ask_stop())):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", callback)
            self.add_action(action)

        # --- barra del titolo -------------------------------------------------
        header = Adw.HeaderBar()
        refresh = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text=_("refresh"),
                             action_name="win.refresh")
        header.pack_start(refresh)
        menu = Gio.Menu()
        tools = Gio.Menu()
        tools.append(_("restore_menu"), "win.restore")
        menu.append_section(None, tools)
        app_menu = Gio.Menu()
        app_menu.append(_("shortcuts"), "win.shortcuts")
        app_menu.append(_("about"), "win.about")
        menu.append_section(None, app_menu)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu,
                                       primary=True, tooltip_text=_("main_menu")))

        # --- pagina della scelta ------------------------------------------------
        page = Adw.PreferencesPage()
        intro = Adw.PreferencesGroup(description=_("intro"))
        page.add(intro)

        img_group = Adw.PreferencesGroup(title=_("group_image"))
        self.image_row = Adw.ActionRow(title=_("no_image"), subtitle=_("no_image_sub"),
                                       subtitle_lines=3, activatable=True)
        self.image_row.add_prefix(Gtk.Image(icon_name="media-optical-symbolic"))
        choose = Gtk.Button(label=_("choose"), valign=Gtk.Align.CENTER,
                            action_name="win.open")
        self.image_row.add_suffix(choose)
        self.image_row.set_activatable_widget(choose)
        img_group.add(self.image_row)
        self.hash_row = Adw.EntryRow(title=_("hash_title"))
        self.hash_row.connect("changed", lambda *_a: self.update_state())
        img_group.add(self.hash_row)
        self.hash_note = Gtk.Label(label=_("hash_note"), wrap=True, xalign=0,
                                   margin_top=6, margin_start=12, margin_end=12)
        self.hash_note.add_css_class("dim-label")
        self.hash_note.add_css_class("caption")
        img_group.add(self.hash_note)
        page.add(img_group)

        self.dev_group = Adw.PreferencesGroup(title=_("group_device"),
                                              description=_("device_desc"))
        self.dev_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.dev_list.add_css_class("boxed-list")
        self.dev_group.add(self.dev_list)
        page.add(self.dev_group)

        opt_group = Adw.PreferencesGroup()
        self.verify_row = Adw.SwitchRow(title=_("verify_title"), subtitle=_("verify_sub"),
                                        active=self.cfg["verify"])
        opt_group.add(self.verify_row)
        page.add(opt_group)

        # --- pagina del lavoro ------------------------------------------------
        self.work_page = Adw.StatusPage(icon_name="media-removable-symbolic")
        work_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                           halign=Gtk.Align.CENTER, width_request=320)
        self.progress = Gtk.ProgressBar(show_text=True)
        self.progress_label = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER)
        self.progress_label.add_css_class("dim-label")
        self.progress_label.add_css_class("numeric")
        stop = Gtk.Button(label=_("stop"), halign=Gtk.Align.CENTER, action_name="win.stop")
        stop.add_css_class("pill")
        for w in (self.progress, self.progress_label, stop):
            work_box.append(w)
        self.work_page.set_child(work_box)

        # --- pagina della fine ------------------------------------------------
        self.end_page = Adw.StatusPage()
        end_box = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        self.eject_button = Gtk.Button(label=_("eject"), action_name="win.eject")
        self.eject_button.add_css_class("pill")
        self.eject_button.add_css_class("suggested-action")
        back = Gtk.Button(label=_("back"), action_name="win.back")
        back.add_css_class("pill")
        end_box.append(self.eject_button)
        end_box.append(back)
        self.end_page.set_child(end_box)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_named(page, "choose")
        self.stack.add_named(self.work_page, "work")
        self.stack.add_named(self.end_page, "end")

        # --- barra in basso ---------------------------------------------------
        self.write_button = Gtk.Button(label=_("write"), action_name="win.write")
        self.write_button.add_css_class("destructive-action")
        self.summary = Gtk.Label(xalign=0, wrap=True, hexpand=True, margin_start=6)
        self.summary.add_css_class("dim-label")
        self.write_button.set_margin_end(6)
        self.action_bar = Gtk.ActionBar()
        self.action_bar.pack_start(self.summary)
        self.action_bar.pack_end(self.write_button)

        self.toasts = Adw.ToastOverlay(child=self.stack)
        view = Adw.ToolbarView(content=self.toasts)
        view.add_top_bar(header)
        view.add_bottom_bar(self.action_bar)
        self.set_content(view)
        self.connect("close-request", self._on_close)

        if self.backend is not None:
            try:
                self._unwatch = self.backend.watch(self._devices_changed)
            except (GLib.Error, AttributeError):
                self._unwatch = None
        self.refresh_devices()
        self.update_state()

    # -- immagine --------------------------------------------------------------
    def choose_image(self):
        if self.busy:
            return
        dialog = Gtk.FileDialog(title=_("choose_title"), modal=True)
        images = Gtk.FileFilter(name=_("filter_images"))
        for ext in ("iso", "img", "raw", "xz", "gz"):
            images.add_suffix(ext)
        everything = Gtk.FileFilter(name=_("filter_all"))
        everything.add_pattern("*")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(images)
        filters.append(everything)
        dialog.set_filters(filters)
        dialog.set_default_filter(images)
        folder = self.cfg["folder"] or GLib.get_user_special_dir(
            GLib.UserDirectory.DIRECTORY_DOWNLOAD) or GLib.get_home_dir()
        if os.path.isdir(folder):
            dialog.set_initial_folder(Gio.File.new_for_path(folder))

        def done(d, result):
            try:
                f = d.open_finish(result)
            except GLib.Error:
                return
            if f is not None and f.get_path():
                self.set_image(f.get_path())
        dialog.open(self, None, done)

    def set_image(self, path):
        if not os.path.isfile(path):
            self.toasts.add_toast(Adw.Toast(title=_("err_not_file")))
            return
        self.image = path
        self.cfg["folder"] = os.path.dirname(path)
        self.image_size = core.image_size(path)
        name = os.path.basename(path)
        parts = []
        version = core.ruscalinux_version(path)
        if version:
            parts.append(_("is_ruscalinux", version=version))
        if self.image_size is not None:
            parts.append(size_text(self.image_size))
        else:
            parts.append(_("size_compressed", size=size_text(os.path.getsize(path))))
        if not core.is_image(path):
            parts.append(_("not_image_ext"))
        self.image_row.set_title(GLib.markup_escape_text(name))
        self.image_row.set_subtitle(" · ".join(parts))
        expected, source = core.expected_hash(path)
        if expected:
            self.hash_row.set_text(expected)
            self.hash_note.set_label(_("hash_from", file=source))
        else:
            self.hash_row.set_text("")
            self.hash_note.set_label(_("hash_note"))
        self.fill_devices()
        self.update_state()

    # -- dispositivi -----------------------------------------------------------
    def _devices_changed(self):
        # I segnali arrivano a raffica (un disco, poi le sue partizioni).
        if self._refresh_source:
            GLib.source_remove(self._refresh_source)

        def later():
            self._refresh_source = 0
            if not self.busy:
                self.refresh_devices()
            return False
        self._refresh_source = GLib.timeout_add(400, later)

    def refresh_devices(self):
        if self.busy:
            return
        try:
            self.devices = self.backend.devices() if self.backend is not None else []
        except GLib.Error:
            self.devices = []
        current = self.device.device if self.device else None
        self.device = next((d for d in self.devices if d.device == current), None)
        if self.device is None and len(self.devices) == 1 and self.fits(self.devices[0]):
            self.device = self.devices[0]
        self.fill_devices()
        self.update_state()

    def fits(self, dev):
        return self.image_size is None or self.image_size <= dev.size

    def fill_devices(self):
        while (child := self.dev_list.get_first_child()) is not None:
            self.dev_list.remove(child)
        if self.backend is None:
            row = Adw.ActionRow(title=_("no_udisks"), subtitle=_("no_udisks_sub"))
            row.add_prefix(Gtk.Image(icon_name="dialog-warning-symbolic"))
            self.dev_list.append(row)
            return
        if not self.devices:
            row = Adw.ActionRow(title=_("no_devices"), subtitle=_("no_devices_sub"))
            row.add_prefix(Gtk.Image(icon_name="media-removable-symbolic"))
            self.dev_list.append(row)
            return
        group = None
        for dev in self.devices:
            check = Gtk.CheckButton(valign=Gtk.Align.CENTER, active=dev is self.device)
            if group is None:
                group = check
            else:
                check.set_group(group)
            bits = [dev.device, size_text(dev.size)]
            if dev.bus == "sdio" or "sd" in dev.model.lower() and dev.bus != "usb":
                bits.append(_("sd_card"))
            elif dev.bus == "usb":
                bits.append("USB")
            if dev.mounted:
                bits.append(_("mounted", where=", ".join(dev.mounted)))
            row = Adw.ActionRow(title=GLib.markup_escape_text(dev.name),
                                subtitle=" · ".join(bits), subtitle_lines=2)
            row.add_prefix(check)
            row.set_activatable_widget(check)
            if not self.fits(dev):
                row.set_sensitive(False)
                row.set_subtitle(row.get_subtitle() + " · " + _("too_small"))
            check.connect("toggled", self._device_toggled, dev)
            self.dev_list.append(row)

    def _device_toggled(self, check, dev):
        if check.get_active():
            self.device = dev
        elif self.device is dev:
            self.device = None
        self.update_state()

    # -- stato -----------------------------------------------------------------
    def expected(self):
        text = self.hash_row.get_text().strip()
        return core.clean_hash(text) if text else None

    def update_state(self):
        text = self.hash_row.get_text().strip()
        bad_hash = bool(text) and self.expected() is None
        if bad_hash:
            self.hash_row.add_css_class("error")
        else:
            self.hash_row.remove_css_class("error")
        ready = (self.image is not None and self.device is not None and not self.busy
                 and self.fits(self.device) and not bad_hash)
        self.lookup_action("write").set_enabled(ready)
        self.lookup_action("restore").set_enabled(self.device is not None and not self.busy)
        self.lookup_action("open").set_enabled(not self.busy)
        self.lookup_action("refresh").set_enabled(not self.busy)
        if self.image is None:
            self.summary.set_label(_("need_image"))
        elif self.device is None:
            self.summary.set_label(_("need_device"))
        elif bad_hash:
            self.summary.set_label(_("bad_hash"))
        else:
            self.summary.set_label(_("ready", device=self.device.name))
        self.action_bar.set_revealed(self.stack.get_visible_child_name() == "choose")

    # -- scrittura -------------------------------------------------------------
    def ask_write(self):
        if not self.lookup_action("write").get_enabled():
            return
        dev = self.device
        body = _("confirm_body", device=dev.name, path=dev.device, size=size_text(dev.size),
                 image=os.path.basename(self.image))
        if dev.mounted:
            body += "\n\n" + _("confirm_mounted", where=", ".join(dev.mounted))
        if dev.size > BIG_DISK:
            body += "\n\n" + _("confirm_big")
        dialog = Adw.AlertDialog(heading=_("confirm_heading", device=dev.name), body=body)
        dialog.add_response("cancel", _("cancel"))
        dialog.add_response("write", _("confirm_write"))
        dialog.set_response_appearance("write", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        dialog.connect("response", lambda _d, r: r == "write" and self.start_write())
        dialog.present(self)

    def start_write(self):
        dev, backend = self.device, self.backend
        self.cfg["verify"] = self.verify_row.get_active()

        def open_write():
            backend.unmount_all(dev)
            return backend.open_rw(dev)

        def open_read():
            return backend.open_read(dev)

        self.set_busy(True)
        self.work_page.set_title(_("writing_title"))
        self.work_page.set_description(_("writing_desc", device=dev.name))
        self.progress.set_fraction(0)
        self.progress.set_text("")
        self.progress_label.set_label(_("waiting_auth"))
        self.show_page("work")
        self._started = time.monotonic()
        self.flasher.start(self.image, open_write, open_read, expected=self.expected(),
                           verify=self.verify_row.get_active(), device_size=dev.size)

    def _on_progress(self, phase, done, total):
        if phase == "sync":
            self.work_page.set_title(_("syncing_title"))
            self.work_page.set_description(_("syncing_desc"))
            self.progress.pulse()
            self.progress.set_text("")
            self.progress_label.set_label("")
            return
        if phase == "verify":
            if self.work_page.get_title() != _("checking_title"):
                self.work_page.set_title(_("checking_title"))
                self.work_page.set_description(_("verify_desc"))
                self._started = time.monotonic()
        frac = done / total if total else 0
        self.progress.set_fraction(min(frac, 1))
        self.progress.set_text(f"{frac * 100:.0f} %")
        elapsed = max(time.monotonic() - self._started, 0.001)
        speed = done / elapsed
        left = (total - done) / speed if speed > 0 and total else 0
        self.progress_label.set_label(_("progress", done=size_text(done),
                                        total=size_text(total), speed=size_text(speed),
                                        left=self.duration(left)))

    @staticmethod
    def duration(seconds):
        seconds = int(seconds)
        if seconds >= 3600:
            return f"{seconds // 3600}:{seconds // 60 % 60:02d}:{seconds % 60:02d}"
        return f"{seconds // 60}:{seconds % 60:02d}"

    def _on_done(self, error, result):
        self.set_busy(False)
        if self._force_close:
            self.close()
            return
        dev = self.device
        if error is None:
            self.end_page.set_icon_name("emblem-ok-symbolic")
            self.end_page.set_title(_("done_title"))
            desc = _("done_checked") if result.checked else _("done_unchecked")
            desc += "\n\n" + _("done_written", size=size_text(result.written),
                               time=self.duration(result.seconds))
            self.end_page.set_description(desc)
            self.eject_button.set_visible(dev is not None)
        elif error.key in ("cancelled", "err_auth"):
            self.end_page.set_icon_name("process-stop-symbolic")
            self.end_page.set_title(_("cancelled_title"))
            self.end_page.set_description(_("cancelled_desc") if error.key == "cancelled"
                                          else _("err_auth"))
            self.eject_button.set_visible(False)
        else:
            self.end_page.set_icon_name("dialog-error-symbolic")
            self.end_page.set_title(_("error_title"))
            self.end_page.set_description(GLib.markup_escape_text(error_text(error)))
            self.eject_button.set_visible(False)
        self.show_page("end")

    def ask_stop(self):
        if not self.flasher.running:
            return
        dialog = Adw.AlertDialog(heading=_("stop_heading"), body=_("stop_body"))
        dialog.add_response("continue", _("continue"))
        dialog.add_response("stop", _("stop"))
        dialog.set_response_appearance("stop", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("continue")
        dialog.set_close_response("continue")
        dialog.connect("response", lambda _d, r: r == "stop" and self.flasher.cancel())
        dialog.present(self)

    def go_back(self):
        self.show_page("choose")
        self.refresh_devices()

    def show_page(self, name):
        self.stack.set_visible_child_name(name)
        self.update_state()

    def set_busy(self, busy):
        self.busy = busy
        app = self.get_application()
        if busy and app is not None and not self._inhibit:
            self._inhibit = app.inhibit(
                self, Gtk.ApplicationInhibitFlags.SUSPEND | Gtk.ApplicationInhibitFlags.LOGOUT,
                _("inhibit_reason"))
        elif not busy and self._inhibit and app is not None:
            app.uninhibit(self._inhibit)
            self._inhibit = 0
        self.update_state()

    def run_backend(self, job, on_ok, on_error):
        """Una chiamata a UDisks2 (che può chiedere la password) fuori dal
        thread dell'interfaccia."""
        def worker():
            try:
                job()
            except GLib.Error as e:
                GLib.idle_add(lambda: on_error(e) and False)
                return
            GLib.idle_add(lambda: on_ok() and False)
        threading.Thread(target=worker, daemon=True).start()

    def eject(self):
        dev = self.device
        if dev is None or self.backend is None:
            return
        self.eject_button.set_sensitive(False)

        def ok():
            self.eject_button.set_sensitive(True)
            self.toasts.add_toast(Adw.Toast(title=_("ejected", device=dev.name)))
            self.go_back()

        def failed(e):
            self.eject_button.set_sensitive(True)
            self.toasts.add_toast(Adw.Toast(title=_("err_eject")))
        self.run_backend(lambda: (self.backend.unmount_all(dev), self.backend.power_off(dev)),
                         ok, failed)

    # -- ripristino --------------------------------------------------------------
    def ask_restore(self):
        dev = self.device
        if dev is None or self.busy:
            return
        group = Adw.PreferencesGroup()
        kinds = Gtk.StringList.new([_("fs_fat32"), _("fs_exfat")])
        combo = Adw.ComboRow(title=_("fs_title"), model=kinds)
        label = Adw.EntryRow(title=_("label_title"), text="USB")
        group.add(combo)
        group.add(label)
        dialog = Adw.AlertDialog(heading=_("restore_heading", device=dev.name),
                                 body=_("restore_body", device=dev.name, path=dev.device,
                                        size=size_text(dev.size)),
                                 extra_child=group)
        dialog.add_response("cancel", _("cancel"))
        dialog.add_response("restore", _("restore"))
        dialog.set_response_appearance("restore", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")

        def answered(_d, response):
            if response == "restore":
                fstype = "vfat" if combo.get_selected() == 0 else "exfat"
                self.start_restore(dev, fstype, label.get_text())
        dialog.connect("response", answered)
        dialog.present(self)

    def start_restore(self, dev, fstype, label):
        self.set_busy(True)
        self.work_page.set_title(_("restoring_title"))
        self.work_page.set_description(_("restoring_desc", device=dev.name))
        self.progress.set_text("")
        self.progress.pulse()
        self.progress_label.set_label(_("waiting_auth"))
        self.show_page("work")
        pulse = GLib.timeout_add(150, lambda: self.progress.pulse() or True)

        def ok():
            GLib.source_remove(pulse)
            self.set_busy(False)
            self.show_page("choose")
            self.refresh_devices()
            self.toasts.add_toast(Adw.Toast(title=_("restored", device=dev.name)))

        def failed(e):
            GLib.source_remove(pulse)
            self.set_busy(False)
            self.show_page("choose")
            if udisks_devices is not None and udisks_devices.is_auth_cancel(e):
                return
            dialog = Adw.AlertDialog(heading=_("err_restore"),
                                     body=e.message or str(e))
            dialog.add_response("close", _("close"))
            dialog.present(self)
        self.run_backend(lambda: self.backend.restore(dev, fstype, label), ok, failed)

    # -- dialoghi ----------------------------------------------------------------
    def show_about(self):
        show_about_dialog(self, _, APP_ID, APP_NAME, APP_VERSION, _("app_subtitle"),
                          theme_has_icon())

    def show_shortcuts(self):
        """Adw.ShortcutsDialog arriva solo con libadwaita 1.8: su trixie si usa
        un Adw.Dialog con righe normali."""
        group = Adw.PreferencesGroup()
        for title, accel in ((_("choose_title"), "<Control>o"),
                             (_("refresh"), "F5"),
                             (_("write"), "<Control>Return"),
                             (_("shortcuts"), "<Control>question"),
                             (_("main_menu"), "F10"),
                             (_("sc_close"), "<Control>w"),
                             (_("sc_quit"), "<Control>q")):
            row = Adw.ActionRow(title=title)
            ok, key, mods = Gtk.accelerator_parse(accel)
            keys = Gtk.Label(label=Gtk.accelerator_get_label(key, mods) if ok else accel)
            keys.add_css_class("dim-label")
            row.add_suffix(keys)
            group.add(row)
        page = Adw.PreferencesPage()
        page.add(group)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        Adw.Dialog(title=_("shortcuts"), content_width=420, child=view).present(self)

    # -- chiusura ----------------------------------------------------------------
    def _on_close(self, *_a):
        if self.flasher.running and not self._force_close:
            dialog = Adw.AlertDialog(heading=_("stop_heading"), body=_("stop_body"))
            dialog.add_response("continue", _("continue"))
            dialog.add_response("stop", _("stop"))
            dialog.set_response_appearance("stop", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.set_default_response("continue")
            dialog.set_close_response("continue")

            def answered(_d, response):
                if response == "stop":
                    self._force_close = True
                    self.flasher.cancel()     # la finestra si chiude in _on_done
            dialog.connect("response", answered)
            dialog.present(self)
            return True
        if self.busy and not self._force_close:
            self.toasts.add_toast(Adw.Toast(title=_("toast_busy")))
            return True
        if self._unwatch is not None:
            self._unwatch()
            self._unwatch = None
        w, h = self.get_default_size()
        self.cfg.update(width=w, height=h, maximized=self.is_maximized(),
                        verify=self.verify_row.get_active())
        save_settings(self.cfg)
        return False


class FlashApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN)

    def do_startup(self):
        Adw.Application.do_startup(self)
        if LANG.split("_")[0] in ("ar",):
            Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL)
        if not theme_has_icon():
            ensure_icon()
        apply_style()
        Adw.StyleManager.get_default().connect("notify::dark", lambda *_a: self.update_theme())
        self.connect("window-added", lambda *_a: self.update_theme())
        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", lambda *_a: [w.close() for w in self.get_windows()])
        self.add_action(quit_action)
        for action, keys in (("app.quit", ["<Control>q"]), ("window.close", ["<Control>w"]),
                             ("win.open", ["<Control>o"]), ("win.refresh", ["F5"]),
                             ("win.write", ["<Control>Return"]),
                             ("win.shortcuts", ["<Control>question"])):
            self.set_accels_for_action(action, keys)

    def update_theme(self):
        dark = Adw.StyleManager.get_default().get_dark()
        for window in self.get_windows():
            window.remove_css_class("rusca-light" if dark else "rusca-dark")
            window.add_css_class("rusca-dark" if dark else "rusca-light")

    def do_activate(self):
        (self.props.active_window or FlashWindow(self)).present()

    def do_open(self, files, _n, _hint):
        self.do_activate()
        if files and files[0].get_path():
            self.props.active_window.set_image(files[0].get_path())


def main():
    GLib.set_prgname(APP_ID)
    GLib.set_application_name(APP_NAME)
    return FlashApp().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
