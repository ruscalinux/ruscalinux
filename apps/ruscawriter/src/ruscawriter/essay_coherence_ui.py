# SPDX-License-Identifier: GPL-3.0-or-later
"""
EN: "Essay coherence" in the Editor page: compares the parts of the whole
    essay (essay_coherence.py) and shows each finding with its two passages.
    Nothing is written into the project unless the author saves a finding
    among the editorial comments.
IT: «Coerenza del saggio» nella pagina Editor: confronta le parti di tutto
    il saggio (essay_coherence.py) e mostra ogni rilievo con i suoi due
    passi. Nel progetto non si scrive niente, a meno che l'autore conservi
    un rilievo fra le osservazioni editoriali.
"""
import threading

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

from . import essay_coherence as coherence, history  # noqa: E402

STALE_MS = 800        # attesa dopo l'ultima modifica prima di ricontrollare


def _short(quote, size=160):
    return quote if len(quote) <= size else quote[:size].rsplit(" ", 1)[0] + "…"


class EssayCoherenceMixin:
    """Metodi della finestra per la verifica di coerenza."""

    def _coh_snapshot(self):
        self._commit_current()
        return coherence.snapshot(self.project, self._ed_lang(), self._chapter_title)

    def _coh_reset(self):
        """I risultati in pagina non sono (più) di una verifica di coerenza."""
        self._coh_signature = None
        self._coh_cards = []
        self._coh_stale = False

    def _ed_coherence(self):
        if self._ed_busy or not self._ed_available() or not self.project.is_essay():
            return
        snap = self._coh_snapshot()
        if sum(bool(p["text"].strip()) for p in snap["parts"]) < 2:
            self._ed_show_status(self.t("coh_need"), False)
            return
        if not self._ed_start():
            return
        project, signature = self.project, coherence.signature(snap)
        chapters = [ch for ch in project.chapters if not ch.is_cover]
        if getattr(self, "_coh_cache", None) is None:
            self._coh_cache = {}
        cache = self._coh_cache
        self._ed_set_busy(True)
        starting = getattr(self._ed_engine, "state", "") == "starting"
        self._ed_show_status(self.t("ed_starting" if starting else "ed_reading"), True)
        stop = threading.Event()
        self._ed_stop_event = stop
        engine = self._ed_engine
        self._ed_clear()
        self._ed_rows = []

        def progress(phase, i, total):
            def update():
                if self._ed_stop_event is stop and not stop.is_set():
                    self._ed_show_status(self.t("coh_" + phase, a=i, b=total), True)
                return False
            GLib.idle_add(update)

        def work():
            try:
                if not engine.wait_ready(stop):
                    raise RuntimeError(self.t("ed_failed"))
                report = coherence.analyse(engine, snap, stop, progress, cache)
            except Exception as err:
                return "error", self._ed_error_text(err)
            return ("ok", report) if report is not None else ("stopped", None)

        def finish(result):
            if self._ed_stop_event is not stop:
                return False
            self._ed_set_busy(False)
            self._ed_stop_event = None
            status, payload = result
            if stop.is_set() or status == "stopped":
                self._ed_show_status(self.t("ed_stopped"), False)
            elif status == "error":
                self._ed_show_status(payload, False)
            elif (self.project is not project or not project.is_essay()
                    or coherence.signature(self._coh_snapshot()) != signature):
                self._ed_show_status(self.t("st_text_changed"), False)
            else:
                self._coh_render(payload, snap, chapters, signature)
            return False

        if getattr(self, "_ed_sync", False):
            finish(work())
        else:
            threading.Thread(target=lambda: GLib.idle_add(finish, work()),
                             daemon=True).start()

    # ---- risultati ---------------------------------------------------------------
    def _coh_render(self, report, snap, chapters, signature):
        self._ed_clear()
        self._coh_signature = signature
        findings = report["findings"]
        partial = bool(report["failed"] or report["failed_comparisons"] or report["trimmed"])
        self._ed_show_status(self.t("coh_partial" if partial else "ed_done"), False)

        def line(text, *classes):
            label = Gtk.Label(label=text, xalign=0, wrap=True,
                              wrap_mode=Pango.WrapMode.WORD_CHAR)
            for c in classes:
                label.add_css_class(c)
            self.ed_results.append(label)
            return label

        def names(indexes):
            return ", ".join(snap["parts"][i]["title"] for i in indexes)

        line(self.t("coh_summary", n=len(findings)) if findings else
             self.t("coh_none"), "heading")
        self._coh_stale_label = line(self.t("coh_stale"), "warning")
        self._coh_stale_label.set_visible(False)
        # che cosa non è stato valutato, prima dei rilievi
        if report["failed"]:
            line(self.t("coh_unread", parts=names(report["failed"])), "warning")
        if report["failed_comparisons"]:
            line(self.t("coh_failed_compare", a=report["failed_comparisons"],
                        b=report["comparisons"]), "warning")
        if report["trimmed"]:
            line(self.t("coh_trimmed", n=report["trimmed"]), "dim-label", "caption")
        if report["empty"]:
            line(self.t("coh_empty", parts=names(report["empty"])), "dim-label", "caption")
        if report["missing"]:
            line(self.t("coh_missing", fields=", ".join(
                self.t("essay_" + f) for f in report["missing"])), "dim-label", "caption")
        for f in findings:
            card = self._coh_card(f, snap, chapters)
            self.ed_results.append(card)
            self._ed_rows.append(card)
            self._coh_cards.append(card)
        # i risultati stanno sotto i comandi: si portano in vista
        viewport = self.right_stack.get_child_by_name("editor_ai").get_child()
        GLib.idle_add(lambda: viewport.scroll_to(self._coh_cards[0], None)
                      if self._coh_cards else None)

    def _coh_card(self, f, snap, chapters):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("card")
        card.add_css_class("rw-note")

        def text(value, *classes):
            label = Gtk.Label(label=value, xalign=0, wrap=True,
                              wrap_mode=Pango.WrapMode.WORD_CHAR)
            for c in classes:
                label.add_css_class(c)
            card.append(label)
            return label

        def link(title, value, label, tip, action):
            """Da dove viene il passo, il pulsante per andarci, il passo."""
            row = Gtk.Box(spacing=6)
            name = Gtk.Label(label=title, xalign=0, hexpand=True, wrap=True, width_chars=14,
                             wrap_mode=Pango.WrapMode.WORD_CHAR)
            name.add_css_class("caption-heading")
            row.append(name)
            b = Gtk.Button(label=label, valign=Gtk.Align.CENTER, tooltip_text=tip)
            b.add_css_class("flat")
            b.add_css_class("caption")
            b.update_property([Gtk.AccessibleProperty.LABEL], [tip])
            b.connect("clicked", lambda _b: action())
            row.append(b)
            card.append(row)
            text(value, "rw-quote")
            return b

        def goto(entry):
            if self._coh_check():
                self._ed_goto_note(self.project.chapters.index(chapters[entry["part"]]), entry)

        def keep():
            if not self._coh_check():
                return
            label = f["problem"] + (" — " + f["check"] if f["check"] else "")
            if f["b"]:
                # l'osservazione tiene 500 caratteri: il secondo passo va prima
                label = snap["parts"][f["b"]["part"]]["title"] + ": «" \
                    + _short(f["b"]["quote"]) + "» ↔ " + label
            try:
                history.annotate(self.project, chapters[f["a"]["part"]], label, f["a"]["quote"])
            except ValueError as exc:
                self._error(str(exc))
                return
            self._mark_dirty()
            save.set_sensitive(False)
            guarded.remove(save)
            self.toast(self.t("st_comment_saved"))

        def ignore():
            self.ed_results.remove(card)
            self._coh_cards.remove(card)
            self._ed_rows.remove(card)

        top = Gtk.Box(spacing=8)
        chip = Gtk.Label(label=self.t("coh_kind_" + f["kind"]), xalign=0,
                         valign=Gtk.Align.CENTER)
        chip.add_css_class("rw-chip")
        chip.add_css_class("caption")
        top.append(chip)
        top.append(Gtk.Box(hexpand=True))
        save = Gtk.Button.new_from_icon_name("bookmark-new-symbolic")
        save.set_tooltip_text(self.t("st_save_comment"))
        save.add_css_class("flat")
        save.connect("clicked", lambda _b: keep())
        top.append(save)
        card.append(top)
        text(f["problem"])
        first = link(snap["parts"][f["a"]["part"]]["title"], f["a"]["quote"],
                     self.t("ed_goto"), self.t("coh_first" if f["b"] else "ed_goto"),
                     lambda: goto(f["a"]))
        if f["b"]:
            second = link(snap["parts"][f["b"]["part"]]["title"], f["b"]["quote"],
                          self.t("ed_goto"), self.t("coh_second"), lambda: goto(f["b"]))
        else:
            second = link(self.t("essay_" + f["field"]), snap[f["field"]],
                          self.t("coh_sheet"), self.t("coh_sheet"),
                          lambda: self._coh_open_field(f["field"]))
        if f["question"]:
            text(f["question"])
        if f["check"]:
            text("→ " + f["check"], "rw-advice")
        skip = Gtk.Button(label=self.t("coh_ignore"), halign=Gtk.Align.START)
        skip.add_css_class("flat")
        skip.connect("clicked", lambda _b: ignore())
        bottom = Gtk.Box(spacing=8)
        bottom.append(skip)
        rank = Gtk.Label(label=self.t("coh_priority_" + f["priority"]), xalign=1,
                         hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        rank.add_css_class("dim-label")
        rank.add_css_class("caption")
        bottom.append(rank)
        card.append(bottom)
        guarded = [first, second, save]
        card._rw_finding = f
        card._rw_buttons = (first, second, save, skip)
        card._rw_guarded = guarded
        return card

    def _coh_open_field(self, field):
        if not self._coh_check():
            return
        self.right_stack.set_visible_child_name("sheet")
        getattr(self, "sheet_" + field).grab_focus()

    # ---- risultati superati ---------------------------------------------------------
    def _coh_check(self):
        """True se il saggio è ancora quello letto. Altrimenti i rilievi
        restano leggibili, ma i loro collegamenti si spengono; se la modifica
        si annulla tornano attivi."""
        if getattr(self, "_coh_signature", None) is None:
            return False
        fresh = (self.project.is_essay()
                 and coherence.signature(self._coh_snapshot()) == self._coh_signature)
        if fresh == self._coh_stale:
            self._coh_stale = not fresh
            self._coh_stale_label.set_visible(not fresh)
            for card in self._coh_cards:
                for b in card._rw_guarded:
                    b.set_sensitive(fresh)
        return fresh

    def _coh_changed(self):
        """Qualcosa è cambiato nel progetto: si ricontrolla fra poco."""
        if getattr(self, "_coh_signature", None) is None:
            return
        if getattr(self, "_coh_timer", 0):
            GLib.source_remove(self._coh_timer)

        def check():
            self._coh_timer = 0
            self._coh_check()
            return False
        self._coh_timer = GLib.timeout_add(STALE_MS, check)
