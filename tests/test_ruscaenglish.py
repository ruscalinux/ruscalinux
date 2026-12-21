# RuscaLinux OS Apps — test di RuscaEnglish — GPL-3.0-or-later
# python3 -m unittest tests/test_ruscaenglish.py   (dalla radice del repository)
# La finestra si prova solo con uno schermo: xvfb-run python3 -m unittest ...
#
# Senza motori veri: whisper-cli è un programma finto che scrive una
# trascrizione nota; ffmpeg è quello di Debian (serve per l'audio di prova).

import ast
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(REPO, "apps", "ruscaenglish")
sys.path.insert(0, APP)

import rusca_listen as L  # noqa: E402

try:
    import gi
    gi.require_version("Gst", "1.0")
    from gi.repository import GLib
    import listen_player as P
    if not P.available():
        P = None
except (ImportError, ValueError):
    P = None

try:
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, Gio
    import ruscaenglish as ui
except (ImportError, ValueError, NameError):
    ui = None

FFMPEG = shutil.which("ffmpeg")


def _read(path, mode="r"):
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()


def _tone(path, seconds=6, video=False):
    """Un file di prova: un tono, con o senza video."""
    cmd = [FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi",
           "-i", f"sine=frequency=440:duration={seconds}"]
    if video:
        cmd += ["-f", "lavfi", "-i", f"testsrc=size=160x120:rate=10:duration={seconds}",
                "-shortest", "-c:v", "libx264" if path.endswith(".mp4") else "libvpx"]
    cmd += ["-c:a", {"ogg": "libvorbis", "mp4": "aac", "mkv": "libopus"}[path.rsplit(".", 1)[1]],
            path]
    subprocess.run(cmd, check=True)


FAKE_WHISPER = r'''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
opt = lambda name: args[args.index(name) + 1]
assert opt("-l") == "en", args
assert os.path.isfile(opt("-f")) and "-oj" in args, args
runs = os.environ["FAKE_RUNS"]
open(runs, "a").write("x")
segments = [
    (0, 1500, "So, what are you gonna do about it?"),
    (1500, 2600, "I dunno."),
    (2700, 4300, "Mr. Smith said we should wait until tomorrow."),
    (4400, 5800, "It's three o'clock, isn't it?"),
]
data = {"result": {"language": "en"}, "transcription": [
    {"offsets": {"from": a, "to": b}, "text": " " + t} for a, b, t in segments]}
sys.stderr.write("whisper_full_with_state: progress = 100%\n")
open(opt("-of") + ".json", "w", encoding="utf-8").write(json.dumps(data))
sys.stderr.write("whisper_print_timings:    total time = 120.0 ms\n")
'''


class Files(unittest.TestCase):
    """Parti che non hanno bisogno di GTK né di GStreamer."""

    def test_shared_copies(self):
        for name, other in (("rusca_whisper.py", "ruscavox"), ("rusca_models.py", "ruscamodels"),
                            ("style.css", "ruscavox")):
            with self.subTest(file=name):
                self.assertEqual(_read(os.path.join(APP, name), "rb"),
                                 _read(os.path.join(REPO, "apps", other, name), "rb"))

    def test_no_network_modules(self):
        net = {"socket", "http", "urllib", "requests", "ssl", "ftplib", "smtplib", "asyncio"}
        for name in ("ruscaenglish.py", "rusca_listen.py", "listen_player.py"):
            tree = ast.parse(_read(os.path.join(APP, name)))
            for node in ast.walk(tree):
                mods = []
                if isinstance(node, ast.Import):
                    mods = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    mods = [node.module]
                for m in mods:
                    with self.subTest(file=name, module=m):
                        self.assertNotIn(m.split(".")[0], net)

    def test_work_dir_not_changed_at_import(self):
        """Il modulo comune non si tocca all'import: nei test di tutti i tool,
        nello stesso processo, rusca_whisper è condiviso con RuscaDubbing."""
        src = _read(os.path.join(APP, "ruscaenglish.py"))
        self.assertNotIn("\nwhisper.WORK_DIR =", src)

    def test_version(self):
        mk = _read(os.path.join(APP, "make-deb.sh"))
        ver = mk.split('VER="', 1)[1].split('"', 1)[0]
        self.assertIn(f'APP_VERSION = "{ver}"', _read(os.path.join(APP, "ruscaenglish.py")))
        for name in ("rusca_listen.py", "listen_player.py"):
            self.assertIn(ver, _read(os.path.join(APP, name)).splitlines()[1])


class Sentences(unittest.TestCase):
    def test_split_and_times(self):
        s = L.sentences([(0, 4000, "Hello there. How are you? Fine, thanks.")])
        self.assertEqual([x["text"] for x in s], ["Hello there.", "How are you?", "Fine, thanks."])
        self.assertEqual(s[0]["start"], 0)
        self.assertEqual(s[-1]["end"], 4000)
        self.assertTrue(0 < s[0]["end"] < s[1]["end"] < 4000)
        # Un pezzo troppo breve si unisce al successivo.
        s = L.sentences([(0, 1500, "Hi. How are you today?")])
        self.assertEqual([x["text"] for x in s], ["Hi. How are you today?"])

    def test_abbreviations_do_not_split(self):
        s = L.sentences([(0, 5000, "Mr. Smith and Dr. Jones met e.g. at noon. Then they left.")])
        self.assertEqual(s[0]["text"], "Mr. Smith and Dr. Jones met e.g. at noon.")

    def test_open_pieces_join(self):
        s = L.sentences([(0, 900, "Maybe"), (1000, 2500, "until tomorrow."), (5000, 6000, "Yes.")])
        self.assertEqual([x["text"] for x in s], ["Maybe until tomorrow.", "Yes."])
        self.assertEqual((s[0]["start"], s[0]["end"]), (0, 2500))

    def test_long_line_is_divided(self):
        text = "and then we went on talking about the kernel, the drivers and the packages " * 6
        s = L.sentences([(0, 40000, text)])
        self.assertGreater(len(s), 2)
        for x in s:
            self.assertLessEqual(x["end"] - x["start"], L.MAX_MS)
            self.assertLessEqual(len(x["text"]), L.MAX_CHARS)
        self.assertEqual(" ".join(x["text"] for x in s).split(), text.split())

    def test_empty(self):
        self.assertEqual(L.sentences([(0, 100, "  "), ]), [])

    def test_play_window(self):
        self.assertEqual(L.play_window({"start": 100, "end": 1000}), (0, 1350))
        self.assertEqual(L.play_window({"start": 5000, "end": 6000}, 6100), (4800, 6100))


class Dictation(unittest.TestCase):
    def states(self, expected, typed):
        return [s for _w, s in L.compare(expected, typed)["words"] if s]

    def test_exact_and_punctuation(self):
        r = L.compare("So, what are you doing?", "so what are you doing")
        self.assertEqual((r["ok"], r["total"], r["score"]), (5, 5, 1.0))

    def test_reduced_forms_and_contractions(self):
        ok = [L.OK] * 3
        self.assertEqual(self.states("I'm gonna go", "I am going to go"), ok)
        self.assertEqual(self.states("I am going to go", "im gonna go"), [L.OK] * 5)
        self.assertEqual(self.states("We don't know", "we do not know"), ok)
        self.assertEqual(self.states("They can't stay", "they cannot stay"), ok)

    def test_numbers(self):
        self.assertEqual(self.states("At 3 o'clock", "at three o'clock"), [L.OK] * 3)
        self.assertEqual(self.states("Room 21", "room twenty-one"), [L.OK] * 2)

    def test_homophones_and_typos_are_close(self):
        self.assertEqual(self.states("Put it over there.", "put it over their"),
                         [L.OK, L.OK, L.OK, L.CLOSE])
        self.assertEqual(self.states("It's late", "its late"), [L.CLOSE, L.OK])
        self.assertEqual(self.states("The kernel maintainers", "the kernal maintainers"),
                         [L.OK, L.CLOSE, L.OK])

    def test_missed_and_extra(self):
        r = L.compare("I really want to see it", "I want see")
        self.assertEqual([s for _w, s in r["words"]],
                         [L.OK, L.MISSED, L.OK, L.MISSED, L.OK, L.MISSED])
        self.assertEqual(r["extra"], 0)
        self.assertEqual(L.compare("Hello", "hello world")["extra"], 1)

    def test_keeps_original_words(self):
        r = L.compare("Well, it's fine — really.", "well it's fine really")
        self.assertEqual([w for w, _s in r["words"]], ["Well,", "it's", "fine", "—", "really."])
        self.assertIsNone(r["words"][3][1])          # solo punteggiatura: non conta
        self.assertEqual(r["total"], 4)

    def test_nothing_typed(self):
        r = L.compare("Hello there", "")
        self.assertEqual((r["ok"], r["score"]), (0, 0.0))


class Store(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = os.path.join(self.tmp.name, "ascolto")
        self.media = os.path.join(self.tmp.name, "talk.ogg")
        with open(self.media, "wb") as f:
            f.write(b"x" * 10)
        self.model = os.path.join(self.tmp.name, "ggml-base.en.bin")
        with open(self.model, "wb") as f:
            f.write(b"m" * 5)

    def tearDown(self):
        self.tmp.cleanup()

    def test_save_load_and_permissions(self):
        p = L.load_project(self.media, self.base)
        self.assertEqual(p["transcripts"], {})
        L.set_transcript(p, self.model, [(0, 1000, "Hello.")])
        p["pos"] = 3
        L.record(p, 3, score=0.5)
        L.record(p, 3, score=0.25, shown=True)
        L.save_project(p, self.base)
        self.assertEqual(stat.S_IMODE(os.stat(self.base).st_mode), 0o700)
        path = os.path.join(self.base, p["key"] + ".json")
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        q = L.load_project(self.media, self.base)
        self.assertEqual(q["pos"], 3)
        self.assertEqual(L.transcript(q, self.model), [[0, 1000, "Hello."]])
        self.assertEqual(L.transcript(q), [[0, 1000, "Hello."]])
        self.assertIsNone(L.transcript(q, os.path.join(self.tmp.name, "altro.bin")))
        self.assertEqual(q["results"]["3"], {"best": 0.5, "shown": True})
        self.assertEqual(L.done_count(q), 1)
        self.assertEqual([x["title"] for x in L.recent(base=self.base)], ["talk.ogg"])

    def test_changed_file_starts_again(self):
        p = L.load_project(self.media, self.base)
        L.set_transcript(p, self.model, [(0, 1000, "Hello.")])
        L.save_project(p, self.base)
        time.sleep(0.01)
        with open(self.media, "ab") as f:
            f.write(b"more")
        self.assertEqual(L.load_project(self.media, self.base)["transcripts"], {})
        self.assertEqual(L.recent(base=self.base), [])

    def test_forget(self):
        p = L.load_project(self.media, self.base)
        L.set_transcript(p, self.model, [(0, 1000, "Hello.")])
        L.save_project(p, self.base)
        L.forget_project(p, self.base)
        self.assertEqual(L.recent(base=self.base), [])
        L.forget_project(p, self.base)               # due volte: nessun errore


@unittest.skipIf(P is None, "GStreamer non disponibile")
@unittest.skipIf(FFMPEG is None, "FFmpeg non disponibile")
class Player(unittest.TestCase):
    """Il lettore vero, con un'uscita audio finta che rispetta i tempi."""

    @classmethod
    def setUpClass(cls):
        os.environ["RUSCAENGLISH_AUDIO_SINK"] = "fakesink sync=true"
        cls.tmp = tempfile.TemporaryDirectory()
        cls.files = {}
        for name, video in (("audio.ogg", False), ("video.mp4", True), ("video.mkv", True)):
            path = os.path.join(cls.tmp.name, name)
            try:
                _tone(path, video=video)
            except subprocess.CalledProcessError:
                continue
            cls.files[name] = path
        cls.silent = os.path.join(cls.tmp.name, "muto.mkv")
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        "testsrc=size=160x120:rate=10:duration=2", "-c:v", "libvpx",
                        cls.silent], check=True)

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("RUSCAENGLISH_AUDIO_SINK", None)
        cls.tmp.cleanup()

    def run_loop(self, cond, seconds=10):
        ctx = GLib.MainContext.default()
        end = time.monotonic() + seconds
        while time.monotonic() < end and not cond():
            ctx.iteration(False)
            time.sleep(0.005)
        return cond()

    def timed(self, p, start, end, rate):
        events = []
        p.on_state = lambda playing: events.append((playing, time.monotonic()))
        p.play(start, end, rate)
        self.assertTrue(self.run_loop(lambda: len(events) >= 2), "non finisce")
        return events[1][1] - events[0][1]

    def test_segments_and_speed(self):
        for name, path in self.files.items():
            with self.subTest(file=name):
                p = P.SentencePlayer()
                try:
                    p.load(path)
                    self.assertTrue(self.run_loop(lambda: p.ready), "non si apre")
                    self.assertTrue(p.keeps_pitch)
                    self.assertAlmostEqual(p.duration_ms() / 1000, 6, delta=0.2)
                    self.assertAlmostEqual(self.timed(p, 1000, 2000, 1.0), 1.0, delta=0.25)
                    self.assertAlmostEqual(self.timed(p, 1000, 2000, 0.75), 1.33, delta=0.25)
                    # Fermata a metà: on_state(False) subito.
                    events = []
                    p.on_state = events.append
                    p.play(3000, 5000, 1.0)
                    p.stop()
                    self.assertEqual(events, [True, False])
                finally:
                    p.close()

    def test_no_audio(self):
        errors = []
        p = P.SentencePlayer(on_error=errors.append)
        try:
            p.load(self.silent)
            self.assertTrue(self.run_loop(lambda: errors), "nessun errore")
            self.assertEqual(errors[0].key, "err_no_audio")
        finally:
            p.close()


@unittest.skipIf(ui is None, "GTK 4 e libadwaita non disponibili")
@unittest.skipIf(P is None or FFMPEG is None, "GStreamer o FFmpeg non disponibili")
class Window(unittest.TestCase):
    """La finestra vera, con whisper-cli finto e un file audio di prova."""

    @classmethod
    def setUpClass(cls):
        if Gdk.Display.get_default() is None:
            raise unittest.SkipTest("nessuno schermo (prova con xvfb-run)")
        Adw.init()
        # Una sola applicazione per tutta la classe, con un ID suo: con il bus
        # di sessione, una seconda applicazione anonima nello stesso processo
        # non si registra (/org/gtk/Application/anonymous è già esportato).
        cls.app = Adw.Application(application_id="org.ruscalinux.Test.RuscaEnglish",
                                  flags=Gio.ApplicationFlags.NON_UNIQUE)
        cls.app.register(None)

    def setUp(self):
        os.environ["RUSCAENGLISH_AUDIO_SINK"] = "fakesink sync=true"
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        engines = os.path.join(t, "motori")
        os.makedirs(engines)
        p = os.path.join(engines, "whisper-cli")
        with open(p, "w", encoding="utf-8") as f:
            f.write(FAKE_WHISPER)
        os.chmod(p, 0o755)
        self.runs = os.environ["FAKE_RUNS"] = os.path.join(t, "runs")
        models = os.path.join(t, "whisper")
        os.makedirs(models)
        with open(os.path.join(models, "ggml-base.en.bin"), "wb") as f:
            f.write(b"x")
        self.media = os.path.join(t, "talk.ogg")
        _tone(self.media)
        w = ui.whisper
        self.saved = [(mod, name, getattr(mod, name)) for mod, name in (
            (w, "ENGINE_DIRS"), (w, "FFMPEG_PATHS"), (w, "WORK_DIR"), (w, "MODEL_DIRS"),
            (w, "USER_MODEL_DIR"), (ui, "WORK_DIR"), (ui, "CONFIG_DIR"), (ui, "CONFIG_FILE"))]
        self.saved_env = os.environ.get("XDG_DATA_HOME")
        os.environ["XDG_DATA_HOME"] = os.path.join(t, "data")
        w.ENGINE_DIRS, w.FFMPEG_PATHS = (engines,), (FFMPEG,)
        ui.WORK_DIR, w.MODEL_DIRS, w.USER_MODEL_DIR = os.path.join(t, "lavoro"), (models,), models
        ui.CONFIG_DIR = os.path.join(t, "config")
        ui.CONFIG_FILE = os.path.join(ui.CONFIG_DIR, "settings.json")
        self.win = ui.EnglishWindow(self.app)
        self.errors = []
        self.win._show_error = lambda heading, detail="", log=False: self.errors.append(heading)

    def tearDown(self):
        self.win._force_close = True
        self.win.close()
        self.wait(lambda: False, 0.2)
        for mod, name, value in self.saved:
            setattr(mod, name, value)
        if self.saved_env is None:
            os.environ.pop("XDG_DATA_HOME", None)
        else:
            os.environ["XDG_DATA_HOME"] = self.saved_env
        os.environ.pop("RUSCAENGLISH_AUDIO_SINK", None)
        self.tmp.cleanup()

    def wait(self, cond, seconds=20):
        ctx = GLib.MainContext.default()
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            while ctx.pending():
                ctx.iteration(False)
            if cond():
                return True
            time.sleep(0.01)
        return cond()

    def enabled(self, name):
        return self.win.lookup_action(name).get_enabled()

    def labels(self):
        out, child = [], self.win.words.get_first_child()
        while child is not None:
            label = child.get_child()
            out.append((label.get_text(), [c for c in ("success", "warning", "error", "dim-label")
                                            if label.has_css_class(c)]))
            child = child.get_next_sibling()
        return out

    def test_listen_and_dictate(self):
        win = self.win
        self.assertEqual(win.stack.get_visible_child_name(), "empty")
        self.assertFalse(win.banner.get_revealed())
        self.assertFalse(self.enabled("listen"))
        win.cfg["autoplay"] = False
        win.open_path(self.media)
        self.assertEqual(win.stack.get_visible_child_name(), "work")
        self.assertTrue(self.wait(lambda: win.stack.get_visible_child_name() == "listen"),
                        f"la trascrizione non finisce: {self.errors}")
        self.assertEqual(self.errors, [])
        # «I dunno.» è troppo breve da sola: si unisce alla frase dopo.
        self.assertEqual([s["text"] for s in win.sentences],
                         ["So, what are you gonna do about it?",
                          "I dunno. Mr. Smith said we should wait until tomorrow.",
                          "It's three o'clock, isn't it?"])
        self.assertEqual(win.counter.get_label(), ui._("counter", i=1, n=3))
        self.assertFalse(self.enabled("previous"))
        self.assertTrue(self.enabled("next") and self.enabled("listen"))
        # La frase è nascosta: un trattino per lettera, nessuna parola vera.
        hidden = self.labels()
        self.assertEqual(len(hidden), 8)
        self.assertTrue(all(c == ["dim-label"] and set(t) == {"‒"} for t, c in hidden))

        # Ascolto: suona e finisce da solo.
        self.assertTrue(self.wait(lambda: win.player.ready))
        win.lookup_action("listen").activate(None)
        self.assertTrue(win.player.playing)
        self.assertTrue(self.wait(lambda: not win.player.playing, 5))

        # Dettato con una forma piena per «gonna» e una parola persa.
        win.entry.set_text("so what are you going to do about")
        win.lookup_action("check").activate(None)
        words = self.labels()
        self.assertEqual(words[-1], ("it?", ["error"]))
        self.assertEqual(words[4], ("gonna", ["success"]))
        self.assertEqual(win.result_label.get_label(), ui._("result", ok=7, total=8))
        self.assertTrue(win.legend.get_visible())

        # Avanti e indietro; la posizione si salva.
        win.lookup_action("next").activate(None)
        self.assertEqual(win.index, 1)
        self.assertEqual(win.entry.get_text(), "")
        win.lookup_action("reveal").activate(None)
        self.assertEqual([t for t, _c in self.labels()][:3], ["I", "dunno.", "Mr."])
        win.lookup_action("speed").activate(GLib.Variant("s", "0.75"))
        self.assertEqual(win.cfg["speed"], 0.75)
        win.close_file()
        self.assertEqual(win.stack.get_visible_child_name(), "empty")
        self.assertTrue(win.recent_group.get_visible())

        # Riaperto: niente nuova trascrizione, si riprende dalla frase 2.
        win.open_path(self.media)
        self.assertEqual(win.stack.get_visible_child_name(), "listen")
        self.assertEqual(win.index, 1)
        self.assertEqual(_read(self.runs), "x")
        done = L.load_project(self.media)
        self.assertEqual(L.done_count(done), 2)

    def test_no_model(self):
        shutil.rmtree(ui.whisper.MODEL_DIRS[0])
        os.makedirs(ui.whisper.MODEL_DIRS[0])
        self.win._refresh_models()
        self.assertTrue(self.win.banner.get_revealed())
        self.win.open_path(self.media)
        self.assertEqual(self.win.stack.get_visible_child_name(), "empty")
        self.assertEqual(self.errors, [ui._("err_no_model")])

    def test_stop_transcription(self):
        win = self.win
        slow = FAKE_WHISPER.replace('runs = os.environ["FAKE_RUNS"]',
                                    'import time; time.sleep(30); runs = os.environ["FAKE_RUNS"]')
        with open(os.path.join(ui.whisper.ENGINE_DIRS[0], "whisper-cli"), "w") as f:
            f.write(slow)
        win.open_path(self.media)
        self.assertTrue(self.wait(lambda: win.transcriber.running, 5))
        self.assertTrue(win._on_close())                  # chiede conferma
        win.lookup_action("stop").activate(None)
        self.assertTrue(self.wait(lambda: win.stack.get_visible_child_name() == "empty", 10))
        self.assertFalse(os.path.exists(self.runs))


if __name__ == "__main__":
    unittest.main()
