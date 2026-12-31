#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""EN: Essay coherence in the real window, with a fake engine.
IT: Coerenza del saggio nella finestra vera, con un motore finto.
    xvfb-run -a python3 tests/test_coherence_gui.py"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "src"), HERE]
TMP = tempfile.mkdtemp(prefix="rw-coerenza-")
for _k in ("CONFIG", "DATA", "CACHE"):
    os.environ[f"XDG_{_k}_HOME"] = os.path.join(TMP, _k.lower())
os.environ.setdefault("GSETTINGS_BACKEND", "memory")
for _var in ("LC_ALL", "LC_MESSAGES", "LANG"):
    os.environ[_var] = "it_IT.UTF-8"
os.environ["LANGUAGE"] = "it"
os.makedirs(os.path.join(TMP, "config", "ruscawriter"))
with open(os.path.join(TMP, "config", "ruscawriter", "settings.json"), "w") as f:
    json.dump({"ui_lang": "it", "theme": "light"}, f)
try:
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib, Gtk
except Exception as exc:                      # pragma: no cover
    print(f"GTK 4 non disponibile, test saltati: {exc}")
    sys.exit(0)

from ruscawriter import editor as rw_editor  # noqa: E402
from ruscawriter.model import KIND_BOOK, KIND_ESSAY, Project  # noqa: E402
from test_coherence import ALL, SAMPLE, Engine, finding  # noqa: E402

PASSED = FAILED = 0


def check(name, cond):
    global PASSED, FAILED
    PASSED, FAILED = PASSED + bool(cond), FAILED + (not cond)
    print(f"  {'ok ' if cond else 'FAIL'} {name}")


def pump(ms=150):
    ctx = GLib.MainContext.default()
    end = GLib.get_monotonic_time() + ms * 1000
    while GLib.get_monotonic_time() < end:
        ctx.iteration(False)


class Fake(Engine):
    state = "stopped"
    running = property(lambda self: self.state == "ready")

    def start(self, *_a):
        self.state = "ready"

    def wait_ready(self, _stop=None):
        return True

    def cancel(self):
        pass

    def stop(self, wait=False):
        self.state = "stopped"


def labels(widget):
    out = [widget.get_text()] if isinstance(widget, Gtk.Label) and widget.get_visible() else []
    child = widget.get_first_child()
    while child is not None:
        out += labels(child)
        child = child.get_next_sibling()
    return out


def selected(win):
    a, b = win.text_buffer.get_selection_bounds()
    return win.text_buffer.get_text(a, b, True)


def run_checks(win):
    win._ed_sync = True
    model = os.path.join(TMP, "finto.gguf")
    open(model, "wb").write(b"GGUF")

    def rows(n):
        return [finding(n[SAMPLE], n[ALL], priority="medium"),
                finding(n[ALL], kind="answer", field="question")] \
            if SAMPLE in n and ALL in n else []
    engine = Fake({SAMPLE: "evidence", ALL: "conclusion"}, rows)
    win._ed_engine_factory = lambda: engine
    win._ed_set_model(model)

    print("\n== Solo nel saggio ==")
    win._do_new("Un libro", KIND_BOOK)
    check("nel libro il comando non c'è", not win.ed_buttons["coherence"].get_visible())
    win._do_new("Un saggio", KIND_ESSAY, "argument")
    pump()
    check("nel saggio c'è", win.ed_buttons["coherence"].get_visible())
    win.right_stack.set_visible_child_name("editor_ai")
    win._ed_coherence()
    check("con le parti vuote non parte",
          win.ed_status.get_text() == win.t("coh_need") and not engine.bodies)

    print("\n== La verifica ==")
    parts = [ch for ch in win.project.chapters if not ch.is_cover]
    win.text_buffer.set_text("È la premessa. " + SAMPLE + ".")
    parts[-1].text = "Città e scuole. " + ALL + "."
    win.project.set_essay_field("question", "Che cosa leggono gli studenti?")
    win._essay_sheet_load()
    win._mark_clean()
    win._ed_coherence()
    pump()
    shown = " ".join(labels(win.ed_results))
    check("due rilievi, il più importante per primo", len(win._coh_cards) == 2
          and win._coh_cards[0]._rw_finding["field"] == "question")
    check("dice quali parti sono vuote e che manca la tesi",
          win.t("essay_thesis") in shown and win._chapter_title(parts[1]) in shown)
    check("mostra i due passi", SAMPLE in shown and ALL in shown)
    check("il progetto non risulta modificato", not win._dirty)

    print("\n== I collegamenti ==")
    sheet_card, pair_card = win._coh_cards
    first, second, save, skip = pair_card._rw_buttons
    second.emit("clicked")
    pump()
    check("secondo passo: ultima parte", win.current is parts[-1] and selected(win) == ALL)
    first.emit("clicked")
    pump()
    check("primo passo: prima parte", win.current is parts[0] and selected(win) == SAMPLE)
    sheet_card._rw_buttons[1].emit("clicked")
    pump()
    check("la Scheda si apre", win.right_stack.get_visible_child_name() == "sheet")

    print("\n== Conservare e ignorare ==")
    save.emit("clicked")
    notes = win.project._history["editorial.json"]
    saved = [r for rows_ in notes.values() for r in rows_]
    check("un'osservazione sola, con i due passi", len(saved) == 1
          and saved[0]["quote"] == SAMPLE and ALL in saved[0]["label"])
    check("ora il progetto è da salvare", win._dirty)
    pump(1000)
    check("conservare non invecchia i rilievi", not win._coh_stale and first.get_sensitive())
    check("già conservato", not save.get_sensitive())
    path = os.path.join(TMP, "saggio.rwr")
    win.project.save(path)
    again = Project()
    again.load(path)
    check("si ritrova alla riapertura", again._history["editorial.json"] == notes)
    md = os.path.join(TMP, "saggio.md")
    win.project.export_markdown(md)
    check("non finisce nell'export", saved[0]["label"] not in open(md, encoding="utf-8").read())
    sheet_card._rw_buttons[3].emit("clicked")
    check("ignorato", win._coh_cards == [pair_card])

    print("\n== Rilievi superati ==")
    end = win.text_buffer.get_end_iter()
    win.text_buffer.insert(end, " Aggiunta.")
    pump(1100)
    check("dopo una modifica i collegamenti si spengono",
          win._coh_stale and not first.get_sensitive() and win._coh_stale_label.get_visible())
    check("si può ancora ignorare", skip.get_sensitive())
    end = win.text_buffer.get_end_iter()
    start = win.text_buffer.get_iter_at_offset(end.get_offset() - len(" Aggiunta."))
    win.text_buffer.delete(start, end)
    pump(1100)
    check("annullata la modifica tornano", not win._coh_stale and first.get_sensitive()
          and not save.get_sensitive())
    win.project.set_essay_field("thesis", "Una tesi nuova")
    check("anche la Scheda conta", not win._coh_check())

    print("\n== Altre situazioni ==")
    win._ed_coherence()
    check("si ripete", not win._coh_stale and len(win._coh_cards) == 2)
    win._ed_ask("notes")
    check("le altre domande tolgono i rilievi", win._coh_signature is None and not win._coh_cards)
    win._ed_coherence()
    win._do_new("Altro", KIND_BOOK)
    pump()
    check("un altro progetto pulisce la pagina", not win._coh_cards
          and win.ed_results.get_first_child() is None)

    # il testo cambia durante la lettura: il risultato si scarta
    win._do_new("Terzo", KIND_ESSAY, "argument")
    pump()
    parts = [ch for ch in win.project.chapters if not ch.is_cover]
    win.text_buffer.set_text(SAMPLE + ".")
    parts[-1].text = ALL + "."
    plain = engine.findings

    def change(numbers):
        parts[-1].text += " Cambiato."
        return plain(numbers)
    engine.findings = change
    win._ed_coherence()
    check("testo cambiato durante la lettura", not win._coh_cards
          and win.ed_status.get_text() == win.t("st_text_changed"))

    def stop(numbers):
        win._ed_stop_event.set()
        return plain(numbers)
    engine.findings = stop
    win._ed_coherence()
    check("Ferma", win.ed_status.get_text() == win.t("ed_stopped") and not win._ed_busy)

    # come nell'uso vero: la lettura in un altro thread, la finestra libera
    engine.findings = plain
    win._ed_sync = False
    seen = []
    show = win._ed_show_status
    win._ed_show_status = lambda text, busy: (seen.append(text), show(text, busy))[1]
    win._ed_coherence()
    busy = win._ed_busy and win.ed_stop_button.get_visible()
    pump(800)
    del win._ed_show_status
    win._ed_sync = True
    check("in un altro thread, con l'avanzamento", busy and not win._ed_busy
          and len(win._coh_cards) == 1 and win.t("coh_compare", a=1, b=1) in seen)

    def fail(*_a):
        raise OSError("motore spento")
    engine.wait_ready = fail
    win._ed_coherence()
    check("un errore del motore si legge", "motore spento" in win.ed_status.get_text()
          and not win._ed_busy)


def main():
    app = rw_editor.RuscaWriterApp()

    def on_activate(_app):
        def go():
            for t in Gtk.Window.list_toplevels():
                if t is not app.win and t.get_visible():
                    t.destroy()
            try:
                run_checks(app.win)
            except Exception:
                import traceback
                traceback.print_exc()
                check("nessuna eccezione", False)
            finally:
                app.win._dirty = False
                app.quit()
            return False
        GLib.timeout_add(800, go)
    app.connect("activate", on_activate)
    app.run(None)
    shutil.rmtree(TMP, ignore_errors=True)
    print(f"\nRISULTATO: {PASSED} superati, {FAILED} falliti")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
