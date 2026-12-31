#!/usr/bin/env python3
"""RuscaMark: i marcatori nascosti della resa live non chiudono il programma.

GTK termina con «Byte index … is off the end of the line» quando cerca un
punto nello spazio sotto una riga che contiene testo nascosto. Il test apre
RuscaMark in un altro processo, su un documento pieno di marcatori, e chiede
che cosa c'è in ogni punto di ogni riga, con ogni interlinea. Serve uno
schermo (xvfb-run); senza, si salta.
"""
import os
import subprocess
import sys
import tempfile
import unittest

APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "apps", "ruscamark")

TESTO = """# Titolo con `codice`

Una riga con **grassetto** e *corsivo* e `codice`, poi [un collegamento](https://example.org) qui.

- voce **uno**
- [ ] da fare con ~~barrato~~ e ==evidenziato==

> citazione con **marcatori**

| a | b |
|---|---|
| **x** | `y` |

---

```python
print("**non** nascosto")
```

Formula $x^2$ e ultima riga con **marcatori**
"""

PROVA = r"""
import os, runpy, sys
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk
if not Gtk.init_check():
    os._exit(77)
app, doc = sys.argv[1:3]
sys.path.insert(0, app)

def prova():
    win = next((w for w in Gtk.Window.list_toplevels()
                if hasattr(w, "_apply_spacing") and hasattr(w, "view")), None)
    if win is None:
        return True
    buf, view, nascosti, punti = win.buffer, win.view, 0, 0
    for spazio in win._apply_spacing.__func__.__globals__["LINE_SPACING"]:
        win.cfg["line_spacing"] = spazio
        win._apply_spacing()
        buf.place_cursor(buf.get_start_iter())
        win._live_restyle()
        for _ in range(60):
            GLib.MainContext.default().iteration(False)
        for riga in range(buf.get_line_count()):
            it = buf.get_iter_at_line(riga)[1]
            y, alta = view.get_line_yrange(it)
            fine = it.copy()
            fine.forward_to_line_end()
            nascosti += buf.get_text(it, fine, False) != buf.get_text(it, fine, True)
            for dy in range(alta):
                for x in (0, 200, 5000):
                    view.get_iter_at_location(x, y + dy)
                    punti += 1
    print("PROVATI", punti, nascosti, flush=True)
    os._exit(0)

GLib.timeout_add(700, prova)
sys.argv = ["ruscamark", doc]
runpy.run_path(app + "/ruscamark.py", run_name="__main__")
"""


class Marcatori(unittest.TestCase):
    def test_spazio_sotto_le_righe(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = os.path.join(tmp, "prova.md")
            with open(doc, "w", encoding="utf-8") as f:
                f.write(TESTO)
            env = dict(os.environ, GSETTINGS_BACKEND="memory", PYTHONDONTWRITEBYTECODE="1",
                       XDG_CONFIG_HOME=tmp + "/c", XDG_DATA_HOME=tmp + "/d",
                       XDG_CACHE_HOME=tmp + "/k")
            r = subprocess.run([sys.executable, "-c", PROVA, os.path.abspath(APP), doc], env=env,
                               capture_output=True, text=True, timeout=90)
        if r.returncode == 77 or (r.returncode == 1 and (
                "ModuleNotFoundError" in r.stderr or "Namespace" in r.stderr)):
            self.skipTest("GTK 4, libadwaita o lo schermo non ci sono")
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        punti, nascosti = map(int, r.stdout.split("PROVATI", 1)[1].split()[:2])
        self.assertGreater(punti, 1000)
        self.assertGreater(nascosti, 5)          # i marcatori erano davvero nascosti


if __name__ == "__main__":
    unittest.main()
