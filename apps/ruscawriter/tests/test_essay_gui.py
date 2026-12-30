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
EN: GUI tests for short essays: the "New project" dialog with kind and
    scheme, the essay sheet, the strip with thesis, purpose and guide
    questions, the word counts against the targets, saving and reopening,
    and going back to a book. They open the real window.
IT: Test dell'interfaccia per i saggi brevi: il dialogo «Nuovo progetto»
    con tipo e schema, la scheda del saggio, la striscia con tesi, scopo e
    domande guida, i conteggi rispetto agli obiettivi, salvataggio e
    riapertura, e il ritorno al libro. Aprono la finestra vera.

Serve GTK 4 e uno schermo. Senza schermo si usa Xvfb:
    xvfb-run -a python3 tests/test_essay_gui.py
"""
import os
import sys
import json
import shutil
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

TMP = tempfile.mkdtemp(prefix="rw-essay-")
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
    from gi.repository import Gtk, GLib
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


def run_checks(win, app):
    print("\n== Nuovo progetto: saggio breve ==")
    win._new_project_dialog()
    pump()
    entry, kind_dd, scheme_dd = win._new_dialog_widgets
    scheme_row = scheme_dd.get_parent()
    check("con «Libro» lo schema non si vede", not scheme_row.get_visible())
    kind_dd.set_selected(1)
    pump(30)
    check("con «Saggio breve» lo schema si vede", scheme_row.get_visible())
    win._new_dialog.force_close()
    pump()

    new_project(win, "Perché il cielo è blu", 1, "argument")
    p = win.project
    check("il progetto è un saggio", p.is_essay())
    names = [c.custom_title for c in p.chapters if not c.is_cover]
    check("le parti dello schema argomentativo, in italiano",
          names == ["Introduzione e tesi", "Primo argomento", "Secondo argomento",
                    "Obiezione e risposta", "Conclusione"])
    check("ogni parte ha il suo scopo",
          all(c.purpose for c in p.chapters if not c.is_cover))
    check("si apre sulla prima parte", win.current is p.chapters[1])
    check("la colonna di sinistra si chiama «Parti»",
          win.lbl_left.get_text() == "Parti")
    check("a destra la scheda, con il selettore Scheda/Note",
          win.right_switcher.get_visible()
          and win.right_stack.get_visible_child_name() == "sheet")
    check("il titolo del saggio è nella scheda",
          win.sheet_title.get_text() == "Perché il cielo è blu")

    print("\n== Striscia: tesi, scopo, domande guida ==")
    check("la striscia è aperta", win.essay_strip.get_reveal_child())
    check("senza tesi invita a scriverla",
          win.strip_thesis.get_text() == "Tesi: scrivila nella Scheda")
    check("lo scopo della parte",
          win.strip_purpose.get_text().startswith("Scopo: Presentare il problema"))
    check("le domande guida, finché la parte è vuota",
          win.strip_questions.get_visible()
          and "Qual è la tua tesi, in una frase?" in win.strip_questions.get_text())

    buf = win.sheet_thesis.get_buffer()
    buf.set_text("La luce blu si diffonde più delle altre.")
    pump(30)
    check("la tesi scritta nella scheda va nel progetto",
          p.essay["thesis"] == "La luce blu si diffonde più delle altre.")
    check("e nella striscia",
          win.strip_thesis.get_text() == "Tesi: La luce blu si diffonde più delle altre.")
    check("cambiare la scheda segna il progetto da salvare", win._dirty)
    check("la tesi non entra nel testo", win.current.text == "")

    win.text_buffer.set_text("Guardiamo il cielo a mezzogiorno.")
    pump(30)
    check("guida compatta",not win.strip_expander.get_expanded())
    win.strip_expander.set_expanded(True)
    check("domande consultabili anche durante la stesura",win.strip_questions.get_visible())

    win.sheet_purpose.set_text("Dire perché il cielo non è viola")
    pump(30)
    check("lo scopo cambiato va nella parte",
          win.current.purpose == "Dire perché il cielo non è viola")
    check("e nella striscia",
          win.strip_purpose.get_text() == "Scopo: Dire perché il cielo non è viola")

    print("\n== Conteggi e obiettivi ==")
    win.sheet_part_target.set_value(300)
    win.sheet_target.set_value(2000)
    pump(30)
    check("parole della parte rispetto all'obiettivo",
          win.wordcount_label.get_text() == "Parte: 5 di 300 parole")
    check("parole del saggio rispetto all'obiettivo",
          win.totalcount_label.get_text() == "Saggio: 5 di 2000 parole")
    check("la barra in basso mostra l'avanzamento verso l'obiettivo",
          win.goal_bar.get_visible() and abs(win.goal_bar.get_fraction() - 5 / 2000) < 1e-6)
    ci = win.project.chapters.index(win.current)
    bar = win._part_bars.get(win._index_to_row(ci))
    check("e l'elenco delle parti quella della parte",
          bar is not None and bar.get_visible() and abs(bar.get_fraction() - 5 / 300) < 1e-6)
    check("le parti senza obiettivo non hanno barra",
          not any(b.get_visible() for r, b in win._part_bars.items()
                  if r != win._index_to_row(ci)))
    check("il foglio ha i colori della tavolozza", win.text_view.sheet_colors is not None)
    dark_before = [c.to_string() for c in win.text_view.sheet_colors]
    win.on_toggle_dark()
    pump(30)
    check("e cambiano con il modo scuro",
          [c.to_string() for c in win.text_view.sheet_colors] != dark_before)
    win.on_toggle_dark()
    pump(30)

    print("\n== Cambio di parte ==")
    win._select_row(3)
    pump()
    check("la scheda mostra lo scopo dell'altra parte",
          win.sheet_purpose.get_text() == "Affrontare la critica più forte alla tesi")
    check("e il suo obiettivo (nessuno)", int(win.sheet_part_target.get_value()) == 0)
    check("tornano le domande guida della parte vuota",
          "Qual è la critica più forte alla tua tesi?" in win.strip_questions.get_text())

    print("\n== Salva e riapri ==")
    path = os.path.join(TMP, "saggio.rwr")
    win._commit_current()
    p.save(path)
    q = Project()
    q.load(path)
    check("riaperto è ancora un saggio, con tesi e obiettivi",
          q.is_essay() and q.essay["thesis"].startswith("La luce blu")
          and q.essay["target_words"] == 2000 and q.chapters[1].target_words == 300)
    win._dirty = False
    win._do_open_finish(path, path)
    pump()
    check("la finestra si rimette in modalità saggio",
          win.right_switcher.get_visible() and win.lbl_left.get_text() == "Parti")
    check("la scheda riletta dal file",
          win.sheet_thesis.get_buffer().get_text(
              *win.sheet_thesis.get_buffer().get_bounds(), True)
          .startswith("La luce blu"))

    print("\n== Nascondere la striscia ==")
    win.strip_close.emit("clicked")
    pump(30)
    check("la crocetta chiude la striscia",
          not win.essay_strip.get_reveal_child()
          and win.settings.get("essay_strip") is False)
    win.sheet_strip.set_active(True)
    pump(30)
    check("l'interruttore della scheda la riapre", win.essay_strip.get_reveal_child())

    print("\n== Di nuovo un libro ==")
    win._dirty = False
    new_project(win, "Un libro", 0)
    check("il progetto è un libro", not win.project.is_essay())
    sheet = win.right_stack.get_page(win.right_stack.get_child_by_name("sheet"))
    check("niente scheda né striscia (restano Fonti e Note)",
          not sheet.get_visible()
          and win.right_stack.get_visible_child_name() == "notes"
          and not win.essay_strip.get_reveal_child())
    check("la colonna di sinistra torna «Capitoli»",
          win.lbl_left.get_text() == "Capitoli")
    check("il libro non eredita tipo e scheda del saggio",
          "essay" not in win.project.meta and win.project.meta.get("kind") != KIND_ESSAY)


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
