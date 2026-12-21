"""RuscaLinux OS Apps — test di RuscaVox (la finestra) — 2.00.0 — GPL-3.0

RuscaVox unisce la trascrizione (rusca_whisper.py, provato in
test_ruscavox_whisper.py) e la lettura ad alta voce (rusca_tts.py, provato
in test_ruscavox_tts.py). Qui si controllano le parti della finestra: le
impostazioni, la modalità scelta dal file, i testi delle due modalità, le
copie identiche dei moduli comuni e, se c'è uno schermo (anche Xvfb), il
percorso completo nella finestra vera: un video trascritto con whisper-cli
finto, il testo passato alla lettura e letto con llama-tts finto. Dalla
radice del repository:
    python3 -m unittest tests/test_ruscavox.py
    xvfb-run -a python3 -m unittest tests/test_ruscavox.py   # anche la finestra
"""

import ast
import importlib.util
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(REPO, "apps", "ruscavox")
sys.path.insert(0, APP)

try:
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, Gio, GLib
    import ruscavox as ui
except (ImportError, ValueError):
    ui = None

NEED_UI = unittest.skipIf(ui is None, "GTK 4 e libadwaita non disponibili")


def _read(path, mode="r"):
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()


def _load_test(name):
    """I programmi finti dei test dei due moduli (stessa cartella)."""
    spec = importlib.util.spec_from_file_location(
        name, os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Files(unittest.TestCase):
    """Parti che non hanno bisogno di GTK."""

    def test_shared_copies(self):
        """rusca_models.py è quello di RuscaModels; gli altri moduli comuni
        sono gli originali, copiati in RuscaDubbing, RuscaMark e RuscaEnglish."""
        pairs = (("rusca_models.py", "ruscamodels"), ("rusca_whisper.py", "ruscadubbing"),
                 ("rusca_whisper.py", "ruscamark"), ("rusca_tts.py", "ruscadubbing"),
                 ("rusca_markdown.py", "ruscadubbing"), ("markdown_it_mark.py", "ruscadubbing"),
                 ("style.css", "ruscadubbing"), ("style.css", "ruscavision"),
                 ("rusca_whisper.py", "ruscaenglish"), ("style.css", "ruscaenglish"))
        for name, other in pairs:
            with self.subTest(file=name, app=other):
                self.assertEqual(_read(os.path.join(APP, name), "rb"),
                                 _read(os.path.join(REPO, "apps", other, name), "rb"))

    def test_no_network_modules(self):
        net = {"socket", "http", "urllib", "requests", "ssl", "ftplib", "smtplib", "asyncio"}
        for name in ("ruscavox.py", "rusca_whisper.py", "rusca_tts.py"):
            tree = ast.parse(_read(os.path.join(APP, name)))
            for node in ast.walk(tree):
                mods = []
                if isinstance(node, ast.Import):
                    mods = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    mods = [node.module]
                for m in mods:
                    self.assertNotIn(m.split(".")[0], net, f"{name}: {m}")

    def test_lang_keys(self):
        """Tutte le lingue hanno le chiavi di en.json, con gli stessi
        segnaposto; ci sono tutti i testi usati dal programma e tutti gli
        errori dei due moduli, per tutte e due le modalità."""
        en = json.loads(_read(os.path.join(APP, "lang", "en.json")))
        fields = lambda v: sorted(re.findall(r"{(\w+)}", v))
        for name in sorted(os.listdir(os.path.join(APP, "lang"))):
            data = json.loads(_read(os.path.join(APP, "lang", name)))
            with self.subTest(lang=name):
                self.assertEqual(sorted(data), sorted(en))
                for k, v in en.items():
                    self.assertEqual(fields(data[k]), fields(v), k)
        src = _read(os.path.join(APP, "ruscavox.py"))
        used = set(re.findall(r"""\b_\(["']([a-z0-9_]+)["']""", src))
        mode = set(re.findall(r"""\bself\.t\(["']([a-z0-9_]+)["']""", src))
        used |= {f"theme_{t}" for t in ("system", "light", "dark")}
        used |= {f"{w}_{f}" for w in ("save", "files") for f in ("wav", "flac", "opus", "mp3")}
        self.assertEqual(sorted(k for k in used if k not in en), [])
        errors = set()
        for name, cls in (("rusca_whisper.py", "WhisperError"), ("rusca_tts.py", "TTSError")):
            errors |= set(re.findall(cls + r'\("([a-z_]+)"', _read(os.path.join(APP, name))))
        for key in sorted(mode | errors):
            for prefix in ("stt_", "tts_"):
                self.assertTrue(prefix + key in en or key in en, prefix + key)

    def test_versions(self):
        conf = _read(os.path.join(REPO, "release.conf"))
        version = re.search(r'^VERSION="([^"]+)"', conf, re.M).group(1)
        self.assertIn(f'APP_VERSION = "{version}"', _read(os.path.join(APP, "ruscavox.py")))
        self.assertIn(f'VER="{version}"', _read(os.path.join(APP, "make-deb.sh")))

    def test_apparmor_work_dir(self):
        """whisper-cli scrive nella cartella di lavoro della trascrizione:
        il suo profilo AppArmor la deve ammettere."""
        profile = _read(os.path.join(REPO, "apps", "ruscawhisper-engine", "apparmor",
                                     "usr.lib.ruscawhisper-engine.whisper-cli"))
        self.assertIn("owner @{HOME}/.cache/ruscavox/** rw,", profile)
        self.assertIn(os.path.join("ruscavox", "trascrizione"), _read(os.path.join(APP, "rusca_whisper.py")))

    def test_old_names(self):
        """Le due app di prima non ci sono più, e nessun programma le nomina
        (i changelog e i documenti storici a parte)."""
        for old in ("ruscatranscriber", "ruscanarrator"):
            self.assertFalse(os.path.exists(os.path.join(REPO, "apps", old)))
        found = []
        for root, dirs, files in os.walk(os.path.join(REPO, "apps")):
            dirs[:] = [d for d in dirs if d not in ("__pycache__", "build-deb")]
            for f in files:
                if f.endswith((".py", ".json")):
                    text = _read(os.path.join(root, f)).lower()
                    if "ruscatranscriber" in text or "ruscanarrator" in text:
                        found.append(os.path.relpath(os.path.join(root, f), REPO))
        # rusca_models.py ricorda la cartella dei modelli di prima (migrate).
        self.assertEqual([f for f in found if not f.endswith("rusca_models.py")], [])


@NEED_UI
class Settings(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = ui.CONFIG_FILE
        ui.CONFIG_FILE = os.path.join(self.tmp.name, "settings.json")

    def tearDown(self):
        ui.CONFIG_FILE = self.saved
        self.tmp.cleanup()

    def load(self, data):
        with open(ui.CONFIG_FILE, "w") as f:
            json.dump(data, f)
        return ui.load_settings()

    def test_spoken_language_auto(self):
        """La lingua del parlato è «Automatica» finché non la sceglie
        l'utente: quella dell'interfaccia, data al primo avvio, faceva
        inventare a Whisper una traduzione di un video in un'altra lingua."""
        self.assertEqual(ui.load_settings()["spoken_language"], "auto")
        for data, expected in (({"spoken_language": "it"}, "auto"),
                               ({"spoken_language": "ru", "spoken_language_chosen": True}, "ru"),
                               ({"spoken_language": "xx", "spoken_language_chosen": True}, "auto")):
            self.assertEqual(self.load(data)["spoken_language"], expected, data)

    def test_values(self):
        cfg = self.load({"mode": "boh", "voice_language": "xx", "max_speed": 9,
                         "whisper_threads": 10 ** 6, "tts_threads": 0, "seed": "7"})
        self.assertEqual(cfg["mode"], "transcribe")
        self.assertIn(cfg["voice_language"], ui.VOICE_CODES)
        self.assertEqual(cfg["max_speed"], 2.0)
        self.assertIsInstance(cfg["max_speed"], float)
        self.assertEqual(cfg["whisper_threads"], os.cpu_count() or 1)
        self.assertEqual(cfg["tts_threads"], 1)
        self.assertEqual(cfg["seed"], 42)                 # tipo sbagliato: si ignora
        self.assertEqual(self.load({"mode": "read", "max_speed": 1})["max_speed"], 1.0)

    def test_dubbing_keys(self):
        """RuscaDubbing legge da qui le stesse chiavi che usa lui."""
        sys.path.insert(0, os.path.join(REPO, "apps", "ruscadubbing"))
        try:
            import ruscadubbing as dub
        finally:
            sys.path.remove(os.path.join(REPO, "apps", "ruscadubbing"))
        for app, keys in dub.SIBLINGS:
            if app == "ruscavox":
                for theirs in keys:
                    self.assertIn(theirs, ui.DEFAULTS, theirs)

    def test_file_mode(self):
        for name, mode in (("film.mkv", "transcribe"), ("voce.MP3", "transcribe"),
                           ("lezione.md", "read"), ("film.it.srt", "read"),
                           ("appunti.txt", "read"), ("strano.xyz", "transcribe")):
            self.assertEqual(ui.file_mode(name), mode, name)

    def test_mode_text(self):
        self.assertNotEqual(ui.mode_text("stt_", "completed"), ui.mode_text("tts_", "completed"))
        self.assertEqual(ui.mode_text("stt_", "err_no_model"), ui._("err_no_model"))
        self.assertEqual(ui.mode_text("tts_", "err_engine"), ui._("tts_err_engine"))


@NEED_UI
@unittest.skipIf(shutil.which("ffmpeg") is None, "FFmpeg non disponibile")
class Window(unittest.TestCase):
    """La finestra vera, con whisper-cli e llama-tts finti."""

    @classmethod
    def setUpClass(cls):
        if Gdk.Display.get_default() is None:
            raise unittest.SkipTest("nessuno schermo (prova con xvfb-run)")
        Adw.init()
        # Una sola applicazione per tutta la classe, con un ID suo: con il bus
        # di sessione, una seconda applicazione anonima nello stesso processo
        # non si registra (/org/gtk/Application/anonymous è già esportato).
        cls.app = Adw.Application(application_id="org.ruscalinux.Test.RuscaVox",
                                  flags=Gio.ApplicationFlags.NON_UNIQUE)
        cls.app.register(None)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        tw, tt = _load_test("test_ruscavox_whisper"), _load_test("test_ruscavox_tts")
        engines = os.path.join(t, "motori")
        os.makedirs(engines)
        for name, code in (("ffmpeg", tw.FAKE_FFMPEG), ("whisper-cli", tw.FAKE_WHISPER),
                           ("llama-tts", tt.FAKE_TTS)):
            p = os.path.join(engines, name)
            with open(p, "w", encoding="utf-8") as f:
                f.write(code)
            os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
        os.environ["FAKE_ARGS"] = os.path.join(t, "args.json")
        dirs = {k: os.path.join(t, k) for k in ("whisper", "tts", "voci", "config")}
        for d in dirs.values():
            os.makedirs(d)
        for path in (os.path.join(dirs["whisper"], "ggml-base.bin"),
                     os.path.join(dirs["tts"], "voce.gguf"),
                     os.path.join(dirs["tts"], "mmproj-voce.gguf")):
            with open(path, "wb") as f:
                f.write(b"x")
        self.video = os.path.join(t, "lezione.mkv")
        with open(self.video, "wb") as f:
            f.write(b"x")
        w, s = ui.whisper, ui.tts
        self.saved = [(mod, name, getattr(mod, name)) for mod, name in (
            (w, "ENGINE_DIRS"), (w, "FFMPEG_PATHS"), (w, "WORK_DIR"), (w, "MODEL_DIRS"),
            (w, "USER_MODEL_DIR"), (s, "ENGINE_DIRS"), (s, "FFMPEG_PATHS"), (s, "WORK_DIR"),
            (s, "MODEL_DIRS"), (s, "USER_MODEL_DIR"), (s, "VOICE_DIR"),
            (ui, "CONFIG_DIR"), (ui, "CONFIG_FILE"))]
        w.ENGINE_DIRS, w.FFMPEG_PATHS = (engines,), (os.path.join(engines, "ffmpeg"),)
        w.WORK_DIR, w.MODEL_DIRS = os.path.join(t, "lavoro-w"), (dirs["whisper"],)
        w.USER_MODEL_DIR = dirs["whisper"]
        s.ENGINE_DIRS, s.FFMPEG_PATHS = (engines,), (shutil.which("ffmpeg"),)
        s.WORK_DIR, s.MODEL_DIRS = os.path.join(t, "lavoro-t"), (dirs["tts"],)
        s.USER_MODEL_DIR, s.VOICE_DIR = dirs["tts"], dirs["voci"]
        ui.CONFIG_DIR = dirs["config"]
        ui.CONFIG_FILE = os.path.join(dirs["config"], "settings.json")
        self.win = ui.VoxWindow(self.app)

    def tearDown(self):
        win = self.win
        for p in (win.stt, win.read):
            p.discard()
        win._force_close = True
        win.close()
        self.wait(lambda: True, 0.2)
        for mod, name, value in self.saved:
            setattr(mod, name, value)
        self.tmp.cleanup()

    def wait(self, cond, seconds=30):
        ctx = GLib.MainContext.default()
        end = GLib.get_monotonic_time() + int(seconds * 1e6)
        while GLib.get_monotonic_time() < end:
            while ctx.pending():
                ctx.iteration(False)
            if cond():
                return True
            ctx.iteration(False)
            GLib.usleep(10000)
        return cond()

    def enabled(self, name):
        return self.win.lookup_action(name).get_enabled()

    def test_transcribe_then_read(self):
        win = self.win
        self.assertIs(win.page, win.stt)
        self.assertEqual(win.cfg["whisper_model"].rsplit("/", 1)[-1], "ggml-base.bin")
        self.assertIsNotNone(win.read.voice)
        self.assertFalse(self.enabled("run"))                 # nessun file

        win.open_path(self.video)
        self.assertIs(win.page, win.stt)
        self.assertTrue(self.enabled("run"))
        errors = []
        win.show_error = lambda heading, detail="": errors.append((heading, detail))
        win.lookup_action("run").activate(None)
        self.assertEqual(errors, [])
        self.assertTrue(win.stt.running)
        # Un modello per volta: mentre si trascrive non si legge.
        self.assertFalse(win.read.can_start())
        self.assertFalse(self.enabled("create-voice"))
        self.assertTrue(self.wait(lambda: not win.stt.running), "la trascrizione non finisce")
        self.assertTrue(win.stt.segments)
        self.assertEqual(win.stt.language, "it")
        self.assertTrue(win.stt.read_btn.get_visible())
        self.assertTrue(self.enabled("save-srt") and self.enabled("read-transcript"))

        # Il testo passa alla lettura, nella lingua riconosciuta.
        win.lookup_action("read-transcript").activate(None)
        self.assertIs(win.page, win.read)
        self.assertEqual(os.path.basename(win.read.source), "lezione.md")
        self.assertFalse(win.read.is_srt)
        self.assertTrue(win.read.pieces)
        self.assertEqual(win.cfg["voice_language"], "it")
        self.assertIn("Buongiorno", win.read.buf.get_text(win.read.buf.get_start_iter(),
                                                          win.read.buf.get_end_iter(), False))
        self.assertTrue(self.enabled("run"))
        win.lookup_action("run").activate(None)
        self.assertTrue(self.wait(lambda: not win.read.running, 60), "la lettura non finisce")
        self.assertTrue(win.read.result and os.path.isfile(win.read.result))
        self.assertTrue(self.enabled("save-wav") and self.enabled("save"))
        self.assertEqual(win.cfg["mode"], "read")

        # Chiudere con due lavori non salvati chiede conferma.
        self.assertTrue(win.stt.unsaved and win.read.unsaved)
        self.assertTrue(win._on_close())

    def test_open_routes_by_file(self):
        win = self.win
        doc = os.path.join(self.tmp.name, "testo.md")
        with open(doc, "w", encoding="utf-8") as f:
            f.write("# Titolo\n\nUna frase da leggere.\n")
        win.open_path(doc)
        self.assertIs(win.page, win.read)
        self.assertEqual(win.read.source, doc)
        self.assertIn("testo.md", win.get_title())
        win.open_path(self.video)
        self.assertIs(win.page, win.stt)
        self.assertEqual(win.stt.media, self.video)
        self.assertIn("lezione.mkv", win.get_title())
        # Ogni modalità tiene il suo file.
        win.set_mode("read")
        self.assertEqual(win.read.source, doc)
        self.assertFalse(win._on_close())                     # niente da perdere


if __name__ == "__main__":
    unittest.main()
