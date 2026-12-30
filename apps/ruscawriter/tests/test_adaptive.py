# SPDX-License-Identifier: GPL-3.0-or-later
import sys
from pathlib import Path
import unittest
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from ruscawriter import editor as ed


class Responsive(unittest.TestCase):
    def test_widths(self):
        for width in (320,360,540,599,600,799,800,959,960,1049,1050,1199,1200,1280,1366,1536,1600,1707,1920,2048,2200,2560,3440,3840):
            mode=ed.layout_mode(width)
            left,right=ed.visible_panels(mode,True,True)
            self.assertEqual((left,right),(width>=800,width>=1200))
            for sides in ((None,None),(2200,1600),(160,200)):
                l,c,r=ed.split_columns(width,*sides,left,right)
                self.assertEqual(l+c+r,width)
                self.assertGreaterEqual(c,min(width,400))
                self.assertGreaterEqual(min(l,r),0)
                if width<800:
                    self.assertEqual(c,width)

    def test_modes(self):
        for pair in [(True,True),(False,True),(True,False),(False,False)]:
            self.assertEqual(ed.visible_panels("wide",*pair),pair)
            self.assertEqual(ed.visible_panels("small",*pair),(False,False))
            self.assertEqual(ed.visible_panels("medium",*pair,"right"),(False,True))
            self.assertEqual(ed.visible_panels("medium",*pair,"left"),(True,False))

    def test_transitions(self):
        w=Mock()
        w._secondary_header=[]
        w._layout_mode="wide"
        w.left_visible=w.right_visible=True
        for width in (1536,960,510,320,800,1600):
            w.get_width.return_value=width
            w.get_height.return_value=720
            ed.RuscaWriterWindow._responsive_layout(w)
            self.assertEqual(w._layout_mode,ed.layout_mode(width))
            self.assertTrue(w.left_visible and w.right_visible)
        self.assertEqual(w._drawer_pages.add_named.call_count,2)
        self.assertEqual(w._drawer_pages.remove.call_count,2)
        w._persist_layout.assert_not_called()

    def test_native(self):
        for n in (1199,1049,959,799,599):
            self.assertIsNotNone(ed.Adw.BreakpointCondition.parse(f"max-width: {n}px"))
        props={p.name for p in ed.Adw.OverlaySplitView.list_properties()}
        self.assertTrue({"collapsed","show-sidebar","sidebar-width-fraction","enable-show-gesture"}<=props)

if __name__=="__main__":
    unittest.main()
