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
EN: The Editor in the window. Preferences (Ctrl+,) → "Editor": "No model"
    (the default: nothing starts, no connection is opened, the "Editor"
    page does not exist) or one of the local models imported with
    RuscaModels. With a model, the "Editor" page in the right column asks it
    for the editor's notes on the open part, a reverse outline, the
    questions of a sceptical reader or the strongest objection.
    ruscallama-engine starts at the first request, only on 127.0.0.1
    (rusca_engine.py, the module shared with RuscaLLama and RuscaTranslator),
    and stops when the window closes or the model changes. The answers stay
    in the page; a click on a note selects the quoted passage. The model
    never writes into the text.
IT: L'Editor nella finestra. Preferenze (Ctrl+,) → «Editor»: «Nessun
    modello» (predefinito: non parte niente, non si apre nessuna
    connessione, la pagina «Editor» non c'è) o uno dei modelli locali
    importati con RuscaModels. Con un modello, la pagina «Editor» nella
    colonna di destra gli chiede le note dell'editor sulla parte aperta, il
    riassunto inverso, le domande di un lettore scettico o l'obiezione più
    forte. ruscallama-engine parte alla prima richiesta, solo su 127.0.0.1
    (rusca_engine.py, il modulo comune con RuscaLLama e RuscaTranslator), e
    si ferma quando si chiude la finestra o si cambia modello. Le risposte
    restano nella pagina; un clic su una nota seleziona il passo citato. Il
    modello non scrive mai nel testo.
"""

import os
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk, Pango  # noqa: E402

from . import ai_editor as ae
from . import editorial_agent, history
from . import editor_guide  # noqa: E402
from .model import block_start_line  # noqa: E402

ACTIONS = (("notes", "ed_notes", "ed_notes_sub"),
           ("assessment", "ed_assessment", "ed_assessment_sub"),
           ("summaries", "ed_summaries", "ed_summaries_sub"),
           ("questions", "ed_questions", "ed_questions_sub"),
           ("objection", "ed_objection", "ed_objection_sub"))


def _engine_module():
    """rusca_engine si carica solo quando serve: senza un modello scelto
    RuscaWriter non tocca nemmeno il codice che parla con il motore."""
    from . import rusca_engine
    return rusca_engine


class AiEditorMixin:
    """Metodi della finestra per l'Editor."""

    # ---- impostazioni -------------------------------------------------------
    def _ed_model(self):
        path = self.settings.get("editor_model") or ""
        return path if path and os.path.isfile(path) else ""

    def _ed_available(self):
        return bool(self._ed_model())

    def _ed_models(self):
        lister = getattr(self, "_ed_models_override", None)
        if lister is not None:
            return lister()
        try:
            return _engine_module().find_models()
        except Exception:
            return []

    def _ed_persist(self):
        try:
            from .editor import save_settings
            save_settings(self.settings)
        except Exception:
            pass

    # ---- Preferenze ---------------------------------------------------------
    def on_preferences(self, *_):
        dlg = Adw.PreferencesDialog(title=self.t("mi_prefs"))
        page = Adw.PreferencesPage(title=self.t("ed_title"),
                                   icon_name="document-edit-symbolic")
        g = Adw.PreferencesGroup(title=self.t("ed_title"), description=self.t("ed_desc"))
        models = self._ed_models()
        current = self.settings.get("editor_model") or ""
        labels = [self.t("ed_none")] + [os.path.basename(p) for p in models]
        combo = Adw.ComboRow(title=self.t("ed_model"))
        combo.set_model(Gtk.StringList.new(labels))
        combo.set_selected(models.index(current) + 1 if current in models else 0)
        if not models:
            combo.set_subtitle(self.t("ed_no_models"))
        g.add(combo)
        gpu = Adw.SwitchRow(title=self.t("ed_gpu"), subtitle=self.t("ed_gpu_sub"),
                            active=bool(self.settings.get("editor_gpu", False)))
        g.add(gpu)
        manage = Adw.ActionRow(title=self.t("ed_manage"), activatable=True)
        manage.add_suffix(Gtk.Image.new_from_icon_name("go-next-symbolic"))
        manage.connect("activated", lambda _r: self._ed_open_manager())
        g.add(manage)
        page.add(g)
        dlg.add(page)

        def changed_model(row, _p):
            i = row.get_selected()
            self._ed_set_model(models[i - 1] if i > 0 else "")
        combo.connect("notify::selected", changed_model)
        gpu.connect("notify::active", lambda row, _p: self._ed_set_gpu(row.get_active()))
        self._prefs_widgets = (combo, gpu, models)
        self._prefs_dialog = dlg
        dlg.present(self)

    def _ed_open_manager(self):
        try:
            from . import rusca_models
            ok = rusca_models.open_manager("llm")
        except Exception:
            ok = False
        if not ok:
            self.toast(self.t("ed_no_manager"))

    def _ed_set_model(self, path):
        if (self.settings.get("editor_model") or "") == path:
            return
        self._ed_stop()
        self.settings["editor_model"] = path
        self._ed_persist()
        self._ed_sync_page()

    def _ed_set_gpu(self, on):
        if bool(self.settings.get("editor_gpu", False)) == on:
            return
        self._ed_stop()
        self.settings["editor_gpu"] = on
        self._ed_persist()

    # ---- la pagina «Editor» ----------------------------------------------------
    def _build_ed_page(self):
        self._ed_engine = None
        self._ed_stop_event = None
        self._ed_busy = False
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                       margin_start=12, margin_end=12, margin_top=12,
                       margin_bottom=12)
        hint = Gtk.Label(label=self.t("ed_hint"), xalign=0, wrap=True)
        hint.add_css_class("dim-label")
        hint.add_css_class("caption")
        page.append(hint)
        self.ed_buttons = {}
        it = self.lang == "it"
        self.ed_profile = Gtk.ComboBoxText()
        for key,label in zip(editorial_agent.PROFILES,
                ("Correzione di bozze","Narrativa","Saggistica") if it else ("Proofreading","Fiction","Non-fiction")):
            self.ed_profile.append(key,label)
        self.ed_profile.set_active(0)
        self.ed_profile.update_property([Gtk.AccessibleProperty.LABEL], ["Profilo editoriale" if it else "Editorial profile"])
        page.append(self.ed_profile)
        self.ed_selection = Gtk.CheckButton(label="Solo selezione" if it else "Selection only")
        page.append(self.ed_selection)
        run = Gtk.Button(label="Revisione guidata" if it else "Guided review")
        run.add_css_class("suggested-action")
        run.connect("clicked",lambda *_: self._ed_ask("agent"))
        page.append(run)
        self.ed_buttons["agent"] = run
        page.append(Gtk.Separator())
        for kind, label, sub in ACTIONS:
            b = Gtk.Button()
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t = Gtk.Label(label=self.t(label), xalign=0, wrap=True)
            t.add_css_class("heading")
            s = Gtk.Label(label=self.t(sub), xalign=0, wrap=True)
            s.add_css_class("dim-label")
            s.add_css_class("caption")
            box.append(t)
            box.append(s)
            b.set_child(box)
            b.update_property([Gtk.AccessibleProperty.LABEL], [self.t(label)])
            b.connect("clicked", lambda _b, k=kind: self._ed_ask(k))
            page.append(b)
            self.ed_buttons[kind] = b
        status = Gtk.Box(spacing=8)
        self.ed_spinner = Gtk.Spinner()
        status.append(self.ed_spinner)
        self.ed_status = Gtk.Label(xalign=0, wrap=True, hexpand=True)
        status.append(self.ed_status)
        self.ed_stop_button = Gtk.Button(label=self.t("ed_stop"), visible=False,
                                         valign=Gtk.Align.CENTER)
        self.ed_stop_button.connect("clicked", lambda _b: self._ed_cancel())
        status.append(self.ed_stop_button)
        page.append(status)
        self.ed_results = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        page.append(self.ed_results)
        sw = Gtk.ScrolledWindow(vexpand=True)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_child(page)
        return sw

    def _ed_sync_page(self):
        """La pagina c'è solo con un modello scelto."""
        if not hasattr(self, "right_stack"):
            return
        child = self.right_stack.get_child_by_name("editor_ai")
        if child is None:
            return
        on = self._ed_available()
        self.right_stack.get_page(child).set_visible(on)
        if not on and self.right_stack.get_visible_child_name() == "editor_ai":
            self.right_stack.set_visible_child_name("notes")
        self.ed_buttons["objection"].set_visible(self.project.is_essay())

    # ---- motore -----------------------------------------------------------------
    def _ed_engine_new(self):
        factory = getattr(self, "_ed_engine_factory", None)
        if factory is not None:
            return factory()
        return _engine_module().Engine("ruscawriter", on_state=self._ed_on_state)

    def _ed_start(self):
        """Avvia il motore se non è acceso. Restituisce False con l'errore
        già mostrato."""
        if self._ed_engine is None:
            self._ed_engine = self._ed_engine_new()
        e = self._ed_engine
        if getattr(e, "running", False):
            return True
        try:
            if getattr(self, "_ed_engine_factory", None) is None:
                threads = _engine_module().physical_cores()
            else:
                threads = 4
            e.start(self._ed_model(), ae.engine_args(threads),
                    bool(self.settings.get("editor_gpu", False)))
        except Exception as err:
            self._ed_show_status(self._ed_error_text(err), False)
            return False
        return True

    def _ed_error_text(self, err):
        key = getattr(err, "key", None)
        msg = self._t_or(f"ed_{key}", str(err)) if key else str(err)
        detail = getattr(err, "detail", "")
        return msg + (f" ({detail})" if detail else "")

    def _ed_on_state(self, state, detail=""):
        if state == "error" and self._ed_busy:
            self._ed_show_status(self.t("ed_failed") + (f" ({detail})" if detail else ""),
                                 False)
            self._ed_set_busy(False)
        return False

    def _ed_stop(self):
        """Ferma la richiesta e il motore (chiusura, cambio di modello)."""
        self._ed_cancel()
        e = getattr(self, "_ed_engine", None)
        if e is not None:
            try:
                e.stop(wait=True)
            except Exception:
                pass
        self._ed_engine = None

    def _ed_cancel(self):
        ev = getattr(self, "_ed_stop_event", None)
        if ev is not None:
            ev.set()
        e = getattr(self, "_ed_engine", None)
        if e is not None:
            try:
                e.cancel()
            except Exception:
                pass

    # ---- domande ---------------------------------------------------------------
    def _ed_lang(self):
        return ae.ask_lang(self.project.meta.get("spell_lang") or self.lang or "it")

    def _ed_ask(self, kind):
        if self._ed_busy or not self._ed_available():
            return
        self._commit_current()
        ch = self.current
        if ch is None or ch.is_cover:
            self._ed_show_status(self.t("ed_open_part"), False)
            return
        ci = self.project.chapters.index(ch)
        essay = self.project.is_essay()
        sheet = self.project.essay if essay else None
        args = {"lang": self._ed_lang(),
                "thesis": sheet["thesis"] if essay else "",
                "title": self.project.essay_title() if essay else self._chapter_title(ch),
                "reader": sheet["reader"] if essay else "general"}
        coverage = {}
        args["coverage"] = coverage
        paras = []
        guided = kind == "agent"
        report = {}
        if guided:
            kind = "notes"
            profile = self.ed_profile.get_active_id()
            selected = self.ed_selection.get_active()
            bounds = self.text_buffer.get_selection_bounds() if selected else None
            if selected and not bounds:
                self._ed_show_status("Seleziona prima un brano." if self.lang=="it" else "Select a passage first.",False)
                return
            a,b = (tuple(x.get_offset() for x in bounds) if bounds else (0,len(ch.text)))
            passage = ch.text[a:b]
            if not passage.strip():
                self._ed_show_status(self.t("ed_empty"),False)
                return
        elif kind == "summaries":
            all_paras = ae.paragraphs(ch.text, limit=None)
            paras = all_paras[:ae.MAX_PARAGRAPHS]
            coverage["limited"] = len(all_paras) > len(paras)
            if not paras:
                self._ed_show_status(self.t("ed_empty"), False)
                return
            args["paras"] = [p for _b, p in paras]
        elif kind in ("notes", "assessment"):
            args["text"] = "\n\n".join(p for _,p in ae.paragraphs(ch.text,limit=None))
            if not args["text"].strip():
                self._ed_show_status(self.t("ed_empty"), False)
                return
            args["purpose"] = getattr(ch, "purpose", "") or ""
            args["source"] = ch.text
            # la Revisione della parte, senza modello, guida la lettura
            args["guide"] = editor_guide.for_part(self.project, ci, args["lang"])
        elif essay:
            args["text"] = self.project.essay_text(self.project.t_part_label())
        else:
            args["text"] = ch.text
        if not self._ed_start():
            return
        self._ed_set_busy(True)
        starting = getattr(self._ed_engine, "state", "") == "starting"
        self._ed_show_status(self.t("ed_starting" if starting else "ed_reading"), True)
        stop = threading.Event()
        self._ed_stop_event = stop
        engine = self._ed_engine
        source_snapshot = ch.text
        self._ed_clear()
        self._ed_rows = []
        invalid = ("Risposta incompleta o non valida. Ripeti la lettura." if self.lang == "it"
                   else "Incomplete or invalid response. Run the review again.")

        def progress(i,total):
            def update():
                if self._ed_stop_event is stop and not stop.is_set():
                    msg = ("Blocco" if self.lang=="it" else "Block") + f" {i}/{total}"
                    self._ed_show_status(msg,True)
                return False
            GLib.idle_add(update)

        def work():
            try:
                if not engine.wait_ready(stop):
                    raise RuntimeError(self.t("ed_failed"))
                if guided:
                    result = ("ok", editorial_agent.review(engine,passage,profile,args["lang"],
                                                           stop,progress,report,offset=a))
                else:
                    result = ("ok", ae.ask(engine, kind, stop=stop, **args))
            except ae.InvalidEditorResponse:
                result = ("error", invalid)
            except Exception as err:
                result = ("error", self._ed_error_text(err))
            if stop.is_set():
                result = ("stopped", None)
            return result

        def finish(result):
            if self._ed_stop_event is not stop:
                return False
            if stop.is_set():
                result = ("stopped",None)
            if result[0] == "ok":
                self._commit_current()
                if (ci >= len(self.project.chapters) or self.project.chapters[ci] is not ch
                        or ch.text != source_snapshot):
                    result = ("error", "Il testo è cambiato. Ripeti la lettura."
                              if self.lang == "it" else "Text changed. Run the review again.")
            self._ed_done(kind, ci, paras, source_snapshot, result)
            if guided and result[0]=="ok":
                it = self.lang=="it"
                label = (("Selezione" if selected else "Capitolo") if it else ("Selection" if selected else "Chapter"))
                msg = label + " · " + ("Blocchi valutati" if it else "Blocks reviewed")
                msg += f" {report['processed']}/{report['total']}"
                msg += (" · Note " if it else " · Notes ") + str(len(result[1][0]))
                if report["failed"]:
                    msg += (" · Risposte non valide " if it else " · Invalid replies ") + str(report["failed"])
                if report["hidden"]:
                    msg += (" · Note oltre il limite " if it else " · Additional notes ") + str(report["hidden"])
                self._ed_show_status(msg,False)
            if result[0] == "ok" and (coverage.get("limited") or coverage.get("clipped")):
                msg = ("Lettura parziale. La parte finale è esclusa."
                       if self.lang == "it" else "Partial review. The end was omitted.")
                if coverage.get("clipped") and not coverage.get("limited"):
                    msg += " " + str(coverage["sent"]) + " / " + str(coverage["total"])
                    msg += " caratteri." if self.lang == "it" else " characters."
                self._ed_show_status(msg, False)
            return False

        if getattr(self, "_ed_sync", False):
            finish(work())
        else:
            threading.Thread(target=lambda: GLib.idle_add(finish, work()),
                             daemon=True).start()

    def _ed_set_busy(self, busy):
        self._ed_busy = busy
        self.ed_profile.set_sensitive(not busy)
        self.ed_selection.set_sensitive(not busy)
        for b in self.ed_buttons.values():
            b.set_sensitive(not busy)
        self.ed_stop_button.set_visible(busy)
        if busy:
            self.ed_spinner.start()
        else:
            self.ed_spinner.stop()

    def _ed_show_status(self, text, busy):
        self.ed_status.set_text(text or "")
        if busy:
            self.ed_spinner.start()
        return False

    def _ed_done(self, kind, ci, paras, source, result):
        self._ed_set_busy(False)
        self._ed_stop_event = None
        status, payload = result
        if status == "stopped":
            self._ed_show_status(self.t("ed_stopped"), False)
            return
        if status == "error":
            self._ed_show_status(payload, False)
            return
        dropped = 0
        if kind in ("notes", "assessment"):
            payload, dropped = payload
        if kind == "notes" and not payload and dropped:
            self._ed_show_status("Nessuna nota verificabile. Ripeti la lettura."
                                 if self.lang == "it" else "No verifiable notes. Retry.", False)
        elif kind == "notes" and not payload:
            self._ed_show_status(self.t("ed_no_notes"), False)
        elif kind == "assessment" and not (payload["priorities"] or payload["strengths"]
                                           or payload["verdict"]):
            self._ed_show_status(self.t("ed_no_assessment"), False)
        else:
            self._ed_show_status(self.t("ed_done"), False)
        self._ed_render(kind, ci, paras, payload, dropped)

    # ---- risultati ---------------------------------------------------------------
    def _ed_clear(self):
        child = self.ed_results.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.ed_results.remove(child)
            child = nxt

    def _ed_render(self, kind, ci, paras, items, dropped=0):
        self._ed_clear()
        title = dict((k, lab) for k, lab, _s in ACTIONS)[kind]
        part = self._chapter_title(self.project.chapters[ci]) \
            if 0 <= ci < len(self.project.chapters) else ""
        g = Adw.PreferencesGroup(title=self.t(title),
                                 description=GLib.markup_escape_text(part))
        self._ed_rows = []
        if kind == "assessment":
            self.ed_results.append(g)          # titolo e parte, poi il giudizio
            self._ed_render_assessment(g, items)
            g = None
        elif kind == "notes":
            # una scheda per nota: tipo, passo citato, problema, come fare
            head = Gtk.Label(label=self.t("ed_summary_notes", n=len(items), part=part),
                             xalign=0, wrap=True)
            head.add_css_class("heading")
            self.ed_results.append(head)
            for k, n in enumerate(items, 1):
                card = self._ed_note_card(ci, n, k, len(items))
                self.ed_results.append(card)
                self._ed_rows.append(card)
            g = None
        elif kind == "summaries":
            for k, ((bi, plain), summary) in enumerate(zip(paras, items), 1):
                first = plain.split(". ")[0][:80]
                row = Adw.ActionRow(title=GLib.markup_escape_text(summary),
                                    subtitle=GLib.markup_escape_text(
                                        self.t("ed_para", n=k) + " · " + first),
                                    activatable=True)
                row.set_title_lines(4)
                row.connect("activated", lambda _r, c=ci, b=bi: self._ed_goto_block(c, b))
                g.add(row)
                self._ed_rows.append(row)
        else:
            for item in items:
                row = Adw.ActionRow(title=GLib.markup_escape_text(item))
                row.set_title_lines(8)
                g.add(row)
                self._ed_rows.append(row)
        if g is not None:
            self.ed_results.append(g)
        notes = []
        if kind == "summaries" and len(items) < len(paras):
            notes.append(self.t("ed_incomplete"))
        if dropped:
            notes.append(self.t("ed_dropped", n=dropped))
        for text in notes:
            lab = Gtk.Label(label=text, xalign=0, wrap=True)
            lab.add_css_class("dim-label")
            lab.add_css_class("caption")
            self.ed_results.append(lab)

    def _ed_note_card(self, ci, n, k, total):
        """Una nota come scheda: in alto il tipo e il numero, poi il passo
        citato, il problema per il lettore e, in evidenza, come intervenire.
        «Vai al passo» seleziona il testo; «Fatto» la attenua, così si vede
        quanto resta."""
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("card")
        card.add_css_class("rw-note")
        top = Gtk.Box(spacing=8)
        chip = Gtk.Label(label=self.t("ed_kind_" + n["kind"]), xalign=0)
        chip.add_css_class("rw-chip")
        chip.add_css_class("caption")
        top.append(chip)
        count = Gtk.Label(label=self.t("ed_count", i=k, n=total), xalign=1, hexpand=True)
        count.add_css_class("dim-label")
        count.add_css_class("caption")
        count.add_css_class("numeric")
        top.append(count)
        card.append(top)
        quote = Gtk.Label(label=n["quote"], xalign=0, wrap=True,
                          wrap_mode=Pango.WrapMode.WORD_CHAR)
        quote.add_css_class("rw-quote")
        card.append(quote)
        question = Gtk.Label(label=n["question"], xalign=0, wrap=True,
                             wrap_mode=Pango.WrapMode.WORD_CHAR)
        card.append(question)
        advice = None
        if n.get("advice"):
            advice = Gtk.Label(label="→ " + n["advice"], xalign=0, wrap=True,
                               wrap_mode=Pango.WrapMode.WORD_CHAR)
            advice.add_css_class("rw-advice")
            card.append(advice)
        chapter = self.project.chapters[ci]
        original = chapter.text
        def checked():
            self._commit_current()
            if chapter not in self.project.chapters or chapter.text != original:
                self.toast("Testo cambiato. Ripeti la lettura." if self.lang=="it" else "Text changed. Review again.")
                return False
            return True

        def visit():
            if checked():
                self._ed_goto_note(self.project.chapters.index(chapter), n)

        def remember(button):
            if not checked():
                return
            message = n["question"] + (" — " + n["advice"] if n.get("advice") else "")
            try:
                history.annotate(self.project,chapter,message,original[n["start"]:n["end"]])
            except ValueError as exc:
                self._error(str(exc))
                return
            self._mark_dirty()
            button.set_sensitive(False)
            self.toast("Conservata in Libro → Osservazioni editoriali" if self.lang=="it" else "Saved to Book → Editorial comments")

        pin = Gtk.Button.new_from_icon_name("bookmark-new-symbolic")
        pin.set_tooltip_text("Conserva nelle osservazioni" if self.lang=="it" else "Save to comments")
        pin.add_css_class("flat")
        pin.connect("clicked",remember)
        top.append(pin)
        actions = Gtk.Box(spacing=6)
        go = Gtk.Button(label=self.t("ed_goto"))
        go.add_css_class("flat")
        go.connect("clicked", lambda _b: visit())
        actions.append(go)
        done = Gtk.ToggleButton(label=self.t("ed_mark_done"))
        done.add_css_class("flat")
        done.connect("toggled", lambda b: self._ed_note_done(card, b))
        actions.append(done)
        card.append(actions)
        card._rw_note = n
        card._rw_advice = advice
        card._rw_done = done
        card._rw_goto = visit
        return card

    def _ed_note_done(self, card, button):
        on = button.get_active()
        button.set_label(self.t("ed_mark_undo" if on else "ed_mark_done"))
        if on:
            card.add_css_class("rw-note-done")
        else:
            card.remove_css_class("rw-note-done")

    def _ed_render_assessment(self, g, a):
        """Il giudizio: la frase d'insieme, che cosa funziona, e le priorità
        in ordine, ognuna con il modo di intervenire."""
        if a["verdict"]:
            v = Gtk.Label(label=a["verdict"], xalign=0, wrap=True)
            v.add_css_class("heading")
            self.ed_results.append(v)
        if a["strengths"]:
            gs = Adw.PreferencesGroup(title=self.t("ed_strengths"))
            for x in a["strengths"]:
                row = Adw.ActionRow(title=GLib.markup_escape_text(x))
                row.set_title_lines(6)
                ok = Gtk.Image.new_from_icon_name("object-select-symbolic")
                ok.add_css_class("rw-advice")
                row.add_prefix(ok)
                gs.add(row)
                self._ed_rows.append(row)
            self.ed_results.append(gs)
        if a["priorities"]:
            gp = Adw.PreferencesGroup(title=self.t("ed_priorities"))
            for k, p in enumerate(a["priorities"], 1):
                row = Adw.ActionRow(title=GLib.markup_escape_text(p["what"]),
                                    subtitle=GLib.markup_escape_text(
                                        "→ " + p["how"] if p["how"] else ""))
                row.set_title_lines(6)
                row.set_subtitle_lines(6)
                num = Gtk.Label(label=str(k), valign=Gtk.Align.CENTER)
                num.add_css_class("rw-rank")
                num.add_css_class("numeric")
                row.add_prefix(num)
                row._rw_priority = p
                gp.add(row)
                self._ed_rows.append(row)
            self.ed_results.append(gp)

    def _ed_open_chapter(self, ci):
        if getattr(self, "_outline_mode", False):
            self._leave_outline()
        if getattr(self, "_preview_mode", False):
            self._toggle_preview(whole=bool(getattr(self, "_preview_whole", False)))
        if self.current is not self.project.chapters[ci]:
            self._select_row(self._index_to_row(ci))

    def _ed_goto_note(self, ci, note):
        """Seleziona il passo citato. Se nel frattempo il testo è cambiato,
        la citazione si cerca di nuovo."""
        if not (0 <= ci < len(self.project.chapters)):
            return
        self._ed_open_chapter(ci)
        text = self.project.chapters[ci].text
        pos = (note["start"],note["end"]) if text[note["start"]:note["end"]]==note["quote"] else ae.find_quote(text,note["quote"])
        if self._layout_mode=="small":
            self.drawer.set_show_sidebar(False)
        if pos is None:
            self.toast(self.t("ed_quote_gone"))
            return
        buf = self.text_buffer
        buf.select_range(buf.get_iter_at_offset(pos[0]), buf.get_iter_at_offset(pos[1]))
        self.text_view.scroll_to_mark(buf.get_insert(), 0.1, True, 0.0, 0.3)
        self.text_view.grab_focus()

    def _ed_goto_block(self, ci, bi):
        if not (0 <= ci < len(self.project.chapters)):
            return
        self._ed_open_chapter(ci)
        line = block_start_line(self.project.chapters[ci].text, bi)
        if line is not None:
            buf = self.text_buffer
            res = buf.get_iter_at_line(line)
            it = res[1] if isinstance(res, tuple) else res
            buf.place_cursor(it)
            self.text_view.scroll_to_mark(buf.get_insert(), 0.1, True, 0.0, 0.2)
        self.text_view.grab_focus()
