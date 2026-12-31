# SPDX-License-Identifier: GPL-3.0-or-later
import io,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from ruscawriter import model as m
from PIL import Image,ImageChops

class Cover(unittest.TestCase):
    def cover(self,**kwargs):
        if kwargs["style"]!="type" and "image_bytes" not in kwargs:
            data=io.BytesIO()
            Image.new("RGB",(300,400),"#224466").save(data,"PNG")
            kwargs["image_bytes"]=data.getvalue()
        return Image.open(io.BytesIO(m.render_cover_image(**kwargs)))
    def test_sizes(self):
        for style in ("type","classic","editorial","modern","photo"):
            im=self.cover(style=style,dpi=300,title="È arrivata l’estate",subtitle="Storie")
            self.assertEqual(im.size,(1748,2480))
            self.assertAlmostEqual(im.info["dpi"][0],300,places=1)
    def test_margins(self):
        for style in ("type","classic","editorial","modern","photo"):
            fields=dict(style=style,dpi=96,title="L’importanza della filosofia nella cultura occidentale contemporanea",subtitle="La tradizione nella società contemporanea",author="Maria Francesca Volpato e Giovanni Bianchi",publisher="Edizioni di Scienze Politiche e Sociali")
            # Keep the same artwork seed and compare just the type.
            with patch("PIL.ImageDraw.ImageDraw.text"):
                clean=self.cover(**fields)
            full=self.cover(**fields)
            x,y,r,b=ImageChops.difference(clean,full).getbbox()
            self.assertGreater(x,clean.width*.08)
            self.assertLess(r,clean.width*.92)
            self.assertGreater(y,clean.height*.06)
            self.assertLess(b,clean.height*.955)
    def test_photo(self):
        source=io.BytesIO()
        Image.new("RGB",(230,100),"#008877").save(source,"PNG")
        for style in ("classic","editorial","modern","photo"):
            im=self.cover(style=style,dpi=96,image_bytes=source.getvalue())
            self.assertIn((0,136,119),im.get_flattened_data() if hasattr(im,"get_flattened_data") else im.getdata())
    def test_storage(self):
        with tempfile.TemporaryDirectory() as t:
            p=m.Project()
            p.new()
            data=m.render_cover_image(title="È sera",style="type",dpi=96)
            p.set_cover_image(data,"png")
            p.save(Path(t)/"Sera.rwr")
            p.load(p.path)
            self.assertEqual(p.cover_image,data)

if __name__=="__main__":unittest.main()
