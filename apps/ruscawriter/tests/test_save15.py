# SPDX-License-Identifier: GPL-3.0-or-later
import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from ruscawriter import model, history, essay_ui
from ruscawriter.editor import RuscaWriterWindow as W

class Window:
    lang="it"
    font_size=14
    font_family="Courier Prime"
    spell_lang="it"
    on_save=W.on_save
    on_save_as=W.on_save_as
    _do_save_as=W._do_save_as
    _do_save=W._do_save
    _autosave_tick=W._autosave_tick
    _autosave_path=W._autosave_path
    _cleanup_autosave=W._cleanup_autosave
    _recovery_stamp=staticmethod(W._recovery_stamp)
    def __init__(self):
        self.project=model.Project()
        self._dirty=True
        for key in ("_commit_current","_file_dialog","_confirm","_error","_mark_clean","_info","_refresh_chapter_list","toast"):
            setattr(self,key,Mock())
    def t(self,k,**kwargs): return k
    def _current_index(self): return 1

class Save(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.w=Window()
        self.p=self.w.project
        self.p.new_essay("Il cielo")
        self.p.chapters[1].text="Originale"
        self.path=self.root/"Saggio.rwr"
        self.p.save(self.path)
        self.old=self.path.read_bytes()
        self.p.load(self.path)
        self.p.chapters[1].text="Modifica"
    def test_move(self):
        w=self.w
        history.snapshot(self.p,self.p.chapters[1],"Bozza")
        w._autosave_tick()
        auto=Path(w._autosave_path())
        self.assertTrue(auto.exists())
        w.on_save_as()
        kw=w._file_dialog.call_args.kwargs
        self.assertEqual(kw["suggested_name"],"Saggio.rwr")
        self.assertEqual(kw["initial_folder"],str(self.root))
        dest=self.root/"altra cartella"/"Seconda stesura"
        dest.parent.mkdir()
        kw["on_result"](str(dest))
        w._error.assert_not_called()
        self.assertFalse(auto.exists())
        self.assertEqual(self.p.path,str(dest)+".rwr")
        self.p.chapters[1].text="Ancora"
        w.on_save()
        w._file_dialog.assert_called_once()
        back=model.Project()
        back.load(self.p.path)
        self.assertEqual(back.essay_title(),"Il cielo")
        self.assertEqual(back.chapters[1].text,"Ancora")
        self.assertEqual(history.records(back,back.chapters[1],0)[0]["text"],"Modifica")
        self.assertEqual(self.path.read_bytes(),self.old)
    def test_cancel(self):
        self.w.on_save_as()
        self.w._mark_clean.assert_not_called()
        self.assertEqual(self.p.path,str(self.path))
        self.assertEqual(self.path.read_bytes(),self.old)
    def test_overwrite(self):
        other=self.root/"Esempio.rwr"
        other.write_bytes(self.old)
        self.w._do_save_as(str(other.with_suffix("")))
        answer=self.w._confirm.call_args.args[-1]
        answer(1)
        self.assertEqual(other.read_bytes(),self.old)
        answer(0)
        self.assertEqual(Path(str(other)+".bak").read_bytes(),self.old)
        self.assertEqual(self.p.path,str(other))
    def test_error(self):
        self.w._do_save_as(str(self.root/"missing"/"a"))
        self.w._error.assert_called_once()
        self.w._mark_clean.assert_not_called()
        self.assertEqual(self.p.path,str(self.path))
        self.assertEqual(self.path.read_bytes(),self.old)
    def test_upper(self):
        dest=self.root/"Caffè.RWR"
        self.w._do_save_as(str(dest))
        self.assertTrue(dest.exists())
        self.assertEqual(self.p.path,str(dest))
    def test_first(self):
        self.p.new_essay("Prima / seconda")
        self.w.on_save()
        self.assertEqual(self.w._file_dialog.call_args.kwargs["suggested_name"],"Prima - seconda.rwr")
    def test_allocation(self):
        parts=self.p.chapters
        parts[1].target_words=330
        plan=essay_ui.remaining_targets(parts,1501)
        self.assertEqual(sum(v for _,v in plan),1171)
        self.assertFalse(any(c in parts[:2] for c,_ in plan))
        self.assertEqual(essay_ui.remaining_targets(parts,320),[])
        for c,v in plan: c.target_words=v
        self.w.on_save()
        self.p.load(self.path)
        self.assertEqual(sum(c.target_words for c in self.p.chapters),1501)
    def test_goal(self):
        w=self.w
        w._ask_number=Mock()
        w.sheet_target=Mock()
        W.on_set_goal(w)
        w._ask_number.call_args.args[-1](750)
        w.sheet_target.set_value.assert_called_once_with(750)
if __name__=="__main__": unittest.main()
