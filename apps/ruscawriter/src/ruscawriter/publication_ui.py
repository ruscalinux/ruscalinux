# SPDX-License-Identifier: GPL-3.0-or-later
"""Native controls shared by the publication dialog and paper gallery."""
from gi.repository import Adw, Gtk, GLib
from . import model, publication as pub
from .i18n import guide_texts


def gallery(win):
    title = win.t("st_papers")
    dlg = Adw.Dialog(title=title, content_width=560, content_height=640)
    view = Adw.ToolbarView()
    view.add_top_bar(Adw.HeaderBar())
    dlg.set_child(view)
    area = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
    view.set_content(area)
    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                   margin_start=18, margin_end=18, margin_bottom=18)
    area.set_child(body)
    body.append(Gtk.Label(wrap=True, xalign=0, label=win.t("st_papers_hint")))
    for code in model.THEMES:
        button = Gtk.Button()
        button.add_css_class("card")
        button.update_property([Gtk.AccessibleProperty.LABEL], [win.theme_name(code)])
        row = Gtk.Box(spacing=8, homogeneous=True, orientation=(Gtk.Orientation.VERTICAL if win.get_width() < 480 else Gtk.Orientation.HORIZONTAL))
        for dark in (False, True):
            sample = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            sample.add_css_class("rw-sample-" + code + str(int(dark)))
            name = win.theme_name(code)
            if code == win.theme_family:
                name = "✓  " + name
            label = Gtk.Label(xalign=0, label=name)
            label.add_css_class("heading")
            sample.append(label)
            example = Gtk.Label(xalign=0, wrap=True, label=guide_texts(win.lang)["paper_sample"])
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
        self.t = win.t
        self.project = win.project
        self.saved = pub.settings(self.project)
        self.stack = Gtk.Stack(vexpand=True, vhomogeneous=False, hhomogeneous=False,
                               transition_type=Gtk.StackTransitionType.CROSSFADE)
        if 1 < win.get_width() < 540:
            selector = Gtk.DropDown.new_from_strings(
                [win.t(k) for k in ("st_tab_work", "cover_label", "st_tab_sections", "st_tab_edition")])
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

    def page(self, name, title):
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True,
                                    min_content_height=290)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                      margin_start=6, margin_end=pub.SCROLLBAR_GAP, margin_top=10, margin_bottom=12)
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
        parts = self.page("parts", win.t("st_tab_sections"))
        standard = Adw.PreferencesGroup(title=win.t("st_pages_title"),
            description=win.t("st_pages_hint"))
        parts.append(standard)
        for key, label in (("cover", "sec_cover"), ("front", "sec_front"), ("colophon", "sec_colophon")):
            row = Adw.ActionRow(title=GLib.markup_escape_text(win.t(label)))
            self.flags(key, row)
            standard.add(row)
        for side, title in (("before", win.t("st_before_chapters")),
                            ("after", win.t("st_after_chapters"))):
            group = Adw.PreferencesGroup(title=title, description=win.t("st_sections_hint"))
            parts.append(group)
            for key, _it, _en, position in pub.SECTIONS:
                if position != side:
                    continue
                stored = self.saved.get(key)
                stored = stored if isinstance(stored, dict) else {}
                row = Adw.ExpanderRow(title=win.t("st_sec_" + key))
                group.add(row)
                flags = Adw.ActionRow(title=win.t("st_include_in"))
                self.flags(key, flags)
                row.add_row(flags)
                entry = Adw.EntryRow(title=win.t("st_opt_heading"))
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

        out = self.page("edition", win.t("st_tab_edition"))
        g = Adw.PreferencesGroup(title=win.t("st_pdf_type"),
            description=win.t("st_pdf_type_hint"))
        out.append(g)
        self.styles = list(pub.STYLES)
        labels = [win.t("st_essay" if k == "essay" else "st_sty_" + k)
                  + (f"  ·  {v[2]} {v[3]} pt" if v[2] else "")
                  for k, v in pub.STYLES.items()]
        self.profile = Adw.ComboRow(title=win.t("src_style"), model=Gtk.StringList.new(labels))
        code = self.saved.get("style")
        self.profile.set_selected(self.styles.index(code) if code in self.styles else 0)
        g.add(self.profile)
        self.pdf_size = Adw.SpinRow.new_with_range(8, 48, 1)
        self.pdf_size.set_title(win.t("st_pdf_size"))
        self.pdf_size.set_value(pub.custom_size(self.project))
        g.add(self.pdf_size)

        def sync_size(*_):
            self.pdf_size.set_visible(self.profile.get_selected() == self.styles.index("custom"))

        self.profile.connect("notify::selected", sync_size)
        sync_size()
        g = Adw.PreferencesGroup(title=win.t("st_work_data"),
            description=win.t("st_book_lang_hint"))
        out.append(g)
        self.entries = {}
        for k, label in (("language", win.t("lang_label").rstrip(": ：")), ("isbn_epub", "ISBN · EPUB"),
                         ("keywords", win.t("st_keywords")),
                         ("description", win.t("st_ebook_desc"))):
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
            self.warning.set_text(self.t("st_lang_check"))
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
