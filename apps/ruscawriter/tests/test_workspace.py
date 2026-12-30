# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ruscawriter import model as m, editor as ed, publication as pub
Window = ed.RuscaWriterWindow


class Workspace(unittest.TestCase):
    def setUp(self):
        self.p = m.Project()
        self.p.new("Maree")
        self.p.chapters.extend([m.Chapter(1, "Uno"), m.Chapter(2, "Due")])
        self.w = Mock(project=self.p, lang="it", font_size=15)
        self.w.current = self.p.chapters[1]
        self.w._row_to_index = lambda row: row + 1
        self.w._current_row.return_value = 0
        self.w.list_store.get_n_items.return_value = 2
        self.w._outline_mode = self.w._preview_mode = False

    def test_sizes(self):
        self.assertEqual(ed.DEFAULT_FONT_SIZE, 14)
        self.assertEqual(Window._print_size(self.w), 14)
        self.p.meta["font_size"] = 17
        pub.save_screen_size(self.p, 22)
        pub.save_screen_size(self.p, 15)
        self.assertEqual(Window._print_size(self.w), 17)
        self.p.meta["publication"]["style"] = "novel"
        self.assertEqual(Window._print_size(self.w), 11)

    def test_roundtrip(self):
        self.p.meta["publication"] = dict(pdf_size=12,style="custom",language="it")
        self.p.chapters[2].note = "Data da controllare"
        pub.save_screen_size(self.p, 15)
        with tempfile.TemporaryDirectory() as root:
            name = str(Path(root) / "Maree.rwr")
            self.p.save(name)
            q = m.Project()
            q.load(name)
            self.assertEqual(pub.custom_size(q),12)
            self.assertEqual(q.meta["font_size"],15)
            self.assertEqual(q.chapters[2].note, "Data da controllare")

    def test_next(self):
        Window._go_to_note(self.w)
        self.w._select_row.assert_not_called()
        self.p.chapters[2].note = "Verifica"
        Window._go_to_note(self.w)
        self.w._select_row.assert_called_once_with(1)
        self.w._current_row.return_value = 1
        self.p.chapters[1].note = "Altro"
        Window._go_to_note(self.w)
        self.w._select_row.assert_called_with(0)

    def test_hint(self):
        self.w.note_buffer.get_char_count.return_value = 0
        self.w.note_view.has_focus.return_value = False
        Window._sync_note_context(self.w)
        self.w.note_hint.set_visible.assert_called_with(True)
        self.w.next_note.set_visible.assert_called_with(False)
        self.w.note_buffer.get_char_count.return_value = 1
        self.p.chapters[2].note = "Controllo"
        Window._sync_note_context(self.w)
        self.w.note_hint.set_visible.assert_called_with(False)
        self.w.next_note.set_visible.assert_called_with(True)

    def test_controls(self):
        self.w.t = lambda k:k
        self.w._publication_menu.return_value = ed.Gio.Menu()
        self.w._stage_label = lambda k:k
        Window._sync_page_controls(self.w)
        menu = self.w.publish_menu.set_menu_model.call_args.args[0]
        self.assertEqual(menu.get_n_items(),5)
        self.assertEqual(menu.get_item_attribute_value(0,'action',None).unpack(),'win.sections')
        self.assertEqual(menu.get_item_attribute_value(1,'action',None).unpack(),'win.versions')
        self.assertEqual(menu.get_item_attribute_value(2,'action',None).unpack(),'win.comments')
        self.assertEqual(menu.get_item_attribute_value(3,'action',None).unpack(),'win.page_setup')
        self.assertIsNotNone(menu.get_item_link(4,'submenu'))
        self.assertTrue(hasattr(ed.Adw.SpinRow,'new_with_range'))

    def test_compact(self):
        self.p.delete_chapter(2)
        self.w._cover_offset.return_value = 1
        Window._sync_stages(self.w)
        self.w.stage_summary.set_visible.assert_called_once_with(False)


if __name__ == "__main__":
    unittest.main()
