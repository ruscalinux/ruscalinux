# SPDX-License-Identifier: GPL-3.0-or-later
"""GTK 4.18 and Adwaita 1.7 tests without a display."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ruscawriter import editor as ed, model


class Desk(unittest.TestCase):
    def test_styles(self):
        for theme in model.THEMES:
            for dark in (True, False):
                css = ed.Gtk.CssProvider()
                errors = []
                css.connect("parsing-error", lambda obj, section, err: errors.append(err))
                css.load_from_string(model.build_css(dark=dark, theme=theme))
                self.assertEqual(errors, [])

    def test_focus_restores_asymmetry(self):
        for layout in [(True, False), (True, True), (False, True)]:
            w = Mock()
            w.left_visible, w.right_visible = layout
            w.center_stack.get_visible_child_name.return_value = "editor"
            ed.RuscaWriterWindow.on_focus_page(w)
            self.assertFalse(w.left_visible or w.right_visible)
            ed.RuscaWriterWindow.on_focus_page(w)
            self.assertEqual((w.left_visible, w.right_visible), layout)
            w._persist_layout.assert_not_called()

    def test_publication_menu(self):
        window = Mock()
        window.t = lambda key: key
        menu = ed.RuscaWriterWindow._publication_menu(window)
        entries = [menu.get_item_attribute_value(i, "action", None).unpack()
                   for i in range(menu.get_n_items())]
        self.assertIn("win.export_epub", entries)
        self.assertIn("win.export_pdf_typeset", entries)
        self.assertIn("win.export_pdf", entries)
        self.assertEqual(len(set(entries)), 9)


if __name__ == "__main__":
    unittest.main()
