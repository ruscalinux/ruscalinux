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
EN: GUI tests for the Outline (Ctrl+Shift+L): one list per part with the
    first sentence of each block, moving blocks with Alt+Up/Down and by
    dropping them (footnotes go along), undo from the notification, a new
    topic sentence, Enter to open a block in the editor, and the formatting
    commands switched off while the outline is shown. They open the real
    window.
IT: Test dell'interfaccia per la Scaletta (Ctrl+Maiusc+L): un elenco per
    parte con la prima frase di ogni blocco, gli spostamenti con Alt+Su/Giù
    e trascinando (le note seguono), l'annullamento dalla notifica, una
    frase-tema nuova, Invio per aprire un blocco nell'editor, e i comandi di
    formattazione spenti mentre si guarda la scaletta. Aprono la finestra
    vera.

Serve GTK 4 e uno schermo. Senza schermo si usa Xvfb:
    xvfb-run -a python3 tests/test_outline_gui.py
"""
import os
import sys
import json
import shutil
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

TMP = tempfile.mkdtemp(prefix="rw-outline-")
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


def firsts(win, ci):
    rows = sorted((k[1], r) for k, r in win._outline_rows.items() if k[0] == ci)
    return [r._rw_first for _b, r in rows]


def press_alt(win, row, keyval):
    ctl = [c for c in row.observe_controllers() if isinstance(c, Gtk.EventControllerKey)][0]
    return win._outline_key(ctl, keyval, 0, Gdk.ModifierType.ALT_MASK, row)


def run_checks(win, app):
    print("\n== La scaletta di un saggio ==")
    new_project(win, "Il cielo", 1, "argument")
    p = win.project
    c = [i for i, ch in enumerate(p.chapters) if not ch.is_cover]
    p.chapters[c[0]].text = ("Il cielo è blu. Lo vediamo ogni giorno.\n\n"
                             "Ma perché?[^1] Proviamo a capirlo.\n\n"
                             "[^1]: Una nota della prima parte.")
    p.chapters[c[1]].text = "## Rayleigh\n\nLa luce diffusa cresce. Molto."
    win.current = None
    win._refresh_chapter_list(c[0])
    pump()
    act = win.lookup_action("outline")
    check("l'azione «Scaletta» c'è", act is not None)
    act.activate(None)
    pump()
    check("si vede la scaletta", win.center_stack.get_visible_child_name() == "outline")
    check("i comandi di formattazione si spengono",
          not win.lookup_action("fmt_bold").get_enabled())
    check("un elenco per ogni parte",
          len(win._outline_entries) == len(c))
    check("la prima frase di ogni paragrafo",
          firsts(win, c[0]) == ["Il cielo è blu.", "Ma perché?"])
    check("i titoli delle sezioni", firsts(win, c[1])[0] == "Rayleigh")
    signs = [getattr(win._outline_rows[(c[0], b)], "_rw_sign", None) for b in range(2)]
    check("segnaletica: «Ma» apre con un contrasto, il primo paragrafo con niente",
          signs == [None, "contrast"])
    lbl = win._outline_rows[(c[0], 1)].get_child().get_last_child().get_prev_sibling()
    check("segnaletica: il nome della funzione resta scritto, con il suo colore",
          lbl.get_label() == "contrasto" and lbl.has_css_class("warning"))

    print("\n== Spostare ==")
    row = win._outline_rows[(c[0], 0)]
    check("Alt+Giù sposta il paragrafo", press_alt(win, row, Gdk.KEY_Down))
    pump()
    check("nella stessa parte",
          p.chapters[c[0]].text.startswith("Ma perché?[^1]")
          and "[^1]: Una nota" in p.chapters[c[0]].text)
    check("il progetto è da salvare", win._dirty)
    check("il testo aperto nell'editor segue",
          text_of(win).startswith("Ma perché?"))
    win._last_outline_toast.emit("button-clicked")
    pump()
    check("«Annulla» nella notifica lo rimette a posto",
          p.chapters[c[0]].text.startswith("Il cielo è blu."))

    win._outline_drop(f"{c[0]}:1", c[1], 1)
    pump(300)
    check("trascinato in un'altra parte, prima del blocco scelto",
          firsts(win, c[1]) == ["Rayleigh", "Ma perché?", "La luce diffusa cresce."])
    check("la nota lo segue",
          "[^1]: Una nota della prima parte." in p.chapters[c[1]].text
          and "[^1]" not in p.chapters[c[0]].text)
    row = win._outline_rows[(c[1], 1)]
    press_alt(win, row, Gdk.KEY_Up)
    press_alt(win, win._outline_rows[(c[1], 0)], Gdk.KEY_Up)
    pump()
    check("Alt+Su dal primo blocco va in fondo alla parte prima",
          firsts(win, c[0]) == ["Il cielo è blu.", "Ma perché?"]
          and "[^1]: Una nota" in p.chapters[c[0]].text)

    print("\n== Frase-tema nuova ==")
    entry = win._outline_entries[c[3]]
    entry.set_text("L'obiezione più forte è che il viola è più corto.")
    entry.emit("activate")
    pump()
    check("si aggiunge in fondo alla parte",
          p.chapters[c[3]].text == "L'obiezione più forte è che il viola è più corto.")
    check("e compare nella scaletta",
          firsts(win, c[3]) == ["L'obiezione più forte è che il viola è più corto."])
    check("la casella si svuota", entry.get_text() == "")

    print("\n== Aprire un blocco ==")
    win._outline_open(c[0], 1)
    pump()
    check("Invio torna all'editor", win.center_stack.get_visible_child_name() == "editor")
    check("sulla parte giusta", win.current is p.chapters[c[0]])
    buf = win.text_buffer
    it = buf.get_iter_at_mark(buf.get_insert())
    check("con il cursore all'inizio del paragrafo", it.get_line() == 2)
    check("la formattazione si riaccende", win.lookup_action("fmt_bold").get_enabled())

    print("\n== Scaletta e anteprima ==")
    act.activate(None)
    pump()
    win.lookup_action("preview").activate(None)
    pump()
    check("l'anteprima chiude la scaletta",
          win.center_stack.get_visible_child_name() == "preview"
          and not win._outline_mode)
    win.lookup_action("preview").activate(None)
    pump()

    print("\n== Anche per i libri ==")
    win._dirty = False
    new_project(win, "Libro", 0)
    win.lookup_action("add").activate(None)
    pump()
    win.text_buffer.set_text("Primo capitolo. Comincia così.")
    pump()
    act.activate(None)
    pump()
    check("la scaletta mostra i capitoli",
          firsts(win, 1) == ["Primo capitolo."])
    act.activate(None)
    pump()
    check("Ctrl+Maiusc+L di nuovo torna a scrivere",
          win.center_stack.get_visible_child_name() == "editor")


def text_of(win):
    buf = win.text_buffer
    return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)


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
