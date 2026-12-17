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
EN: GUI tests for the Editor (local language model), with a fake engine:
    nothing starts and the page does not exist with "No model" (the
    default); choosing a model in Preferences shows the page; the engine
    starts at the first request only; the editor's notes are anchored to the
    text and notes that rewrite are dropped; reverse outline, questions and
    objection; stopping; errors; the engine stops when the model changes.
IT: Test dell'interfaccia per l'Editor (modello linguistico locale), con un
    motore finto: con «Nessun modello» (predefinito) non parte niente e la
    pagina non c'è; scegliere un modello nelle Preferenze mostra la pagina;
    il motore parte solo alla prima richiesta; le note dell'editor sono
    legate al testo e quelle che riscrivono si scartano; riassunto inverso,
    domande e obiezione; interruzione; errori; il motore si ferma quando si
    cambia modello.

Serve GTK 4 e uno schermo. Senza schermo si usa Xvfb:
    xvfb-run -a python3 tests/test_ai_editor_gui.py
"""
import os
import sys
import json
import shutil
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

TMP = tempfile.mkdtemp(prefix="rw-aieditor-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "data")
os.environ["XDG_CACHE_HOME"] = os.path.join(TMP, "cache")
os.environ.setdefault("GSETTINGS_BACKEND", "memory")
for _var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
    os.environ[_var] = "it_IT.UTF-8" if _var != "LANGUAGE" else "it"
os.makedirs(os.path.join(TMP, "config", "ruscawriter"))
with open(os.path.join(TMP, "config", "ruscawriter", "settings.json"),
          "w", encoding="utf-8") as f:
    json.dump({"ui_lang": "it", "theme": "light"}, f)

try:
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk, Gdk, GLib
except Exception as exc:                      # pragma: no cover
    print(f"GTK 4 non disponibile, test saltati: {exc}")
    sys.exit(0)

from ruscawriter import editor as rw_editor
from ruscawriter.model import Project, ESSAY_SCHEME_ORDER, KIND_ESSAY

PASSED = 0
FAILED = 0


def check(name, cond):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print(f"  ok  {name}")
    else:
        FAILED += 1
        print(f"  FAIL {name}")


def pump(ms=150):
    ctx = GLib.MainContext.default()
    fine = GLib.get_monotonic_time() + ms * 1000
    while GLib.get_monotonic_time() < fine:
        ctx.iteration(False)


def new_project(win, title, kind_index, scheme=None):
    """Apre «Nuovo progetto», sceglie tipo e schema e conferma."""
    win._new_project_dialog()
    pump()
    entry, kind_dd, scheme_dd = win._new_dialog_widgets
    entry.set_text(title)
    kind_dd.set_selected(kind_index)
    if scheme is not None:
        scheme_dd.set_selected(ESSAY_SCHEME_ORDER.index(scheme))
    pump(30)
    win._new_dialog.emit("response", "ok")
    win._new_dialog.force_close()
    pump()


import json as _json


class FakeEngine:
    """Un llama-server finto: risponde con il JSON preparato dal test."""
    instances = []

    def __init__(self):
        self.state = "stopped"
        self.started = 0
        self.stopped = 0
        self.bodies = []
        self.reply = "{}"
        self.fail = None
        FakeEngine.instances.append(self)

    @property
    def running(self):
        return self.state == "ready"

    def start(self, model, args, gpu=True):
        if self.fail is not None:
            raise self.fail
        self.started += 1
        self.args = args
        self.state = "ready"

    def wait_ready(self, stop=None):
        return self.state == "ready"

    def chat_stream(self, body, stop):
        self.bodies.append(body)
        yield self.reply, ""

    def chat(self, body):
        self.bodies.append(body)
        return self.reply

    def cancel(self):
        pass

    def stop(self, wait=False):
        self.stopped += 1
        self.state = "stopped"


class Err(Exception):
    def __init__(self, key):
        super().__init__(key)
        self.key = key
        self.detail = ""


def text_of(win):
    buf = win.text_buffer
    return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)


def page_visible(win):
    return win.right_stack.get_page(win.right_stack.get_child_by_name("editor_ai")).get_visible()


def run_checks(win, app):
    win._ed_sync = True
    model = os.path.join(TMP, "modello-finto.gguf")
    open(model, "wb").write(b"GGUF")
    win._ed_models_override = lambda: [model]
    engines = []
    win._ed_engine_factory = lambda: engines.append(FakeEngine()) or engines[-1]

    print("\n== Nessun modello (predefinito) ==")
    new_project(win, "Il cielo", 1, "argument")
    p = win.project
    check("senza modello la pagina Editor non c'è", not page_visible(win))
    check("e nessun motore è stato creato", engines == [])
    act = win.lookup_action("preferences")
    check("le Preferenze ci sono (Ctrl+,)", act is not None)
    act.activate(None)
    pump()
    combo, gpu, models = win._prefs_widgets
    check("«Nessun modello» è la scelta predefinita", combo.get_selected() == 0)
    check("la scheda grafica è spenta all'inizio", not gpu.get_active())

    print("\n== Scegliere un modello ==")
    combo.set_selected(1)
    pump()
    win._prefs_dialog.force_close()
    pump()
    check("il modello scelto si ricorda", win.settings.get("editor_model") == model)
    check("compare la pagina Editor", page_visible(win))
    check("il motore non parte finché non si chiede qualcosa", engines == [])
    check("nel saggio c'è anche l'obiezione", win.ed_buttons["objection"].get_visible())
    win.lookup_action("review").activate(None)
    pump()
    minimo = win.right_panel.measure(Gtk.Orientation.HORIZONTAL, -1)[0]
    check(f"con tutte le pagine la colonna di destra resta stretta ({minimo} px)",
          minimo <= 320)
    tips = []
    c = win.right_switcher.get_first_child()
    while c is not None:
        tips.append(c.get_tooltip_text())
        c = c.get_next_sibling()
    check("le icone hanno il nome della pagina come suggerimento",
          tips == ["Scheda", "Fonti", "Note", "Revisione", "Editor"])
    check("e il nome della pagina aperta è scritto accanto",
          win.lbl_right.get_visible()
          and win.lbl_right.get_text() == win.right_stack.get_page(
              win.right_stack.get_visible_child()).get_title())
    win.lookup_action("review").activate(None)
    pump()

    print("\n== Note dell'editor ==")
    c = [i for i, ch in enumerate(p.chapters) if not ch.is_cover]
    win._select_row(win._index_to_row(c[0]))
    pump()
    win.text_buffer.set_text("Il cielo è **blu** per la diffusione.[^1] Lo sanno tutti.\n\n"
                             "[^1]: Una nota.")
    pump()
    reply = {"notes": [
        {"quote": "Lo sanno tutti", "kind": "evidence", "question": "Davvero tutti? Su che cosa si basa?",
         "advice": "Togli «tutti» o porta un dato con la sua fonte."},
        {"quote": "Il cielo è blu", "kind": "clarity",
         "question": "Potresti scrivere: il cielo appare azzurro a mezzogiorno."},
        {"quote": "una frase che non c'è", "kind": "logic", "question": "Perché?"}]}
    eng_reply = _json.dumps(reply)
    win._ed_engine = None
    win._ed_engine_factory = (lambda: (engines.append(FakeEngine()), setattr(engines[-1], "reply", eng_reply), engines[-1])[2])
    win.ed_buttons["notes"].emit("clicked")
    pump()
    check("il motore parte alla prima richiesta, una volta", len(engines) == 1 and engines[0].started == 1)
    body = engines[0].bodies[0]
    sysmsg = body["messages"][0]["content"]
    check("il modello sa che non deve riscrivere", "Non riscrivi mai" in sysmsg)
    check("riceve il testo semplice, senza note né formattazione",
          "Il cielo è blu per la diffusione. Lo sanno tutti." in body["messages"][-1]["content"]
          and "**" not in body["messages"][-1]["content"])
    check("la lettura è guidata: regole da editor e note d'esempio",
          "REGOLE DA EDITOR" in sysmsg
          and any(m["role"] == "assistant" for m in body["messages"]))
    check("la risposta è vincolata a uno schema JSON",
          body["response_format"]["type"] == "json_schema")
    rows = win._ed_rows
    check("resta solo la nota valida", len(rows) == 1 and rows[0]._rw_note["quote"] == "Lo sanno tutti")
    check("e si dice quante sono state scartate",
          any(isinstance(w, Gtk.Label) and "scartate" in (w.get_label() or "")
              for w in iter_children(win.ed_results)))
    check("la nota dice anche come intervenire",
          rows[0]._rw_advice.get_label() == "→ Togli «tutti» o porta un dato con la sua fonte.")
    check("in testa quante note e su quale parte",
          any(isinstance(w, Gtk.Label) and (w.get_label() or "").startswith("Punti da guardare in")
              and w.get_label().endswith(": 1") for w in iter_children(win.ed_results)))
    rows[0]._rw_done.set_active(True)
    pump(30)
    check("«Fatto» attenua la nota e si può annullare",
          rows[0].has_css_class("rw-note-done") and rows[0]._rw_done.get_label() == "Da rivedere")
    rows[0]._rw_done.set_active(False)
    pump(30)
    check("e torna com'era", not rows[0].has_css_class("rw-note-done"))
    rows[0]._rw_goto()
    pump()
    buf = win.text_buffer
    s, e = buf.get_selection_bounds()
    check("un clic seleziona il passo citato", buf.get_text(s, e, True) == "Lo sanno tutti")
    check("il testo non è cambiato",
          text_of(win).startswith("Il cielo è **blu** per la diffusione.[^1] Lo sanno tutti."))

    print("\n== Giudizio sulla parte ==")
    engines[0].reply = _json.dumps({
        "strengths": ["La domanda iniziale coinvolge."],
        "priorities": [{"what": "«Lo sanno tutti» non è dimostrato.", "how": "Porta un dato o togli la frase."},
                       {"what": "Manca il perché.", "how": "Aggiungi una frase sul meccanismo prima del dato."}],
        "verdict": "Buon inizio, ma va documentato."})
    win.ed_buttons["assessment"].emit("clicked")
    pump()
    check("il giudizio ha punti di forza e priorità in ordine",
          [r.get_title() for r in win._ed_rows] == [
              "La domanda iniziale coinvolge.", "«Lo sanno tutti» non è dimostrato.",
              "Manca il perché."])
    check("ogni priorità dice come intervenire",
          win._ed_rows[1].get_subtitle() == "→ Porta un dato o togli la frase.")
    check("e la frase d'insieme",
          any(isinstance(w, Gtk.Label) and w.get_label() == "Buon inizio, ma va documentato."
              for w in iter_children(win.ed_results)))
    check("il testo non è cambiato neanche ora",
          text_of(win).startswith("Il cielo è **blu** per la diffusione.[^1] Lo sanno tutti."))

    print("\n== Riassunto inverso, domande, obiezione ==")
    win.text_buffer.set_text("Primo paragrafo. Altro.\n\nSecondo paragrafo.")
    pump()
    engines[0].reply = _json.dumps({"items": ["Dice che c'è un primo paragrafo.", "Dice il secondo."]})
    win.ed_buttons["summaries"].emit("clicked")
    pump()
    check("una riga per paragrafo", len(win._ed_rows) == 2)
    check("il motore già acceso si riusa", len(engines) == 1 and engines[0].started == 1)
    win._ed_rows[1].emit("activated")
    pump()
    it = buf.get_iter_at_mark(buf.get_insert())
    check("un clic porta al paragrafo", it.get_line() == 2)
    engines[0].reply = _json.dumps({"items": ["Che cosa significa diffusione?",
                                              "Ecco una versione migliore: il cielo è azzurro.",
                                              "Quali fonti?"]})
    win.ed_buttons["questions"].emit("clicked")
    pump()
    check("le domande, senza quelle che propongono testo", len(win._ed_rows) == 2)
    p.set_essay_field("thesis", "Il cielo è blu per la diffusione della luce.")
    engines[0].reply = _json.dumps({"items": ["Obiezione.", "Perché è forte.", "Che cosa mostrare."]})
    win.ed_buttons["objection"].emit("clicked")
    pump()
    check("l'obiezione in tre voci", len(win._ed_rows) == 3)
    check("il saggio intero arriva al modello, con la tesi",
          "Tesi dichiarata" in engines[0].bodies[-1]["messages"][1]["content"])

    print("\n== Errori e cambio di modello ==")
    win.lookup_action("preferences").activate(None)
    pump()
    combo, gpu, models = win._prefs_widgets
    gpu.set_active(True)
    pump()
    check("cambiare la scheda grafica ferma il motore", engines[0].stopped == 1)
    win._ed_engine_factory = lambda: (engines.append(FakeEngine()),
                                      setattr(engines[-1], "fail", Err("err_no_engine")),
                                      engines[-1])[2]
    win._prefs_dialog.force_close()
    pump()
    win.ed_buttons["questions"].emit("clicked")
    pump()
    check("senza motore installato, un messaggio chiaro",
          win.ed_status.get_text() == "Il motore ruscallama-engine non è installato.")
    check("e i pulsanti restano usabili", win.ed_buttons["questions"].get_sensitive())
    win.lookup_action("preferences").activate(None)
    pump()
    combo, gpu, models = win._prefs_widgets
    combo.set_selected(0)
    pump()
    win._prefs_dialog.force_close()
    pump()
    check("con «Nessun modello» la pagina sparisce", not page_visible(win))
    check("e il modello non si ricorda più", not win.settings.get("editor_model"))

    print("\n== Libro ==")
    win._dirty = False
    new_project(win, "Libro", 0)
    win.settings["editor_model"] = model
    win._ed_sync_page()
    check("nel libro niente obiezione alla tesi", not win.ed_buttons["objection"].get_visible())
    win.settings["editor_model"] = ""
    win._ed_sync_page()


def iter_children(box):
    child = box.get_first_child()
    while child is not None:
        yield child
        child = child.get_next_sibling()


def main():
    app = rw_editor.RuscaWriterApp()

    def on_activate(_app):
        def go():
            win = app.win
            for t in Gtk.Window.list_toplevels():
                if t is not win and t.get_visible():
                    t.destroy()            # finestra di benvenuto
            try:
                run_checks(win, app)
            except Exception:
                import traceback
                traceback.print_exc()
                check("nessuna eccezione", False)
            finally:
                win._dirty = False
                app.quit()
            return False
        GLib.timeout_add(800, go)

    app.connect("activate", on_activate)
    app.run(None)
    shutil.rmtree(TMP, ignore_errors=True)
    print("\n" + "=" * 50)
    print(f"RISULTATO: {PASSED} superati, {FAILED} falliti")
    print("=" * 50)
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
