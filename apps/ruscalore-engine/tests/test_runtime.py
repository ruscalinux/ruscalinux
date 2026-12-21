import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from rusca_runtime import NeuralSession

class FakeEngine:
    def __init__(self, name):
        self.name = name
        self.port = 12345
        self.key = 'test-key'
        self.running = False
    def start(self, model, args, gpu=True):
        self.running = True
    def wait_ready(self):
        return self.running
    def stop(self, wait=False):
        self.running = False

class RuntimeTests(unittest.TestCase):
    def test_generation(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'model.gguf'; p.write_bytes(b'test')
            with NeuralSession(FakeEngine) as s:
                c = s.generation(p)
                e = s._servers['generation']
                self.assertEqual(c.api_key, 'test-key')
                self.assertIn(':12345/', c.url)
                with self.assertRaises(RuntimeError): s.generation(p)
            self.assertFalse(e.running)
    def test_embedding(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'model.gguf'; p.write_bytes(b'test')
            with NeuralSession(FakeEngine) as s, patch('rusca_runtime.EmbeddingClient') as cls:
                cls.return_value.dimensions = 768
                c, digest, dims = s.embedding(p)
                self.assertEqual(dims, 768)
                self.assertEqual(digest, '9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08')
    def test_missing(self):
        with NeuralSession(FakeEngine) as s:
            with self.assertRaises(FileNotFoundError): s.generation('/nonexistent.gguf')
