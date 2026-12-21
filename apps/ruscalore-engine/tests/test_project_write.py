import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'ruscalore'))
import project_write as writer

class ProjectTests(unittest.TestCase):
    def test_create_import_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(writer.library, 'PROJECTS', root / 'projects'):
                project = writer.create_project('Conoscere RuscaLore')
                self.assertEqual(len(list(project.iterdir())), 6)
                source = root / 'guide.md'
                source.write_text('Guida')
                target = writer.import_document(project, source)
                source.write_text('Modificata')
                with self.assertRaises(FileExistsError):
                    writer.import_document(project, source)
                self.assertEqual(target.read_text(), 'Guida')
                self.assertEqual(list(target.parent.iterdir()), [target])
                with self.assertRaises(FileExistsError):
                    writer.create_project(project.name)
                for name in ('../escape', '', '.hidden', 'a/b'):
                    with self.assertRaises(ValueError):
                        writer.create_project(name)
    def test_reject_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(writer.library, 'PROJECTS', root / 'projects'):
                project = writer.create_project('Test')
                source = root / 'data.sqlite'
                source.touch()
                with self.assertRaises(ValueError):
                    writer.import_document(project, source)
                self.assertFalse(list((project / 'documents').iterdir()))
