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
EN: GUI tests for the Review (F7): switching it on and off, the Review page
    with the findings grouped, the underlines in the open part, a click that
    takes you to the spot, "Ignore" remembered by the project, and the
    analysis that runs again after typing. They open the real window.
IT: Test dell'interfaccia per la Revisione (F7): accenderla e spegnerla, la
    pagina Revisione con le segnalazioni raggruppate, le sottolineature
    nella parte aperta, il clic che porta al punto, «Ignora» ricordato dal
    progetto, e l'analisi che riparte dopo aver scritto. Aprono la finestra
    vera.

Serve GTK 4 e uno schermo. Senza schermo si usa Xvfb:
    xvfb-run -a python3 tests/test_review_gui.py
"""
import os
import sys
import json
import shutil
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

TMP = tempfile.mkdtemp(prefix="rw-review-")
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


def text_of(win):
    buf = win.text_buffer
    return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)


def marks(win):
    tag = getattr(win, "_review_text_tag", None)
    if tag is None:
        return []
    out = []
    it = win.text_buffer.get_start_iter()
    while True:
        if it.starts_tag(tag):
            end = it.copy()
            end.forward_to_tag_toggle(tag)
            out.append(win.text_buffer.get_text(it, end, True))
        if not it.forward_to_tag_toggle(tag):
            break
    return out


def kinds(win):
    return [f["kind"] for f in (win._review_result or {}).get("findings", [])]


def run_checks(win, app):
    win._review_sync = True
    print("\n== Revisione di un saggio ==")
    new_project(win, "Il cielo", 1, "argument")
    p = win.project
    win.sheet_thesis.get_buffer().set_text("Il cielo è blu per la diffusione della luce.")
    pump(30)
    c = [i for i, ch in enumerate(p.chapters) if not ch.is_cover]
    p.chapters[c[0]].text = ("Il cielo è blu per la diffusione della luce, lo sappiamo.\n\n"
                             "Il 72% degli italiani non lo sa spiegare.")
    p.chapters[c[1]].text = "In conclusione, è dimostrato che la luce si diffonde."
    p.chapters[c[2]].text = " ".join(["La luce del Sole attraversa l'aria e si diffonde."] * 12)
    win.current = None
    win._refresh_chapter_list(c[0])
    pump()
    check("all'inizio nessuna segnalazione e nessuna pagina Revisione",
          not win.right_stack.get_page(win.right_stack.get_child_by_name("review")).get_visible())
    win.lookup_action("review").activate(None)
    pump()
    check("F7 accende la Revisione", win._review_on and win.review_button.get_active())
    check("e mostra la sua pagina",
          win.right_stack.get_visible_child_name() == "review")
    k = kinds(win)
    check("dati senza fonte", "data_no_source" in k)
    check("affermazione assoluta", "absolute" in k)
    check("conclusione annunciata troppo presto", "early_conclusion" in k)
    check("nessuna obiezione nello schema argomentativo", "no_objection" in k)
    check("le segnalazioni sono raggruppate per categoria",
          len(win._review_rows) == len(k))
    check("le sottolineature nella parte aperta", any("72%" in m for m in marks(win)))
    check("il riepilogo dice quante sono e la leggibilità",
          win.review_summary.get_text().startswith(f"Segnalazioni: {len(k)}")
          and "Gulpease" in win.review_summary.get_text())

    print("\n== Rilettura finale ==")
    rows = {r._rw_check["id"]: r for r in win._checklist_rows}
    check("la lista di controllo c'è, con le voci del saggio argomentativo",
          {"thesis", "support", "objection", "conclusion", "sources", "length", "aloud"} == set(rows))
    check("la Revisione segna le voci che sa controllare",
          rows["objection"]._rw_check["auto"] is False and rows["sources"]._rw_check["auto"] is False
          and rows["support"]._rw_check["auto"] is None)
    check("all'inizio nessuna voce spuntata", not p.meta.get("checklist"))
    win.lang = "it"
    check("la leggibilità con la virgola in italiano",
          "," in win.review_summary.get_text().split("leggibilità")[-1])
    win._dirty = False
    rows["aloud"].activate()
    pump(30)
    check("spuntare una voce la salva nel progetto",
          p.meta.get("checklist") == ["aloud"] and win._dirty)
    win._run_review()
    pump()
    check("e resta spuntata dopo una nuova analisi",
          any(r._rw_check["id"] == "aloud" and r._rw_check["done"] for r in win._checklist_rows))

    print("\n== Andare al punto ==")
    row = next(r for r in win._review_rows if r._rw_finding["kind"] == "absolute")
    row.emit("activated")
    pump()
    check("il clic apre la parte giusta", win.current is p.chapters[c[1]])
    buf = win.text_buffer
    s, e = buf.get_selection_bounds()
    check("e seleziona il punto", buf.get_text(s, e, True) == "è dimostrato che")

    print("\n== Ignora ==")
    fid = row._rw_finding["id"]
    btn = [w for w in [row.get_first_child()] if w]  # la riga esiste
    win._review_ignore(fid)
    pump()
    check("la segnalazione ignorata sparisce", "absolute" not in kinds(win))
    check("e il progetto se la ricorda", fid in p.meta.get("review_ignored", []))
    win._run_review()
    pump()
    check("anche dopo una nuova analisi", "absolute" not in kinds(win))
    check("il conteggio delle ignorate", win._review_result["ignored"] == 1)
    win._review_unignore()
    pump()
    check("«Mostra di nuovo» le riporta", "absolute" in kinds(win))

    print("\n== Scrivendo ==")
    win._select_row(win._index_to_row(c[0]))
    pump()
    buf = win.text_buffer
    buf.insert(buf.get_end_iter(), " [@x]")
    pump(30)
    check("scrivendo le sottolineature spariscono subito", marks(win) == [])
    win._review_timer and GLib.source_remove(win._review_timer)
    win._review_timer = 0
    win._run_review()
    pump()
    check("e tornano con la nuova analisi", marks(win) != [])

    print("\n== Spegnere ==")
    win.lookup_action("review").activate(None)
    pump()
    check("F7 di nuovo la spegne",
          not win._review_on and not win.review_button.get_active()
          and not win.right_stack.get_page(win.right_stack.get_child_by_name("review")).get_visible())
    check("niente sottolineature mentre si scrive", marks(win) == [])
    check("si torna alla pagina di prima", win.right_stack.get_visible_child_name() == "sheet")

    print("\n== Anche per i libri, in inglese ==")
    win._dirty = False
    new_project(win, "Book", 0)
    win.lookup_action("add").activate(None)
    pump()
    win.project.meta["spell_lang"] = "en"
    win.text_buffer.set_text("Science says that the sky is blue. Everyone knows it.")
    pump()
    win.lookup_action("review").activate(None)
    pump()
    check("controlli in inglese", "absolute" in kinds(win))
    check("nessuna struttura da saggio nel libro",
          not any(k in kinds(win) for k in ("no_objection", "thesis_missing_intro")))
    check("nel libro niente lista di controllo", win._checklist_rows == [])
    win.lookup_action("review").activate(None)
    pump()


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
