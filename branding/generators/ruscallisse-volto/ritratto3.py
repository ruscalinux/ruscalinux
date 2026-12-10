#!/usr/bin/env python3
# Il ritratto a raggiera in due versioni a colori:
#   colori   - colori naturali: pelle rosata, oro, occhi verde-azzurri,
#              labbra rosse, blusa avorio, fondo verde petrolio
#   marchio  - i colori di RuscaLinux: prugna, rosa, crema; orecchini a
#              forma di aeroplanino di carta
# Il disegno e' lo stesso (ritratto2.py, in scala di grigi). Ogni parte e'
# colorata con una "mappa di gradiente" SVG: i grigi diventano i colori
# della mappa, dal piu' scuro al piu' chiaro, cosi' luci e ombre restano.
import importlib.util
import os
import math
import random
import re
import subprocess
import sys

spec = importlib.util.spec_from_file_location("r2", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ritratto2.py"))
r2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r2)
r, g, S, V = r2.r, r2.g, r2.S, r2.V


def hx(c):
    c = c.lstrip("#")
    return [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def mappa(id_, colori):
    """Filtro mappa di gradiente: luminanza -> colori (dal nero al bianco)."""
    rgb = [hx(c) for c in colori]
    tab = lambda k: " ".join(f"{c[k]:.3f}" for c in rgb)
    return (f'<filter id="{id_}" x="-300" y="-300" width="{S + 600}" height="{S + 700}" filterUnits="userSpaceOnUse" '
            f'color-interpolation-filters="sRGB">'
            f'<feColorMatrix type="matrix" values="0.299 0.587 0.114 0 0  0.299 0.587 0.114 0 0  '
            f'0.299 0.587 0.114 0 0  0 0 0 1 0"/>'
            f'<feComponentTransfer><feFuncR type="table" tableValues="{tab(0)}"/>'
            f'<feFuncG type="table" tableValues="{tab(1)}"/><feFuncB type="table" tableValues="{tab(2)}"/>'
            f'</feComponentTransfer></filter>')


TEMI = {
    "colori": dict(
        titolo="Personaggio originale anni '20, a colori",
        fondo=["#061316", "#0f2b2f", "#2f5d60", "#7aa3a0"],
        oro=["#2a1a05", "#6e4a12", "#b8862e", "#f0cf7a", "#fff8dc"],
        pelle=["#2b120c", "#7a4434", "#c48a72", "#ecc2a8", "#fff2e8"],
        occhi=["#120a0c", "#3a2a30", "#8a7a78", "#efe6e0", "#ffffff"],
        labbra=["#2a0508", "#7d1018", "#b82a33", "#e0707a"],
        cuffia=["#21170a", "#5c4520", "#a98a4e", "#efe0b0"],
        blusa=["#2d2418", "#8a7558", "#d9c8a8", "#fff8ea"],
        iride="#3f8f87", iride_op=0.55,
        guance="#e0707a", guance_op=0.22,
        ombretto="#5a2d4a", ombretto_op=0.35,
        orecchini="gocce",
    ),
    "marchio": dict(
        titolo="Personaggio originale anni '20, nei colori di RuscaLinux",
        fondo=["#120309", "#2d0a1d", "#5c1b40", "#8a2b5f"],
        oro=["#2d0a1d", "#7a2357", "#d77aa6", "#f8d7e6", "#fff7f0"],
        pelle=["#2d0a1d", "#6e3048", "#b97890", "#ecc8d6", "#fbeef3"],
        occhi=["#1a0510", "#3a1028", "#8a5a72", "#f6e4ec", "#ffffff"],
        labbra=["#1a0510", "#5c1b40", "#7a2357", "#c45a8c"],
        cuffia=["#1a0510", "#40132c", "#7a2357", "#f2a7c8"],
        blusa=["#2d0a1d", "#8a4a6a", "#f2c4d8", "#fff7f0"],
        iride="#8a2b5f", iride_op=0.5,
        guance="#f2a7c8", guance_op=0.30,
        ombretto="#7a2357", ombretto_op=0.40,
        orecchini="aeroplanini",
    ),
}


def forma_occhio(s):
    cx, cy = 500 + s * 92, V["occhi_y"]
    w, h = 48, V["apertura"]
    ix_ = -s
    pa, pb = (cx - w, cy + 2), (cx + w, cy - 2)
    return cx, cy, (f"M {pa[0]},{pa[1]} C {cx - w * 0.45 + ix_ * w * 0.1},{cy - h * 1.12} "
                    f"{cx + w * 0.45 + ix_ * w * 0.1},{cy - h * 1.05} {pb[0]},{pb[1]} "
                    f"C {cx + w * 0.45 - ix_ * w * 0.15},{cy + h * 0.78} {cx - w * 0.45 - ix_ * w * 0.15},"
                    f"{cy + h * 0.78} {pa[0]},{pa[1]} Z")


def colori_sopra(t):
    """Colori che si mettono sopra la mappa: iride, guance, ombretto."""
    o = []
    for s in (-1, 1):
        cx, cy, forma = forma_occhio(s)
        ix, iy = cx + V["sguardo_x"], cy + V["sguardo_y"]
        o.append(f'<clipPath id="ci{s}"><path d="{forma}"/></clipPath>')
        # l'iride colorata: un anello trasparente al centro (la pupilla resta
        # nera) e scuro al bordo; sopra, di nuovo il riflesso
        o.append(f'<radialGradient id="ir{s}" cx="{ix}" cy="{iy}" r="23" gradientUnits="userSpaceOnUse">'
                 f'<stop offset="22%" stop-color="{t["iride"]}" stop-opacity="0"/>'
                 f'<stop offset="32%" stop-color="{t["iride"]}" stop-opacity="{t["iride_op"]}"/>'
                 f'<stop offset="85%" stop-color="{t["iride"]}" stop-opacity="{t["iride_op"]}"/>'
                 f'<stop offset="100%" stop-color="#101010" stop-opacity="0.6"/></radialGradient>')
        o.append(f'<g clip-path="url(#ci{s})"><circle cx="{ix}" cy="{iy}" r="23" fill="url(#ir{s})"/>'
                 f'<circle cx="{ix - 5}" cy="{iy - 6}" r="3.6" fill="#ffffff"/></g>')
        o.append(f'<ellipse cx="{500 + s * 125}" cy="600" rx="62" ry="40" fill="{t["guance"]}" '
                 f'opacity="{t["guance_op"]}" filter="url(#b20)" style="mix-blend-mode:multiply"/>')
    return "\n".join(o)


def aeroplanini():
    """Aeroplanini di carta appesi ai gioielli delle tempie."""
    o = []
    for s in (-1, 1):
        # L'aeroplanino pende dalla punta: il filo arriva proprio li', con
        # un anellino; il corpo scende verso il basso, appena inclinato.
        x, punta = 500 + s * r2.ORN_DX, r2.ORN_BASSO + 16
        o.append(f'<line x1="{x}" y1="{r2.ORN_BASSO}" x2="{x}" y2="{punta}" stroke="#f2a7c8" stroke-width="2"/>'
                 f'<circle cx="{x}" cy="{r2.ORN_BASSO}" r="4" fill="#fff7f0"/>')
        o.append(f'<g transform="translate({x},{punta}) rotate({-90 + 6 * s}) scale(0.62) translate(-78,-22)">'
                 f'<polygon points="0,0 78,22 0,44 11,22" fill="#fff7f0" stroke="#7a2357" stroke-width="1.2" stroke-linejoin="round"/>'
                 f'<polygon points="78,22 0,44 11,22" fill="#f2a7c8" stroke="#7a2357" stroke-width="1.2" stroke-linejoin="round"/>'
                 f'<polygon points="0,44 11,22 6,33" fill="#8a2b5f"/></g>'
                 f'<circle cx="{x}" cy="{punta}" r="2.6" fill="none" stroke="#fff7f0" stroke-width="1.4"/>')
    return "\n".join(o)


def svg(nome, sopra="", senza_orecchini=False):
    t = TEMI[nome]
    rnd = random.Random(23)
    filtri = "".join(r.blur(f"b{n}", n * 0.5 if n > 2 else 1) for n in
                     (2, 3, 4, 5, 6, 8, 10, 14, 16, 20, 26, 30, 40))
    mappe = "".join(mappa(f"m_{k}", t[k]) for k in
                    ("fondo", "oro", "pelle", "occhi", "labbra", "cuffia", "blusa"))
    # Le definizioni di ritratto2 (gradienti, motivo della rete): le stesse.
    base = r2.svg()
    defs = base[base.index("<defs>") + 6: base.index("</defs>")]
    defs = re.sub(r'<filter id="b\d+".*?</filter>', "", defs)
    v = V
    gruppo = lambda m, x: f'<g filter="url(#m_{m})">{x}</g>'
    orecchini = r2.ornamenti() if t["orecchini"] == "gocce" else aeroplanini()
    disegno = "\n".join([
        gruppo("fondo", f'<rect width="{S}" height="{S}" fill="url(#fondo)"/>'
                        f'<ellipse cx="500" cy="330" rx="470" ry="300" fill="{g(200)}" opacity="0.18" filter="url(#b40)"/>'),
        f'<g transform="{r2.TRASFORMA}">',
        gruppo("oro", r2.raggiera(rnd)),
        gruppo("pelle", r2.busto_pelle(v) + r.viso(v) + r.naso(v)),
        gruppo("blusa", r2.blusa(rnd)),
        gruppo("labbra", r.bocca(v)),
        gruppo("occhi", r.occhio(rnd, v, -1) + r.occhio(rnd, v, 1)),
        colori_sopra(t),
        gruppo("cuffia", r2.cuffia(rnd) + r2.fasce()),
        gruppo("oro", r2.ornamenti()),
        "" if (senza_orecchini or t["orecchini"] == "gocce") else orecchini,
        '</g>',
    ])
    d = v["diffusione"]
    out = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}">
<title>{t["titolo"]}</title>
<defs>{filtri}{defs}{mappe}
<filter id="pellicola" x="0" y="0" width="{S}" height="{S}" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB">
  <feComponentTransfer in="SourceGraphic" result="luci">
    <feFuncR type="linear" slope="2.2" intercept="-1.2"/><feFuncG type="linear" slope="2.2" intercept="-1.2"/>
    <feFuncB type="linear" slope="2.2" intercept="-1.2"/>
  </feComponentTransfer>
  <feGaussianBlur in="luci" stdDeviation="18" result="alone"/>
  <feComponentTransfer in="alone" result="alone2">
    <feFuncR type="linear" slope="{d}"/><feFuncG type="linear" slope="{d}"/><feFuncB type="linear" slope="{d}"/>
  </feComponentTransfer>
  <feBlend in="SourceGraphic" in2="alone2" mode="screen" result="diffuso"/>
  <feGaussianBlur in="diffuso" stdDeviation="1.3"/>
</filter>
<filter id="grana" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">
  <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="31"/>
  <feColorMatrix type="matrix" values="0.33 0.33 0.33 0 0  0.33 0.33 0.33 0 0  0.33 0.33 0.33 0 0  0 0 0 0 1"/>
</filter>
<radialGradient id="vignetta" gradientUnits="userSpaceOnUse" cx="{S / 2}" cy="{S * 0.42}" r="{S * 0.8}">
  <stop offset="60%" stop-color="#000" stop-opacity="0"/><stop offset="100%" stop-color="#000" stop-opacity="0.38"/>
</radialGradient>
</defs>
<g filter="url(#pellicola)">{disegno}</g>
<rect width="{S}" height="{S}" fill="url(#vignetta)"/>
<rect width="{S}" height="{S}" filter="url(#grana)" opacity="0.18" style="mix-blend-mode:overlay"/>
<g transform="{r2.TRASFORMA}">{sopra}</g>
</svg>
'''
    return re.sub(r'(\d+\.\d{2})\d+', r'\1', out)


def main():
    for nome, file in (("colori", "ritratto-raggiera-colori"), ("marchio", "ritratto-raggiera-ruscalinux")):
        p = os.path.join(os.getcwd(), f"{file}.svg")
        with open(p, "w") as f:
            f.write(svg(nome))
        lato = sys.argv[1] if len(sys.argv) > 1 else "1000"
        subprocess.run(["rsvg-convert", "-w", lato, "-h", lato, p, "-o",
                        os.path.join(os.getcwd(), f"{file}-{lato}x{lato}.png")], check=True)
        print(p)


if __name__ == "__main__":
    main()
