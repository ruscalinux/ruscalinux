# RuscaLinux OS Apps — test di RuscaEnglish — GPL-3.0-or-later
# python3 -m unittest tests/test_ruscaenglish.py   (dalla radice del repository)
# La finestra si prova solo con uno schermo: xvfb-run python3 -m unittest ...
#
# Senza motori veri: whisper-cli è un programma finto che scrive una
# trascrizione nota; ffmpeg è quello di Debian (serve per l'audio di prova).
# Per «ripeti a voce» pw-record è un programma finto e libvosk.so una
# libreria finta compilata al momento (serve gcc); per la traduzione
# llama-server è un programma finto che risponde su 127.0.0.1.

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
    import english_translate as TR
except ImportError:
    TR = None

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
    from gi.repository import Adw, Gdk, Gio, Gtk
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


# pw-record finto: --help senza --raw (PipeWire di prima); poi 16 kHz di
# silenzio a blocchi, finché non viene fermato.
FAKE_RECORD = r"""#!/usr/bin/env python3
import sys, time
if "--help" in sys.argv:
    print("pw-record [options] <file>|-"); sys.exit(0)
out = sys.stdout.buffer
for _ in range(300):
    out.write(b"\0" * 3200); out.flush(); time.sleep(0.005)
time.sleep(60)
"""

# libvosk.so finta: la frase finisce al decimo blocco; il testo viene da
# FAKE_VOSK_TEXT.
FAKE_VOSK_C = r"""
#include <stdio.h>
#include <stdlib.h>
static int calls = 0;
static char buf[512];
void vosk_set_log_level(int l) {}
void *vosk_model_new(const char *p) { return malloc(1); }
void vosk_model_free(void *m) { free(m); }
void *vosk_recognizer_new(void *m, float r) { return malloc(1); }
void vosk_recognizer_free(void *r) { free(r); }
void vosk_recognizer_set_words(void *r, int w) {}
int vosk_recognizer_accept_waveform(void *r, const char *d, int n) { return ++calls % 10 == 0; }
const char *vosk_recognizer_result(void *r) {
  const char *t = getenv("FAKE_VOSK_TEXT");
  snprintf(buf, sizeof buf, "{\"text\": \"%s\"}", t ? t : ""); return buf; }
const char *vosk_recognizer_final_result(void *r) { return "{\"text\": \"\"}"; }
void vosk_recognizer_reset(void *r) { calls = 0; }
const char *vosk_recognizer_partial_result(void *r) { return "{\"partial\": \"so what\"}"; }
"""

# llama-server finto: /health e /v1/chat/completions con una traduzione nota;
# ogni richiesta si scrive in FAKE_LLAMA.
FAKE_LLAMA = r"""#!/usr/bin/env python3
import http.server, json, os, sys
args = sys.argv[1:]
opt = lambda name: args[args.index(name) + 1]
assert opt("--host") == "127.0.0.1", args
key = open(opt("--api-key-file")).read().strip()
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data))); self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        self.send(200, {"status": "ok"})
    def do_POST(self):
        if self.headers.get("Authorization") != "Bearer " + key:
            return self.send(401, {"error": "key"})
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with open(os.environ["FAKE_LLAMA"], "a") as f:
            f.write(json.dumps(body["messages"]) + "\n")
        self.send(200, {"choices": [{"message": {"content":
            "Allora, cosa farai?\nNOTE: gonna = going to, «stai per»."}}]})
http.server.HTTPServer(("127.0.0.1", int(opt("--port"))), H).serve_forever()
"""


def _exe(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(path, 0o755)
    return path


def _fake_vosk(folder):
    """La libreria finta, o None senza gcc."""
    if not shutil.which("gcc"):
        return None
    src = os.path.join(folder, "vosk.c")
    with open(src, "w") as f:
        f.write(FAKE_VOSK_C)
    subprocess.run(["gcc", "-shared", "-fPIC", "-o", os.path.join(folder, "libvosk.so"), src],
                   check=True)
    return folder


def _vosk_model(root, name="vosk-model-small-en-us-0.15"):
    m = os.path.join(root, name)
    os.makedirs(os.path.join(m, "am"))
    os.makedirs(os.path.join(m, "conf"))
    open(os.path.join(m, "am", "final.mdl"), "wb").close()
    return m


SRT = "\ufeff1\r\n00:00:00,500 --> 00:00:02,000\r\n<i>- So, what are you</i>\r\n- gonna do?\r\n\r\n" \
      "2\r\n00:00:02,100 --> 00:00:02,400\r\n[MUSIC]\r\n\r\n" \
      "3\r\n00:00:02,500 --> 00:00:04,000\r\nJOHN: I think we should wait for them. (LAUGHS)\r\n"


class Files(unittest.TestCase):
    """Parti che non hanno bisogno di GTK né di GStreamer."""

    def test_shared_copies(self):
        for name, other in (("rusca_whisper.py", "ruscavox"), ("rusca_models.py", "ruscamodels"),
                            ("style.css", "ruscavox"), ("rusca_vosk.py", "ruscamark"),
                            ("rusca_engine.py", "ruscatranslator")):
            with self.subTest(file=name):
                self.assertEqual(_read(os.path.join(APP, name), "rb"),
                                 _read(os.path.join(REPO, "apps", other, name), "rb"))

    def test_no_network_modules(self):
        net = {"socket", "http", "urllib", "requests", "ssl", "ftplib", "smtplib", "asyncio"}
        for name in ("ruscaenglish.py", "rusca_listen.py", "listen_player.py", "english_media.py",
                     "english_voice.py", "english_translate.py", "rusca_vosk.py",
                     "stanza_world.py", "stanza_script.py", "stanza_voice.py", "stanza_ui.py"):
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

    def test_video(self):
        """Con show_video il video va all'uscita video (qui un fakesink che
        tiene l'ultima immagine); on_video dice se il file ne ha uno."""
        os.environ["RUSCAENGLISH_VIDEO_SINK"] = "fakesink name=video-di-prova sync=true"
        try:
            self.assertTrue(P.video_available())
            for name, path in self.files.items():
                with self.subTest(file=name):
                    seen = []
                    p = P.SentencePlayer(on_video=lambda pt, present: seen.append(present),
                                         show_video=True)
                    try:
                        p.load(path)
                        self.assertTrue(self.run_loop(lambda: p.ready), "non si apre")
                        want = name != "audio.ogg"
                        self.assertEqual(p.has_video, want)
                        self.assertTrue(self.run_loop(lambda: seen and seen[-1] == want, 3)
                                        or not want)
                        sink = p.pipeline.get_by_name("video-di-prova")
                        if not want:
                            self.assertIsNone(sink)
                            continue
                        # Ferma sulla prima immagine della frase, poi la frase suona.
                        p.show_frame(2000)
                        self.assertTrue(self.run_loop(
                            lambda: sink.get_property("last-sample") is not None, 5))
                        self.assertAlmostEqual(self.timed(p, 1000, 2000, 0.75), 1.33, delta=0.3)
                    finally:
                        p.close()
                    self.assertEqual(seen[-1], False)          # chiuso: niente video
            # Senza show_video il video non si decodifica nemmeno.
            p = P.SentencePlayer(show_video=False)
            try:
                p.load(self.files["video.mkv"])
                self.assertTrue(self.run_loop(lambda: p.ready))
                self.assertFalse(p.has_video)
                self.assertIsNone(p.pipeline.get_by_name("video-di-prova"))
            finally:
                p.close()
        finally:
            os.environ.pop("RUSCAENGLISH_VIDEO_SINK", None)

    def test_no_audio(self):
        errors = []
        p = P.SentencePlayer(on_error=errors.append)
        try:
            p.load(self.silent)
            self.assertTrue(self.run_loop(lambda: errors), "nessun errore")
            self.assertEqual(errors[0].key, "err_no_audio")
        finally:
            p.close()


class Subtitles(unittest.TestCase):
    def test_srt(self):
        self.assertEqual(L.parse_subtitles(SRT),
                         [(500, 2000, "So, what are you gonna do?"),
                          (2500, 4000, "I think we should wait for them.")])

    def test_vtt_rolling(self):
        vtt = ("WEBVTT\nKind: captions\n\n00:01.000 --> 00:02.000 align:start position:0%\n"
               "hello <00:01.500><c>there</c>\n\n00:02.000 --> 00:03.000\nhello there\n\n"
               "01:00:02.000 --> 01:00:03.500\n♪ la la ♪\n")
        self.assertEqual(L.parse_subtitles(vtt), [(1000, 3000, "hello there")])

    def test_english(self):
        en = L.parse_subtitles(SRT)
        self.assertTrue(L.looks_english(en))
        it = [(0, 1000, "Allora, che cosa farai adesso con questa storia?"),
              (1000, 2000, "Credo che dovremmo aspettarli qui.")]
        self.assertFalse(L.looks_english(it))
        self.assertFalse(L.looks_english([(0, 1, "the")]))      # troppo poco per dirlo

    def test_files_next_to_video(self):
        with tempfile.TemporaryDirectory() as d:
            media = os.path.join(d, "talk.mkv")
            for name in ("talk.mkv", "talk.srt", "talk.en.srt", "talk.it.srt", "talk.eng.vtt",
                         "other.srt", "talker.srt"):
                open(os.path.join(d, name), "w").close()
            self.assertEqual([os.path.basename(p) for p in L.subtitle_files(media)],
                             ["talk.en.srt", "talk.eng.vtt", "talk.srt"])
            self.assertEqual(L.subtitle_files(os.path.join(d, "missing", "x.mp4")), [])

    def test_keys(self):
        p = {"transcripts": {}, "model": ""}
        L.set_transcript(p, None, [(0, 1, "Hi.")], key=L.subtitle_key("talk.en.srt"))
        self.assertTrue(L.is_subtitle_key(p["model"]))
        self.assertEqual(L.transcript(p), [[0, 1, "Hi."]])
        self.assertFalse(L.is_subtitle_key(L.model_key("/m/ggml-base.en.bin")))

    @unittest.skipIf(ui is None, "GTK 4 e libadwaita non disponibili")
    def test_pick_stream(self):
        M = ui.media
        s = lambda n, lang, codec="subrip", forced=False: {
            "n": n, "lang": lang, "codec": codec, "text": codec in M.TEXT_CODECS, "forced": forced}
        self.assertEqual(M.pick_stream([s(0, "ita"), s(1, "eng", forced=True), s(2, "eng")])["n"], 2)
        self.assertEqual(M.pick_stream([s(0, "ita"), s(1, "")])["n"], 1)
        self.assertIsNone(M.pick_stream([s(0, "eng", "hdmv_pgs_subtitle"), s(1, "ita")]))


class Review(unittest.TestCase):
    def test_store(self):
        with tempfile.TemporaryDirectory() as d:
            path, clips = os.path.join(d, "ripasso.json"), os.path.join(d, "ripasso")
            self.assertEqual(L.load_review(path), [])
            a = L.new_card(L.card_word("“gonna,”"), "So, what are you gonna do?", "/v/talk.mkv",
                           500, 2000)
            self.assertEqual(a["word"], "gonna")
            self.assertEqual(a["media"], "talk.mkv")
            a["added"] -= 10
            b = L.new_card(None, "I think we should wait.", "/v/talk.mkv", 2500, 4000)
            os.makedirs(clips)
            a["clip"] = f"{a['id']}.ogg"
            open(os.path.join(clips, a["clip"]), "wb").close()
            L.save_review([a, b], path)
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
            cards = L.load_review(path)
            self.assertEqual([c["id"] for c in cards], [b["id"], a["id"]])  # dalla più recente
            self.assertTrue(L.has_card(cards, "gonna", "So, what are you gonna do?"))
            self.assertFalse(L.has_card(cards, "gonna", "Another sentence."))
            cards = L.remove_card(cards, a["id"], clips)
            self.assertEqual(len(cards), 1)
            self.assertFalse(os.path.exists(os.path.join(clips, a["clip"])))
            with open(path, "w") as f:
                f.write("{rotto")
            self.assertEqual(L.load_review(path), [])

    def test_spoken_counts(self):
        p = {"results": {}}
        L.record_spoken(p, 3, 0.5)
        L.record_spoken(p, 3, 0.25)
        self.assertEqual(p["results"]["3"]["spoken"], 0.5)
        self.assertEqual(L.done_count(p), 1)


@unittest.skipIf(TR is None, "PyGObject (GLib) non disponibile")
class Translation(unittest.TestCase):
    def test_request(self):
        body = TR.request("So, what are you gonna do?", "it", "Hi.", "Bye.")
        system, user = body["messages"][0]["content"], body["messages"][1]["content"]
        self.assertIn("into Italian", system)
        self.assertIn("NOTE:", system)
        self.assertTrue(user.endswith("Sentence: So, what are you gonna do?"))
        self.assertIn("Previous sentence (context only): Hi.", user)
        self.assertIn("simple, plain English", TR.request("x", "en")["messages"][0]["content"])
        self.assertEqual(TR.language_name("pt_BR"), "Brazilian Portuguese")
        self.assertEqual(TR.language_name("zh_TW"), "Traditional Chinese")

    def test_all_interface_languages(self):
        codes = [f[:-5] for f in os.listdir(os.path.join(APP, "lang")) if f.endswith(".json")]
        self.assertEqual(sorted(codes), sorted(TR.LANG_NAMES))

    def test_split(self):
        self.assertEqual(TR.split_answer("Allora, cosa farai?\n**NOTE:** gonna = going to"),
                         ("Allora, cosa farai?", "gonna = going to"))
        self.assertEqual(TR.split_answer('"Ciao."'), ("Ciao.", ""))
        self.assertEqual(TR.split_answer(""), ("", ""))


@unittest.skipIf(ui is None, "GTK 4 e libadwaita non disponibili")
@unittest.skipIf(FFMPEG is None, "FFmpeg non disponibile")
class Media(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = ui.whisper.FFMPEG_PATHS
        ui.whisper.FFMPEG_PATHS = (FFMPEG,)

    def tearDown(self):
        ui.whisper.FFMPEG_PATHS = self.saved
        self.tmp.cleanup()

    def wait(self, cond, seconds=20):
        ctx = GLib.MainContext.default()
        end = time.monotonic() + seconds
        while time.monotonic() < end and not cond():
            while ctx.pending():
                ctx.iteration(False)
            time.sleep(0.01)
        return cond()

    def test_embedded_and_clip(self):
        d = self.tmp.name
        srt, mkv = os.path.join(d, "s.srt"), os.path.join(d, "talk.mkv")
        with open(srt, "w", encoding="utf-8") as f:
            f.write(SRT.lstrip("\ufeff"))
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=d=5",
                        "-i", srt, "-map", "0", "-map", "1", "-c:a", "libopus", "-c:s", "srt",
                        "-metadata:s:s:0", "language=eng", mkv], check=True)
        streams = ui.media.subtitle_streams(mkv)
        self.assertEqual([(s["lang"], s["text"]) for s in streams], [("eng", True)])
        got = []
        ui.media.find_embedded(ui.media.Job(), mkv, lambda e, r: got.append((e, r)))
        self.assertTrue(self.wait(lambda: got))
        error, (text, stream) = got[0]
        self.assertIsNone(error)
        self.assertEqual([t for _a, _b, t in ui.subtitle_segments(text)],
                         ["So, what are you gonna do?", "I think we should wait for them."])
        # Lo spezzone di una frase: Opus in Ogg, privato.
        out = os.path.join(d, "ripasso", "x.ogg")
        got = []
        ui.media.cut_clip(ui.media.Job(), mkv, 500, 2000, out, lambda e, r: got.append((e, r)))
        self.assertTrue(self.wait(lambda: got))
        self.assertEqual(got[0], (None, out))
        self.assertEqual(stat.S_IMODE(os.stat(out).st_mode), 0o600)
        self.assertEqual(os.listdir(os.path.dirname(out)), ["x.ogg"])
        # Un file senza sottotitoli: (None, None).
        ogg = os.path.join(d, "a.ogg")
        _tone(ogg, 1)
        got = []
        ui.media.find_embedded(ui.media.Job(), ogg, lambda e, r: got.append((e, r)))
        self.assertTrue(self.wait(lambda: got))
        self.assertEqual(got[0], (None, None))


@unittest.skipIf(ui is None, "GTK 4 e libadwaita non disponibili")
class Voice(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        V = ui.voice
        self.saved = [(V, "PW_RECORD", V.PW_RECORD), (V.vosk, "LIB_DIRS", V.vosk.LIB_DIRS),
                      (V.vosk, "MODEL_DIRS", V.vosk.MODEL_DIRS), (V.vosk, "_lib", V.vosk._lib)]
        V._RAW.clear()
        V.vosk._lib = None
        V.PW_RECORD = _exe(os.path.join(t, "pw-record"), FAKE_RECORD)
        V.vosk.MODEL_DIRS = (os.path.join(t, "vosk"),)
        V.vosk.LIB_DIRS = (os.path.join(t, "nolib"),)
        os.environ["FAKE_VOSK_TEXT"] = "so what are you going to do"

    def tearDown(self):
        for mod, name, value in self.saved:
            setattr(mod, name, value)
        ui.voice._RAW.clear()
        os.environ.pop("FAKE_VOSK_TEXT", None)
        self.tmp.cleanup()

    def wait(self, cond, seconds=20):
        return Media.wait(self, cond, seconds)

    def test_missing(self):
        V = ui.voice
        self.assertEqual(V.missing(), "err_no_vosk")
        V.PW_RECORD = os.path.join(self.tmp.name, "nessuno")
        self.assertEqual(V.missing(), "err_no_mic_tool")

    def test_repeat(self):
        V = ui.voice
        lib = _fake_vosk(self.tmp.name)
        if lib is None:
            self.skipTest("serve gcc per la libvosk.so finta")
        V.vosk.LIB_DIRS = (lib,)
        self.assertEqual(V.missing(), "err_no_vosk_en")
        _vosk_model(V.vosk.MODEL_DIRS[0], "vosk-model-small-it-0.22")
        model = _vosk_model(V.vosk.MODEL_DIRS[0])
        self.assertIsNone(V.missing())
        self.assertEqual(V.english_models(), [model])
        partial, done = [], []
        r = V.Repeater(partial.append, lambda e, t: done.append((e, t)))
        try:
            r.start(model, 5000)
            self.assertTrue(self.wait(lambda: done))
            self.assertEqual(done[0], (None, "so what are you going to do"))
            self.assertIn("so what", partial)
            # Annullato: niente testo.
            done.clear()
            r.start(model, 5000)
            r.cancel()
            self.assertTrue(self.wait(lambda: done))
            self.assertEqual(done[0][0].key, "cancelled")
        finally:
            r.close()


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
        V, E = ui.voice, ui.translate.engine
        self.saved += [(mod, name, getattr(mod, name)) for mod, name in (
            (V, "PW_RECORD"), (V.vosk, "LIB_DIRS"), (V.vosk, "MODEL_DIRS"), (V.vosk, "_lib"),
            (E, "ENGINE_DIRS"), (E, "MODEL_DIRS"))]
        V._RAW.clear()
        V.vosk._lib = None
        V.PW_RECORD = _exe(os.path.join(t, "pw-record"), FAKE_RECORD)
        V.vosk.LIB_DIRS = (os.path.join(t, "nolib"),)
        V.vosk.MODEL_DIRS = (os.path.join(t, "vosk"),)
        E.ENGINE_DIRS = (engines,)
        E.MODEL_DIRS = (os.path.join(t, "llm"),)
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
            if isinstance(label, Gtk.Button):            # parola scoperta: si tocca
                label = label.get_child()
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
        win.mode.set_selected(win.modes.index("full"))      # il dettato completo
        self.assertEqual(win.cfg["dictation_mode"], "full")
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

    def test_video_in_window(self):
        """Il riquadro del video compare per un file con il video, sparisce
        per un audio e quando lo si spegne nelle Preferenze."""
        if FFMPEG is None:
            self.skipTest("serve ffmpeg")
        os.environ["RUSCAENGLISH_VIDEO_SINK"] = "fakesink sync=true"
        try:
            film = os.path.join(self.tmp.name, "film.mkv")
            _tone(film, video=True)
            win = self.win
            self.assertTrue(win.cfg["show_video"])
            self.assertFalse(win.video_frame.get_visible())
            win.player.load(film)
            self.assertTrue(self.wait(lambda: win.video_frame.get_visible(), 10))
            win.set_show_video(False)
            self.assertFalse(win.video_frame.get_visible())
            self.assertTrue(self.wait(lambda: win.player.ready, 10))
            self.assertFalse(win.player.has_video)
            self.assertFalse(ui.load_settings()["show_video"])
            win.set_show_video(True)
            self.assertTrue(self.wait(lambda: win.video_frame.get_visible(), 10))
            win.player.load(self.media)                    # un file senza video
            self.assertTrue(self.wait(lambda: win.player.ready, 10))
            self.assertFalse(win.video_frame.get_visible())
        finally:
            os.environ.pop("RUSCAENGLISH_VIDEO_SINK", None)

    def test_word_guess(self):
        """Parole libere (la modalità predefinita): una parola o un gruppo in
        qualunque punto; gli errori non scoprono niente; gli aiuti segnano
        le parole in arancione; quello che si è trovato resta salvato."""
        win = self.win
        win.cfg["autoplay"] = False
        self.assertEqual(win.modes[win.mode.get_selected()], "free")
        win.open_path(self.media)
        self.assertTrue(self.wait(lambda: win.stack.get_visible_child_name() == "listen"),
                        self.errors)
        self.assertTrue(win.helpers.get_visible())
        self.assertEqual(win.entry.get_placeholder_text(), ui._("guess_free"))
        # «So, what are you gonna do about it?»: prima la fine, poi un gruppo.
        win.entry.set_text("about it")
        win.lookup_action("check").activate(None)
        words = self.labels()
        self.assertEqual(words[-2:], [("about", ["success"]), ("it?", ["success"])])
        self.assertTrue(all(set(t) == {"‒"} for t, _c in words[:-2]))
        win.entry.set_text("walk")                         # sbagliata: niente si scopre
        win.lookup_action("check").activate(None)
        self.assertEqual(win.result_label.get_label(), ui._("guess_miss"))
        self.assertEqual(sum(c == ["success"] for _t, c in self.labels()), 2)
        win.entry.set_text("what are you going to do")    # «gonna» = «going to»
        win.lookup_action("check").activate(None)
        win._guess_action("initial")                       # «So»: la prima lettera
        self.assertEqual(self.labels()[0], ("S‒", ["dim-label"]))
        win._guess_action("give")                          # e poi la parola
        words = self.labels()
        self.assertEqual(words[0], ("So,", ["warning"]))
        self.assertTrue(all(c in (["success"], ["warning"]) for _t, c in words))
        self.assertIn(ui._("guess_done"), win.hint.get_label())
        # Frase completata: conta come lavorata, e le parole restano.
        self.assertEqual(L.done_count(L.load_project(self.media)), 1)
        win.lookup_action("next").activate(None)
        win.lookup_action("previous").activate(None)
        self.assertEqual(self.labels()[0], ("So,", ["warning"]))
        # Ricomincia: la frase si copre di nuovo, il risultato storico resta.
        win._guess_action("restart")
        self.assertTrue(all(c == ["dim-label"] for _t, c in self.labels()))
        self.assertEqual(L.done_count(L.load_project(self.media)), 1)
        # Parole in sequenza: solo dalla prima casella vuota.
        win.mode.set_selected(win.modes.index("ordered"))
        win.entry.set_text("about")
        win.lookup_action("check").activate(None)
        self.assertEqual(win.result_label.get_label(), ui._("guess_miss"))
        win.entry.set_text("so what")
        win.lookup_action("check").activate(None)
        self.assertEqual([c for _t, c in self.labels()][:2], [["success"], ["success"]])

    def test_no_model(self):
        shutil.rmtree(ui.whisper.MODEL_DIRS[0])
        os.makedirs(ui.whisper.MODEL_DIRS[0])
        self.win._refresh_models()
        self.assertTrue(self.win.banner.get_revealed())
        self.win.open_path(self.media)
        # Prima si cercano i sottotitoli nel file; non ce ne sono e Whisper
        # non ha un modello.
        self.assertTrue(self.wait(lambda: self.win.stack.get_visible_child_name() == "empty"))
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


    def open_and_wait(self, path=None):
        win = self.win
        win.cfg["autoplay"] = False
        win.open_path(path or self.media)
        self.assertTrue(self.wait(lambda: win.stack.get_visible_child_name() == "listen"),
                        f"non si arriva all'ascolto: {self.errors}")

    def test_subtitles_next_to_file(self):
        with open(os.path.join(self.tmp.name, "talk.en.srt"), "w", encoding="utf-8") as f:
            f.write(SRT)
        with open(os.path.join(self.tmp.name, "talk.it.srt"), "w", encoding="utf-8") as f:
            f.write("1\n00:00:00,000 --> 00:00:01,000\nNon questi.\n")
        self.open_and_wait()
        win = self.win
        self.assertEqual(win.stack.get_visible_child_name(), "listen")
        self.assertFalse(os.path.exists(self.runs))           # Whisper non è partito
        self.assertEqual([s["text"] for s in win.sentences],
                         ["So, what are you gonna do?", "I think we should wait for them."])
        self.assertEqual(L.load_project(self.media)["model"], L.subtitle_key("talk.en.srt"))
        # Whisper si può sempre usare al posto dei sottotitoli.
        win.lookup_action("retranscribe").activate(None)
        self.assertTrue(self.wait(lambda: win.stack.get_visible_child_name() == "listen"
                                  and len(win.sentences) == 3))
        self.assertEqual(_read(self.runs), "x")

    def test_subtitles_off(self):
        with open(os.path.join(self.tmp.name, "talk.srt"), "w", encoding="utf-8") as f:
            f.write(SRT)
        self.win.cfg["subtitles"] = False
        self.open_and_wait()
        self.assertEqual(_read(self.runs), "x")

    def test_subtitles_inside_file(self):
        srt, mkv = os.path.join(self.tmp.name, "s.txt"), os.path.join(self.tmp.name, "film.mkv")
        with open(srt, "w", encoding="utf-8") as f:
            f.write(SRT.lstrip("\ufeff"))
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=d=5",
                        "-f", "srt", "-i", srt, "-map", "0", "-map", "1", "-c:a", "libopus",
                        "-c:s", "srt", mkv], check=True)       # senza lingua: si prova
        self.win.cfg["autoplay"] = False
        self.win.open_path(mkv)
        self.assertEqual(self.win.stack.get_visible_child_name(), "work")
        self.assertTrue(self.wait(lambda: self.win.stack.get_visible_child_name() == "listen"))
        self.assertFalse(os.path.exists(self.runs))
        self.assertEqual(len(self.win.sentences), 2)

    def test_review(self):
        win = self.win
        self.open_and_wait()
        self.assertTrue(self.enabled("save-sentence"))
        win.lookup_action("reveal").activate(None)
        buttons = []
        child = win.words.get_first_child()
        while child is not None:
            buttons.append(child.get_child())
            child = child.get_next_sibling()
        self.assertTrue(all(isinstance(b, Gtk.Button) for b in buttons))
        buttons[4].emit("clicked")                              # «gonna»
        buttons[4].emit("clicked")                              # due volte: una scheda
        win.lookup_action("save-sentence").activate(None)
        self.assertEqual([c["word"] for c in win.review], [None, "gonna"])
        self.assertTrue(self.wait(lambda: all(c["clip"] for c in L.load_review())),
                        "gli spezzoni non arrivano")
        clip = os.path.join(L.review_dir(), next(c["clip"] for c in L.load_review()
                                                 if c["word"] == "gonna"))
        self.assertTrue(os.path.isfile(clip))
        self.assertEqual(win.review_btn.get_child().get_label(), "2")

        win.lookup_action("review").activate(None)
        self.assertEqual(win.stack.get_visible_child_name(), "review")
        self.assertFalse(self.enabled("listen"))
        self.assertEqual(len(win._review_rows), 2)
        row = next(r for r in win._review_rows if r.get_title() == "gonna")
        # La parola in grassetto nella frase (la riga mostra il testo senza markup).
        self.assertEqual(row.get_subtitle(), "So, what are you gonna do about it?")
        card = next(c for c in win.review if c["word"] == "gonna")
        self.assertTrue(self.wait(lambda: win.player.ready))
        win.play_card(card)
        self.assertTrue(self.wait(lambda: win.player.path == clip and win.player.playing, 5))
        win.remove_card(card)
        self.assertEqual(len(win._review_rows), 1)
        self.assertFalse(os.path.exists(clip))
        win.lookup_action("back").activate(None)
        self.assertEqual(win.stack.get_visible_child_name(), "listen")
        self.assertTrue(self.enabled("check") and self.enabled("reveal") and self.enabled("listen"))
        self.assertTrue(self.wait(lambda: win.player.path == self.media and win.player.ready))
        # Senza file aperto, la pagina del ripasso torna alla pagina vuota.
        win.close_file()
        win.lookup_action("review").activate(None)
        self.assertEqual(win.stack.get_visible_child_name(), "review")
        win.lookup_action("back").activate(None)
        self.assertEqual(win.stack.get_visible_child_name(), "empty")

    def test_repeat_aloud(self):
        win = self.win
        lib = _fake_vosk(self.tmp.name)
        if lib is None:
            self.skipTest("serve gcc per la libvosk.so finta")
        self.open_and_wait()
        self.assertFalse(self.enabled("repeat"))               # niente Vosk né modello
        ui.voice.vosk.LIB_DIRS = (lib,)
        _vosk_model(ui.voice.vosk.MODEL_DIRS[0])
        win._refresh_models()
        self.assertTrue(self.enabled("repeat"))
        os.environ["FAKE_VOSK_TEXT"] = "so what are you going to do about"
        try:
            win.lookup_action("repeat").activate(None)
            self.assertTrue(self.wait(lambda: win.heard is not None), self.errors)
        finally:
            os.environ.pop("FAKE_VOSK_TEXT", None)
        words = self.labels()
        self.assertEqual(words[-1], ("it?", ["error"]))
        self.assertIn(ui._("spoken_result", ok=7, total=8), win.heard_label.get_label())
        self.assertEqual(L.load_project(self.media)["results"]["0"]["spoken"], 0.875)

    def test_translate(self):
        win = self.win
        requests = os.environ["FAKE_LLAMA"] = os.path.join(self.tmp.name, "llama")
        _exe(os.path.join(ui.whisper.ENGINE_DIRS[0], "llama-server"), FAKE_LLAMA)
        os.makedirs(ui.translate.engine.MODEL_DIRS[0])
        model = os.path.join(ui.translate.engine.MODEL_DIRS[0], "small.gguf")
        with open(model, "wb") as f:
            f.write(b"gguf")
        win._refresh_models()
        self.open_and_wait()
        self.assertFalse(self.enabled("translate"))           # «Nessun modello»
        self.assertEqual(win.cfg["llm_model"], "")
        win._set("llm_model", model)
        win._enable_tools()
        self.assertTrue(self.enabled("translate"))
        try:
            win.lookup_action("translate").activate(None)
            self.assertTrue(win.translation_box.get_visible())
            self.assertTrue(self.wait(lambda: win.translation_label.get_label()
                                      == "Allora, cosa farai?", 30), self.errors)
            self.assertEqual(win.translation_note.get_label(), "gonna = going to, «stai per».")
            sent = json.loads(_read(requests).splitlines()[0])
            self.assertIn("Sentence: So, what are you gonna do about it?", sent[1]["content"])
            # La traduzione si salva: la seconda volta non si chiede.
            win.go(1)
            win.go(-1)
            self.assertEqual(win.translation_label.get_label(), "Allora, cosa farai?")
            win.lookup_action("translate").activate(None)
            self.assertEqual(len(_read(requests).splitlines()), 1)
            self.assertTrue(win.translator.engine.running)
        finally:
            win.translator.close()
            os.environ.pop("FAKE_LLAMA", None)
        self.assertFalse(win.translator.engine.running)


if __name__ == "__main__":
    unittest.main()
