# RuscaLinux OS Apps — test della «Stanza» di RuscaEnglish — GPL-3.0-or-later
# python3 -m unittest tests/test_ruscaenglish_stanza.py   (dalla radice del repository)
# La finestra si prova solo con uno schermo: xvfb-run python3 -m unittest ...
#
# Senza motori veri: llama-server finto (risponde secondo la richiesta: scena,
# biglietto, correzione, reazione), ruscapiper-stream finto (lo stesso
# protocollo, un tono per parola), pw-record finto e libvosk.so finta (da
# test_ruscaenglish.py).

import json
import os
import random
import re
import stat
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
APP = os.path.join(REPO, "apps", "ruscaenglish")
sys.path.insert(0, APP)
sys.path.insert(0, HERE)

import test_ruscaenglish as base  # noqa: E402

try:
    import stanza_script as S
    import stanza_world as W
except ImportError:                  # senza PyGObject (english_translate usa GLib)
    S = W = None

try:
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, Gio, Gtk
    import ruscaenglish as ui
    import stanza_voice as V
except (ImportError, ValueError):
    ui = V = None

SCRIPT = """Night one.
Isla: Right, everyone, we've got a new landlord. No worries, we're friendly.
Abe: Friendly? I'm swamped with this old terminal. Hang on, who's that?
Professor Hale: A guest, perhaps. Or the owner of the house.
*(Isla checks her watch)*
Isla: Fair enough. Tea, Professor?
Professor Hale: I'm good, thank you.
Abe: A tour of the terminal later? I'm down.
Isla: Hang on, Abe. Keep it short tonight.
Narrator: The moon moves.
Isla: So, Nunzio, what brings you to this house?
"""

# llama-server finto: la risposta dipende da che cosa si chiede.
FAKE_LLAMA = r'''#!/usr/bin/env python3
import http.server, json, os, sys
args = sys.argv[1:]
opt = lambda name: args[args.index(name) + 1]
key = open(opt("--api-key-file")).read().strip()
SCRIPT = open(os.environ["FAKE_SCRIPT"]).read()
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body):
        data = json.dumps({"choices": [{"message": {"content": body}}]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data))); self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        self.send("ok")
    def do_POST(self):
        assert self.headers.get("Authorization") == "Bearer " + key
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        system = body["messages"][0]["content"]
        with open(os.environ["FAKE_LLAMA"], "a") as f:
            f.write(system[:60].replace("\n", " ") + "\n")
        if "radio scenes" in system:
            self.send(SCRIPT)
        elif "careful English teacher" in system:
            self.send('Sure! ```json\n{"corrections": [{"wrong": "I am agree", "right": "I agree", '
                      '"why": "agree e un verbo"}, {"wrong": "not there", "right": "x", "why": ""}], '
                      '"reply": "Glad you agree.", "fact": "Nunzio makes a Linux distribution"}\n```')
        elif "answered aloud" in system:
            self.send('{"reply": "You live alone here? Fascinating.", "tip": "Bene!", "fact": "lives alone"}')
        else:
            self.send("Dear landlord, the tea was cold. Who left it? Write back.")
http.server.HTTPServer(("127.0.0.1", int(opt("--port"))), H).serve_forever()
'''

# ruscapiper-stream finto: lo stesso protocollo, 60 ms di tono per parola.
FAKE_PIPER = r'''#!/usr/bin/env python3
import math, struct, sys
out = sys.stdout.buffer
out.write(b"RPS1" + struct.pack("<I", 1)); out.flush()
for raw in sys.stdin.buffer:
    cid, scale, text = raw.decode().rstrip("\n").split("\t", 2)
    n = int(22050 * 0.06 * len(text.split()) * float(scale))
    pcm = b"".join(struct.pack("<h", int(8000 * math.sin(i / 7))) for i in range(n))
    out.write(struct.pack("<4s6I", b"RPSC", int(cid), 1, 22050, n, 1, 0) + pcm
              + struct.pack("<I", 97))
    out.flush()
'''


@unittest.skipIf(W is None, "PyGObject non disponibile")
class Data(unittest.TestCase):
    def test_characters(self):
        chars = W.characters()
        self.assertEqual([c["id"] for c in chars], ["programmer", "professor", "organizer"])
        for c in chars:
            with self.subTest(c=c["id"]):
                self.assertIn("## Who", c["persona"])
                self.assertTrue(c["voices"] and len(c["color"]) == 3)
        # Personaggi originali: nessun nome di persona reale nelle schede.
        text = " ".join(c["persona"] for c in chars).lower()
        for real in ("stallman", "rms", "gnu", "emacs", "fsf"):
            self.assertIsNone(re.search(rf"\b{real}\b", text), real)

    def test_suggestions(self):
        """Che cosa scaricare: una voce per personaggio, preferita da assign(),
        e modelli Vosk inglesi."""
        tips = W.suggestions()
        chars = W.characters()
        self.assertEqual([n for n, _v in tips["voices"]], [c["name"] for c in chars])
        for c in chars:
            self.assertTrue(any(want in c["suggested_voice"] for want in c["voices"][:1]),
                            c["id"])
        self.assertTrue(tips["vosk"])
        for m in tips["vosk"]:
            self.assertTrue(m.startswith("vosk-model-") and "-en-" in m, m)

    def test_expressions(self):
        exprs = W.expressions()
        self.assertGreaterEqual(len(exprs), 40)
        self.assertEqual(len({e["id"] for e in exprs}), len(exprs))
        for e in exprs:
            with self.subTest(e=e["id"]):
                self.assertIn(e["register"], ("informal", "neutral", "rude"))
                self.assertIn(e["variety"], ("common", "US", "UK"))
                for k in ("meaning", "trap"):
                    self.assertTrue(e[k]["en"] and e[k]["it"])
                self.assertEqual(len(e["examples"]), 2)
                # L'espressione si riconosce nei suoi esempi.
                self.assertTrue(S.contains([(None, x) for x in e["examples"]], e["text"]),
                                e["examples"])

    def test_nights(self):
        for n in range(1, 8):
            plan = W.night_plan(n)
            self.assertFalse(plan["free"])
            self.assertIn(plan["lead"], ("programmer", "professor", "organizer"))
            self.assertTrue(plan["title"]["it"] and plan["clue"]["en"])
        free = W.night_plan(8)
        self.assertTrue(free["free"])
        self.assertIn(free["lead"], ("programmer", "professor", "organizer"))
        self.assertEqual(W.localized(free["title"], "it"), "Un'altra notte")
        self.assertEqual(W.localized(free["title"], "de"), "Another night")

    def test_interface_strings(self):
        """Ogni chiave di stato, registro e varietà ha il suo testo."""
        en = json.load(open(os.path.join(APP, "lang", "en.json"), encoding="utf-8"))
        keys = [f"step_{s}" for s in W.STEPS] + [f"step_{s}_sub" for s in W.STEPS]
        keys += [k for k, _ok in W.requirements(False, False, False)]
        keys += [k + "_sub" for k, _ok in W.requirements(False, False, False)]
        keys += [f"register_{e['register']}" for e in W.expressions()]
        keys += [f"variety_{e['variety']}" for e in W.expressions()]
        self.assertEqual([k for k in keys if k not in en], [])


@unittest.skipIf(W is None, "PyGObject non disponibile")
class State(unittest.TestCase):
    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "stanza", "stato.json")
            st = W.load_state(path)
            self.assertEqual((st["night"], st["name"]), (1, ""))
            st["name"] = "Nunzio"
            W.mark_done(st, "scene")
            W.mark_done(st, "bogus")
            W.save_state(st, path)
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(path)).st_mode), 0o700)
            again = W.load_state(path)
            self.assertEqual(again["name"], "Nunzio")
            self.assertEqual(W.tonight(again)["done"], ["scene"])
            with open(path, "w") as f:
                f.write('{"night": "tre", "name": 5}')
            self.assertEqual((W.load_state(path)["night"], W.load_state(path)["name"]), (1, ""))

    def test_night_cycle(self):
        st = W.new_state()
        self.assertFalse(W.night_complete(st))
        for step in W.STEPS:
            W.mark_done(st, step)
        self.assertTrue(W.night_complete(st))
        W.next_night(st)
        self.assertEqual(st["night"], 2)
        self.assertFalse(W.night_complete(st))
        self.assertIn("1", st["nights"])

    def test_expressions_of_the_night(self):
        exprs = W.expressions()
        st = W.new_state()
        first = W.pick_expressions(st, exprs)
        self.assertEqual([e["id"] for e in first], [e["id"] for e in exprs[:3]])
        self.assertEqual(W.pick_expressions(st, exprs), first)        # sempre le stesse
        for e in first:
            W.learn(st, e["id"])
        W.next_night(st)
        self.assertEqual([e["id"] for e in W.pick_expressions(st, exprs)],
                         [e["id"] for e in exprs[3:6]])
        # Tutte capite: si ripassano a caso.
        for e in exprs:
            W.learn(st, e["id"])
        W.next_night(st)
        again = W.pick_expressions(st, exprs, rng=random.Random(1))
        self.assertEqual(len(again), 3)
        self.assertEqual(W.neurons(st, [1, 2]), len(exprs) + 2)

    def test_memories(self):
        st = W.new_state()
        for i in range(20):
            W.remember(st, "programmer", f"fact {i}  with   spaces")
        W.remember(st, "programmer", "")
        facts = st["memories"]["programmer"]
        self.assertEqual(len(facts), W.MEMORIES_PER_CHARACTER)
        self.assertEqual(facts[-1], "fact 19 with spaces")

    def test_requirements(self):
        reqs = W.requirements(True, False, True)
        self.assertFalse(W.lit(reqs))
        self.assertEqual([k for k, ok in reqs if not ok], ["need_llm"])
        self.assertTrue(W.lit(W.requirements(True, True, True)))


@unittest.skipIf(S is None, "PyGObject non disponibile")
class Script(unittest.TestCase):
    def setUp(self):
        self.chars = W.characters()
        self.exprs = [e for e in W.expressions() if e["id"] in ("no-worries", "fair-enough",
                                                                "hang-on")]

    def test_scene_request(self):
        st = W.new_state()
        st["name"] = "Nunzio"
        W.remember(st, "programmer", "Nunzio makes a Linux distribution")
        body = S.scene_request(W.night_plan(1), self.chars, self.exprs, st)
        system, user = body["messages"][0]["content"], body["messages"][1]["content"]
        for name in ("Abe", "Professor Hale", "Isla", "Nunzio"):
            self.assertIn(name, system)
        self.assertIn("Isla asking Nunzio", system)
        self.assertIn("- No worries:", user)
        self.assertIn("cold cup of tea", user)
        self.assertIn("Abe remembers: Nunzio makes a Linux distribution", user)
        again = S.retry_request(body, "bad", ["x", "y"])
        self.assertEqual(len(again["messages"]), 4)
        self.assertEqual(len(body["messages"]), 2)

    def test_parse_and_check(self):
        lines = S.parse_script(SCRIPT, self.chars)
        speakers = [w for w, _s in lines]
        self.assertEqual(speakers.count("organizer"), 4)
        self.assertIn(None, speakers)                       # «Narrator»
        self.assertEqual(lines[0][1],
                         "Right, everyone, we've got a new landlord. No worries, we're friendly.")
        problems = S.check_script(lines, self.exprs)
        self.assertEqual(problems, ["only the three characters may speak"])
        clean = [x for x in lines if x[0]]
        self.assertEqual(S.check_script(clean, self.exprs), [])
        missing = S.check_script(clean[:3], self.exprs + [W.expressions()[0]])
        self.assertTrue(any("too short" in p for p in missing))
        self.assertTrue(any("\"I'm good\" is missing" in p for p in missing))
        self.assertEqual(S.final_question(clean, "organizer"),
                         "So, Nunzio, what brings you to this house?")

    def test_contains(self):
        lines = [(None, "We were catching up at the bar."), (None, "I figured it out!"),
                 (None, "It’s on me, really.")]
        self.assertTrue(S.contains(lines, "Catch up"))
        # «figured it out»: il verbo separato non si riconosce (il modello
        # riscrive la scena).
        self.assertFalse(S.contains(lines, "Figure out"))
        self.assertTrue(S.contains(lines, "It's on me"))
        self.assertFalse(S.contains(lines, "Call it a day"))

    def test_note_correction(self):
        raw = ('Here you go:\n```json\n{"corrections": [{"wrong": "I am agree", "right": "I agree",'
               ' "why": "agree è un verbo"}, {"wrong": "invented", "right": "x"}], "reply": "Good.",'
               ' "fact": "likes tea"}\n```')
        data = S.parse_correction(raw, "Yes, I am agree with you.")
        self.assertEqual(data["corrections"], [{"wrong": "I am agree", "right": "I agree",
                                                "why": "agree è un verbo"}])
        self.assertEqual((data["reply"], data["fact"]), ("Good.", "likes tea"))
        self.assertEqual(S.parse_correction("nonsense", "x"),
                         {"reply": "", "corrections": [], "fact": ""})
        body = S.correct_request(self.chars[0], "note", "answer", "it", W.new_state())
        self.assertIn("in Italian", body["messages"][0]["content"])

    def test_answer(self):
        self.assertEqual(S.parse_answer('{"reply": "Nice.", "tip": "t", "fact": ""}'),
                         {"reply": "Nice.", "tip": "t", "fact": ""})
        self.assertEqual(S.parse_answer("Just text.")["reply"], "Just text.")
        body = S.answer_request(self.chars[2], "Why?", "because", "de", W.new_state())
        self.assertIn("in German", body["messages"][0]["content"])


@unittest.skipIf(V is None, "GTK non disponibile")
class Voices(unittest.TestCase):
    def test_same_protocol_as_rusca_piper(self):
        """Il protocollo di ruscapiper-stream è quello di rusca_piper.py."""
        src = open(os.path.join(REPO, "apps", "ruscamark", "rusca_piper.py"), encoding="utf-8").read()
        self.assertIn(f'_HEADER = struct.Struct("{V.HEADER.format}")', src)
        self.assertIn(f"FLAG_LAST, FLAG_ERROR = {V.FLAG_LAST}, {V.FLAG_ERROR}", src)
        self.assertIn('b"RPS1"', src)
        self.assertIn(V.STREAM.split("RUSCAPIPER_STREAM", 1)[-1].split("/")[-1], src)

    def test_assign(self):
        chars = W.characters()
        vs = ["/v/en_US-lessac-medium.onnx", "/v/en_GB-alba-medium.onnx",
              "/v/en_US-ryan-high.onnx"]
        got = V.assign(chars, vs)
        self.assertEqual(got, {"programmer": vs[2], "professor": vs[0], "organizer": vs[1]})
        one = V.assign(chars, vs[:1])
        self.assertEqual(set(one.values()), {vs[0]})           # una voce sola: per tutti
        self.assertEqual(V.assign(chars, []), {c["id"]: None for c in chars})

    def test_english_voices_and_render(self):
        with tempfile.TemporaryDirectory() as d:
            voices = os.path.join(d, "voices")
            os.makedirs(voices)
            for name, lang in (("en_US-ryan-high", "en"), ("it_IT-paola-medium", "it"),
                               ("strana", "en")):
                open(os.path.join(voices, name + ".onnx"), "wb").close()
                with open(os.path.join(voices, name + ".onnx.json"), "w") as f:
                    json.dump({"language": {"family": lang}, "audio": {"sample_rate": 16000}}, f)
            saved = (V.VOICE_DIRS, V.STREAM)
            V.VOICE_DIRS = (voices,)
            V.STREAM = base._exe(os.path.join(d, "ruscapiper-stream"), FAKE_PIPER)
            try:
                found = sorted(os.path.basename(p) for p in V.english_voices())
                self.assertEqual(found, ["en_US-ryan-high.onnx", "strana.onnx"])
                out = os.path.join(d, "notti", "notte-1.wav")
                got = []
                r = V.Renderer()
                lines = [("programmer", "One two three four."), ("organizer", "Five six.")]
                vmap = {"programmer": os.path.join(voices, "en_US-ryan-high.onnx"),
                        "organizer": os.path.join(voices, "strana.onnx")}
                r.render(lines, vmap, {"programmer": 1.0, "organizer": 2.0}, out,
                         lambda e, s: got.append((e, s)))
                self.assertTrue(base.Media.wait(self, lambda: got))
                error, segments = got[0]
                self.assertIsNone(error)
                self.assertEqual([t for _a, _b, t in segments], ["One two three four.", "Five six."])
                a0, b0, _ = segments[0]
                a1, b1, _ = segments[1]
                self.assertEqual(a0, V.LEAD_MS)
                self.assertAlmostEqual(b0 - a0, 240, delta=3)       # 4 parole × 60 ms
                self.assertAlmostEqual(b1 - a1, 240, delta=3)       # 2 parole × 60 ms × 2
                self.assertAlmostEqual(a1 - b0, V.GAP_MS, delta=2)
                self.assertEqual(stat.S_IMODE(os.stat(out).st_mode), 0o600)
                import wave
                with wave.open(out) as w:
                    self.assertEqual(w.getframerate(), V.RATE)
                    self.assertAlmostEqual(w.getnframes() * 1000 / V.RATE, b1 + V.GAP_MS, delta=3)
                # Una voce che manca: errore, nessun file a metà.
                got.clear()
                r.render([("professor", "Hi.")], vmap, {}, out + "2", lambda e, s: got.append(e))
                self.assertTrue(base.Media.wait(self, lambda: got))
                self.assertEqual(got[0].key, "err_no_voice")
                self.assertFalse(os.path.exists(out + "2"))
            finally:
                V.VOICE_DIRS, V.STREAM = saved


def _buttons(widget, out=None):
    out = [] if out is None else out
    if isinstance(widget, Gtk.Button):
        out.append(widget)
    child = widget.get_first_child()
    while child is not None:
        _buttons(child, out)
        child = child.get_next_sibling()
    return out


def _find(widget, kind):
    if isinstance(widget, kind):
        return widget
    child = widget.get_first_child()
    while child is not None:
        found = _find(child, kind)
        if found is not None:
            return found
        child = child.get_next_sibling()
    return None


def _label(button):
    child = button.get_child()
    if isinstance(child, Gtk.Label):
        return child.get_label()
    if isinstance(child, Adw.ButtonContent):
        return child.get_label()
    return button.get_label() or ""


@unittest.skipIf(ui is None or base.P is None or base.FFMPEG is None,
                 "GTK, GStreamer o FFmpeg non disponibili")
class Room(base.Window):
    """La finestra vera, con tutti i motori finti: una notte intera."""

    @classmethod
    def setUpClass(cls):
        if Gdk.Display.get_default() is None:
            raise unittest.SkipTest("nessuno schermo (prova con xvfb-run)")
        Adw.init()
        cls.app = Adw.Application(application_id="org.ruscalinux.Test.RuscaEnglishStanza",
                                  flags=Gio.ApplicationFlags.NON_UNIQUE)
        cls.app.register(None)

    # I test di base.Window non si ripetono qui.
    test_listen_and_dictate = test_no_model = test_stop_transcription = None
    test_subtitles_next_to_file = test_subtitles_off = test_subtitles_inside_file = None
    test_review = test_repeat_aloud = test_translate = None

    def setUp(self):
        super().setUp()
        t = self.tmp.name
        self.saved += [(V, "VOICE_DIRS", V.VOICE_DIRS), (V, "STREAM", V.STREAM)]
        voices = os.path.join(t, "voices")
        os.makedirs(voices)
        for name in ("en_US-ryan-high", "en_GB-alba-medium"):
            open(os.path.join(voices, name + ".onnx"), "wb").close()
            with open(os.path.join(voices, name + ".onnx.json"), "w") as f:
                json.dump({"language": {"family": "en"}}, f)
        V.VOICE_DIRS = (voices,)
        V.STREAM = base._exe(os.path.join(t, "ruscapiper-stream"), FAKE_PIPER)
        base._exe(os.path.join(ui.whisper.ENGINE_DIRS[0], "llama-server"), FAKE_LLAMA)
        self.requests = os.environ["FAKE_LLAMA"] = os.path.join(t, "llama")
        os.environ["FAKE_SCRIPT"] = os.path.join(t, "script")
        with open(os.environ["FAKE_SCRIPT"], "w") as f:
            f.write(SCRIPT)
        os.makedirs(ui.translate.engine.MODEL_DIRS[0])
        self.model = os.path.join(ui.translate.engine.MODEL_DIRS[0], "small.gguf")
        open(self.model, "wb").close()
        self.lib = base._fake_vosk(t)
        # La stanza legge lo stato da capo: la finestra è nuova, XDG_DATA_HOME anche.
        self.win.room.state = W.load_state()
        # I dialoghi di libadwaita si chiudono (segnale «closed») solo sopra una
        # finestra mostrata.
        self.win.present()

    def tearDown(self):
        self.win.translator.close()
        for k in ("FAKE_LLAMA", "FAKE_SCRIPT", "FAKE_VOSK_TEXT"):
            os.environ.pop(k, None)
        super().tearDown()

    def light(self):
        if self.lib is None:
            self.skipTest("serve gcc per la libvosk.so finta")
        ui.voice.vosk.LIB_DIRS = (self.lib,)
        base._vosk_model(ui.voice.vosk.MODEL_DIRS[0])
        self.win._set("llm_model", self.model)

    def dialog_buttons(self):
        return _buttons(self.win.room.dialog.get_child())

    def test_dark_room(self):
        win = self.win
        win.lookup_action("room").activate(None)
        self.assertEqual(win.stack.get_visible_child_name(), "room")
        room = win.room
        self.assertTrue(room.dark.get_visible())
        self.assertEqual(len(room._dark_rows), 2)              # modello e Vosk (Piper finto c'è)
        vosk_row = room._dark_rows[1]
        self.assertIn("vosk-model-small-en-us-0.15", vosk_row.get_subtitle())
        self.assertFalse(room.steps.get_visible())
        self.assertFalse(self.enabled("room"))
        win.lookup_action("back").activate(None)
        self.assertEqual(win.stack.get_visible_child_name(), "empty")

    def test_room_without_models(self):
        """Senza modello linguistico né Vosk la stanza si usa lo stesso:
        scena inclusa, quiz, risposta scritta salvata; la tappa a voce non
        serve per finire la notte."""
        win = self.win
        room = win.room
        win.cfg["autoplay"] = False
        win.show_room()
        self.assertTrue(room.dark.get_visible())                 # funzioni facoltative
        self.assertTrue(room.who.get_visible())
        room.set_name("Nunzio")
        self.assertTrue(room.steps.get_visible())
        self.assertFalse(room.step_rows["voice"][0].get_sensitive())
        room.open_step("scene")
        self.assertTrue(self.wait(lambda: W.load_state()["nights"]["1"]["script"], 40),
                        self.errors)
        night = W.load_state()["nights"]["1"]
        self.assertEqual(night["script"], W.local_scene(W.night_plan(1),
                                                        W.pick_expressions(room.state,
                                                                           room.exprs)))
        self.assertTrue(night["question"].endswith("?"))
        self.assertFalse(os.path.exists(self.requests) and _read_lines(self.requests))
        room.state = W.load_state()
        W.mark_done(room.state, "scene")
        W.mark_done(room.state, "meaning")
        room.save()
        win.show_room()
        # Il biglietto: la domanda della scena, la risposta si salva com'è.
        room.open_step("note")
        self.assertTrue(self.wait(lambda: room.dialog is not None, 5))
        view = _find(room.dialog.get_child(), Gtk.TextView)
        view.get_buffer().set_text("I would look for the owner.")
        save = next(b for b in self.dialog_buttons() if _label(b) == ui._("note_save"))
        save.emit("clicked")
        st = W.load_state()
        self.assertEqual(st["nights"]["1"]["local_answer"], "I would look for the owner.")
        self.assertIn("note", st["nights"]["1"]["done"])
        self.assertTrue(self.wait(lambda: room.dialog is None, 5))
        self.assertTrue(room.end_btn.get_visible())             # senza la tappa a voce

    def test_a_whole_night(self):
        win = self.win
        room = win.room
        self.light()
        win.cfg["autoplay"] = False
        win.show_room()
        self.assertFalse(room.dark.get_visible())
        self.assertTrue(room.who.get_visible())                 # chi sei?
        room.set_name("  Nunzio  ")
        self.assertEqual(room.state["name"], "Nunzio")
        self.assertTrue(room.steps.get_visible())
        self.assertFalse(room.step_rows["note"][0].get_sensitive())   # prima la scena

        # 1. La scena: scritta, letta dalle voci, aperta nell'ascolto.
        room.open_step("scene")
        self.assertTrue(self.wait(lambda: win.stack.get_visible_child_name() == "listen", 40),
                        self.errors)
        self.assertEqual(self.errors, [])
        night = W.load_state()["nights"]["1"]
        self.assertEqual(len(night["script"]), 8)               # «Narrator» non parla
        self.assertEqual(night["question"], "So, Nunzio, what brings you to this house?")
        self.assertEqual(len(night["audio"]), 8)
        self.assertEqual(len(win.sentences), len(L.sentences(night["audio"])))
        self.assertTrue(win.sentences[0]["text"].startswith("Right, everyone"))
        # Due battute di personaggi diversi non diventano mai una frase sola.
        self.assertFalse(any("Abe" in s["text"] and "terminal" in s["text"] and "Tea" in s["text"]
                             for s in win.sentences))
        path = ui.stanza_ui.scene_path(1)
        self.assertEqual(win.media, path)
        self.assertEqual(L.load_project(path)["model"], "scena|1")
        self.assertIn("Notte 1" if ui.LANG.startswith("it") else "1", win.title.get_subtitle())
        self.assertEqual(len(_read_lines(self.requests)), 1)    # nessuna nuova versione
        # La tappa è fatta solo quando la si conclude, dall'ultima frase.
        self.assertNotIn("scene", W.load_state()["nights"]["1"]["done"])
        self.assertFalse(win.scene_done.get_visible())
        while win.index < len(win.sentences) - 1:
            win.lookup_action("next").activate(None)
        self.assertTrue(win.scene_done.get_visible())
        win.scene_done.emit("clicked")
        self.assertEqual(win.stack.get_visible_child_name(), "room")
        self.assertIn("scene", W.load_state()["nights"]["1"]["done"])
        # Riaperta: niente nuove richieste né nuove voci.
        room.open_step("scene")
        self.assertEqual(win.stack.get_visible_child_name(), "listen")
        self.assertEqual(len(_read_lines(self.requests)), 1)

        # 2. Che cosa vuol dire davvero? Una giusta, una sbagliata, una giusta.
        win.show_room()
        room.open_step("meaning")
        exprs = W.pick_expressions(room.state, room.exprs)
        for i, e in enumerate(exprs):
            right = W.localized(e["meaning"], ui.LANG)
            wrong = W.localized(e["trap"], ui.LANG)
            pick = wrong if i == 1 else right
            b = next(b for b in self.dialog_buttons() if _label(b) == pick)
            b.emit("clicked")
            nxt = next(b for b in self.dialog_buttons() if _label(b) == ui._("meaning_next"))
            self.assertTrue(nxt.get_visible())
            nxt.emit("clicked")
        self.assertTrue(self.wait(lambda: room.dialog is None, 5))
        st = W.load_state()
        self.assertIn("meaning", st["nights"]["1"]["done"])
        # Imparate solo quelle con la risposta giusta.
        self.assertEqual(sorted(st["learned"]),
                         sorted(e["id"] for i, e in enumerate(exprs) if i != 1))
        self.assertEqual([c["word"] for c in L.load_review()], [exprs[1]["text"]])

        # 3. Il biglietto: scritto da Isla, risposta, correzioni vere soltanto.
        room.open_step("note")
        self.assertTrue(self.wait(lambda: room.dialog is not None, 20), self.errors)
        view = _find(room.dialog.get_child(), Gtk.TextView)
        view.get_buffer().set_text("Yes, I am agree. The tea was mine.")
        send = next(b for b in self.dialog_buttons() if _label(b) == ui._("note_send"))
        send.emit("clicked")
        self.assertTrue(self.wait(lambda: "note" in W.load_state()["nights"]["1"]["done"], 20),
                        self.errors)
        st = W.load_state()
        self.assertEqual(st["notes"][0]["corrections"],
                         [{"wrong": "I am agree", "right": "I agree", "why": "agree e un verbo"}])
        self.assertEqual(st["memories"]["organizer"], ["Nunzio makes a Linux distribution"])
        self.assertIn("I agree", [c["word"] for c in L.load_review()])
        room.close_dialog()
        self.assertTrue(self.wait(lambda: room.dialog is None, 5))

        # 4. La risposta a voce: Vosk sente, Isla reagisce e lo dice.
        os.environ["FAKE_VOSK_TEXT"] = "i live here alone"
        room.open_step("voice")
        speak = next(b for b in self.dialog_buttons() if _label(b) == ui._("voice_answer"))
        speak.emit("clicked")
        self.assertTrue(self.wait(lambda: "voice" in W.load_state()["nights"]["1"]["done"], 20),
                        self.errors)
        self.assertIn("You live alone here?", room.voice_reply.get_label())
        self.assertIn("Bene!", room.voice_reply.get_label())
        self.assertTrue(self.wait(lambda: room.room_player is not None, 10))
        room.close_dialog()
        self.assertTrue(self.wait(lambda: room.dialog is None, 5))

        # La notte finisce.
        self.assertTrue(room.end_btn.get_visible())
        room.end_btn.emit("clicked")
        st = W.load_state()
        self.assertEqual(st["night"], 2)
        self.assertTrue(os.path.isfile(path))                   # la scena resta
        self.assertFalse(room.end_btn.get_visible())
        self.assertGreaterEqual(W.neurons(st), 2)             # le due giuste
        kinds = [r.split(".")[0] for r in _read_lines(self.requests)]
        self.assertEqual(len(kinds), 4)                          # scena, biglietto, correzione, voce

    def test_bad_scene_twice(self):
        """Un copione inservibile: si chiede una nuova versione, poi si dice."""
        win = self.win
        room = win.room
        self.light()
        with open(os.environ["FAKE_SCRIPT"], "w") as f:
            f.write("Narrator: nothing.\n")
        win.show_room()
        room.set_name("Nunzio")
        room.open_step("scene")
        self.assertTrue(self.wait(lambda: self.errors, 30))
        self.assertEqual(self.errors, [ui._("room_scene_failed")])
        self.assertEqual(len(_read_lines(self.requests)), 2)
        self.assertEqual(room.busy, "")
        self.assertEqual(W.load_state()["nights"]["1"]["script"], [])


L = base.L


def _read_lines(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().splitlines()
    except OSError:
        return []


if __name__ == "__main__":
    unittest.main()
