# SPDX-License-Identifier: GPL-3.0-or-later
"""RuscaLore renderer, adapted from RuscaLLama 2.00.0.
Copyright (C) 2026 Nunzio Curcuruto.
"""

import re
from gi.repository import Gtk, Pango, GLib
import rusca_markdown as md


class MarkdownView(Gtk.Box):

    def __init__(self):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
        )

        for side in ("top", "bottom", "start", "end"):
            getattr(self, f"set_margin_{side}")(20)

        self.set_valign(Gtk.Align.START)
        self.add_css_class("rusca-content")
        self.raw_text = ""

    def label(self, text, markup=True):
        label = Gtk.Label(
            xalign=0,
            wrap=True,
            wrap_mode=Pango.WrapMode.WORD_CHAR,
            selectable=True,
        )

        label.connect("activate-link", lambda *_: True)

        if markup:
            try:
                Pango.parse_markup(
                    re.sub(r"</?a\b[^>]*>", "", text),
                    -1, "\0",
                )
                label.set_markup(text)
                return label
            except GLib.Error:
                text = md.plain_text(text)

        label.set_text(text)
        return label

    def set_text(self, text, markdown=False):
        self.raw_text = text

        while self.get_first_child():
            self.remove(self.get_first_child())

        if not text:
            return

        if not markdown:
            self.append(self.label(text, False))
            return

        try:
            widgets = [
                self.block_widget(block)
                for block in md.parse_blocks(text)
            ]
        except Exception:
            widgets = [self.label(text, False)]

        for widget in widgets:
            self.append(widget)

    def block_widget(self, block):
        kind = block[0]

        if kind == "table":
            return self.table(*block[1:])

        if kind == "code":
            return self.code(block[1], block[2])

        if kind == "hr":
            return Gtk.Separator(
                margin_top=6,
                margin_bottom=6,
            )

        if kind == "math":
            label = self.label(
                f'<span size="large">{block[1]}</span>'
            )
            label.set_xalign(0.5)
            return label

        return self.label(block[1])

    def table(self, aligns, header, rows):
        grid = Gtk.Grid(hexpand=True)
        alignment = {
            "left": 0.0,
            "center": 0.5,
            "right": 1.0,
        }

        for r, cells in enumerate([header] + rows):
            for c, cell in enumerate(cells):
                label = self.label(
                    f"<b>{cell}</b>" if r == 0 else cell
                )

                label.set_xalign(
                    alignment.get(aligns[c], 0.0)
                )
                label.set_valign(Gtk.Align.START)
                label.set_hexpand(True)
                label.set_max_width_chars(
                    min(max(len(md.plain_text(cell)), 4), 50)
                )

                for side in ("top", "bottom", "start", "end"):
                    getattr(label, f"set_margin_{side}")(8)

                grid.attach(label, c, 2 * r, 1, 1)

            if r < len(rows):
                grid.attach(
                    Gtk.Separator(),
                    0, 2 * r + 1, len(header), 1,
                )

        card = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL
        )
        card.add_css_class("card")
        card.append(grid)
        return card

    def code(self, lang, code):
        import gi

        gi.require_version("GtkSource", "5")
        from gi.repository import GtkSource, Adw

        buffer = GtkSource.Buffer()
        manager = GtkSource.LanguageManager.get_default()

        aliases = {
            "py": "python",
            "md": "markdown",
            "bash": "sh",
        }

        language = manager.get_language(
            aliases.get(lang, lang)
        ) if lang else None

        if language:
            buffer.set_language(language)

        dark = Adw.StyleManager.get_default().get_dark()

        scheme = (
            GtkSource.StyleSchemeManager.get_default()
            .get_scheme("Adwaita-dark" if dark else "Adwaita")
        )

        if scheme:
            buffer.set_style_scheme(scheme)

        buffer.set_text(code)

        view = GtkSource.View(
            buffer=buffer,
            editable=False,
            monospace=True,
            show_line_numbers=True,
            cursor_visible=False,
            top_margin=8,
            bottom_margin=8,
        )

        scroll = Gtk.ScrolledWindow(
            child=view,
            propagate_natural_height=True,
            vscrollbar_policy=Gtk.PolicyType.NEVER,
        )

        head = Gtk.Box(spacing=8)

        title = Gtk.Label(
            label=lang or "Codice",
            xalign=0,
            hexpand=True,
        )
        title.add_css_class("dim-label")
        title.set_margin_start(12)

        copy = Gtk.Button(
            icon_name="edit-copy-symbolic",
            tooltip_text="Copia codice",
        )
        copy.add_css_class("flat")
        copy.connect(
            "clicked",
            lambda *_: self.get_clipboard().set(code),
        )

        head.append(title)
        head.append(copy)

        card = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL
        )
        card.add_css_class("card")
        card.append(head)
        card.append(scroll)

        return card
