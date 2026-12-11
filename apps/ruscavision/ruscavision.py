#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RuscaVision 2.00.0 — la televisione del mondo, per RuscaLinux.

Guarda i canali televisivi gratuiti trasmessi su internet (l'elenco
predefinito è quello di Free-TV, solo canali in chiaro e legali) e, con un
sintonizzatore DVB-T/T2, quelli del digitale terrestre (rusca_dvb.py); li
registra sul computer per uso personale e permette di aggiungere altri
flussi a mano.
La riproduzione è di GStreamer (rusca_player.py) in un Gtk.Video; la registrazione copia
il flusso con FFmpeg, senza ricodificarlo.

È l'unica RuscaLinux OS App che si collega a internet: lo fa solo per
scaricare gli elenchi scelti dall'utente (tv_net.py) e per ricevere i
canali che l'utente guarda o registra (specifiche, sezioni 1.11 e 11).

Copyright (C) 2026 Nunzio Curcuruto — https://www.ruscalinux.org
Licenza: GNU GPL 3.0 o successiva.

Requisiti: Python 3.10+, PyGObject, GTK 4.18+, libadwaita 1.7+, GStreamer
(plugin good, bad e libav), ffmpeg.
"""
import json
import os
import queue
import sys
import threading
import time

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk, Pango  # noqa: E402

BASE_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, BASE_DIR)
import rusca_dvb as dvb  # noqa: E402
import tv_net as net  # noqa: E402
import tv_store as store  # noqa: E402
import rusca_record as record  # noqa: E402
import rusca_player as player  # noqa: E402

APP_ID = "org.ruscalinux.RuscaVision"
APP_NAME = "RuscaVision"
APP_VERSION = "2.00.0"
STYLE_SRC = os.path.join(BASE_DIR, "style.css")
ICON_SRC = os.path.join(BASE_DIR, "ruscavision.svg")
LANG_DIR = os.path.join(BASE_DIR, "lang")
DOC_DIRS = (os.path.join(BASE_DIR, "docs"), "/usr/share/doc/ruscavision")
CONFIG_DIR = os.path.join(GLib.get_user_config_dir(), "ruscavision")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")
COMPONENTS = (
    ("Free-TV/IPTV", "Free-TV", store.FREE_TV_HOME),
)
UPDATE_EVERY = 20 * 3600          # «una volta al giorno», con un po' di margine
CONNECT_TIMEOUT = 30              # secondi prima di dire che il canale non risponde
THEMES = ("system", "light", "dark")
FORMATS = ("mkv", "ts")
DEFAULTS = {
    "width": 1100, "height": 680, "maximized": False, "theme": "system",
    "consent": False, "auto_update": True, "resume": False, "logos": True,
    "playlists": [{"name": store.FREE_TV_NAME, "url": store.FREE_TV_URL,
                   "kind": "url", "enabled": True}],
    "group": "", "last_url": "", "volume": 1.0, "muted": False,
    "rec_dir": "", "rec_format": "mkv", "show_sidebar": True, "dvb_table": "",
}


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


def load_settings():
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            data = json.load(f)
        for k, v in data.items():
            if k in cfg and isinstance(v, type(cfg[k])) or (k == "volume" and isinstance(v, int)):
                cfg[k] = v
    except (OSError, ValueError, AttributeError):
        pass
    lists = []
    for p in cfg["playlists"]:
        if not isinstance(p, dict):
            continue
        kind = "file" if p.get("kind") == "file" else "url"
        url = str(p.get("url", ""))
        if (kind == "url" and store.valid_playlist_url(url)) or (kind == "file" and os.path.isabs(url)):
            lists.append({"name": store.clean_text(str(p.get("name", "")), 80) or url,
                          "url": url, "kind": kind, "enabled": bool(p.get("enabled", True))})
    cfg["playlists"] = lists
    cfg["volume"] = min(1.0, max(0.0, float(cfg["volume"])))
    if cfg["rec_format"] not in FORMATS:
        cfg["rec_format"] = "mkv"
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
    """Finestra «Informazioni» comune alle RuscaLinux OS Apps (specifiche,
    sezioni 3.10 e 12): identica a quella degli altri tool."""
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
    # Nota di sviluppo: una riga come le altre, che apre la sua pagina.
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


# ── Aiuti per i testi ────────────────────────────────────────────────────────
def human_size(n):
    for unit, size in (("GB", 1 << 30), ("MB", 1 << 20), ("kB", 1 << 10)):
        if n >= size:
            value = n / size
            text = f"{value:.1f}" if value < 10 else f"{value:.0f}"
            return f"{text.replace('.', ',') if LANG.startswith('it') else text} {unit}"
    return f"{n} B"


def clock(seconds):
    s = int(max(0, seconds))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def when_text(start, end):
    a, b = time.localtime(start), time.localtime(end)
    day = GLib.DateTime.new_from_unix_local(int(start)).format("%a %e %b").replace("  ", " ")
    return f"{day.strip()}, {a.tm_hour:02d}:{a.tm_min:02d}–{b.tm_hour:02d}:{b.tm_min:02d}"


def make_spinner():
    spinner = getattr(Adw, "Spinner", None)
    if spinner is not None:
        return spinner(width_request=32, height_request=32)
    return Gtk.Spinner(spinning=True, width_request=32, height_request=32)


class LogoLoader:
    """Loghi dei canali (tvg-logo). Si scaricano con tv_net.fetch_logo()
    in quattro thread, una volta sola: poi restano in ~/.cache/ruscavision/
    logos/. Prima quelli chiesti per ultimi (le righe visibili). In memoria
    stanno ridotti a SIZE pixel di lato."""
    SIZE = 80
    WORKERS = 4

    def __init__(self):
        self.textures = {}              # indirizzo → Gdk.Texture, o None se non c'è
        self.waiting = {}               # indirizzo → callback in attesa
        self.jobs = queue.LifoQueue()
        self.enabled = True
        for _ in range(self.WORKERS):
            threading.Thread(target=self._work, daemon=True).start()

    def get(self, url, callback):
        """La texture se è già pronta; altrimenti None, e `callback(url,
        texture)` quando arriva. Solo dal thread principale."""
        if not url or not self.enabled:
            return None
        if url in self.textures:
            return self.textures[url]
        if url in self.waiting:
            self.waiting[url].append(callback)
        else:
            self.waiting[url] = [callback]
            self.jobs.put(url)
        return None

    def _work(self):
        while True:
            url = self.jobs.get()
            found, data = store.logo_cached(url)
            if not found and self.enabled:
                try:
                    data = net.fetch_logo(url)
                    store.write_logo(url, data)
                except net.FetchError as e:
                    data = None
                    if e.key != "err_fetch_network":   # senza rete si riprova la prossima volta
                        try:
                            store.write_logo(url, None)
                        except OSError:
                            pass
                except OSError:
                    pass
            GLib.idle_add(self._done, url, self._decode(data))

    def _decode(self, data):
        if not data:
            return None
        try:
            loader = GdkPixbuf.PixbufLoader()
            loader.write(data)
            loader.close()
            pixbuf = loader.get_pixbuf()
        except GLib.Error:
            return None
        if pixbuf is None:
            return None
        w, h = pixbuf.get_width(), pixbuf.get_height()
        scale = min(1.0, self.SIZE / max(w, h, 1))
        if scale < 1.0:
            pixbuf = pixbuf.scale_simple(max(1, round(w * scale)), max(1, round(h * scale)),
                                         GdkPixbuf.InterpType.BILINEAR)
        return pixbuf

    def _done(self, url, pixbuf):
        texture = Gdk.Texture.new_for_pixbuf(pixbuf) if pixbuf is not None else None
        self.textures[url] = texture
        for callback in self.waiting.pop(url, []):
            callback(url, texture)
        return False


def logo_widget(size):
    """Riquadro del logo: il logo su una tessera chiara (i loghi sono fatti
    per il fondo chiaro), o l'icona del televisore se il logo non c'è."""
    stack = Gtk.Stack(width_request=size, height_request=round(size * 0.75),
                      valign=Gtk.Align.CENTER)
    icon = Gtk.Image(icon_name="tv-symbolic", pixel_size=max(16, size // 2))
    picture = Gtk.Picture(can_shrink=True, content_fit=Gtk.ContentFit.CONTAIN)
    picture.add_css_class("rusca-logo")
    stack.add_named(icon, "icon")
    stack.add_named(picture, "logo")
    stack.slot = {"url": ""}

    def show(url, texture=None):
        stack.slot["url"] = url or ""
        if texture is not None:
            picture.set_paintable(texture)
            stack.set_visible_child_name("logo")
        else:
            picture.set_paintable(None)
            stack.set_visible_child_name("icon")
    stack.show_logo = show
    return stack


class ChannelItem(GObject.Object):
    """Un canale nel modello della lista (Gio.ListStore)."""

    def __init__(self, ch, group_label):
        super().__init__()
        self.ch = ch
        self.group_label = group_label
        self.search = store.search_key(f"{ch.lcn or ''} {ch.name} {ch.group} {group_label}")


# ── Finestra principale ──────────────────────────────────────────────────────
class VisionWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=APP_NAME)
        self.cfg = load_settings()
        self.data = store.Store()
        self.logos = LogoLoader()
        self.logos.enabled = self.cfg["logos"]
        self.tuners = dvb.Tuners(store.DVB_CONF)
        self.adapters = []              # sintonizzatori trovati (rusca_dvb.list_adapters)
        self.watch = None               # (sessione, FIFO) del canale del digitale guardato
        self.scanner = None
        self.set_default_size(self.cfg["width"], self.cfg["height"])
        self.set_size_request(360, 294)
        if self.cfg["maximized"]:
            self.maximize()
        self.channels = []              # tutti i canali (personali + elenchi)
        self.by_url = {}
        self.group_codes = {}
        self.group_keys = []
        self.group_key = "all"
        self.query = ""
        self.current = None             # canale in riproduzione
        self.stream = None
        self.play_id = 0
        self.connect_timer = 0
        self.recordings = []            # {"rec", "ch", "schedule"}
        self.finished = []              # percorsi registrati in questa sessione
        self.loading = False
        self.load_errors = []
        self.inhibit_cookie = 0
        self.rec_dialog = None
        self.rec_rows = {}
        self._group_updating = False
        self._reload_again = None
        self._groups_filled = False
        self._force_close = False
        self._background = False
        self._build_actions()
        self._build_ui()
        self.connect("close-request", self._on_close)
        self.connect("notify::fullscreened", self._on_fullscreen)
        self._scheduler = GLib.timeout_add_seconds(15, self._tick)
        self._load_adapters()
        self._rec_timer = 0
        self.reload_channels(fetch="auto")
        self._tick()

    # ── azioni ────────────────────────────────────────────────────────────
    def _build_actions(self):
        for name, cb in (("refresh", lambda: self.reload_channels(fetch="force")),
                         ("record", self.toggle_record),
                         ("schedule", lambda: self.schedule_dialog(self.current)),
                         ("recordings", self.show_recordings),
                         ("add-channel", lambda: self.channel_dialog()),
                         ("import-m3u", self.import_m3u),
                         ("export-m3u", self.export_m3u),
                         ("download-list", self.give_consent),
                         ("dvb-scan", self.dvb_scan_dialog),
                         ("search", self.focus_search),
                         ("next", lambda: self.step_channel(1)),
                         ("previous", lambda: self.step_channel(-1)),
                         ("fullscreen", self.toggle_fullscreen),
                         ("leave-fullscreen", self.unfullscreen),
                         ("retry", self.retry),
                         ("preferences", self.show_preferences),
                         ("guide", self.show_guide),
                         ("shortcuts", self.show_shortcuts), ("about", self.show_about)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda _a, _p, f=cb: f())
            self.add_action(action)
        for name, cb in (("play-url", self._act_play), ("toggle-favorite", self._act_favorite),
                         ("record-url", self._act_record), ("schedule-url", self._act_schedule),
                         ("edit-url", self._act_edit), ("delete-url", self._act_delete),
                         ("copy-url", self._act_copy)):
            action = Gio.SimpleAction.new(name, GLib.VariantType.new("s"))
            action.connect("activate", cb)
            self.add_action(action)
        self.toggle_sidebar = Gio.SimpleAction.new_stateful(
            "show-sidebar", None, GLib.Variant.new_boolean(self.cfg["show_sidebar"]))
        self.toggle_sidebar.connect("change-state", self._on_sidebar_action)
        self.add_action(self.toggle_sidebar)
        self.lookup_action("leave-fullscreen").set_enabled(False)

    # ── interfaccia ───────────────────────────────────────────────────────
    def _build_ui(self):
        # Barra laterale: ricerca, gruppo, canali.
        side_header = Adw.HeaderBar(show_end_title_buttons=False)
        side_header.set_title_widget(Adw.WindowTitle(title=APP_NAME))
        add_menu = Gio.Menu()
        add_menu.append(_("add_channel"), "win.add-channel")
        add_menu.append(_("import_m3u"), "win.import-m3u")
        add_btn = Gtk.MenuButton(icon_name="list-add-symbolic", menu_model=add_menu,
                                 tooltip_text=_("add"))
        add_btn.update_property([Gtk.AccessibleProperty.LABEL], [_("add")])
        side_header.pack_start(add_btn)

        self.search_entry = Gtk.SearchEntry(placeholder_text=_("search_channels"), hexpand=True)
        self.search_entry.update_property([Gtk.AccessibleProperty.LABEL], [_("search_channels")])
        self.search_entry.connect("search-changed", self._on_search)
        self.search_entry.connect("activate", lambda _e: self._play_first())
        self.group_drop = Gtk.DropDown(model=Gtk.StringList.new([_("group_all")]),
                                       enable_search=True, hexpand=True)
        self.group_drop.set_expression(Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
        self.group_drop.set_tooltip_text(_("group"))
        self.group_drop.update_property([Gtk.AccessibleProperty.LABEL], [_("group")])
        self.group_drop.connect("notify::selected", self._on_group)
        filters = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=12,
                          margin_end=12, margin_top=6, margin_bottom=6)
        filters.append(self.search_entry)
        filters.append(self.group_drop)

        self.store_model = Gio.ListStore.new(ChannelItem)
        self.filter = Gtk.CustomFilter.new(self._match)
        self.filtered = Gtk.FilterListModel(model=self.store_model, filter=self.filter)
        self.selection = Gtk.SingleSelection(model=self.filtered, autoselect=False,
                                             can_unselect=True)
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", self._row_setup)
        factory.connect("bind", self._row_bind)
        self.list_view = Gtk.ListView(model=self.selection, factory=factory,
                                      single_click_activate=True)
        self.list_view.add_css_class("navigation-sidebar")
        self.list_view.update_property([Gtk.AccessibleProperty.LABEL], [_("channels")])
        self.list_view.connect("activate", self._on_activate)
        list_scroll = Gtk.ScrolledWindow(child=self.list_view, vexpand=True,
                                         hscrollbar_policy=Gtk.PolicyType.NEVER)

        no_results = Adw.StatusPage(icon_name="edit-find-symbolic", title=_("no_results"),
                                    description=_("no_results_desc"))
        no_results.add_css_class("compact")
        loading_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                              valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        spinner = make_spinner()
        spinner.set_halign(Gtk.Align.CENTER)
        loading_box.append(spinner)
        loading_label = Gtk.Label(label=_("loading_lists"), wrap=True,
                                  justify=Gtk.Justification.CENTER)
        loading_label.add_css_class("dim-label")
        loading_box.append(loading_label)

        welcome = Adw.StatusPage(icon_name=APP_ID if theme_has_icon() else "tv-symbolic",
                                 title=_("welcome_title"), description=_("welcome_desc"))
        welcome.add_css_class("compact")
        wbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                       halign=Gtk.Align.CENTER)
        download = Gtk.Button(label=_("download_list"), action_name="win.download-list")
        download.add_css_class("suggested-action")
        download.add_css_class("pill")
        manual = Gtk.Button(label=_("add_channel"), action_name="win.add-channel")
        manual.add_css_class("pill")
        wbox.append(download)
        wbox.append(manual)
        scan = Gtk.Button(label=_("dvb_scan"), action_name="win.dvb-scan")
        scan.add_css_class("pill")
        wbox.append(scan)
        welcome.set_child(wbox)

        empty = Adw.StatusPage(icon_name="network-offline-symbolic", title=_("no_channels"),
                               description=_("no_channels_desc"))
        empty.add_css_class("compact")
        again = Gtk.Button(label=_("retry"), action_name="win.refresh", halign=Gtk.Align.CENTER)
        again.add_css_class("pill")
        empty.set_child(again)

        self.side_stack = Gtk.Stack()
        self.side_stack.add_named(empty, "empty")
        self.side_stack.add_named(list_scroll, "list")
        self.side_stack.add_named(no_results, "none")
        self.side_stack.add_named(loading_box, "loading")
        self.side_stack.add_named(Gtk.ScrolledWindow(child=welcome,
                                                     hscrollbar_policy=Gtk.PolicyType.NEVER),
                                  "welcome")
        self.list_banner = Adw.Banner()
        self.list_banner.connect("button-clicked", lambda _b: self.reload_channels(fetch="force"))

        side = Adw.ToolbarView(content=self.side_stack)
        side.add_top_bar(side_header)
        side.add_top_bar(filters)
        side.add_top_bar(self.list_banner)
        self.count_label = Gtk.Label(margin_top=6, margin_bottom=6, ellipsize=Pango.EllipsizeMode.END)
        self.count_label.add_css_class("caption")
        self.count_label.add_css_class("dim-label")
        side.add_bottom_bar(self.count_label)

        # Contenuto: il video.
        header = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title=APP_NAME)
        header.set_title_widget(self.title)
        side_btn = Gtk.ToggleButton(icon_name="sidebar-show-symbolic", action_name="win.show-sidebar",
                                    tooltip_text=_("show_channels"))
        side_btn.update_property([Gtk.AccessibleProperty.LABEL], [_("show_channels")])
        header.pack_start(side_btn)
        self.fav_btn = Gtk.Button(icon_name="non-starred-symbolic", tooltip_text=_("favorite_add"),
                                  sensitive=False)
        self.fav_btn.connect("clicked", lambda _b: self.current and self._toggle_fav(self.current.url))
        header.pack_start(self.fav_btn)

        menu = Gio.Menu()
        tool = Gio.Menu()
        tool.append(_("recordings"), "win.recordings")
        tool.append(_("schedule_title"), "win.schedule")
        menu.append_section(None, tool)
        chans = Gio.Menu()
        chans.append(_("refresh"), "win.refresh")
        chans.append(_("dvb_scan"), "win.dvb-scan")
        chans.append(_("add_channel"), "win.add-channel")
        chans.append(_("import_m3u"), "win.import-m3u")
        chans.append(_("export_m3u"), "win.export-m3u")
        menu.append_section(None, chans)
        app_menu = Gio.Menu()
        app_menu.append(_("preferences"), "win.preferences")
        app_menu.append(_("guide"), "win.guide")
        app_menu.append(_("shortcuts"), "win.shortcuts")
        app_menu.append(_("about"), "win.about")
        menu.append_section(None, app_menu)
        menu_btn = Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu,
                                  primary=True, tooltip_text=_("main_menu"))
        header.pack_end(menu_btn)
        full_btn = Gtk.Button(icon_name="view-fullscreen-symbolic", action_name="win.fullscreen",
                              tooltip_text=_("fullscreen"))
        full_btn.update_property([Gtk.AccessibleProperty.LABEL], [_("fullscreen")])
        header.pack_end(full_btn)
        self.rec_btn = Gtk.Button(icon_name="media-record-symbolic", action_name="win.record",
                                  tooltip_text=_("record"))
        self.rec_btn.update_property([Gtk.AccessibleProperty.LABEL], [_("record")])
        header.pack_end(self.rec_btn)

        self.banner = Adw.Banner()

        self.video = Gtk.Video(autoplay=True, hexpand=True, vexpand=True)
        if hasattr(Gtk, "GraphicsOffloadEnabled"):        # GTK >= 4.14: meno lavoro alla CPU
            self.video.set_graphics_offload(Gtk.GraphicsOffloadEnabled.ENABLED)
        self.video.add_css_class("rusca-video")
        self.video.update_property([Gtk.AccessibleProperty.LABEL], [_("video")])
        double = Gtk.GestureClick(button=Gdk.BUTTON_PRIMARY)
        double.connect("pressed", lambda _g, n, _x, _y: n == 2 and self.toggle_fullscreen())
        self.video.add_controller(double)

        idle = Adw.StatusPage(icon_name="video-display-symbolic", title=_("idle_title"),
                              description=_("idle_desc"))
        connecting = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                             valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        self.connecting_logo = logo_widget(128)
        self.connecting_logo.set_halign(Gtk.Align.CENTER)
        connecting.append(self.connecting_logo)
        cspin = make_spinner()
        cspin.set_halign(Gtk.Align.CENTER)
        connecting.append(cspin)
        self.connecting_label = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER)
        self.connecting_label.add_css_class("title-4")
        connecting.append(self.connecting_label)
        self.error_page = Adw.StatusPage(icon_name="network-error-symbolic", title=_("err_play_title"))
        ebox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER)
        retry = Gtk.Button(label=_("retry"), action_name="win.retry", halign=Gtk.Align.CENTER)
        retry.add_css_class("pill")
        retry.add_css_class("suggested-action")
        ebox.append(retry)
        self.error_detail = Gtk.Label(wrap=True, selectable=True, justify=Gtk.Justification.CENTER,
                                      max_width_chars=60)
        self.error_detail.add_css_class("caption")
        self.error_detail.add_css_class("monospace")
        ebox.append(self.error_detail)
        self.error_page.set_child(ebox)

        self.video_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.video_stack.add_named(idle, "idle")
        self.video_stack.add_named(connecting, "connecting")
        self.video_stack.add_named(self.error_page, "error")
        self.video_stack.add_named(self.video, "video")

        # Barra delle registrazioni in corso.
        self.rec_label = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        self.rec_label.add_css_class("numeric")
        rec_icon = Gtk.Image(icon_name="media-record-symbolic")
        rec_icon.add_css_class("error")
        rec_list = Gtk.Button(label=_("recordings"), action_name="win.recordings")
        self.rec_bar = Gtk.ActionBar(revealed=False)
        self.rec_bar.pack_start(rec_icon)
        self.rec_bar.pack_start(self.rec_label)
        self.rec_bar.pack_end(rec_list)

        self.content_view = Adw.ToolbarView(content=self.video_stack)
        self.content_view.add_top_bar(header)
        self.content_view.add_top_bar(self.banner)
        self.content_view.add_bottom_bar(self.rec_bar)

        self.split = Adw.OverlaySplitView(sidebar=side, content=self.content_view,
                                          min_sidebar_width=300, max_sidebar_width=400,
                                          show_sidebar=self.cfg["show_sidebar"])
        self.split.connect("notify::show-sidebar", self._on_sidebar_shown)
        self.toasts = Adw.ToastOverlay(child=self.split)
        self.set_content(self.toasts)
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 720sp"))
        narrow.add_setter(self.split, "collapsed", True)
        self.add_breakpoint(narrow)
        self._refresh_actions()
        self._refresh_banner()

    # ── righe della lista ─────────────────────────────────────────────────
    def _row_setup(self, _factory, item):
        box = Gtk.Box(spacing=12, margin_top=4, margin_bottom=4)
        icon = logo_widget(44)
        playing = Gtk.Image(icon_name="media-playback-start-symbolic", visible=False,
                            tooltip_text=_("playing"))
        playing.update_property([Gtk.AccessibleProperty.LABEL], [_("playing")])
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        name = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        sub = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        sub.add_css_class("caption")
        sub.add_css_class("dim-label")
        texts.append(name)
        texts.append(sub)
        fav = Gtk.Button(icon_name="non-starred-symbolic", valign=Gtk.Align.CENTER)
        fav.add_css_class("flat")
        more = Gtk.MenuButton(icon_name="view-more-symbolic", valign=Gtk.Align.CENTER,
                              tooltip_text=_("channel_menu"))
        more.add_css_class("flat")
        more.update_property([Gtk.AccessibleProperty.LABEL], [_("channel_menu")])
        for w in (icon, texts, playing, fav, more):
            box.append(w)
        item.set_child(box)
        item.widgets = (icon, name, sub, fav, more, playing)

    def _row_bind(self, _factory, item):
        icon, name, sub, fav, more, playing_icon = item.widgets
        entry = item.get_item()
        ch = entry.ch
        name.set_label(f"{ch.lcn}  {ch.name}" if ch.dvb and ch.lcn else ch.name)
        parts = []
        if self.group_key in ("all", "fav", "mine") and entry.group_label:
            parts.append(entry.group_label)
        if ch.radio:
            parts.append(_("radio"))
        if ch.web:
            parts.append(_("flag_web"))
        if store.FLAG_GEO in ch.flags:
            parts.append(_("flag_geo"))
        if store.FLAG_SD in ch.flags:
            parts.append("SD")
        if ch.mine:
            parts.append(_("flag_mine"))
        sub.set_label(" · ".join(parts))
        sub.set_visible(bool(parts))
        playing = self.current is not None and self.current.url == ch.url
        playing_icon.set_visible(playing)
        self._bind_logo(icon, ch.logo)
        favorite = self.data.is_favorite(ch.url)
        fav.set_icon_name("starred-symbolic" if favorite else "non-starred-symbolic")
        tip = _("favorite_remove" if favorite else "favorite_add")
        fav.set_tooltip_text(tip)
        fav.update_property([Gtk.AccessibleProperty.LABEL], [f"{tip}: {ch.name}"])
        fav.set_action_name("win.toggle-favorite")
        fav.set_action_target_value(GLib.Variant.new_string(ch.url))
        target = GLib.Variant.new_string(ch.url)
        menu = Gio.Menu()
        first = Gio.Menu()
        first.append_item(self._menu_item(_("open_in_browser") if ch.web else _("play"),
                                          "win.play-url", target))
        if not ch.web:
            first.append_item(self._menu_item(_("record"), "win.record-url", target))
            first.append_item(self._menu_item(_("schedule_title"), "win.schedule-url", target))
        menu.append_section(None, first)
        second = Gio.Menu()
        second.append_item(self._menu_item(_("copy_url"), "win.copy-url", target))
        if ch.mine:
            second.append_item(self._menu_item(_("edit_channel"), "win.edit-url", target))
            second.append_item(self._menu_item(_("delete_channel"), "win.delete-url", target))
        menu.append_section(None, second)
        more.set_menu_model(menu)

    def _bind_logo(self, widget, url):
        def arrived(logo_url, texture):
            if widget.slot["url"] == logo_url:
                widget.show_logo(logo_url, texture)
        widget.show_logo(url, self.logos.get(url, arrived))

    @staticmethod
    def _menu_item(label, action, target):
        mi = Gio.MenuItem.new(label, None)
        mi.set_action_and_target_value(action, target)
        return mi

    def _match(self, entry):
        ch = entry.ch
        g = self.group_key
        if g == "fav" and not self.data.is_favorite(ch.url):
            return False
        if g == "mine" and not ch.mine:
            return False
        if g == store.DVB_GROUP and not ch.dvb:
            return False
        if g.startswith("g:") and ch.group != g[2:]:
            return False
        return all(word in entry.search for word in self.query.split())

    def _refilter(self):
        self.filter.changed(Gtk.FilterChange.DIFFERENT)
        self._update_side_stack()

    def _update_side_stack(self):
        if self.loading and not self.channels:
            self.side_stack.set_visible_child_name("loading")
        elif not self.channels and not self.cfg["consent"]:
            self.side_stack.set_visible_child_name("welcome")
        elif not self.channels:
            self.side_stack.set_visible_child_name("empty")
        elif self.filtered.get_n_items() == 0:
            self.side_stack.set_visible_child_name("none")
        else:
            self.side_stack.set_visible_child_name("list")
        n = self.filtered.get_n_items()
        self.count_label.set_label(_("channels_count", n=n) if self.channels else "")

    def _on_search(self, entry):
        self.query = store.search_key(entry.get_text())
        self._refilter()

    def focus_search(self):
        if self.split.get_collapsed() or not self.split.get_show_sidebar():
            self.split.set_show_sidebar(True)
        self.search_entry.grab_focus()

    def _on_group(self, drop, _pspec):
        if self._group_updating:
            return
        i = drop.get_selected()
        if 0 <= i < len(self.group_keys):
            self.group_key = self.group_keys[i]
            self._set("group", self.group_key)
            self._refilter()
            # Il sottotitolo delle righe dipende dal gruppo: si ridisegnano.
            n = self.store_model.get_n_items()
            self.store_model.items_changed(0, n, n)

    def _fill_groups(self):
        """Gruppi: tutti, preferiti, i miei, poi quelli degli elenchi, con il
        paese dell'utente per primo e gli altri in ordine alfabetico."""
        groups = {}
        has_dvb = any(ch.dvb for ch in self.channels)
        for ch in self.channels:
            if ch.group and not ch.dvb:
                groups.setdefault(ch.group, store.group_label(ch.group, self.group_codes.get(ch.group)))
        mine_country = store.user_country()
        order = sorted(groups.items(), key=lambda kv: (
            self.group_codes.get(kv[0]) != mine_country or not mine_country,
            store.search_key(kv[1].split(" ", 1)[-1] if self.group_codes.get(kv[0]) else kv[1])))
        fixed = ["all", "fav"] + ([store.DVB_GROUP] if has_dvb else []) + ["mine"]
        keys = fixed + [f"g:{g}" for g, _l in order]
        labels = ([_("group_all"), _("group_favorites")] + ([_("group_dvb")] if has_dvb else [])
                  + [_("group_mine")] + [label for _g, label in order])
        # La prima volta il gruppo del proprio paese; poi quello scelto.
        wanted = self.cfg["group"] or (self.group_key if self._groups_filled else "")
        if wanted not in keys:
            # Con un sintonizzatore il digitale terrestre viene prima di tutto.
            home = [store.DVB_GROUP] if has_dvb else []
            home += [k for k, (g, _l) in zip(keys[len(fixed):], order)
                     if mine_country and self.group_codes.get(g) == mine_country]
            wanted = home[0] if (home and not self._groups_filled) else "all"
        self._groups_filled = True
        self._group_updating = True
        self.group_keys = keys
        self.group_drop.set_model(Gtk.StringList.new(labels))
        self.group_drop.set_selected(keys.index(wanted))
        self._group_updating = False
        self.group_key = wanted

    # ── caricamento degli elenchi ─────────────────────────────────────────
    def give_consent(self):
        self._set("consent", True)
        self.reload_channels(fetch="force")

    def reload_channels(self, fetch="auto"):
        """Ricarica i canali. fetch: "none" solo quelli salvati, "auto" scarica
        gli elenchi più vecchi di un giorno (se l'utente lo permette),
        "force" li scarica tutti."""
        if self.loading:
            self._reload_again = fetch if fetch != "none" else (self._reload_again or "none")
            return
        self._reload_again = None
        if fetch == "force":
            self._set("consent", True)
        playlists = [dict(p) for p in self.cfg["playlists"] if p["enabled"]]
        allow = self.cfg["consent"] and (fetch == "force" or (fetch == "auto" and self.cfg["auto_update"]))
        self.loading = True
        self.lookup_action("refresh").set_enabled(False)
        self._update_side_stack()

        def work():
            found, errors = [], []
            for p in playlists:
                try:
                    if p["kind"] == "file":
                        text = store.read_local_playlist(p["url"])
                    else:
                        text = None
                        age = store.cache_age(p["url"])
                        if allow and (fetch == "force" or age is None or age > UPDATE_EVERY):
                            try:
                                text = net.fetch_playlist(p["url"])
                                store.write_cached(p["url"], text)
                            except net.FetchError as e:
                                errors.append((p["name"], e.key, e.detail))
                        if text is None:
                            text = store.read_cached(p["url"]) or ""
                    found += store.parse_m3u(text, p["name"])
                except (OSError, ValueError) as e:
                    errors.append((p["name"], "err_read_list", str(e)))
            codes = store.group_countries(found)
            dvb_found = store.dvb_channels(dvb.parse_conf(store.read_dvb_conf()))
            GLib.idle_add(self._channels_loaded, dvb_found + found, codes, errors)
        threading.Thread(target=work, daemon=True).start()

    def _channels_loaded(self, found, codes, errors):
        self.loading = False
        self.lookup_action("refresh").set_enabled(True)
        if self._reload_again:
            again, self._reload_again = self._reload_again, None
            GLib.idle_add(lambda: self.reload_channels(fetch=again) and False)
        mine = list(self.data.mine)
        known = {c.url for c in mine}
        self.channels = mine + [c for c in found if c.url not in known]
        self.by_url = {c.url: c for c in self.channels}
        self.group_codes = codes
        self.load_errors = errors
        items = [ChannelItem(c, self._group_label(c)) for c in self.channels]
        self.store_model.splice(0, self.store_model.get_n_items(), items)
        self._fill_groups()
        self._refilter()
        self._refresh_banner()
        if errors:
            name, key, detail = errors[0]
            self._toast(f"{name}: {_(key)}", 8)
        if self.current is None and self.cfg["resume"] and self.cfg["last_url"] in self.by_url:
            self.play(self.by_url[self.cfg["last_url"]])
        return False

    # ── riproduzione ──────────────────────────────────────────────────────
    def _on_activate(self, _view, position):
        entry = self.filtered.get_item(position)
        if entry is not None:
            self.play(entry.ch)

    def _play_first(self):
        entry = self.filtered.get_item(0)
        if entry is not None:
            self.selection.set_selected(0)
            self.play(entry.ch)

    def _act_play(self, _a, param):
        ch = self.by_url.get(param.get_string())
        if ch is not None:
            self.play(ch)

    def play(self, ch):
        if ch.web:
            # YouTube, Twitch…: pagine web, non flussi. Si aprono nel browser.
            Gtk.UriLauncher.new(ch.url).launch(self, None, None)
            self._toast(_("opened_in_browser", name=ch.name))
            return
        self._stop_stream()
        self.play_id += 1
        pid = self.play_id
        previous = self.current.url if self.current else ""
        self.current = ch
        self._set("last_url", ch.url)
        self.title.set_title(ch.name)
        self.title.set_subtitle(self._group_label(ch))
        self.connecting_label.set_label(_("connecting", name=ch.name))
        self._bind_logo(self.connecting_logo, ch.logo)
        self.video_stack.set_visible_child_name("connecting")
        if ch.dvb:
            fifo = self._watch_dvb(ch, pid)
            if fifo is None:
                self._refresh_actions()
                self._touch(previous, ch.url)
                return
        # Il lettore è di RuscaVision (rusca_player.py) e non Gtk.MediaFile:
        # da GTK 4.22 Gtk.MediaFile non riproduce più né HLS né la FIFO.
        try:
            if ch.dvb:
                stream = player.Player(fifo)
            else:
                stream = player.Player(ch.url, user_agent=ch.user_agent, referrer=ch.referrer)
        except player.MissingElement as e:
            self._show_play_error(str(e), _("err_play_desc"))
            self._refresh_actions()
            self._touch(previous, ch.url)
            return
        if ch.dvb:
            stream.connect("notify::ended", lambda s, _p: pid == self.play_id and s.get_ended()
                           and self._show_play_error(self._dvb_log() or _("err_dvb_tune")))
        stream.set_volume(self.cfg["volume"])
        stream.set_muted(self.cfg["muted"])
        stream.connect("notify::error", lambda s, _p: pid == self.play_id and self._on_stream_error(s))
        stream.connect("notify::prepared", lambda s, _p: pid == self.play_id and self._on_prepared(s))
        stream.connect("notify::volume", self._on_volume)
        stream.connect("notify::muted", self._on_volume)
        self.stream = stream
        self.video.set_media_stream(stream)
        stream.play()
        self.connect_timer = GLib.timeout_add_seconds(CONNECT_TIMEOUT, self._connect_timeout, pid)
        if self.split.get_collapsed():
            self.split.set_show_sidebar(False)
        self._refresh_actions()
        self._touch(previous, ch.url)

    def _group_label(self, ch):
        if ch.dvb:
            return _("group_dvb")
        if ch.group:
            return store.group_label(ch.group, self.group_codes.get(ch.group))
        return _("group_mine") if ch.mine else ""

    def _stop_stream(self):
        if self.connect_timer:
            GLib.source_remove(self.connect_timer)
            self.connect_timer = 0
        if self.stream is not None:
            self.stream.pause()
            self.video.set_media_stream(None)
            self.stream.close()
            self.stream = None
        if self.watch is not None:
            session, sink = self.watch
            self.watch = None
            session.remove(sink)          # il sintonizzatore si libera se non registra
            sink.close()

    # ── digitale terrestre ────────────────────────────────────────────────
    def _runtime_dir(self):
        path = os.path.join(GLib.get_user_runtime_dir() or GLib.get_tmp_dir(), "ruscavision")
        os.makedirs(path, mode=0o700, exist_ok=True)
        return path

    def _watch_dvb(self, ch, pid):
        """Sintonizza il canale e restituisce la FIFO da cui GStreamer legge
        il flusso; None (con l'errore mostrato) se non si può."""
        try:
            session = self.tuners.session_for(ch.dvb_name)
        except dvb.Busy as e:
            self._show_play_error("", _("err_dvb_busy_detail", name=e.channel), _("err_dvb_busy"))
            return None
        except dvb.DvbError as e:
            self._show_play_error(e.detail, _(e.key))
            return None
        try:
            sink = dvb.FifoSink(os.path.join(self._runtime_dir(), f"live-{pid}.ts"))
        except OSError as e:
            self._show_play_error(str(e))
            return None
        session.add(sink)
        self.watch = (session, sink)
        session.on_end.append(lambda s: GLib.idle_add(self._dvb_ended, s, pid))
        return sink.path

    def _dvb_ended(self, session, pid):
        if (pid == self.play_id and self.current is not None and self.current.dvb
                and self.video_stack.get_visible_child_name() in ("connecting", "video")
                and not session.stopping):
            self._show_play_error(session.log_tail() or _("err_dvb_tune"))
        return False

    def _dvb_log(self):
        return self.watch[0].log_tail() if self.watch else ""

    def _load_adapters(self, then=None):
        """Cerca i sintonizzatori in un thread (dvb-fe-tool può metterci un
        secondo per sintonizzatore)."""
        def work():
            found = dvb.list_adapters()
            GLib.idle_add(self._adapters_loaded, found, then)
        threading.Thread(target=work, daemon=True).start()

    def _adapters_loaded(self, found, then):
        self.adapters = found
        self.tuners.adapters = [a["index"] for a in found]
        if then is not None:
            then()
        return False

    def dvb_scan_dialog(self):
        self._load_adapters(then=self._open_scan_dialog)

    def _open_scan_dialog(self):
        if not dvb.tools_ok():
            self._show_error(_("err_no_dvb_tools"))
            return
        if not self.adapters:
            self._show_error(_("err_dvb_no_tuner"), _("dvb_no_tuner_sub"))
            return
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(description=_("dvb_scan_desc"))
        tuner_row = Adw.ComboRow(title=_("dvb_tuner"), model=Gtk.StringList.new(
            [a["name"] for a in self.adapters]))
        tables = dvb.list_tables()
        table_keys = [t[0] for t in tables] + [dvb.EUROPE]
        labels = []
        for name, code, area in tables:
            country = store.country_name(code) or code
            labels.append(country if area.lower() == "all" else f"{country} — {area}")
        labels.append(_("dvb_all_europe"))
        area_row = Adw.ComboRow(title=_("dvb_area"), model=Gtk.StringList.new(labels),
                                enable_search=True)
        area_row.set_expression(Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
        default = self.cfg.get("dvb_table") or dvb.default_table(store.user_country(), tables)
        area_row.set_selected(table_keys.index(default) if default in table_keys else len(labels) - 1)
        group.add(tuner_row)
        group.add(area_row)
        page.add(group)
        progress = Gtk.ProgressBar(show_text=True, margin_start=24, margin_end=24, visible=False)
        status = Gtk.Label(wrap=True, margin_start=24, margin_end=24, margin_bottom=12,
                           justify=Gtk.Justification.CENTER)
        status.add_css_class("dim-label")
        cancel = Gtk.Button(label=_("cancel"))
        start = Gtk.Button(label=_("dvb_start"))
        start.add_css_class("suggested-action")
        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        header.pack_start(cancel)
        header.pack_end(start)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.append(page)
        body.append(progress)
        body.append(status)
        view = Adw.ToolbarView(content=body)
        view.add_top_bar(header)
        dialog = Adw.Dialog(title=_("dvb_scan").rstrip("…"), content_width=480, child=view)

        def on_progress(n, total, found):
            if n is not None:
                progress.set_fraction(min(1.0, n / max(total, 1)))
                status.n = n
            progress.set_text(_("dvb_progress", n=getattr(status, "n", 0), total=total, found=found))

        def on_done(error, services, detail):
            self.scanner = None
            progress.set_visible(False)
            start.set_sensitive(True)
            for row in (tuner_row, area_row):
                row.set_sensitive(True)
            if error == "cancelled":
                return
            if error is not None:
                status.set_label(f"{_(error)}\n{detail}".strip())
                return
            try:
                store.write_dvb_conf(dvb.write_conf(services))
            except OSError as e:
                status.set_label(f"{_('save_error')}\n{e}")
                return
            dialog.close()
            self._toast(_("dvb_found", n=len(services)), 6)
            self.cfg["group"] = store.DVB_GROUP
            self._set("consent", self.cfg["consent"])
            self.reload_channels(fetch="none")

        def begin(_b):
            adapter = self.adapters[tuner_row.get_selected()]
            busy = self.tuners.sessions.get(adapter["index"])
            if busy is not None and not busy.ended:
                status.set_label(_("err_dvb_busy_detail", name=busy.channel))
                return
            table = table_keys[area_row.get_selected()]
            self._set("dvb_table", table)
            scanner = dvb.Scanner(adapter["index"], table, "DVBT2" in adapter["systems"],
                                  os.path.join(GLib.get_user_cache_dir(), "ruscavision", "scan"),
                                  on_progress=on_progress, on_done=on_done)
            try:
                scanner.start()
            except dvb.DvbError as e:
                status.set_label(f"{_(e.key)}\n{e.detail}".strip())
                return
            self.scanner = scanner
            start.set_sensitive(False)
            for row in (tuner_row, area_row):
                row.set_sensitive(False)
            progress.set_visible(True)
            progress.set_fraction(0)
            status.set_label(_("dvb_scanning"))
            on_progress(0, scanner.total, 0)

        def closing(*_a):
            if self.scanner is not None:
                self.scanner.cancel()
        start.connect("clicked", begin)
        cancel.connect("clicked", lambda _b: dialog.close())
        dialog.connect("closed", closing)
        dialog.present(self)

    def _on_prepared(self, stream):
        if stream.is_prepared():
            if self.connect_timer:
                GLib.source_remove(self.connect_timer)
                self.connect_timer = 0
            self.video_stack.set_visible_child_name("video")

    def _on_stream_error(self, stream):
        error = stream.get_error()
        if error is None:
            return
        self._show_play_error(error.message)

    def _show_play_error(self, detail, hint=None, title=None):
        self._stop_stream()
        low = (detail or "").lower()
        if hint is None:
            hint = _("err_play_codec") if any(k in low for k in ("decoder", "plugin", "plug-in", "codec")) \
                else _("err_play_dvb") if (self.current and self.current.dvb) \
                else _("err_play_geo") if (self.current and store.FLAG_GEO in self.current.flags) \
                else _("err_play_desc")
        self.error_page.set_title(title or _("err_play_title"))
        self.error_page.set_description(hint)
        self.error_detail.set_label(detail or "")
        self.video_stack.set_visible_child_name("error")

    def _connect_timeout(self, pid):
        self.connect_timer = 0
        if pid == self.play_id and self.video_stack.get_visible_child_name() == "connecting":
            self._show_play_error(_("err_timeout", n=CONNECT_TIMEOUT))
        return False

    def retry(self):
        if self.current is not None:
            self.play(self.current)

    def _on_volume(self, stream, _pspec):
        self.cfg["volume"] = round(stream.get_volume(), 3)
        self.cfg["muted"] = stream.get_muted()

    def step_channel(self, step):
        n = self.filtered.get_n_items()
        if not n:
            return
        index = -1
        if self.current is not None:
            for i in range(n):
                if self.filtered.get_item(i).ch.url == self.current.url:
                    index = i
                    break
        for k in range(1, n + 1):
            i = (index + step * k) % n
            entry = self.filtered.get_item(i)
            if not entry.ch.web:
                self.selection.set_selected(i)
                self.list_view.scroll_to(i, Gtk.ListScrollFlags.NONE, None)
                self.play(entry.ch)
                return

    def _touch(self, *urls):
        """Ridisegna solo le righe di questi canali (stella, canale in
        riproduzione), senza perdere la posizione nella lista."""
        wanted = {u for u in urls if u}
        if not wanted:
            return
        for i in range(self.store_model.get_n_items()):
            if self.store_model.get_item(i).ch.url in wanted:
                self.store_model.items_changed(i, 1, 1)
        self._update_side_stack()

    # ── preferiti e canali personali ──────────────────────────────────────
    def _toggle_fav(self, url):
        on = self.data.toggle_favorite(url)
        if self.current and self.current.url == url:
            self._refresh_actions()
        self._touch(url)
        ch = self.by_url.get(url)
        if ch:
            self._toast(_("favorite_added" if on else "favorite_removed", name=ch.name), 3)

    def _act_favorite(self, _a, param):
        self._toggle_fav(param.get_string())

    def _act_copy(self, _a, param):
        self.get_clipboard().set(param.get_string())
        self._toast(_("url_copied"), 3)

    def _act_edit(self, _a, param):
        ch = self.by_url.get(param.get_string())
        if ch is not None and ch.mine:
            self.channel_dialog(ch)

    def _act_delete(self, _a, param):
        removed = self.data.remove_mine(param.get_string())
        if removed is None:
            return
        index, ch = removed
        self.reload_channels(fetch="none")
        toast = Adw.Toast(title=GLib.markup_escape_text(_("channel_deleted", name=ch.name)),
                          button_label=_("undo"), timeout=6)

        def undo(_t):
            self.data.restore_mine(index, ch)
            self.reload_channels(fetch="none")
        toast.connect("button-clicked", undo)
        self.toasts.add_toast(toast)

    def channel_dialog(self, ch=None):
        """Aggiungi o modifica un canale personale."""
        editing = ch is not None
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(description=_("channel_dialog_desc"))
        name = Adw.EntryRow(title=_("channel_name"), text=ch.name if editing else "")
        url = Adw.EntryRow(title=_("channel_url"), text=ch.url if editing else "",
                           input_purpose=Gtk.InputPurpose.URL)
        grp = Adw.EntryRow(title=_("channel_group"), text=ch.group if editing else "")
        for row in (name, url, grp):
            group.add(row)
        page.add(group)
        adv = Adw.PreferencesGroup(title=_("channel_advanced"), description=_("channel_advanced_desc"))
        ua = Adw.EntryRow(title=_("user_agent"), text=ch.user_agent if editing else "")
        ref = Adw.EntryRow(title=_("referrer"), text=ch.referrer if editing else "")
        logo = Adw.EntryRow(title=_("logo_url"), text=ch.logo if editing else "",
                            input_purpose=Gtk.InputPurpose.URL)
        group.add(logo)
        adv.add(ua)
        adv.add(ref)
        page.add(adv)
        error = Gtk.Label(wrap=True, visible=False, margin_start=12, margin_end=12)
        error.add_css_class("error")

        cancel = Gtk.Button(label=_("cancel"))
        ok = Gtk.Button(label=_("save_channel") if editing else _("add"))
        ok.add_css_class("suggested-action")
        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        header.pack_start(cancel)
        header.pack_end(ok)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.append(error)
        body.append(page)
        view = Adw.ToolbarView(content=body)
        view.add_top_bar(header)
        dialog = Adw.Dialog(title=_("edit_channel") if editing else _("add_channel").rstrip("…"),
                            content_width=480, child=view)

        def check(*_a):
            ok.set_sensitive(bool(name.get_text().strip()) and bool(url.get_text().strip()))
        name.connect("changed", check)
        url.connect("changed", check)
        check()

        def save(*_a):
            if not ok.get_sensitive():
                return
            try:
                if editing:
                    saved = self.data.replace_mine(ch.url, name.get_text(), url.get_text(),
                                                   grp.get_text(), ua.get_text(), ref.get_text(),
                                                   logo.get_text())
                else:
                    saved = self.data.add_mine(name.get_text(), url.get_text(), grp.get_text(),
                                               ua.get_text(), ref.get_text(), logo.get_text())
            except (ValueError, KeyError) as e:
                key = {"url": "err_channel_url", "name": "err_channel_name",
                       "duplicate": "err_channel_duplicate", "logo": "err_logo_url"}.get(str(e.args[0]) if e.args else "",
                                                                 "err_channel_url")
                error.set_label(_(key))
                error.set_visible(True)
                return
            dialog.close()
            self._toast(_("channel_saved", name=saved.name), 3)
            self.reload_channels(fetch="none")
            if not editing:
                self.play(saved)
        cancel.connect("clicked", lambda _b: dialog.close())
        ok.connect("clicked", save)
        for row in (name, url, grp, logo, ua, ref):
            row.connect("entry-activated", save)
        dialog.present(self)
        name.grab_focus()

    def _m3u_filters(self):
        filt = Gtk.FileFilter()
        filt.set_name(_("m3u_files"))
        for p in ("m3u", "m3u8"):
            filt.add_suffix(p)
        filt.add_mime_type("audio/x-mpegurl")
        filt.add_mime_type("application/vnd.apple.mpegurl")
        everything = Gtk.FileFilter()
        everything.set_name(_("all_files"))
        everything.add_pattern("*")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(filt)
        filters.append(everything)
        return filters

    def import_m3u(self):
        dialog = Gtk.FileDialog(title=_("import_m3u").rstrip("…"), filters=self._m3u_filters())

        def done(d, result):
            try:
                path = d.open_finish(result).get_path()
            except GLib.Error:
                return
            try:
                n = self.data.import_m3u(store.read_local_playlist(path))
            except (OSError, ValueError) as e:
                self._show_error(_("err_read_list"), str(e))
                return
            self._toast(_("imported", n=n), 5)
            if n:
                self.reload_channels(fetch="none")
        dialog.open(self, None, done)

    def export_m3u(self):
        if not self.data.mine:
            self._toast(_("no_mine"), 5)
            return
        dialog = Gtk.FileDialog(title=_("export_m3u").rstrip("…"), initial_name="RuscaVision.m3u",
                                filters=self._m3u_filters())

        def done(d, result):
            try:
                path = d.save_finish(result).get_path()
            except GLib.Error:
                return
            try:
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(store.to_m3u(self.data.mine))
            except OSError as e:
                self._show_error(_("save_error"), str(e))
                return
            self._toast(_("saved", name=os.path.basename(path)))
        dialog.save(self, None, done)

    # ── registrazione ─────────────────────────────────────────────────────
    def rec_folder(self):
        return self.cfg["rec_dir"] or record.default_folder()

    def _recording_of(self, url):
        for r in self.recordings:
            if r["ch"].url == url and r["rec"].running:
                return r
        return None

    def toggle_record(self):
        if self.current is None:
            return
        active = self._recording_of(self.current.url)
        if active:
            active["rec"].stop()
        else:
            self.start_recording(self.current)

    def _act_record(self, _a, param):
        ch = self.by_url.get(param.get_string())
        if ch is None or ch.web:
            return
        active = self._recording_of(ch.url)
        if active:
            active["rec"].stop()
        else:
            self.start_recording(ch)

    def start_recording(self, ch, duration=None, schedule=None):
        entry = {"ch": ch, "schedule": schedule}
        done = lambda err, path, detail: self._on_rec_done(entry, err, path, detail)  # noqa: E731
        if ch.dvb:
            # Dal sintonizzatore: il flusso della sessione del canale, che si
            # condivide con la visione se si guarda lo stesso canale.
            rec = dvb.DvbRecorder(self.tuners, ch.dvb_name, self.rec_folder(), duration,
                                  on_done=done)
        else:
            rec = record.Recorder(
                ch.name, ch.url, self.rec_folder(), self.cfg["rec_format"], duration,
                ch.user_agent, ch.referrer,
                on_progress=lambda s, b: self._on_rec_progress(entry), on_done=done)
        entry["rec"] = rec
        try:
            try:
                rec.start()
            except record.RecordError as e:
                # Registrazione programmata e sintonizzatore occupato solo da
                # ciò che si guarda: la visione cede il posto.
                if not (e.key == "err_dvb_busy" and schedule is not None and self.watch
                        and self.watch[0].channel == e.detail and len(self.watch[0].sinks) == 1):
                    raise
                watched = self.current.name if self.current else e.detail
                self._stop_stream()
                self.video_stack.set_visible_child_name("idle")
                self._toast(_("dvb_stopped_for_rec", name=watched), 8)
                rec.start()
        except record.RecordError as e:
            if schedule is not None:
                schedule.state = "failed"
                self.data.save_schedules()
            if e.key == "err_dvb_busy":
                self._show_error(_("err_dvb_busy"), _("err_dvb_busy_detail", name=e.detail))
            else:
                self._show_error(_(e.key), e.detail)
            return False
        self.recordings.append(entry)
        self._update_recording_ui()
        self._toast(_("rec_started", name=ch.name), 3)
        return True

    def _on_rec_progress(self, entry):
        row = self.rec_rows.get(id(entry))
        if row is not None:
            row.set_subtitle(self._rec_subtitle(entry))

    def _rec_subtitle(self, entry):
        rec = entry["rec"]
        seconds = rec.seconds or (time.time() - rec.started)
        text = f"{clock(seconds)} · {human_size(rec.bytes)}"
        if rec.duration:
            text += " · " + _("rec_until", time=time.strftime("%H:%M", time.localtime(
                rec.started + rec.duration)))
        return text

    def _on_rec_done(self, entry, error, path, detail):
        if entry in self.recordings:
            self.recordings.remove(entry)
        schedule = entry.get("schedule")
        if schedule is not None:
            schedule.state = "done" if path else "failed"
            self.data.save_schedules()
        if path:
            self.finished.append(path)
        name = entry["ch"].name
        if error is None:
            toast = Adw.Toast(title=GLib.markup_escape_text(_("rec_saved", name=os.path.basename(path))),
                              button_label=_("show_file"), timeout=8)
            toast.connect("button-clicked", lambda _t: self._show_in_folder(path))
            self.toasts.add_toast(toast)
        elif path:          # interrotta, ma il file c'è
            self._show_error(_(error), f"{_('rec_kept', name=os.path.basename(path))}\n\n{detail}".strip())
        else:
            self._show_error(f"{name}: {_(error)}", detail)
        self._update_recording_ui()
        if self.rec_dialog is not None:
            self._fill_recordings()

    def _update_recording_ui(self):
        active = [r for r in self.recordings if r["rec"].running]
        if active:
            if len(active) == 1:
                r = active[0]
                self.rec_label.set_label(f"{r['ch'].name} · {self._rec_subtitle(r)}")
            else:
                self.rec_label.set_label(_("rec_many", n=len(active)))
            if not self._rec_timer:
                self._rec_timer = GLib.timeout_add_seconds(1, self._rec_tick)
        self.rec_bar.set_revealed(bool(active))
        self._refresh_actions()
        self._update_inhibit()

    def _rec_tick(self):
        if not any(r["rec"].running for r in self.recordings):
            self._rec_timer = 0
            self._update_recording_ui()
            return False
        self._update_recording_ui()
        for r in self.recordings:
            self._on_rec_progress(r)
        return True

    def _update_inhibit(self):
        """Niente sospensione mentre si registra o c'è una registrazione
        programmata in attesa."""
        app = self.get_application()
        busy = any(r["rec"].running for r in self.recordings) or \
            any(s.state == "waiting" for s in self.data.schedules)
        if busy and not self.inhibit_cookie and app is not None:
            self.inhibit_cookie = app.inhibit(self, Gtk.ApplicationInhibitFlags.SUSPEND
                                              | Gtk.ApplicationInhibitFlags.LOGOUT,
                                              _("inhibit_reason"))
        elif not busy and self.inhibit_cookie and app is not None:
            app.uninhibit(self.inhibit_cookie)
            self.inhibit_cookie = 0

    def _show_in_folder(self, path):
        Gtk.FileLauncher.new(Gio.File.new_for_path(path)).open_containing_folder(self, None, None)

    # ── registrazioni programmate ─────────────────────────────────────────
    def _act_schedule(self, _a, param):
        self.schedule_dialog(self.by_url.get(param.get_string()))

    def schedule_dialog(self, ch):
        if ch is None or ch.web:
            self._toast(_("choose_channel_first"), 4)
            return
        now = time.time()
        start = (int(now // 300) + 1) * 300                 # prossimi 5 minuti
        lt = time.localtime(start)
        today = GLib.DateTime.new_now_local()
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(title=ch.name, description=_("schedule_desc"))
        days = [_("today"), _("tomorrow")] + [
            today.add_days(i).format("%A %e %B").replace("  ", " ") for i in range(2, 14)]
        day_row = Adw.ComboRow(title=_("schedule_day"), model=Gtk.StringList.new(days))
        start_day = GLib.DateTime.new_from_unix_local(start)
        day_row.set_selected(0 if start_day.get_day_of_year() == today.get_day_of_year() else 1)
        hour = Adw.SpinRow.new_with_range(0, 23, 1)
        hour.set_title(_("schedule_hour"))
        hour.set_value(lt.tm_hour)
        minute = Adw.SpinRow.new_with_range(0, 59, 1)
        minute.set_title(_("schedule_minute"))
        minute.set_value(lt.tm_min)
        length = Adw.SpinRow.new_with_range(1, 720, 5)
        length.set_title(_("schedule_length"))
        length.set_subtitle(_("schedule_length_sub"))
        length.set_value(60)
        for row in (day_row, hour, minute, length):
            group.add(row)
        page.add(group)
        error = Gtk.Label(wrap=True, visible=False, margin_start=12, margin_end=12)
        error.add_css_class("error")
        cancel = Gtk.Button(label=_("cancel"))
        ok = Gtk.Button(label=_("schedule_ok"))
        ok.add_css_class("suggested-action")
        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        header.pack_start(cancel)
        header.pack_end(ok)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.append(error)
        body.append(page)
        view = Adw.ToolbarView(content=body)
        view.add_top_bar(header)
        dialog = Adw.Dialog(title=_("schedule_title").rstrip("…"), content_width=440, child=view)

        def save(_b):
            day = today.add_days(day_row.get_selected())
            when = GLib.DateTime.new_local(day.get_year(), day.get_month(), day.get_day_of_month(),
                                           int(hour.get_value()), int(minute.get_value()), 0)
            begin = float(when.to_unix())
            end = begin + int(length.get_value()) * 60
            if end <= time.time() + 30:
                error.set_label(_("err_schedule_past"))
                error.set_visible(True)
                return
            s = store.Schedule(name=ch.name, url=ch.url, start=max(begin, time.time()), end=end,
                               user_agent=ch.user_agent, referrer=ch.referrer)
            self.data.schedules.append(s)
            self.data.save_schedules()
            dialog.close()
            self._toast(_("scheduled", name=ch.name, when=when_text(s.start, s.end)), 6)
            self._update_inhibit()
            if self.rec_dialog is not None:
                self._fill_recordings()
            self._tick()
        cancel.connect("clicked", lambda _b: dialog.close())
        ok.connect("clicked", save)
        dialog.present(self)

    def _tick(self):
        now = time.time()
        changed = False
        for s in self.data.schedules:
            todo = s.due(now)
            if todo == "missed":
                s.state = "missed"
                changed = True
                self._toast(_("schedule_missed", name=s.name), 8)
            elif todo == "start":
                s.state = "recording"
                changed = True
                ch = self.by_url.get(s.url) or store.Channel(
                    name=s.name, url=s.url, user_agent=s.user_agent, referrer=s.referrer,
                    dvb=store.is_dvb_url(s.url))
                self.start_recording(ch, duration=s.end - now, schedule=s)
        # Le programmate finite da più di una settimana si dimenticano.
        old = [s for s in self.data.schedules if s.state != "waiting" and s.state != "recording"
               and s.end < now - 7 * 86400]
        for s in old:
            self.data.schedules.remove(s)
            changed = True
        if changed:
            self.data.save_schedules()
            if self.rec_dialog is not None:
                self._fill_recordings()
        self._update_inhibit()
        return True

    # ── finestra delle registrazioni ──────────────────────────────────────
    def show_recordings(self):
        if self.rec_dialog is not None:
            return
        self.rec_page = Adw.PreferencesPage(description=_("rec_legal"))
        self.rec_groups = []
        view = Adw.ToolbarView(content=self.rec_page)
        view.add_top_bar(Adw.HeaderBar())
        self.rec_dialog = Adw.Dialog(title=_("recordings"), content_width=560, content_height=560,
                                     child=view)
        self.rec_dialog.connect("closed", self._on_rec_dialog_closed)
        self._fill_recordings()
        self.rec_dialog.present(self)

    def _on_rec_dialog_closed(self, _d):
        self.rec_dialog = None
        self.rec_rows = {}

    def _fill_recordings(self):
        for g in self.rec_groups:
            self.rec_page.remove(g)
        self.rec_groups = []
        self.rec_rows = {}

        active = Adw.PreferencesGroup(title=_("rec_active"))
        for r in self.recordings:
            if not r["rec"].running:
                continue
            row = Adw.ActionRow(title=GLib.markup_escape_text(r["ch"].name),
                                subtitle=self._rec_subtitle(r))
            row.add_css_class("numeric")
            stop = Gtk.Button(label=_("stop"), valign=Gtk.Align.CENTER)
            stop.add_css_class("destructive-action")
            stop.connect("clicked", lambda _b, rec=r["rec"]: rec.stop())
            row.add_suffix(stop)
            active.add(row)
            self.rec_rows[id(r)] = row
        if not self.rec_rows:
            active.add(Adw.ActionRow(title=_("rec_none")))
        self.rec_groups.append(active)

        sched = Adw.PreferencesGroup(title=_("rec_scheduled"))
        if self.current is not None and not self.current.web:
            add = Gtk.Button(icon_name="list-add-symbolic", valign=Gtk.Align.CENTER,
                             tooltip_text=_("schedule_title"), action_name="win.schedule")
            add.add_css_class("flat")
            sched.set_header_suffix(add)
        waiting = sorted((s for s in self.data.schedules), key=lambda s: s.start)
        for s in waiting:
            state = _(f"state_{s.state}")
            row = Adw.ActionRow(title=GLib.markup_escape_text(s.name),
                                subtitle=GLib.markup_escape_text(f"{when_text(s.start, s.end)} · {state}"))
            if s.state != "recording":
                remove = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                                    tooltip_text=_("remove"))
                remove.add_css_class("flat")
                remove.update_property([Gtk.AccessibleProperty.LABEL], [_("remove")])
                remove.connect("clicked", lambda _b, sc=s: self._remove_schedule(sc))
                row.add_suffix(remove)
            sched.add(row)
        if not waiting:
            sched.add(Adw.ActionRow(title=_("schedule_none"), subtitle=_("schedule_none_sub")))
        self.rec_groups.append(sched)

        done = Adw.PreferencesGroup(title=_("rec_done"))
        folder = Gtk.Button(icon_name="folder-open-symbolic", valign=Gtk.Align.CENTER,
                            tooltip_text=_("open_folder"))
        folder.add_css_class("flat")
        folder.update_property([Gtk.AccessibleProperty.LABEL], [_("open_folder")])
        folder.connect("clicked", lambda _b: self._open_rec_folder())
        done.set_header_suffix(folder)
        for path in reversed(self.finished):
            row = Adw.ActionRow(title=GLib.markup_escape_text(os.path.basename(path)),
                                subtitle=GLib.markup_escape_text(os.path.dirname(path)),
                                activatable=True)
            row.add_suffix(Gtk.Image(icon_name="media-playback-start-symbolic"))
            row.connect("activated", lambda _r, p=path: Gtk.FileLauncher.new(
                Gio.File.new_for_path(p)).launch(self, None, None))
            done.add(row)
        if not self.finished:
            done.add(Adw.ActionRow(title=_("rec_done_none"),
                                   subtitle=GLib.markup_escape_text(self.rec_folder())))
        self.rec_groups.append(done)
        for g in self.rec_groups:
            self.rec_page.add(g)

    def _remove_schedule(self, s):
        if s in self.data.schedules:
            self.data.schedules.remove(s)
            self.data.save_schedules()
        self._update_inhibit()
        self._fill_recordings()

    def _open_rec_folder(self):
        folder = self.rec_folder()
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError:
            pass
        Gtk.FileLauncher.new(Gio.File.new_for_path(folder)).launch(self, None, None)

    # ── stato dei comandi ─────────────────────────────────────────────────
    def _refresh_actions(self):
        ch = self.current
        can_rec = ch is not None and not ch.web and (
            dvb.tools_ok() if ch.dvb else bool(record.find_ffmpeg()))
        self.lookup_action("record").set_enabled(can_rec)
        self.lookup_action("schedule").set_enabled(ch is not None and not ch.web)
        self.lookup_action("retry").set_enabled(ch is not None)
        recording = ch is not None and self._recording_of(ch.url) is not None
        self.rec_btn.set_icon_name("media-playback-stop-symbolic" if recording
                                   else "media-record-symbolic")
        tip = _("record_stop") if recording else _("record")
        self.rec_btn.set_tooltip_text(tip)
        self.rec_btn.update_property([Gtk.AccessibleProperty.LABEL], [tip])
        if recording:
            self.rec_btn.add_css_class("destructive-action")
        else:
            self.rec_btn.remove_css_class("destructive-action")
        self.fav_btn.set_sensitive(ch is not None)
        fav = ch is not None and self.data.is_favorite(ch.url)
        self.fav_btn.set_icon_name("starred-symbolic" if fav else "non-starred-symbolic")
        ftip = _("favorite_remove" if fav else "favorite_add")
        self.fav_btn.set_tooltip_text(ftip)
        self.fav_btn.update_property([Gtk.AccessibleProperty.LABEL], [ftip])
        self.lookup_action("export-m3u").set_enabled(bool(self.data.mine))

    def _refresh_banner(self):
        b = self.banner
        if not record.find_ffmpeg():
            b.set_title(_("err_no_ffmpeg"))
            b.set_revealed(True)
        else:
            b.set_revealed(False)
        lb = self.list_banner
        stale = [e for e in self.load_errors if e[1].startswith("err_fetch") or e[1] == "err_not_playlist"]
        if stale and self.channels:
            lb.set_title(_("list_not_updated"))
            lb.set_button_label(_("retry"))
            lb.set_revealed(True)
        else:
            lb.set_revealed(False)

    # ── barra laterale e schermo intero ───────────────────────────────────
    def _on_sidebar_action(self, action, value):
        action.set_state(value)
        self.split.set_show_sidebar(value.get_boolean())

    def _on_sidebar_shown(self, split, _pspec):
        shown = split.get_show_sidebar()
        self.toggle_sidebar.set_state(GLib.Variant.new_boolean(shown))
        if not self.is_fullscreen() and not split.get_collapsed():
            self.cfg["show_sidebar"] = shown

    def toggle_fullscreen(self):
        if self.is_fullscreen():
            self.unfullscreen()
        else:
            self.fullscreen()

    def _on_fullscreen(self, *_a):
        fs = self.is_fullscreen()
        self.lookup_action("leave-fullscreen").set_enabled(fs)
        self.content_view.set_reveal_top_bars(not fs)
        self.content_view.set_reveal_bottom_bars(not fs)
        if fs:
            self._sidebar_before = self.split.get_show_sidebar()
            self.split.set_show_sidebar(False)
        else:
            self.split.set_show_sidebar(getattr(self, "_sidebar_before", True))

    # ── preferenze ────────────────────────────────────────────────────────
    def _set(self, key, value):
        self.cfg[key] = value
        save_settings(self.cfg)

    def show_preferences(self):
        page = Adw.PreferencesPage()
        look = Adw.PreferencesGroup(title=_("group_look"))
        theme_row = Adw.ComboRow(title=_("theme"), model=Gtk.StringList.new(
            [_(f"theme_{t}") for t in THEMES]))
        theme = self.cfg.get("theme", "system")
        theme_row.set_selected(THEMES.index(theme) if theme in THEMES else 0)
        theme_row.connect("notify::selected", self._on_theme)
        look.add(theme_row)
        page.add(look)

        lists = Adw.PreferencesGroup(title=_("group_lists"), description=_("lists_desc"))
        add = Gtk.MenuButton(icon_name="list-add-symbolic", valign=Gtk.Align.CENTER,
                             tooltip_text=_("add_list"))
        add.add_css_class("flat")
        add_menu = Gio.Menu()
        add_menu.append(_("add_list_url"), "win.add-list-url")
        add_menu.append(_("add_list_file"), "win.add-list-file")
        add.set_menu_model(add_menu)
        lists.set_header_suffix(add)
        self._list_rows = []
        self._lists_group = lists
        self._fill_list_rows()
        auto = Adw.SwitchRow(title=_("auto_update"), subtitle=_("auto_update_sub"),
                             active=self.cfg["auto_update"])
        auto.connect("notify::active", lambda r, _p: self._set("auto_update", r.get_active()))
        self._auto_row = auto
        lists.add(auto)
        page.add(lists)

        dvb_group = Adw.PreferencesGroup(title=_("group_dvb"))
        n_dvb = sum(1 for c in self.channels if c.dvb)
        if self.adapters:
            for a in self.adapters:
                dvb_group.add(Adw.ActionRow(title=GLib.markup_escape_text(a["name"]),
                                            subtitle=" · ".join(sorted(a["systems"]))))
        else:
            dvb_group.add(Adw.ActionRow(title=_("dvb_no_tuner"), subtitle=_("dvb_no_tuner_sub")))
        scan_row = Adw.ActionRow(title=_("dvb_scan"), subtitle=_("dvb_channels_sub", n=n_dvb),
                                 activatable=True)
        scan_row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        scan_row.connect("activated", lambda _r: self.dvb_scan_dialog())
        dvb_group.add(scan_row)
        page.add(dvb_group)

        rec = Adw.PreferencesGroup(title=_("group_recording"), description=_("rec_legal"))
        folder = Adw.ActionRow(title=_("rec_folder"), subtitle=GLib.markup_escape_text(self.rec_folder()),
                               activatable=True)
        folder.add_suffix(Gtk.Image(icon_name="folder-open-symbolic"))
        folder.connect("activated", self._choose_rec_folder)
        rec.add(folder)
        fmt = Adw.ComboRow(title=_("rec_format"), subtitle=_("rec_format_sub"),
                           model=Gtk.StringList.new(["MKV (Matroska)", "MPEG-TS"]))
        fmt.set_selected(FORMATS.index(self.cfg["rec_format"]))
        fmt.connect("notify::selected", lambda r, _p: self._set("rec_format", FORMATS[r.get_selected()]))
        rec.add(fmt)
        page.add(rec)

        play = Adw.PreferencesGroup(title=_("group_playback"))
        resume = Adw.SwitchRow(title=_("resume"), subtitle=_("resume_sub"), active=self.cfg["resume"])
        resume.connect("notify::active", lambda r, _p: self._set("resume", r.get_active()))
        play.add(resume)
        logos = Adw.SwitchRow(title=_("logos"), subtitle=_("logos_sub"), active=self.cfg["logos"])
        logos.connect("notify::active", self._on_logos)
        play.add(logos)
        page.add(play)

        for name, cb in (("add-list-url", self._add_list_url), ("add-list-file", self._add_list_file)):
            if self.lookup_action(name) is None:
                action = Gio.SimpleAction.new(name, None)
                action.connect("activate", lambda _a, _p, f=cb: f())
                self.add_action(action)

        dialog = Adw.PreferencesDialog(title=_("preferences").rstrip("…"))
        dialog.add(page)
        self._prefs = dialog
        dialog.connect("closed", self._on_prefs_closed)
        dialog.present(self)

    def _on_logos(self, row, _pspec):
        self._set("logos", row.get_active())
        self.logos.enabled = row.get_active()
        # Ridisegna le righe: compaiono o spariscono i loghi.
        self.filter.changed(Gtk.FilterChange.DIFFERENT)

    def _on_prefs_closed(self, _d):
        self._prefs = None
        if getattr(self, "_lists_changed", False):
            self._lists_changed = False
            self.reload_channels(fetch="auto")

    def _fill_list_rows(self):
        group = self._lists_group
        for row in self._list_rows:
            group.remove(row)
        self._list_rows = []
        for i, p in enumerate(self.cfg["playlists"]):
            age = store.cache_age(p["url"]) if p["kind"] == "url" else None
            sub = p["url"]
            if p["kind"] == "url":
                sub += "\n" + (_("list_updated", when=GLib.DateTime.new_from_unix_local(
                    int(time.time() - age)).format("%x %H:%M")) if age is not None else _("list_never"))
            row = Adw.ActionRow(title=GLib.markup_escape_text(p["name"]),
                                subtitle=GLib.markup_escape_text(sub), subtitle_lines=3)
            switch = Gtk.Switch(active=p["enabled"], valign=Gtk.Align.CENTER)
            switch.update_property([Gtk.AccessibleProperty.LABEL], [_("list_enabled", name=p["name"])])
            switch.connect("notify::active", lambda s, _p, idx=i: self._toggle_list(idx, s.get_active()))
            remove = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                                tooltip_text=_("remove"))
            remove.add_css_class("flat")
            remove.update_property([Gtk.AccessibleProperty.LABEL], [_("remove")])
            remove.connect("clicked", lambda _b, idx=i: self._remove_list(idx))
            row.add_suffix(switch)
            row.add_suffix(remove)
            row.set_activatable_widget(switch)
            group.add(row)
            self._list_rows.append(row)
        if not self.cfg["playlists"]:
            restore = Adw.ActionRow(title=store.FREE_TV_NAME, subtitle=_("list_restore"),
                                    activatable=True)
            restore.add_suffix(Gtk.Image(icon_name="list-add-symbolic"))
            restore.connect("activated", lambda _r: self._add_list(store.FREE_TV_NAME,
                                                                   store.FREE_TV_URL, "url"))
            group.add(restore)
            self._list_rows.append(restore)
        # La riga «Aggiorna ogni giorno» resta l'ultima.
        auto = getattr(self, "_auto_row", None)
        if auto is not None and auto.get_parent() is not None:
            group.remove(auto)
            group.add(auto)

    def _toggle_list(self, i, on):
        if 0 <= i < len(self.cfg["playlists"]):
            self.cfg["playlists"][i]["enabled"] = on
            save_settings(self.cfg)
            self._lists_changed = True

    def _remove_list(self, i):
        if 0 <= i < len(self.cfg["playlists"]):
            del self.cfg["playlists"][i]
            save_settings(self.cfg)
            self._lists_changed = True
            self._fill_list_rows()

    def _add_list(self, name, url, kind):
        if any(p["url"] == url for p in self.cfg["playlists"]):
            self._toast(_("list_exists"), 4)
            return
        self.cfg["playlists"].append({"name": name or url, "url": url, "kind": kind, "enabled": True})
        self.cfg["consent"] = True
        save_settings(self.cfg)
        self._lists_changed = True
        if getattr(self, "_prefs", None) is not None:
            self._fill_list_rows()
        else:
            self.reload_channels(fetch="auto")

    def _add_list_url(self):
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(description=_("add_list_desc"))
        name = Adw.EntryRow(title=_("list_name"))
        url = Adw.EntryRow(title=_("list_url"), input_purpose=Gtk.InputPurpose.URL)
        group.add(name)
        group.add(url)
        page.add(group)
        error = Gtk.Label(wrap=True, visible=False, margin_start=12, margin_end=12)
        error.add_css_class("error")
        cancel = Gtk.Button(label=_("cancel"))
        ok = Gtk.Button(label=_("add"), sensitive=False)
        ok.add_css_class("suggested-action")
        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        header.pack_start(cancel)
        header.pack_end(ok)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.append(error)
        body.append(page)
        view = Adw.ToolbarView(content=body)
        view.add_top_bar(header)
        dialog = Adw.Dialog(title=_("add_list_url").rstrip("…"), content_width=480, child=view)
        url.connect("changed", lambda e: ok.set_sensitive(bool(e.get_text().strip())))

        def save(*_a):
            u = url.get_text().strip()
            if not store.valid_playlist_url(u):
                error.set_label(_("err_bad_playlist_url"))
                error.set_visible(True)
                return
            dialog.close()
            self._add_list(store.clean_text(name.get_text(), 80) or u.rsplit("/", 1)[-1] or u, u, "url")
        cancel.connect("clicked", lambda _b: dialog.close())
        ok.connect("clicked", save)
        url.connect("entry-activated", save)
        dialog.present(getattr(self, "_prefs", None) or self)

    def _add_list_file(self):
        dialog = Gtk.FileDialog(title=_("add_list_file").rstrip("…"), filters=self._m3u_filters())

        def done(d, result):
            try:
                path = d.open_finish(result).get_path()
            except GLib.Error:
                return
            if path:
                self._add_list(os.path.basename(path), path, "file")
        dialog.open(self, None, done)

    def _choose_rec_folder(self, row):
        dialog = Gtk.FileDialog(title=_("rec_folder"))
        folder = self.rec_folder()
        if os.path.isdir(folder):
            dialog.set_initial_folder(Gio.File.new_for_path(folder))

        def done(d, result):
            try:
                path = d.select_folder_finish(result).get_path()
            except GLib.Error:
                return
            if path:
                self._set("rec_dir", path)
                row.set_subtitle(GLib.markup_escape_text(path))
        dialog.select_folder(self, None, done)

    def _on_theme(self, row, _pspec):
        self._set("theme", THEMES[row.get_selected()])
        apply_color_scheme(self.cfg["theme"])

    # ── finestre di servizio ──────────────────────────────────────────────
    def show_guide(self):
        code = "it" if LANG.startswith("it") else "en"
        for d in DOC_DIRS:
            for name in (f"MANUAL_{code}.md", f"MANUAL_{code}.md.gz"):
                path = os.path.join(d, name)
                if os.path.isfile(path):
                    Gtk.FileLauncher.new(Gio.File.new_for_path(path)).launch(self, None, None)
                    return
        self._show_error(_("guide_missing"))

    def show_shortcuts(self):
        group = Adw.PreferencesGroup()
        for title, accel in ((_("search_channels"), "<Control>f"),
                             (_("next_channel"), "<Control>Page_Down"),
                             (_("previous_channel"), "<Control>Page_Up"),
                             (_("record"), "<Control>r"),
                             (_("fullscreen"), "F11"), (_("show_channels"), "F9"),
                             (_("add_channel"), "<Control>n"), (_("refresh"), "F5"),
                             (_("recordings"), "<Control><Shift>r"),
                             (_("preferences"), "<Control>comma"),
                             (_("shortcuts"), "<Control>question"), (_("main_menu"), "F10"),
                             (_("sc_close"), "<Control>w"), (_("sc_quit"), "<Control>q")):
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

    def _toast(self, text, timeout=5):
        self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(text), timeout=timeout))

    def _show_error(self, heading, detail=""):
        dialog = Adw.AlertDialog(heading=heading, body=detail)
        dialog.add_response("close", _("close"))
        dialog.present(self)

    # ── chiusura ──────────────────────────────────────────────────────────
    def present_again(self):
        """Riaperta dal menu delle applicazioni mentre lavorava in background."""
        if self._background:
            self._background = False
            self.get_application().release()
        self.present()

    def _on_close(self, *_a):
        busy = any(r["rec"].running for r in self.recordings)
        waiting = any(s.state == "waiting" for s in self.data.schedules)
        if (busy or waiting) and not self._force_close:
            dialog = Adw.AlertDialog(heading=_("close_title"),
                                     body=_("close_body_rec") if busy else _("close_body_sched"))
            dialog.add_response("cancel", _("cancel"))
            dialog.add_response("background", _("keep_background"))
            dialog.add_response("quit", _("quit_anyway"))
            dialog.set_response_appearance("quit", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.set_response_appearance("background", Adw.ResponseAppearance.SUGGESTED)
            dialog.set_default_response("background")
            dialog.set_close_response("cancel")

            def answered(_d, response):
                if response == "background":
                    self._stop_stream()
                    self.current = None
                    self.video_stack.set_visible_child_name("idle")
                    self.title.set_title(APP_NAME)
                    self.title.set_subtitle("")
                    if not self._background:
                        self._background = True
                        self.get_application().hold()
                    self.set_visible(False)
                elif response == "quit":
                    self._force_close = True
                    self.close()
            dialog.connect("response", answered)
            dialog.present(self)
            return True
        self._stop_stream()
        for r in self.recordings:
            r["rec"].stop()
        for r in self.recordings:
            r["rec"].wait(record.STOP_KILL + 2)
        if self.scanner is not None:
            self.scanner.cancel()
        self.tuners.stop_all()
        if self._scheduler:
            GLib.source_remove(self._scheduler)
            self._scheduler = 0
        if self.inhibit_cookie:
            self.get_application().uninhibit(self.inhibit_cookie)
            self.inhibit_cookie = 0
        if self._background:
            self._background = False
            self.get_application().release()
        w, h = self.get_default_size()
        self.cfg.update(width=w, height=h, maximized=self.is_maximized())
        save_settings(self.cfg)
        return False


class VisionApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def do_startup(self):
        Adw.Application.do_startup(self)
        if LANG.split("_")[0] in ("ar",):
            Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL)
        if not theme_has_icon():
            ensure_icon()
        if os.path.isfile(STYLE_SRC):
            provider = Gtk.CssProvider()
            provider.load_from_path(STYLE_SRC)
            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        # Il video sta su fondo nero, come in ogni lettore: le bande ai lati
        # non cambiano colore con il tema. Nessun testo è scritto sul nero.
        # I loghi stanno su una tessera bianca anche nel tema scuro: sono
        # disegnati per il fondo chiaro, e scritte scure su prugna non si
        # leggerebbero.
        video_css = Gtk.CssProvider()
        video_css.load_from_string(
            ".rusca-video { background-color: #000000; }"
            ".rusca-logo { background-color: #ffffff; border-radius: 6px; padding: 3px; }")
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), video_css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        apply_color_scheme(load_settings().get("theme", "system"))
        Adw.StyleManager.get_default().connect("notify::dark", lambda *_a: self.update_theme())
        self.connect("window-added", lambda *_a: self.update_theme())
        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", lambda *_a: [w.close() for w in self.get_windows()])
        self.add_action(quit_action)
        for action, accels in (("app.quit", ["<Control>q"]), ("window.close", ["<Control>w"]),
                               ("win.search", ["<Control>f"]),
                               ("win.next", ["<Control>Page_Down"]),
                               ("win.previous", ["<Control>Page_Up"]),
                               ("win.record", ["<Control>r"]),
                               ("win.recordings", ["<Control><Shift>r"]),
                               ("win.fullscreen", ["F11"]),
                               ("win.leave-fullscreen", ["Escape"]),
                               ("win.show-sidebar", ["F9"]),
                               ("win.add-channel", ["<Control>n"]),
                               ("win.refresh", ["F5"]),
                               ("win.preferences", ["<Control>comma"]),
                               ("win.shortcuts", ["<Control>question"])):
            self.set_accels_for_action(action, accels)

    def update_theme(self):
        dark = Adw.StyleManager.get_default().get_dark()
        for window in self.get_windows():
            window.remove_css_class("rusca-light" if dark else "rusca-dark")
            window.add_css_class("rusca-dark" if dark else "rusca-light")

    def do_activate(self):
        win = self.props.active_window or next(
            (w for w in self.get_windows() if isinstance(w, VisionWindow)), None)
        if win is None:
            VisionWindow(self).present()
        else:
            win.present_again()


def main():
    GLib.set_prgname(APP_ID)
    GLib.set_application_name(APP_NAME)
    return VisionApp().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
