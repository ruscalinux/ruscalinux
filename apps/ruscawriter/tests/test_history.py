# SPDX-License-Identifier: GPL-3.0-or-later
import sys, tempfile, tarfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from ruscawriter import history as h, model as m

class History(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"Book.rwr"
        self.p=m.Project()
        self.p.new("Book")
        self.ch=self.p.add_chapter_from_text("Caffè","Una sera")
        self.ch.note="Nota privata"
        self.p.add_chapter_from_text("Due")

    def reload(self):
        self.p.save(self.path)
        self.p.load(self.path)

    def test_inactive(self):
        self.reload()
        with tarfile.open(self.path) as tf:
            self.assertFalse(set(h.FILES)&set(tf.getnames()))
            self.assertIn("01n.md",tf.getnames())

    def test_restore(self):
        p,c=self.p,self.ch
        self.assertTrue(h.snapshot(p,c,"Prima"))
        self.assertFalse(h.snapshot(p,c,"Prima"))
        c.text,c.note="Dopo","Seconda"
        self.reload()
        c=p.chapters[1]
        h.restore(p,c,h.records(p,c,0)[0],"Auto")
        self.assertEqual((c.text,c.note),("Caffè","Nota privata"))
        self.reload()
        rows=h.records(p,p.chapters[1],0)
        self.assertEqual((rows[0]["text"],rows[0]["note"]),("Dopo","Seconda"))

    def test_move(self):
        p,c=self.p,self.ch
        h.snapshot(p,c,"Bozza")
        self.assertTrue(h.annotate(p,c,"Verifica","Caffè"))
        self.assertFalse(h.annotate(p,c,"Verifica","Caffè"))
        h.records(p,c,1)[0]["done"]=True
        p.move_chapter(1,1)
        self.reload()
        self.assertTrue(h.records(p,p.chapters[2],1)[0]["done"])
        self.assertFalse(h.records(p,p.chapters[1],0))
        self.assertEqual(h.records(p,p.chapters[2],0)[0]["text"],"Caffè")
        p.delete_chapter(2)
        self.reload()
        self.assertFalse(p._history)

    def test_unknown(self):
        self.p._extra_files["revisions.json"]=b'{"schema":"foreign"}'
        self.reload()
        with self.assertRaises(ValueError):
            h.snapshot(self.p,self.p.chapters[1],"A")
        self.reload()
        self.assertEqual(self.p._extra_files["revisions.json"],b'{"schema":"foreign"}')

    def test_autosave(self):
        h.annotate(self.p,self.ch,"Verifica")
        self.p.save(self.path,update_path=False)
        self.assertIsNone(self.p.path)
        self.p.load(self.path)
        self.assertEqual(h.records(self.p,self.p.chapters[1],1)[0]["label"],"Verifica")
        self.p.new()
        self.assertFalse(self.p._history)

    def test_private(self):
        h.snapshot(self.p,self.ch,"Privata")
        h.annotate(self.p,self.ch,"Verifica")
        self.ch.text="Nuovo"
        dest=self.path.with_suffix(".txt")
        self.p.export_txt(str(dest))
        text=dest.read_text()
        self.assertIn("Nuovo",text)
        for word in ("Caffè","Verifica","Privata","Nota privata"):
            self.assertNotIn(word,text)

if __name__=="__main__":
    unittest.main()
