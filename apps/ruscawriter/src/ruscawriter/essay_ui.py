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
EN: The short essay in the window: the "New project" dialog with kind and
    scheme, the essay sheet in the right column (next to the notes), the
    strip with thesis, purpose and guide questions above the text, and the
    word counts against the targets. The window class inherits this mixin;
    the essay itself (parts, sheet, exports) lives in model.py.
IT: Il saggio breve nella finestra: il dialogo «Nuovo progetto» con tipo e
    schema, la scheda del saggio nella colonna di destra (accanto alle
    note), la striscia con tesi, scopo e domande guida sopra il testo, e i
    conteggi delle parole rispetto agli obiettivi. La classe della finestra
    eredita questo mixin; il saggio vero (parti, scheda, export) sta in
    model.py.
"""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Pango  # noqa: E402

from .i18n import load_essay_parts  # noqa: E402
from .model import (ESSAY_SCHEMES, ESSAY_SCHEME_ORDER, ESSAY_DEFAULT_SCHEME,  # noqa: E402
                    ESSAY_READERS, ESSAY_REGISTERS, MAX_TARGET_WORDS,
                    KIND_BOOK, KIND_ESSAY, count_words)

ESSAY_KINDS = (KIND_BOOK, KIND_ESSAY)


def remaining_targets(chapters, goal):
    """Allocate only unassigned parts, including the integer remainder."""
    parts=[c for c in chapters if not c.is_cover]
    free=[c for c in parts if not c.target_words]
    remaining=goal-sum(c.target_words for c in parts)
    if not free or remaining < len(free):
        return []
    size,extra=divmod(remaining,len(free))
    return [(c,size+int(i<extra)) for i,c in enumerate(free)]


class EssayMixin:
    """Metodi della finestra per il saggio. Si aspetta dalla finestra:
    self.project, self.current, self.t(), self.settings, _mark_dirty(),
    _alert(), _guard_discard() e i widget costruiti in _build_ui()."""

    # ---- dialogo «Nuovo progetto» ------------------------------------------
    def _essay_parts(self):
        """Nomi, scopi e domande delle parti degli schemi, nella lingua
        dell'interfaccia (i18n.load_essay_parts), letti una volta."""
        cache = self.__dict__.setdefault("_essay_parts_cache", {})
        if self.lang not in cache:
            cache[self.lang] = load_essay_parts(self.lang)
        return cache[self.lang]

    def _part_label(self, key):
        """(nome, scopo) di una parte di schema, nella lingua dell'interfaccia."""
        e = self._essay_parts().get(key, {})
        return (e.get("name") or key, e.get("purpose") or "")

    def _new_project_dialog(self):
        """Titolo, tipo (libro o saggio breve) e, per il saggio, lo schema.
        Le parti di ogni schema si vedono sotto, prima di scegliere."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        entry = Gtk.Entry(text=self.t("default_project"), activates_default=True)
        box.append(entry)

        def dropdown(labels, active):
            dd = Gtk.DropDown.new_from_strings(labels)
            dd.set_selected(active)
            return dd

        def row(label_key, widget):
            r = Gtk.Box(spacing=12)
            lbl = Gtk.Label(label=self.t(label_key), xalign=0, hexpand=True)
            r.append(lbl)
            widget.set_valign(Gtk.Align.CENTER)
            r.append(widget)
            widget.update_property([Gtk.AccessibleProperty.LABEL], [self.t(label_key)])
            return r

        last_kind = self.settings.get("new_kind", KIND_BOOK)
        kind_dd = dropdown([self.t(f"kind_{k}") for k in ESSAY_KINDS],
                           ESSAY_KINDS.index(last_kind) if last_kind in ESSAY_KINDS else 0)
        box.append(row("dlg_new_kind", kind_dd))
        last_scheme = self.settings.get("new_scheme", ESSAY_DEFAULT_SCHEME)
        scheme_dd = dropdown([self.t(f"scheme_{s}") for s in ESSAY_SCHEME_ORDER],
                             ESSAY_SCHEME_ORDER.index(last_scheme)
                             if last_scheme in ESSAY_SCHEME_ORDER else 0)
        scheme_row = row("dlg_new_scheme", scheme_dd)
        box.append(scheme_row)
        parts_label = Gtk.Label(xalign=0, wrap=True, max_width_chars=40)
        parts_label.add_css_class("dim-label")
        box.append(parts_label)

        def sync(*_a):
            essay = ESSAY_KINDS[kind_dd.get_selected()] == KIND_ESSAY
            scheme_row.set_visible(essay)
            parts_label.set_visible(essay)
            scheme = ESSAY_SCHEME_ORDER[scheme_dd.get_selected()]
            parts_label.set_text(" · ".join(self._part_label(k)[0]
                                            for k in ESSAY_SCHEMES[scheme]))
        kind_dd.connect("notify::selected", sync)
        scheme_dd.connect("notify::selected", sync)
        sync()

        def done(rid):
            if rid != "ok":
                return
            kind = ESSAY_KINDS[kind_dd.get_selected()]
            scheme = ESSAY_SCHEME_ORDER[scheme_dd.get_selected()]
            self.settings["new_kind"] = kind
            self.settings["new_scheme"] = scheme
            self._do_new(entry.get_text(), kind, scheme)

        self._new_dialog = self._alert(
            self.t("dlg_new_title"), self.t("dlg_new_prompt"),
            (("cancel", self.t("cancel")), ("ok", self.t("ok"))),
            "ok", "cancel", done, extra=box)
        self._new_dialog_widgets = (entry, kind_dd, scheme_dd)
        entry.grab_focus()
        entry.select_region(0, -1)

    # ---- colonna di destra: scheda del saggio ------------------------------
    def _build_essay_sheet(self):
        """La scheda: il saggio (titolo, autore, data, domanda, tesi,
        lettore, registro, lunghezza, titoli delle parti) e questa parte
        (scopo, parole obiettivo). Restituisce il widget da mettere nella
        colonna di destra."""
        self._sheet_loading = False
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18,
                       margin_start=12, margin_end=12, margin_top=12,
                       margin_bottom=12)

        def group(title_key):
            g = Adw.PreferencesGroup(title=self.t(title_key))
            page.append(g)
            return g

        def entry_row(g, key, field):
            r = Adw.EntryRow(title=self.t(key))
            r.connect("changed", lambda w: self._on_sheet_text(field, w.get_text()))
            g.add(r)
            return r

        def text_area(g, key, hint_key, field):
            lbl = Gtk.Label(label=self.t(key), xalign=0, margin_top=6)
            lbl.add_css_class("heading")
            view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=8,
                                bottom_margin=8, left_margin=8, right_margin=8,
                                accepts_tab=False)
            view.add_css_class("card")
            view.set_size_request(-1, 64)
            view.update_property([Gtk.AccessibleProperty.LABEL], [self.t(key)])
            view.set_tooltip_text(self.t(hint_key))
            buf = view.get_buffer()
            buf.connect("changed", lambda b: self._on_sheet_text(
                field, b.get_text(*b.get_bounds(), True)))
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            box.append(lbl)
            box.append(view)
            hint = Gtk.Label(label=self.t(hint_key), xalign=0, wrap=True)
            hint.add_css_class("dim-label")
            hint.add_css_class("caption")
            box.append(hint)
            g.add(box)
            return view

        def combo_row(g, key, prefix, values, field):
            r = Adw.ComboRow(title=self.t(key))
            r.set_model(Gtk.StringList.new([self.t(f"{prefix}_{v}") for v in values]))
            r.connect("notify::selected", lambda w, _p: self._on_sheet_value(
                field, values[w.get_selected()]))
            g.add(r)
            return r

        def spin_row(g, key, on_value):
            r = Adw.SpinRow.new_with_range(0, MAX_TARGET_WORDS, 100)
            r.set_title(self.t(key))
            r.connect("notify::value", lambda w, _p: on_value(int(w.get_value())))
            g.add(r)
            return r

        ge = group("sheet_essay")
        self.sheet_title = entry_row(ge, "essay_title", "title")
        self.sheet_author = entry_row(ge, "essay_author", "author")
        self.sheet_date = entry_row(ge, "essay_date", "date")
        gq = group("essay_question")
        gq.set_title("")
        self.sheet_question = text_area(gq, "essay_question", "essay_question_hint", "question")
        self.sheet_thesis = text_area(gq, "essay_thesis", "essay_thesis_hint", "thesis")
        gr = group("essay_reader")
        gr.set_title("")
        self.sheet_reader = combo_row(gr, "essay_reader", "reader", ESSAY_READERS, "reader")
        self.sheet_register = combo_row(gr, "essay_register", "register",
                                        ESSAY_REGISTERS, "register")
        self.sheet_target = spin_row(gr, "essay_target",
                                     lambda v: self._on_sheet_value("target_words", v))
        self.budget_row=Adw.ActionRow(title="Piano delle parti" if self.lang=="it" else "Part targets")
        self.allocate_button=Gtk.Button(label="Ripartisci" if self.lang=="it" else "Allocate",
                                        valign=Gtk.Align.CENTER)
        self.allocate_button.set_tooltip_text("Distribuisci le parole libere fra le parti senza obiettivo"
                                             if self.lang=="it" else "Split remaining words across untargeted parts")
        self.allocate_button.connect("clicked",self._allocate_targets)
        self.budget_row.add_suffix(self.allocate_button)
        gr.add(self.budget_row)
        self.sheet_titles = Adw.SwitchRow(title=self.t("essay_show_titles"))
        self.sheet_titles.connect("notify::active", lambda w, _p: self._on_sheet_value(
            "show_part_titles", w.get_active()))
        gr.add(self.sheet_titles)
        self.sheet_strip = Adw.SwitchRow(title=self.t("essay_show_strip"))
        self.sheet_strip.connect("notify::active", self._on_strip_switch)
        gr.add(self.sheet_strip)

        gp = group("sheet_this_part")
        self.sheet_part_group = gp
        self.sheet_purpose = Adw.EntryRow(title=self.t("part_purpose"))
        self.sheet_purpose.set_tooltip_text(self.t("part_purpose_hint"))
        self.sheet_purpose.connect("changed", self._on_part_purpose)
        gp.add(self.sheet_purpose)
        self.sheet_part_target = spin_row(gp, "part_target", self._on_part_target)

        sw = Gtk.ScrolledWindow(vexpand=True)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_child(page)
        return sw

    def _essay_sheet_load(self):
        """Riempie la scheda dal progetto (dopo Nuovo, Apri, cambio di parte)."""
        if not hasattr(self, "sheet_title"):
            return
        e = self.project.essay
        self._sheet_loading = True
        try:
            for w, field in ((self.sheet_title, "title"), (self.sheet_author, "author"),
                             (self.sheet_date, "date")):
                if w.get_text() != e[field]:
                    w.set_text(e[field])
            for view, field in ((self.sheet_question, "question"),
                                (self.sheet_thesis, "thesis")):
                buf = view.get_buffer()
                if buf.get_text(*buf.get_bounds(), True) != e[field]:
                    buf.set_text(e[field])
            self.sheet_reader.set_selected(ESSAY_READERS.index(e["reader"]))
            self.sheet_register.set_selected(ESSAY_REGISTERS.index(e["register"]))
            self.sheet_target.set_value(e["target_words"])
            self.sheet_titles.set_active(e["show_part_titles"])
            self.sheet_strip.set_active(self.settings.get("essay_strip", True))
            self._essay_part_load()
        finally:
            self._sheet_loading = False

    def _essay_part_load(self):
        part = self.current if (self.current is not None
                                and not self.current.is_cover) else None
        was = self._sheet_loading
        self._sheet_loading = True
        try:
            self.sheet_part_group.set_sensitive(part is not None)
            self.sheet_purpose.set_text(part.purpose if part else "")
            self.sheet_part_target.set_value(part.target_words if part else 0)
        finally:
            self._sheet_loading = was

    def _on_sheet_text(self, field, value):
        if self._sheet_loading or not self.project.is_essay():
            return
        if self.project.essay[field] == value:
            return
        self.project.set_essay_field(field, value)
        self._mark_dirty()
        if field in ("thesis","question"):
            self._update_essay_strip()
        elif field == "title":
            self._update_window_title()

    def _on_sheet_value(self, field, value):
        if self._sheet_loading or not self.project.is_essay():
            return
        if self.project.essay[field] == value:
            return
        self.project.set_essay_field(field, value)
        self._mark_dirty()
        if field == "target_words":
            self._update_wordcount()
        elif field == "show_part_titles" and getattr(self, "_preview_mode", False):
            self._render_preview()

    def _on_part_purpose(self, row):
        if self._sheet_loading or self.current is None or self.current.is_cover:
            return
        if self.current.purpose != row.get_text():
            self.current.purpose = row.get_text()
            self._mark_dirty()
            self._update_essay_strip()

    def _on_part_target(self, value):
        if self._sheet_loading or self.current is None or self.current.is_cover:
            return
        if self.current.target_words != value:
            self.current.target_words = value
            self._mark_dirty()
            self._update_wordcount()

    # ---- striscia sopra il testo -------------------------------------------
    def _essay_progress(self,total):
        if not hasattr(self,"budget_row"):
            return
        target=self.project.essay["target_words"]
        self.budget_row.set_visible(bool(target))
        if not target:
            return
        it=self.lang=="it"
        assigned=sum(c.target_words for c in self.project.chapters if not c.is_cover)
        self.budget_row.set_title((f"Assegnate {assigned} di {target}" if it else
                                   f"Allocated {assigned} of {target}"))
        delta=target-total
        status=(f"{delta} parole da scrivere" if it else f"{delta} words left") if delta>0 else (
            (f"{-delta} parole oltre l’obiettivo" if it else f"{-delta} words over target")
            if delta<0 else ("Obiettivo raggiunto" if it else "Target reached"))
        if assigned>target:
            status+=(" · Obiettivi eccessivi" if it else " · Overallocated")
        self.budget_row.set_subtitle(status)
        self.allocate_button.set_visible(bool(remaining_targets(self.project.chapters,target)))

    def _allocate_targets(self,*_):
        def choose(index):
            if index or not self.project.is_essay():
                return
            plan=remaining_targets(self.project.chapters,self.project.essay["target_words"])
            if not plan:
                return
            for chapter,value in plan:
                chapter.target_words=value
            self._mark_dirty()
            self._essay_part_load()
            self._refresh_chapter_list(max(1,self._current_index()))
        self._confirm(self.t("essay_target"),
            ("Dividere in parti uguali le parole ancora da assegnare? Gli obiettivi già inseriti resteranno invariati."
             if self.lang=="it" else "Divide unallocated words equally? Existing targets will stay unchanged."),
            [self.t("ok"),self.t("cancel")],0,1,choose)

    def _build_essay_strip(self):
        """One line above the text. Details stay accessible during drafting."""
        box = Gtk.Box(spacing=6, margin_start=12, margin_end=6, margin_bottom=4)
        box.add_css_class("essay-strip")
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5, hexpand=True,
                      margin_start=16,margin_top=6,margin_bottom=6)
        self.strip_summary=Gtk.Label(xalign=0,hexpand=True,ellipsize=Pango.EllipsizeMode.END)
        self.strip_summary.add_css_class("heading")
        self.strip_expander=Gtk.Expander(hexpand=True,label_widget=self.strip_summary,child=col)
        self.strip_thesis=Gtk.Label(xalign=0,wrap=True,lines=3,ellipsize=Pango.EllipsizeMode.END)
        self.strip_question=Gtk.Label(xalign=0,wrap=True,lines=2,ellipsize=Pango.EllipsizeMode.END)
        self.strip_purpose=Gtk.Label(xalign=0,wrap=True,lines=2,ellipsize=Pango.EllipsizeMode.END)
        self.strip_questions=Gtk.Label(xalign=0,wrap=True)
        for widget in (self.strip_question,self.strip_thesis,self.strip_purpose,self.strip_questions):
            widget.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
            col.append(widget)
        box.append(self.strip_expander)
        close = Gtk.Button(icon_name="window-close-symbolic", valign=Gtk.Align.START)
        close.add_css_class("flat")
        close.add_css_class("circular")
        close.set_tooltip_text(self.t("strip_hide"))
        close.update_property([Gtk.AccessibleProperty.LABEL], [self.t("strip_hide")])
        close.connect("clicked", lambda _b: self.sheet_strip.set_active(False))
        self.strip_close = close
        box.append(close)
        self.essay_strip = Gtk.Revealer(child=box, reveal_child=False)
        return self.essay_strip

    def _on_strip_switch(self, row, _p):
        if self._sheet_loading:
            return
        self.settings["essay_strip"] = row.get_active()
        self._update_essay_strip()

    def _update_essay_strip(self):
        if not hasattr(self, "essay_strip"):
            return
        show = (self.project.is_essay() and self.settings.get("essay_strip", True)
                and self.current is not None and not self.current.is_cover
                and not getattr(self, "_outline_mode", False))
        self.essay_strip.set_reveal_child(bool(show))
        if not show:
            return
        question=" ".join(self.project.essay["question"].split())
        self.strip_question.set_text(self.t("essay_question")+" · "+question)
        self.strip_question.set_visible(bool(question))
        thesis = " ".join(self.project.essay["thesis"].split())
        self.strip_thesis.set_text(self.t("strip_thesis", t=thesis) if thesis
                                   else self.t("strip_no_thesis"))
        purpose = " ".join((self.current.purpose or "").split())
        self.strip_purpose.set_text(self.t("strip_purpose", t=purpose) if purpose else "")
        self.strip_purpose.set_visible(bool(purpose))
        questions = ""
        guide="Guida" if self.lang=="it" else "Guide"
        summary=purpose or thesis or question or self._chapter_title(self.current)
        self.strip_summary.set_text(guide+" · "+summary)
        self.strip_summary.set_tooltip_text(summary)
        if self.current.part_key:
            q = self._essay_parts().get(self.current.part_key, {}).get("questions") or []
            if q:
                questions = (self.t("strip_questions") + "\n"
                             + "\n".join("• " + ln for ln in q if ln.strip()))
        self.strip_questions.set_text(questions)
        self.strip_questions.set_visible(bool(questions))


    # ---- il tipo del progetto cambia la finestra ---------------------------
    def _apply_project_kind(self):
        """Libro o saggio: nomi delle colonne, scheda, striscia. Chiamata
        dopo Nuovo, Apri e cambio di lingua."""
        essay = self.project.is_essay()
        if hasattr(self,"publish_menu"):
            self.publish_menu.set_label(("Saggio" if self.lang=="it" else "Essay") if essay else
                                        ("Libro" if self.lang=="it" else "Book"))
        if hasattr(self, "right_switcher"):
            # la Scheda c'è solo nel saggio; Fonti e Note sempre
            self.right_switcher.set_visible(True)
            self.lbl_right.set_visible(True)
            sheet = self.right_stack.get_child_by_name("sheet")
            self.right_stack.get_page(sheet).set_visible(essay)
            if not essay and self.right_stack.get_visible_child_name() == "sheet":
                self.right_stack.set_visible_child_name("notes")
        if hasattr(self, "_refresh_sources"):
            self._refresh_sources()
        if getattr(self, "_review_on", False):
            self._run_review()
        if hasattr(self, "_ed_sync_page"):
            self._ed_sync_page()
        if hasattr(self, "_on_right_page"):
            self._on_right_page()
        self.lbl_left.set_text(self.t("col_parts" if essay else "col_chapters"))
        for b, key in getattr(self, "_header_buttons", ()):
            if key == "mi_add":
                label = self.t("mi_add_part" if essay else "mi_add")
                b.set_tooltip_text(label)
                b.update_property([Gtk.AccessibleProperty.LABEL], [label])
        if essay:
            self._essay_sheet_load()
        self._update_essay_strip()

    def _essay_wordcount(self):
        """Le scritte della barra di stato per il saggio: (parte, saggio)."""
        part = ""
        if self.current is not None and not self.current.is_cover:
            n = count_words(self.current.text)
            g = self.current.target_words
            part = (self.t("wc_part_goal", n=n, g=g) if g
                    else self.t("wc_part", n=n))
        total = sum(count_words(c.text) for c in self.project.chapters
                    if not c.is_cover)
        g = self.project.essay["target_words"]
        whole = (self.t("wc_essay_goal", n=total, g=g) if g
                 else self.t("wc_essay", n=total))
        return part, whole
