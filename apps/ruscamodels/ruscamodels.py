#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RuscaModels 2.00.0 — i modelli di intelligenza artificiale, in un posto solo.

Il pannello unico in cui si importano i modelli di tutti i motori di
RuscaLinux: modelli linguistici (llama.cpp), Whisper, Vosk, voci Piper,
sintesi vocale e modelli per immagini e video. Le altre app li trovano da
sole e servono solo a scegliere quale usare e su quale scheda grafica.
RuscaModels non scarica niente: i file si scaricano dal browser e si
importano qui. Tutto resta sul computer.

Copyright (C) 2026 Nunzio Curcuruto — https://www.ruscalinux.org
Licenza: GNU GPL 3.0 o successiva.

Requisiti: Python 3.10+, PyGObject, GTK 4.18+, libadwaita 1.7+.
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
import models_store as store  # noqa: E402
import rusca_models as models  # noqa: E402

APP_ID = "org.ruscalinux.RuscaModels"
APP_NAME = "RuscaModels"
APP_VERSION = "2.00.0"
STYLE_SRC = os.path.join(BASE_DIR, "style.css")
ICON_SRC = os.path.join(BASE_DIR, "ruscamodels.svg")
LANG_DIR = os.path.join(BASE_DIR, "lang")
CONFIG_DIR = os.path.join(GLib.get_user_config_dir(), "ruscamodels")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")
DEFAULTS = {"theme": "system", "page": "llm", "width": 860, "height": 640, "maximized": False}
THEMES = ("system", "light", "dark")

# Le pagine, nell'ordine della barra laterale: tipo, icona, app che lo usano.
PAGES = (
    ("embedding", "system-search-symbolic", "RuscaLore"),
    ("lora", "applications-science-symbolic", "RuscaLore"),
    ("llm", "accessories-dictionary-symbolic", "RuscaLLama, RuscaTranslator, RuscaLLisse, RuscaDubbing"),
    ("whisper", "audio-x-generic-symbolic", "RuscaVox, RuscaDubbing, RuscaMark"),
    ("vosk", "audio-input-microphone-symbolic", "RuscaLLisse, RuscaMark"),
    ("piper", "audio-speakers-symbolic", "RuscaLLisse, RuscaMark"),
    ("tts", "media-playback-start-symbolic", "RuscaVox, RuscaDubbing"),
    ("diffusion", "image-x-generic-symbolic", "RuscaLLama"),
)
KIND_IDS = tuple(k for k, _i, _a in PAGES)
# Estensioni nel selettore dei file, per tipo.
PATTERNS = {k: tuple("*" + e for e in r["ext"]) for k, r in store.RULES.items()}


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


SYSTEM_ICON = os.path.join("/usr/share/icons/hicolor/scalable/apps", f"{APP_ID}.svg")


def user_icon_path():
    return os.path.join(GLib.get_user_data_dir(), "icons", "hicolor", "scalable",
                        "apps", f"{APP_ID}.svg")


def drop_stale_user_icon(system_icon=SYSTEM_ICON):
    """Toglie la copia dell'icona nella home se c'e' quella del pacchetto.

    Fino alla 1.99.4 ensure_icon() partiva sempre, anche con il pacchetto
    installato: la copia in ~/.local/share/icons restava quella del primo
    avvio e copriva l'icona di sistema, anche dopo un aggiornamento con
    l'icona nuova (14 dicembre 2026)."""
    dest = user_icon_path()
    if os.path.isfile(system_icon) and os.path.isfile(dest):
        try:
            os.remove(dest)
        except OSError:
            pass


def ensure_icon():
    dest = user_icon_path()
    if os.path.exists(dest) or not os.path.isfile(ICON_SRC):
        return
    try:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(ICON_SRC, "rb") as s, open(dest, "wb") as d:
            d.write(s.read())
    except OSError:
        pass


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
    if cfg["page"] not in KIND_IDS:
        cfg["page"] = "llm"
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


def human_size(n):
    """Dimensione leggibile (GLib usa le unità decimali, come File)."""
    return GLib.format_size(int(max(0, n)))


def old_image_folders():
    """Le cartelle aggiunte in RuscaLLama prima di RuscaModels (img_folders):
    diventano cartelle collegate dei modelli per immagini."""
    path = os.path.join(GLib.get_user_config_dir(), "ruscallama", "settings.json")
    try:
        with open(path, encoding="utf-8") as f:
            folders = json.load(f).get("img_folders", [])
        return [d for d in folders if isinstance(d, str)]
    except (OSError, ValueError, AttributeError):
        return []


def show_about_dialog(parent, tr, app_id, app_name, version, description, has_icon,
                      components=()):
    """Finestra «Informazioni» comune alle RuscaLinux OS Apps (specifiche,
    sezioni 3.10 e 12)."""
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


def open_uri(parent, uri):
    def done(launcher, result):
        try:
            launcher.launch_finish(result)
        except GLib.Error:
            pass
    Gtk.UriLauncher.new(uri).launch(parent, None, done)


def open_folder(parent, path):
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        pass
    Gtk.FileLauncher.new(Gio.File.new_for_path(path)).launch(parent, None, None)


# ── Finestra ─────────────────────────────────────────────────────────────────
class ModelsWindow(Adw.ApplicationWindow):
    def __init__(self, app, page=None):
        super().__init__(application=app, title=APP_NAME)
        self.cfg = load_settings()
        if page in KIND_IDS:
            self.cfg["page"] = page
        self.set_default_size(self.cfg["width"], self.cfg["height"])
        self.set_size_request(360, 294)
        if self.cfg["maximized"]:
            self.maximize()
        self.kind = self.cfg["page"]
        self.importer = None
        self.pending_trash = set()          # elementi tolti con «Annulla» ancora possibile
        self._monitors = []
        self._refresh_timer = 0
        self._build_actions()
        self._build_ui()
        self.show_kind(self.kind)
        self.connect("close-request", self._on_close)

    # ── azioni ────────────────────────────────────────────────────────────
    def _build_actions(self):
        for name, cb in (("import", self.import_files), ("import-folder", self.import_folder),
                         ("link", self.link_folder), ("open-folder", self.open_user_folder),
                         ("guide", self.show_guide), ("cancel", self.cancel_import),
                         ("preferences", self.show_preferences),
                         ("shortcuts", self.show_shortcuts), ("about", self.show_about)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda _a, _p, f=cb: f())
            self.add_action(action)

    def _build_ui(self):
        # barra laterale: i tipi di modelli
        self.sidebar = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.sidebar.add_css_class("navigation-sidebar")
        self.side_rows = {}
        self.count_labels = {}
        for kind, icon, _apps in PAGES:
            box = Gtk.Box(spacing=12, margin_top=6, margin_bottom=6, margin_start=6, margin_end=6)
            box.append(Gtk.Image(icon_name=icon))
            label = Gtk.Label(label=_("kind_" + kind), xalign=0, hexpand=True, wrap=True)
            box.append(label)
            count = Gtk.Label()
            count.add_css_class("dim-label")
            count.add_css_class("numeric")
            box.append(count)
            row = Gtk.ListBoxRow(child=box)
            row.kind = kind
            self.sidebar.append(row)
            self.side_rows[kind] = row
            self.count_labels[kind] = count
        self.sidebar.connect("row-activated", lambda _l, row: self._on_side(row))
        side_header = Adw.HeaderBar()
        side_header.set_title_widget(Adw.WindowTitle(title=APP_NAME))
        side_view = Adw.ToolbarView(content=Gtk.ScrolledWindow(
            child=self.sidebar, hscrollbar_policy=Gtk.PolicyType.NEVER))
        side_view.add_top_bar(side_header)

        # contenuto
        header = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title="")
        header.set_title_widget(self.title)
        add = Gtk.Button(icon_name="list-add-symbolic", action_name="win.import",
                         tooltip_text=_("import_files"))
        add.update_property([Gtk.AccessibleProperty.LABEL], [_("import_files")])
        header.pack_start(add)
        menu = Gio.Menu()
        tool = Gio.Menu()
        tool.append(_("open_folder"), "win.open-folder")
        tool.append(_("guide"), "win.guide")
        menu.append_section(None, tool)
        app_menu = Gio.Menu()
        app_menu.append(_("preferences"), "win.preferences")
        app_menu.append(_("shortcuts"), "win.shortcuts")
        app_menu.append(_("about"), "win.about")
        menu.append_section(None, app_menu)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu,
                                       primary=True, tooltip_text=_("main_menu")))
        self.page_holder = Adw.Bin()
        self.toasts = Adw.ToastOverlay(child=self.page_holder)
        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("drop", self._on_drop)
        self.toasts.add_controller(drop)

        self.progress = Gtk.ProgressBar(show_text=True, hexpand=True, valign=Gtk.Align.CENTER)
        cancel = Gtk.Button(label=_("cancel"), action_name="win.cancel")
        self.progress_bar = Gtk.ActionBar(revealed=False)
        self.progress_bar.pack_start(self.progress)
        self.progress_bar.pack_end(cancel)

        content_view = Adw.ToolbarView(content=self.toasts)
        content_view.add_top_bar(header)
        content_view.add_bottom_bar(self.progress_bar)
        self.content_page = Adw.NavigationPage(title="", child=content_view)
        self.split = Adw.NavigationSplitView(
            sidebar=Adw.NavigationPage(title=APP_NAME, child=side_view),
            content=self.content_page)
        self.set_content(self.split)
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 600sp"))
        narrow.add_setter(self.split, "collapsed", True)
        self.add_breakpoint(narrow)

    # ── pagine ────────────────────────────────────────────────────────────
    def _on_side(self, row):
        self.show_kind(row.kind)
        self.split.set_show_content(True)

    def show_kind(self, kind):
        if kind not in KIND_IDS:
            return
        self.kind = kind
        self.cfg["page"] = kind
        save_settings(self.cfg)
        self.sidebar.select_row(self.side_rows[kind])
        self.title.set_title(_("kind_" + kind))
        self.content_page.set_title(_("kind_" + kind))
        self.lookup_action("import-folder").set_enabled(store.RULES[kind]["folder"])
        self.lookup_action("link").set_enabled(kind in models.LINKABLE)
        self._watch()
        self.refresh()

    def _watch(self):
        for m in self._monitors:
            m.cancel()
        self._monitors = []
        places = list(models.dirs(self.kind)) + [os.path.dirname(models.config_file())]
        if self.kind in models.LINKABLE:
            places += models.linked(self.kind)
        try:
            models.ensure_user_dir(self.kind)
            os.makedirs(os.path.dirname(models.config_file()), exist_ok=True)
        except OSError:
            pass
        for d in places:
            if not os.path.isdir(d):
                continue
            try:
                m = Gio.File.new_for_path(d).monitor_directory(Gio.FileMonitorFlags.NONE, None)
            except GLib.Error:
                continue
            m.connect("changed", self._on_changed)
            self._monitors.append(m)

    def _on_changed(self, *_a):
        if not self._refresh_timer:
            self._refresh_timer = GLib.timeout_add(700, self._refresh_timeout)

    def _refresh_timeout(self):
        self._refresh_timer = 0
        self.refresh()
        return False

    def refresh(self):
        kind = self.kind
        for k, _i, _a in PAGES:
            n = len([e for e in store.entries(k) if e["path"] not in self.pending_trash
                     and e["note"] not in ("note_unknown",)])
            self.count_labels[k].set_label(str(n) if n else "")
        page = Adw.PreferencesPage()
        apps = dict((k, a) for k, _i, a in PAGES)[kind]

        intro = Adw.PreferencesGroup(title=_("kind_" + kind),
                                     description=_("desc_" + kind) + "\n" + _("used_by", apps=apps))
        types = ", ".join(store.RULES[kind]["ext"])
        rows = [("import_files", _("import_files_sub", types=types), "win.import", "document-open-symbolic")]
        if store.RULES[kind]["folder"]:
            rows.append(("import_folder", _("import_folder_sub"), "win.import-folder",
                         "folder-symbolic"))
        if kind in models.LINKABLE:
            rows.append(("link_folder", _("link_folder_sub"), "win.link", "insert-link-symbolic"))
        rows.append(("guide", _("guide_sub"), "win.guide", "help-browser-symbolic"))
        for title, sub, action, icon in rows:
            row = Adw.ActionRow(title=_(title), subtitle=sub, activatable=True,
                                action_name=action)
            row.add_prefix(Gtk.Image(icon_name=icon))
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            intro.add(row)
        page.add(intro)

        installed = Adw.PreferencesGroup(
            title=_("installed"),
            description=_("free_space", size=human_size(store.free_space(kind))))
        folder_btn = Gtk.Button(icon_name="folder-open-symbolic", valign=Gtk.Align.CENTER,
                                tooltip_text=_("open_folder"), action_name="win.open-folder")
        folder_btn.add_css_class("flat")
        folder_btn.update_property([Gtk.AccessibleProperty.LABEL], [_("open_folder")])
        installed.set_header_suffix(folder_btn)
        items = [e for e in store.entries(kind) if e["path"] not in self.pending_trash]
        if not items:
            empty = Adw.ActionRow(title=_("none_yet"), subtitle=_("drop_hint"))
            empty.add_css_class("dim-label")
            installed.add(empty)
        for e in items:
            installed.add(self._entry_row(e))
        page.add(installed)

        if kind in models.LINKABLE and models.linked(kind):
            linked = Adw.PreferencesGroup(title=_("linked"), description=_("linked_desc"))
            for d in models.linked(kind):
                row = Adw.ActionRow(title=GLib.markup_escape_text(os.path.basename(d) or d),
                                    subtitle=GLib.markup_escape_text(d))
                if not os.path.isdir(d):
                    row.set_subtitle(GLib.markup_escape_text(_("linked_missing", path=d)))
                btn = Gtk.Button(label=_("unlink"), valign=Gtk.Align.CENTER)
                btn.connect("clicked", lambda _b, d=d: self.unlink_folder(d))
                row.add_suffix(btn)
                linked.add(row)
            page.add(linked)
        self.page_holder.set_child(page)

    def _entry_row(self, e):
        where = {"system": _("where_system"), "user": _("where_user"),
                 "linked": _("where_linked")}[e["where"]]
        parts = [human_size(e["size"]), where]
        if e["note"]:
            parts.append(_(e["note"]))
        row = Adw.ActionRow(title=GLib.markup_escape_text(e["name"]),
                            subtitle=GLib.markup_escape_text(" · ".join(parts)))
        row.set_title_lines(2)
        icon = "folder-symbolic" if os.path.isdir(e["path"]) else "text-x-generic-symbolic"
        if e["note"] in ("note_no_json", "note_not_vosk", "note_unknown"):
            icon = "dialog-warning-symbolic"
        row.add_prefix(Gtk.Image(icon_name=icon))
        show = Gtk.Button(icon_name="folder-open-symbolic", valign=Gtk.Align.CENTER,
                          tooltip_text=_("show_in_folder"))
        show.add_css_class("flat")
        show.update_property([Gtk.AccessibleProperty.LABEL], [_("show_in_folder")])
        show.connect("clicked", lambda _b: self._show_in_folder(e["path"]))
        row.add_suffix(show)
        if e["where"] == "user":
            trash = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                               tooltip_text=_("remove"))
            trash.add_css_class("flat")
            trash.update_property([Gtk.AccessibleProperty.LABEL],
                                  [_("remove_named", name=e["name"])])
            trash.connect("clicked", lambda _b: self.remove(e["path"], e["name"]))
            row.add_suffix(trash)
        return row

    def _show_in_folder(self, path):
        f = Gio.File.new_for_path(path)
        Gtk.FileLauncher.new(f).open_containing_folder(self, None, None)

    def _toast(self, text, timeout=5):
        toast = Adw.Toast(title=GLib.markup_escape_text(text), timeout=timeout)
        self.toasts.add_toast(toast)
        return toast

    # ── togliere (nel cestino, con «Annulla») ─────────────────────────────
    def remove(self, path, name):
        self.pending_trash.add(path)
        self.refresh()
        toast = self._toast(_("removed", name=name))
        toast.set_button_label(_("undo"))
        state = {"undo": False}

        def undo(_t):
            state["undo"] = True
            self.pending_trash.discard(path)
            self.refresh()

        def dismissed(_t):
            if state["undo"]:
                return
            self._trash_now(path)

        toast.connect("button-clicked", undo)
        toast.connect("dismissed", dismissed)

    def _trash_now(self, path):
        for p in [path] + store.companions(self.kind_of(path), path):
            try:
                Gio.File.new_for_path(p).trash(None)
            except GLib.Error as e:
                self._show_error(_("err_trash"), e.message)
        self.pending_trash.discard(path)
        self.refresh()

    def kind_of(self, path):
        for kind in KIND_IDS:
            for d in models.dirs(kind):
                if os.path.dirname(path) == d:
                    return kind
        return self.kind

    # ── importare ─────────────────────────────────────────────────────────
    def _filters(self, kind):
        store_ = Gio.ListStore.new(Gtk.FileFilter)
        f = Gtk.FileFilter(name=_("files_of_kind", kind=_("kind_" + kind)))
        for pat in PATTERNS[kind]:
            f.add_pattern(pat)
            f.add_pattern(pat.upper())
        store_.append(f)
        every = Gtk.FileFilter(name=_("all_files"))
        every.add_pattern("*")
        store_.append(every)
        return store_, f

    def import_files(self, folder_name=None, title=None):
        if self.importer:
            return
        kind = self.kind
        filters, default = self._filters(kind)
        dialog = Gtk.FileDialog(title=title or _("import_files"), filters=filters,
                                default_filter=default)

        def chosen(d, result):
            try:
                files = d.open_multiple_finish(result)
            except GLib.Error:
                return
            paths = [files.get_item(i).get_path() for i in range(files.get_n_items())]
            self.start_import(kind, [p for p in paths if p], folder_name)
        dialog.open_multiple(self, None, chosen)

    def import_folder(self):
        if self.importer or not store.RULES[self.kind]["folder"]:
            return
        kind = self.kind
        dialog = Gtk.FileDialog(title=_("import_folder"))

        def chosen(d, result):
            try:
                folder = d.select_folder_finish(result)
            except GLib.Error:
                return
            if folder and folder.get_path():
                self.start_import(kind, [folder.get_path()])
        dialog.select_folder(self, None, chosen)

    def _on_drop(self, _target, value, _x, _y):
        paths = [f.get_path() for f in value.get_files() if f.get_path()]
        if paths and not self.importer:
            self.start_import(self.kind, paths)
            return True
        return False

    def start_import(self, kind, paths, folder_name=None):
        try:
            jobs = store.plan(kind, paths, folder_name)
        except store.ImportError_ as e:
            self._show_error(_("err_import"), _(e.key, name=e.name))
            return
        if not jobs:
            return
        need = sum(store.job_size(j) for j in jobs)
        free = store.free_space(kind)
        if free and need > free:
            self._show_error(_("err_import"), _("err_no_space", need=human_size(need),
                                                free=human_size(free)))
            return
        self.progress.set_fraction(0)
        self.progress.set_text(_("importing"))
        self.progress_bar.set_revealed(True)
        for name in ("import", "import-folder", "link"):
            self.lookup_action(name).set_enabled(False)
        self.importer = store.Importer(
            jobs,
            lambda done, total, name: GLib.idle_add(self._on_progress, done, total, name),
            lambda error, written: GLib.idle_add(self._on_imported, kind, error, written))
        self.importer.start()

    def _on_progress(self, done, total, name):
        self.progress.set_fraction(min(1.0, done / max(1, total)))
        self.progress.set_text(_("importing_named", name=name,
                                 done=human_size(done), total=human_size(total)))
        return False

    def _on_imported(self, kind, error, written):
        name = self.importer.error_name if self.importer else ""
        self.importer = None
        self.progress_bar.set_revealed(False)
        self.lookup_action("import").set_enabled(True)
        self.show_kind(self.kind)
        if error == "cancelled":
            self._toast(_("import_cancelled"))
        elif error:
            self._show_error(_("err_import"), _(error, name=name) if error.startswith("err_") else error)
        else:
            names = ", ".join(os.path.basename(p) for p in written)
            self._toast(_("imported", name=names, kind=_("kind_" + kind)))
        return False

    def cancel_import(self):
        if self.importer:
            self.importer.cancel()

    def link_folder(self):
        if self.kind not in models.LINKABLE:
            return
        kind = self.kind
        dialog = Gtk.FileDialog(title=_("link_folder"))

        def chosen(d, result):
            try:
                folder = d.select_folder_finish(result)
            except GLib.Error:
                return
            if folder and folder.get_path():
                try:
                    models.link(kind, folder.get_path())
                except OSError as e:
                    self._show_error(_("err_link"), str(e))
                    return
                self.show_kind(kind)
                self._toast(_("linked_done", path=folder.get_path()))
        dialog.select_folder(self, None, chosen)

    def unlink_folder(self, folder):
        try:
            models.unlink(self.kind, folder)
        except OSError as e:
            self._show_error(_("err_link"), str(e))
            return
        self.show_kind(self.kind)
        self._toast(_("unlinked", path=folder))

    def open_user_folder(self):
        open_folder(self, models.user_dir(self.kind))

    # ── guida: dove si trovano i file ─────────────────────────────────────
    def show_guide(self):
        kind = self.kind
        page = Adw.PreferencesPage()
        intro = Adw.PreferencesGroup(description=_("guide_intro"))
        page.add(intro)
        dialog = Adw.Dialog(title=_("guide"), content_width=520, content_height=560)
        if kind == "diffusion":
            labels = {"model": _("img_part_model"), "llm": _("img_part_te"),
                      "t5xxl": _("img_part_te"), "vae": "VAE"}
            for item in store.DIFFUSION_GUIDE:
                group = Adw.PreferencesGroup(title=item["name"], description=_(item["desc"]))
                for role, name, url in item["files"]:
                    row = Adw.ActionRow(title=labels.get(role, role),
                                        subtitle=GLib.markup_escape_text(name),
                                        activatable=True)
                    row.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
                    row.connect("activated", lambda _r, u=url: open_uri(self, u))
                    group.add(row)
                btn = Gtk.Button(label=_("import_three"), halign=Gtk.Align.START, margin_top=12)
                btn.add_css_class("pill")

                def go(_b, n=item["name"]):
                    dialog.close()
                    self.import_files(folder_name=n, title=_("import_three_title", name=n))
                btn.connect("clicked", go)
                group.add(btn)
                page.add(group)
        else:
            group = Adw.PreferencesGroup()
            for title, key, url in store.GUIDES[kind]:
                row = Adw.ActionRow(title=title, subtitle=_(key), activatable=True)
                row.set_subtitle_lines(0)
                row.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
                row.connect("activated", lambda _r, u=url: open_uri(self, u))
                group.add(row)
            page.add(group)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        dialog.set_child(view)
        dialog.present(self)

    # ── preferenze, scorciatoie, informazioni ────────────────────────────
    def show_preferences(self):
        dialog = Adw.PreferencesDialog(title=_("preferences"))
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(title=_("appearance"))
        row = Adw.ComboRow(title=_("theme"), model=Gtk.StringList.new(
            [_("theme_system"), _("theme_light"), _("theme_dark")]))
        row.set_selected(THEMES.index(self.cfg["theme"]) if self.cfg["theme"] in THEMES else 0)

        def changed(r, _p):
            self.cfg["theme"] = THEMES[r.get_selected()]
            save_settings(self.cfg)
            apply_color_scheme(self.cfg["theme"])
        row.connect("notify::selected", changed)
        group.add(row)
        page.add(group)
        dialog.add(page)
        dialog.present(self)

    def show_shortcuts(self):
        group = Adw.PreferencesGroup()
        for accel, key in (("<Control>o", "import_files"), ("<Control>comma", "preferences"),
                           ("<Control>question", "shortcuts"), ("F10", "main_menu"),
                           ("<Control>w", "close_window"), ("<Control>q", "quit")):
            ok, keyval, mods = Gtk.accelerator_parse(accel)
            row = Adw.ActionRow(title=_(key))
            row.add_suffix(Gtk.Label(label=Gtk.accelerator_get_label(keyval, mods)))
            group.add(row)
        page = Adw.PreferencesPage()
        page.add(group)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        Adw.Dialog(title=_("shortcuts"), content_width=420, child=view).present(self)

    def show_about(self):
        show_about_dialog(self, _, APP_ID, APP_NAME, APP_VERSION, _("app_description"),
                          theme_has_icon())

    def _show_error(self, heading, detail=""):
        dialog = Adw.AlertDialog(heading=heading, body=detail)
        dialog.add_response("ok", _("close"))
        dialog.present(self)

    def _on_close(self, *_a):
        if self.importer:
            self.importer.cancel()
        for path in list(self.pending_trash):       # «Annulla» non è stato premuto
            self._trash_now(path)
        self.cfg["maximized"] = self.is_maximized()
        if not self.cfg["maximized"]:
            self.cfg["width"], self.cfg["height"] = self.get_default_size()
        save_settings(self.cfg)
        return False


class ModelsApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID,
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)

    def do_startup(self):
        Adw.Application.do_startup(self)
        GLib.set_application_name(APP_NAME)
        apply_color_scheme(load_settings()["theme"])
        drop_stale_user_icon()
        if not theme_has_icon():         # avviato dai sorgenti, senza pacchetto
            ensure_icon()
        models.migrate({"diffusion": old_image_folders()})
        if os.path.isfile(STYLE_SRC):
            provider = Gtk.CssProvider()
            provider.load_from_path(STYLE_SRC)
            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        style = Adw.StyleManager.get_default()
        style.connect("notify::dark", lambda *_a: self.update_theme())
        self.connect("window-added", lambda *_a: self.update_theme())
        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", lambda *_a: [w.close() for w in self.get_windows()])
        self.add_action(quit_action)
        for action, accels in (("app.quit", ["<Control>q"]), ("window.close", ["<Control>w"]),
                               ("win.import", ["<Control>o"]),
                               ("win.preferences", ["<Control>comma"]),
                               ("win.shortcuts", ["<Control>question"])):
            self.set_accels_for_action(action, accels)

    def update_theme(self):
        dark = Adw.StyleManager.get_default().get_dark()
        for window in self.get_windows():
            window.remove_css_class("rusca-light" if dark else "rusca-dark")
            window.add_css_class("rusca-dark" if dark else "rusca-light")

    def do_command_line(self, command_line):
        args = command_line.get_arguments()[1:]
        page = None
        if "--page" in args:
            i = args.index("--page")
            page = args[i + 1] if i + 1 < len(args) else None
        win = self.props.active_window
        if win is None:
            win = ModelsWindow(self, page)
        elif page:
            win.show_kind(page)
        win.present()
        return 0


def main():
    if "--version" in sys.argv[1:]:
        print(f"{APP_NAME} {APP_VERSION}")
        return 0
    if "--help" in sys.argv[1:]:
        print(f"{APP_NAME} {APP_VERSION}\n\nruscamodels [--page {'|'.join(KIND_IDS)}]")
        return 0
    return ModelsApp().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
