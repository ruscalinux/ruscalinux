# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ruscawriter import model as m, publication as pub, typeset


class Editions(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        p = self.p = m.Project()
        p.new("The sea")
        p.frontispiece_fields.update(author="Ada & Co.")
        p.colophon_fields.update(isbn="PRINT")
        p.chapters.append(m.Chapter(1, "# Chapter\n\nSome words."))
        p.meta["publication"] = dict(language="en_GB", isbn_epub="DIGITAL",
            style="novel", keywords="sea, coast", description="A & B",
            dedication=dict(text="For you", epub=False), bio=dict(text="About Ada", pdf=False),
            cover=dict(pdf=False))

    def test_roundtrip(self):
        path = str(self.root / "sample.rwr")
        self.p.save(path)
        q = m.Project()
        q.load(path)
        self.assertEqual(pub.settings(q), pub.settings(self.p))
        self.assertEqual(pub.style(q)[2:], ("EB Garamond", 11))
        q.new("Next")
        self.assertFalse(pub.settings(q))

    def test_language(self):
        self.assertEqual(pub.book_language(self.p), "en-GB")
        self.p.meta.pop("publication")
        self.p.meta["spell_lang"] = "pt_BR"
        self.assertEqual(pub.book_language(self.p), "pt-BR")
        self.assertEqual(pub.language('it"><bad'), "")

    def test_epub(self):
        path = str(self.root / "book.epub")
        self.p.export_epub(path)
        with ZipFile(path) as z:
            xml = {k: ET.fromstring(z.read(k)) for k in z.namelist()
                   if k.endswith((".opf", ".ncx", ".xhtml", ".xml"))}
            opf = next(v for k, v in xml.items() if k.endswith(".opf"))
            self.assertEqual(opf.findtext(".//{*}title"), "The sea")
            self.assertEqual(opf.findtext(".//{*}creator"), "Ada & Co.")
            self.assertEqual(opf.findtext(".//{*}language"), "en-GB")
            self.assertEqual(opf.findtext(".//{*}description"), "A & B")
            self.assertEqual(len(opf.findall(".//{*}subject")), 2)
            text = " ".join("".join(v.itertext()) for v in xml.values())
            self.assertIn("About Ada", text)
            self.assertIn("DIGITAL", text)
            self.assertNotIn("PRINT", text)
            self.assertNotIn("For you", text)

    def test_print(self):
        data = self.p.typeset_data()
        self.assertFalse(data["print_cover"])
        self.assertEqual(data["chapters"][0], ("Dedication", "For you"))
        self.assertNotIn("About Ada", str(data))
        typeset.build_document(data, str(self.root))
        self.assertIn("For you", (self.root / "book.tex").read_text())

    def test_no_font_loss(self):
        self.assertFalse(m.missing_print_characters(self.p))
        self.p.chapters[1].text += chr(0x10fffd)
        self.assertIn(chr(0x10fffd), m.missing_print_characters(self.p))

    def test_all_fonts(self):
        for name, paths in m.BOOK_FONTS.items():
            for path in paths.values():
                self.assertEqual(m.read_ttf_names(path)[0], name)


if __name__ == "__main__":
    unittest.main()
