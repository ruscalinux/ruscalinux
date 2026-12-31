#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Banco di prova della coerenza del saggio (essay_coherence.py), con un
modello vero, sui saggi di saggi.json: tredici con un contrasto messo apposta fra
parti lontane, dieci senza. Ogni gruppo (da «primo» a «quarto») è stato
scritto dopo le correzioni nate dalla prova precedente: l'ultimo è quello che
dice se valgono in generale.

    python3 coerenza.py controlla
    python3 coerenza.py esegui [--giri 2] [--gruppo terzo quarto] [--gpu] [--modello FILE]
    python3 coerenza.py valuta RAPPORTO.json

«valuta» ricalcola le misure dalle risposte salvate, senza modello: serve dopo
aver cambiato i controlli di read_map o read_findings (non le istruzioni).
"""
import argparse
import datetime
import json
import os
import sys
import threading
import time

import bench                       # il motore e la ricerca dell'app sono gli stessi
from ruscawriter import ai_editor as ae, essay_coherence as c, model as m

GRUPPI = ("primo", "secondo", "terzo", "quarto")
QUI = os.path.dirname(os.path.abspath(__file__))


def carica():
    with open(os.path.join(QUI, "saggi.json"), encoding="utf-8") as f:
        return json.load(f)


def copia(saggio):
    return {"lang": "it", "title": saggio["id"], "scheme": saggio["scheme"], "reader": "general",
            "question": saggio["question"], "thesis": saggio["thesis"],
            "parts": [{"title": f"Parte {i}", "purpose": "", "text": t}
                      for i, t in enumerate(saggio["parts"], 1)]}


def posto(snap, frase):
    for i, p in enumerate(snap["parts"]):
        pos = ae.find_quote(p["text"], frase)
        if pos:
            return i, pos[0], pos[1]
    return None


def tocca(voce, luogo):
    """La voce sta nella stessa frase o accanto (60 caratteri) all'ancora."""
    return (voce is not None and voce["part"] == luogo[0]
            and voce["start"] < luogo[2] + 60 and voce["end"] > luogo[1] - 60)


def preso(rilievo, atteso, snap):
    voci = [rilievo["a"], rilievo["b"]]
    luoghi = [posto(snap, atteso[k]) for k in ("a", "b") if atteso[k]]
    return rilievo["kind"] in atteso["kinds"] and all(
        any(tocca(v, x) for v in voci) for x in luoghi)


def controlla():
    errori = []
    for s in carica():
        snap = copia(s)
        if len(s["parts"]) != len(m.ESSAY_SCHEMES[s["scheme"]]):
            errori.append(f"{s['id']}: parti diverse dallo schema")
        for x in s["expected"]:
            errori += [f"{s['id']}: ancora non trovata: {x[k]}" for k in ("a", "b")
                       if x[k] and posto(snap, x[k]) is None]
            errori += [f"{s['id']}: categoria {k}" for k in x["kinds"] if k not in c.KINDS + c.PAIR_KINDS]
    print("\n".join(errori) or f"ok: {len(carica())} saggi")
    return not errori


class Registro:
    """Il motore vero, che ricorda le risposte: così si vede anche che cosa i
    controlli hanno scartato."""
    def __init__(self, motore):
        self.motore, self.risposte = motore, []

    def chat(self, body):
        self.risposte.append(self.motore.chat(body))
        return self.risposte[-1]


class Replica:
    """Ridà nell'ordine le risposte salvate."""
    def __init__(self, risposte):
        self.risposte = iter(risposte)

    def chat(self, _body):
        try:
            return next(self.risposte)
        except StopIteration:
            raise SystemExit("Rapporto fatto con altre istruzioni al modello: va rifatta la prova.")


def misura(motore, giro, s):
    """Una riga del rapporto: l'analisi di un saggio e i suoi conti."""
    snap, t0 = copia(s), time.monotonic()
    r = c.analyse(motore, snap, threading.Event(), lambda *_x: None)
    # gli altri contrasti l'app non li cerca: si contano a parte
    cercati = [x for x in s["expected"] if set(x["kinds"]) & set(c.KINDS)]
    presi = sum(any(preso(f, x, snap) for f in r["findings"]) for x in cercati)
    fuori = sum(not any(preso(f, x, snap) for x in s["expected"]) for f in r["findings"])
    return {"giro": giro, "id": s["id"], "gruppo": s["gruppo"], "attesi": len(cercati),
            "non_cercati": len(s["expected"]) - len(cercati),
            "presi": presi, "fuori": fuori, "scartati": r["dropped"],
            "non_valutate": r["failed"], "parti": len(s["parts"]),
            "secondi": round(time.monotonic() - t0, 1), "rilievi": r["findings"]}


def stampa(riga):
    print("{giro} {id:14} presi {presi}/{attesi}  fuori {fuori}  scartati {scartati}  "
          "non lette {n}/{parti}  {secondi}s".format(n=len(riga["non_valutate"]), **riga),
          flush=True)


def totali(righe):
    print()
    for gruppo in GRUPPI:
        g = [r for r in righe if r["gruppo"] == gruppo]
        if g:
            print("{}: contrasti {}/{} (altri {} non cercati), fuori bersaglio {} (sui saggi puliti {}), parti non lette {}/{}"
                  .format(gruppo, sum(r["presi"] for r in g), sum(r["attesi"] for r in g),
                          sum(r["non_cercati"] for r in g),
                          sum(r["fuori"] for r in g),
                          sum(r["fuori"] for r in g if not r["attesi"] + r["non_cercati"]),
                          sum(len(r["non_valutate"]) for r in g), sum(r["parti"] for r in g)))


def valuta(a):
    with open(a.rapporto, encoding="utf-8") as f:
        vecchie = json.load(f)["righe"]
    if any("risposte" not in r for r in vecchie):
        raise SystemExit("Rapporto di una versione precedente: non contiene le risposte.")
    saggi, righe = {s["id"]: s for s in carica()}, []
    for r in vecchie:
        righe.append(dict(misura(Replica(r["risposte"]), r["giro"], saggi[r["id"]]),
                          secondi=r["secondi"]))
        stampa(righe[-1])
    totali(righe)


def esegui(a):
    # rusca_engine si importa da qui, sia per cercare il modello sia per usarlo
    sys.path.insert(0, os.path.join(bench.APP, "src", "ruscawriter"))
    modello = a.modello or bench.scegli_modello()
    if not modello:
        raise SystemExit("Nessun modello trovato: installane uno con RuscaModels.")
    motore = bench.MotoreVero(modello, a.gpu, a.thread)
    righe = []
    try:
        for giro in range(1, a.giri + 1):
            for s in carica():
                if a.gruppo and s["gruppo"] not in a.gruppo:
                    continue
                registro = Registro(motore)
                riga = misura(registro, giro, s)
                stampa(riga)
                righe.append(dict(riga, risposte=registro.risposte))
    finally:
        motore.chiudi()
    data = datetime.datetime.now().strftime("%Y%m%d-%H%M")
    cartella = os.path.expanduser("~/.local/share/ruscawriter/banco")
    os.makedirs(cartella, exist_ok=True)
    uscita = os.path.join(cartella, f"{data}-coerenza.json")
    with open(uscita, "w", encoding="utf-8") as f:
        json.dump({"modello": os.path.basename(modello), "righe": righe}, f,
                  ensure_ascii=False, indent=1)
    totali(righe)
    print(uscita)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("comando", choices=("controlla", "esegui", "valuta"))
    p.add_argument("rapporto", nargs="?", help="il .json di una prova, per «valuta»")
    p.add_argument("--giri", type=int, default=1)
    p.add_argument("--gruppo", choices=GRUPPI, nargs="+")
    p.add_argument("--gpu", action="store_true")
    p.add_argument("--thread", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    p.add_argument("--modello")
    args = p.parse_args()
    if args.comando == "controlla":
        raise SystemExit(0 if controlla() else 1)
    if args.comando == "valuta":
        if not args.rapporto:
            p.error("indica il file .json da rivalutare")
        valuta(args)
    else:
        esegui(args)
