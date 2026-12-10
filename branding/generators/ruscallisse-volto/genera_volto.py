#!/usr/bin/env python3
# genera_volto.py — RuscaLLisse — GPL-3.0-or-later
#
# Prepara le parti ferme del volto di Ellittica dal ritratto vettoriale
# (ritratto.py, ritratto2.py, ritratto3.py, versione RuscaLinux):
#
#   python3 branding/generators/ruscallisse-volto/genera_volto.py [lato]
#                                              (lato in pixel, 1600 se omesso)
#
# Crea, in apps/ruscallisse/volto/:
#   volto-base.png   il ritratto con gli effetti di pellicola, ma SENZA
#                    sopracciglia e labbra e con gli occhi CHIUSI: occhi,
#                    sopracciglia e bocca li disegna face_raggiera.py dal vivo
#   colori.json      i colori del trucco, delle labbra e degli occhi come
#                    escono dalle mappe di colore del ritratto, per face_raggiera.py
#
# Serve: python3, librsvg2-bin (rsvg-convert).
import importlib.util
import json
import os
import subprocess
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
DEST = os.path.normpath(os.path.join(QUI, "..", "..", "..", "apps", "ruscallisse", "volto"))
spec = importlib.util.spec_from_file_location("r3", os.path.join(QUI, "ritratto3.py"))
r3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r3)
r2, V = r3.r2, r3.V
T = r3.TEMI["marchio"]


def mappa(nome, grigio):
    """Il colore che la mappa `nome` del ritratto da' a un grigio 0..255."""
    tab = [r3.hx(c) for c in T[nome]]
    x = grigio / 255 * (len(tab) - 1)
    k = min(int(x), len(tab) - 2)
    f = x - k
    rgb = [tab[k][i] + (tab[k + 1][i] - tab[k][i]) * f for i in range(3)]
    return "#" + "".join(f"{round(c * 255):02x}" for c in rgb)


def palpebre_chiuse():
    """Gli occhi chiusi: la palpebra truccata e la riga delle ciglia in basso."""
    w, h = 48 + 3, V["apertura"] + 2
    o = ['<linearGradient id="palpebra_f" x1="0" y1="0" x2="0" y2="1">'
         '<stop offset="0%" stop-color="#2a0a1c"/><stop offset="55%" stop-color="#6a2448"/>'
         '<stop offset="100%" stop-color="#3a1028"/></linearGradient>'
         '<filter id="lieve_f" x="-20%" y="-20%" width="140%" height="140%">'
         '<feGaussianBlur stdDeviation="0.8"/></filter>']
    for s in (-1, 1):
        cx, cy = 500 + s * 92, V["occhi_y"]
        ix_ = -s
        pa, pb = (cx - w, cy + 2), (cx + w, cy - 2)
        c1 = (cx - w * 0.45 + ix_ * w * 0.1, cy - h * 1.12)
        c2 = (cx + w * 0.45 + ix_ * w * 0.1, cy - h * 1.05)
        l1 = (cx + w * 0.45 - ix_ * w * 0.15, cy + h * 0.80)
        l2 = (cx - w * 0.45 - ix_ * w * 0.15, cy + h * 0.80)
        P = lambda p: f"{p[0]:.2f},{p[1]:.2f}"
        o.append(f'<path d="M {P(pa)} C {P(c1)} {P(c2)} {P(pb)} C {P(l1)} {P(l2)} {P(pa)} Z" '
                 f'fill="url(#palpebra_f)" filter="url(#lieve_f)"/>')
        o.append(f'<path d="M {P(pa)} C {P(l2)} {P(l1)} {P(pb)}" fill="none" stroke="#12030a" '
                 f'stroke-width="3.5" stroke-linecap="round"/>')
    return "\n".join(o)


def main():
    lato = sys.argv[1] if len(sys.argv) > 1 else "1600"
    V["senza_sopracciglia"] = True
    V["senza_bocca"] = True
    svg = r3.svg("marchio", sopra=palpebre_chiuse())
    p = os.path.join(DEST, "volto-base.svg")
    with open(p, "w") as f:
        f.write(svg)
    subprocess.run(["rsvg-convert", "-w", lato, "-h", lato, p, "-o", os.path.join(DEST, "volto-base.png")],
                   check=True)
    os.unlink(p)
    colori = {
        "sclera": mappa("occhi", V["sclera"]), "sclera_ombra": mappa("occhi", 120),
        "iride_chiara": mappa("occhi", 200), "iride_media": mappa("occhi", 140),
        "iride_scura": mappa("occhi", 110), "iride_bordo": mappa("occhi", 40),
        "pupilla": mappa("occhi", 12), "rima": mappa("occhi", 18), "ciglia": mappa("occhi", 8),
        "ciglia_sotto": mappa("occhi", 30), "caruncola": mappa("occhi", 150),
        "sopracciglia": [mappa("occhi", g) for g in (30, 45, 60, 70)],
        "iride_colore": T["iride"], "iride_op": T["iride_op"],
        "labbro_sopra": mappa("labbra", V["labbra"] - 10), "labbro_sotto": mappa("labbra", V["labbra"]),
        "labbra_riga": mappa("labbra", V["labbra"] - 40), "bocca_dentro": "#1a0510",
        "denti": "#f6e4ec", "lingua": "#c45a8c",
        "palpebra": ["#2a0a1c", "#6a2448", "#3a1028"],
    }
    geo = {k: V[k] for k in ("occhi_y", "apertura", "sguardo_x", "sguardo_y", "pupilla", "ciglia",
                             "sopr_alto", "sopr_arco", "bocca_l", "angoli")}
    geo.update(scala=r2.SCALA, occhi_dx=92, occhio_w=48, iride_r=23, bocca_y=672)
    with open(os.path.join(DEST, "colori.json"), "w") as f:
        json.dump({"colori": colori, "geometria": geo}, f, indent=1)
    print("apps/ruscallisse/volto: volto-base.png, colori.json")


if __name__ == "__main__":
    main()
