# RuscaLinux OS Apps — test di RuscaModels e della cartella unica dei modelli — GPL-3.0-or-later
# python3 -m unittest tests/test_ruscamodels.py   (dalla radice del repository)
#
# Specifiche, sezione 1.10: dove stanno i modelli (rusca_models.py, copia
# identica in ogni app), lo spostamento delle cartelle di prima, le cartelle
# collegate, che cosa si importa in ogni tipo, la copia con l'avanzamento e
# l'interruzione, gli zip di Vosk, il cestino delle voci Piper. Senza GTK:
# models_store.py non usa l'interfaccia. Senza PyGObject (GLib) si salta.
import ast
import glob
import json
import os
import re
import sys
import tempfile
import threading
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "apps", "ruscamodels")
sys.path.insert(0, APP)
try:
    import gi  # noqa: F401
    from gi.repository import GLib  # noqa: F401
    import rusca_models as models
    import models_store as store
except (ImportError, ValueError):
    models = store = None

# Le app che usano i modelli: hanno tutte una copia di rusca_models.py.
APPS = ("ruscallama", "ruscatranslator", "ruscavox",
        "ruscallisse", "ruscadubbing", "ruscamark", "ruscaenglish")


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


class Home:
    """Una home finta: ~/.local/share e ~/.config in una cartella temporanea."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = os.path.join(self.tmp.name, "data")
        self.conf = os.path.join(self.tmp.name, "config")
        os.makedirs(self.data)
        os.makedirs(self.conf)
        self._saved = (models._data_dir, models._config_dir, models.SYSTEM_ROOT, models.KINDS)
        models._data_dir = lambda: self.data
        models._config_dir = lambda: self.conf
        models.SYSTEM_ROOT = os.path.join(self.tmp.name, "system")
        models.KINDS = {k: (v[0], os.path.join(self.tmp.name, "oldsys", k))
                        for k, v in self._saved[3].items()}

    def tearDown(self):
        models._data_dir, models._config_dir, models.SYSTEM_ROOT, models.KINDS = self._saved
        self.tmp.cleanup()

    def touch(self, path, data=b"x"):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        return path


@unittest.skipIf(models is None, "serve PyGObject")
class Cartelle(Home, unittest.TestCase):
    def test_cartelle(self):
        self.assertEqual(models.user_dir("llm"), os.path.join(self.data, "ruscalinux", "models", "llm"))
        self.assertEqual(models.dirs("whisper")[-1], models.user_dir("whisper"))
        self.assertEqual(set(models.KINDS), {"llm", "whisper", "vosk", "piper", "tts", "diffusion",
                                             "embedding", "lora"})

    def test_spostamento(self):
        old = os.path.join(self.data, "ruscallama", "models")
        self.touch(os.path.join(old, "a.gguf"))
        self.touch(os.path.join(self.data, "ruscavosk", "models", "vosk-model-it", "am", "final.mdl"))
        self.assertEqual(models.migrate(), {})
        self.assertTrue(os.path.isfile(os.path.join(models.user_dir("llm"), "a.gguf")))
        self.assertTrue(os.path.islink(old))                       # al posto: un collegamento
        self.assertTrue(os.path.isfile(os.path.join(old, "a.gguf")))
        self.assertTrue(os.path.isdir(os.path.join(models.user_dir("vosk"), "vosk-model-it")))
        self.assertEqual(models.migrate(), {})                     # la seconda volta non fa niente
        # un percorso salvato da una versione di prima diventa quello nuovo
        self.assertEqual(models.updated_path(os.path.join(old, "a.gguf")),
                         os.path.join(models.user_dir("llm"), "a.gguf"))
        self.assertEqual(models.updated_path("/altrove/b.gguf"), "/altrove/b.gguf")
        self.assertEqual(models.updated_path(""), "")

    def test_spostamento_con_conflitto(self):
        old = os.path.join(self.data, "ruscapiper", "voices")
        self.touch(os.path.join(old, "x.onnx"), b"vecchio")
        self.touch(os.path.join(old, "y.onnx"))
        self.touch(os.path.join(models.user_dir("piper"), "x.onnx"), b"nuovo")
        self.assertEqual(models.migrate(), {"piper": ["x.onnx"]})
        with open(os.path.join(models.user_dir("piper"), "x.onnx"), "rb") as f:
            self.assertEqual(f.read(), b"nuovo")                    # niente si sovrascrive
        self.assertTrue(os.path.isfile(os.path.join(models.user_dir("piper"), "y.onnx")))
        self.assertFalse(os.path.islink(old))
        self.assertIn(old, models.dirs("piper"))                   # e il file rimasto si vede ancora

    def test_cartelle_collegate(self):
        disk = os.path.join(self.tmp.name, "disco")
        os.makedirs(disk)
        models.migrate({"diffusion": [disk, "/non/esiste"], "whisper": [disk]})
        self.assertEqual(models.linked("diffusion"), [disk])       # solo quelle che esistono
        self.assertEqual(models.linked("whisper"), [])             # tipo che non si collega
        models.link("diffusion", disk)
        self.assertEqual(models.linked("diffusion"), [disk])       # senza doppioni
        models.unlink("diffusion", disk)
        self.assertEqual(models.linked("diffusion"), [])
        with self.assertRaises(ValueError):
            models.link("vosk", disk)


@unittest.skipIf(models is None, "serve PyGObject")
class Importare(Home, unittest.TestCase):
    def run_jobs(self, jobs, cancel_at=None):
        done = threading.Event()
        result = {}
        imp = None

        def progress(n, total, name):
            if cancel_at is not None and n >= cancel_at:
                imp.cancel()

        def finished(error, written):
            result["error"], result["written"] = error, written
            done.set()
        imp = store.Importer(jobs, progress, finished)
        imp.start()
        self.assertTrue(done.wait(20))
        return result["error"], result["written"], imp

    def test_file_e_controlli(self):
        src = os.path.join(self.tmp.name, "src")
        gguf = self.touch(os.path.join(src, "Qwen3-4B.gguf"), b"g" * 1000)
        error, written, _ = self.run_jobs(store.plan("llm", [gguf]))
        self.assertIsNone(error)
        self.assertEqual(written, [os.path.join(models.user_dir("llm"), "Qwen3-4B.gguf")])
        # lo stesso nome non si sovrascrive
        (job,) = store.plan("llm", [gguf])
        self.assertTrue(job["dest"].endswith("Qwen3-4B (2).gguf"))
        for kind, path, key in (("whisper", gguf, "err_wrong_type"),
                                ("llm", src, "err_no_folders"),
                                ("llm", os.path.join(src, "non-c-e.gguf"), "err_missing"),
                                ("llm", written[0], "err_already_here")):
            with self.subTest(key), self.assertRaises(store.ImportError_) as cm:
                store.plan(kind, [path])
            self.assertEqual(cm.exception.key, key)

    def test_voce_piper(self):
        src = os.path.join(self.tmp.name, "voci")
        onnx = self.touch(os.path.join(src, "it_IT-paola-medium.onnx"))
        with self.assertRaises(store.ImportError_) as cm:
            store.plan("piper", [onnx])
        self.assertEqual(cm.exception.key, "err_voice_json")
        self.touch(onnx + ".json", b"{}")
        self.touch(os.path.join(src, "MODEL_CARD"), b"License: CC0")
        error, written, _ = self.run_jobs(store.plan("piper", [onnx]))
        self.assertIsNone(error)
        dest = os.path.join(models.user_dir("piper"), "it_IT-paola-medium")
        for ext in (".onnx", ".onnx.json", ".MODEL_CARD"):
            self.assertTrue(os.path.isfile(dest + ext), ext)
        entries = store.entries("piper")
        self.assertEqual([e["name"] for e in entries], ["it_IT-paola-medium.onnx"])   # una voce sola
        self.assertEqual(sorted(store.companions("piper", dest + ".onnx")),
                         sorted([dest + ".onnx.json", dest + ".MODEL_CARD"]))

    def test_zip_vosk(self):
        z = os.path.join(self.tmp.name, "vosk-model-small-it-0.22.zip")
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("vosk-model-small-it-0.22/am/final.mdl", "m")
            f.writestr("vosk-model-small-it-0.22/conf/model.conf", "c")
        error, written, _ = self.run_jobs(store.plan("vosk", [z]))
        self.assertIsNone(error)
        self.assertEqual(written, [os.path.join(models.user_dir("vosk"), "vosk-model-small-it-0.22")])
        self.assertTrue(store.is_vosk_model(written[0]))
        self.assertEqual(os.listdir(models.user_dir("vosk")), ["vosk-model-small-it-0.22"])
        # uno zip che non contiene un modello, e uno che esce dalla cartella
        bad = os.path.join(self.tmp.name, "altro.zip")
        with zipfile.ZipFile(bad, "w") as f:
            f.writestr("leggimi.txt", "x")
        self.assertEqual(self.run_jobs(store.plan("vosk", [bad]))[0], "err_not_vosk")
        evil = os.path.join(self.tmp.name, "cattivo.zip")
        with zipfile.ZipFile(evil, "w") as f:
            f.writestr("../../fuori.txt", "x")
        self.assertEqual(self.run_jobs(store.plan("vosk", [evil]))[0], "err_bad_zip")
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "fuori.txt")))
        self.assertEqual(os.listdir(models.user_dir("vosk")), ["vosk-model-small-it-0.22"])

    def test_immagini_in_piu_file(self):
        src = os.path.join(self.tmp.name, "src")
        files = [self.touch(os.path.join(src, n), b"d" * s) for n, s in
                 (("z_image_turbo-Q4_0.gguf", 3000), ("ae.safetensors", 100),
                  ("Qwen3-4B-Instruct-2507-Q4_K_M.gguf", 2000))]
        jobs = store.plan("diffusion", files, folder_name="Z-Image-Turbo")
        error, written, _ = self.run_jobs(jobs)
        self.assertIsNone(error)
        folder = os.path.join(models.user_dir("diffusion"), "Z-Image-Turbo")
        self.assertEqual(sorted(os.listdir(folder)), sorted(os.path.basename(f) for f in files))
        self.assertEqual([e["name"] for e in store.entries("diffusion")], ["Z-Image-Turbo"])

    def test_interruzione(self):
        src = self.touch(os.path.join(self.tmp.name, "grande.gguf"), b"x" * (store.CHUNK * 3))
        error, written, _ = self.run_jobs(store.plan("llm", [src]), cancel_at=store.CHUNK)
        self.assertEqual(error, "cancelled")
        self.assertEqual(written, [])
        self.assertEqual(os.listdir(models.user_dir("llm")), [])  # né il file né il .part

    def test_cartella_e_note(self):
        d = os.path.join(models.user_dir("llm"))
        self.touch(os.path.join(d, "mmproj-gemma.gguf"))
        self.touch(os.path.join(d, "gemma.gguf"))
        self.touch(os.path.join(d, ".nascosto.gguf"))
        self.touch(os.path.join(d, "a.gguf.part"))
        notes = {e["name"]: e["note"] for e in store.entries("llm")}
        self.assertEqual(notes, {"gemma.gguf": None, "mmproj-gemma.gguf": "note_mmproj"})
        self.touch(os.path.join(models.user_dir("whisper"), "ggml-silero-v6.2.0.bin"))
        self.assertEqual(store.entries("whisper")[0]["note"], "note_vad")


class Sorgenti(unittest.TestCase):
    def test_copie_identiche(self):
        """rusca_models.py è lo stesso in tutte le app (si cambia in RuscaModels)."""
        with open(os.path.join(APP, "rusca_models.py"), "rb") as f:
            ref = f.read()
        for app in APPS:
            with self.subTest(app=app), open(os.path.join(ROOT, "apps", app, "rusca_models.py"), "rb") as f:
                self.assertEqual(f.read(), ref)

    def test_niente_rete(self):
        bad = {"socket", "urllib", "http", "requests", "ftplib"}
        for name in ("ruscamodels.py", "models_store.py", "rusca_models.py"):
            tree = ast.parse(_read(os.path.join(APP, name)))
            for node in ast.walk(tree):
                mods = []
                if isinstance(node, ast.Import):
                    mods = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    mods = [node.module]
                for m in mods:
                    self.assertNotIn(m.split(".")[0], bad, f"{name}: {m}")

    def test_cartelle_dalle_app(self):
        """Le app cercano i modelli solo con rusca_models: nessun percorso
        delle cartelle di prima scritto a mano (salvo in rusca_models.py)."""
        old = re.compile(r'"(ruscallama|ruscawhisper|ruscavosk|ruscapiper|ruscadiffusion)",\s*"(models|voices)"'
                         r'|/usr/share/rusca(llama|whisper|vosk|piper|narrator|diffusion)/(models|voices)')
        for app in APPS:
            for path in glob.glob(os.path.join(ROOT, "apps", app, "*.py")):
                if path.endswith("rusca_models.py"):
                    continue
                with self.subTest(path=os.path.relpath(path, ROOT)):
                    self.assertIsNone(old.search(_read(path)))

    def test_testi_usati(self):
        """Ogni testo chiesto da RuscaModels c'è in en.json."""
        src = "".join(_read(os.path.join(APP, n)) for n in ("ruscamodels.py", "models_store.py"))
        en = json.loads(_read(os.path.join(APP, "lang", "en.json")))
        used = set(re.findall(r'_\("([a-z_0-9]+)"', src))
        used |= set(re.findall(r'"((?:note|err|guide|img_guide|vid_guide)_[a-z0-9_]+)"', src))
        used |= {"kind_" + k for k in ("llm", "whisper", "vosk", "piper", "tts", "diffusion")}
        used |= {"desc_" + k for k in ("llm", "whisper", "vosk", "piper", "tts", "diffusion")}
        used -= {"kind_", "desc_"}
        self.assertEqual(sorted(used - set(en)), [])

    def test_app_aprono_ruscamodels(self):
        """Nelle app la gestione dei modelli passa da RuscaModels."""
        for app in APPS:
            src = "".join(_read(p) for p in glob.glob(os.path.join(ROOT, "apps", app, "*.py")))
            with self.subTest(app=app):
                self.assertIn("open_manager(", src)
                self.assertIn("migrate(", src)
                self.assertIn('"manage_models"', src)


if __name__ == "__main__":
    unittest.main()


class Icona(unittest.TestCase):
    """14 dicembre 2026: dopo l'aggiornamento 1.99.3 -> 1.99.4 RuscaModels
    aveva ancora l'icona vecchia: ensure_icon() partiva sempre e la sua copia
    in ~/.local/share/icons copriva quella del pacchetto. Senza GTK."""

    def setUp(self):
        self.src = _read(os.path.join(APP, "ruscamodels.py"))

    def test_copia_solo_senza_pacchetto(self):
        start = self.src[self.src.index("def do_startup"):]
        start = start[:start.index("\n    def ", 10)]
        self.assertIn("drop_stale_user_icon()\n        if not theme_has_icon():", start)
        self.assertNotRegex(start, r"\n        ensure_icon\(\)")

    def test_copia_vecchia_tolta(self):
        albero = ast.parse(self.src)
        funzioni = [n for n in albero.body if isinstance(n, ast.FunctionDef)
                    and n.name in ("user_icon_path", "drop_stale_user_icon")]
        codice = ast.Module(body=funzioni, type_ignores=[])
        casa = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(casa))

        class FintoGLib:
            @staticmethod
            def get_user_data_dir():
                return casa

        spazio = {"os": os, "GLib": FintoGLib, "APP_ID": "org.ruscalinux.RuscaModels",
                  "SYSTEM_ICON": os.path.join(casa, "sistema.svg")}
        exec(compile(codice, "ruscamodels.py", "exec"), spazio)
        copia = spazio["user_icon_path"]()
        os.makedirs(os.path.dirname(copia))
        open(copia, "w").close()
        spazio["drop_stale_user_icon"](os.path.join(casa, "manca.svg"))
        self.assertTrue(os.path.exists(copia))          # senza pacchetto resta
        sistema = os.path.join(casa, "sistema.svg")
        open(sistema, "w").close()
        spazio["drop_stale_user_icon"](sistema)
        self.assertFalse(os.path.exists(copia))         # con il pacchetto si toglie
