# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ruscawriter import ai_editor as ai


class EditorialTests(unittest.TestCase):
    def ask(self, reply, text='Sera.', **kwargs):
        engine = Mock()
        engine.chat.return_value = reply
        return ai.ask(engine, 'notes', 'it', text=text, source=text, **kwargs)

    def test_incomplete(self):
        for raw in ('{"notes":[', '{}', '{"notes":false}'):
            with self.assertRaises(ai.InvalidEditorResponse):
                self.ask(raw)

    def test_valid_empty(self):
        self.assertEqual(self.ask('{"notes":[]}'), ([], 0))

    def test_coverage(self):
        status = {}
        self.ask('{"notes":[]}', 'Sera. ' * 5000, coverage=status)
        self.assertTrue(status['clipped'])
        self.assertLess(status['sent'], status['total'])
        self.ask('{"notes":[]}', coverage=status)
        self.assertFalse(status['clipped'])

    def test_paragraphs(self):
        doc = 'Testo.\n\n' * 64
        self.assertEqual(len(ai.paragraphs(doc)), 60)
        self.assertEqual(len(ai.paragraphs(doc, limit=None)), 64)

    def test_short_rewrite(self):
        self.assertTrue(ai.rewrite_like('«La luna tremava sul mare»', 'Era sera.'))
        self.assertFalse(ai.rewrite_like('«Era sera»', 'Era sera.'))


if __name__ == '__main__':
    unittest.main()
