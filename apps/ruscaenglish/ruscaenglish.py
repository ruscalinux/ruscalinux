#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RuscaEnglish 2.00.0 — imparare l'inglese su RuscaLinux, senza rete.

Prima parte: l'ascolto intensivo. Da un video o un audio in inglese,
Whisper (ruscawhisper-engine, cioè whisper.cpp: software esterno, licenza
MIT) scrive le frasi con i loro tempi; si ascolta una frase alla volta,
anche rallentata senza cambiare la voce, si scrive quello che si è capito e
si confronta con la frase vera. Il lavoro su ogni file si salva. Tutto
resta sul computer.

Copyright (C) 2026 Nunzio Curcuruto — https://www.ruscalinux.org
Licenza: GNU GPL 3.0 o successiva.

Requisiti: Python 3.10+, PyGObject, GTK 4.18+, libadwaita 1.7+, GStreamer
(gstreamer1.0-plugins-base e -good), ruscawhisper-engine, ffmpeg.
"""

import json
import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

BASE_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, BASE_DIR)

import rusca_listen as listen  # noqa: E402
import rusca_models as models  # noqa: E402
import rusca_whisper as whisper  # noqa: E402

try:
    import listen_player as player
except (ImportError, ValueError):     # GStreamer o i suoi binding mancano
    player = None

APP_ID = "org.ruscalinux.RuscaEnglish"
APP_NAME = "RuscaEnglish"
APP_VERSION = "2.00.0"
STYLE_SRC = os.path.join(BASE_DIR, "style.css")
ICON_SRC = os.path.join(BASE_DIR, "ruscaenglish.svg")
LANG_DIR = os.path.join(BASE_DIR, "lang")
DOC_DIRS = (os.path.join(BASE_DIR, "docs"), "/usr/share/doc/ruscaenglish")
CONFIG_DIR = os.path.join(GLib.get_user_config_dir(), "ruscaenglish")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")
# La trascrizione lavora in una cartella sua. rusca_whisper.py è una copia
# identica di quello di RuscaVox: si cambia solo la sua cartella di lavoro,
# e la si cambia quando la finestra lavora (_use_work_dir()), non all'import:
# nei test di tutti i tool, nello stesso processo, il modulo è condiviso.
WORK_DIR = os.path.join(GLib.get_user_cache_dir(), "ruscaenglish", "trascrizione")


def _use_work_dir():
    whisper.WORK_DIR = WORK_DIR

COMPONENTS = (
    ("whisper.cpp (whisper-cli)", "MIT — The ggml authors", "https://github.com/ggml-org/whisper.cpp"),
    ("FFmpeg", "LGPL 2.1 / GPL — The FFmpeg developers", "https://ffmpeg.org/"),
    ("GStreamer", "LGPL 2.1 — The GStreamer developers", "https://gstreamer.freedesktop.org/"),
)
MEDIA_PATTERNS = ("mp4", "mkv", "webm", "mov", "avi", "m4v", "mpg", "mpeg", "ts", "ogv",
                  "mp3", "m4a", "aac", "ogg", "oga", "opus", "flac", "wav")
THEMES = ("system", "light", "dark")
DEFAULTS = {
    "whisper_model": "", "whisper_gpu": False, "whisper_device": "",
    "speed": 1.0, "autoplay": True,
    "width": 760, "height": 760, "maximized": False, "theme": "system",
}
# Alla prima apertura: il modello e la scheda già scelti in RuscaVox.
SIBLINGS = (("ruscavox", ("whisper_model", "whisper_gpu", "whisper_device")),)
# Le lingue che scrivono i decimali con la virgola (per «0,75×»).
DECIMAL_COMMA = {"it", "de", "fr", "es", "pt", "ru", "uk", "pl", "cs", "nl", "sv", "ro",
                 "hu", "el", "fi", "id", "tr", "vi"}


def apply_color_scheme(theme):
    """Tema chiaro/scuro: segue GNOME (predefinito) o è scelto dall'utente."""
    Adw.StyleManager.get_default().set_color_scheme({
        "light": Adw.ColorScheme.FORCE_LIGHT,
        "dark": Adw.ColorScheme.FORCE_DARK,
    }.get(theme, Adw.ColorScheme.DEFAULT))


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


def speed_text(speed):
    text = f"{speed:g}×"
    return text.replace(".", ",") if LANG.split("_")[0] in DECIMAL_COMMA else text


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


def sibling_settings(config_dir=None):
    config_dir = config_dir or GLib.get_user_config_dir()
    out = {}
    for app, keys in SIBLINGS:
        try:
            with open(os.path.join(config_dir, app, "settings.json"), encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            for k in keys:
                if k in data and isinstance(data[k], type(DEFAULTS[k])):
                    out[k] = data[k]
    return out


def load_settings():
    cfg = dict(DEFAULTS)
    if not os.path.exists(CONFIG_FILE):
        cfg.update(sibling_settings())
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            data = json.load(f)
        for k, v in data.items():
            if k in cfg and (isinstance(v, type(cfg[k])) or
                             (isinstance(cfg[k], float) and isinstance(v, int))):
                cfg[k] = type(cfg[k])(v)
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    if cfg["speed"] not in listen.SPEEDS:
        cfg["speed"] = 1.0
    if cfg["theme"] not in THEMES:
        cfg["theme"] = "system"
    cfg["whisper_model"] = models.updated_path(cfg["whisper_model"])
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
class EnglishWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=APP_NAME)
        self.cfg = load_settings()
        self.set_default_size(self.cfg["width"], self.cfg["height"])
        self.set_size_request(360, 294)
        if self.cfg["maximized"]:
            self.maximize()
        self.project = None              # lavoro salvato del file aperto
        self.media = None
        self.sentences = []
        self.index = 0
        self.revealed = False
        self.result = None               # confronto dell'ultimo dettato
        self.log_lines = []
        self.whisper_models = []
        self._force_close = False
        self.player = None
        self.player_error = ""
        if player is not None:
            try:
                self.player = player.SentencePlayer(self._on_playing, self._on_player_error)
            except player.PlayerError as e:
                self.player_error = _(e.key)
        else:
            self.player_error = _("err_no_gstreamer")
        self.transcriber = whisper.Transcriber(on_stage=self._on_stage, on_log=self._on_log,
                                               on_done=self._on_transcribed)
        self._build_actions()
        self._build_ui()
        _use_work_dir()
        whisper.clean_work_dir()
        self._refresh_models()
        self._show_empty()
        self.connect("close-request", self._on_close)
        # I modelli importati con RuscaModels mentre la finestra è aperta.
        self.connect("notify::is-active", lambda *_a: self.is_active() and self._refresh_models())

    # ── azioni ────────────────────────────────────────────────────────────
    def _build_actions(self):
        for name, cb in (("open", self.open_file), ("close-file", self.close_file),
                         ("listen", self.listen), ("previous", lambda: self.go(-1)),
                         ("next", lambda: self.go(1)), ("reveal", self.toggle_reveal),
                         ("check", self.check), ("stop", self.stop),
                         ("retranscribe", self.retranscribe), ("forget", self.forget),
                         ("preferences", self.show_preferences), ("show-log", self.show_log),
                         ("guide", self.show_guide), ("shortcuts", self.show_shortcuts),
                         ("about", self.show_about)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda _a, _p, f=cb: f())
            self.add_action(action)
        self.speed_action = Gio.SimpleAction.new_stateful(
            "speed", GLib.VariantType.new("s"), GLib.Variant("s", f"{self.cfg['speed']:g}"))
        self.speed_action.connect("activate", self._on_speed)
        self.add_action(self.speed_action)

    def _enable(self, **states):
        for name, on in states.items():
            action = self.lookup_action(name.replace("_", "-"))
            if action:
                action.set_enabled(bool(on))

    # ── interfaccia ───────────────────────────────────────────────────────
    def _build_ui(self):
        header = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title=APP_NAME)
        header.set_title_widget(self.title)
        open_btn = Gtk.Button(icon_name="document-open-symbolic", action_name="win.open",
                              tooltip_text=_("open"))
        open_btn.update_property([Gtk.AccessibleProperty.LABEL], [_("open")])
        header.pack_start(open_btn)
        menu = Gio.Menu()
        work = Gio.Menu()
        work.append(_("retranscribe"), "win.retranscribe")
        work.append(_("forget"), "win.forget")
        work.append(_("close_file"), "win.close-file")
        menu.append_section(None, work)
        tool = Gio.Menu()
        tool.append(_("engine_log"), "win.show-log")
        menu.append_section(None, tool)
        app_menu = Gio.Menu()
        app_menu.append(_("preferences"), "win.preferences")
        app_menu.append(_("guide"), "win.guide")
        app_menu.append(_("shortcuts"), "win.shortcuts")
        app_menu.append(_("about"), "win.about")
        menu.append_section(None, app_menu)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu,
                                       primary=True, tooltip_text=_("main_menu")))

        self.banner = Adw.Banner()
        self.banner.connect("button-clicked", lambda _b: self.manage_models())

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_named(self._empty_page(), "empty")
        self.stack.add_named(self._work_page(), "work")
        self.stack.add_named(self._listen_page(), "listen")
        drop = Gtk.DropTarget.new(Gio.File, Gdk.DragAction.COPY)
        drop.connect("drop", lambda _t, f, _x, _y: self._dropped(f))
        self.stack.add_controller(drop)
        self.toasts = Adw.ToastOverlay(child=self.stack)

        view = Adw.ToolbarView(content=self.toasts)
        view.add_top_bar(header)
        view.add_top_bar(self.banner)
        self.set_content(view)

    def _scrolled(self, child, width=640):
        clamp = Adw.Clamp(maximum_size=width, child=child, margin_top=18, margin_bottom=24,
                          margin_start=12, margin_end=12)
        return Gtk.ScrolledWindow(child=clamp, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                  vexpand=True)

    def _empty_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        status = Adw.StatusPage(
            icon_name=APP_ID if theme_has_icon() else "audio-headphones-symbolic",
            title=_("empty_title"), description=_("empty_desc"))
        choose = Gtk.Button(label=_("choose_file"), action_name="win.open",
                            halign=Gtk.Align.CENTER)
        choose.add_css_class("suggested-action")
        choose.add_css_class("pill")
        status.set_child(choose)
        box.append(status)
        self.recent_group = Adw.PreferencesGroup(title=_("recent_title"))
        box.append(self.recent_group)
        self._recent_rows = []
        return self._scrolled(box)

    def _work_page(self):
        self.work_status = Adw.StatusPage(icon_name="audio-x-generic-symbolic")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                      halign=Gtk.Align.CENTER, width_request=320)
        self.work_bar = Gtk.ProgressBar(show_text=False)
        self.work_label = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER)
        self.work_label.add_css_class("dim-label")
        stop = Gtk.Button(label=_("stop"), action_name="win.stop", halign=Gtk.Align.CENTER)
        stop.add_css_class("pill")
        for w in (self.work_bar, self.work_label, stop):
            box.append(w)
        self.work_status.set_child(box)
        return self.work_status

    def _listen_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)

        top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.counter = Gtk.Label(xalign=0)
        self.counter.add_css_class("title-4")
        self.done_bar = Gtk.ProgressBar()
        self.done_label = Gtk.Label(xalign=0)
        self.done_label.add_css_class("caption")
        self.done_label.add_css_class("dim-label")
        for w in (self.counter, self.done_bar, self.done_label):
            top.append(w)
        box.append(top)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.add_css_class("card")
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=18,
                        margin_bottom=18, margin_start=18, margin_end=18)
        self.words = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=False,
                                 column_spacing=8, row_spacing=6, max_children_per_line=40)
        self.words.update_property([Gtk.AccessibleProperty.LABEL], [_("sentence")])
        self.hint = Gtk.Label(wrap=True, xalign=0)
        self.hint.add_css_class("dim-label")
        inner.append(self.words)
        inner.append(self.hint)
        card.append(inner)
        box.append(card)

        controls = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        prev = Gtk.Button(icon_name="go-previous-symbolic", action_name="win.previous",
                          tooltip_text=_("previous"), valign=Gtk.Align.CENTER)
        prev.add_css_class("circular")
        prev.update_property([Gtk.AccessibleProperty.LABEL], [_("previous")])
        self.play_btn = Gtk.Button(action_name="win.listen")
        self.play_btn.add_css_class("pill")
        self.play_btn.add_css_class("suggested-action")
        self.play_content = Adw.ButtonContent(icon_name="media-playback-start-symbolic",
                                              label=_("listen"))
        self.play_btn.set_child(self.play_content)
        nxt = Gtk.Button(icon_name="go-next-symbolic", action_name="win.next",
                         tooltip_text=_("next"), valign=Gtk.Align.CENTER)
        nxt.add_css_class("circular")
        nxt.update_property([Gtk.AccessibleProperty.LABEL], [_("next")])
        for w in (prev, self.play_btn, nxt):
            controls.append(w)
        box.append(controls)

        speeds = Gtk.Box(halign=Gtk.Align.CENTER, tooltip_text=_("speed_tip"))
        speeds.add_css_class("linked")
        first = None
        for s in listen.SPEEDS:
            b = Gtk.ToggleButton(label=speed_text(s), action_name="win.speed",
                                 action_target=GLib.Variant("s", f"{s:g}"))
            b.update_property([Gtk.AccessibleProperty.LABEL],
                              [_("speed_value", speed=speed_text(s))])
            if first is None:
                first = b
            speeds.append(b)
        speed_row = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        speed_label = Gtk.Label(label=_("speed"))
        speed_label.add_css_class("dim-label")
        speed_row.append(speed_label)
        speed_row.append(speeds)
        box.append(speed_row)

        write = Gtk.Box(spacing=6)
        self.entry = Gtk.Entry(hexpand=True, placeholder_text=_("dictation_placeholder"))
        self.entry.update_property([Gtk.AccessibleProperty.LABEL], [_("dictation_placeholder")])
        self.entry.connect("activate", lambda _e: self.check())
        check = Gtk.Button(label=_("check"), action_name="win.check")
        write.append(self.entry)
        write.append(check)
        box.append(write)

        self.result_label = Gtk.Label(wrap=True, xalign=0)
        self.legend = Gtk.Label(label=_("legend"), wrap=True, xalign=0)
        self.legend.add_css_class("caption")
        self.legend.add_css_class("dim-label")
        box.append(self.result_label)
        box.append(self.legend)

        self.reveal_btn = Gtk.Button(label=_("reveal"), action_name="win.reveal",
                                     halign=Gtk.Align.START)
        self.reveal_btn.add_css_class("flat")
        box.append(self.reveal_btn)
        return self._scrolled(box, 720)

    # ── stato delle pagine ────────────────────────────────────────────────
    def _show_empty(self):
        for row in self._recent_rows:
            self.recent_group.remove(row)
        self._recent_rows = []
        for data in listen.recent():
            n = len(listen.sentences(data["transcripts"].get(data.get("model", ""), [])))
            row = Adw.ActionRow(title=data.get("title", ""), activatable=True,
                                subtitle=_("progress_done", done=listen.done_count(data), n=n))
            row.add_prefix(Gtk.Image(icon_name="audio-x-generic-symbolic"))
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _r, p=data["media"]: self.open_path(p))
            self.recent_group.add(row)
            self._recent_rows.append(row)
        self.recent_group.set_visible(bool(self._recent_rows))
        self.title.set_subtitle("")
        self.stack.set_visible_child_name("empty")
        self._enable(listen=False, previous=False, next=False, reveal=False, check=False,
                     retranscribe=False, forget=False, close_file=False, stop=False)

    def _refresh_models(self):
        self.whisper_models = whisper.find_models()
        if self.cfg["whisper_model"] not in self.whisper_models:
            theirs = sibling_settings().get("whisper_model", "")
            chosen = theirs if theirs in self.whisper_models else (
                self.whisper_models[0] if self.whisper_models else "")
            if chosen != self.cfg["whisper_model"]:
                self.cfg["whisper_model"] = chosen
                save_settings(self.cfg)
        self._refresh_banner()

    def _refresh_banner(self):
        if not whisper.find_binary():
            self.banner.set_title(_("banner_no_whisper_engine"))
            self.banner.set_button_label(None)
        elif not self.whisper_models:
            self.banner.set_title(_("banner_no_whisper_model"))
            self.banner.set_button_label(_("manage_models"))
        elif self.player_error:
            self.banner.set_title(self.player_error)
            self.banner.set_button_label(None)
        else:
            self.banner.set_revealed(False)
            return
        self.banner.set_revealed(True)

    # ── file ──────────────────────────────────────────────────────────────
    def open_file(self):
        if self.transcriber.running:
            return
        dialog = Gtk.FileDialog(title=_("choose_file"), modal=True)
        filters = Gio.ListStore.new(Gtk.FileFilter)
        media = Gtk.FileFilter(name=_("filter_media"))
        media.add_mime_type("video/*")
        media.add_mime_type("audio/*")
        for ext in MEDIA_PATTERNS:
            media.add_suffix(ext)
        filters.append(media)
        everything = Gtk.FileFilter(name=_("filter_all"))
        everything.add_pattern("*")
        filters.append(everything)
        dialog.set_filters(filters)
        dialog.set_default_filter(media)

        def done(d, result):
            try:
                f = d.open_finish(result)
            except GLib.Error:
                return
            if f and f.get_path():
                self.open_path(f.get_path())
        dialog.open(self, None, done)

    def _dropped(self, f):
        if f.get_path() and not self.transcriber.running:
            self.open_path(f.get_path())
            return True
        return False

    def open_path(self, path):
        if self.transcriber.running:
            return
        if not os.path.isfile(path):
            self._show_error(_("open_error"), path)
            return
        self._save_project()
        self._stop_playing()
        try:
            self.project = listen.load_project(path)
        except OSError as e:
            self._show_error(_("open_error"), str(e))
            return
        self.media = path
        self.title.set_subtitle(os.path.basename(path))
        segments = listen.transcript(self.project, self.cfg["whisper_model"]) \
            or listen.transcript(self.project)
        if segments is None:
            self._transcribe()
        else:
            self._show_listen(segments)

    def close_file(self):
        if self.transcriber.running:
            return
        self._save_project()
        self._stop_playing()
        self.project, self.media, self.sentences = None, None, []
        self._show_empty()

    # ── trascrizione ──────────────────────────────────────────────────────
    def _transcribe(self):
        model = self.cfg["whisper_model"]
        if not model or not os.path.isfile(model):
            self.project = self.media = None
            self._show_empty()
            self._show_error(_("err_no_model"), _("banner_no_whisper_model"))
            return
        self.log_lines = []
        _use_work_dir()
        try:
            self.transcriber.start(self.media, model, language="en",
                                   gpu=self.cfg["whisper_gpu"],
                                   gpu_device=self.cfg["whisper_device"])
        except whisper.WhisperError as e:
            self._show_empty()
            self._show_error(_(e.key), e.detail)
            return
        self.work_status.set_title(_("work_title", name=os.path.basename(self.media)))
        self.work_status.set_description(_("work_desc"))
        self.work_bar.set_fraction(0)
        self.work_label.set_label(_("stage_audio"))
        self.stack.set_visible_child_name("work")
        self._enable(listen=False, previous=False, next=False, reveal=False, check=False,
                     retranscribe=False, forget=False, close_file=False, stop=True)

    def _on_stage(self, stage, percent=0):
        if stage == "audio":
            self.work_label.set_label(_("stage_audio"))
            self.work_bar.pulse()
        elif stage == "model":
            self.work_label.set_label(_("stage_model"))
            self.work_bar.pulse()
        else:
            self.work_label.set_label(_("stage_speech", percent=int(percent)))
            self.work_bar.set_fraction(max(0.0, min(1.0, percent / 100)))

    def _on_log(self, line):
        self.log_lines.append(line)
        del self.log_lines[:-2000]

    def _on_transcribed(self, error, _language, segments):
        if error == "cancelled":
            self.project = self.media = None
            self._show_empty()
            self.toasts.add_toast(Adw.Toast(title=_("stopped"), timeout=4))
            return
        if error is not None:
            self.project = self.media = None
            self._show_empty()
            self._show_error(_("transcribe_failed"), _(error.key), log=True)
            return
        listen.set_transcript(self.project, self.cfg["whisper_model"], segments)
        self._save_project()
        self._show_listen(listen.transcript(self.project))

    def retranscribe(self):
        if self.media and not self.transcriber.running:
            self._stop_playing()
            self.project["transcripts"].pop(listen.model_key(self.cfg["whisper_model"]), None)
            self._transcribe()

    def forget(self):
        if not self.project:
            return
        dialog = Adw.AlertDialog(heading=_("forget_title"), body=_("forget_body"))
        dialog.add_response("cancel", _("cancel"))
        dialog.add_response("forget", _("forget_confirm"))
        dialog.set_response_appearance("forget", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")

        def answered(_d, response):
            if response == "forget" and self.project:
                self._stop_playing()
                listen.forget_project(self.project)
                self.project, self.media, self.sentences = None, None, []
                self._show_empty()
                self.toasts.add_toast(Adw.Toast(title=_("forgotten"), timeout=4))
        dialog.connect("response", answered)
        dialog.present(self)

    # ── ascolto ───────────────────────────────────────────────────────────
    def _show_listen(self, segments):
        self.sentences = listen.sentences(segments or [])
        if not self.sentences:
            self.project = self.media = None
            self._show_empty()
            self._show_error(_("no_sentences"), _("no_sentences_body"))
            return
        if self.player is not None:
            try:
                self.player.load(self.media)
            except player.PlayerError as e:
                self._show_error(_(e.key), e.detail)
        self.index = max(0, min(int(self.project.get("pos", 0)), len(self.sentences) - 1))
        self.stack.set_visible_child_name("listen")
        self._enable(retranscribe=True, forget=True, close_file=True, check=True, reveal=True,
                     stop=True)
        self._show_sentence(autoplay=self.cfg["autoplay"])

    def _show_sentence(self, autoplay=False):
        n = len(self.sentences)
        self.revealed = False
        self.result = None
        self.entry.set_text("")
        self.result_label.set_label("")
        self.counter.set_label(_("counter", i=self.index + 1, n=n))
        done = listen.done_count(self.project)
        self.done_bar.set_fraction(done / n if n else 0)
        self.done_label.set_label(_("progress_done", done=done, n=n))
        self._enable(previous=self.index > 0, next=self.index < n - 1,
                     listen=self.player is not None and not self.player_error)
        self._draw_words()
        self.entry.grab_focus()
        if autoplay:
            self.listen()

    def _draw_words(self):
        """La frase: nascosta (un trattino per lettera, come aiuto), scoperta,
        o colorata dopo il confronto."""
        child = self.words.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.words.remove(child)
            child = nxt
        text = self.sentences[self.index]["text"]
        if self.result is not None:
            items = self.result["words"]
        elif self.revealed:
            items = [(w, None) for w in text.split()]
        else:
            items = [("‒" * max(1, min(len(w.strip(".,;:!?\"“”")), 12)), "hidden")
                     for w in text.split()]
        css = {listen.OK: "success", listen.CLOSE: "warning", listen.MISSED: "error",
               "hidden": "dim-label"}
        tips = {listen.OK: _("state_ok"), listen.CLOSE: _("state_close"),
                listen.MISSED: _("state_missed")}
        for word, state in items:
            label = Gtk.Label(label=word, selectable=state != "hidden")
            label.add_css_class("title-3")
            if state in css:
                label.add_css_class(css[state])
            if state == listen.MISSED:
                # Non solo il colore: le parole perse sono anche sottolineate.
                label.set_markup(f"<u>{GLib.markup_escape_text(word)}</u>")
            if state in tips:
                label.set_tooltip_text(tips[state])
                label.update_property([Gtk.AccessibleProperty.DESCRIPTION], [tips[state]])
            self.words.append(label)
        hidden = self.result is None and not self.revealed
        self.hint.set_label(_("hidden_hint", n=len(text.split())) if hidden else "")
        self.hint.set_visible(hidden)
        self.legend.set_visible(self.result is not None)
        self.reveal_btn.set_label(_("hide") if not hidden else _("reveal"))

    def listen(self):
        if self.player is None or not self.sentences:
            return
        if self.player.playing:
            self.player.stop()
            return
        start, end = listen.play_window(self.sentences[self.index], self.player.duration_ms())
        self.player.play(start, end, self.cfg["speed"])

    def _stop_playing(self):
        if self.player is not None:
            self.player.stop()

    def _on_playing(self, playing):
        self.play_content.set_icon_name("media-playback-stop-symbolic" if playing
                                        else "media-playback-start-symbolic")
        self.play_content.set_label(_("stop") if playing else _("listen"))

    def _on_player_error(self, error):
        self._show_error(_(error.key), error.detail)

    def go(self, step):
        if not self.sentences:
            return
        index = max(0, min(self.index + step, len(self.sentences) - 1))
        if index == self.index:
            return
        self._stop_playing()
        self.index = index
        self.project["pos"] = index
        self._save_project()
        self._show_sentence(autoplay=self.cfg["autoplay"])

    def toggle_reveal(self):
        if not self.sentences:
            return
        if self.result is not None or self.revealed:
            self.result, self.revealed = None, False
        else:
            self.revealed = True
            listen.record(self.project, self.index, shown=True)
            self._save_project()
        self._draw_words()

    def check(self):
        if not self.sentences:
            return
        typed = self.entry.get_text().strip()
        if not typed:
            self.entry.grab_focus()
            return
        self.result = listen.compare(self.sentences[self.index]["text"], typed)
        listen.record(self.project, self.index, score=self.result["score"])
        self._save_project()
        r = self.result
        if r["total"] and r["ok"] == r["total"]:
            text = _("perfect")
        else:
            text = _("result", ok=r["ok"], total=r["total"])
            if r["close"]:
                text += " · " + _("result_close", n=r["close"])
        self.result_label.set_label(text)
        self._draw_words()
        n = len(self.sentences)
        done = listen.done_count(self.project)
        self.done_bar.set_fraction(done / n if n else 0)
        self.done_label.set_label(_("progress_done", done=done, n=n))

    def _on_speed(self, action, value):
        action.set_state(value)
        try:
            speed = float(value.get_string())
        except ValueError:
            return
        if speed in listen.SPEEDS:
            self.cfg["speed"] = speed
            save_settings(self.cfg)

    def stop(self):
        if self.transcriber.running:
            self.transcriber.cancel()
        else:
            self._stop_playing()

    def _save_project(self):
        if self.project and self.project.get("transcripts"):
            try:
                listen.save_project(self.project)
            except OSError as e:
                self.toasts.add_toast(Adw.Toast(title=_("save_error") + f": {e}", timeout=6))

    # ── preferenze e finestre secondarie ──────────────────────────────────
    def manage_models(self):
        """I modelli si importano in RuscaModels (specifiche, sezione 1.10)."""
        if not models.open_manager("whisper"):
            self._show_error(_("err_no_manager"))

    def show_preferences(self):
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(title=_("group_models"),
                                     description=_("models_hint_shared"))
        names = [os.path.basename(p) for p in self.whisper_models] or [_("no_model")]
        model_row = Adw.ComboRow(title=_("whisper_model"), model=Gtk.StringList.new(names))
        if self.cfg["whisper_model"] in self.whisper_models:
            model_row.set_selected(self.whisper_models.index(self.cfg["whisper_model"]))
        model_row.set_sensitive(bool(self.whisper_models))

        def on_model(row, _p):
            i = row.get_selected()
            if 0 <= i < len(self.whisper_models):
                self.cfg["whisper_model"] = self.whisper_models[i]
                save_settings(self.cfg)
        model_row.connect("notify::selected", on_model)
        group.add(model_row)
        manage = Adw.ButtonRow(title=_("manage_models")) if hasattr(Adw, "ButtonRow") else None
        if manage is None:
            manage = Adw.ActionRow(title=_("manage_models"), activatable=True)
            manage.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            manage.connect("activated", lambda _r: self.manage_models())
        else:
            manage.connect("activated", lambda _r: self.manage_models())
        group.add(manage)
        gpu = Adw.SwitchRow(title=_("gpu"), subtitle=_("gpu_sub"),
                            active=self.cfg["whisper_gpu"])
        gpu.connect("notify::active", lambda r, _p: self._set("whisper_gpu", r.get_active()))
        group.add(gpu)
        page.add(group)

        lgroup = Adw.PreferencesGroup(title=_("group_listen"))
        auto = Adw.SwitchRow(title=_("autoplay"), subtitle=_("autoplay_sub"),
                             active=self.cfg["autoplay"])
        auto.connect("notify::active", lambda r, _p: self._set("autoplay", r.get_active()))
        lgroup.add(auto)
        page.add(lgroup)

        look = Adw.PreferencesGroup(title=_("group_look"))
        theme = Adw.ComboRow(title=_("theme"), model=Gtk.StringList.new(
            [_("theme_system"), _("theme_light"), _("theme_dark")]))
        theme.set_selected(THEMES.index(self.cfg["theme"]))

        def on_theme(row, _p):
            self._set("theme", THEMES[row.get_selected()])
            apply_color_scheme(self.cfg["theme"])
        theme.connect("notify::selected", on_theme)
        look.add(theme)
        page.add(look)

        dialog = Adw.PreferencesDialog()
        dialog.add(page)
        dialog.present(self)

    def _set(self, key, value):
        self.cfg[key] = value
        save_settings(self.cfg)

    def show_log(self):
        view = Gtk.TextView(editable=False, cursor_visible=False, monospace=True,
                            wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=12,
                            bottom_margin=12, left_margin=12, right_margin=12)
        view.get_buffer().set_text("\n".join(self.log_lines) or _("log_empty"))
        toolbar = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=view, vexpand=True))
        toolbar.add_top_bar(Adw.HeaderBar())
        Adw.Dialog(title=_("engine_log"), content_width=720, content_height=480,
                   child=toolbar).present(self)

    def _launch(self, path):
        Gtk.FileLauncher.new(Gio.File.new_for_path(path)).launch(self, None, None)

    def show_guide(self):
        code = "it" if LANG.startswith("it") else "en"
        for d in DOC_DIRS:
            for name in (f"MANUAL_{code}.md", f"MANUAL_{code}.md.gz"):
                path = os.path.join(d, name)
                if os.path.isfile(path):
                    self._launch(path)
                    return
        self._show_error(_("guide_missing"))

    def show_shortcuts(self):
        group = Adw.PreferencesGroup()
        rows = [(_("open"), "<Control>o"), (_("listen"), "<Control>r"),
                (_("previous"), "<Alt>Left"), (_("next"), "<Alt>Right"),
                (_("check"), "Return"), (_("reveal"), "<Control>h")]
        rows += [(_("speed_value", speed=speed_text(s)), f"<Control>{i + 1}")
                 for i, s in enumerate(listen.SPEEDS)]
        rows += [(_("stop"), "Escape"), (_("preferences"), "<Control>comma"),
                 (_("shortcuts"), "<Control>question"), (_("main_menu"), "F10"),
                 (_("sc_close"), "<Control>w"), (_("sc_quit"), "<Control>q")]
        for title, accel in rows:
            row = Adw.ActionRow(title=title.rstrip("…"))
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

    def show_about(self):
        show_about_dialog(self, _, APP_ID, APP_NAME, APP_VERSION, _("app_description"),
                          theme_has_icon(), COMPONENTS)

    def _show_error(self, heading, detail="", log=False):
        dialog = Adw.AlertDialog(heading=heading, body=detail)
        if log:
            dialog.add_response("log", _("engine_log"))
        dialog.add_response("close", _("close"))
        dialog.set_default_response("close")
        dialog.set_close_response("close")
        dialog.connect("response", lambda _d, r: r == "log" and self.show_log())
        dialog.present(self)

    def _on_close(self, *_a):
        if self.transcriber.running and not self._force_close:
            dialog = Adw.AlertDialog(heading=_("discard_title"), body=_("discard_body"))
            dialog.add_response("cancel", _("cancel"))
            dialog.add_response("discard", _("stop"))
            dialog.set_response_appearance("discard", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.set_default_response("cancel")
            dialog.set_close_response("cancel")

            def answered(_d, response):
                if response == "discard":
                    self._force_close = True
                    self.close()
            dialog.connect("response", answered)
            dialog.present(self)
            return True
        if self.transcriber.running:
            self.transcriber.cancel()
            self.transcriber.wait(5)
        self._save_project()
        if self.player is not None:
            self.player.close()
        _use_work_dir()
        whisper.clean_work_dir()
        w, h = self.get_default_size()
        self.cfg.update(width=w, height=h, maximized=self.is_maximized())
        save_settings(self.cfg)
        return False


class EnglishApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN)

    def do_startup(self):
        Adw.Application.do_startup(self)
        if LANG.split("_")[0] in ("ar",):
            Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL)
        if not theme_has_icon():
            ensure_icon()
        models.migrate()                 # cartelle dei modelli di prima → cartella unica
        if os.path.isfile(STYLE_SRC):
            provider = Gtk.CssProvider()
            provider.load_from_path(STYLE_SRC)
            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        apply_color_scheme(load_settings().get("theme", "system"))
        Adw.StyleManager.get_default().connect("notify::dark", lambda *_a: self.update_theme())
        self.connect("window-added", lambda *_a: self.update_theme())
        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", lambda *_a: [w.close() for w in self.get_windows()])
        self.add_action(quit_action)
        accels = [("app.quit", ["<Control>q"]), ("window.close", ["<Control>w"]),
                  ("win.open", ["<Control>o"]), ("win.listen", ["<Control>r"]),
                  ("win.previous", ["<Alt>Left", "<Control>Page_Up"]),
                  ("win.next", ["<Alt>Right", "<Control>Page_Down"]),
                  ("win.reveal", ["<Control>h"]), ("win.stop", ["Escape"]),
                  ("win.preferences", ["<Control>comma"]),
                  ("win.shortcuts", ["<Control>question"])]
        accels += [(f"win.speed('{s:g}')", [f"<Control>{i + 1}"])
                   for i, s in enumerate(listen.SPEEDS)]
        for action, keys in accels:
            self.set_accels_for_action(action, keys)

    def update_theme(self):
        dark = Adw.StyleManager.get_default().get_dark()
        for window in self.get_windows():
            window.remove_css_class("rusca-light" if dark else "rusca-dark")
            window.add_css_class("rusca-dark" if dark else "rusca-light")

    def do_activate(self):
        (self.props.active_window or EnglishWindow(self)).present()

    def do_open(self, files, _n, _hint):
        self.do_activate()
        if files and files[0].get_path():
            self.props.active_window.open_path(files[0].get_path())


def main():
    GLib.set_prgname(APP_ID)
    GLib.set_application_name(APP_NAME)
    return EnglishApp().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
