# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from ruscawriter import editor as ed, model as m, publication as pub
Window = ed.RuscaWriterWindow


class OriginalFonts(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(m.screen_family({},{}),"Courier Prime")
        self.assertEqual(m.screen_family({},{"font_family":"EB Garamond"}),"EB Garamond")
        w=Mock(project=m.Project(),doc_font="")
        self.assertEqual(Window._doc_font_files(w),m.SERIF_FILES)
        self.assertEqual(pub.STYLES["novel"][2],"EB Garamond")

    def test_assets(self):
        for name in ("EB Garamond","Courier Prime"):
            files=m.BOOK_FONTS[name]
            self.assertTrue(m.printable_family(files))
            self.assertEqual(len(files),4)
            for path in files.values():
                self.assertEqual(m.read_ttf_names(path)[0],name)
            self.assertIn("SIL OPEN FONT LICENSE",(Path(m.ASSETS_DIR)/(name.replace(" ","")+"-OFL.txt")).read_text().upper())

    def test_restricted(self):
        data=bytearray(Path(m.SERIF_FILE).read_bytes())
        n=struct.unpack_from(">H",data,4)[0]
        offset=next(v for tag,_,v,_ in struct.iter_unpack(">4sIII",data[12:12+16*n]) if tag==b"OS/2")
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"sample.ttf"
            for flags in (2,4,8,256,512):
                struct.pack_into(">H",data,offset+8,flags)
                path.write_bytes(data)
                self.assertFalse(m.pdf_ttf_allowed(path))

    def test_lists(self):
        with patch.object(ed,"system_font_families",return_value={
                "Local":m.SERIF_FILES, "Screen only":{"regular":"missing.ttf"}}):
            screen,pdf=Window._font_choices(Mock())
            self.assertIn(("Local","Local"),pdf)
            self.assertIn(("Screen only","Screen only"),screen)
            self.assertNotIn(("Screen only","Screen only"),pdf)

    def test_profile(self):
        p=m.Project()
        w=Mock(project=p,doc_font="Courier Prime")
        self.assertEqual(Window._doc_font_files(w),m.TYPEWRITER_FILES)
        p.meta["publication"]={"style":"novel"}
        self.assertEqual(Window._doc_font_files(w),m.SERIF_FILES)

if __name__=="__main__":
    unittest.main()
