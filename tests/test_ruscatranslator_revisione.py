"""RuscaLinux OS Apps — test della revisione di RuscaTranslator — 2.00.0 — GPL-3.0

Strati di qualità tra italiano e inglese (revisore.py, traduzione.py, regole
e falsi amici di raglin.py) e banco di prova (tests/bench_ruscatranslator/).
Nessun modello: un motore finto recita le risposte. Dalla radice:
    python3 -m unittest tests/test_ruscatranslator_revisione.py

Servono markdown-it-py, mdit-py-plugins e linkify-it-py (come per
rusca_markdown.py); senza, i test si saltano.
"""

import json
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(REPO, "apps", "ruscatranslator")
BANCO = os.path.join(REPO, "tests", "bench_ruscatranslator")
sys.path.insert(0, TOOL)
sys.path.insert(0, BANCO)

try:
    import raglin
    import revisore
    import traduzione
    import bench
except ImportError:                     # markdown-it e plugin mancanti
    traduzione = None

NOMI = {"it": "Italian", "en": "English"}


class Copione:
    """Motore finto: chat_stream e chat rispondono in ordine da due elenchi.
    Registra le richieste per controllarle."""

    def __init__(self, stream=(), chat=()):
        self.stream, self.risposte = list(stream), list(chat)
        self.richieste = []

    def chat_stream(self, body, stop_event):
        self.richieste.append(body)
        yield (self.stream.pop(0) if self.stream else ""), ""

    def chat(self, body):
        self.richieste.append(body)
        r = self.risposte.pop(0) if self.risposte else "{}"
        return r if isinstance(r, str) else json.dumps(r)


def _traduci(motore, testo, src="it", tgt="en", revisione="auto", uso="generale"):
    parti = []

    def tronca(pos):
        t = "".join(parti)[:pos]
        parti.clear()
        parti.append(t)
    tr = traduzione.Traduttore(motore, NOMI, emit=parti.append, truncate=tronca)
    rap = tr.traduci(testo, src, tgt, uso, threading.Event(), rag=True, revisione=revisione)
    return "".join(parti), rap


@unittest.skipIf(traduzione is None, "markdown-it-py e plugin non disponibili")
class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._dati, self._rag = raglin.DIR_DATI, raglin.DIR_RAG
        raglin.DIR_DATI = os.path.join(self.tmp, "dati")
        raglin.DIR_RAG = os.path.join(self.tmp, "rag")
        raglin.ricarica_kb()

    def tearDown(self):
        raglin.DIR_DATI, raglin.DIR_RAG = self._dati, self._rag
        raglin.ricarica_kb()
        shutil.rmtree(self.tmp, ignore_errors=True)


class Verifica(Base):
    def test_numeri_in_formati_diversi(self):
        self.assertEqual(revisore.cifre("1.250,50 € e 22%"), revisore.cifre("€1,250.50 and 22%"))
        p = revisore.verifica("Costa 1.250,50 euro.", "It costs 1,205.50 euros.", "it", "en")
        self.assertIn("numeri", [x["tipo"] for x in p])

    def test_ore_in_formato_12(self):
        p = revisore.verifica("Alle ore 15.", "At 3 p.m.", "it", "en")
        self.assertNotIn("numeri", [x["tipo"] for x in p])

    def test_codice_link_e_titoli(self):
        src = "## Titolo\n\nEsegui `ls -l` e leggi [qui](https://a.example/x).\n\n```sh\nls\n```"
        out = "Title\n\nRun `ls -la` and read [here](https://a.example/y).\n\n```sh\nls -a\n```"
        tipi = {x["tipo"] for x in revisore.verifica(src, out, "it", "en")}
        self.assertTrue({"markdown", "codice", "link"} <= tipi)
        buono = "## Title\n\nRun `ls -l` and read [here](https://a.example/x).\n\n```sh\nls\n```"
        self.assertEqual(revisore.verifica(src, buono, "it", "en"), [])

    def test_omissione(self):
        src = ("Prima frase lunga quanto basta. Seconda frase lunga quanto basta. "
               "Terza frase lunga quanto basta. Quarta frase lunga quanto basta. "
               "Quinta frase lunga quanto basta.")
        p = revisore.verifica(src, "First sentence, long enough.", "it", "en")
        self.assertIn("lunghezza", [x["tipo"] for x in p])

    def test_falso_amico_vietato(self):
        testo = "Eventualmente possiamo spostare la riunione."
        hints = raglin.suggerimenti(testo, "it", "en")
        p = revisore.verifica(testo, "Eventually we can move the meeting.", "it", "en", hints=hints)
        self.assertIn("falso_amico", [x["tipo"] for x in p])
        p = revisore.verifica(testo, "If necessary, we can move the meeting.", "it", "en",
                              hints=hints)
        self.assertNotIn("falso_amico", [x["tipo"] for x in p])

    def test_falso_amico_inglese(self):
        testo = "Actually, the report was finished."
        hints = raglin.suggerimenti(testo, "en", "it")
        p = revisore.verifica(testo, "Attualmente il rapporto è stato finito.", "en", "it",
                              hints=hints)
        self.assertIn("falso_amico", [x["tipo"] for x in p])

    def test_accordo_oggetto_femminile(self):
        src = "Era tardi. Se avesse aspettato ancora, non l'avrebbe chiamata più."
        p = revisore.verifica(src, "It was late. If she waited, she would never call him.",
                              "it", "en")
        self.assertIn("accordo", [x["tipo"] for x in p])
        p = revisore.verifica(src, "It was late. If she waited, she would never call her.",
                              "it", "en")
        self.assertNotIn("accordo", [x["tipo"] for x in p])
        self.assertEqual(revisore.accordo_oggetto("Luca l'ha visto.", "Luca saw him."), [])

    def test_correzione_sicura_dell_accordo(self):
        e = revisore.errori_accordo("Luca l'ha vista ieri.", "Luca saw him yesterday.")
        self.assertEqual(e[0]["fix"], "Luca saw her yesterday.")
        self.assertEqual(revisore.errori_accordo(
            "Luca l'ha vista ieri.", "He told him he saw him."), [])     # due «him»: no

    def test_glossario(self):
        p = revisore.verifica("La Soprintendenza ha deciso.", "The office decided.", "it", "en",
                              glossario={"Soprintendenza": "Superintendency"})
        self.assertIn("glossario", [x["tipo"] for x in p])

    def test_chrf(self):
        self.assertAlmostEqual(revisore.chrf("the same text", "the same text"), 100.0)
        self.assertLess(revisore.chrf("xyz qqq", "the same text"), 10)
        self.assertGreater(revisore.chrf("the same text", "the same text", parole=2), 99.9)


class Correzione(Base):
    def test_sostituzione_puntuale(self):
        out, resto = revisore.applica_puntuali(
            "Eventually we can move it, and with it the rest.",
            [{"span": "Eventually", "fix": "If necessary,", "severity": "major", "category": "x"},
             {"span": "it", "fix": "the meeting", "severity": "minor", "category": "x"}])
        self.assertTrue(out.startswith("If necessary, we"))
        self.assertEqual(len(resto), 1)               # "it" compare più volte: resta

    def test_guardia_contro_riscrittura(self):
        src = "Il progetto comporta costi elevati per il comune."
        bozza = "The project involves high costs for the municipality."
        self.assertTrue(revisore.accetta(src, bozza, "The project entails high costs for the "
                                         "municipality.", "it", "en"))
        self.assertFalse(revisore.accetta(src, bozza, "Completely different words here now.",
                                          "it", "en"))
        self.assertFalse(revisore.accetta(src, bozza, "", "it", "en"))

    def test_da_correggere(self):
        self.assertFalse(revisore.da_correggere([{"severity": "minor"}]))
        self.assertTrue(revisore.da_correggere([{"severity": "major"}]))
        self.assertTrue(revisore.da_correggere([{"severity": "minor"}] * 2))

    def test_leggi_errori_robusto(self):
        self.assertEqual(revisore.leggi_errori("niente json"), [])
        e = revisore.leggi_errori('Ecco: {"errors": [{"span": "a", "fix": "b", "severity": "boh"}]}')
        self.assertEqual(e[0]["severity"], "minor")


class Esempi(Base):
    def test_prima_il_fenomeno(self):
        voci = [{"it": "Lavoro qui da tre anni.", "en": "I have been working here for three years.",
                 "tag": ["da_temporale"], "uso": ["generale"]},
                {"it": "Il gatto dorme sul divano.", "en": "The cat sleeps on the sofa.",
                 "tag": [], "uso": ["generale"]}]
        es = revisore.Esempi("it", "en", voci)
        scelti = es.scegli("Il divano è nuovo.", tag=["da_temporale"], k=1)
        self.assertEqual(scelti[0][0], "Lavoro qui da tre anni.")
        self.assertEqual(es.scegli("Il gatto dorme sul divano nuovo.", k=1)[0][1],
                         "The cat sleeps on the sofa.")

    def test_limite_di_caratteri(self):
        voci = [{"it": "a" * 900, "en": "b" * 900, "tag": ["x"]}]
        self.assertEqual(revisore.Esempi("it", "en", voci).scegli("aaa", tag=["x"]), [])

    def test_corpus_del_pacchetto(self):
        voci = revisore.carica_esempi()
        self.assertGreaterEqual(len(voci), 60)
        with open(os.path.join(TOOL, "rag", "grammatica_it_en.json"), encoding="utf-8") as f:
            tag_regole = {e["tag"] for e in json.load(f)}
        tag_esempi = {t for v in voci for t in v.get("tag", ())}
        self.assertEqual(sorted(tag_regole - tag_esempi), [], "regole senza esempi")


class Regole(Base):
    CASI = [
        ("it", "Lavoro in questa azienda da quattro anni.", "da_temporale"),
        ("it", "In Italia si mangia tardi.", "si_impersonale"),
        ("it", "Se lo avessi saputo, sarei venuto.", "periodo_ipotetico"),
        ("it", "Credo che sia troppo tardi.", "congiuntivo_opinione"),
        ("it", "Nel Cinquecento la villa fu ampliata.", "secoli_decenni"),
        ("it", "Ho fatto riparare la bicicletta.", "fare_causativo"),
        ("it", "Il prezzo è di 1.250,50 euro.", "numeri_it"),
        ("it", "Signora Rossi, Lei ha ragione.", "cortesia_lei"),
        ("it", "Non l'avrebbe chiamata più.", "accordo_oggetto"),
        ("it", "Compose il numero prima di cambiare idea.", "prima_di_poter"),
        ("en", "I've been living here since 2019.", "pres_perfect_da"),
        ("en", "The surgeon said she would call back.", "genere_dal_pronome"),
        ("en", "It is believed that the map is a copy.", "passivo_impersonale"),
        ("en", "Dear Dr Rossi, could you please reply?", "registro_formale_en"),
    ]
    NEGATIVI = [
        ("it", "Il treno parte da Milano.", "da_temporale"),
        ("it", "Se vuoi, vengo anch'io.", "periodo_ipotetico"),
        ("it", "Il seicento è un numero.", "periodo_ipotetico"),
        ("it", "Lavati le mani prima di mangiare.", "prima_di_poter"),
    ]

    def _tag(self, lingua, frase):
        tgt = "en" if lingua == "it" else "it"
        return {t for e, _m in raglin.suggerimenti(frase, lingua, tgt, max_hint=50)
                for t in traduzione.raglin_tags(e)}

    def test_le_regole_riconoscono_i_fenomeni(self):
        for lingua, frase, tag in self.CASI:
            with self.subTest(frase=frase):
                self.assertIn(tag, self._tag(lingua, frase))

    def test_niente_falsi_allarmi(self):
        for lingua, frase, tag in self.NEGATIVI:
            with self.subTest(frase=frase):
                self.assertNotIn(tag, self._tag(lingua, frase))

    def test_regola_nel_prompt(self):
        h = raglin.suggerimenti("Vivo qui da sei anni.", "it", "en")
        self.assertIn("GRAMMAR", raglin.blocco_hint(h, "en"))

    def test_correzioni_finali_dei_file_non_si_perdono(self):
        os.makedirs(raglin.DIR_RAG, exist_ok=True)
        with open(os.path.join(raglin.DIR_RAG, "mie.json"), "w", encoding="utf-8") as f:
            json.dump([{"tipo": "postfix", "rx_en": r"\bfoo\b", "fix_en": "bar"},
                       {"tipo": "postfix", "rx_en": r"\bbaz\b", "fix_en": "qux"}], f)
        raglin.ricarica_kb()
        out, _n = raglin.post_process("foo and baz", "en")
        self.assertEqual(out, "bar and qux")

    def test_giorno_del_mese_non_suggerito(self):
        # La voce di prima suggeriva «the 3rd of this month» per qualunque giorno.
        h = raglin.blocco_hint(raglin.suggerimenti("Riunione il 12 c.m. alle ore 15.", "it", "en"),
                               "en")
        self.assertNotIn("3rd", h)
        self.assertNotIn("fol.", h)                       # «c.m.» non è una carta
        self.assertNotIn("3rd", raglin.REGOLE_QUALITA)

    def test_titolo_mai_mr(self):
        src = "Il Dott. Ferri e l'Ing. Galli firmeranno il verbale."
        h = raglin.suggerimenti(src, "it", "en")
        buona = "Dr Ferri and Eng. Galli will sign the minutes."
        self.assertFalse(revisore.accetta(src, buona, "Dr Ferri and Mr. Galli will sign the "
                                          "minutes.", "it", "en", hints=h))

    def test_vietati_ereditati_dal_seme(self):
        e = [x for x in raglin.carica_kb() if x.get("it") == "eventualmente"]
        self.assertTrue(e and e[0].get("vietato_en"))


class Catena(Base):
    def test_revisione_corregge_un_falso_amico(self):
        m = Copione(stream=["Eventually we can move the meeting to Thursday."],
                    chat=[{"errors": [{"category": "accuracy/mistranslation",
                                       "severity": "major", "span": "Eventually",
                                       "fix": "If necessary,"}]}])
        out, rap = _traduci(m, "Eventualmente possiamo spostare la riunione a giovedì.")
        self.assertEqual(out, "If necessary, we can move the meeting to Thursday.")
        self.assertEqual(rap["revisioni"], 1)
        self.assertIsNone(rap["scheda"])                        # testo breve: niente scheda
        stima = [r for r in m.richieste if r.get("response_format", {}).get(
            "json_schema", {}).get("name") == "mqm"][0]
        self.assertIn("eventually", stima["messages"][1]["content"].lower())

    def test_accordo_corretto_anche_se_il_modello_non_lo_vede(self):
        m = Copione(stream=["It was late. She would never call him."],
                    chat=[{"errors": []}])
        out, rap = _traduci(m, "Era tardi. Non l'avrebbe chiamata più.", uso="letteratura")
        self.assertEqual(out, "It was late. She would never call her.")
        self.assertEqual(rap["revisioni"], 1)

    def test_scheda_solo_per_i_documenti(self):
        lungo = ("La Soprintendenza ha approvato il progetto di restauro. " * 40).strip()
        m = Copione(stream=["The Superintendency approved the restoration project. " * 40],
                    chat=[{"topic": "restoration", "register": "formal", "address": "-",
                           "terms": [{"source": "Soprintendenza", "target": "Superintendency"},
                                     {"source": "inventato", "target": "made up"}]},
                          {"errors": []}])
        _out, rap = _traduci(m, lungo, revisione="sempre", uso="saggistica")
        self.assertEqual(rap["scheda"]["terms"], {"Soprintendenza": "Superintendency"})
        nomi = [r.get("response_format", {}).get("json_schema", {}).get("name")
                for r in m.richieste]
        self.assertEqual(nomi.count("brief"), 1)

    def test_esempi_come_turni(self):
        m = Copione(stream=["I have been living in Turin for ten years."])
        _traduci(m, "Abito a Torino da dieci anni.", revisione="auto")
        msgs = next(r for r in m.richieste if "stream" not in r and "messages" in r
                    and r["messages"][0]["role"] == "system" and len(r["messages"]) > 2)["messages"]
        self.assertEqual([x["role"] for x in msgs[1:3]], ["user", "assistant"])
        self.assertEqual(msgs[-1]["content"], "Abito a Torino da dieci anni.")

    def test_auto_salta_la_stima_se_tutto_va(self):
        m = Copione(stream=["The cat sleeps."])
        _out, rap = _traduci(m, "Il gatto dorme.")
        nomi = [r.get("response_format", {}).get("json_schema", {}).get("name")
                for r in m.richieste]
        self.assertNotIn("mqm", nomi)
        self.assertEqual(rap["revisioni"], 0)

    def test_riscrittura_da_capo_scartata(self):
        m = Copione(stream=["We can eventually move the meeting to Thursday."],
                    chat=[{"errors": [{"category": "accuracy/omission", "severity": "major",
                                       "span": "non presente", "fix": "x"}]},
                          "Something entirely unrelated was written by the model."])
        out, rap = _traduci(m, "Eventualmente possiamo spostare la riunione a giovedì.")
        self.assertEqual(out, "We can eventually move the meeting to Thursday.")
        self.assertEqual(rap["scartate"], 1)

    def test_senza_revisione_come_prima(self):
        m = Copione(stream=["Hello."])
        out, rap = _traduci(m, "Ciao.", revisione="spenta")
        self.assertEqual(out, "Hello.")
        self.assertEqual(len(m.richieste), 1)       # solo la traduzione
        self.assertEqual(rap["revisione"], "spenta")

    def test_coppie_senza_rag_non_si_rivedono(self):
        m2 = Copione(stream=["Bonjour."])
        tr = traduzione.Traduttore(m2, {"it": "Italian", "fr": "French"})
        rap2 = tr.traduci("Ciao.", "it", "fr", "generale", threading.Event(), revisione="sempre")
        self.assertEqual(rap2["revisione"], "spenta")


@unittest.skipIf(traduzione is None, "markdown-it-py e plugin non disponibili")
class Banco(unittest.TestCase):
    def test_casi_e_riferimenti_coerenti(self):
        self.assertEqual(bench.controlla(), 0)

    def test_catena_con_i_riferimenti(self):
        tmp = tempfile.mkdtemp()
        try:
            out = bench.esegui(bench.argparse.Namespace(
                solo=None, filtro=r"^(ie-ff|ei-ff|doc-it-avviso)", dir=None,
                pipeline="revisione", etichetta="", uscita=tmp, usa_memoria=False,
                senza_voci_personali=True, finto="riferimento", modello=None, gpu=False,
                thread=1, contesto=8192))
            with open(os.path.join(out, "risultati.json"), encoding="utf-8") as f:
                ris = json.load(f)["risultati"]
            self.assertTrue(ris and all(r["pieno"] for r in ris))
            self.assertTrue(os.path.isfile(os.path.join(out, "rapporto.md")))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_l_eco_non_passa(self):
        casi, _docs = bench.carica_casi()
        for c in casi:
            with self.subTest(caso=c["id"]):
                self.assertFalse(bench.valuta(c, c["src"])["pieno"])

    def test_nessun_modulo_di_rete_nei_nuovi_file(self):
        for nome in ("revisore.py", "traduzione.py"):
            with open(os.path.join(TOOL, nome), encoding="utf-8") as f:
                testo = f.read()
            with self.subTest(file=nome):
                self.assertIsNone(re.search(r"^\s*(import|from)\s+(urllib|http|socket|requests)",
                                            testo, re.M))


if __name__ == "__main__":
    unittest.main()
