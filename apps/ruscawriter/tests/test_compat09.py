# SPDX-License-Identifier: GPL-3.0-or-later
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from ruscawriter import model as m


class OldBook(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.path=self.root/"Un libro.rwr"
        self.p=m.Project()
        self.p.new("Salvo")
        self.p.chapters.append(m.Chapter(1,"Testo iniziale"))

    def write(self,files):
        with tarfile.open(self.path,"w:gz") as t:
            for name,data in files.items():
                b=data if isinstance(data,bytes) else data.encode()
                h=tarfile.TarInfo(name)
                h.size=len(b)
                t.addfile(h,io.BytesIO(b))

    def test_txt(self):
        self.write({"vecchio/01.txt":"Caffè e tè.\n","01n.txt":"Nota","03.md":"Fine",
                    "3n.txt":"Nota mista","frontispiece.md":"Prefazione",
                    "colophon.md":"Edizione 1","meta.json":json.dumps({"titles":{"03":"Titolo"}})})
        raw=self.path.read_bytes()
        p=self.p
        p.load(self.path)
        p.save()
        self.assertEqual(Path(p.last_backup).read_bytes(),raw)
        p.load(self.path)
        self.assertEqual([(c.text,c.note) for c in p.chapters[1:]],
                         [("Caffè e tè.\n","Nota"),("Fine","Nota mista")])
        self.assertEqual(p.chapters[2].custom_title,"Titolo")
        self.assertEqual(p.frontispiece_fields["subtitle"],"Prefazione")
        self.assertEqual(p.colophon_fields["notes"],"Edizione 1")

    def test_extra(self):
        self.write({"01.md":"Uno","02.md":"Due","meta.json":json.dumps({
            "parts":{"1":{"flag":[1,2],"target":500}},"custom":"mio"}),
            "frontispiece.json":'{"series":"Classici"}',"colophon.json":'{"studio":"ABC"}',
            "allegati/mappa.bin":b"1234"})
        p=self.p
        p.load(self.path)
        p.move_chapter(1,1)
        p.save()
        with tarfile.open(self.path) as t:
            self.assertEqual(t.extractfile("allegati/mappa.bin").read(),b"1234")
            self.assertEqual(json.load(t.extractfile("frontispiece.json"))["series"],"Classici")
            self.assertEqual(json.load(t.extractfile("colophon.json"))["studio"],"ABC")
        p.load(self.path)
        self.assertEqual(p.meta["parts"]["2"]["flag"],[1,2])
        self.assertEqual(p.meta["custom"],"mio")
        p.new("Altro")
        self.assertFalse(p._extra_files)
        self.assertNotIn("custom",p.meta)

    def test_transaction(self):
        for bad in [{"01.txt":"Uno","01.md":"Altro"},{"meta.json":"{"},{"a/01.md":"a","b/01.md":"b"},
                    {"01.txt":b"\xff\xfe"},{"01.md":"abc","../other":"oops"},{"unrelated":"test"}]:
            self.write(bad)
            with self.assertRaises(ValueError):
                self.p.load(self.path)
            self.assertEqual(self.p.chapters[1].text,"Testo iniziale")
            self.assertIsNone(self.p.path)

    def test_backup(self):
        self.write({"01.txt":"A"})
        prior=Path(str(self.path)+".bak")
        prior.write_bytes(b"keep")
        raw=self.path.read_bytes()
        p=self.p
        p.load(self.path)
        p.chapters[1].text="B"
        p.save(str(self.path)+".autosave",update_path=False)
        self.assertEqual(self.path.read_bytes(),raw)
        self.assertIsNone(p.last_backup)
        p.save()
        self.assertEqual(Path(p.last_backup).read_bytes(),raw)
        self.assertEqual(prior.read_bytes(),b"keep")
        p.save()
        self.assertIsNone(p.last_backup)
        self.assertEqual(len(list(self.root.glob("*.bak*"))),2)

    def test_backup_failure(self):
        self.write({"01.md":"A"})
        raw=self.path.read_bytes()
        with patch.object(m,"_backup_project",side_effect=OSError("test")):
            with self.assertRaises(OSError):
                self.p.save(self.path)
        self.assertEqual(self.path.read_bytes(),raw)
        self.assertIsNone(self.p.path)
        self.assertFalse(list(self.root.glob("*.tmp")))

    def test_old_themes(self):
        self.assertEqual(m.preferred_theme({},False),"avorio")
        self.assertEqual(m.preferred_theme({},True),"mezzanotte")
        self.assertEqual(m.preferred_theme({"theme_family":"grafite"},True),"classico")
        self.assertEqual(m.preferred_theme({"theme_family":"pergamena"},False),"avorio")
        self.assertEqual(m.preferred_theme({"paper_light":"salvia","paper_dark":"ametista"},True),"ametista")

if __name__=="__main__":
    unittest.main()
