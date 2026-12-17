#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# Banco di prova delle traduzioni di RuscaTranslator (italiano <-> inglese)
# RuscaLinux OS Apps 2.00.0 — Copyright (C) 2026 Nunzio Curcuruto — GPL-3.0-or-later
#
# Misura la catena vera (apps/ruscatranslator/traduzione.py) con il modello
# vero, su casi difficili e su documenti completi. Ogni caso ha un
# riferimento scritto a mano e controlli espliciti: espressioni che la
# traduzione DEVE contenere e che NON DEVE contenere. Si misurano anche chrF
# e chrF++ rispetto al riferimento, la struttura Markdown, i numeri e i tempi.
#
# Dalla radice del repository:
#   python3 tests/bench_ruscatranslator/bench.py controlla
#   python3 tests/bench_ruscatranslator/bench.py esegui --pipeline base
#   python3 tests/bench_ruscatranslator/bench.py esegui --pipeline revisione
#   python3 tests/bench_ruscatranslator/bench.py confronta CARTELLA_A CARTELLA_B
#   python3 tests/bench_ruscatranslator/bench.py valuta CARTELLA
#
# Le uscite vanno in ~/.local/share/ruscatranslator/banco/<data>-<pipeline>/.
# La memoria di traduzione e le schede dell'utente NON si usano (un
# riferimento salvato in memoria falserebbe la misura): il banco lavora in
# una cartella dati temporanea, salvo --usa-memoria.

import argparse
import datetime
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time

QUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(QUI))
APP = os.path.join(REPO, "apps", "ruscatranslator")
sys.path.insert(0, APP)

import raglin  # noqa: E402
import revisore  # noqa: E402
import traduzione  # noqa: E402
import rusca_markdown as md  # noqa: E402

NOMI = {"it": "Italian", "en": "English"}
PIPELINE = {
    "nuda": dict(rag=False, revisione="spenta"),       # il modello da solo
    "base": dict(rag=True, revisione="spenta"),        # RuscaTranslator 2.00.0
    "revisione": dict(rag=True, revisione="auto"),     # + scheda, esempi, revisione se serve
    "completa": dict(rag=True, revisione="sempre"),    # + revisione di ogni blocco
}
CARTELLA_BANCO = os.path.join(os.environ.get("XDG_DATA_HOME") or
                              os.path.join(os.path.expanduser("~"), ".local", "share"),
                              "ruscatranslator", "banco")


# ═══════════════════════════════════════════════════════════════ dati
def carica_casi():
    with open(os.path.join(QUI, "casi.json"), encoding="utf-8") as f:
        casi = json.load(f)
    with open(os.path.join(QUI, "documenti.json"), encoding="utf-8") as f:
        docs = json.load(f)
    for d in docs:
        with open(os.path.join(QUI, "documenti", d["file"]), encoding="utf-8") as f:
            d["src"] = f.read().strip("\n")
        with open(os.path.join(QUI, "documenti", d["ref"]), encoding="utf-8") as f:
            d["ref"] = f.read().strip("\n")
        d["categoria"] = "documento"
    return casi, docs


def _rx(p):
    return re.compile(p, re.I | re.M)


def valuta(caso, uscita):
    src, tgt = caso["dir"].split("-")
    deve = [(p, bool(_rx(p).search(uscita))) for p in caso["deve"]]
    non = [(p, bool(_rx(p).search(uscita))) for p in caso["non_deve"]]
    n = len(deve) + len(non)
    ok = sum(1 for _p, x in deve if x) + sum(1 for _p, x in non if not x)
    problemi = revisore.verifica(caso["src"], uscita, src, tgt)
    return {
        "id": caso["id"], "dir": caso["dir"], "categoria": caso["categoria"],
        "controlli": n, "superati": ok, "pieno": ok == n,
        "mancano": [p for p, x in deve if not x], "vietati": [p for p, x in non if x],
        "chrf": round(revisore.chrf(uscita, caso["ref"]), 2),
        "chrfpp": round(revisore.chrf(uscita, caso["ref"], parole=2), 2),
        "struttura": [x["testo"] for x in problemi
                      if x["tipo"] in ("markdown", "codice", "link", "righe", "numeri", "vuoto")],
    }


# ═══════════════════════════════════════════════════════════════ motori
class MotoreFinto:
    """Senza modello, per provare il banco stesso. 'riferimento' risponde con
    la traduzione di riferimento (blocco per blocco nei documenti); 'eco'
    restituisce la sorgente (deve fallire quasi tutto)."""

    def __init__(self, modo, casi):
        self.modo = modo
        self.mappa = {}
        for c in casi:
            self.mappa[c["src"].strip()] = c["ref"].strip()
            a, b = _blocchi(c["src"]), _blocchi(c["ref"])
            if len(a) == len(b):
                self.mappa.update(zip(a, b))

    def _traduci(self, testo):
        if self.modo == "eco":
            return testo
        t = testo.strip()
        if t in self.mappa:
            return self.mappa[t]
        return "\n\n".join(self.mappa.get(b, b) for b in _blocchi(t))

    def chat_stream(self, body, stop_event):
        yield self._traduci(body["messages"][-1]["content"]), ""

    def chat(self, body):
        if body.get("response_format"):
            nome = body["response_format"]["json_schema"]["name"]
            return json.dumps({"errors": []} if nome == "mqm" else
                              {"topic": "", "register": "", "address": "", "terms": []})
        return "{}"


def _blocchi(testo):
    righe = testo.split("\n")
    return ["\n".join(righe[a:b]).strip("\n") for a, b in md.block_ranges(testo)]


class MotoreVero:
    def __init__(self, modello, gpu, thread, contesto):
        import rusca_engine as engine
        self.engine = engine.Engine("org.ruscalinux.RuscaTranslator.Banco")
        args = ["-t", thread, "-c", contesto, "-b", 4096, "-ub", 2048, "--parallel", 1,
                "--flash-attn", "on", "-ctk", "q8_0", "-ctv", "q8_0", "--reasoning", "off"]
        self.engine.start(modello, args, gpu=gpu)
        if not self.engine.wait_ready():
            raise SystemExit("Il motore non è partito: controlla il modello e ruscallama-engine.")

    def chat_stream(self, body, stop_event):
        return self.engine.chat_stream(body, stop_event)

    def chat(self, body):
        return self.engine.chat(body)

    def chiudi(self):
        self.engine.stop()


def scegli_modello():
    import rusca_engine as engine
    modelli = engine.find_models()
    for parte in ("gemma-4", "gemma4", "26b-a4b", "a4b"):
        for m in modelli:
            if parte in os.path.basename(m).lower():
                return m
    return modelli[0] if modelli else None


# ═══════════════════════════════════════════════════════════════ esecuzione
def esegui(a):
    casi, docs = carica_casi()
    tutti = (casi if a.solo != "documenti" else []) + (docs if a.solo != "casi" else [])
    if a.filtro:
        tutti = [c for c in tutti if re.search(a.filtro, c["id"])]
    if a.dir:
        tutti = [c for c in tutti if c["dir"] == a.dir]
    if not tutti:
        raise SystemExit("Nessun caso corrisponde ai filtri.")
    opz = PIPELINE[a.pipeline]
    nome = datetime.datetime.now().strftime("%Y%m%d-%H%M") + "-" + a.pipeline + \
        (f"-{a.etichetta}" if a.etichetta else "")
    out_dir = a.uscita or os.path.join(CARTELLA_BANCO, nome)
    os.makedirs(os.path.join(out_dir, "uscite"), exist_ok=True)

    tmp = None
    dati_prima, rag_prima = raglin.DIR_DATI, raglin.DIR_RAG
    if not a.usa_memoria:
        tmp = tempfile.mkdtemp(prefix="ruscatranslator-banco-")
        raglin.DIR_DATI = tmp
    if a.senza_voci_personali:
        raglin.DIR_RAG = os.path.join(tmp or tempfile.mkdtemp(), "rag-vuoto")
    raglin.ricarica_kb()

    if a.finto:
        motore = MotoreFinto(a.finto, casi + docs)
        modello = f"(motore finto: {a.finto})"
    else:
        modello = a.modello or scegli_modello()
        if not modello:
            raise SystemExit("Nessun modello: importane uno con RuscaModels o usa --modello.")
        print(f"Avvio del motore con {os.path.basename(modello)}…", flush=True)
        motore = MotoreVero(modello, a.gpu, a.thread, a.contesto)

    risultati = []
    try:
        for k, c in enumerate(tutti, 1):
            src, tgt = c["dir"].split("-")
            parti = []
            tr = traduzione.Traduttore(
                motore, NOMI, emit=parti.append,
                truncate=lambda pos, p=parti: _tronca(p, pos))
            termini = (lambda t, s=src, g=tgt: raglin.parse_glossario(motore.chat(
                traduzione.richiesta_termini(t, NOMI[s], NOMI[g])))) if opz["rag"] else None
            t0 = time.monotonic()
            rap = tr.traduci(c["src"], src, tgt, c["uso"], threading.Event(),
                             rag=opz["rag"], revisione=opz["revisione"], traduci_termini=termini)
            sec = time.monotonic() - t0
            uscita = "".join(parti).strip("\n")
            with open(os.path.join(out_dir, "uscite", c["id"] + ".md"), "w", encoding="utf-8") as f:
                f.write(uscita + "\n")
            v = valuta(c, uscita)
            v.update(secondi=round(sec, 1), revisioni=rap["revisioni"], errori=rap["errori"],
                     scartate=rap["scartate"], tempi={k2: round(x, 1) for k2, x in rap["tempi"].items()})
            risultati.append(v)
            segno = "✓" if v["pieno"] else "✗"
            print(f"[{k}/{len(tutti)}] {segno} {c['id']:<32} {v['superati']}/{v['controlli']}  "
                  f"chrF {v['chrf']:5.1f}  {sec:6.1f} s", flush=True)
    finally:
        if not a.finto:
            motore.chiudi()
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
        raglin.DIR_DATI, raglin.DIR_RAG = dati_prima, rag_prima
        raglin.ricarica_kb()

    meta = {"pipeline": a.pipeline, "opzioni": opz, "modello": modello, "data": nome[:13],
            "etichetta": a.etichetta or "", "voci_personali": not a.senza_voci_personali,
            "memoria": bool(a.usa_memoria)}
    with open(os.path.join(out_dir, "risultati.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "risultati": risultati}, f, ensure_ascii=False, indent=1)
    scrivi_rapporto(out_dir)
    print(f"\nRapporto: {os.path.join(out_dir, 'rapporto.md')}")
    return out_dir


def _tronca(parti, pos):
    t = "".join(parti)[:pos]
    parti.clear()
    parti.append(t)


# ═══════════════════════════════════════════════════════════════ rapporti
def _media(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def riassunto(ris):
    tot = sum(r["controlli"] for r in ris)
    ok = sum(r["superati"] for r in ris)
    return {"casi": len(ris), "pieni": sum(r["pieno"] for r in ris),
            "controlli": f"{ok}/{tot}", "controlli_pct": round(100 * ok / max(tot, 1), 1),
            "chrf": round(_media(r["chrf"] for r in ris), 1),
            "chrfpp": round(_media(r["chrfpp"] for r in ris), 1),
            "struttura": sum(1 for r in ris if r["struttura"]),
            "secondi": round(sum(r.get("secondi", 0) for r in ris), 1)}


def scrivi_rapporto(out_dir):
    with open(os.path.join(out_dir, "risultati.json"), encoding="utf-8") as f:
        d = json.load(f)
    ris, meta = d["risultati"], d["meta"]
    casi, docs = carica_casi()
    per_id = {c["id"]: c for c in casi + docs}
    righe = [f"# Banco di prova di RuscaTranslator — {meta['pipeline']}", "",
             f"- Modello: `{os.path.basename(meta['modello'])}`",
             f"- Data: {meta['data']}  ·  voci personali: {'sì' if meta['voci_personali'] else 'no'}"
             f"  ·  memoria di traduzione: {'sì' if meta['memoria'] else 'no'}", ""]
    righe += ["| Insieme | Casi | Tutti i controlli | Controlli superati | chrF | chrF++ | "
              "Problemi di struttura | Tempo (s) |", "|---|---|---|---|---|---|---|---|"]
    gruppi = [("Tutto", ris), ("it → en", [x for x in ris if x["dir"] == "it-en"]),
              ("en → it", [x for x in ris if x["dir"] == "en-it"]),
              ("Documenti", [x for x in ris if x["categoria"] == "documento"])]
    for nome, g in gruppi:
        if not g:
            continue
        s = riassunto(g)
        righe.append(f"| {nome} | {s['casi']} | {s['pieni']} | {s['controlli']} "
                     f"({s['controlli_pct']} %) | {s['chrf']} | {s['chrfpp']} | {s['struttura']} | "
                     f"{s['secondi']} |")
    righe += ["", "## Per fenomeno", "", "| Fenomeno | Casi | Controlli superati | chrF |",
              "|---|---|---|---|"]
    for cat in sorted({x["categoria"] for x in ris}):
        g = [x for x in ris if x["categoria"] == cat]
        s = riassunto(g)
        righe.append(f"| {cat} | {s['casi']} | {s['controlli']} ({s['controlli_pct']} %) | {s['chrf']} |")
    falliti = [x for x in ris if not x["pieno"] or x["struttura"]]
    righe += ["", f"## Casi da guardare ({len(falliti)})", ""]
    for x in falliti:
        c = per_id.get(x["id"], {})
        try:
            with open(os.path.join(out_dir, "uscite", x["id"] + ".md"), encoding="utf-8") as f:
                uscita = f.read().strip()
        except OSError:
            uscita = ""
        righe += [f"### {x['id']} — {x['categoria']} ({x['superati']}/{x['controlli']}, "
                  f"chrF {x['chrf']})", ""]
        if c.get("nota"):
            righe += [f"*{c['nota']}*", ""]
        for p in x["mancano"]:
            righe.append(f"- manca: `{p}`")
        for p in x["vietati"]:
            righe.append(f"- vietato presente: `{p}`")
        for p in x["struttura"]:
            righe.append(f"- struttura: {p}")
        if x["categoria"] != "documento":
            righe += ["", "Originale:", "", _citato(c.get("src", "")), "",
                      "Uscita:", "", _citato(uscita), "", "Riferimento:", "",
                      _citato(c.get("ref", "")), ""]
        else:
            righe += ["", f"Uscita completa: `uscite/{x['id']}.md`", ""]
    with open(os.path.join(out_dir, "rapporto.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(righe) + "\n")


def _citato(t):
    return "\n".join("> " + r if r else ">" for r in t.split("\n"))


def confronta(a, b):
    def leggi(d):
        with open(os.path.join(d, "risultati.json"), encoding="utf-8") as f:
            x = json.load(f)
        return x["meta"], {r["id"]: r for r in x["risultati"]}
    ma, ra = leggi(a)
    mb, rb = leggi(b)
    comuni = [i for i in ra if i in rb]
    A, B = [ra[i] for i in comuni], [rb[i] for i in comuni]
    sa, sb = riassunto(A), riassunto(B)
    print(f"A = {ma['pipeline']} {ma.get('etichetta', '')} ({os.path.basename(a)})")
    print(f"B = {mb['pipeline']} {mb.get('etichetta', '')} ({os.path.basename(b)})")
    print(f"Casi in comune: {len(comuni)}\n")
    print(f"{'':24}{'A':>12}{'B':>12}{'B − A':>10}")
    for k, nome in (("pieni", "tutti i controlli"), ("controlli_pct", "controlli %"),
                    ("chrf", "chrF"), ("chrfpp", "chrF++"), ("struttura", "struttura (−)"),
                    ("secondi", "tempo (s)")):
        print(f"{nome:24}{sa[k]:>12}{sb[k]:>12}{round(sb[k] - sa[k], 1):>+10}")
    meglio = [i for i in comuni if rb[i]["superati"] > ra[i]["superati"]]
    peggio = [i for i in comuni if rb[i]["superati"] < ra[i]["superati"]]
    print(f"\nMigliorati ({len(meglio)}): " + ", ".join(meglio))
    print(f"Peggiorati ({len(peggio)}): " + ", ".join(peggio))
    for i in peggio:
        print(f"  {i}: manca {rb[i]['mancano']} vietati {rb[i]['vietati']}")
    print("\nCon pochi casi una differenza di uno o due casi può essere rumore: ripeti la "
          "prova o guarda le uscite prima di decidere.")


def controlla():
    """Senza modello: i riferimenti superano i propri controlli, le
    espressioni compilano, gli esempi non contengono frasi del banco."""
    casi, docs = carica_casi()
    errori = 0
    ids = set()
    for c in casi + docs:
        if c["id"] in ids:
            print(f"✗ id ripetuto: {c['id']}")
            errori += 1
        ids.add(c["id"])
        for p in c["deve"] + c["non_deve"]:
            try:
                _rx(p)
            except re.error as e:
                print(f"✗ {c['id']}: espressione non valida {p!r}: {e}")
                errori += 1
        v = valuta(c, c["ref"])
        if not v["pieno"] or v["struttura"]:
            print(f"✗ {c['id']}: il riferimento non supera i suoi controlli: "
                  f"manca {v['mancano']} vietati {v['vietati']} struttura {v['struttura']}")
            errori += 1
        e = valuta(c, c["src"])
        if e["pieno"]:
            print(f"! {c['id']}: anche la sorgente non tradotta supera tutti i controlli "
                  "(il caso non distingue)")
    esempi = revisore.carica_esempi()
    for c in casi + docs:
        q = set(re.findall(r"\w{4,}", c["src"].lower()))
        for v in esempi:
            lato = v.get(c["dir"][:2], "")
            w = set(re.findall(r"\w{4,}", lato.lower()))
            if q and w and len(q & w) / min(len(q), len(w)) > 0.6 and len(w) >= 5:
                print(f"✗ contaminazione: l'esempio {lato[:60]!r} somiglia al caso {c['id']}")
                errori += 1
    print(f"{len(casi)} casi, {len(docs)} documenti, {len(esempi)} esempi: "
          + ("tutto in ordine." if not errori else f"{errori} problemi."))
    return errori


def main(argv=None):
    p = argparse.ArgumentParser(description="Banco di prova delle traduzioni di RuscaTranslator")
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("esegui", help="traduce i casi e scrive il rapporto")
    e.add_argument("--pipeline", choices=sorted(PIPELINE), default="revisione")
    e.add_argument("--modello", help="file GGUF (predefinito: il primo Gemma 4 trovato)")
    e.add_argument("--gpu", action="store_true", help="usa la scheda grafica")
    e.add_argument("--thread", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    e.add_argument("--contesto", type=int, default=16384)
    e.add_argument("--solo", choices=("casi", "documenti"))
    e.add_argument("--dir", choices=("it-en", "en-it"))
    e.add_argument("--filtro", help="espressione sugli id dei casi")
    e.add_argument("--etichetta", help="nome breve della prova, nel nome della cartella")
    e.add_argument("--uscita", help="cartella dei risultati")
    e.add_argument("--usa-memoria", action="store_true",
                   help="usa memoria di traduzione e schede dell'utente (falsa la misura)")
    e.add_argument("--senza-voci-personali", action="store_true",
                   help="ignora ~/.config/ruscatranslator/rag/")
    e.add_argument("--finto", choices=("riferimento", "eco"), help=argparse.SUPPRESS)
    v = sub.add_parser("valuta", help="ricalcola il rapporto di una cartella")
    v.add_argument("cartella")
    c = sub.add_parser("confronta", help="confronta due esecuzioni")
    c.add_argument("a")
    c.add_argument("b")
    sub.add_parser("controlla", help="controlla casi, riferimenti ed esempi senza modello")
    a = p.parse_args(argv)
    if a.cmd == "esegui":
        esegui(a)
    elif a.cmd == "valuta":
        casi, docs = carica_casi()
        per_id = {x["id"]: x for x in casi + docs}
        with open(os.path.join(a.cartella, "risultati.json"), encoding="utf-8") as f:
            d = json.load(f)
        for r in d["risultati"]:
            try:
                with open(os.path.join(a.cartella, "uscite", r["id"] + ".md"), encoding="utf-8") as f:
                    r.update(valuta(per_id[r["id"]], f.read().strip("\n")))
            except (OSError, KeyError):
                pass
        with open(os.path.join(a.cartella, "risultati.json"), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        scrivi_rapporto(a.cartella)
        print(json.dumps(riassunto(d["risultati"]), ensure_ascii=False))
    elif a.cmd == "confronta":
        confronta(a.a, a.b)
    else:
        sys.exit(1 if controlla() else 0)


if __name__ == "__main__":
    main()
