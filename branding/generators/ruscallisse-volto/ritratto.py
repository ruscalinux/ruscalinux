#!/usr/bin/env python3
# Ritratto originale in stile cinema muto anni '20: due pannelli, "luminosa"
# e "magnetica". Viso inventato. SVG -> rsvg-convert -> ritocco con PIL
# (diffusione morbida, grana della pellicola, vignettatura).
import math
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter

S = 1000  # lato di un pannello


def g(v):
    """Grigio 0..255 -> #rrggbb."""
    v = max(0, min(255, int(round(v))))
    return f"#{v:02x}{v:02x}{v:02x}"


def blur(id_, sd):
    return (f'<filter id="{id_}" x="-60%" y="-60%" width="220%" height="220%">'
            f'<feGaussianBlur stdDeviation="{sd}"/></filter>')


# ---------------------------------------------------------------------------
def ciocca(rnd, v, cx, cy, r, ang):
    """Un ricciolo: una massa con luce e ombra, poi fili che seguono la curva."""
    o = []
    o.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{r:.1f}" ry="{r * 0.75:.1f}" fill="{g(v["cap_scuro"])}" '
             f'opacity="0.55" filter="url(#b6)" transform="rotate({ang:.0f} {cx:.1f} {cy:.1f})"/>')
    o.append(f'<ellipse cx="{cx - r * 0.2:.1f}" cy="{cy - r * 0.25:.1f}" rx="{r * 0.7:.1f}" ry="{r * 0.45:.1f}" '
             f'fill="{g(v["cap_chiaro"])}" opacity="0.55" filter="url(#b5)" transform="rotate({ang:.0f} {cx:.1f} {cy:.1f})"/>')
    # fili: archi a "C" concentrici che seguono il ricciolo
    for k in range(rnd.randint(7, 12)):
        rr = r * rnd.uniform(0.35, 1.05)
        a0 = math.radians(ang) + rnd.uniform(-2.6, -0.4)
        a1 = a0 + rnd.uniform(2.0, 3.6)
        pts = []
        for j in range(14):
            t = a0 + (a1 - a0) * j / 13
            pts.append((cx + rr * math.cos(t), cy + rr * 0.75 * math.sin(t)))
        d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        luce = rnd.random() ** 0.7
        col = g(v["cap_scuro"] + 20 + luce * (v["cap_chiaro"] - v["cap_scuro"] - 20))
        o.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{rnd.uniform(0.8, 1.8):.2f}" '
                 f'stroke-linecap="round" opacity="{rnd.uniform(0.5, 0.9):.2f}"/>')
    return o


def capelli(rnd, v, dietro):
    """Caschetto biondo a riccioli morbidi. dietro=True: la massa dietro il
    viso; False: i riccioli sulla fronte e ai lati, che coprono le orecchie."""
    out = []
    if dietro:
        out.append(f'<ellipse cx="500" cy="400" rx="320" ry="290" fill="{g(v["cap_alone"])}" '
                   f'filter="url(#b40)" opacity="0.45"/>')
        out.append(f'<path d="M 225,560 C 175,400 220,170 390,125 C 465,105 545,105 615,128 '
                   f'C 785,175 830,400 775,560 C 755,620 725,650 700,660 C 650,600 360,600 300,660 '
                   f'C 275,650 245,620 225,560 Z" fill="{g(v["cap_base"])}" filter="url(#b14)"/>')
        posti = []
        for _ in range(230):
            a = rnd.uniform(math.pi * 0.92, math.pi * 2.08)
            rr = rnd.uniform(0.55, 1.0)
            x = 500 + 270 * rr * math.cos(a)
            y = 405 + 270 * rr * math.sin(a)
            if y > 640:
                continue
            posti.append((x, y, rnd.uniform(16, 30)))
        # anche ai lati, in basso, fino alla mascella
        for _ in range(70):
            s = rnd.choice((-1, 1))
            y = rnd.uniform(420, 650)
            posti.append((500 + s * rnd.uniform(200, 280 - (y - 420) * 0.25), y, rnd.uniform(16, 28)))
    else:
        posti = []
        # frangia di riccioli sulla fronte, lungo l'attaccatura
        for _ in range(48):
            x = rnd.uniform(330, 670)
            base = 250 + 0.0016 * (x - 500) ** 2
            posti.append((x, base - rnd.uniform(-8, 42), rnd.uniform(14, 24)))
        # ai lati del viso, sopra il contorno (coprono orecchie e tempie)
        for _ in range(90):
            s = rnd.choice((-1, 1))
            y = rnd.uniform(300, 640)
            bordo = 312 + 0.00045 * (y - 430) ** 2 * 3
            x = 500 + s * (500 - bordo + rnd.uniform(-6, 40))
            posti.append((x, y, rnd.uniform(15, 26)))
    posti.sort(key=lambda p: p[1])
    for x, y, r in posti:
        out += ciocca(rnd, v, x, y, r, rnd.uniform(-40, 40))
    if dietro:
        for _ in range(160):
            a = rnd.uniform(math.pi * 0.95, math.pi * 2.05)
            r0 = rnd.uniform(265, 300)
            x, y = 500 + r0 * math.cos(a), 400 + r0 * math.sin(a)
            l = rnd.uniform(15, 40)
            b = a + rnd.uniform(-0.9, 0.9)
            out.append(f'<path d="M {x:.1f},{y:.1f} q {l * math.cos(b) / 2:.1f},{l * math.sin(b) / 2 - 8:.1f} '
                       f'{l * math.cos(b):.1f},{l * math.sin(b):.1f}" fill="none" '
                       f'stroke="{g(v["cap_chiaro"])}" stroke-width="0.6" opacity="0.55"/>')
    return "\n".join(out)


VISO = ("M 500,236 C 395,236 318,300 312,410 C 307,505 326,590 372,668 "
        "C 412,738 460,786 500,790 C 540,786 588,738 628,668 C 674,590 693,505 688,410 "
        "C 682,300 605,236 500,236 Z")


def viso(v):
    o = []
    if v.get("senza_busto"):
        # collo, spalle e vestito li disegna chi usa questo modulo
        return _solo_viso(v, o)
    # collo e spalle
    o.append(f'<path d="M 395,690 C 402,780 396,850 380,1000 L 620,1000 C 604,850 598,780 605,690 Z" '
             f'fill="{g(v["pelle"] - 12)}"/>')
    o.append(f'<path d="M 395,720 C 440,810 560,810 605,720 L 605,830 C 550,850 450,850 395,830 Z" '
             f'fill="{g(v["ombra"])}" opacity="0.55" filter="url(#b20)"/>')
    o.append(f'<ellipse cx="500" cy="880" rx="60" ry="80" fill="#ffffff" opacity="0.18" filter="url(#b20)"/>')
    for s in (-1, 1):
        o.append(f'<path d="M {500 + s * 80},760 C {500 + s * 60},820 {500 + s * 30},870 {500 + s * 15},900" fill="none" '
                 f'stroke="{g(v["ombra"])}" stroke-width="18" opacity="0.25" filter="url(#b14)"/>')
    # cappotto con il colletto chiaro
    o.append('<g transform="translate(0,-55)">')
    o.append(f'<path d="M 0,1100 L 0,930 C 110,880 250,860 390,850 L 500,1100 Z" fill="{g(v["cappotto"])}"/>')
    o.append(f'<path d="M 1000,1100 L 1000,930 C 890,880 750,860 610,850 L 500,1100 Z" fill="{g(v["cappotto"])}"/>')
    # colletto a revers, morbido, con pieghe in ombra
    o.append(f'<path d="M 385,835 C 320,855 240,890 180,1000 L 390,1000 C 410,950 445,910 482,893 '
             f'C 440,882 405,862 385,835 Z" fill="url(#colletto)"/>')
    o.append(f'<path d="M 615,835 C 680,855 760,890 820,1000 L 610,1000 C 590,950 555,910 518,893 '
             f'C 560,882 595,862 615,835 Z" fill="url(#colletto)"/>')
    for d in ("M 386,838 C 366,880 340,930 312,1000", "M 614,838 C 634,880 660,930 688,1000"):
        o.append(f'<path d="{d}" fill="none" stroke="{g(v["ombra"] - 20)}" stroke-width="14" opacity="0.35" filter="url(#b10)"/>')
    o.append(f'<path d="M 480,890 L 500,1000 L 520,890 C 510,900 490,900 480,890 Z" fill="{g(v["cappotto"] - 20)}"/>')
    o.append(f'<path d="M 110,1000 L 890,1000 L 1000,1100 L 0,1100 Z" fill="{g(v["cappotto"])}"/>')
    o.append('</g>')
    return _solo_viso(v, o)


def _solo_viso(v, o):
    # viso: base e volumi
    o.append(f'<path d="{VISO}" fill="url(#pelle)" filter="url(#b2)"/>')
    o.append(f'<clipPath id="cv"><path d="{VISO}"/></clipPath><g clip-path="url(#cv)">')
    # ombre laterali del viso (luce frontale)
    o.append(f'<path d="M 300,300 C 335,450 350,600 460,800 L 270,800 Z" fill="{g(v["ombra"])}" '
             f'opacity="{v["ombra_lati"]}" filter="url(#b30)"/>')
    o.append(f'<path d="M 700,300 C 665,450 650,600 540,800 L 730,800 Z" fill="{g(v["ombra"])}" '
             f'opacity="{v["ombra_lati"]}" filter="url(#b30)"/>')
    # incavi sotto gli zigomi
    for s in (-1, 1):
        o.append(f'<ellipse cx="{500 + s * 140}" cy="612" rx="52" ry="78" fill="{g(v["ombra"])}" '
                 f'opacity="{v["zigomi"]}" filter="url(#b26)" transform="rotate({s * -18} {500 + s * 140} 612)"/>')
    # orbite
    for s in (-1, 1):
        o.append(f'<ellipse cx="{500 + s * 88}" cy="{v["occhi_y"] - 6}" rx="78" ry="44" '
                 f'fill="{g(v["orbita"])}" opacity="{v["orbita_op"]}" filter="url(#b16)"/>')
    # luci: fronte, setto nasale, zigomi, mento
    o.append(f'<ellipse cx="500" cy="330" rx="110" ry="55" fill="#ffffff" opacity="{v["luce"] * 0.55}" filter="url(#b30)"/>')
    o.append(f'<ellipse cx="500" cy="540" rx="14" ry="70" fill="#ffffff" opacity="{v["luce"] * 0.5}" filter="url(#b8)"/>')
    for s in (-1, 1):
        o.append(f'<ellipse cx="{500 + s * 125}" cy="552" rx="58" ry="34" fill="#ffffff" '
                 f'opacity="{v["luce"] * 0.35}" filter="url(#b20)"/>')
    o.append(f'<ellipse cx="500" cy="748" rx="38" ry="20" fill="#ffffff" opacity="{v["luce"] * 0.35}" filter="url(#b10)"/>')
    # ombra dei capelli sulla fronte
    o.append(f'<ellipse cx="500" cy="262" rx="200" ry="40" fill="{g(v["ombra"])}" opacity="0.45" filter="url(#b16)"/>')
    # tempie
    for s in (-1, 1):
        o.append(f'<ellipse cx="{500 + s * 175}" cy="420" rx="45" ry="90" fill="{g(v["ombra"])}" opacity="0.35" filter="url(#b20)"/>')
        # palpebra: pelle piu' chiara fra ciglia e piega
        o.append(f'<ellipse cx="{500 + s * 92}" cy="{v["occhi_y"] - 34}" rx="52" ry="14" fill="#ffffff" '
                 f'opacity="{v["luce"] * 0.18}" filter="url(#b6)"/>')
        # ombra a lato del naso, verso l'occhio
        o.append(f'<ellipse cx="{500 + s * 36}" cy="{v["occhi_y"] + 4}" rx="16" ry="34" fill="{g(v["ombra"])}" '
                 f'opacity="0.4" filter="url(#b8)"/>')
        # piega naso-labbro, appena accennata
        o.append(f'<path d="M {500 + s * 40},608 C {500 + s * 58},630 {500 + s * 62},650 {500 + s * 58},672" '
                 f'fill="none" stroke="{g(v["ombra"])}" stroke-width="12" opacity="0.18" filter="url(#b8)"/>')
        # guance: volume
        o.append(f'<ellipse cx="{500 + s * 120}" cy="590" rx="70" ry="60" fill="{g(v["pelle"] - 10)}" '
                 f'opacity="0.35" filter="url(#b26)"/>')
    # mento: volume sotto la bocca
    o.append(f'<ellipse cx="500" cy="760" rx="50" ry="28" fill="{g(v["ombra"])}" opacity="0.18" filter="url(#b14)"/>')
    # ombra della mascella sul collo e sotto il mento
    o.append(f'<ellipse cx="500" cy="792" rx="150" ry="24" fill="{g(v["ombra"])}" opacity="0.5" filter="url(#b14)"/>')
    o.append('</g>')
    return "\n".join(o)


def naso(v):
    o = []
    # dorso: due ombre morbide ai lati, nessun contorno
    o.append(f'<path d="M 482,470 C 478,520 470,560 462,590" fill="none" stroke="{g(v["ombra"])}" '
             f'stroke-width="10" opacity="0.35" filter="url(#b8)"/>')
    o.append(f'<path d="M 518,470 C 522,520 530,560 538,590" fill="none" stroke="{g(v["ombra"])}" '
             f'stroke-width="10" opacity="0.22" filter="url(#b8)"/>')
    # punta e ali
    o.append(f'<path d="M 500,480 C 500,520 501,560 500,585" fill="none" stroke="#ffffff" stroke-width="7" '
             f'opacity="{v["luce"] * 0.45}" filter="url(#b4)"/>')
    o.append(f'<ellipse cx="500" cy="604" rx="40" ry="20" fill="{g(v["ombra"])}" opacity="0.35" filter="url(#b8)"/>')
    o.append(f'<ellipse cx="500" cy="590" rx="18" ry="13" fill="#ffffff" opacity="{v["luce"] * 0.6}" filter="url(#b5)"/>')
    for s in (-1, 1):
        o.append(f'<ellipse cx="{500 + s * 15}" cy="610" rx="9" ry="5" fill="{g(v["ombra"] - 30)}" '
                 f'opacity="0.85" filter="url(#b2)" transform="rotate({s * 20} {500 + s * 15} 610)"/>')
        o.append(f'<path d="M {500 + s * 28},590 C {500 + s * 38},598 {500 + s * 36},612 {500 + s * 24},616" '
                 f'fill="none" stroke="{g(v["ombra"])}" stroke-width="3" opacity="0.45" filter="url(#b2)"/>')
    # ombra sotto il naso e solco del labbro
    o.append(f'<ellipse cx="500" cy="628" rx="22" ry="10" fill="{g(v["ombra"])}" opacity="0.4" filter="url(#b6)"/>')
    o.append(f'<path d="M 493,632 L 491,652 M 507,632 L 509,652" stroke="{g(v["ombra"])}" stroke-width="3" '
             f'opacity="0.3" filter="url(#b2)"/>')
    return "\n".join(o)


def bocca(v):
    my = 672
    l = v["bocca_l"]
    # Labbra a cuore anni '20: arco di Cupido marcato, piccole.
    sup = (f"M {500 - l},{my} C {500 - l * 0.7},{my - 10} {500 - l * 0.45},{my - 20} {500 - l * 0.22},{my - 19} "
           f"C {500 - l * 0.1},{my - 18} {500 - 4},{my - 10} 500,{my - 9} "
           f"C {500 + 4},{my - 10} {500 + l * 0.1},{my - 18} {500 + l * 0.22},{my - 19} "
           f"C {500 + l * 0.45},{my - 20} {500 + l * 0.7},{my - 10} {500 + l},{my + v['angoli']} "
           f"C {500 + l * 0.5},{my + 2} {500 - l * 0.5},{my + 2} {500 - l},{my} Z")
    inf = (f"M {500 - l * 0.92},{my + 1} C {500 - l * 0.5},{my + 4} {500 + l * 0.5},{my + 4} {500 + l * 0.92},{my + 1 + v['angoli']} "
           f"C {500 + l * 0.6},{my + 26} {500 + l * 0.25},{my + 30} 500,{my + 30} "
           f"C {500 - l * 0.25},{my + 30} {500 - l * 0.6},{my + 26} {500 - l * 0.92},{my + 1} Z")
    o = [f'<path d="{sup}" fill="{g(v["labbra"] - 10)}" filter="url(#b2)"/>',
         f'<path d="{inf}" fill="{g(v["labbra"])}" filter="url(#b2)"/>',
         f'<path d="M {500 - l},{my} C {500 - l * 0.5},{my + 3} {500 + l * 0.5},{my + 3} {500 + l},{my + v["angoli"]}" '
         f'fill="none" stroke="{g(v["labbra"] - 40)}" stroke-width="2.2"/>',
         f'<ellipse cx="500" cy="{my + 15}" rx="{l * 0.35}" ry="6" fill="#ffffff" opacity="{v["luce"] * 0.35}" filter="url(#b4)"/>',
         f'<ellipse cx="500" cy="{my + 46}" rx="{l * 0.55}" ry="12" fill="{g(v["ombra"])}" opacity="0.3" filter="url(#b8)"/>']
    for s in (-1, 1):
        o.append(f'<circle cx="{500 + s * (l + 4)}" cy="{my + 1}" r="5" fill="{g(v["ombra"])}" opacity="0.4" filter="url(#b3)"/>')
    if v.get("senza_bocca"):               # restano solo le ombre intorno
        o = o[4:]
    return "\n".join(o)


def occhio(rnd, v, s):
    """s = -1 occhio a sinistra dell'immagine, +1 a destra."""
    cx, cy = 500 + s * 92, v["occhi_y"]
    w, h = 48, v["apertura"]
    o = []
    # forma dell'occhio (a mandorla), leggermente inclinata
    ang = s * -4
    # mandorla asimmetrica: la palpebra sopra e' piu' alta verso l'interno,
    # quella sotto e' piu' bassa verso l'esterno
    ix_ = -s     # +1 se l'interno dell'occhio sta a destra
    pa, pb = (cx - w, cy + 2), (cx + w, cy - 2)
    forma = (f"M {pa[0]},{pa[1]} C {cx - w * 0.45 + ix_ * w * 0.1},{cy - h * 1.12} {cx + w * 0.45 + ix_ * w * 0.1},{cy - h * 1.05} {pb[0]},{pb[1]} "
             f"C {cx + w * 0.45 - ix_ * w * 0.15},{cy + h * 0.78} {cx - w * 0.45 - ix_ * w * 0.15},{cy + h * 0.78} {pa[0]},{pa[1]} Z")
    o.append(f'<g transform="rotate({ang} {cx} {cy})">')
    # trucco: ombretto scuro (anni '20)
    o.append(f'<ellipse cx="{cx}" cy="{cy - 10}" rx="{w + 26}" ry="{h + 18}" fill="{g(v["kohl"])}" '
             f'opacity="{v["kohl_op"]}" filter="url(#b10)"/>')
    # verso la piega dell'orbita il trucco sale e sfuma
    o.append(f'<ellipse cx="{cx - s * 6}" cy="{cy - h - 14}" rx="{w + 14}" ry="{h * 0.8}" fill="{g(v["kohl"])}" '
             f'opacity="{v["kohl_op"] * 0.6:.2f}" filter="url(#b14)"/>')
    if v["kohl_sotto"]:
        o.append(f'<ellipse cx="{cx}" cy="{cy + 12}" rx="{w + 10}" ry="{12}" fill="{g(v["kohl"])}" '
                 f'opacity="{v["kohl_sotto"]}" filter="url(#b6)"/>')
    o.append(f'<clipPath id="occ{s}"><path d="{forma}"/></clipPath>')
    o.append(f'<path d="{forma}" fill="{g(v["sclera"])}"/>')
    o.append(f'<g clip-path="url(#occ{s})">')
    # iride: chiara, con raggi
    ix, iy = cx + v["sguardo_x"] * s * 0 + v["sguardo_x"], cy + v["sguardo_y"]
    r = 23
    o.append(f'<circle cx="{ix}" cy="{iy}" r="{r}" fill="url(#iride)"/>')
    for k in range(48):
        a = 2 * math.pi * k / 48 + rnd.uniform(-0.05, 0.05)
        r0 = rnd.uniform(6.5, 8)
        r1 = rnd.uniform(12, 16.5)
        o.append(f'<line x1="{ix + r0 * math.cos(a):.1f}" y1="{iy + r0 * math.sin(a):.1f}" '
                 f'x2="{ix + r1 * math.cos(a):.1f}" y2="{iy + r1 * math.sin(a):.1f}" '
                 f'stroke="{g(rnd.choice([90, 120, 200, 215]))}" stroke-width="0.7" opacity="0.6"/>')
    o.append(f'<circle cx="{ix}" cy="{iy}" r="{r}" fill="none" stroke="{g(40)}" stroke-width="2.2"/>')
    o.append(f'<circle cx="{ix}" cy="{iy}" r="{v["pupilla"]}" fill="{g(12)}"/>')
    # ombra della palpebra sull'occhio
    o.append(f'<path d="M {cx - w - 5},{cy - h - 6} L {cx + w + 5},{cy - h - 6} L {cx + w + 5},{cy - h * 0.25} '
             f'C {cx},{cy - h * 0.6} {cx},{cy - h * 0.6} {cx - w - 5},{cy - h * 0.25} Z" fill="{g(30)}" '
             f'opacity="0.45" filter="url(#b4)"/>')
    # angolo interno (caruncola) un po' piu' scuro e rosato-grigio
    o.append(f'<ellipse cx="{cx + ix_ * (w - 6)}" cy="{cy}" rx="8" ry="6" fill="{g(150)}" opacity="0.8" filter="url(#b2)"/>')
    # la sclera e' in ombra ai lati, non bianco pieno
    for lato in (-1, 1):
        o.append(f'<ellipse cx="{cx + lato * w * 0.8}" cy="{cy}" rx="{w * 0.35}" ry="{h}" fill="{g(120)}" opacity="0.35" filter="url(#b4)"/>')
    # riflesso
    o.append(f'<circle cx="{ix - 5}" cy="{iy - 6}" r="3.6" fill="#ffffff"/>')
    o.append(f'<circle cx="{ix + 6}" cy="{iy + 5}" r="1.4" fill="#ffffff" opacity="0.7"/>')
    o.append('</g>')
    # palpebra superiore (bordo scuro + piega)
    o.append(f'<path d="M {cx - w},{cy + 2} C {cx - w * 0.5},{cy - h} {cx + w * 0.5},{cy - h * 1.05} {cx + w},{cy - 2}" '
             f'fill="none" stroke="{g(18)}" stroke-width="{v["riga"]}" stroke-linecap="round"/>')
    if v["palpebra"]:
        # palpebra pesante che scende sull'occhio (sguardo magnetico)
        o.append(f'<path d="M {cx - w - 2},{cy + 1} C {cx - w * 0.5},{cy - h * 1.06} {cx + w * 0.5},{cy - h * 1.1} {cx + w + 2},{cy - 3} '
                 f'C {cx + w * 0.5},{cy - h * v["palpebra"]} {cx - w * 0.5},{cy - h * v["palpebra"]} {cx - w - 2},{cy + 1} Z" '
                 f'fill="{g(v["kohl"] + 20)}"/>')
        o.append(f'<path d="M {cx - w},{cy + 1} C {cx - w * 0.5},{cy - h * v["palpebra"]} {cx + w * 0.5},{cy - h * v["palpebra"]} {cx + w},{cy - 3}" '
                 f'fill="none" stroke="{g(10)}" stroke-width="3.5" stroke-linecap="round"/>')
    o.append(f'<path d="M {cx - w * 0.9},{cy - h - 8} C {cx - w * 0.3},{cy - h - 26} {cx + w * 0.4},{cy - h - 26} {cx + w * 0.95},{cy - h - 4}" '
             f'fill="none" stroke="{g(v["ombra"])}" stroke-width="3" opacity="0.5" filter="url(#b2)"/>')
    # ciglia superiori: una riga scura sfumata lungo il bordo, poi ciglia
    # corte e fitte che escono in fuori e si piegano verso l'alto.
    bordo = (f"M {cx - w},{cy + 2} C {cx - w * 0.5},{cy - h} {cx + w * 0.5},{cy - h * 1.05} {cx + w},{cy - 2}"
             if not v["palpebra"] else
             f"M {cx - w},{cy + 1} C {cx - w * 0.5},{cy - h * v['palpebra']} {cx + w * 0.5},{cy - h * v['palpebra']} {cx + w},{cy - 3}")
    o.append(f'<path d="{bordo}" fill="none" stroke="{g(10)}" stroke-width="6" opacity="0.55" filter="url(#b3)"/>')
    for k in range(60):
        t = 0.04 + 0.94 * k / 59
        if v["palpebra"]:
            p0 = (cx - w, cy + 1); p1 = (cx - w * 0.5, cy - h * v["palpebra"])
            p2 = (cx + w * 0.5, cy - h * v["palpebra"]); p3 = (cx + w, cy - 3)
        else:
            p0 = (cx - w, cy + 2); p1 = (cx - w * 0.5, cy - h); p2 = (cx + w * 0.5, cy - h * 1.05); p3 = (cx + w, cy - 2)
        x = (1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t ** 2 * p2[0] + t ** 3 * p3[0]
        y = (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t ** 2 * p2[1] + t ** 3 * p3[1]
        lung = v["ciglia"] * (0.45 + 0.75 * math.sin(math.pi * t) ** 0.6 + 0.35 * t) * rnd.uniform(0.75, 1.1)
        # verso l'esterno dell'occhio e in alto; piu' in fuori all'angolo esterno
        est = (t - 0.35) * 1.6
        dx, dy = est * 0.9, -0.55
        n = math.hypot(dx, dy)
        dx, dy = dx / n * lung, dy / n * lung
        o.append(f'<path d="M {x:.1f},{y:.1f} q {dx * 0.15:.1f},{dy * 0.9:.1f} {dx:.1f},{dy:.1f}" fill="none" '
                 f'stroke="{g(8)}" stroke-width="{rnd.uniform(0.9, 1.6):.2f}" stroke-linecap="round" opacity="0.9"/>')
    # ciglia inferiori, rade
    for k in range(10):
        t = 0.15 + 0.75 * k / 9
        x = cx - w + 2 * w * t
        y = cy + h * 0.62 * math.sin(math.pi * t) + 2
        o.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x + (t - 0.5) * 4:.1f}" y2="{y + v["ciglia"] * 0.35:.1f}" '
                 f'stroke="{g(30)}" stroke-width="0.9" opacity="0.8"/>')
    o.append(f'<path d="M {cx - w},{cy + 2} C {cx - w * 0.5},{cy + h * 0.8} {cx + w * 0.5},{cy + h * 0.75} {cx + w},{cy - 2}" '
             f'fill="none" stroke="{g(v["ombra"] - 40)}" stroke-width="1.4" opacity="0.6"/>')
    o.append('</g>')
    if v.get("senza_sopracciglia"):        # le disegna chi anima il volto
        return "\n".join(o)
    # sopracciglio: sottile, ad arco alto (matita anni '20)
    by = v["occhi_y"] - v["sopr_alto"]
    sop = (f"M {cx - s * 52},{by + 16} C {cx - s * 30},{by - v['sopr_arco']} {cx + s * 20},{by - v['sopr_arco'] - 2} "
           f"{cx + s * 62},{by + 12}")
    o.append(f'<path d="{sop}" fill="none" stroke="{g(70)}" stroke-width="4" opacity="0.5" filter="url(#b2)"/>')
    for k in range(70):
        t = k / 69
        p0 = (cx - s * 52, by + 16); p1 = (cx - s * 30, by - v["sopr_arco"])
        p2 = (cx + s * 20, by - v["sopr_arco"] - 2); p3 = (cx + s * 62, by + 12)
        x = (1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t ** 2 * p2[0] + t ** 3 * p3[0]
        y = (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t ** 2 * p2[1] + t ** 3 * p3[1]
        l = rnd.uniform(5, 9) * (1.2 - 0.6 * t)
        o.append(f'<line x1="{x - s * 2:.1f}" y1="{y + 1.5:.1f}" x2="{x + s * l:.1f}" y2="{y - l * 0.25:.1f}" '
                 f'stroke="{g(rnd.choice([30, 45, 60]))}" stroke-width="0.9" opacity="0.75"/>')
    return "\n".join(o)


VARIANTI = {
    "luminosa": dict(
        fondo1=150, fondo2=118, pelle=196, ombra=150, ombra_lati=0.38, zigomi=0.18, luce=0.9,
        orbita=170, orbita_op=0.35, occhi_y=470, apertura=22, sguardo_x=0, sguardo_y=-5, pupilla=6,
        kohl=120, kohl_op=0.30, kohl_sotto=0, palpebra=0, riga=2.6, ciglia=11, sclera=242,
        sopr_alto=46, sopr_arco=20, labbra=62, bocca_l=44, angoli=-1,
        cap_base=140, cap_alone=225, cap_scuro=120, cap_chiaro=250, cappotto=70, colletto=215,
        diffusione=0.55,
    ),
    "magnetica": dict(
        fondo1=40, fondo2=10, pelle=186, ombra=95, ombra_lati=0.65, zigomi=0.42, luce=1.0,
        orbita=70, orbita_op=0.55, occhi_y=474, apertura=21, sguardo_x=2, sguardo_y=-9, pupilla=5,
        kohl=28, kohl_op=0.8, kohl_sotto=0.45, palpebra=0.7, riga=3.4, ciglia=12, sclera=228,
        sopr_alto=42, sopr_arco=12, labbra=38, bocca_l=46, angoli=2,
        cap_base=115, cap_alone=180, cap_scuro=80, cap_chiaro=238, cappotto=45, colletto=200,
        diffusione=0.35,
    ),
}


def pannello(nome, seme):
    v = VARIANTI[nome]
    rnd = random.Random(seme)
    filtri = "".join(blur(f"b{n}", n * 0.5 if n > 2 else 1) for n in
                     (2, 3, 4, 5, 6, 8, 10, 14, 16, 20, 26, 30, 40))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}">
<defs>{filtri}
  <radialGradient id="fondo" cx="50%" cy="40%" r="75%">
    <stop offset="0%" stop-color="{g(v['fondo1'])}"/><stop offset="100%" stop-color="{g(v['fondo2'])}"/>
  </radialGradient>
  <radialGradient id="pelle" cx="50%" cy="45%" r="60%">
    <stop offset="0%" stop-color="{g(v['pelle'] + 12)}"/><stop offset="70%" stop-color="{g(v['pelle'])}"/>
    <stop offset="100%" stop-color="{g(v['pelle'] - 40)}"/>
  </radialGradient>
  <linearGradient id="colletto" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="{g(v['colletto'])}"/><stop offset="100%" stop-color="{g(v['colletto'] - 45)}"/>
  </linearGradient>
  <radialGradient id="iride" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{g(150)}"/><stop offset="55%" stop-color="{g(205)}"/>
    <stop offset="100%" stop-color="{g(120)}"/>
  </radialGradient>
</defs>
<rect width="{S}" height="{S}" fill="url(#fondo)"/>
{capelli(rnd, v, True)}
{viso(v)}
{naso(v)}
{bocca(v)}
{occhio(rnd, v, -1)}
{occhio(rnd, v, 1)}
{capelli(rnd, v, False)}
</svg>'''


def ritocca(png, diffusione, seme):
    im = Image.open(png).convert("L")
    a = np.asarray(im).astype(np.float32) / 255
    # diffusione morbida (filtro da ritratto anni '20): le luci si allargano
    luci = np.clip((a - 0.55) / 0.45, 0, 1)
    alone = np.asarray(Image.fromarray((luci * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(18))).astype(np.float32) / 255
    a = 1 - (1 - a) * (1 - alone * diffusione)
    # leggera morbidezza generale
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.3))).astype(np.float32) / 255
    # vignettatura
    h, w = a.shape
    y, x = np.mgrid[0:h, 0:w]
    r = np.sqrt(((x - w / 2) / (w / 2)) ** 2 + ((y - h * 0.42) / (h / 2)) ** 2)
    a = a * (1 - 0.35 * np.clip(r - 0.6, 0, 1))
    # grana della pellicola
    rng = np.random.default_rng(seme)
    grana = rng.normal(0, 0.035, a.shape).astype(np.float32)
    grana = np.asarray(Image.fromarray(((grana + 0.5) * 255).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))).astype(np.float32) / 255 - 0.5
    a = np.clip(a + grana * 0.9, 0, 1)
    return Image.fromarray((a * 255).astype(np.uint8))


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "ritratto.png"
    pezzi = []
    for i, nome in enumerate(("luminosa", "magnetica")):
        svg = f"/tmp/ritratto-{nome}.svg"
        with open(svg, "w") as f:
            f.write(pannello(nome, 7 + i))
        png = f"/tmp/ritratto-{nome}.png"
        subprocess.run(["rsvg-convert", "-w", str(S), "-h", str(S), svg, "-o", png], check=True)
        pezzi.append(ritocca(png, VARIANTI[nome]["diffusione"], 11 + i))
    tela = Image.new("L", (S * 2 + 12, S), 255)
    tela.paste(pezzi[0], (0, 0))
    tela.paste(pezzi[1], (S + 12, 0))
    tela.save(out)
    print(out)


if __name__ == "__main__":
    main()
