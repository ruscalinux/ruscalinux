# SPDX-License-Identifier: GPL-3.0-or-later
import io,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from ruscawriter import model as m
from PIL import Image

class Variants(unittest.TestCase):
    def setUp(self):
        buf=io.BytesIO()
        Image.linear_gradient("L").rotate(90).resize((1800,600)).save(buf,"PNG")
        self.art=buf.getvalue()
    def generate(self,style,**kw):
        return m.render_cover_image(style=style,dpi=72,title="Il paese delle maree",author="Ada Riva",**kw)
    def test_art_required(self):
        for style in ("classic","editorial","modern","photo"):
            for bad in (None,b"",b"not an image",self.art[:50]):
                self.assertIsNone(self.generate(style,image_bytes=bad))
            self.assertTrue(self.generate(style,image_bytes=self.art))
    def test_crop(self):
        for style in ("classic","editorial","modern","photo"):
            info={}
            left=self.generate(style,image_bytes=self.art,pan_x=0,info=info)
            ppi=info["ppi"]
            right=self.generate(style,image_bytes=self.art,pan_x=1)
            self.assertTrue(left!=right,style)
            self.generate(style,image_bytes=self.art,zoom=2,info=info)
            self.assertAlmostEqual(ppi,2*info["ppi"],delta=1)
            self.assertLess(info["ppi"],300)
    def test_brightness(self):
        self.assertNotEqual(self.generate("photo",image_bytes=self.art),
                            self.generate("photo",image_bytes=self.art,brightness=.5))
    def test_frames(self):
        frames=[self.generate("type",frame=n) for n in ("single","double","literary","none")]
        self.assertEqual(len(set(frames)),4)
        self.assertEqual(frames[0],self.generate("type",image_bytes=self.art))
    def test_contrast(self):
        info={}
        self.generate("type",bg_color="#111111",text_color="#111111",info=info)
        self.assertEqual(info["contrast"],1)
        self.generate("type",bg_color="#111111",text_color="auto",info=info)
        self.assertGreater(info["contrast"],10)
if __name__=="__main__":unittest.main()
