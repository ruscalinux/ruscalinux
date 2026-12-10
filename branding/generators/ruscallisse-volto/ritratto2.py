#!/usr/bin/env python3
# Secondo ritratto originale: viso tondo, copricapo a raggiera art deco,
# cuffia di rete, ornamenti alle tempie, blusa arricciata con paillettes.
# Tono seppia, come una foto di scena degli anni '20. Riusa le funzioni di
# ritratto.py (occhi, naso, bocca, volumi del viso).
import importlib.util
import os
import math
import random
import subprocess
import sys

import numpy as np
from PIL import Image

spec = importlib.util.spec_from_file_location("r", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ritratto.py"))
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)
g, S = r.g, r.S

# Viso piu' tondo: guance piene, mento corto e morbido.
r.VISO = ("M 500,262 C 376,262 304,334 303,440 C 302,540 328,622 386,686 "
          "C 426,732 466,756 500,758 C 534,756 574,732 614,686 C 672,622 698,540 697,440 "
          "C 696,334 624,262 500,262 Z")

V = dict(
    fondo1=88, fondo2=40, pelle=200, ombra=120, ombra_lati=0.42, zigomi=0.12, luce=0.95,
    orbita=95, orbita_op=0.45, occhi_y=478, apertura=25, sguardo_x=0, sguardo_y=-1, pupilla=5.5,
    kohl=40, kohl_op=0.62, kohl_sotto=0.55, palpebra=0, riga=3.2, ciglia=10, sclera=236,
    sopr_alto=50, sopr_arco=14, labbra=70, bocca_l=40, angoli=-2,
    cap_base=140, cap_alone=200, cap_scuro=90, cap_chiaro=235, cappotto=60, colletto=200,
    diffusione=0.5, senza_busto=True,
)

# --- Proporzioni dalla foto di riferimento --------------------------------
# Le misure del copricapo vengono dalla foto (735x687 px), riportate alle
# coordinate di questo disegno con la stessa scala del viso: occhi a y 300
# nella foto = y 478 qui, distanza occhi-mento 147 px = 280 px qui.
K = 280 / 147                      # 1,905


def D(px, py):
    """Un punto della foto (centro del viso a x 360) nel disegno."""
    return 500 + (px - 360) * K, 478 + (py - 300) * K


# Cuffia: un'ellisse alta (nella foto centro (360, 265), semiassi 122 e 172),
# tagliata in basso. Scende fino all'altezza degli occhi ai lati e copre la
# fronte fin quasi alle sopracciglia.
CUF_C = D(360, 265)
CUF_RX, CUF_RY = 124 * K, 158 * K
CUF_ANG = math.radians(103)      # dalla cima agli angoli in basso
# Raggiera: una mezzaluna orizzontale (nella foto: ellisse esterna con centro
# (360, 262), semiassi 305 e 257; le punte basse arrivano a y 358).
RAG_C = D(360, 262)
RAG_RX, RAG_RY = 305 * K, 257 * K
RAG_ANG = math.radians(112)
CX, CY = RAG_C                     # per chi usa ancora il "centro" della raggiera


def _ellisse(c, rx, ry, th):
    """th = 0 in cima, positivo verso destra."""
    return c[0] + rx * math.sin(th), c[1] - ry * math.cos(th)


def raggi(n=110):
    """I raggi: dalla cuffia (ellisse interna) alla mezzaluna esterna, con
    lo stesso parametro, cosi' in basso sono quasi orizzontali come nella
    foto. Ritorna (x0, y0, x1, y1, u) con u da -1 (sinistra) a 1 (destra)."""
    out = []
    for i in range(n):
        u = -1 + 2 * i / (n - 1)
        x0, y0 = _ellisse(CUF_C, CUF_RX - 18, CUF_RY - 18, u * CUF_ANG)
        x1, y1 = _ellisse(RAG_C, RAG_RX, RAG_RY, u * RAG_ANG)
        out.append((x0, y0, x1, y1, u))
    return out


def raggiera(rnd):
    o = []

    def tono(u, alto):
        return 175 + 45 * (-u * 0.4 + alto * 0.6)

    def un_raggio(x0, y0, x1, y1, base, larg, perla):
        o.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{g(base - 70)}" '
                 f'stroke-width="{larg + 4}" stroke-linecap="round" opacity="0.6"/>')
        o.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{g(base)}" '
                 f'stroke-width="{larg}" stroke-linecap="round"/>')
        lung = math.hypot(x1 - x0, y1 - y0)
        k = max(int(lung / 10), 1)
        for j in range(k):
            t = (j + 0.5) / k
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{perla}" fill="{g(base + 25)}"/>')
            o.append(f'<circle cx="{x - 1.2:.1f}" cy="{y - 1.2:.1f}" r="1.3" fill="#ffffff" '
                     f'opacity="{0.5 + 0.5 * rnd.random():.2f}"/>')

    # raggi corti fra un raggio e l'altro, vicino alla cuffia: la parte
    # fitta del copricapo
    for (x0, y0, x1, y1, u) in raggi(231)[1::2]:
        alto = math.cos(u * RAG_ANG)
        f = 0.30 + 0.15 * ((int((u + 1) * 500) * 37) % 11) / 10
        un_raggio(x0, y0, x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, tono(u, alto) - 8, 9, 2.6)
    # raggi pieni e fitti, come le stecche perlinate della foto
    for i, (x0, y0, x1, y1, u) in enumerate(raggi(116)):
        alto = math.cos(u * RAG_ANG)
        base = tono(u, alto) + (6 if i % 2 else -6)
        # punte appena irregolari, come le stecche vere
        f = 1 - 0.035 * ((i * 7) % 5) / 4
        x1, y1 = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
        un_raggio(x0, y0, x1, y1, base, 11, 3.3)
        o.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="7.5" fill="{g(base + 30)}"/>')
    return "\n".join(o)


def _forma_cuffia():
    sx, sy = _ellisse(CUF_C, CUF_RX, CUF_RY, -CUF_ANG)
    dx, dy = _ellisse(CUF_C, CUF_RX, CUF_RY, CUF_ANG)
    # il bordo sulla fronte: al centro poco sopra le sopracciglia, ai lati
    # scende ripido verso le tempie, cosi' le sopracciglia restano scoperte
    fronte = D(360, 259)[1]
    bordo = ((sx, sy), (sx + 30, sy - 75), (500 - 150, fronte), (500, fronte))
    bordo2 = ((500, fronte), (500 + 150, fronte), (dx - 30, dy - 75), (dx, dy))
    forma = (f"M {sx:.1f},{sy:.1f} A {CUF_RX:.1f} {CUF_RY:.1f} 0 1 1 {dx:.1f},{dy:.1f} "
             f"C {bordo2[2][0]:.1f},{bordo2[2][1]:.1f} {bordo2[1][0]:.1f},{bordo2[1][1]:.1f} 500,{fronte:.1f} "
             f"C {bordo[2][0]:.1f},{bordo[2][1]:.1f} {bordo[1][0]:.1f},{bordo[1][1]:.1f} {sx:.1f},{sy:.1f} Z")
    return forma, _bezier(*bordo, n=40) + _bezier(*bordo2, n=40)[1:]


def cuffia(rnd):
    # Cuffia di rete aderente: copre la testa fino alle sopracciglia.
    forma, bordo = _forma_cuffia()
    o = [f'<path d="{forma}" fill="url(#cuffia)"/>',
         f'<path d="{forma}" fill="url(#rete)" opacity="0.75"/>']
    # motivo ricamato a ventaglio, al centro
    cx, cy = 500, CUF_C[1] - 40
    for k in range(11):
        a = math.radians(-90 + (k - 5) * 17)
        x1, y1 = cx + 150 * math.cos(a), cy + 30 + 120 * math.sin(a)
        o.append(f'<path d="M {cx},{cy + 40} Q {(cx + x1) / 2 + 14:.1f},{(cy + 40 + y1) / 2 - 10:.1f} {x1:.1f},{y1:.1f}" '
                 f'fill="none" stroke="{g(215)}" stroke-width="2.4" opacity="0.7"/>')
        o.append(f'<ellipse cx="{x1:.1f}" cy="{y1:.1f}" rx="8" ry="13" fill="{g(220)}" opacity="0.7" '
                 f'transform="rotate({math.degrees(a) + 90:.0f} {x1:.1f} {y1:.1f})"/>')
    # ombra del bordo sulla fronte, poi il bordo di perline
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in bordo)
    o.append(f'<polyline points="{pts}" fill="none" stroke="{g(40)}" stroke-width="12" opacity="0.35" '
             f'filter="url(#b6)" transform="translate(0,10)"/>')
    for x, y in bordo[::1]:
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.4" fill="{g(225)}"/>')
        o.append(f'<circle cx="{x - 1.3:.1f}" cy="{y - 1.3:.1f}" r="1.5" fill="#ffffff"/>')
    return "\n".join(o)


def orecchie(v):
    """Le orecchie, dietro al bordo del viso: fra l'altezza degli occhi e
    quella del naso. Elice, antelice, conca in ombra e lobo."""
    o = []
    for s in (-1, 1):
        o.append(f'<g transform="translate(500,0) scale({s},1) translate(-500,0)">')
        # il lobo si richiude sulla mascella, dentro il bordo del viso
        forma = ("M 318,466 C 292,450 266,462 263,496 C 260,530 268,556 278,576 "
                 "C 287,594 296,610 310,618 C 324,626 340,630 354,632 L 340,520 Z")
        o.append(f'<path d="{forma}" fill="url(#orecchio)"/>')
        # bordo dell'elice, illuminato
        o.append(f'<path d="M 312,470 C 292,458 271,468 268,498 C 266,530 273,555 283,574 C 291,590 299,602 311,608" fill="none" '
                 f'stroke="#ffffff" stroke-width="3" opacity="{v["luce"] * 0.35}" filter="url(#b2)"/>')
        # piega interna (antelice) e conca in ombra
        o.append(f'<path d="M 304,480 C 288,478 280,492 281,512 C 282,534 290,550 298,560" fill="none" '
                 f'stroke="{g(v["ombra"] - 10)}" stroke-width="5" opacity="0.6" filter="url(#b2)"/>')
        o.append(f'<ellipse cx="300" cy="530" rx="11" ry="22" fill="{g(v["ombra"] - 30)}" opacity="0.6" filter="url(#b4)"/>')
        # trago
        o.append(f'<ellipse cx="311" cy="540" rx="5" ry="9" fill="{g(v["pelle"] - 25)}" opacity="0.8" filter="url(#b2)"/>')
        # lobo, un po' piu' chiaro
        # sotto il lobo, il bordo gira in ombra; dove il lobo incontra la
        # guancia, una piega sottile che segue il contorno del viso
        # dietro, verso il viso, l'orecchio e' un po' in ombra
        o.append(f'<path d="M 325,470 C 322,520 326,580 344,628" fill="none" stroke="{g(v["ombra"])}" '
                 f'stroke-width="16" opacity="0.35" filter="url(#b8)"/>')
        o.append(f'<path d="M 279,578 C 288,598 298,612 312,620 C 326,627 340,630 352,632" fill="none" '
                 f'stroke="{g(v["ombra"] - 20)}" stroke-width="5" opacity="0.4" filter="url(#b3)"/>')

        o.append(f'<ellipse cx="303" cy="596" rx="14" ry="10" fill="#ffffff" opacity="{v["luce"] * 0.12}" filter="url(#b6)"/>')
        o.append('</g>')
    return "\n".join(o)


# Gioielli alle tempie, in fondo alle due fasce della cuffia che coprono le
# orecchie (nella foto le orecchie non si vedono). Centro e punto basso, per
# chi ci appende qualcosa (gli aeroplanini della versione RuscaLinux).
ORN_DX, ORN_Y = 171, 583
ORN_BASSO = ORN_Y + 43


def fasce():
    """Le due fasce della cuffia che scendono sulle orecchie, fino ai gioielli."""
    o = []
    for s in (-1, 1):
        o.append(f'<g transform="translate(500,0) scale({s},1) translate(-500,0)">')
        # una fascia che segue il contorno del viso e si stringe verso il
        # gioiello, con la punta arrotondata
        d = ("M 262,452 C 262,496 284,526 314,544 C 322,549 334,549 339,541 "
             "C 342,536 338,530 334,526 C 318,506 310,486 310,462 Z")
        o.append(f'<path d="{d}" fill="{g(40)}" opacity="0.35" filter="url(#b6)" transform="translate(4,6)"/>')
        o.append(f'<path d="{d}" fill="url(#cuffia)"/><path d="{d}" fill="url(#rete)" opacity="0.75"/>')
        o.append(f'<path d="M 262,452 C 262,496 284,526 314,544" fill="none" stroke="{g(225)}" stroke-width="3" opacity="0.7"/>')
        o.append('</g>')
    return "\n".join(o)


def ornamenti():
    """I gioielli a goccia in fondo alle fasce della cuffia."""
    o = []
    for s in (-1, 1):
        x, y = 500 + s * ORN_DX, ORN_Y
        o.append(f'<g transform="translate({x},{y}) scale({s * 1.2},1.2)">'
                 f'<ellipse cx="2" cy="4" rx="20" ry="34" fill="{g(40)}" opacity="0.35" filter="url(#b4)"/>'
                 f'<path d="M 0,-34 C 22,-30 24,20 0,36 C -16,24 -18,-10 0,-34 Z" fill="{g(205)}"/>'
                 f'<path d="M 0,-26 C 14,-20 15,16 0,26 C -8,16 -9,-8 0,-26 Z" fill="{g(150)}"/>'
                 + "".join(f'<circle cx="{11 * math.cos(a):.1f}" cy="{26 * math.sin(a):.1f}" r="2.4" fill="#ffffff" opacity="0.8"/>'
                           for a in [math.radians(d) for d in range(-80, 260, 30)])
                 + '</g>')
    return "\n".join(o)


def _bezier(p0, p1, p2, p3, n=40):
    return [((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t ** 2 * p2[0] + t ** 3 * p3[0],
             (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t ** 2 * p2[1] + t ** 3 * p3[1])
            for t in [k / (n - 1) for k in range(n)]]


# La scollatura del vestito: dalla spalla sinistra, giu' fino al centro del
# petto, e su fino alla spalla destra. Le spalle sono coperte (maniche corte).
# Inquadratura come la foto di riferimento: la figura e' disegnata in
# coordinate "grandi" (viso come prima) e poi rimpicciolita, cosi' fra le
# spalle e il bordo resta lo spazio del fondo. Occhi a y 440, distanza
# occhi-mento come nella foto riportata a 1000 px di larghezza.
SCALA = 0.714
TRASFORMA = f"translate(500,440) scale({SCALA}) translate(-500,-478)"

# Le spalle seguono le proporzioni della foto di riferimento, riportata
# alla scala di questo viso (occhi e mento allineati): spalle che scendono
# morbide, senza il ripiano orizzontale, e arrivano al bordo verso y 940.
SCOLLO = [((-20, 958), (8, 904), (50, 874), (96, 856)),
          ((96, 856), (140, 836), (190, 824), (238, 818)),
          ((238, 818), (292, 846), (398, 944), (500, 952)),
          ((500, 952), (602, 944), (708, 846), (762, 818)),
          ((762, 818), (810, 824), (860, 836), (904, 856)),
          ((904, 856), (950, 874), (992, 904), (1020, 958))]
LINEA_SCOLLO = [p for c in SCOLLO for p in _bezier(*c)]


def sul_vestito(x, y):
    """True se (x, y) sta sul vestito (sotto la linea della scollatura)."""
    xs = [p[0] for p in LINEA_SCOLLO]
    ys = [p[1] for p in LINEA_SCOLLO]
    if y >= 1320:
        return False
    # le braccia: il bordo esterno scende dalla spalla (0,945) a (-55,1320)
    bordo = -55 * min(max((y - 945) / 375, 0), 1) ** 0.6
    if x < bordo + 4 or x > 1000 - bordo - 4:
        return False
    if 0 <= x <= 1000:
        return y > float(np.interp(x, xs, ys)) + 6
    return y > 945


def busto_pelle(v):
    """Collo, spalle e petto: un pezzo solo di pelle, con i volumi."""
    o = []
    # Collo piu' largo e piu' corto, che si apre subito nelle spalle, come
    # nella foto di riferimento; le spalle scendono fino al bordo.
    forma = ("M 396,690 C 397,758 375,792 302,806 C 232,816 152,838 96,862 "
             "C 52,880 12,906 -16,960 C -38,1000 -50,1040 -54,1090 L -58,1320 L 1058,1320 L 1054,1090 "
             "C 1050,1040 1038,1000 1016,960 "
             "C 988,906 948,880 904,862 C 848,838 768,816 698,806 "
             "C 625,792 603,758 604,690 Z")
    o.append(f'<path d="{forma}" fill="url(#pelle_busto)"/>')
    o.append(f'<clipPath id="cb"><path d="{forma}"/></clipPath><g clip-path="url(#cb)">')
    # ombra sotto il mento e ai lati del collo
    o.append(f'<ellipse cx="500" cy="772" rx="120" ry="34" fill="{g(v["ombra"])}" opacity="0.55" filter="url(#b14)"/>')
    for s in (-1, 1):
        o.append(f'<path d="M {500 + s * 98},690 C {500 + s * 102},760 {500 + s * 112},800 {500 + s * 130},830" '
                 f'fill="none" stroke="{g(v["ombra"])}" stroke-width="26" opacity="0.35" filter="url(#b14)"/>')
        # muscolo del collo, dall'orecchio alla fossetta
        o.append(f'<path d="M {500 + s * 85},720 C {500 + s * 70},780 {500 + s * 40},825 {500 + s * 16},846" '
                 f'fill="none" stroke="{g(v["ombra"])}" stroke-width="10" opacity="0.18" filter="url(#b8)"/>')
        # clavicole: una luce sopra, un'ombra sotto
        # (a S leggera: scendono appena dalla fossetta, poi salgono verso la spalla)
        o.append(f'<path d="M {500 + s * 22},856 C {500 + s * 62},864 {500 + s * 125},858 {500 + s * 215},842" '
                 f'fill="none" stroke="#ffffff" stroke-width="6" opacity="{v["luce"] * 0.22}" filter="url(#b5)"/>')
        o.append(f'<path d="M {500 + s * 24},866 C {500 + s * 64},875 {500 + s * 128},869 {500 + s * 212},853" '
                 f'fill="none" stroke="{g(v["ombra"])}" stroke-width="9" opacity="0.18" filter="url(#b6)"/>')
        # spalle: luce in alto, ombra verso le braccia
        o.append(f'<ellipse cx="{500 + s * 340}" cy="830" rx="90" ry="22" fill="#ffffff" '
                 f'opacity="{v["luce"] * 0.22}" filter="url(#b14)"/>')
        o.append(f'<ellipse cx="{500 + s * 450}" cy="960" rx="70" ry="90" fill="{g(v["ombra"])}" '
                 f'opacity="0.4" filter="url(#b20)"/>')
    # fossetta fra le clavicole
    o.append(f'<ellipse cx="500" cy="852" rx="14" ry="8" fill="{g(v["ombra"])}" opacity="0.25" filter="url(#b5)"/>')
    # luce al centro del collo e del petto, ombra che scende verso il basso
    o.append(f'<ellipse cx="500" cy="905" rx="120" ry="45" fill="#ffffff" opacity="{v["luce"] * 0.25}" filter="url(#b20)"/>')
    o.append(f'<rect x="-60" y="960" width="1120" height="360" fill="{g(v["ombra"])}" opacity="0.2" filter="url(#b14)"/>')
    o.append('</g>')
    return "\n".join(o)


def blusa(rnd):
    """Il vestito: maniche corte sulle spalle, scollatura arrotondata con
    un bordo di perline, perline in fili verticali e paillettes."""
    o = []
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in LINEA_SCOLLO)
    # con le maniche: il vestito copre spalle e braccia fino in basso
    forma = (f"M -58,1320 L -55,1090 C -51,1035 -40,995 -22,962 L {pts} "
             f"L 1022,962 C 1040,995 1051,1035 1055,1090 L 1058,1320 Z")
    o.append(f'<path d="{forma}" fill="url(#stoffa)"/>')
    o.append(f'<clipPath id="cvest"><path d="{forma}"/></clipPath><g clip-path="url(#cvest)">')
    # volumi: spalle arrotondate, ombra sotto le braccia, piega al centro
    for s in (-1, 1):
        o.append(f'<ellipse cx="{500 + s * 360}" cy="858" rx="110" ry="34" fill="#ffffff" opacity="0.30" filter="url(#b14)"/>')
        o.append(f'<path d="M {500 + s * 420},900 C {500 + s * 440},1000 {500 + s * 450},1150 {500 + s * 455},1320" '
                 f'fill="none" stroke="{g(80)}" stroke-width="40" opacity="0.35" filter="url(#b20)"/>')
        o.append(f'<path d="M {500 + s * 250},880 C {500 + s * 240},980 {500 + s * 225},1150 {500 + s * 215},1320" '
                 f'fill="none" stroke="{g(95)}" stroke-width="14" opacity="0.25" filter="url(#b10)"/>')
    # drappeggio: pieghe morbide che partono dalla scollatura e si aprono
    xs_ = [p[0] for p in LINEA_SCOLLO]
    ys_ = [p[1] for p in LINEA_SCOLLO]
    for k in range(16):
        x0 = 80 + k * 56
        y0 = float(np.interp(x0, xs_, ys_)) + 8
        x1 = x0 + (x0 - 500) * 0.9           # le pieghe si aprono a ventaglio
        col, op = (g(235), 0.22) if k % 2 else (g(90), 0.18)
        o.append(f'<path d="M {x0:.1f},{y0:.1f} C {x0:.1f},{y0 + 60:.1f} {x1:.1f},{y0 + 140:.1f} {x1:.1f},1330" '
                 f'fill="none" stroke="{col}" stroke-width="{rnd.uniform(12, 22):.1f}" opacity="{op}" filter="url(#b14)"/>')
    # ricamo art deco sotto il bordo: piccoli ventagli di perline, come la
    # raggiera del copricapo
    lung = 0
    prec = LINEA_SCOLLO[0]
    passi = []
    for p_ in LINEA_SCOLLO[1:]:
        lung += math.hypot(p_[0] - prec[0], p_[1] - prec[1])
        passi.append((lung, p_, prec))
        prec = p_
    passo = 40
    for d in range(20, int(lung), passo):
        for L, p_, q_ in passi:
            if L >= d:
                break
        tx, ty = p_[0] - q_[0], p_[1] - q_[1]
        n_ = math.hypot(tx, ty) or 1
        nx, ny = -ty / n_, tx / n_          # verso il basso, dentro il vestito
        if ny < 0:
            nx, ny = -nx, -ny
        cx_, cy_ = p_[0] + nx * 16, p_[1] + ny * 16
        ang = math.atan2(ny, nx)
        for j in range(5):
            a_ = ang + (j - 2) * 0.32
            ex, ey = cx_ + 16 * math.cos(a_), cy_ + 16 * math.sin(a_)
            o.append(f'<line x1="{cx_:.1f}" y1="{cy_:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{g(225)}" '
                     f'stroke-width="1.6" opacity="0.85"/>'
                     f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="2.2" fill="{g(240)}"/>')
    # paillettes sparse
    for _ in range(1200):
        x = rnd.uniform(-60, 1060)
        y = rnd.uniform(850, 1320)
        if not sul_vestito(x, y):
            continue
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rnd.uniform(0.8, 2.2):.1f}" fill="#ffffff" '
                 f'opacity="{rnd.uniform(0.25, 0.9):.2f}"/>')
    o.append('</g>')
    # bordo della scollatura: una fascia chiara e due file di perline
    o.append(f'<polyline points="{pts}" fill="none" stroke="{g(80)}" stroke-width="6" opacity="0.35" '
             f'filter="url(#b3)" transform="translate(0,-3)"/>')
    o.append(f'<polyline points="{pts}" fill="none" stroke="{g(215)}" stroke-width="12"/>')
    for i, (x, y) in enumerate(LINEA_SCOLLO[::2]):
        o.append(f'<circle cx="{x:.1f}" cy="{y - 2:.1f}" r="3.4" fill="{g(240)}"/>'
                 f'<circle cx="{x - 1:.1f}" cy="{y - 3:.1f}" r="1.2" fill="#ffffff"/>')
        if i % 2 == 0:
            o.append(f'<circle cx="{x:.1f}" cy="{y + 9:.1f}" r="2.4" fill="{g(230)}"/>')
    return "\n".join(o)


def svg():
    rnd = random.Random(23)
    v = V
    filtri = "".join(r.blur(f"b{n}", n * 0.5 if n > 2 else 1) for n in
                     (2, 3, 4, 5, 6, 8, 10, 14, 16, 20, 26, 30, 40))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}">
<defs>{filtri}
  <radialGradient id="fondo" cx="50%" cy="38%" r="75%">
    <stop offset="0%" stop-color="{g(v['fondo1'])}"/><stop offset="100%" stop-color="{g(v['fondo2'])}"/>
  </radialGradient>
  <radialGradient id="pelle" cx="50%" cy="45%" r="60%">
    <stop offset="0%" stop-color="{g(v['pelle'] + 14)}"/><stop offset="70%" stop-color="{g(v['pelle'])}"/>
    <stop offset="100%" stop-color="{g(v['pelle'] - 40)}"/>
  </radialGradient>
  <linearGradient id="colletto" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="{g(v['colletto'])}"/><stop offset="100%" stop-color="{g(v['colletto'] - 45)}"/>
  </linearGradient>
  <radialGradient id="iride" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{g(140)}"/><stop offset="55%" stop-color="{g(200)}"/>
    <stop offset="100%" stop-color="{g(110)}"/>
  </radialGradient>
  <linearGradient id="pelle_busto" x1="0" y1="0" x2="0" y2="1" gradientUnits="userSpaceOnUse"
                  gradientTransform="translate(0,680) scale(1,320)">
    <stop offset="0%" stop-color="{g(v['pelle'] - 20)}"/><stop offset="45%" stop-color="{g(v['pelle'] + 4)}"/>
    <stop offset="100%" stop-color="{g(v['pelle'] - 18)}"/>
  </linearGradient>
  <linearGradient id="orecchio" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0%" stop-color="{g(v['pelle'] - 45)}"/><stop offset="100%" stop-color="{g(v['pelle'] - 10)}"/>
  </linearGradient>
  <radialGradient id="cuffia" cx="42%" cy="30%" r="70%">
    <stop offset="0%" stop-color="{g(175)}"/><stop offset="100%" stop-color="{g(85)}"/>
  </radialGradient>
  <pattern id="rete" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
    <path d="M 0,0 L 14,0 M 0,0 L 0,14" stroke="{g(215)}" stroke-width="1.3" fill="none"/>
    <circle cx="0" cy="0" r="1.6" fill="{g(235)}"/>
  </pattern>
  <linearGradient id="stoffa" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="{g(190)}"/><stop offset="100%" stop-color="{g(150)}"/>
  </linearGradient>
</defs>
<rect width="{S}" height="{S}" fill="url(#fondo)"/>
<ellipse cx="500" cy="330" rx="470" ry="300" fill="{g(200)}" opacity="0.18" filter="url(#b40)"/>
<g transform="{TRASFORMA}">
{raggiera(rnd)}
{busto_pelle(v)}
{r.viso(v)}
{blusa(rnd)}
{r.naso(v)}
{r.bocca(v)}
{r.occhio(rnd, v, -1)}
{r.occhio(rnd, v, 1)}
{cuffia(rnd)}
{fasce()}
{ornamenti()}
</g>
</svg>'''


def seppia(im):
    a = np.asarray(im.convert("L")).astype(np.float32) / 255
    # dal nero caldo al bianco crema, come una stampa all'albumina
    scuro = np.array([38, 28, 22], np.float32)
    medio = np.array([150, 128, 108], np.float32)
    chiaro = np.array([246, 238, 225], np.float32)
    a3 = a[..., None]
    rgb = np.where(a3 < 0.5, scuro + (medio - scuro) * (a3 / 0.5), medio + (chiaro - medio) * ((a3 - 0.5) / 0.5))
    return Image.fromarray(rgb.clip(0, 255).astype(np.uint8), "RGB")


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "ritratto2.png"
    lato = int(sys.argv[2]) if len(sys.argv) > 2 else S
    with open("/tmp/ritratto2.svg", "w") as f:
        f.write(svg())
    subprocess.run(["rsvg-convert", "-w", str(lato), "-h", str(lato), "/tmp/ritratto2.svg",
                    "-o", "/tmp/ritratto2-grezzo.png"], check=True)
    im = r.ritocca("/tmp/ritratto2-grezzo.png", V["diffusione"], 31)
    seppia(im).save(out)
    print(out)


if __name__ == "__main__":
    main()
