# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ruscawriter import model as m, editor as e
Window = e.RuscaWriterWindow


class Studio(unittest.TestCase):
    def setUp(self):
        self.p = m.Project()
        self.p.new("Maree")
        self.p.chapters.extend([m.Chapter(1, "Uno"), m.Chapter(2, "Due")])

    def reopen(self):
        with tempfile.TemporaryDirectory() as root:
            name = str(Path(root) / "libro.rwr")
            self.p.save(name)
            restored = m.Project()
            restored.load(name)
            self.p = restored

    def test_move(self):
        self.p.chapters[1].stage = "review"
        self.p.chapters[2].stage = "ready"
        self.p.move_chapter(2, -1)
        self.reopen()
        self.assertEqual([(c.text, c.stage) for c in self.p.chapters[1:]],
                         [("Due", "ready"), ("Uno", "review")])
        self.p.delete_chapter(1)
        self.reopen()
        self.assertEqual(self.p.chapters[1].stage, "review")

    def test_default_and_reset(self):
        self.reopen()
        self.assertEqual(self.p.chapters[1].stage, "draft")
        self.p.chapters[1].stage = "ready"
        self.reopen()
        self.p.chapters[1].stage = "draft"
        self.reopen()
        self.assertNotIn("parts", self.p.meta)

    def test_minutes(self):
        self.assertEqual([m.reading_minutes(n) for n in (0, 1, 200, 201)], [0, 1, 1, 2])

    def test_page(self):
        for width in range(320, 2000):
            side = Window._page_margin(width, 800)
            self.assertGreaterEqual(side, 16)
            self.assertTrue(280 <= width - side * 2 <= 801)
        self.assertGreaterEqual(Window._page_margin(800, 900), e.SHEET_PAD + e.SHEET_MIN_DESK)

    def test_review_wrap(self):
        w = Mock()
        w.project = self.p
        w._current_row.return_value = 1
        w.list_store.get_n_items.return_value = 2
        w._row_to_index = lambda row: row + 1
        w._outline_mode = w._preview_mode = False
        Window._go_to_review(w)
        w._select_row.assert_not_called()
        self.p.chapters[1].stage = "review"
        Window._go_to_review(w)
        w._select_row.assert_called_once_with(0)

    def test_user_change(self):
        w = Mock()
        w.project = self.p
        w.current = self.p.chapters[1]
        for stage in ("draft", "bad"):
            Window._change_stage(w, None, e.GLib.Variant("s", stage))
        w._mark_dirty.assert_not_called()
        Window._change_stage(w, None, e.GLib.Variant("s", "ready"))
        w._mark_dirty.assert_called_once()
        self.assertEqual((w.current.text, w.current.stage), ("Uno", "ready"))

    def test_view(self):
        self.assertIs(e._vista_che_segue_la_larghezza(e.Gtk.TextView),
                      e._vista_che_segue_la_larghezza(e.Gtk.TextView))
        self.assertTrue(hasattr(e.Gtk.MenuButton, 'get_label'))
        self.assertEqual(int(e.Gtk.ListScrollFlags.NONE), 0)

if __name__ == "__main__":
    unittest.main()
