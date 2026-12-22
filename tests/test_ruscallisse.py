# -*- coding: utf-8 -*-
"""Test di RuscaLLisse senza motori veri: filtro dell'ascolto, frasi da dire,
lessico, visemi, entità, modelli Vosk, volto e turno di conversazione con un
modello e una voce finti. Senza PyGObject si saltano.

    python3 -m unittest tests/test_ruscallisse.py
"""
import ast
import os
import struct
import sys
import tempfile
import threading
import time
import unittest

APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "apps", "ruscallisse")
sys.path.insert(0, APP)

try:
    import gi  # noqa: F401
    from gi.repository import GLib  # noqa: F401
    HAVE_GI = True
except ImportError:
    HAVE_GI = False
try:
    import cairo
except ImportError:
    cairo = None

NET = {"socket", "http", "urllib", "urllib3", "requests", "ssl"}


@unittest.skipUnless(HAVE_GI, "serve PyGObject")
class TestTesto(unittest.TestCase):
    def setUp(self):
        import speech_text
        self.st = speech_text

    def test_filtro_parole_incerte(self):
        r = {"result": [{"word": "come", "conf": 0.98}, {"word": "funziona", "conf": 0.9},
                        {"word": "fotone", "conf": 0.41}], "text": "come funziona fotone"}
        text, conf = self.st.listen_filter(r)
        self.assertEqual(text, "come funziona [fotone]")
        self.assertAlmostEqual(conf, (0.98 + 0.9 + 0.41) / 3)

    def test_filtro_rumori(self):
        self.assertEqual(self.st.listen_filter({"text": ""})[0], "")
        self.assertEqual(self.st.listen_filter({"result": [{"word": "ehm", "conf": 1}]})[0], "")

    def test_frasi_in_streaming(self):
        s = self.st.Sentences()
        out = []
        for piece in ["[sorride] Ciao, che bello ", "sentirti oggi, davvero. Ti spiego ",
                      "una cosa: prima la luce", ", poi il colore. Va bene?"]:
            out += s.feed(piece)
        out += s.flush()
        self.assertEqual(out[0], "[sorride] Ciao, che bello sentirti oggi,")
        self.assertIn("Va bene?", out[-1])
        self.assertEqual("".join(out).replace(" ", ""),
                         "[sorride]Ciao,chebellosentirtioggi,davvero.Tispiegounacosa:primalaluce,poiilcolore.Vabene?")

    def test_frasi_think(self):
        s = self.st.Sentences()
        out = s.feed("<think>ragiono a lungo.</think>Ecco. ") + s.feed("Fine.") + s.flush()
        self.assertEqual(out, ["Ecco.", "Fine."])

    def test_pulizia(self):
        self.assertEqual(self.st.clean("[commossa] Che **bella** domanda!"), ("Che bella domanda!", "commossa"))
        self.assertEqual(self.st.clean("Vedi [qui](https://x.org) 😀")[0], "Vedi qui")
        self.assertEqual(self.st.clean("```python")[0], "")

    def test_lessico(self):
        with tempfile.TemporaryDirectory() as d:
            sys_l, usr_l = os.path.join(d, "a.tsv"), os.path.join(d, "b.tsv")
            open(sys_l, "w", encoding="utf-8").write("# commento\nancora\tàncora\nbravo\t[[ brˈaːvo ]]\n")
            open(usr_l, "w", encoding="utf-8").write("ancora\tancóra\n")
            lex = self.st.load_lexicon(sys_l, usr_l)
            # l'utente vince; le righe con i fonemi [[ ]] si saltano
            self.assertEqual(self.st.apply_lexicon("Ancora, bravo!", lex), "ancóra, bravo!")

    def test_numeri_lunghi(self):
        n = self.st.say_numbers
        self.assertEqual(n("Ci sono 12345 stelle.", "it"),
                         "Ci sono dodici mila trecento quarantacinque stelle.")
        self.assertEqual(n("1.234.567,89 euro", "it"),
                         "un milione duecento trentaquattro mila cinquecento sessantasette "
                         "virgola ottantanove euro")
        self.assertEqual(n("7.900.000.000 abitanti", "it"), "sette miliardi novecento milioni di abitanti")
        self.assertEqual(n("1.000.000 e 21000 o 101.000", "it"), "un milione e ventun mila o cento un mila")
        self.assertEqual(n("18\u00a0000\u00a0000 euro", "it"), "diciotto milioni di euro")
        self.assertEqual(n("-40000 gradi, il 12.500%", "it"), "meno quaranta mila gradi, il dodici mila cinquecento per cento")
        self.assertEqual(n("Codice 00391", "it"), "Codice zero zero tre nove uno")
        # anni, ore, date e numeri piccoli restano a espeak-ng
        for t in ("Nel 1923.", "Alle 10:30 del 10.12.2026.", "Vale 3,14 e 0,05.", "Il 15%."):
            self.assertEqual(n(t, "it"), t)
        self.assertEqual(n("About 1,234,567 people.", "en"),
                         "About one million two hundred thirty-four thousand five hundred sixty-seven people.")
        self.assertEqual(n("12345.67 m", "en"), "twelve thousand three hundred forty-five point six seven m")

    def test_visemi(self):
        ph = ['t', 'ʃ', 'ˈ', 'a', 'o', ',', ' ', 'm', 'i', 'f', 'u', 'ɛ']
        self.assertEqual(self.st.visemes(ph), ["C", "C", "A", "O", "", "", "M", "I", "F", "U", "E"])

    def test_regole(self):
        r = self.st.rules("it", 80)
        self.assertIn("80 parole", r)
        self.assertIn("trascrizione automatica", r)
        self.assertIn("[sorride]", r)
        self.assertNotIn("[sorride]", self.st.rules("it", 80, emotions=False))


@unittest.skipUnless(HAVE_GI, "serve PyGObject")
class TestEntita(unittest.TestCase):
    def test_file_predefinito(self):
        import entity
        e = entity.load(os.path.join(APP, "entities", "ellittica.md"))
        self.assertEqual(e["name"], "Ellittica")
        self.assertFalse(entity.quid_missing(e))          # ha la sua identità completa
        self.assertIn("cinema muto", e["quid"])
        self.assertIn("Trieste nel 1903", e["story"])
        # il suo creatore e la sua casa (la Storia resta sotto le 350 parole)
        self.assertIn("Nunzio Curcuruto", e["quid"])
        self.assertIn("RuscaLinux", e["story"])
        self.assertLess(len(e["story"].split()), 350)
        self.assertIn("L'unica eccezione è il suo creatore", e["never"])
        self.assertIn("Ama farsi chiamare Aura", e["character"])
        self.assertIn("«Aura»", e["story"])
        self.assertAlmostEqual(e["speed"], 0.95)
        self.assertIn("Chiaro e semplice", e["speech"])
        p = entity.system_prompt(e, "it", 80)
        self.assertEqual(e["nick"], "Aura")
        self.assertTrue(p.startswith("Sei Ellittica, ma ami farti chiamare Aura"))
        self.assertTrue(entity.system_prompt(e, "en", 80).startswith("You are Ellittica, but you love to be called Aura"))
        self.assertLess(p.index("cinema muto"), p.index("Trieste nel 1903"))
        self.assertLess(p.index("Trieste nel 1903"), p.index("Intellettuale"))

    def test_vecchia_copia_si_aggiorna(self):
        """La copia mai toccata della vecchia Ellittica (quid da scrivere)
        diventa la nuova; una copia modificata dall'utente resta sua."""
        import hashlib
        import entity
        d = tempfile.mkdtemp()
        old = ("# Ellittica\n\n## Quid\nIl tratto centrale che decidi tu.\n").encode()
        user = os.path.join(d, "ellittica.md")
        open(user, "wb").write(old)
        saved = (entity.USER_DIR, dict(entity.OLD_DEFAULTS))
        entity.USER_DIR = d
        entity.OLD_DEFAULTS["ellittica.md"] = {hashlib.sha256(old).hexdigest()}
        try:
            entity.ensure_default()
            self.assertFalse(entity.quid_missing(entity.load(user)))
            open(user, "w").write("# Ellittica\n\n## Quid\nLa mia.\n")
            entity.ensure_default()
            self.assertEqual(entity.load(user)["quid"], "La mia.")
        finally:
            entity.USER_DIR, entity.OLD_DEFAULTS = saved[0], saved[1]

    def test_versione_predefinita_mai_fra_le_vecchie(self):
        """Se l'impronta di oggi finisse in OLD_DEFAULTS, la copia dell'utente
        si rifarebbe a ogni avvio."""
        import entity
        for name, old in entity.OLD_DEFAULTS.items():
            self.assertNotIn(entity._sha256(os.path.join(entity.SYSTEM_DIR, name)), old)

    def test_quid_per_primo(self):
        import entity
        e = entity.parse("# Nora\n\n## Carattere\nCuriosa.\n\n## Quid\nAma i treni.\n\n## Voce\nvoce: it_IT-x\nvelocità: 2\n")
        self.assertFalse(entity.quid_missing(e))
        self.assertEqual((e["voice_name"], e["speed"]), ("it_IT-x", 1.3))
        self.assertEqual(e["nick"], "")                   # senza la sezione Nome vale il titolo
        self.assertTrue(entity.system_prompt(e, "it", 50).startswith("Sei Nora."))
        p = entity.system_prompt(e, "it", 50)
        self.assertLess(p.index("Ama i treni"), p.index("Curiosa"))


@unittest.skipUnless(HAVE_GI, "serve PyGObject")
class TestVosk(unittest.TestCase):
    def test_modelli(self):
        import rusca_vosk as rv
        with tempfile.TemporaryDirectory() as d:
            for name, big in (("vosk-model-small-it-0.22", 10), ("vosk-model-it-0.22", 1000)):
                os.makedirs(os.path.join(d, name, "am"))
                os.makedirs(os.path.join(d, name, "conf"))
                open(os.path.join(d, name, "am", "final.mdl"), "wb").write(b"x" * big)
            os.makedirs(os.path.join(d, "non-un-modello"))
            old = rv.MODEL_DIRS
            rv.MODEL_DIRS = (d,)
            try:
                found = [os.path.basename(p) for p in rv.find_models()]
            finally:
                rv.MODEL_DIRS = old
            self.assertEqual(found, ["vosk-model-it-0.22", "vosk-model-small-it-0.22"])
        self.assertEqual(rv.model_language("/x/vosk-model-small-it-0.22"), "it")
        self.assertEqual(rv.model_language("/x/vosk-model-en-us-0.22"), "en")


@unittest.skipIf(cairo is None, "serve pycairo")
class TestVolto(unittest.TestCase):
    def test_stati_e_bocca(self):
        import face
        m = face.FaceModel()
        m.set_state("speaking")
        m.speech = (0.1, "A")
        for _ in range(60):
            m.step(1 / 60)
        self.assertGreater(m.mouth_h, .5)
        m.speech = (0.0, "M")
        for _ in range(60):
            m.step(1 / 60)
        self.assertLess(m.mouth_h, .1)
        m.set_emotion("commossa", 1)
        m.step(.1)
        self.assertEqual(m.emotion, "commossa")
        for _ in range(80):
            m.step(1 / 60)
        self.assertIsNone(m.emotion)

    def test_le_labbra_si_toccano_sulla_m(self):
        import face
        m = face.FaceModel()
        m.set_state("speaking")
        m.speech = (0.1, "A")
        for _ in range(30):
            m.step(1 / 60)
        m.speech = (0.05, "M")                          # una m vera: circa 70 ms
        for _ in range(4):
            m.step(1 / 60)
        self.assertLess(m.mouth_h, .1)

    def test_emozione_dura_quanto_la_voce(self):
        import face
        m = face.FaceModel(seed=1)
        m.set_state("thinking")
        m.set_emotion("malinconica")                    # arriva un attimo prima della voce
        m.set_state("speaking")
        for _ in range(60 * 10):
            m.step(1 / 60)
        self.assertEqual(m.emotion, "malinconica")      # una frase lunga non la perde
        m.set_state("listening")
        self.assertIsNone(m.emotion)                    # chi ascolta ha il volto di chi ascolta
        m.set_state("speaking")
        m.set_emotion("dolce")
        m.set_state("idle")
        for _ in range(int(60 * (face.EMOTION_TAIL + .2))):
            m.step(1 / 60)
        self.assertIsNone(m.emotion)

    def test_battito_di_ciglia(self):
        """Chiude in fretta e riapre piano, fino in fondo, anche in pausa."""
        import face
        m = face.FaceModel(seed=4)
        m.start_blink(double=False)
        lids = []
        while m.blink > 0:
            m.blink = max(0.0, m.blink - .01)
            lids.append(m.lid)
        top = lids.index(max(lids))
        self.assertGreater(max(lids), .98)
        self.assertLess(top, len(lids) * .4)
        m.set_state("paused")
        n = prev = 0
        for _ in range(60 * 60):
            m.step(1 / 60)
            n += m.blink > prev
            prev = m.blink
        self.assertGreater(n, 8)

    def test_materializzazione(self):
        import face
        m = face.FaceModel()
        self.assertEqual(m.appear, 1.0)                 # senza richiesta è già comparsa
        m.start_appear()
        self.assertEqual(m.appear, 0.0)
        for _ in range(int(face.APPEAR_TIME * 60) + 5):
            m.step(1 / 60)
        self.assertEqual(m.appear, 1.0)
        r = face.FaceModel(reduce_motion=True)
        r.start_appear()
        self.assertEqual(r.appear, 1.0)                 # animazioni ridotte: compare subito

    @unittest.skipIf(cairo is None, "serve pycairo")
    def test_disegno_durante_la_comparsa(self):
        import face
        m = face.FaceModel()
        m.start_appear()
        for a in (0.0, .2, .5, .8, .99):
            m.appear = a
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 120, 120)
            face.draw(cairo.Context(surf), 120, 120, m)

    def test_palpebra_strana(self):
        import face
        m = face.FaceModel(seed=3)
        m.start_odd_lid(2.0)
        for _ in range(90):
            m.step(1 / 60)
        self.assertGreater(m.odd, .7)                   # la destra è calata...
        self.assertLess(m.lid_of(-1), m.lid + 1e-9)     # ...la sinistra no
        for _ in range(120):
            m.step(1 / 60)
        self.assertLess(m.odd, .1)                      # e poi risale
        m.set_state("thinking")
        for _ in range(120):
            m.step(1 / 60)
        self.assertGreater(m.odd, .9)                   # quando pensa resta giù
        r = face.FaceModel(reduce_motion=True, seed=3)
        for _ in range(60 * 30):
            r.step(1 / 60)
        self.assertEqual(r.odd, 0.0)                    # animazioni ridotte: mai da sola
        r.set_state("thinking")
        r.step(1 / 60)
        self.assertEqual(r.odd, 1.0)                    # ma pensando sì, senza discesa lenta

    def test_animazioni_ridotte(self):
        import face
        m = face.FaceModel(reduce_motion=True)
        m.set_state("thinking")
        for _ in range(120):
            m.step(1 / 60)
        self.assertEqual(m.tilt, 0.0)
        self.assertEqual(m.sway, 0.0)

    @unittest.skipIf(cairo is None, "serve pycairo")
    def test_disegno_ogni_stato(self):
        import face
        for state in face.STATES:
            m = face.FaceModel()
            m.set_state(state)
            m.step(.05)
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 200, 200)
            face.draw(cairo.Context(surf), 200, 200, m)
            data = bytes(surf.get_data())
            self.assertTrue(any(data[3::4]), state)     # qualcosa è stato disegnato

    def test_immagini_del_volto(self):
        """Ogni immagine di volto3d.json c'è, ed è grande quanto il suo riquadro."""
        import face
        d = face.D

        def check(name, box):
            s = face._img(name)
            self.assertEqual((s.get_width(), s.get_height()), (box[2] - box[0], box[3] - box[1]), name)
        b = face._img(d["base"])
        self.assertEqual((b.get_width(), b.get_height()), (d["lato"], d["lato"]))
        check(d["testa"]["file"], d["testa"]["box"])
        for lato in ("sx", "dx"):
            o = d["occhi"][lato]
            for n in [o["bulbo"]] + o["chiuso"]:
                check(n, o["box"])
            self.assertEqual(len(o["chiuso"]), len(o["livelli"]))
            for n in o["file"] if "file" in o else []:
                check(n, o["box"])
            so = d["sopracciglia"][lato]
            self.assertEqual(len(so["file"]), len(so["livelli"]))
            for n in so["file"]:
                check(n, so["box"])
        # la palpebra strana è a destra di chi guarda; a sinistra l'occhio si apre un poco
        self.assertEqual(len(d["occhi"]["dx"]["strana"]), len(d["occhi"]["dx"]["livelli_strana"]))
        for n in d["occhi"]["dx"]["strana"] + [d["occhi"]["sx"]["aperto"]]:
            check(n, d["occhi"]["dx" if "dx" in n else "sx"]["box"])

        def pieno(name, x, y):
            """Lo strato ha la pelle, non un buco: alfa piena in (x, y), da 0 a 1."""
            s = face._img(name)
            s.flush()
            i = int(y * (s.get_height() - 1)) * s.get_stride() + int(x * (s.get_width() - 1)) * 4
            self.assertGreater(s.get_data()[i + 3], 250, f"{name}: buco in {x}, {y}")
        for lato in ("sx", "dx"):
            for n in d["occhi"][lato]["chiuso"] + d["occhi"][lato].get("strana", []):
                pieno(n, .5, .03)
            for n in d["sopracciglia"][lato]["file"]:
                pieno(n, .5, .5)
        for f in d["bocca"]["forme"]:
            for n in f["file"]:
                pieno(n, .5, .05)
                pieno(n, .2, .3)
        forme = {f["nome"] for f in d["bocca"]["forme"]}
        self.assertIn("chiusa", forme)
        for f in d["bocca"]["forme"]:
            self.assertEqual(len(f["file"]), len(d["bocca"]["sorrisi"]))
            for n in f["file"]:
                check(n, d["bocca"]["box"])
        self.assertTrue(d["sagoma"])

    def test_si_inclina_solo_la_testa(self):
        """Il fondo e le spalle stanno fermi, e i bordi non si scoprono mai."""
        import face

        def disegna(tilt):
            m = face.FaceModel(reduce_motion=True)
            m.tilt = tilt
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 500, 500)
            face.draw(cairo.Context(s), 500, 500, m)
            s.flush()
            return bytes(s.get_data()), s.get_stride()
        (a, st), (b, _) = disegna(0.0), disegna(.05)
        self.assertEqual(a[400 * st:], b[400 * st:])                # le spalle
        self.assertEqual(a[:40 * st], b[:40 * st])                  # il fondo
        self.assertNotEqual(a[150 * st:200 * st], b[150 * st:200 * st])     # la testa
        for y in (100, 250, 400):
            for x in (0, 499):
                self.assertEqual(b[y * st + x * 4 + 3], 255)

    def test_la_testa_parte_e_si_ferma_piano(self):
        import face
        m = face.FaceModel(seed=1)
        m.set_state("listening")
        prev, passi = m.tilt, []
        for _ in range(240):
            m.step(1 / 60)
            passi.append(abs(m.tilt - prev))
            prev = m.tilt
        self.assertLess(passi[0], max(passi) / 2)
        self.assertLess(max(passi), .003)
        self.assertLess(passi[-1], .0002)

    def test_a_riposo_una_bocca_sola(self):
        """I sorrisi tenuti a lungo (stati ed emozioni) cadono vicino a un passo:
        a metà fra due, gli angoli della bocca e il rossetto si vedono doppi."""
        import face
        passi = face.D["bocca"]["sorrisi"]
        for st in face.STATES:
            for emo in [None] + list(face.EMOTION):
                m = face.FaceModel(reduce_motion=True, seed=1)
                m.set_state(st)
                if emo:
                    m.set_emotion(emo, 99)
                for _ in range(240):
                    m.step(1 / 60)
                _i, f = face._between(passi, m.smile)
                f = face._smooth((f - .35) / .3)
                self.assertTrue(f < .02 or f > .98, f"{st} {emo}: sorriso {m.smile:.2f}, dissolvenza {f:.2f}")
        # e due passi vicini non sono mai troppo lontani
        self.assertLessEqual(max(b - a for a, b in zip(passi, passi[1:])), .36)

    def test_apertura_da_conversazione(self):
        import face
        self.assertLessEqual(face.MOUTH["O"][1], .55)
        self.assertLessEqual(face.MOUTH["U"][1], .30)
        m = face.FaceModel()
        m.set_state("speaking")
        m.speech = (1.0, "A")                           # anche una voce fortissima
        for _ in range(120):
            m.step(1 / 60)
        self.assertLessEqual(m.mouth_h, 1.001)
        aperture = [f["h"] for f in face.D["bocca"]["forme"]]
        for v, (_w, h, _r) in face.MOUTH.items():
            self.assertLess(min(abs(h - a) for a in aperture), .09, v)

    def test_movimento_uguale_con_pochi_fotogrammi(self):
        """A 15 fotogrammi al secondo la bocca segue la stessa curva che a 60."""
        import face

        def corsa(fps):
            m = face.FaceModel(reduce_motion=True)
            m.set_state("speaking")
            out = []
            for v in "AMO":
                m.speech = (.1, v)
                for _ in range(fps // 5):
                    m.step(1 / fps)
                out.append((m.mouth_h, m.mouth_w))
            return out
        for (h1, w1), (h2, w2) in zip(corsa(60), corsa(15)):
            self.assertAlmostEqual(h1, h2, places=6)
            self.assertAlmostEqual(w1, w2, places=6)

    def test_angoli_e_misure(self):
        """Gli angoli sono trasparenti e il centro pieno, a ogni misura e scala."""
        import face
        for w, h, dev in ((500, 500, 1), (333, 700, 1), (300, 300, 2)):
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w * dev, h * dev)
            s.set_device_scale(dev, dev)
            face.draw(cairo.Context(s), w, h, face.FaceModel())
            s.flush()
            d, st, n = s.get_data(), s.get_stride(), min(w, h) * dev
            x0, y0 = round((w * dev - n) / 2), round((h * dev - n) / 2)
            self.assertEqual(d[(y0 + 1) * st + (x0 + 1) * 4 + 3], 0)
            self.assertEqual(d[(y0 + n - 2) * st + (x0 + n - 2) * 4 + 3], 0)
            for x, y in ((n // 2, 1), (1, n // 2), (n - 2, n // 2), (n // 2, n - 2), (n // 2, n // 2)):
                self.assertEqual(d[(y0 + y) * st + (x0 + x) * 4 + 3], 255, (w, h, dev, x, y))

    def test_tempo_di_disegno(self):
        """Il volto non deve togliere il processore ai motori (sezione 1.7.8)."""
        import time
        import face
        m = face.FaceModel(seed=2)
        m.set_state("speaking")
        m.speech = (0.08, "A")
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 700, 700)
        cr = cairo.Context(surf)
        face.draw(cr, 700, 700, m)                    # il primo carica e scala le immagini
        t = time.perf_counter()
        for _ in range(30):
            m.step(1 / 60)
            face.draw(cr, 700, 700, m)
        ms = (time.perf_counter() - t) / 30 * 1000
        self.assertLess(ms, 40, f"{ms:.1f} ms a fotogramma")


@unittest.skipUnless(HAVE_GI, "serve PyGObject")
class TestTurno(unittest.TestCase):
    """Un turno intero con riconoscitore, modello e voce finti."""

    def test_turno(self):
        import conversation as cv

        class Rec:
            def accept(self, d): return True
            def result(self): return {}
            def reset(self): pass

        class Engine:
            def __init__(self): self.body = None
            def cancel(self): pass
            def chat_stream(self, body, stop, timeout=0):
                self.body = body
                for p in ["[sorride] Certo, te lo spiego ", "con calma. Prima ", "una cosa, poi l'altra."]:
                    yield p, ""

        class Speaker:
            def __init__(self): self.said, self.paces, self.first_audio = [], [], None
            def say(self, t, e=None, pace=1.0, pause=None):
                self.said.append((t, e)); self.paces.append(pace); self.first_audio = time.monotonic()
            def pause(self, s): self.said.append(("", "pausa"))
            def wait_idle(self, ev=None): return True
            def stop(self): pass

        states, eng, spk = [], Engine(), Speaker()
        c = cv.Conversation(Rec(), spk, eng, lambda *q: "SISTEMA", lambda: 160,
                            states.append, lambda l: None, lambda k: None)
        c._set_state = lambda st: states.append(st) if not states or states[-1] != st else None
        c._turn("come [funziona] la luce", 0.7, time.monotonic())
        self.assertEqual(eng.body["messages"][0], {"role": "system", "content": "SISTEMA"})
        self.assertEqual(eng.body["messages"][-1]["content"], "come [funziona] la luce")
        self.assertEqual(eng.body["max_tokens"], cv.MAX_TOKENS)
        self.assertEqual(spk.said[0], ("Certo, te lo spiego con calma.", "sorride"))
        self.assertEqual(spk.said[1], ("Prima una cosa, poi l'altra.", "sorride"))   # l'emozione resta
        self.assertEqual(states, ["thinking", "speaking"])
        self.assertEqual(c.history[-1]["role"], "assistant")
        c.restart()
        self.assertEqual(c.history, [])

    def test_quit_aspetta_il_thread(self):
        """Il riconoscitore si libera solo a thread fermo (crash di Vosk)."""
        import conversation as cv
        busy = threading.Event()

        class Rec:
            def accept(self, d):
                busy.set(); time.sleep(0.3); return False
            def partial(self): return ""
            def result(self): return {}
            def reset(self): pass

        class Nothing:
            def cancel(self): pass
            def stop(self): pass
            def say(self, *a, **k): pass
            def pause(self, s): pass
            def wait_idle(self, ev=None): return True

        c = cv.Conversation(Rec(), Nothing(), Nothing(), lambda *q: "", lambda: 10,
                            lambda s: False, lambda l: False, lambda k: False)
        c._start_mic = lambda: setattr(c, "_mic", type("M", (), {
            "poll": lambda self: None,
            "stdout": type("S", (), {"read": lambda self, n: b"\0" * n})(),
            "terminate": lambda self: None, "wait": lambda self, timeout=0: 0})())
        c.start()
        self.assertTrue(busy.wait(3))
        self.assertTrue(c.quit())
        self.assertFalse(c._thread.is_alive())


@unittest.skipUnless(HAVE_GI, "serve PyGObject")
class TestVoce(unittest.TestCase):
    """Speaker con un ruscapiper-stream finto e un pw-play finto che salva
    ciò che riceve."""

    def _speaker(self, d):
        import rusca_piper as rp
        stream = os.path.join(d, "ruscapiper-stream")
        open(stream, "w").write(FAKE_STREAM.replace("/usr/bin/env python3", sys.executable))
        os.chmod(stream, 0o755)
        voce = os.path.join(d, "voce.onnx")
        open(voce, "wb").close()
        open(voce + ".json", "w").write('{"audio": {"sample_rate": 16000}}')
        out = os.path.join(d, "audio.raw")
        fake = os.path.join(d, "pw-play")
        with open(fake, "w") as f:
            f.write("#!/bin/sh\n[ \"$1\" = --help ] && { echo '  -a | --raw   RAW mode'; exit 0; }\n"
                    "echo \"$@\" > '%s.args'\ncat > '%s'\n" % (out, out))
        os.chmod(fake, 0o755)
        self._old = (rp.STREAM, rp.PW_PLAY)
        rp.STREAM, rp.PW_PLAY = stream, fake
        spk = rp.Speaker(voce, 1.0)
        return spk, out

    def tearDown(self):
        import rusca_piper as rp
        if hasattr(self, "_old"):
            rp.STREAM, rp.PW_PLAY = self._old

    def test_silenzio_iniziale_e_frase(self):
        import rusca_piper as rp
        with tempfile.TemporaryDirectory() as d:
            spk, out = self._speaker(d)
            spk.say("Ciao.")
            self.assertTrue(spk.busy)
            deadline = time.monotonic() + 5
            while spk.busy and time.monotonic() < deadline:
                time.sleep(0.02)
            spk.close()
            time.sleep(0.2)
            data = open(out, "rb").read()
            pre = int(16000 * rp.PREROLL) * 2
            self.assertEqual(data[:pre], b"\0" * pre)          # silenzio iniziale
            self.assertIn(b"\xa0\x0f" * 1600, data)             # la frase
            args = open(out + ".args").read().split()
            self.assertEqual(args[0], "--raw")              # PipeWire recente: dati grezzi
            self.assertEqual(args[-1], "-")

    def test_raw_solo_se_esiste(self):
        import rusca_piper as rp
        with tempfile.TemporaryDirectory() as d:
            new, old = os.path.join(d, "nuovo"), os.path.join(d, "vecchio")
            open(new, "w").write("#!/bin/sh\necho '  -a | --raw  RAW mode'\n")
            open(old, "w").write("#!/bin/sh\necho '  --format=VALUE'\n")
            for f in (new, old):
                os.chmod(f, 0o755)
            self.assertEqual(rp.pw_raw_args(new), ["--raw"])
            self.assertEqual(rp.pw_raw_args(old), [])

    def test_errore_segnalato(self):
        with tempfile.TemporaryDirectory() as d:
            spk, _out = self._speaker(d)
            errors = []
            spk.on_error = lambda key: errors.append(key)
            spk.say("ERRORE")           # il ruscapiper-stream finto risponde con il flag 2
            ctx = GLib.MainContext.default()
            deadline = time.monotonic() + 3
            while not errors and time.monotonic() < deadline:
                ctx.iteration(False)
                time.sleep(0.01)
            spk.close()
            self.assertEqual(errors, ["err_voice"])


@unittest.skipUnless(HAVE_GI, "serve PyGObject")
class TestFineFrase(unittest.TestCase):
    """Con il rumore di fondo Vosk non chiude mai la frase: la chiude la pausa."""

    def test_pausa_chiude_la_frase(self):
        import conversation as cv
        asked = []

        class Rec:
            calls = 0
            def accept(self, d): return False          # Vosk non dichiara mai la fine
            def partial(self):
                Rec.calls += 1
                return "spiegami la seconda" if Rec.calls < 3 else "spiegami la seconda guerra mondiale"
            def final_result(self):
                return {"result": [{"word": w, "conf": 0.95} for w in
                                   "spiegami la seconda guerra mondiale".split()]}
            def result(self): return {}
            def reset(self): pass

        class Engine:
            def cancel(self): pass
            def chat_stream(self, body, stop, timeout=0):
                asked.append(body["messages"][-1]["content"])
                yield "Certo.", ""

        class Speaker:
            first_audio = None
            def say(self, *a, **k): pass
            def pause(self, s): pass
            def wait_idle(self, ev=None): return True
            def stop(self): pass

        c = cv.Conversation(Rec(), Speaker(), Engine(), lambda *q: "", lambda: 10,
                            lambda s: False, lambda l: False, lambda k: False, pause=0.2)
        c._start_mic = lambda: setattr(c, "_mic", type("M", (), {
            "poll": lambda self: None,
            "stdout": type("S", (), {"read": lambda self, n: (time.sleep(0.02), b"\0" * n)[1]})(),
            "terminate": lambda self: None, "wait": lambda self, timeout=0: 0})())
        c._drain_mic = lambda: None
        c.start()
        deadline = time.monotonic() + 5
        while not asked and time.monotonic() < deadline:
            time.sleep(0.05)
        c.quit()
        self.assertEqual(asked[:1], ["spiegami la seconda guerra mondiale"])

    def test_finale_vuoto_usa_il_parziale(self):
        """Il modello italiano grande può dare un risultato finale vuoto."""
        import conversation as cv
        asked = []

        class Rec:
            def accept(self, d): return False
            def partial(self): return "spiegami la seconda guerra mondiale"
            def final_result(self): return {"text": ""}
            def result(self): return {}
            def reset(self): pass

        class Engine:
            def cancel(self): pass
            def chat_stream(self, body, stop, timeout=0):
                asked.append(body["messages"][-1]["content"])
                yield "Certo.", ""

        class Speaker:
            first_audio = None
            def say(self, *a, **k): pass
            def pause(self, s): pass
            def wait_idle(self, ev=None): return True
            def stop(self): pass

        c = cv.Conversation(Rec(), Speaker(), Engine(), lambda *q: "", lambda: 10,
                            lambda s: False, lambda l: False, lambda k: False, pause=0.2)
        c._start_mic = lambda: setattr(c, "_mic", type("M", (), {
            "poll": lambda self: None,
            "stdout": type("S", (), {"read": lambda self, n: (time.sleep(0.02), b"\0" * n)[1]})(),
            "terminate": lambda self: None, "wait": lambda self, timeout=0: 0})())
        c._drain_mic = lambda: None
        c.start()
        deadline = time.monotonic() + 5
        while not asked and time.monotonic() < deadline:
            time.sleep(0.05)
        c.quit()
        self.assertEqual(asked[:1], ["spiegami la seconda guerra mondiale"])


@unittest.skipUnless(HAVE_GI, "serve PyGObject")
class TestTurniAlternati(unittest.TestCase):
    """Il chat template di Mistral rifiuta un assistente prima della prima
    domanda e due turni dello stesso ruolo (errore 500 di llama-server)."""

    def check(self, msgs):
        self.assertEqual(msgs[0]["role"], "system")
        roles = [m["role"] for m in msgs[1:]]
        self.assertEqual(roles[0], "user")
        for a, b in zip(roles, roles[1:]):
            self.assertNotEqual(a, b)

    def test_saluto_nel_sistema(self):
        import conversation as cv
        h = [{"role": "assistant", "content": "Ciao, sono Ellittica."},
             {"role": "user", "content": "spiegami la seconda guerra mondiale"}]
        msgs = cv.alternate("SISTEMA", h)
        self.check(msgs)
        self.assertIn("Ciao, sono Ellittica.", msgs[0]["content"])
        self.assertEqual(len(msgs), 2)

    def test_due_domande_di_fila(self):
        import conversation as cv
        h = [{"role": "user", "content": "uno"}, {"role": "assistant", "content": "a"},
             {"role": "user", "content": "due"}, {"role": "user", "content": "tre"}]
        msgs = cv.alternate("S", h)
        self.check(msgs)
        self.assertEqual(msgs[-1]["content"], "due\ntre")

    def test_turno_dopo_il_saluto(self):
        import conversation as cv

        class Engine:
            def __init__(self): self.body = None
            def cancel(self): pass
            def chat_stream(self, body, stop, timeout=0):
                self.body = body
                yield "Certo.", ""

        class Speaker:
            first_audio = None
            def say(self, *a, **k): pass
            def pause(self, s): pass
            def wait_idle(self, ev=None): return True
            def stop(self): pass

        eng = Engine()
        c = cv.Conversation(None, Speaker(), eng, lambda *q: "S", lambda: 10,
                            lambda s: False, lambda l: False, lambda k: False)
        c._set_state = lambda st: None
        c.history.append({"role": "assistant", "content": "Ciao, sono Ellittica."})
        c._turn("come stai", 1.0, time.monotonic())
        self.check(eng.body["messages"])


FAKE_STREAM = r"""#!/usr/bin/env python3
import struct, sys
out = sys.stdout.buffer
args = sys.argv[1:]
if "--voice" not in args or args[args.index("--voice") + 1].endswith("rotta.onnx"):
    sys.stderr.write("non riesco ad aprire la voce\n"); sys.exit(1)
if args[args.index("--voice") + 1].endswith("chiacchierona.onnx"):
    # come l'ONNX Runtime di Debian: centinaia di righe prima di essere pronto
    for i in range(3000):
        sys.stderr.write(f"Schema error: Trying to register schema with name Op{i} (domain:  version: 1), but it is already registered\n\n")
    sys.stderr.flush()
out.write(b"RPS1" + struct.pack("<I", 1)); out.flush()
for line in sys.stdin.buffer:
    cid, scale, text = line.decode().rstrip("\n").split("\t", 2)
    cid = int(cid)
    if text == "ERRORE":
        out.write(struct.pack("<4s6I", b"RPSC", cid, 3, 0, 0, 0, 0)); out.flush(); continue
    n = 1600
    pcm = struct.pack(f"<{n}h", *([4000] * n))
    ph = [ord("a"), ord("a"), 0, ord("m"), ord("m"), 0, ord("o"), ord("o")]
    al = [400, 0, 400, 0, 800, 0]
    if args[args.index("--voice") + 1].endswith("senza_allineamenti.onnx"):
        al = []            # come quasi tutte le voci pubblicate
    out.write(struct.pack("<4s6I", b"RPSC", cid, 1, 16000, n, len(ph), len(al)))
    out.write(pcm + struct.pack(f"<{len(ph)}I", *ph) + struct.pack(f"<{len(al)}i", *al))
    out.flush()
"""


@unittest.skipUnless(HAVE_GI, "serve PyGObject")
class TestRuscapiperStream(unittest.TestCase):
    """La voce con ruscapiper-stream (qui finto, stesso protocollo)."""

    def setUp(self):
        import rusca_piper as rp
        self.rp = rp
        self.d = tempfile.mkdtemp()
        self.stream = os.path.join(self.d, "ruscapiper-stream")
        open(self.stream, "w").write(FAKE_STREAM.replace("/usr/bin/env python3", sys.executable))
        os.chmod(self.stream, 0o755)
        self.out = os.path.join(self.d, "audio.raw")
        play = os.path.join(self.d, "pw-play")
        open(play, "w").write("#!/bin/sh\n[ \"$1\" = --help ] && exit 0\ncat > '%s'\n" % self.out)
        os.chmod(play, 0o755)
        self.old = (rp.STREAM, rp.PW_PLAY)
        rp.STREAM, rp.PW_PLAY = self.stream, play
        self.voice = os.path.join(self.d, "voce.onnx")
        open(self.voice, "wb").close()
        open(self.voice + ".json", "w").write('{"audio": {"sample_rate": 16000}}')

    def tearDown(self):
        self.rp.STREAM, self.rp.PW_PLAY = self.old
        import shutil
        shutil.rmtree(self.d, ignore_errors=True)

    def test_senza_ruscapiper_engine(self):
        """Senza ruscapiper-stream la voce non parte, con un errore chiaro."""
        self.rp.STREAM = os.path.join(self.d, "non-installato")
        with self.assertRaises(self.rp.PiperError) as e:
            self.rp.Speaker(self.voice, 1.0)
        self.assertEqual(e.exception.key, "err_no_piper")

    def test_pausa_secondo_la_punteggiatura(self):
        g = self.rp.sentence_gap
        self.assertGreater(g("E poi…"), g("Come stai?"))
        self.assertGreater(g("Come stai?"), g("Sto bene."))
        self.assertGreater(g("Sto bene."), g("Prima la luce,"))
        self.assertEqual(g("«Come stai?»"), g("Come stai?"))
        self.assertGreater(g(""), 0)

    def test_visemi_solo_dove_si_sente_la_voce(self):
        pausa = self.rp.GAP + 1
        levels = [0, 0, .1, .1] + [0] * pausa + [.1, .1, .1, .1, 0]
        self.assertEqual(self.rp.spread_visemes(levels, ["A", "", "M", "O"]),
                         ["", "", "A", "A"] + [""] * pausa + ["M", "M", "O", "O", ""])
        # uno stacco breve fra due parole non chiude la bocca
        self.assertEqual(self.rp.spread_visemes([.1, 0, .1, .1], ["A", "", "O"]), ["A", "A", "O", "O"])
        self.assertEqual(self.rp.bridge(["", "A", "", "M", ""], 5), ["", "A", "A", "M", ""])
        self.assertEqual(self.rp.spread_visemes([0, 0], ["A"]), ["", ""])
        self.assertEqual(self.rp.spread_visemes([.1], []), [""])
        self.assertEqual(self.rp.spread_visemes([], ["A"]), [])

    def test_segmenti(self):
        seg = self.rp.segments([ord("a"), ord("a"), 0, ord("m"), 0, ord("o")], [10, 5, 7, 20])
        self.assertEqual(seg, [("A", 15), ("M", 7), ("O", 20)])
        self.assertEqual(self.rp.segments([ord("a"), ord("a")], [1]), [])   # lunghezze sbagliate
        # l'accento tonico non è un suono: prima chiudeva la bocca su ogni vocale accentata
        self.assertEqual(self.rp.segments([ord("m"), 0, ord("ˈ"), 0, ord("a"), 0, ord("ː")], [5, 6, 10, 4]),
                         [("M", 5), ("A", 20)])

    def test_frase_detta_con_i_visemi_veri(self):
        self.assertTrue(self.rp.available())
        spk = self.rp.Speaker(self.voice, 1.0)
        self.assertEqual(spk.rate, 16000)
        spk.say("Ciao.")
        deadline = time.monotonic() + 5
        while spk.busy and time.monotonic() < deadline:
            time.sleep(0.02)
        vis = [v for _t, _a, v in spk.timeline]
        spk.close()
        time.sleep(0.2)
        data = open(self.out, "rb").read()
        self.assertIn(struct.pack("<h", 4000) * 1600, data)
        # 1600 campioni a 16 kHz = 5 blocchi da 20 ms: A A? M O O secondo le durate
        self.assertEqual(vis[:5], ["A", "M", "O", "O", "O"])

    def test_ritmo_e_silenzio(self):
        """pace cambia la velocità solo per quella frase; pause() è silenzio."""
        spk = self.rp.Speaker(self.voice, 1.0)
        scales, synth = [], spk.voice.synthesize
        spk.voice.synthesize = lambda text, scale: (scales.append(round(scale, 3)), synth(text, scale))[1]
        spk.say("Ciao.", pace=1.25)
        spk.pause(0.5)
        spk.say("Ciao.")
        deadline = time.monotonic() + 5
        while spk.busy and time.monotonic() < deadline:
            time.sleep(0.02)
        spk.close()
        time.sleep(0.2)
        self.assertEqual(scales, [0.8, 1.0])
        data = open(self.out, "rb").read()
        self.assertIn(b"\0\0" * int(16000 * 0.65), data)    # 0,2 dopo la frase + 0,5 di pausa

    def test_bocca_senza_allineamenti(self):
        """Le voci pubblicate non danno gli allineamenti: la bocca segue lo
        stesso i fonemi, in parti uguali."""
        self.assertEqual(self.rp.group_visemes([ord("a"), ord("a"), 0, ord("m"), 0, ord(" "), 0, ord("o")]),
                         ["A", "M", "", "O"])
        voce = os.path.join(self.d, "senza_allineamenti.onnx")
        open(voce, "wb").close()
        open(voce + ".json", "w").write('{"audio": {"sample_rate": 16000}}')
        spk = self.rp.Speaker(voce, 1.0)
        spk.say("Ciao.")
        deadline = time.monotonic() + 5
        while spk.busy and time.monotonic() < deadline:
            time.sleep(0.02)
        vis = [v for _t, _a, v in spk.timeline if v]
        spk.close()
        self.assertEqual(sorted(set(vis)), ["A", "M", "O"])

    def test_stderr_pieno_non_blocca(self):
        """L'ONNX Runtime di Debian scrive oltre 64 KB su stderr prima che la
        voce sia pronta: RuscaLLisse deve leggerlo, o resta ad aspettare."""
        voce = os.path.join(self.d, "chiacchierona.onnx")
        open(voce, "wb").close()
        esito = []
        t = threading.Thread(target=lambda: esito.append(self.rp.Speaker(voce, 1.0)), daemon=True)
        t.start()
        t.join(10)
        self.assertTrue(esito, "Speaker bloccato: stderr di ruscapiper-stream non letto")
        esito[0].close()

    def test_errore_e_voce_rotta(self):
        spk = self.rp.Speaker(self.voice, 1.0)
        errors = []
        spk.on_error = errors.append
        spk.say("ERRORE")
        spk.say("Ciao.")                 # dopo un errore il flusso resta allineato
        ctx = GLib.MainContext.default()
        deadline = time.monotonic() + 5
        while (spk.busy or not errors) and time.monotonic() < deadline:
            ctx.iteration(False)
            time.sleep(0.01)
        self.assertEqual(errors, ["err_voice"])
        self.assertTrue(any(v for _t, _a, v in spk.timeline))
        spk.close()
        with self.assertRaises(RuntimeError):
            self.rp.Speaker(os.path.join(self.d, "rotta.onnx"), 1.0)


@unittest.skipUnless(HAVE_GI, "serve PyGObject")
class TestConoscenza(unittest.TestCase):
    """Storia, ricordi e biblioteca di un'entità (knowledge.py)."""

    RICORDO = "# Il molo\nquando: 1918\ntemi: mare, bora\n\nLa sera andavo sul molo con mia madre.\n"
    SCHEDA = ("# La stanza cinese di Searle\nautore: John Searle\nanno: 1980\n\n"
              "## In breve\nUn programma manipola simboli: la sintassi non basta per la semantica.\n\n"
              "## Le risposte\n- Del sistema: capisce la stanza intera.\n- Del robot: serve un corpo.\n")
    ALTRA = "# Il percettrone\nautori: Frank Rosenblatt\n\n## In breve\nUn neurone artificiale che impara da esempi.\n"

    def setUp(self):
        import knowledge
        self.k = knowledge
        self.root = tempfile.mkdtemp()
        for kind, name, text in (("memories", "molo.md", self.RICORDO),
                                 ("libraries", "schede/searle.md", self.SCHEDA),
                                 ("libraries", "schede/percettrone.md", self.ALTRA)):
            path = os.path.join(self.root, kind, "nora", name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "w", encoding="utf-8").write(text)
        self.kn = knowledge.Knowledge("nora", self.root)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)

    def test_testata(self):
        title, meta, body = self.k.split_header(self.RICORDO, "x")
        self.assertEqual(title, "Il molo")
        self.assertEqual(meta, {"quando": "1918", "temi": "mare, bora"})
        self.assertTrue(body.startswith("La sera"))

    def test_pezzi_senza_spezzare_i_blocchi(self):
        chunks = self.k.chunks_of(self.SCHEDA, "x", "libraries")
        self.assertEqual([c[0] for c in chunks], ["La stanza cinese di Searle — In breve",
                                                   "La stanza cinese di Searle — Le risposte"])
        self.assertIn("- Del sistema: capisce la stanza intera.\n- Del robot: serve un corpo.", chunks[1][2])
        self.assertTrue(all("autore: John Searle" in c[2] for c in chunks))
        self.assertEqual(len(self.k.chunks_of(self.RICORDO, "x", "memories")), 1)
        lungo = "# T\n\n" + "\n\n".join("Frase numero %d sulla coscienza." % i for i in range(200))
        for _l, _h, text in self.k.chunks_of(lungo, "x", "libraries"):
            self.assertLessEqual(len(text), self.k.MAX_CHUNK + 40)
            self.assertTrue(text.endswith("coscienza."))

    def test_parole(self):
        self.assertEqual(self.k.terms("La Coscienza, le coscienze e Città"), ["coscie", "coscie", "citta"])
        w = self.k.query_weights("come [funzica] la stanza cinese", "parlavamo di Searle")
        self.assertEqual((w["stanza"], w["funzic"], w["searle"]), (1.0, .6, .3))

    def test_ricerca(self):
        mem, lib = self.kn.search("che cos'è la stanza cinese di Searle")
        self.assertEqual(mem, [])
        self.assertTrue(lib and all("Searle" in label for label, _t in lib))
        mem, lib = self.kn.search("ti ricordi il molo di sera")
        self.assertEqual([m[0] for m in mem], ["Il molo"])
        self.assertIn("quando: 1918", mem[0][1])
        self.assertEqual(self.kn.search("che tempo fa domani"), ([], []))
        self.assertEqual(self.kn.search(""), ([], []))

    def test_si_aggiorna_e_utente_vince(self):
        self.kn.warm()
        path = os.path.join(self.root, "memories", "nora", "molo.md")
        open(path, "w", encoding="utf-8").write("# Il faro\ntemi: faro\n\nIl faro di notte.\n")
        os.utime(path, ns=(time.time_ns(), time.time_ns() + 10**9))
        self.assertEqual([m[0] for m in self.kn.search("il faro")[0]], ["Il faro"])
        self.assertTrue(self.kn.has_any())
        self.assertFalse(self.k.Knowledge("nessuno", self.root).has_any())

    def test_storia_e_prompt(self):
        import entity
        e = entity.parse("# Nora\n\n## Carattere\nCuriosa.\n\n## Storia\nNata a Trieste.\n\n## Quid\nAma i treni.\n")
        p = entity.system_prompt(e, "it", 50)
        self.assertLess(p.index("Ama i treni"), p.index("Nata a Trieste"))
        self.assertLess(p.index("Nata a Trieste"), p.index("Curiosa"))
        self.assertNotIn("Ricordi che ti tornano", p)
        self.assertNotIn("biblioteca", p)
        mem, lib = self.kn.search("il molo di sera"), self.kn.search("stanza cinese")
        p = entity.system_prompt(e, "it", 50, True, mem[0], lib[1])
        self.assertIn("Ricordi che ti tornano in mente adesso:\nIl molo", p)
        self.assertIn("[La stanza cinese di Searle — In breve]", p)
        self.assertLess(p.index("La sera andavo"), p.index("Regole del parlato"))
        self.assertIn("\n9. I ricordi qui sopra", p)
        self.assertIn("\n10. I passi della tua biblioteca", p)
        self.assertEqual(entity.slug("/x/ellittica.md"), "ellittica")


@unittest.skipUnless(HAVE_GI, "serve PyGObject")
class TestBibliotecaPredefinita(unittest.TestCase):
    """I ricordi e le schede di Ellittica installati dal pacchetto (sezione 1.7.11)."""

    DIR = os.path.join(APP, "libraries", "ellittica", "schede")

    def test_schede_complete(self):
        import knowledge
        names = sorted(n for n in os.listdir(self.DIR) if n.endswith(".md"))
        self.assertEqual(len(names), 21)
        for n in names:
            text = open(os.path.join(self.DIR, n), encoding="utf-8").read()
            title, meta, body = knowledge.split_header(text, n)
            self.assertNotEqual(title, n, n)
            self.assertIn("temi", meta, n)
            self.assertTrue(set(meta) & {"autore", "autori"}, n)
            self.assertIn("## Che cosa direbbe", body, n)

    def test_ricordi_completi(self):
        import knowledge
        d = os.path.join(APP, "memories", "ellittica")
        names = sorted(n for n in os.listdir(d) if n.endswith(".md"))
        self.assertEqual(len(names), 13)
        for n in names:
            title, meta, body = knowledge.split_header(open(os.path.join(d, n), encoding="utf-8").read(), n)
            self.assertNotEqual(title, n, n)
            self.assertTrue({"quando", "temi"} <= set(meta), n)
            self.assertLessEqual(len(body), knowledge.MAX_MEMORY, n)
        kn = knowledge.Knowledge("ellittica", tempfile.mkdtemp())
        self.assertEqual([m[0] for m in kn.search("ti ricordi di metropolis")[0]], ["La donna-macchina"])
        self.assertEqual([m[0] for m in kn.search("hai paura della morte")[0]], ["L'ultimo inverno"])
        self.assertIn("Il nome del mio creatore", [m[0] for m in kn.search("chi ti ha creata")[0]])
        for q in ("come vuoi essere chiamata", "perché ti chiami Aura", "ciao Aura, chi ha scelto il tuo nome"):
            self.assertIn("Aura, il nome che ho scelto", [m[0] for m in kn.search(q)[0]], q)

    def test_ricerca_nelle_schede(self):
        import knowledge
        kn = knowledge.Knowledge("ellittica", tempfile.mkdtemp())
        self.assertTrue(kn.has_any())
        for question, expected in (("che cos'è la stanza cinese di Searle", "Searle"),
                                   ("parlami della teoria di Tononi", "informazione integrata"),
                                   ("chi era Turing", "Turing"),
                                   ("che cosa direbbe Dennett di te", "Dennett")):
            mem, lib = kn.search(question)
            self.assertEqual(mem, [])
            self.assertTrue(lib, question)
            self.assertIn(expected, lib[0][0], question)
        # RuscaLinux: la scheda, e può tornarle in mente il ricordo del suo creatore
        mem, lib = kn.search("che cos'è RuscaLinux")
        self.assertIn("RuscaLinux", lib[0][0])
        self.assertTrue(all(m[0] == "Il nome del mio creatore" for m in mem))
        self.assertEqual(kn.search("che tempo fa domani"), ([], []))
        self.assertEqual(kn.search("ciao come stai"), ([], []))


@unittest.skipUnless(HAVE_GI, "serve PyGObject")
class TestEspressione(unittest.TestCase):
    """Le emozioni: volto, ritmo della voce, [pausa]."""

    def test_ogni_emozione_ha_volto_e_ritmo(self):
        import face
        import speech_text as st
        self.assertEqual(set(st.EMOZIONI), set(face.EMOTION))
        self.assertEqual(set(st.EMOZIONI), set(st.PROSODIA))
        self.assertTrue(set(face.POSE) <= set(face.EMOTION))
        for pace, _after in st.PROSODIA.values():
            self.assertTrue(.85 <= pace <= 1.1)
        self.assertEqual(st.prosody(None), (1.0, None))

    def test_pausa(self):
        import speech_text as st
        self.assertEqual(st.split_pauses("[pausa] Era il 1929. [Pausa] [commossa] Morii."),
                         ["", "Era il 1929.", "[commossa] Morii."])
        self.assertEqual(st.clean("[pausa] Ciao."), ("Ciao.", None))   # mai detta ad alta voce

    def test_pose(self):
        import face
        m = face.FaceModel(seed=1)
        m.set_emotion("stupita", 5)
        for _ in range(90):
            m.step(1 / 60)
        self.assertGreater(m.mouth_h, .2)           # bocca socchiusa anche a riposo
        self.assertLess(m.gaze[1], 0)
        m.set_emotion("ironica", 5)
        for _ in range(240):
            m.step(1 / 60)
        self.assertGreater(m.odd, .5)               # la palpebra strana
        m.set_emotion("malinconica", 5)
        for _ in range(120):
            m.step(1 / 60)
        self.assertLess(m.smile, 0)
        self.assertGreater(m.gaze[1], 2)

    def test_turno_con_ritmo_e_pausa(self):
        import conversation as cv
        import speech_text as st

        class Engine:
            def cancel(self): pass
            def chat_stream(self, body, stop, timeout=0):
                for p in ["[malinconica] Morii nel 1929. [pausa] ", "Era inverno. [divertita] Ma eccomi qui."]:
                    yield p, ""

        class Speaker:
            def __init__(self): self.log, self.first_audio = [], None
            def say(self, t, e=None, pace=1.0, pause=None): self.log.append((t, e, pace, pause))
            def pause(self, s): self.log.append(("", "pausa", s, None))
            def wait_idle(self, ev=None): return True
            def stop(self): pass

        asked, spk = [], Speaker()
        c = cv.Conversation(None, spk, Engine(), lambda q, prev: asked.append((q, prev)) or "S",
                            lambda: 10, lambda s: None, lambda l: None, lambda k: None)
        c.history = [{"role": "assistant", "content": "Ciao, sono Nora."}]
        c._turn("quando sei morta", 1.0, time.monotonic())
        self.assertEqual(asked, [("quando sei morta", "Ciao, sono Nora.")])
        slow = st.PROSODIA["malinconica"]
        self.assertEqual(spk.log, [
            ("Morii nel 1929.", "malinconica", slow[0], slow[1]),
            ("", "pausa", st.PAUSA, None),
            ("Era inverno.", "malinconica", slow[0], slow[1]),
            ("Ma eccomi qui.", "divertita") + st.PROSODIA["divertita"]])


class TestSicurezza(unittest.TestCase):
    def test_niente_moduli_di_rete(self):
        """Solo rusca_engine.py parla con 127.0.0.1 (specifiche, sezione 11)."""
        for name in os.listdir(APP):
            if not name.endswith(".py") or name == "rusca_engine.py":
                continue
            tree = ast.parse(open(os.path.join(APP, name), encoding="utf-8").read())
            for node in ast.walk(tree):
                mods = []
                if isinstance(node, ast.Import):
                    mods = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    mods = [node.module]
                for m in mods:
                    self.assertNotIn(m.split(".")[0], NET, f"{name}: {m}")

    def test_copie_identiche(self):
        for f in ("rusca_engine.py", "rusca_markdown.py", "markdown_it_mark.py", "style.css"):
            a = open(os.path.join(APP, f), "rb").read()
            b = open(os.path.join(APP, "..", "ruscallama", f), "rb").read()
            self.assertEqual(a, b, f)

    def test_niente_testo_salvato(self):
        """La conversazione non si scrive su disco: conversation.py non apre file."""
        tree = ast.parse(open(os.path.join(APP, "conversation.py"), encoding="utf-8").read())
        calls = [n.func.id for n in ast.walk(tree)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)]
        self.assertNotIn("open", calls)


if __name__ == "__main__":
    unittest.main()
