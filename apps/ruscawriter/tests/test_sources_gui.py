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
EN: GUI tests for sources and citations: the "Sources" page in books and
    essays, adding and changing a source (its key follows in the text),
    deleting with undo, the "Cite" command that writes [@key, p. 12] at the
    cursor, the style and the bibliography switch, and the preview showing
    the notes. They open the real window.
IT: Test dell'interfaccia per fonti e citazioni: la pagina «Fonti» in libri
    e saggi, aggiungere e cambiare una fonte (la chiave cambia anche nel
    testo), eliminare con annullamento, il comando «Cita» che scrive
    [@chiave, p. 12] al cursore, lo stile e la bibliografia, e l'anteprima
    con le note. Aprono la finestra vera.

Serve GTK 4 e uno schermo. Senza schermo si usa Xvfb:
    xvfb-run -a python3 tests/test_sources_gui.py
"""
import os
import sys
import json
import shutil
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

TMP = tempfile.mkdtemp(prefix="rw-sources-")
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


def fill_source(win, **fields):
    for k, v in fields.items():
        win._source_dialog_entries[k].set_text(v)
    win._source_dialog.emit("response", "ok")
    win._source_dialog.force_close()
    pump()


def text_of(win):
    buf = win.text_buffer
    return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)


def preview_text(win):
    b = win.preview_buffer
    return b.get_text(b.get_start_iter(), b.get_end_iter(), True)


def run_checks(win, app):
    print("\n== Fonti in un libro ==")
    new_project(win, "Libro", 0)
    win.lookup_action("add").activate(None)
    pump()
    sources = win.right_stack.get_child_by_name("sources")
    check("la pagina Fonti c'è anche nel libro",
          win.right_stack.get_page(sources).get_visible() and win.right_switcher.get_visible())
    check("all'inizio nessuna fonte", win.project.sources == [])
    win.sources_add_button.emit("clicked")
    pump()
    fill_source(win, authors="Bohren, Craig F.", title="Clouds in a Glass of Beer",
                publisher="Wiley", place="New York", year="1987")
    check("la fonte è salvata, con la sua chiave",
          [s["key"] for s in win.project.sources] == ["bohren1987"])
    check("e compare nell'elenco", "bohren1987" in win._source_rows)
    check("il progetto è da salvare", win._dirty)

    print("\n== Cita ==")
    win.text_buffer.set_text("Le nuvole sono bianche")
    pump()
    buf = win.text_buffer
    buf.place_cursor(buf.get_end_iter())
    act = win.lookup_action("fmt_cite")
    check("l'azione «Cita» c'è", act is not None and act.get_enabled())
    act.activate(None)
    pump()
    dd, pages = win._cite_widgets
    pages.set_text("12")
    win._cite_dialog.emit("response", "ok")
    win._cite_dialog.force_close()
    pump()
    check("scrive la citazione al cursore",
          text_of(win) == "Le nuvole sono bianche [@bohren1987, 12]")
    check("l'elenco conta la citazione",
          "citazioni: 1" in win._source_rows["bohren1987"].get_subtitle())
    buf.undo()
    pump()
    check("Ctrl+Z la toglie in un passo", text_of(win) == "Le nuvole sono bianche")
    buf.redo()
    pump()

    print("\n== Anteprima, stile, bibliografia ==")
    win.lookup_action("preview").activate(None)
    pump()
    pv = preview_text(win)
    check("in anteprima la citazione è una nota completa",
          "[1]" in pv and "Craig F. Bohren, Clouds in a Glass of Beer, Wiley, New York 1987, p. 12." in pv)
    check("la formattazione è spenta in anteprima", not act.get_enabled())
    win.cite_style.set_selected(1)
    pump()
    pv = preview_text(win)
    check("stile autore-anno", "(Bohren 1987, p. 12)" in pv)
    check("lo stile si salva nel progetto", win.project.citations["style"] == "author-year")
    win.lookup_action("preview_all").activate(None)
    pump()
    pv = preview_text(win)
    check("l'anteprima di tutto il libro finisce con la bibliografia",
          "Bibliografia" in pv and "Bohren, Craig F. (1987)." in pv)
    win.cite_bib.set_active(False)
    pump()
    check("senza bibliografia", "Bibliografia" not in preview_text(win))
    win.cite_bib.set_active(True)
    win.lookup_action("preview_all").activate(None)
    pump()

    print("\n== Cambiare la chiave ==")
    win._edit_source_dialog("bohren1987")
    pump()
    fill_source(win, key="bohren")
    check("la chiave nuova nella fonte",
          [s["key"] for s in win.project.sources] == ["bohren"])
    check("e nel testo", text_of(win) == "Le nuvole sono bianche [@bohren, 12]")

    print("\n== Eliminare ==")
    win.sources_add_button.emit("clicked")
    pump()
    fill_source(win, authors="Rayleigh, Lord", title="On the light from the sky",
                container="Philosophical Magazine", year="1871")
    check("due fonti", len(win.project.sources) == 2)
    win._delete_source("rayleigh1871")
    pump()
    check("una fonte mai citata si elimina subito", len(win.project.sources) == 1)
    win._last_source_toast.emit("button-clicked")
    pump()
    check("«Annulla» la rimette", len(win.project.sources) == 2)

    print("\n== Cita senza fonti, in un saggio ==")
    win._dirty = False
    new_project(win, "Saggio", 1, "free")
    win.lookup_action("fmt_cite").activate(None)
    pump()
    check("un progetto nuovo non eredita le fonti", win.project.sources == [])
    check("senza fonti «Cita» apre il dialogo della fonte",
          getattr(win, "_source_dialog", None) is not None)
    fill_source(win, authors="Tyndall, John", title="On the blue colour of the sky",
                year="1869")
    check("e poi la cita", text_of(win) == "[@tyndall1869]")
    check("nel saggio ci sono Scheda, Fonti e Note",
          win.right_stack.get_page(win.right_stack.get_child_by_name("sheet")).get_visible())
    win._commit_current()
    md = os.path.join(TMP, "s.md")
    win.project.export_markdown(md)
    out = open(md, encoding="utf-8").read()
    check("l'export Markdown ha la nota e la bibliografia",
          "[^1]: John Tyndall, *On the blue colour of the sky*, 1869." in out
          and "\n# Bibliografia\n" in out and "[@tyndall1869]" not in out
          and out.index("[^1]: John Tyndall") < out.index("# Bibliografia"))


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
