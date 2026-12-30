# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ruscawriter import model as m, editor as e


class Screen(unittest.TestCase):
    def test_legacy(self):
        for old in ("FreeMono", "FreeSans", "Courier Prime", "", None, []):
            self.assertEqual(m.screen_family({}, {"font_family":old}), "Courier Prime")
        self.assertEqual(m.screen_family({}, {"font_family":"FreeSerif"}), "Courier Prime")

    def test_preference(self):
        for new in m.BOOK_FONTS:
            self.assertEqual(m.screen_family({"screen_preference": new},
                                            {"font_family":"FreeMono"}), new)

    def test_sheet(self):
        from types import SimpleNamespace
        w = SimpleNamespace(reading_width="normal")
        desk = e.RuscaWriterWindow
        for font in m.BOOK_FONTS:
            w.font_family = font
            side = desk._page_margin(1032, desk._reading_max_px(w))
            self.assertEqual(1032 - 2*side + 2*e.SHEET_PAD, 856)
        w.reading_width = "wide"
        self.assertLess(desk._page_margin(1032, desk._reading_max_px(w)), side)

    def test_styles(self):
        for theme in m.THEMES:
            for dark in (True, False):
                p = m.theme_palette(theme, dark)
                self.assertGreater(m._contrast(p["editor_bg"], p["editor_fg"]), 12)
                self.assertGreater(m._contrast(p["head"], "#161619" if dark else "#FFFFFF"), 7)
                sheet = m.workspace_css(p,dark)
                self.assertIn("--accent-bg-color: " + p["head"],sheet)
                provider = e.Gtk.CssProvider()
                errors = []
                provider.connect("parsing-error",lambda _,loc,err: errors.append(err))
                provider.load_from_string(m.build_css(dark=dark, theme=theme)+sheet)
                self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
