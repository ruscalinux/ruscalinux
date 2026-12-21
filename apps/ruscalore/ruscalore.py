#!/usr/bin/python3
"""RuscaLore graphical application."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Adw, Gio, Gdk, GLib

import json
import os
from pathlib import Path

LANG_DIRS = (Path(__file__).resolve().parent / "lang",)
def _available_langs():
    """Le lingue sono i file di lang/ (en.json, it.json, zh_TW.json...): per
    aggiungerne una basta aggiungere il suo file (specifiche, sezione 9.1)."""
    for folder in LANG_DIRS:
        if folder.is_dir():
            found = {p.stem for p in folder.glob("*.json")}
            if found:
                return frozenset(found | {"en"})
    return frozenset({"en"})


SUPPORTED_LANGS = _available_langs()
# Ripieghi fra lingue vicine (specifiche, sezione 9.2): Hong Kong e Macao
# usano il cinese tradizionale, Singapore il semplificato; il portoghese
# senza variante legge il brasiliano, lo slovacco il ceco.
LANG_ALIASES = {"zh_HK": "zh_TW", "zh_MO": "zh_TW", "zh_SG": "zh_CN", "zh": "zh_CN",
                "pt": "pt_BR", "sk": "cs"}
RTL_LANGS = ("ar",)

BUILTIN_EN = {'about_website': 'Website', 'about_support': 'Support', 'about_license': 'License', 'dev_note_title': 'Development Note', 'ai_note': 'Design, specifications and testing by the author; code written with the assistance of AI tools.'}

def _match_lang(raw):
    """Converte un nome di locale (it_IT.UTF-8, pt-BR, zh_TW…) in una lingua supportata."""
    n = raw.split(".")[0].split("@")[0].replace("-", "_").strip()
    base = n.split("_")[0]
    for code in (n, LANG_ALIASES.get(n), base, LANG_ALIASES.get(base)):
        if code in SUPPORTED_LANGS:
            return code
    return None


def _detect_lang():
    env = os.environ.get("RUSCALORE_LANG", "").strip()
    if env:
        found = _match_lang(env)
        if found:
            return found
    try:
        names = GLib.get_language_names()
    except Exception:
        names = []
    for raw in names:
        found = _match_lang(raw)
        if found:
            return found
    return "en"


def _load_lang_file(code):
    for d in LANG_DIRS:
        f = d / f"{code}.json"
        if f.is_file():
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return {str(k): str(v) for k, v in data.items()}
            except (OSError, ValueError):
                pass
    return {}


LANG = _detect_lang()
TR_EN = _load_lang_file("en")
TR = TR_EN if LANG == "en" else _load_lang_file(LANG)


def _(key):
    """Traduzione: lingua attiva → en.json → copia interna → chiave grezza (mai crash)."""
    return TR.get(key) or TR_EN.get(key) or BUILTIN_EN.get(key) or key



def show_about_dialog(parent, tr, app_id, app_name, version, description, has_icon,
                      components=()):
    """Finestra «Informazioni» comune alle RuscaLinux OS Apps.

    Pagina principale: icona, nome, versione, descrizione (sempre visibile:
    in Adw.AboutDialog finirebbe in una sottopagina) e collegamenti. La nota
    di sviluppo e' una riga dell'elenco, come la licenza: con un clic apre la
    sua pagina nella stessa finestra (specifiche, sezioni 3.10 e 12).
    `tr` restituisce il testo tradotto di una chiave di lang/.
    `components`: componenti esterni (nome, licenza, indirizzo), mostrati in
    un gruppo «Componenti esterni» (specifiche, sezioni 3.10 e 6)."""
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

    # Pagina della nota: testo a colore pieno (contrasto >= 4,5:1), pulsante
    # indietro nella barra in alto, tradotto da libadwaita.
    note_label = Gtk.Label(label=tr("ai_note"), wrap=True, xalign=0, valign=Gtk.Align.START,
                           margin_top=12, margin_bottom=24, margin_start=24, margin_end=24)
    note_label.add_css_class("body")
    note_view = Adw.ToolbarView(content=note_label)
    note_view.add_top_bar(Adw.HeaderBar())
    note_page = Adw.NavigationPage(title=tr("dev_note_title"), child=note_view)
    note_row.connect("activated", lambda _row: nav.push(note_page))

    Adw.Dialog(title=app_name, content_width=420, child=nav).present(parent)


APP_ID = "org.ruscalinux.RuscaLore"
APP_VERSION = "2.00.0"
VERSION = APP_VERSION

CSS = """
.lore-card {
    background-color: var(--card-bg-color);
    color: var(--card-fg-color);
    border-radius: 16px;
    padding: 24px;
}

.lore-number {
    color: var(--accent-color);
    font-size: 32px;
    font-weight: 800;
}

.brand-icon {
    color: var(--accent-color);
}

.primary-action {
    background-color: var(--accent-bg-color);
    color: var(--accent-fg-color);
    font-weight: bold;
    border-radius: 12px;
    padding: 12px 24px;
}

.status-area {
    padding: 10px 16px;
    opacity: 0.75;
}
"""


class RuscaLoreWindow(Adw.ApplicationWindow):

    def __init__(self, application):
        super().__init__(application=application)

        self.set_title("RuscaLore")
        self.set_default_size(1100, 760)
        self.set_size_request(420, 480)

        self.style_manager = Adw.StyleManager.get_default()
        self.style_manager.connect(
            "notify::dark", self.update_theme
        )

        self.update_theme()

        toolbar = Adw.ToolbarView()
        self.set_content(toolbar)

        header = Adw.HeaderBar()

        menu = Gio.Menu()
        menu.append(_("theme_light"), "app.light")
        menu.append(_("theme_dark"), "app.dark")
        menu.append(_("theme_system"), "app.system")
        menu.append(_("menu_about"), "app.about")
        menu.append(_("sc_quit"), "app.quit")

        menu_button = Gtk.MenuButton(
            icon_name="open-menu-symbolic",
            menu_model=menu,
        )

        header.pack_start(menu_button)
        toolbar.add_top_bar(header)

        self.stack = Adw.ViewStack()

        self.stack.add_titled_with_icon(
            self.build_prompt(),
            "prompt",
            _("tab_prompt"),
            "mail-message-new-symbolic",
        )

        self.stack.add_titled_with_icon(
            self.build_knowledge(),
            "knowledge",
            _("tab_knowledge"),
            "folder-documents-symbolic",
        )

        self.stack.add_titled_with_icon(
            self.build_training(),
            "training",
            _("tab_training"),
            "applications-science-symbolic",
        )

        self.stack.connect("notify::visible-child", lambda stack, _: (
            stack.get_visible_child().reload_projects()
            if hasattr(stack.get_visible_child(), "reload_projects") else None
        ))
        switcher = Adw.ViewSwitcher()
        switcher.set_stack(self.stack)
        switcher.set_policy(
            Adw.ViewSwitcherPolicy.WIDE
        )

        header.set_title_widget(switcher)

        toolbar.set_content(self.stack)

        status = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=8,
        )
        status.add_css_class("status-area")

        status.append(
            Gtk.Image.new_from_icon_name(
                "computer-symbolic"
            )
        )

        status.append(
            Gtk.Label(label=_("local_environment"))
        )

        version = Gtk.Label(label=VERSION)
        version.set_hexpand(True)
        version.set_halign(Gtk.Align.END)

        status.append(version)
        toolbar.add_bottom_bar(status)

    def update_theme(self, *args):
        dark = self.style_manager.get_dark()

        self.remove_css_class(
            "rusca-light" if dark else "rusca-dark"
        )

        self.add_css_class(
            "rusca-dark" if dark else "rusca-light"
        )

    def centered_page(self):
        page = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=16,
        )
        page.set_valign(Gtk.Align.CENTER)
        page.set_halign(Gtk.Align.CENTER)
        page.set_margin_top(24)
        page.set_margin_bottom(24)
        page.set_margin_start(24)
        page.set_margin_end(24)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(
            Gtk.PolicyType.NEVER,
            Gtk.PolicyType.AUTOMATIC,
        )
        scroll.set_child(page)

        return scroll, page

    def button(self, label, callback, primary=False):
        button = Gtk.Button(label=label)
        button.add_css_class(
            "primary-action"
            if primary else "secondary-action"
        )
        button.set_size_request(240, -1)
        button.set_halign(Gtk.Align.CENTER)
        button.connect("clicked", callback)
        return button

    def show_message(self, heading, body):
        dialog = Adw.AlertDialog(
            heading=heading,
            body=body,
        )
        dialog.add_response("ok", "OK")
        dialog.set_default_response("ok")
        dialog.present(self)

    def build_prompt(self):
        from prompt_view import PromptView
        return PromptView()

    def build_knowledge(self):
        from knowledge_view import KnowledgeView
        return KnowledgeView()

    def build_training(self):
        from training_view import TrainingView
        return TrainingView()



class RuscaLore(Adw.Application):

    def __init__(self):
        super().__init__(application_id=APP_ID)

        actions = {
            "light": lambda *_: self.set_theme(
                Adw.ColorScheme.FORCE_LIGHT
            ),
            "dark": lambda *_: self.set_theme(
                Adw.ColorScheme.FORCE_DARK
            ),
            "system": lambda *_: self.set_theme(
                Adw.ColorScheme.DEFAULT
            ),
            "about": self.show_about,
            "quit": lambda *_: self.quit(),
        }

        for name, callback in actions.items():
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", callback)
            self.add_action(action)

        self.set_accels_for_action(
            "app.quit", ["<Control>q"]
        )

    def set_theme(self, scheme):
        Adw.StyleManager.get_default().set_color_scheme(
            scheme
        )

    def do_activate(self):
        window = self.get_active_window()

        if window is None:
            from pathlib import Path

            official = Gtk.CssProvider()
            official.load_from_path(
                str(Path(__file__).resolve().with_name("style.css"))
            )

            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(),
                official,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

            provider = Gtk.CssProvider()
            provider.load_from_data(CSS.encode("utf-8"))

            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(),
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

            window = RuscaLoreWindow(self)

        window.present()

    def show_about(self, *args):
        description = ("Laboratorio per lo studio, la conoscenza e la formazione culturale dell’intelligenza artificiale locale."
                       if LANG == "it" else
                       "Laboratory for the study, knowledge and cultural formation of local artificial intelligence.")
        show_about_dialog(self.get_active_window(), _, APP_ID, "RuscaLore",
                          VERSION, description, True)


if __name__ == "__main__":
    raise SystemExit(RuscaLore().run())
