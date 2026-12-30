# SPDX-License-Identifier: GPL-3.0-or-later
"""Native controls shared by the publication dialog and paper gallery."""
from gi.repository import Adw, Gtk, GLib
from . import model, publication as pub


def gallery(win):
    it = win.lang == "it"
    title = "Carte di scrittura" if it else "Writing papers"
    dlg = Adw.Dialog(title=title, content_width=560, content_height=640)
    view = Adw.ToolbarView()
    view.add_top_bar(Adw.HeaderBar())
    dlg.set_child(view)
    area = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
    view.set_content(area)
    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                   margin_start=18, margin_end=18, margin_bottom=18)
    area.set_child(body)
    body.append(Gtk.Label(wrap=True, xalign=0, label=(
        "Carta e pannelli cambiano insieme. Il libro esportato resta invariato."
        if it else "Paper and panels change together. Exported books stay unchanged.")))
    for code in model.THEMES:
        button = Gtk.Button()
        button.add_css_class("card")
        button.update_property([Gtk.AccessibleProperty.LABEL], [model.theme_label(code)])
        row = Gtk.Box(spacing=8, homogeneous=True, orientation=(Gtk.Orientation.VERTICAL if win.get_width() < 480 else Gtk.Orientation.HORIZONTAL))
        for dark in (False, True):
            colors = model.theme_palette(code, dark)
            sample = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            sample.add_css_class("rw-sample-" + code + str(int(dark)))
            name = model.theme_label(code)
            if code == win.theme_family:
                name = "✓  " + name
            label = Gtk.Label(xalign=0, label=name)
            label.add_css_class("heading")
            sample.append(label)
            example = Gtk.Label(xalign=0, wrap=True, label="Il mare di sera" if it else "The evening sea")
            example.add_css_class("rw-paper-example")
            sample.append(example)
            row.append(sample)
        button.set_child(row)

        def select(_, choice=code):
            win.activate_action("win.theme_family", GLib.Variant("s", choice))
            dlg.close()
        button.connect("clicked", select)
        body.append(button)
    dlg.present(win)


class Edition:
    def __init__(self, win, outer):
        self.it = win.lang == "it"
        self.project = win.project
        self.saved = pub.settings(self.project)
        self.stack = Gtk.Stack(vexpand=True, vhomogeneous=False, hhomogeneous=False,
                               transition_type=Gtk.StackTransitionType.CROSSFADE)
        if 1 < win.get_width() < 540:
            selector = Gtk.DropDown.new_from_strings(
                ["Opera", "Copertina", "Sezioni", "Edizione"] if self.it else
                ["Book", "Cover", "Sections", "Edition"])
            selector.connect("notify::selected", lambda dd, *_:
                             self.stack.set_visible_child_name(
                                 ("identity","cover","parts","edition")[dd.get_selected()]))
            self.stack.connect("notify::visible-child-name", lambda stack,*_:
                               selector.set_selected(("identity","cover","parts","edition").index(
                                   stack.get_visible_child_name())) if stack.get_visible_child_name() else None)
            outer.append(selector)
        else:
            outer.append(Gtk.StackSwitcher(stack=self.stack, halign=Gtk.Align.CENTER))
        outer.append(self.stack)
        self.warning = Gtk.Label(wrap=True, visible=False, xalign=0)
        self.warning.add_css_class("error")
        outer.append(self.warning)
        self.destinations = {}
        self.extra = {}

    def tr(self, it, en):
        return it if self.it else en

    def page(self, name, title):
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True,
                                    min_content_height=290)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                      margin_start=6, margin_end=6, margin_top=10, margin_bottom=12)
        scroll.set_child(col)
        self.stack.add_titled(scroll, name, title)
        return col

    def flags(self, name, row):
        flags = {}
        for fmt in ("pdf", "epub"):
            if name == "cover" and fmt == "epub":
                continue
            b = Gtk.CheckButton(label=fmt.upper(), active=pub.included(self.project, name, fmt))
            flags[fmt] = b
            row.add_suffix(b)
        self.destinations[name] = flags

    def build(self, win):
        tr = self.tr
        parts = self.page("parts", tr("Sezioni", "Sections"))
        standard = Adw.PreferencesGroup(title=tr("Pagine dell’edizione", "Edition pages"),
            description=tr("Per la stampa dei soli interni togli la spunta alla copertina PDF. L’EPUB mantiene la copertina.",
                           "Clear PDF cover for print interiors. EPUB keeps its cover."))
        parts.append(standard)
        for key, label in (("cover", "sec_cover"), ("front", "sec_front"), ("colophon", "sec_colophon")):
            row = Adw.ActionRow(title=GLib.markup_escape_text(win.t(label)))
            self.flags(key, row)
            standard.add(row)
        for side, title in (("before", tr("Prima dei capitoli", "Before chapters")),
                            ("after", tr("Dopo i capitoli", "After chapters"))):
            group = Adw.PreferencesGroup(title=title, description=tr(
                "Le sezioni con testo entrano nell’indice dei formati selezionati.",
                "Sections with text appear in the contents of the selected formats."))
            parts.append(group)
            for key, it, en, position in pub.SECTIONS:
                if position != side:
                    continue
                stored = self.saved.get(key)
                stored = stored if isinstance(stored, dict) else {}
                row = Adw.ExpanderRow(title=tr(it, en))
                group.add(row)
                flags = Adw.ActionRow(title=tr("Includi in", "Include in"))
                self.flags(key, flags)
                row.add_row(flags)
                entry = Adw.EntryRow(title=tr("Titolo facoltativo", "Optional heading"))
                entry.set_text(str(stored.get("title") or ""))
                row.add_row(entry)
                box = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=12,
                                   left_margin=12, right_margin=12, bottom_margin=12)
                box.get_buffer().set_text(str(stored.get("text") or ""))
                scroll = Gtk.ScrolledWindow(min_content_height=155,
                                            hscrollbar_policy=Gtk.PolicyType.NEVER)
                scroll.set_child(box)
                row.add_row(scroll)
                self.extra[key] = (entry, box.get_buffer())

        out = self.page("edition", tr("Edizione", "Edition"))
        g = Adw.PreferencesGroup(title=tr("Composizione del PDF", "PDF typography"),
            description=tr("Il profilo modifica carattere e corpo dei due PDF. Formato e margini si scelgono in Impostazione pagina.",
                           "Sets typeface and size in both PDFs. Choose size and margins in Page Setup."))
        out.append(g)
        self.styles = list(pub.STYLES)
        labels = [v[0 if self.it else 1] + (f"  ·  {v[2]} {v[3]} pt" if v[2] else "")
                  for v in pub.STYLES.values()]
        self.profile = Adw.ComboRow(title=tr("Stile", "Style"), model=Gtk.StringList.new(labels))
        code = self.saved.get("style")
        self.profile.set_selected(self.styles.index(code) if code in self.styles else 0)
        g.add(self.profile)
        self.pdf_size = Adw.SpinRow.new_with_range(8, 48, 1)
        self.pdf_size.set_title(tr("Corpo PDF (pt)", "PDF size (pt)"))
        self.pdf_size.set_value(pub.custom_size(self.project))
        g.add(self.pdf_size)

        def sync_size(*_):
            self.pdf_size.set_visible(self.profile.get_selected() == self.styles.index("custom"))

        self.profile.connect("notify::selected", sync_size)
        sync_size()
        g = Adw.PreferencesGroup(title=tr("Dati dell’opera", "Book details"),
            description=tr("Lingua del libro, indipendente dalla lingua dell’interfaccia. Inserisci un codice come it, en o pt-BR.",
                           "Book language is independent of the interface. Use a code such as it, en or pt-BR."))
        out.append(g)
        self.entries = {}
        for k, label in (("language", tr("Lingua", "Language")), ("isbn_epub", "ISBN · EPUB"),
                         ("keywords", tr("Parole chiave separate da virgole", "Comma-separated keywords")),
                         ("description", tr("Descrizione dell’ebook", "Ebook description"))):
            entry = Adw.EntryRow(title=label)
            entry.set_text(pub.book_language(self.project) if k == "language"
                           else str(self.saved.get(k) or ""))
            g.add(entry)
            self.entries[k] = entry

    def read(self):
        values = {k: entry.get_text().strip() for k, entry in self.entries.items()}
        values["language"] = pub.language(values["language"])
        if not values["language"]:
            self.stack.set_visible_child_name("edition")
            self.warning.set_text(self.tr("Controlla il codice della lingua, ad esempio it o en-GB.",
                                          "Check language code, e.g. it or en-GB."))
            self.warning.set_visible(True)
            self.entries["language"].grab_focus()
            return None
        values["style"] = self.styles[self.profile.get_selected()]
        values["pdf_size"] = int(self.pdf_size.get_value())
        for key, flags in self.destinations.items():
            rec = {fmt: b.get_active() for fmt, b in flags.items()}
            if key in self.extra:
                entry, buf = self.extra[key]
                rec.update(title=entry.get_text().strip(), text=buf.get_text(*buf.get_bounds(), False))
            values[key] = rec
        return {**self.saved, **values}
