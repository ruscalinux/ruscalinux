#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# RuscaWriter — three-column writing editor for non-fiction
# Copyright (C) 2026  Nunzio Curcuruto
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""
EN: Sources in the window: the "Sources" page in the right column (books
    and essays), the dialog to add or change a source, the citation style
    and the bibliography switch, and the "Cite" command (Format menu,
    Ctrl+Shift+C) that writes «[@key, p. 12]» at the cursor. Formatting the
    notes and the bibliography is in model.py (resolve_citations).
IT: Le fonti nella finestra: la pagina «Fonti» nella colonna di destra
    (libri e saggi), il dialogo per aggiungere o cambiare una fonte, lo
    stile delle citazioni e l'interruttore della bibliografia, e il comando
    «Cita» (menu Formato, Ctrl+Maiusc+C) che scrive «[@chiave, p. 12]» al
    cursore. Note e bibliografia le compone model.py (resolve_citations).
"""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from .model import (CITATION_STYLES, SOURCE_FIELDS, format_source,  # noqa: E402
                    normalize_source)

# i campi del dialogo, nell'ordine in cui si compilano (la chiave in fondo)
EDIT_FIELDS = ("authors", "title", "container", "editors", "publisher",
               "place", "year", "volume", "pages", "url", "key")


class SourcesMixin:
    """Metodi della finestra per fonti e citazioni."""

    # ---- pagina «Fonti» -----------------------------------------------------
    def _build_sources_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18,
                       margin_start=12, margin_end=12, margin_top=12,
                       margin_bottom=12)
        group = Adw.PreferencesGroup(title=self.t("src_title"))
        add = Gtk.Button(icon_name="list-add-symbolic", valign=Gtk.Align.CENTER)
        add.add_css_class("flat")
        add.set_tooltip_text(self.t("src_add"))
        add.update_property([Gtk.AccessibleProperty.LABEL], [self.t("src_add")])
        add.connect("clicked", lambda _b: self._edit_source_dialog(None))
        group.set_header_suffix(add)
        self.sources_add_button = add
        self.sources_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.sources_list.add_css_class("boxed-list")
        empty = Gtk.Label(label=self.t("src_empty"), wrap=True, margin_top=12,
                          margin_bottom=12, margin_start=12, margin_end=12)
        empty.add_css_class("dim-label")
        self.sources_list.set_placeholder(empty)
        group.add(self.sources_list)
        page.append(group)

        gc = Adw.PreferencesGroup(title=self.t("src_citations"))
        self.cite_style = Adw.ComboRow(title=self.t("src_style"))
        self.cite_style.set_model(Gtk.StringList.new(
            [self.t("src_style_" + s.replace("-", "_")) for s in CITATION_STYLES]))
        self.cite_style.connect("notify::selected", self._on_cite_style)
        gc.add(self.cite_style)
        self.cite_bib = Adw.SwitchRow(title=self.t("src_bibliography"))
        self.cite_bib.connect("notify::active", self._on_cite_bib)
        gc.add(self.cite_bib)
        page.append(gc)
        hint = Gtk.Label(label=self.t("src_hint"), xalign=0, wrap=True)
        hint.add_css_class("dim-label")
        hint.add_css_class("caption")
        page.append(hint)

        sw = Gtk.ScrolledWindow(vexpand=True)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_child(page)
        self._sources_loading = False
        return sw

    def _source_label(self, src):
        """Una riga leggibile per l'elenco: «Bohren 1987 — Clouds in a Glass…»."""
        lang = "it" if self.lang == "it" else "en"
        who = format_source(src, "ay", lang)
        title = src["title"] or ""
        return f"{who} — {title}" if title else who

    def _refresh_sources(self):
        if not hasattr(self, "sources_list"):
            return
        self._sources_loading = True
        try:
            child = self.sources_list.get_first_child()
            while child is not None:
                nxt = child.get_next_sibling()
                if isinstance(child, Gtk.ListBoxRow):
                    self.sources_list.remove(child)
                child = nxt
            self._source_rows = {}
            for src in self.project.sources:
                n = self.project.citation_count(src["key"])
                row = Adw.ActionRow(title=self._escape(self._source_label(src)),
                                    subtitle=self._escape(
                                        f"[@{src['key']}] · " + self.t("src_cited", n=n)))
                row.set_title_lines(2)
                edit = Gtk.Button(icon_name="document-edit-symbolic",
                                  valign=Gtk.Align.CENTER)
                edit.add_css_class("flat")
                edit.set_tooltip_text(self.t("src_edit"))
                edit.update_property([Gtk.AccessibleProperty.LABEL], [self.t("src_edit")])
                edit.connect("clicked", lambda _b, k=src["key"]: self._edit_source_dialog(k))
                row.add_suffix(edit)
                rm = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER)
                rm.add_css_class("flat")
                rm.set_tooltip_text(self.t("src_delete"))
                rm.update_property([Gtk.AccessibleProperty.LABEL], [self.t("src_delete")])
                rm.connect("clicked", lambda _b, k=src["key"]: self._delete_source(k))
                row.add_suffix(rm)
                self.sources_list.append(row)
                self._source_rows[src["key"]] = row
            c = self.project.citations
            self.cite_style.set_selected(CITATION_STYLES.index(c["style"]))
            self.cite_bib.set_active(c["bibliography"])
        finally:
            self._sources_loading = False

    @staticmethod
    def _escape(text):
        from gi.repository import GLib
        return GLib.markup_escape_text(text or "")

    def _on_cite_style(self, row, _p):
        if self._sources_loading:
            return
        style = CITATION_STYLES[row.get_selected()]
        if self.project.citations["style"] != style:
            self.project.set_citation_option("style", style)
            self._mark_dirty()
            self._sources_changed()

    def _on_cite_bib(self, row, _p):
        if self._sources_loading:
            return
        if self.project.citations["bibliography"] != row.get_active():
            self.project.set_citation_option("bibliography", row.get_active())
            self._mark_dirty()
            self._sources_changed()

    def _sources_changed(self):
        """Dopo un cambio di fonti o di stile: elenco e anteprima."""
        self._refresh_sources()
        if getattr(self, "_preview_mode", False):
            self._render_preview()

    # ---- aggiungere, cambiare, eliminare -----------------------------------
    def _edit_source_dialog(self, key, on_saved=None):
        """Il dialogo di una fonte: key None = fonte nuova."""
        old = next((s for s in self.project.sources if s["key"] == key), None)
        src = dict(old) if old else normalize_source({})
        grid = Gtk.Grid(column_spacing=12, row_spacing=6)
        entries = {}
        for i, field in enumerate(EDIT_FIELDS):
            lbl = Gtk.Label(label=self.t(f"src_f_{field}"), xalign=1)
            lbl.add_css_class("dim-label")
            e = Gtk.Entry(text=src.get(field, ""), hexpand=True,
                          width_chars=32, activates_default=True)
            hint = self._t_or(f"src_h_{field}", "")
            if hint:
                e.set_placeholder_text(hint)
            e.update_property([Gtk.AccessibleProperty.LABEL], [self.t(f"src_f_{field}")])
            grid.attach(lbl, 0, i, 1, 1)
            grid.attach(e, 1, i, 1, 1)
            entries[field] = e

        def done(rid):
            if rid != "ok":
                return
            new = {f: entries[f].get_text().strip() for f in SOURCE_FIELDS}
            if not new["authors"] and not new["title"]:
                self._error(self.t("src_need_title"))
                return
            if old is None and not new["key"]:
                new["key"] = ""
            saved = self.project.save_source(new, old_key=key)
            if key and saved["key"] != key:
                self._commit_current()
                n = self.project.rename_citation_key(key, saved["key"])
                if n and self.current is not None:
                    self._loading = True
                    self.text_buffer.set_text(self.current.text)
                    self._loading = False
                    self._highlight_markdown()
            self._mark_dirty()
            self._sources_changed()
            if on_saved is not None:
                on_saved(saved)

        self._source_dialog = self._alert(
            self.t("src_edit" if old else "src_add"), None,
            (("cancel", self.t("cancel")), ("ok", self.t("ok"))),
            "ok", "cancel", done, extra=grid)
        self._source_dialog_entries = entries
        entries["authors"].grab_focus()

    def _delete_source(self, key):
        n = self.project.citation_count(key)
        before = self.project.sources

        def do_delete():
            self.project.delete_source(key)
            self._mark_dirty()
            self._sources_changed()
            toast = Adw.Toast(title=self.t("src_deleted"),
                              button_label=self.t("outline_undo"))
            toast.connect("button-clicked", lambda _t: (
                self.project.set_sources(before), self._mark_dirty(),
                self._sources_changed()))
            self.toasts.add_toast(toast)
            self._last_source_toast = toast

        if n == 0:
            do_delete()
            return
        self._confirm(self.t("src_delete"), self.t("src_delete_cited", n=n, k=key),
                      [self.t("cancel"), self.t("src_delete")], 0, 0,
                      lambda idx: idx == 1 and do_delete())

    # ---- «Cita» -------------------------------------------------------------
    def on_cite(self, *_):
        if not self._can_format():
            return
        sources = self.project.sources
        if not sources:
            # prima una fonte, poi la citazione
            self._edit_source_dialog(None, on_saved=lambda s: self._insert_citation(s["key"], ""))
            return
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        dd = Gtk.DropDown.new_from_strings([self._source_label(s) for s in sources])
        last = getattr(self, "_last_cited", None)
        keys = [s["key"] for s in sources]
        if last in keys:
            dd.set_selected(keys.index(last))
        dd.update_property([Gtk.AccessibleProperty.LABEL], [self.t("src_title")])
        box.append(dd)
        pages = Gtk.Entry(placeholder_text=self.t("src_cite_pages"), activates_default=True)
        pages.update_property([Gtk.AccessibleProperty.LABEL], [self.t("src_cite_pages")])
        box.append(pages)
        new = Gtk.Button(label=self.t("src_add"), halign=Gtk.Align.START)
        new.add_css_class("flat")
        box.append(new)

        def done(rid):
            if rid == "ok":
                self._insert_citation(keys[dd.get_selected()], pages.get_text())

        dialog = self._alert(self.t("fmt_cite"), self.t("src_cite_body"),
                             (("cancel", self.t("cancel")), ("ok", self.t("src_cite_ok"))),
                             "ok", "cancel", done, extra=box)

        def add_new(_b):
            dialog.force_close()
            self._edit_source_dialog(
                None, on_saved=lambda s: self._insert_citation(s["key"], ""))
        new.connect("clicked", add_new)
        self._cite_dialog = dialog
        self._cite_widgets = (dd, pages)
        pages.grab_focus()

    def _insert_citation(self, key, pages):
        """Scrive «[@chiave, pagine]» al cursore, un solo passo di
        annullamento. Dopo una lettera o un numero mette uno spazio."""
        pages = " ".join((pages or "").split())
        cite = f"[@{key}" + (f", {pages}" if pages else "") + "]"
        self._last_cited = key

        def ins(text, a, b):
            sep = " " if b > 0 and text[b - 1].isalnum() else ""
            new = text[:b] + sep + cite + text[b:]
            end = b + len(sep) + len(cite)
            return new, end, end
        self._format_with(ins)
        self._refresh_sources()
