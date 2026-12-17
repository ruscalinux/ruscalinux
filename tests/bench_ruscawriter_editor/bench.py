#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# Banco di prova dell'Editor di RuscaWriter (note sulla parte)
# RuscaLinux OS Apps 2.00.0 — Copyright (C) 2026 Nunzio Curcuruto — GPL-3.0-or-later
#
# Misura le note dell'Editor (apps/ruscawriter/src/ruscawriter/ai_editor.py)
# con il modello vero, su brevi passi di divulgazione scritti apposta. Ogni
# passo ha i suoi problemi annotati a mano: un'«ancora» (le parole del testo
# dove sta il problema) e una categoria. Quattro passi non hanno problemi:
# servono a vedere quanto l'Editor segnala a vuoto.
#
# Due catene:
#   base     la richiesta della versione 0007 (niente guida)
#   guidata  regole da editor, segnalazioni della Revisione, note d'esempio
#            (apps/ruscawriter/lang/editor/<lingua>.json, editor_guide.py)
#
# Dalla radice del repository:
#   python3 tests/bench_ruscawriter_editor/bench.py controlla
#   python3 tests/bench_ruscawriter_editor/bench.py esegui --pipeline base
#   python3 tests/bench_ruscawriter_editor/bench.py esegui --pipeline guidata
#   python3 tests/bench_ruscawriter_editor/bench.py confronta CARTELLA_A CARTELLA_B
#   python3 tests/bench_ruscawriter_editor/bench.py valuta CARTELLA
#
# Le uscite vanno in ~/.local/share/ruscawriter/banco/<data>-<pipeline>/.
#
# Su una macchina RuscaLinux senza repository: copia questa cartella (per
# esempio su una chiavetta) e lancia bench.py da lì; usa il RuscaWriter
# installato in /usr/share/ruscawriter.

import argparse
import datetime
import json
import os
import re
import sys
import time

QUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(QUI))


def _trova_app():
    """Dove sta RuscaWriter: --app CARTELLA, poi il repository, poi il
    pacchetto installato (/usr/share/ruscawriter). Così il banco gira anche
    su una macchina RuscaLinux senza il repository: basta copiare questa
    cartella."""
    scelte = []
    if "--app" in sys.argv:
        i = sys.argv.index("--app")
        if i + 1 < len(sys.argv):
            scelte.append(sys.argv[i + 1])
            del sys.argv[i:i + 2]
    scelte += [os.path.join(REPO, "apps", "ruscawriter"), "/usr/share/ruscawriter"]
    for c in scelte:
        if os.path.exists(os.path.join(c, "src", "ruscawriter", "editor_guide.py")):
            return os.path.abspath(c)
    raise SystemExit("RuscaWriter non trovato: installa il pacchetto (0008 o successivo) "
                     "o indica la cartella con --app.")


APP = _trova_app()
sys.path.insert(0, os.path.join(APP, "src"))

from ruscawriter import ai_editor as ae          # noqa: E402
from ruscawriter import editor_guide as eg       # noqa: E402

PIPELINE = ("base", "guidata")
# categorie vicine: una nota «term» su un problema «reader» non è fuori bersaglio
VICINE = {"clarity": {"reader", "term"}, "reader": {"clarity", "term"},
          "term": {"clarity", "reader"}, "logic": {"order", "evidence"},
          "order": {"logic"}, "evidence": {"logic"}}


def carica_passi():
    with open(os.path.join(QUI, "passi.json"), encoding="utf-8") as f:
        return json.load(f)


def span(testo, frase):
    i = testo.find(frase)
    return None if i < 0 else (i, i + len(frase))


# ═══════════════════════════════════════════════════════════════ valutazione
def valuta(passo, uscita):
    """uscita: {"note": [...], "scartate": n, "grezze": n, "secondi": s}."""
    testo = passo["text"]
    note = uscita.get("note", [])
    attesi = []
    for pr in passo["problems"]:
        # «zone»: per i problemi di tutta la frase (frase lunga, passivi) vale
        # una nota su qualunque punto della frase, non solo sull'ancora
        a, b = span(testo, pr.get("zone") or pr["anchor"])
        attesi.append((pr, a, b))
    presi, presi_cat, usate = set(), set(), set()
    for n, nota in enumerate(note):
        for pr, a, b in attesi:
            if nota["start"] < b and a < nota["end"]:
                presi.add(pr["id"])
                usate.add(n)
                if nota["kind"] == pr["cat"] or nota["kind"] in VICINE.get(pr["cat"], ()):
                    presi_cat.add(pr["id"])
    con_consiglio = sum(1 for x in note if x.get("advice"))
    return {
        "attesi": len(attesi),
        "presi": len(presi),
        "presi_categoria": len(presi_cat),
        "mancati": [pr["id"] for pr, _a, _b in attesi if pr["id"] not in presi],
        "note": len(note),
        "fuori_bersaglio": len(note) - len(usate),
        "con_consiglio": con_consiglio,
        "scartate": uscita.get("scartate", 0),
        "grezze": uscita.get("grezze", 0),
        "secondi": uscita.get("secondi", 0.0),
    }


def riassunto(risultati):
    tot = lambda k: sum(r.get(k, 0) for r in risultati)   # noqa: E731
    attesi = tot("attesi") or 1
    note = tot("note") or 1
    puliti = [r for r in risultati if r.get("attesi", 0) == 0]
    return {
        "passi": len(risultati),
        "richiamo": round(tot("presi") / attesi, 3),
        "richiamo_categoria": round(tot("presi_categoria") / attesi, 3),
        "precisione": round((tot("note") - tot("fuori_bersaglio")) / note, 3),
        "note": tot("note"),
        "fuori_bersaglio": tot("fuori_bersaglio"),
        "note_su_passi_puliti": sum(r.get("note", 0) for r in puliti),
        "con_consiglio": round(tot("con_consiglio") / note, 3),
        "scartate": tot("scartate"),
        "grezze": tot("grezze"),
        "secondi_medi": round(tot("secondi") / max(1, len(risultati)), 1),
    }


def scrivi_rapporto(cartella):
    with open(os.path.join(cartella, "risultati.json"), encoding="utf-8") as f:
        d = json.load(f)
    s = riassunto(d["risultati"])
    righe = [f"# Banco dell'Editor — {d.get('pipeline', '?')}", "",
             f"Modello: `{d.get('modello', '?')}`  ", f"Data: {d.get('data', '?')}", "",
             "| misura | valore |", "|---|---|"]
    righe += [f"| {k} | {v} |" for k, v in s.items()]
    righe += ["", "## Passi", "", "| passo | presi/attesi | note | fuori | mancati | s |",
              "|---|---|---|---|---|---|"]
    for r in d["risultati"]:
        righe.append(f"| {r['id']} | {r.get('presi', 0)}/{r.get('attesi', 0)} | {r.get('note', 0)} "
                     f"| {r.get('fuori_bersaglio', 0)} | {', '.join(r.get('mancati', []))} "
                     f"| {r.get('secondi', 0)} |")
    with open(os.path.join(cartella, "rapporto.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(righe) + "\n")


# ═══════════════════════════════════════════════════════════════ motori
class MotoreVero:
    def __init__(self, modello, gpu, thread):
        import rusca_engine as engine
        self.engine = engine.Engine("org.ruscalinux.RuscaWriter.Banco")
        self.engine.start(modello, ae.engine_args(thread), gpu=gpu)
        if not self.engine.wait_ready():
            raise SystemExit("Il motore non è partito: controlla il modello e ruscallama-engine.")

    def chat(self, body):
        return self.engine.chat(body)

    def chiudi(self):
        self.engine.stop()


class MotoreFinto:
    """Senza modello: «riferimento» risponde con le note giuste (ancore del
    passo), «vuoto» con nessuna nota. Serve a provare il banco."""
    def __init__(self, modo, passi):
        self.modo = modo
        self.passi = passi

    def chat(self, body):
        testo = body["messages"][-1]["content"].split("\n---\n", 1)[-1]
        note = []
        if self.modo == "riferimento":
            for p in self.passi:
                if p["text"] == testo:
                    note = [{"quote": " ".join(pr["anchor"].split()[:ae.MAX_QUOTE_WORDS]),
                             "kind": pr["cat"], "question": pr["note"],
                             "advice": "Rivedi questo punto."} for pr in p["problems"]]
        return json.dumps({"notes": note}, ensure_ascii=False)

    def chiudi(self):
        pass


def scegli_modello():
    import rusca_engine as engine
    modelli = engine.find_models()
    for parte in ("gemma-4", "gemma4", "26b-a4b", "a4b"):
        for m in modelli:
            if parte in os.path.basename(m).lower():
                return m
    return modelli[0] if modelli else None


# ═══════════════════════════════════════════════════════════════ esecuzione
def leggi(motore, passo, pipeline):
    guida = None
    if pipeline == "guidata":
        guida = eg.build(passo["lang"], eg.findings_for_text(passo["text"], passo["lang"],
                                                             passo["reader"]))
    body = ae.request("notes", passo["lang"], text=passo["text"], purpose=passo["purpose"],
                      reader=passo["reader"], guide=guida)
    t0 = time.monotonic()
    grezzo = motore.chat(body)
    secondi = round(time.monotonic() - t0, 1)
    d = ae._json_object(grezzo) or {}
    grezze = len(d.get("notes", [])) if isinstance(d.get("notes"), list) else 0
    note, scartate = ae.read_notes(grezzo, passo["text"])
    return {"note": note, "scartate": scartate, "grezze": grezze, "secondi": secondi,
            "grezzo": grezzo}


def esegui(a):
    sys.path.insert(0, os.path.join(APP, "src", "ruscawriter"))
    passi = carica_passi()
    if a.filtro:
        passi = [p for p in passi if re.search(a.filtro, p["id"])]
    if a.finto:
        motore, modello = MotoreFinto(a.finto, passi), "finto-" + a.finto
    else:
        modello = a.modello or scegli_modello()
        if not modello:
            raise SystemExit("Nessun modello trovato: installane uno con RuscaModels.")
        motore = MotoreVero(modello, a.gpu, a.thread)
    data = datetime.datetime.now().strftime("%Y%m%d-%H%M")
    nome = f"{data}-{a.pipeline}" + (f"-{a.etichetta}" if a.etichetta else "")
    cartella = a.uscita or os.path.join(os.path.expanduser("~/.local/share/ruscawriter/banco"), nome)
    os.makedirs(os.path.join(cartella, "uscite"), exist_ok=True)
    risultati = []
    try:
        for p in passi:
            u = leggi(motore, p, a.pipeline)
            with open(os.path.join(cartella, "uscite", p["id"] + ".json"), "w",
                      encoding="utf-8") as f:
                json.dump(u, f, ensure_ascii=False, indent=1)
            r = {"id": p["id"]}
            r.update(valuta(p, u))
            risultati.append(r)
            print(f"{p['id']:28} {r['presi']}/{r['attesi']} note {r['note']} "
                  f"fuori {r['fuori_bersaglio']} {r['secondi']}s", flush=True)
    finally:
        motore.chiudi()
    with open(os.path.join(cartella, "risultati.json"), "w", encoding="utf-8") as f:
        json.dump({"pipeline": a.pipeline, "modello": os.path.basename(modello), "data": data,
                   "risultati": risultati}, f, ensure_ascii=False, indent=1)
    scrivi_rapporto(cartella)
    print(json.dumps(riassunto(risultati), ensure_ascii=False))
    print(cartella)
    return cartella


def confronta(a, b):
    def leggi_ris(c):
        with open(os.path.join(c, "risultati.json"), encoding="utf-8") as f:
            return json.load(f)
    da, db = leggi_ris(a), leggi_ris(b)
    sa, sb = riassunto(da["risultati"]), riassunto(db["risultati"])
    print(f"{'misura':24} {da.get('pipeline', 'A'):>10} {db.get('pipeline', 'B'):>10}")
    for k in sa:
        print(f"{k:24} {sa[k]:>10} {sb[k]:>10}")
    pa = {r["id"]: r for r in da["risultati"]}
    print("\nPassi che cambiano (presi/attesi, fuori bersaglio):")
    for r in db["risultati"]:
        x = pa.get(r["id"])
        if x and (x["presi"], x["fuori_bersaglio"]) != (r["presi"], r["fuori_bersaglio"]):
            print(f"  {r['id']:28} {x['presi']}/{x['attesi']} f{x['fuori_bersaglio']}"
                  f"  ->  {r['presi']}/{r['attesi']} f{r['fuori_bersaglio']}")


# ═══════════════════════════════════════════════════════════════ controlli
def _parole(testo):
    return set(re.findall(r"\w{4,}", testo.lower()))


def controlla():
    """Senza modello: id unici, ancore presenti una volta sola, categorie
    valide, guida leggibile, nessun esempio della guida troppo simile a un
    passo del banco (il modello copierebbe e la misura sarebbe falsa).
    Restituisce l'elenco dei problemi."""
    errori = []
    passi = carica_passi()
    ids = [p["id"] for p in passi]
    if len(ids) != len(set(ids)):
        errori.append("id ripetuti")
    for p in passi:
        if p["lang"] not in ("it", "en") or p["reader"] not in ae.READER_DESC["it"]:
            errori.append(f"{p['id']}: lingua o lettore non validi")
        for pr in p["problems"]:
            if pr["cat"] not in ae.NOTE_KINDS:
                errori.append(f"{p['id']}/{pr['id']}: categoria {pr['cat']}")
            if p["text"].count(pr["anchor"]) != 1:
                errori.append(f"{p['id']}/{pr['id']}: ancora non trovata una sola volta")
            z = pr.get("zone")
            if z and (p["text"].count(z) != 1 or pr["anchor"] not in z):
                errori.append(f"{p['id']}/{pr['id']}: zona non valida")
    for lang in ("it", "en"):
        g = eg.load_guide(lang)
        if not g["rules"] or not g["examples"]:
            errori.append(f"guida {lang}: vuota")
        kinds = set(g.get("findings", {}))
        for k in eg.PART_KINDS:
            if k not in kinds:
                errori.append(f"guida {lang}: manca la descrizione di {k}")
        for r in g["rules"]:
            for k in r.get("when", []):
                if k not in eg.PART_KINDS:
                    errori.append(f"guida {lang}/{r['id']}: segnalazione {k} sconosciuta")
            if r.get("cat") not in ae.NOTE_KINDS:
                errori.append(f"guida {lang}/{r['id']}: categoria {r.get('cat')}")
        for ex in g["examples"]:
            for n in ex["notes"]:
                if ae.find_quote(ex["passage"], n["quote"]) is None:
                    errori.append(f"guida {lang}/{ex['id']}: citazione non nel passo")
                if n["kind"] not in ae.NOTE_KINDS:
                    errori.append(f"guida {lang}/{ex['id']}: categoria {n['kind']}")
                if ae.rewrite_like(n["advice"], ex["passage"]):
                    errori.append(f"guida {lang}/{ex['id']}: il consiglio riscrive")
            pe = _parole(ex["passage"])
            for p in passi:
                pp = _parole(p["text"])
                if pe and len(pe & pp) / len(pe) > 0.4:
                    errori.append(f"guida {lang}/{ex['id']} troppo simile a {p['id']}")
    # la Revisione trova i problemi deterministici annotati
    attese = {"it-citazione": "quote_no_source", "it-plastica-elenco": "repeated_connective",
              "it-conclusione-presto": "early_conclusion", "it-roma-salto": "no_link",
              "it-vaccino-assoluto": "absolute", "it-frase-lunga": "sentence_long",
              "en-quote": "quote_no_source", "en-long": "sentence_long"}
    per_id = {p["id"]: p for p in passi}
    for pid, kind in attese.items():
        p = per_id[pid]
        trovate = [k for k, _e in eg.findings_for_text(p["text"], p["lang"], p["reader"])]
        if kind not in trovate:
            errori.append(f"{pid}: la Revisione non trova {kind}")
    for e in errori:
        print("ERRORE", e)
    if not errori:
        n = sum(len(p["problems"]) for p in passi)
        print(f"RuscaWriter: {APP}")
        print(f"ok: {len(passi)} passi, {n} problemi annotati, guida it/en leggibile")
    return errori


def main(argv=None):
    p = argparse.ArgumentParser(description="Banco di prova dell'Editor di RuscaWriter")
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("esegui", help="legge i passi e scrive il rapporto")
    e.add_argument("--pipeline", choices=PIPELINE, default="guidata")
    e.add_argument("--modello", help="file GGUF (predefinito: il primo Gemma 4 trovato)")
    e.add_argument("--gpu", action="store_true", help="usa la scheda grafica")
    e.add_argument("--thread", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    e.add_argument("--filtro", help="espressione sugli id dei passi")
    e.add_argument("--etichetta", help="nome breve della prova, nel nome della cartella")
    e.add_argument("--uscita", help="cartella dei risultati")
    e.add_argument("--finto", choices=("riferimento", "vuoto"), help=argparse.SUPPRESS)
    v = sub.add_parser("valuta", help="ricalcola il rapporto di una cartella")
    v.add_argument("cartella")
    c = sub.add_parser("confronta", help="confronta due esecuzioni")
    c.add_argument("a")
    c.add_argument("b")
    sub.add_parser("controlla", help="controlla passi e guida senza modello")
    a = p.parse_args(argv)
    if a.cmd == "esegui":
        esegui(a)
    elif a.cmd == "valuta":
        per_id = {x["id"]: x for x in carica_passi()}
        with open(os.path.join(a.cartella, "risultati.json"), encoding="utf-8") as f:
            d = json.load(f)
        for r in d["risultati"]:
            try:
                with open(os.path.join(a.cartella, "uscite", r["id"] + ".json"),
                          encoding="utf-8") as f:
                    u = json.load(f)
                u["note"], u["scartate"] = ae.read_notes(u.get("grezzo", ""), per_id[r["id"]]["text"])
                r.update(valuta(per_id[r["id"]], u))
            except (OSError, KeyError, ValueError):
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
