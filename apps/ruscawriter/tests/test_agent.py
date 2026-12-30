# SPDX-License-Identifier: GPL-3.0-or-later
import sys, json, threading, unittest
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from ruscawriter import editorial_agent as agent, model
from ruscawriter.ai_editor_ui import AiEditorMixin

def note(quote="Le porte era"):
    return dict(quote=quote,kind="clarity",question="Il verbo concorda con il soggetto?",advice="Verifica il numero del verbo.")

class Engine:
    def __init__(self,*answers):
        self.answers=list(answers)
        self.calls=[]
    def chat(self,body):
        self.calls.append(json.loads(json.dumps(body)))
        row=self.answers.pop(0)
        return row if isinstance(row,str) else json.dumps(row)
    def wait_ready(self,stop):
        return True

class TestAgent(unittest.TestCase):
    def run_agent(self,text,*answers,offset=0):
        self.engine=Engine(*answers)
        self.report={}
        return agent.review(self.engine,text,"proof","it",threading.Event(),lambda *_:None,self.report,offset)
    def test_long(self):
        text="Inizio.\n\n"*900+"Le porte era aperte."
        spans=list(agent.chunks(text))
        self.assertEqual("".join(text[a:b] for a,b in spans),text)
        replies=[{"notes":[]} for _ in spans[:-1]]+[{"notes":[note()]},{"keep":[0]}]
        out,_=self.run_agent(text,*replies)
        self.assertEqual(out[0]["start"],text.index("Le porte"))
        self.assertEqual(self.report["processed"],len(spans))
        self.assertEqual(len(self.engine.calls),len(spans)+1)
    def test_critic(self):
        rows,d=self.run_agent("Le porte era aperte.",{"notes":[note()]},{"keep":[]})
        self.assertEqual((rows,d),([],1))
    def test_invalid(self):
        for ans in ({"keep":[True]},{"keep":[5]},"???"):
            rows,_=self.run_agent("Le porte era aperte.",{"notes":[note()]},ans)
            self.assertEqual((rows,self.report["failed"]),([],1))
    def test_adversarial(self):
        rows,_=self.run_agent("Le porte era aperte. Ada e Ada.",{"notes":[note("Ada"),note("Invenzione"),
             dict(note(),advice="Potresti scrivere così."),None,dict(note(),question=None)]})
        self.assertEqual(rows,[])
        self.assertEqual(len(self.engine.calls),1)
    def test_continue(self):
        result,_=self.run_agent("a"*3600+"Le porte era aperte.","errore",{"notes":[note()]},{"keep":[0]})
        self.assertEqual((self.report["failed"],self.report["processed"],result[0]["start"]),(1,1,3600))
    def test_stop(self):
        stop=threading.Event()
        class Cancel:
            def chat_stream(self,body,event):
                event.set()
                yield json.dumps({"notes":[note()]}),None
        report={}
        self.assertEqual(agent.review(Cancel(),"Le porte era aperte."*800,"fiction","it",stop,lambda *_:None,report)[0],[])
        self.assertEqual(report["processed"],0)
    def test_essay_guided(self):
        # la saggistica usa regole ed esempi, blocco per blocco, senza secondo passaggio
        text="Inizio del discorso.\n\n"*250+"Le porte era aperte."
        spans=list(agent.chunks(text))
        self.engine=Engine(*[{"notes":[]} for _ in spans[:-1]],{"notes":[note()]})
        report={}
        rows,_=agent.review(self.engine,text,"essay","it",threading.Event(),lambda *_:None,report,7,
                            {"thesis":"La tesi","title":"T","reader":"general","purpose":""})
        self.assertEqual(len(self.engine.calls),len(spans))
        self.assertEqual(rows[0]["start"],text.index("Le porte")+7)
        first=self.engine.calls[0]["messages"]
        self.assertGreater(len(first),2)
        self.assertIn(agent.editor_guide.load_guide("it")["intro_rules"],first[0]["content"])
        self.assertIn("La tesi",first[-1]["content"])
        self.assertEqual(list(agent.PROFILES)[0],"essay")
    def test_profiles(self):
        self.assertEqual(len({agent.instruction(k,"it") for k in agent.PROFILES}),3)
        self.assertIn("sources",agent.instruction("essay","en"))
    def window(self):
        w=Mock()
        w.lang="it"
        w._ed_busy=False
        w._ed_sync=True
        w._ed_lang.return_value="it"
        w.ed_profile.get_active_id.return_value="proof"
        w.ed_selection.get_active.return_value=True
        w.project=model.Project()
        w.project.new()
        w.current=w.project.add_chapter_from_text("SEGRETO. Le porte era aperte. PRIVATO.")
        w.current.note="Riservato"
        a,b=Mock(),Mock()
        a.get_offset.return_value=9
        b.get_offset.return_value=29
        w.text_buffer.get_selection_bounds.return_value=(a,b)
        w._ed_engine=Engine({"notes":[note()]},{"keep":[0]})
        return w
    def test_selection(self):
        w=self.window()
        orig=w.current.text
        AiEditorMixin._ed_ask(w,"agent")
        result=w._ed_done.call_args.args[-1]
        self.assertEqual(result[0],"ok")
        self.assertEqual(result[1][0][0]["start"],9)
        self.assertEqual(len(w._ed_engine.calls),2)
        for word in ("SEGRETO","PRIVATO","Riservato"):
            self.assertNotIn(word,str(w._ed_engine.calls))
        self.assertEqual(w.current.text,orig)
        w._mark_dirty.assert_not_called()
    def test_empty_selection(self):
        w=self.window()
        w.text_buffer.get_selection_bounds.return_value=()
        AiEditorMixin._ed_ask(w,"agent")
        w._ed_start.assert_not_called()
    def test_stale(self):
        w=self.window()
        def edit(*_):
            w.current.text="Altro"
            return True
        w._ed_engine.wait_ready=edit
        AiEditorMixin._ed_ask(w,"agent")
        self.assertEqual(w._ed_done.call_args.args[-1][0],"error")

if __name__=="__main__":
    unittest.main()
