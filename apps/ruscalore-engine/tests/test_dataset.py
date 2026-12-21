import unittest
import tempfile
import json
from pathlib import Path
from rusca_dataset import export_example

class DatasetTests(unittest.TestCase):
    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            a = export_example(d, 'train', 'Domanda?', 'Risposta.', approved=True)
            b = export_example(d, 'train', 'Domanda?', 'Risposta.', approved=True)
            self.assertNotEqual(a,b)
            self.assertEqual(json.loads(a.read_text())['messages'][1]['content'], 'Risposta.')
    def test_reject(self):
        with tempfile.TemporaryDirectory() as d:
            for split,q,a,approved in [('train','q','a',False),('other','q','a',True),('test','','a',True)]:
                with self.assertRaises(ValueError):
                    export_example(d,split,q,a,approved=approved)
            self.assertEqual(list(Path(d).iterdir()),[])
