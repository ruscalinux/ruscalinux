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
EN: The Review in the window (F7, or the check button in the header bar).
    While writing nothing is flagged; in Review the analysis of review.py
    runs in a thread, its findings appear in the "Review" page of the right
    column, grouped, and are underlined in the open part. A click takes you
    to the spot; "Ignore" hides a finding and the project remembers it.
    While the Review is on, the analysis runs again a moment after you stop
    typing.
IT: La Revisione nella finestra (F7, o il pulsante con la spunta nella barra
    del titolo). Mentre si scrive non si segnala niente; in Revisione
    l'analisi di review.py gira in un thread, le segnalazioni compaiono
    nella pagina «Revisione» della colonna di destra, raggruppate, e sono
    sottolineate nella parte aperta. Un clic porta al punto; «Ignora»
    nasconde una segnalazione e il progetto se lo ricorda. Con la Revisione
    accesa, l'analisi riparte poco dopo che si smette di scrivere.
"""

import copy
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk, Pango  # noqa: E402

from . import review as rv  # noqa: E402

RERUN_MS = 1200
# lingue dell'interfaccia che scrivono i decimali con il punto
DOT_LANGS = ("en", "zh", "ja", "ko", "hi", "ar")          # dopo quanto, smesso di scrivere, si rianalizza


class ReviewMixin:
    """Metodi della finestra per la Revisione."""

    # ---- costruzione ------------------------------------------------------
    def _build_review_page(self):
        self._review_on = False
        self._review_result = None
        self._review_gen = 0
        self._review_timer = 0
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                       margin_start=12, margin_end=12, margin_top=12,
                       margin_bottom=12)
        top = Gtk.Box(spacing=8)
        self.review_spinner = Gtk.Spinner()
        top.append(self.review_spinner)
        self.review_summary = Gtk.Label(xalign=0, wrap=True, hexpand=True)
        self.review_summary.add_css_class("heading")
        top.append(self.review_summary)
        page.append(top)
        self.review_note = Gtk.Label(xalign=0, wrap=True)
        self.review_note.add_css_class("dim-label")
        self.review_note.add_css_class("caption")
        page.append(self.review_note)
        self.review_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        page.append(self.review_box)
        sw = Gtk.ScrolledWindow(vexpand=True)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_child(page)
        return sw

    def _review_tag(self):
        tag = getattr(self, "_review_text_tag", None)
        if tag is None:
            tag = self.text_buffer.create_tag(
                "review", underline=Pango.Underline.LOW,
                underline_rgba=self._review_rgba())
            self._review_text_tag = tag
        return tag

    def _review_rgba(self):
        from gi.repository import Gdk
        c = Gdk.RGBA()
        c.parse(self.palette().get("head", "#9a4f8c"))
        return c

    # ---- accendere e spegnere --------------------------------------------------
    def on_toggle_review(self, *_):
        self._set_review(not self._review_on)

    def _set_review(self, on):
        if on == self._review_on:
            return
        self._review_on = on
        page = self.right_stack.get_page(self.right_stack.get_child_by_name("review"))
        page.set_visible(on)
        if on:
            self._review_prev_page = self.right_stack.get_visible_child_name()
            self.right_stack.set_visible_child_name("review")
            self._ensure_right()
            self._commit_current()
            self._run_review()
        else:
            self._review_result = None
            back = getattr(self, "_review_prev_page", "notes")
            sheet_ok = self.project.is_essay() or back != "sheet"
            self.right_stack.set_visible_child_name(back if sheet_ok else "notes")
            self._review_clear_marks()
        self._sync_review_button()

    def _sync_review_button(self):
        b = getattr(self, "review_button", None)
        if b is None:
            return
        self._syncing_review = True
        b.set_active(self._review_on)
        self._syncing_review = False

    def _on_review_button(self, button):
        if getattr(self, "_syncing_review", False):
            return
        if button.get_active() != self._review_on:
            self._set_review(button.get_active())

    # ---- analisi --------------------------------------------------------------
    def _run_review(self):
        """Analisi in un thread, su una copia del progetto: la scrittura non
        si ferma. Vale solo il risultato dell'ultima richiesta."""
        self._review_gen += 1
        gen = self._review_gen
        self.review_spinner.start()
        self.review_summary.set_text(self.t("review_busy"))
        snapshot = copy.copy(self.project)
        snapshot.chapters = [copy.copy(ch) for ch in self.project.chapters]
        snapshot.meta = copy.deepcopy(self.project.meta)

        def analyse():
            try:
                return rv.review(snapshot)
            except Exception as err:            # mai bloccare la finestra
                return {"error": str(err)}

        if getattr(self, "_review_sync", False):
            self._review_done(gen, analyse())    # i test aspettano il risultato
        else:
            threading.Thread(target=lambda: GLib.idle_add(
                self._review_done, gen, analyse()), daemon=True).start()

    def _review_done(self, gen, result):
        if gen != self._review_gen or not self._review_on:
            return False
        self.review_spinner.stop()
        self._review_result = result
        self._render_review()
        self._review_mark_current()
        return False

    def _review_text_changed(self):
        """Chiamata a ogni modifica del testo: le sottolineature vecchie
        spariscono subito, l'analisi riparte quando si smette di scrivere."""
        if not getattr(self, "_review_on", False):
            return
        self._review_clear_marks()
        if self._review_timer:
            GLib.source_remove(self._review_timer)

        def again():
            self._review_timer = 0
            if self._review_on:
                self._run_review()
            return False
        self._review_timer = GLib.timeout_add(RERUN_MS, again)

    # ---- disegno ------------------------------------------------------------------
    def _num(self, v):
        """Un numero con la virgola decimale nelle lingue che la usano."""
        text = str(v)
        if (getattr(self, "lang", "") or "").split("_")[0] not in DOT_LANGS:
            text = text.replace(".", ",")
        return text

    def _review_message(self, f):
        p = dict(f["params"])
        if isinstance(p.get("v"), float):
            p["v"] = self._num(p["v"])
        if "reader" in p:
            p["reader"] = self.t(f"reader_{p['reader']}").lower()
        return self.t(f"rv_{f['kind']}", **p)

    def _render_review(self):
        child = self.review_box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.review_box.remove(child)
            child = nxt
        r = self._review_result or {}
        self._review_rows = []
        if "error" in r:
            self.review_summary.set_text(self.t("review_error"))
            self.review_note.set_text(r["error"])
            return
        findings = r.get("findings", [])
        whole = (r.get("stats") or {}).get("whole")
        summary = self.t("review_count", n=len(findings))
        if whole is not None:
            index = "Gulpease" if r.get("lang") == "it" else "Flesch"
            summary += " · " + self.t("review_readability", v=self._num(whole[0]), index=index)
        self.review_summary.set_text(summary)
        self.review_note.set_text("" if r.get("linguistic") else self.t("review_only_it_en"))
        self.review_note.set_visible(not r.get("linguistic"))
        if not findings:
            ok = Gtk.Label(label=self.t("review_none"), xalign=0, wrap=True)
            ok.add_css_class("dim-label")
            self.review_box.append(ok)
        for cat in rv.CATEGORIES:
            items = [f for f in findings if f["cat"] == cat]
            if not items:
                continue
            g = Adw.PreferencesGroup(title=f"{self.t('rv_cat_' + cat)} ({len(items)})")
            for f in items:
                g.add(self._review_row(f))
            self.review_box.append(g)
        self._render_checklist()
        if r.get("ignored"):
            g = Adw.PreferencesGroup()
            row = Adw.ActionRow(title=self.t("review_ignored", n=r["ignored"]))
            b = Gtk.Button(label=self.t("review_show_ignored"), valign=Gtk.Align.CENTER)
            b.add_css_class("flat")
            b.connect("clicked", lambda _b: self._review_unignore())
            row.add_suffix(b)
            g.add(row)
            self.review_box.append(g)

    def _render_checklist(self):
        """La rilettura finale (solo saggi): voci da spuntare a mano, con
        accanto che cosa ne pensa la Revisione."""
        items = rv.checklist(self.project, self._review_result)
        self._checklist_rows = []
        if not items:
            return
        done = sum(1 for it in items if it["done"])
        g = Adw.PreferencesGroup(title=self.t("cl_title"),
                                 description=self.t("cl_hint"))
        g.set_header_suffix(Gtk.Label(label=self.t("cl_count", done=done, n=len(items))))
        for it in items:
            p = dict(it["params"])
            title = self.t(f"cl_{it['id']}" if it["id"] != "length" or p.get("target")
                           else "cl_length_free", **p)
            row = Adw.ActionRow(title=GLib.markup_escape_text(title))
            row.set_title_lines(3)
            check = Gtk.CheckButton(active=it["done"], valign=Gtk.Align.CENTER)
            check.update_property([Gtk.AccessibleProperty.LABEL], [title])
            check.connect("toggled", lambda c, cid=it["id"]: self._checklist_toggled(cid, c))
            row.add_prefix(check)
            row.set_activatable_widget(check)
            if it["auto"] is not None:
                ok = it["auto"]
                icon = Gtk.Image.new_from_icon_name(
                    "object-select-symbolic" if ok else "dialog-warning-symbolic")
                icon.add_css_class("success" if ok else "warning")
                tip = self.t("cl_auto_ok" if ok else "cl_auto_warn")
                icon.set_tooltip_text(tip)
                icon.update_property([Gtk.AccessibleProperty.LABEL], [tip])
                row.add_suffix(icon)
                row.set_subtitle(GLib.markup_escape_text(tip))
            row._rw_check = it
            self._checklist_rows.append(row)
            g.add(row)
        self._checklist_group = g
        self.review_box.append(g)

    def _checklist_toggled(self, cid, check):
        rv.set_checked(self.project, cid, check.get_active())
        self._mark_dirty()
        items = rv.checklist(self.project, self._review_result)
        done = sum(1 for it in items if it["done"])
        g = getattr(self, "_checklist_group", None)
        if g is not None:
            g.set_header_suffix(Gtk.Label(label=self.t("cl_count", done=done, n=len(items))))

    def _review_row(self, f):
        msg = self._review_message(f)
        where = ""
        if f["ci"] is not None and 0 <= f["ci"] < len(self.project.chapters):
            where = self._chapter_title(self.project.chapters[f["ci"]])
        else:
            where = self.t("review_whole")
        row = Adw.ActionRow(title=GLib.markup_escape_text(msg),
                            subtitle=GLib.markup_escape_text(where),
                            activatable=f["ci"] is not None)
        row.set_title_lines(4)
        if f["severity"] == "warn":
            icon = Gtk.Image.new_from_icon_name("dialog-warning-symbolic")
            icon.update_property([Gtk.AccessibleProperty.LABEL], [self.t("review_warn")])
            row.add_prefix(icon)
        ign = Gtk.Button(label=self.t("review_ignore"), valign=Gtk.Align.CENTER)
        ign.add_css_class("flat")
        ign.connect("clicked", lambda _b, fid=f["id"]: self._review_ignore(fid))
        ci = f["ci"]
        if ci is not None and 0 < ci < len(self.project.chapters):
            ch = self.project.chapters[ci]
            pin = Gtk.Button.new_from_icon_name("bookmark-new-symbolic")
            pin.set_valign(Gtk.Align.CENTER)
            pin.add_css_class("flat")
            pin.set_tooltip_text("Conserva nelle osservazioni" if self.lang=="it" else "Save to comments")
            def keep(*_):
                from . import history
                if ch not in self.project.chapters:
                    return
                try:
                    added = history.annotate(self.project,ch,msg,excerpt)
                except ValueError as exc:
                    self._error(str(exc))
                    return
                if added:
                    self._mark_dirty()
                self.toast("Osservazione conservata" if self.lang=="it" else "Comment saved")
            excerpt = ch.text[f["start"]:f["end"]] if f.get("start") is not None and f.get("end") is not None else ""
            pin.connect("clicked",keep)
            row.add_suffix(pin)
        row.add_suffix(ign)
        row.connect("activated", lambda _r, ff=f: self._review_goto(ff))
        row._rw_finding = f
        self._review_rows.append(row)
        return row

    # ---- comandi ------------------------------------------------------------------
    def _review_goto(self, f):
        """Porta alla parte e al punto della segnalazione, e lo seleziona."""
        ci = f["ci"]
        if ci is None or not (0 <= ci < len(self.project.chapters)):
            return
        if getattr(self, "_outline_mode", False):
            self._leave_outline()
        if getattr(self, "_preview_mode", False):
            self._toggle_preview(whole=bool(getattr(self, "_preview_whole", False)))
        if self.current is not self.project.chapters[ci]:
            self._select_row(self._index_to_row(ci))
        buf = self.text_buffer
        n = buf.get_char_count()
        if f["start"] is not None:
            a = min(f["start"], n)
            b = min(f["end"] if f["end"] is not None else a, n)
            buf.select_range(buf.get_iter_at_offset(a), buf.get_iter_at_offset(b))
            self.text_view.scroll_to_mark(buf.get_insert(), 0.1, True, 0.0, 0.3)
        self.text_view.grab_focus()
        self._review_mark_current()

    def _review_ignore(self, fid):
        rv.ignore(self.project, fid)
        self._mark_dirty()
        r = self._review_result or {}
        r["findings"] = [f for f in r.get("findings", []) if f["id"] != fid]
        r["ignored"] = r.get("ignored", 0) + 1
        self._render_review()
        self._review_mark_current()

    def _review_unignore(self):
        rv.unignore_all(self.project)
        self._mark_dirty()
        self._run_review()

    # ---- sottolineature ---------------------------------------------------------
    def _review_clear_marks(self):
        tag = getattr(self, "_review_text_tag", None)
        if tag is not None:
            s, e = self.text_buffer.get_bounds()
            self.text_buffer.remove_tag(tag, s, e)

    def _review_mark_current(self):
        self._review_clear_marks()
        r = self._review_result
        if not self._review_on or not r or self.current is None:
            return
        if self.current not in self.project.chapters:
            return
        ci = self.project.chapters.index(self.current)
        buf = self.text_buffer
        n = buf.get_char_count()
        tag = self._review_tag()
        for f in r.get("findings", []):
            if f["ci"] != ci or f["start"] is None or f["end"] is None:
                continue
            a, b = min(f["start"], n), min(f["end"], n)
            if b > a:
                buf.apply_tag(tag, buf.get_iter_at_offset(a), buf.get_iter_at_offset(b))
