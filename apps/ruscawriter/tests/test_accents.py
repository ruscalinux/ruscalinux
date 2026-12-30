# SPDX-License-Identifier: GPL-3.0-or-later
import sys,unittest,unicodedata
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from ruscawriter.editor import RuscaWriterWindow as Window, Gtk

class Editor:
    _loading=False
    _autocap_busy=False
    _do_autocap=Window._do_autocap
    on_insert_autocap=Window.on_insert_autocap

class Accents(unittest.TestCase):
    def type(self,pre,letters,loading=False):
        w=Editor()
        w._loading=loading
        buf=Gtk.TextBuffer()
        buf.set_text(pre)
        buf.connect("insert-text",w.on_insert_autocap)
        for letter in letters:
            buf.insert_at_cursor(letter,-1)
        self.assertFalse(w._autocap_busy)
        return buf.get_text(*buf.get_bounds(),True)
    def test_sentences(self):
        for before in ("","Ciao. ","Fine!  ","Come? ","Riga\n"):
            for c in "àèéìòùabc":
                self.assertEqual(self.type(before,[c]),before+c.upper())
    def test_combining(self):
        for letters in (["e\u0300"],["e","\u0300"]):
            self.assertEqual(unicodedata.normalize("NFC",self.type("Fine. ",letters)),"Fine. È")
    def test_preserve(self):
        for prefix,insert in (("Un caff","è"),("Marco ","è"),("Fine. ","è tardi"),("Fine. ","È"),("Fine. ","ß")):
            self.assertEqual(self.type(prefix,[insert]),prefix+insert)
        self.assertEqual(self.type("",["è"],True),"è")

if __name__=="__main__": unittest.main()
