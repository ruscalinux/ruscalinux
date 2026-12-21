#!/usr/bin/env python3
# =============================================================================
# RuscaLinux — lo sfondo "Jolly"
#
#   python3 branding/generators/ruscalinux-wallpaper-jolly.py [cartella]
#
# Crea ruscalinux-wallpaper-jolly-3840x2160.png nella cartella indicata, o
# in quella corrente; lo lanciano anche ruscalinux-wallpaper-atelier-export.js
# (sfondi 2.xx.y) e ruscalinux-wallpaper-export.js (1.99.y), che
# preparano tutti gli sfondi della distribuzione insieme. In Impostazioni
# -> Aspetto compare come "RuscaLinux — Jolly", accanto alla coppia chiaro e
# scuro; non e' lo sfondo predefinito.
#
# La scena: una cameretta colorata vista di fronte, in prospettiva centrale.
# Un aeroplanino di carta, quello del marchio, fa un giro della morte davanti
# alla finestra; sul tappeto un trenino elettrico corre su un binario ovale,
# con lo sbuffo di vapore. Alla parete una mensola di libri, un quadretto
# con l'emblema di RuscaLinux e una ghirlanda di bandierine.
#
# Colori: muri, tappeto e quadretto nella famiglia prugna e rosa del marchio
# (specifiche, sezione 4.1); il resto (legno, cielo, trenino, libri) con
# colori vivaci, perche' e' un giocattolo.
#
# Serve: python3, librsvg2-bin (rsvg-convert). Il disegno e' su 1920x1080 e
# si esporta a 3840x2160. Niente casualita': esce sempre identico.
# =============================================================================
import base64
import math
import os
import subprocess
import sys
import tempfile

QUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(QUI, "..", ".."))
W, H = 1920, 1080

# --- Palette -----------------------------------------------------------------
PRUGNA_900 = "#2d0a1d"
PRUGNA_600 = "#7a2357"
PRUGNA_500 = "#8a2b5f"
ROSA_300 = "#f2a7c8"
ROSA_200 = "#f8d7e6"
ROSA_100 = "#f6e4ec"
ROSA_50 = "#fbf4f7"
CREMA = "#fff7f0"

ROSSO = "#e0464e"
BLU = "#3f7cc8"
GIALLO = "#f4c542"
VERDE = "#4daf7c"
ARANCIO = "#f08a3c"
AZZURRO = "#7cc4ec"

# --- Prospettiva -------------------------------------------------------------
# Punto di fuga e parete di fondo: i bordi della stanza vanno dal punto di
# fuga agli angoli della parete e proseguono fino ai bordi dello schermo.
VP = (960, 430)
FONDO = (330, 120, 1590, 700)          # x0, y0, x1, y1 della parete di fondo


def verso_bordo(px, py, x_bordo):
    """Il punto sulla retta da VP per (px, py) che ha x = x_bordo."""
    t = (x_bordo - VP[0]) / (px - VP[0])
    return x_bordo, VP[1] + (py - VP[1]) * t


def stanza():
    x0, y0, x1, y1 = FONDO
    _, sx_alto = verso_bordo(x0, y0, 0)
    _, sx_basso = verso_bordo(x0, y1, 0)
    _, dx_alto = verso_bordo(x1, y0, W)
    _, dx_basso = verso_bordo(x1, y1, W)
    # Soffitto, pareti, pavimento.
    soffitto = f"0,{sx_alto:.0f} {x0},{y0} {x1},{y0} {W},{dx_alto:.0f} {W},-400 0,-400"
    sinistra = f"0,{sx_alto:.0f} {x0},{y0} {x0},{y1} 0,{sx_basso:.0f}"
    destra = f"{W},{dx_alto:.0f} {x1},{y0} {x1},{y1} {W},{dx_basso:.0f}"
    pavimento = f"{x0},{y1} {x1},{y1} {W},{dx_basso:.0f} {W},{H} 0,{H} 0,{sx_basso:.0f}"

    # Assi del parquet: linee che convergono nel punto di fuga.
    assi = []
    for i in range(-14, 15):
        xb = 960 + i * 150
        t = (y1 - VP[1]) / (H - VP[1])
        xa = VP[0] + (xb - VP[0]) * t
        assi.append(f'<line x1="{xa:.1f}" y1="{y1}" x2="{xb:.1f}" y2="{H}" '
                    f'stroke="#b97a4e" stroke-opacity="0.35" stroke-width="1.6"/>')
    # Giunti trasversali, piu' fitti in lontananza.
    for k in range(1, 9):
        y = y1 + (H - y1) * (k / 9) ** 1.6
        assi.append(f'<line x1="0" y1="{y:.1f}" x2="{W}" y2="{y:.1f}" '
                    f'stroke="#b97a4e" stroke-opacity="0.18" stroke-width="1.2"/>')

    # Battiscopa sulla parete di fondo e sulle laterali.
    bs = 22
    _, sx_bs = verso_bordo(x0, y1 - bs, 0)
    _, dx_bs = verso_bordo(x1, y1 - bs, W)
    battiscopa = (
        f'<rect x="{x0}" y="{y1 - bs}" width="{x1 - x0}" height="{bs}" fill="{CREMA}"/>'
        f'<polygon points="0,{sx_bs:.0f} {x0},{y1 - bs} {x0},{y1} 0,{sx_basso:.0f}" fill="#f3e2d8"/>'
        f'<polygon points="{W},{dx_bs:.0f} {x1},{y1 - bs} {x1},{y1} {W},{dx_basso:.0f}" fill="#efd9cd"/>'
    )
    return f'''
<polygon points="{soffitto}" fill="url(#soffitto)"/>
<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="url(#muro)"/>
<polygon points="{sinistra}" fill="url(#muro_sx)"/>
<polygon points="{destra}" fill="url(#muro_dx)"/>
<polygon points="{pavimento}" fill="url(#legno)"/>
<clipPath id="solo_pavimento"><polygon points="{pavimento}"/></clipPath>
<g clip-path="url(#solo_pavimento)">{"".join(assi)}</g>
<!-- carta da parati: righe e pois appena accennati -->
<g opacity="0.55">{"".join(f'<rect x="{x}" y="{y0}" width="34" height="{y1 - y0}" fill="{ROSA_100}" opacity="0.45"/>' for x in range(x0 + 20, x1, 90))}</g>
<g>{"".join(f'<circle cx="{x + (45 if (y // 70) % 2 else 0)}" cy="{y}" r="3.2" fill="{CREMA}" opacity="0.7"/>' for y in range(y0 + 40, y1 - 40, 70) for x in range(x0 + 10, x1 - 20, 90))}</g>
{battiscopa}
<!-- ombra morbida negli angoli -->
<g filter="url(#morbido)" opacity="0.35">
  <line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}" stroke="{PRUGNA_600}" stroke-width="18"/>
  <line x1="{x1}" y1="{y0}" x2="{x1}" y2="{y1}" stroke="{PRUGNA_600}" stroke-width="18"/>
  <line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" stroke="{PRUGNA_900}" stroke-width="14"/>
  <line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y0}" stroke="{PRUGNA_600}" stroke-width="12"/>
</g>'''


# --- Finestra e luce -----------------------------------------------------------
def finestra():
    x, y, w, h = 430, 190, 380, 330
    nuvole = "".join(
        f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="#ffffff" opacity="0.9"/>'
        for cx, cy, rx, ry in [(510, 290, 52, 20), (545, 278, 40, 22), (700, 340, 60, 18),
                               (735, 330, 38, 20), (600, 420, 46, 14)])
    return f'''
<!-- luce che entra dalla finestra e cade sul pavimento -->
<polygon points="{x},{y + h} {x + w},{y + h} 1250,1080 520,1080" fill="url(#raggio)" opacity="0.55"/>
<rect x="{x - 14}" y="{y - 14}" width="{w + 28}" height="{h + 28}" rx="10" fill="{CREMA}"/>
<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#cielo)"/>
<circle cx="{x + w - 80}" cy="{y + 70}" r="34" fill="#ffe7a3"/>
<circle cx="{x + w - 80}" cy="{y + 70}" r="58" fill="#ffe7a3" opacity="0.35"/>
{nuvole}
<!-- colline lontane -->
<path d="M {x},{y + h - 60} C {x + 90},{y + h - 110} {x + 170},{y + h - 70} {x + 230},{y + h - 95}
         C {x + 290},{y + h - 118} {x + 340},{y + h - 80} {x + w},{y + h - 100} L {x + w},{y + h} L {x},{y + h} Z"
      fill="#9fd4a8"/>
<path d="M {x},{y + h - 30} C {x + 120},{y + h - 70} {x + 240},{y + h - 20} {x + w},{y + h - 50}
         L {x + w},{y + h} L {x},{y + h} Z" fill="#7cc293"/>
<!-- telaio -->
<rect x="{x + w / 2 - 6}" y="{y}" width="12" height="{h}" fill="{CREMA}"/>
<rect x="{x}" y="{y + h / 2 - 6}" width="{w}" height="12" fill="{CREMA}"/>
<rect x="{x - 26}" y="{y + h + 8}" width="{w + 52}" height="18" rx="4" fill="#f3e2d8"/>
<!-- tende -->
<path d="M {x - 60},{y - 40} C {x - 20},{y + 120} {x - 70},{y + 240} {x - 30},{y + h + 40}
         L {x - 85},{y + h + 40} C {x - 110},{y + 220} {x - 80},{y + 100} {x - 110},{y - 40} Z" fill="url(#tenda)"/>
<path d="M {x + w + 60},{y - 40} C {x + w + 20},{y + 120} {x + w + 70},{y + 240} {x + w + 30},{y + h + 40}
         L {x + w + 85},{y + h + 40} C {x + w + 110},{y + 220} {x + w + 80},{y + 100} {x + w + 110},{y - 40} Z" fill="url(#tenda)"/>
<rect x="{x - 130}" y="{y - 52}" width="{w + 260}" height="10" rx="5" fill="{PRUGNA_600}"/>'''


# --- Lampadario -----------------------------------------------------------------
def lampadario():
    return f'''
<line x1="960" y1="0" x2="960" y2="70" stroke="{PRUGNA_900}" stroke-opacity="0.5" stroke-width="3"/>
<ellipse cx="960" cy="118" rx="120" ry="40" fill="#fff3b0" opacity="0.30" filter="url(#morbido)"/>
<path d="M 920,70 L 1000,70 L 1040,112 L 880,112 Z" fill="{GIALLO}"/>
<path d="M 920,70 L 1000,70 L 1010,80 L 910,80 Z" fill="#ffffff" opacity="0.35"/>
<ellipse cx="960" cy="112" rx="80" ry="8" fill="#e0a92a"/>
<circle cx="960" cy="118" r="12" fill="#fff8dc"/>'''


# --- Ghirlanda di bandierine ----------------------------------------------------
def ghirlanda():
    colori = [ROSSO, GIALLO, BLU, VERDE, ARANCIO, ROSA_300, PRUGNA_500]
    x0, x1, y = 360, 1560, 150
    pezzi = [f'<path d="M {x0},{y} Q 960,{y + 90} {x1},{y}" fill="none" stroke="#c9a89a" stroke-width="2.5"/>']
    n = 15
    for i in range(n):
        t = (i + 0.5) / n
        # punto e tangente della curva quadratica
        px = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * 960 + t ** 2 * x1
        py = (1 - t) ** 2 * y + 2 * (1 - t) * t * (y + 90) + t ** 2 * y
        dy = 2 * (1 - t) * 90 - 2 * t * 90
        ang = math.degrees(math.atan2(dy, x1 - x0))
        c = colori[i % len(colori)]
        pezzi.append(f'<g transform="translate({px:.1f},{py:.1f}) rotate({ang:.1f})">'
                     f'<polygon points="-22,0 22,0 0,46" fill="{c}"/>'
                     f'<polygon points="0,0 22,0 0,46" fill="#000" opacity="0.08"/></g>')
    return "".join(pezzi)


# --- Mensola, libri, quadretto ---------------------------------------------------
def emblema():
    with open(os.path.join(REPO, "branding", "logos", "emblem-ruscalinux.svg"), "rb") as f:
        dati = base64.b64encode(f.read()).decode()
    return f"data:image/svg+xml;base64,{dati}"


def parete_destra():
    # Quadretto con l'emblema.
    qx, qy = 1330, 205
    quadro = f'''
<rect x="{qx}" y="{qy}" width="170" height="170" rx="6" fill="{PRUGNA_900}" opacity="0.18" transform="translate(6,8)"/>
<rect x="{qx}" y="{qy}" width="170" height="170" rx="6" fill="{CREMA}"/>
<rect x="{qx + 14}" y="{qy + 14}" width="142" height="142" fill="url(#quadro)"/>
<image href="{emblema()}" x="{qx + 25}" y="{qy + 25}" width="120" height="120"/>'''

    # Mensola con libri, una piantina e un mappamondo.
    mx, my, mw = 1250, 560, 290
    libri = []
    x = mx + 14
    for larg, alt, col, incl in [(22, 92, ROSSO, 0), (18, 80, GIALLO, 0), (26, 98, BLU, 0),
                                 (20, 86, VERDE, 0), (24, 70, ARANCIO, -14), (18, 90, PRUGNA_500, 0)]:
        if incl:
            libri.append(f'<rect x="{x + 8}" y="{my - alt}" width="{larg}" height="{alt}" rx="2" fill="{col}" '
                         f'transform="rotate({incl} {x + 8} {my})"/>')
            x += larg + 22
            continue
        libri.append(f'<rect x="{x}" y="{my - alt}" width="{larg}" height="{alt}" rx="2" fill="{col}"/>'
                     f'<rect x="{x + 4}" y="{my - alt + 12}" width="{larg - 8}" height="4" fill="{CREMA}" opacity="0.7"/>')
        x += larg + 3
    piantina = f'''
<path d="M {mx + 222},{my - 40} C {mx + 200},{my - 90} {mx + 210},{my - 110} {mx + 230},{my - 120}
         C {mx + 232},{my - 95} {mx + 236},{my - 70} {mx + 232},{my - 40} Z" fill="{VERDE}"/>
<path d="M {mx + 236},{my - 40} C {mx + 250},{my - 85} {mx + 268},{my - 100} {mx + 285},{my - 102}
         C {mx + 275},{my - 80} {mx + 258},{my - 60} {mx + 244},{my - 40} Z" fill="#3c9a69"/>
<path d="M {mx + 212},{my - 42} L {mx + 262},{my - 42} L {mx + 254},{my} L {mx + 220},{my} Z" fill="{ARANCIO}"/>'''
    return quadro + f'''
<rect x="{mx}" y="{my}" width="{mw}" height="14" rx="3" fill="#c98f61"/>
<rect x="{mx}" y="{my + 14}" width="{mw}" height="6" fill="{PRUGNA_900}" opacity="0.12"/>
{"".join(libri)}
{piantina}'''


# --- Tappeto e binario ----------------------------------------------------------
CX, CY, RX, RY = 960, 905, 560, 112      # ovale del binario


def tappeto():
    return f'''
<ellipse cx="{CX}" cy="{CY + 8}" rx="{RX + 150}" ry="{RY + 52}" fill="{PRUGNA_600}"/>
<ellipse cx="{CX}" cy="{CY + 8}" rx="{RX + 120}" ry="{RY + 40}" fill="none" stroke="{ROSA_300}" stroke-width="6"/>
<ellipse cx="{CX}" cy="{CY + 8}" rx="{RX + 100}" ry="{RY + 33}" fill="none" stroke="{CREMA}" stroke-width="3" stroke-dasharray="14 10"/>
<ellipse cx="{CX}" cy="{CY + 8}" rx="{RX - 140}" ry="{RY - 40}" fill="{PRUGNA_500}"/>'''


def plastico():
    """Dentro l'ovale, come in un plastico: una casetta, una stazione con
    la tettoia, alberelli e un semaforo."""
    def albero(x, y, k=1.0, c=VERDE):
        return (f'<ellipse cx="{x}" cy="{y + 2}" rx="{22 * k:.0f}" ry="{6 * k:.0f}" fill="{PRUGNA_900}" opacity="0.25"/>'
                f'<rect x="{x - 4 * k:.0f}" y="{y - 18 * k:.0f}" width="{8 * k:.0f}" height="{18 * k:.0f}" fill="#8a5a3c"/>'
                f'<polygon points="{x - 26 * k:.0f},{y - 14 * k:.0f} {x},{y - 74 * k:.0f} {x + 26 * k:.0f},{y - 14 * k:.0f}" fill="{c}"/>'
                f'<polygon points="{x},{y - 74 * k:.0f} {x + 26 * k:.0f},{y - 14 * k:.0f} {x + 4 * k:.0f},{y - 14 * k:.0f}" fill="#000" opacity="0.12"/>')
    casa = f'''
<g transform="translate(1180,880)">
  <ellipse cx="0" cy="4" rx="70" ry="10" fill="{PRUGNA_900}" opacity="0.25"/>
  <rect x="-52" y="-62" width="104" height="64" fill="{CREMA}"/>
  <rect x="-52" y="-62" width="30" height="64" fill="#000" opacity="0.06"/>
  <polygon points="-64,-58 0,-104 64,-58" fill="{ROSSO}"/>
  <polygon points="0,-104 64,-58 30,-58" fill="#000" opacity="0.12"/>
  <rect x="-12" y="-30" width="24" height="32" rx="3" fill="{PRUGNA_600}"/>
  <rect x="-42" y="-48" width="20" height="18" rx="2" fill="{AZZURRO}"/>
  <rect x="22" y="-48" width="20" height="18" rx="2" fill="{AZZURRO}"/>
</g>'''
    stazione = f'''
<g transform="translate(760,860)">
  <ellipse cx="0" cy="4" rx="96" ry="10" fill="{PRUGNA_900}" opacity="0.25"/>
  <rect x="-80" y="-8" width="160" height="10" rx="2" fill="#c9ced4"/>
  <rect x="-70" y="-58" width="6" height="52" fill="{PRUGNA_900}"/>
  <rect x="64" y="-58" width="6" height="52" fill="{PRUGNA_900}"/>
  <path d="M -92,-56 L 92,-56 L 80,-74 L -80,-74 Z" fill="{BLU}"/>
  <path d="M -92,-56 L 92,-56 L 92,-50 L -92,-50 Z" fill="{CREMA}"/>
  <rect x="-30" y="-46" width="60" height="16" rx="3" fill="{CREMA}"/>
  <text x="0" y="-34" font-family="DejaVu Sans, sans-serif" font-weight="bold" font-size="11"
        text-anchor="middle" fill="{PRUGNA_600}">RUSCA</text>
</g>'''
    semaforo = f'''
<g transform="translate(1390,880)">
  <rect x="-3" y="-70" width="6" height="70" fill="{PRUGNA_900}"/>
  <rect x="-12" y="-104" width="24" height="44" rx="6" fill="{PRUGNA_900}"/>
  <circle cx="0" cy="-92" r="7" fill="#5a2a3e"/>
  <circle cx="0" cy="-72" r="7" fill="#58e08a"/>
  <circle cx="0" cy="-72" r="14" fill="#58e08a" opacity="0.25"/>
</g>'''
    alberi = (albero(560, 880, 0.9) + albero(610, 892, 0.7, "#3c9a69") + albero(1010, 856, 0.8)
              + albero(1300, 866, 0.75, "#3c9a69") + albero(1335, 880, 0.6))
    return alberi + stazione + casa + semaforo


def binario():
    traversine = []
    n = 72
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        x_in, y_in = CX + (RX - 18) * c, CY + (RY - 8) * s
        x_out, y_out = CX + (RX + 18) * c, CY + (RY + 8) * s
        davanti = s > 0
        traversine.append(f'<line x1="{x_in:.1f}" y1="{y_in:.1f}" x2="{x_out:.1f}" y2="{y_out:.1f}" '
                          f'stroke="#8a5a3c" stroke-width="{7 if davanti else 5}" stroke-linecap="round"/>')
    return f'''
{"".join(traversine)}
<ellipse cx="{CX}" cy="{CY}" rx="{RX - 10}" ry="{RY - 5}" fill="none" stroke="#9aa3ad" stroke-width="4"/>
<ellipse cx="{CX}" cy="{CY}" rx="{RX + 10}" ry="{RY + 5}" fill="none" stroke="#9aa3ad" stroke-width="4"/>
<ellipse cx="{CX}" cy="{CY - 1.5}" rx="{RX + 10}" ry="{RY + 5}" fill="none" stroke="#e6ebf0" stroke-width="1.4"/>'''


# --- Trenino ----------------------------------------------------------------------
def ruota(x, y, r, col=PRUGNA_900):
    return (f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col}"/>'
            f'<circle cx="{x}" cy="{y}" r="{r * 0.55:.1f}" fill="{GIALLO}"/>'
            f'<circle cx="{x}" cy="{y}" r="{r * 0.18:.1f}" fill="{col}"/>')


def locomotiva():
    # Disegnata con le ruote appoggiate su y = 0, muso verso destra.
    return f'''
<rect x="-6" y="-14" width="200" height="10" rx="3" fill="{PRUGNA_900}"/>
<rect x="0" y="-118" width="70" height="104" rx="8" fill="{BLU}"/>
<rect x="-6" y="-128" width="82" height="16" rx="5" fill="{PRUGNA_900}"/>
<rect x="12" y="-100" width="44" height="34" rx="5" fill="{AZZURRO}"/>
<rect x="12" y="-100" width="44" height="10" rx="4" fill="#ffffff" opacity="0.5"/>
<rect x="66" y="-74" width="120" height="60" rx="26" fill="{ROSSO}"/>
<rect x="66" y="-74" width="120" height="16" rx="8" fill="#ffffff" opacity="0.18"/>
<rect x="96" y="-74" width="10" height="60" fill="{GIALLO}"/>
<rect x="136" y="-74" width="10" height="60" fill="{GIALLO}"/>
<rect x="150" y="-118" width="24" height="46" rx="4" fill="{PRUGNA_900}"/>
<rect x="144" y="-126" width="36" height="12" rx="5" fill="{PRUGNA_900}"/>
<circle cx="112" cy="-84" r="11" fill="{GIALLO}"/>
<circle cx="186" cy="-44" r="9" fill="#fff4c2"/>
<path d="M 186,-24 L 206,-2 L 186,-2 Z" fill="{PRUGNA_900}"/>
{ruota(32, -6, 22)}{ruota(108, -2, 16)}{ruota(156, -2, 16)}
<line x1="32" y1="-6" x2="156" y2="-2" stroke="#c9ced4" stroke-width="5" stroke-linecap="round"/>'''


def vagone(colore, carico):
    return f'''
<rect x="-4" y="-14" width="128" height="10" rx="3" fill="{PRUGNA_900}"/>
<rect x="0" y="-70" width="120" height="56" rx="8" fill="{colore}"/>
<rect x="0" y="-70" width="120" height="12" rx="6" fill="#ffffff" opacity="0.22"/>
<rect x="10" y="-58" width="100" height="34" rx="5" fill="#000000" opacity="0.08"/>
{carico}
{ruota(26, -2, 16)}{ruota(94, -2, 16)}
<rect x="-26" y="-22" width="26" height="6" rx="3" fill="#c9ced4"/>'''


def trenino():
    # Il trenino corre sul tratto davanti dell'ovale, verso destra: li' il
    # binario e' quasi orizzontale. Ogni pezzo segue la pendenza del binario.
    pezzi = [
        (0.62, locomotiva(), 1.0, -100),
        (0.505, vagone(GIALLO, f'<rect x="18" y="-104" width="38" height="38" rx="4" fill="{ROSSO}"/>'
                               f'<rect x="62" y="-96" width="34" height="30" rx="4" fill="{BLU}"/>'
                               f'<polygon points="30,-104 44,-128 58,-104" fill="{VERDE}"/>'), 1.0, -60),
        (0.395, vagone(VERDE, f'<circle cx="40" cy="-84" r="18" fill="{ROSA_300}"/>'
                              f'<circle cx="78" cy="-86" r="20" fill="{ARANCIO}"/>'
                              f'<circle cx="60" cy="-100" r="16" fill="{AZZURRO}"/>'), 1.0, -60),
    ]
    out = []
    for t, disegno, scala, centro in pezzi:
        a = math.pi * (1 - t)                       # 0 a destra, pi a sinistra, sotto
        x, y = CX + RX * math.cos(a), CY + RY * math.sin(a)
        dx, dy = -RX * math.sin(a), RY * math.cos(a)
        ang = math.degrees(math.atan2(-dy, -dx))     # verso di marcia: destra
        out.append(f'<g transform="translate({x:.1f},{y:.1f}) rotate({ang:.1f}) scale({scala})">'
                   f'<g transform="translate({centro},0)">{disegno}</g></g>')
    # Ordine: dal pezzo piu' lontano al piu' vicino (vagoni dietro).
    ombra = (f'<ellipse cx="{CX + 20}" cy="{CY + RY + 6}" rx="300" ry="16" fill="{PRUGNA_900}" '
             f'opacity="0.35" filter="url(#morbido)"/>')
    # Sbuffi di vapore dal camino della locomotiva.
    # Il camino sta a 62 px dal centro della locomotiva, 126 px sopra le
    # ruote: il vapore sale e resta indietro, perche' il treno corre.
    a = math.pi * (1 - 0.62)
    lx, ly = CX + RX * math.cos(a) + 62, CY + RY * math.sin(a) - 126
    sbuffi = "".join(
        f'<circle cx="{lx - 10 - i * 52:.0f}" cy="{ly - 24 - i * 34:.0f}" r="{16 + i * 9}" '
        f'fill="#ffffff" opacity="{0.85 - i * 0.17:.2f}"/>' for i in range(5))
    return ombra + "".join(reversed(out)) + f'<g filter="url(#vapore)">{sbuffi}</g>'


# --- Giocattoli sparsi --------------------------------------------------------------
def giocattoli():
    def cubo(x, y, s, c, lettera):
        return (f'<g transform="translate({x},{y})">'
                f'<polygon points="0,0 {s},0 {s},{s} 0,{s}" fill="{c}"/>'
                f'<polygon points="0,0 {s * 0.35:.0f},{-s * 0.25:.0f} {s * 1.35:.0f},{-s * 0.25:.0f} {s},0" fill="#ffffff" opacity="0.35"/>'
                f'<polygon points="{s},0 {s * 1.35:.0f},{-s * 0.25:.0f} {s * 1.35:.0f},{s * 0.75:.0f} {s},{s}" fill="#000" opacity="0.15"/>'
                f'<text x="{s / 2}" y="{s * 0.72:.0f}" font-family="DejaVu Sans, sans-serif" font-weight="bold" '
                f'font-size="{s * 0.6:.0f}" text-anchor="middle" fill="{CREMA}">{lettera}</text></g>')
    palla = f'''
<g transform="translate(1660,960)">
  <ellipse cx="6" cy="58" rx="62" ry="12" fill="{PRUGNA_900}" opacity="0.25" filter="url(#morbido)"/>
  <circle r="58" fill="{ROSSO}"/>
  <path d="M -58,0 A 58,58 0 0 0 58,0 Z" fill="{GIALLO}"/>
  <path d="M -20,-55 C 10,-20 10,20 -20,55 L 10,57 C 36,20 36,-20 10,-57 Z" fill="{BLU}"/>
  <circle cx="-20" cy="-24" r="14" fill="#ffffff" opacity="0.35"/>
</g>'''
    return (cubo(170, 960, 64, BLU, "R") + cubo(240, 980, 58, GIALLO, "L")
            + cubo(205, 915, 52, ROSSO, "!") + palla)


# --- L'aeroplanino ------------------------------------------------------------------
def aeroplanino():
    # La scia fa un giro della morte davanti alla finestra e poi punta a
    # destra, verso l'alto: come negli altri sfondi, un volo che sale.
    scia = ("M 90,640 C 330,610 560,560 760,470 C 900,405 960,300 900,250 "
            "C 835,196 760,262 800,340 C 850,440 1000,420 1080,385")
    # L'aereo: stessa geometria del marchio (due falde, coda e piega).
    aereo = f'''
<g transform="translate(1135,355) rotate(-26) scale(2.5) translate(-39,-22)">
  <polygon points="0,0 78,22 0,44 11,22" fill="#ffffff" stroke="{PRUGNA_600}" stroke-opacity="0.55"
           stroke-width="0.9" stroke-linejoin="round"/>
  <polygon points="78,22 0,44 11,22" fill="{ROSA_300}" stroke="{PRUGNA_600}" stroke-opacity="0.55"
           stroke-width="0.9" stroke-linejoin="round"/>
  <polygon points="0,44 11,22 6,33" fill="{PRUGNA_500}" opacity="0.8"/>
  <line x1="0" y1="0" x2="11" y2="22" stroke="{PRUGNA_600}" stroke-opacity="0.45" stroke-width="0.8"/>
  <line x1="11" y1="22" x2="78" y2="22" stroke="{PRUGNA_600}" stroke-opacity="0.35" stroke-width="0.6"/>
</g>'''
    ombra = (f'<ellipse cx="1120" cy="790" rx="100" ry="12" fill="{PRUGNA_900}" opacity="0.16" '
             f'filter="url(#morbido)"/>')
    return f'''
{ombra}
<path d="{scia}" fill="none" stroke="#ffffff" stroke-width="5" stroke-linecap="round"
      stroke-dasharray="2 16" opacity="0.95"/>
<path d="{scia}" fill="none" stroke="url(#scia)" stroke-width="16" stroke-linecap="round" opacity="0.35"
      filter="url(#morbido)"/>
<g filter="url(#ombra_aereo)">{aereo}</g>
<!-- scintille -->
{"".join(f'<path d="M {x},{y - s} L {x + s * 0.3:.1f},{y - s * 0.3:.1f} L {x + s},{y} L {x + s * 0.3:.1f},{y + s * 0.3:.1f} L {x},{y + s} L {x - s * 0.3:.1f},{y + s * 0.3:.1f} L {x - s},{y} L {x - s * 0.3:.1f},{y - s * 0.3:.1f} Z" fill="{GIALLO}"/>'
          for x, y, s in [(1240, 270, 14), (1275, 335, 9), (1195, 240, 8), (930, 215, 10)])}'''


# --- Tutto insieme --------------------------------------------------------------------
def svg():
    return f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<defs>
  <linearGradient id="muro" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="{ROSA_200}"/><stop offset="100%" stop-color="#f3c3d8"/>
  </linearGradient>
  <linearGradient id="muro_sx" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0%" stop-color="#e7a9c6"/><stop offset="100%" stop-color="#efbcd3"/>
  </linearGradient>
  <linearGradient id="muro_dx" x1="1" y1="0" x2="0" y2="0">
    <stop offset="0%" stop-color="#e09cbd"/><stop offset="100%" stop-color="#ebb3cc"/>
  </linearGradient>
  <linearGradient id="soffitto" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="{ROSA_100}"/><stop offset="100%" stop-color="{ROSA_50}"/>
  </linearGradient>
  <linearGradient id="legno" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="#e8b98d"/><stop offset="100%" stop-color="#d49a6a"/>
  </linearGradient>
  <linearGradient id="cielo" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="#8ccbf0"/><stop offset="70%" stop-color="#cfe9f7"/>
    <stop offset="100%" stop-color="{ROSA_200}"/>
  </linearGradient>
  <linearGradient id="tenda" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0%" stop-color="{PRUGNA_500}"/><stop offset="100%" stop-color="{PRUGNA_600}"/>
  </linearGradient>
  <linearGradient id="raggio" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="#fff6cf" stop-opacity="0.9"/>
    <stop offset="100%" stop-color="#fff6cf" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="quadro" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0%" stop-color="{PRUGNA_500}"/><stop offset="100%" stop-color="{PRUGNA_900}"/>
  </linearGradient>
  <linearGradient id="scia" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
    <stop offset="100%" stop-color="#ffffff" stop-opacity="1"/>
  </linearGradient>
  <radialGradient id="vignetta" cx="50%" cy="48%" r="75%">
    <stop offset="65%" stop-color="{PRUGNA_900}" stop-opacity="0"/>
    <stop offset="100%" stop-color="{PRUGNA_900}" stop-opacity="0.35"/>
  </radialGradient>
  <filter id="morbido" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="8"/></filter>
  <filter id="vapore" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3"/></filter>
  <filter id="ombra_aereo" x="-30%" y="-30%" width="160%" height="180%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="6"/>
    <feOffset dx="6" dy="14" result="o"/>
    <feFlood flood-color="{PRUGNA_900}" flood-opacity="0.30"/>
    <feComposite in2="o" operator="in" result="ombra"/>
    <feMerge><feMergeNode in="ombra"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
</defs>
{stanza()}
{finestra()}
{lampadario()}
{ghirlanda()}
{parete_destra()}
{tappeto()}
{binario()}
{plastico()}
{trenino()}
{giocattoli()}
{aeroplanino()}
<rect width="{W}" height="{H}" fill="url(#vignetta)"/>
</svg>'''


def main():
    cartella = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.getcwd()
    os.makedirs(cartella, exist_ok=True)
    png = os.path.join(cartella, "ruscalinux-wallpaper-jolly-3840x2160.png")
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False, encoding="utf-8") as f:
        f.write(svg())
    try:
        subprocess.run(["rsvg-convert", "-w", "3840", "-h", "2160", "-o", png, f.name], check=True)
    finally:
        os.unlink(f.name)
    print("==> " + png)


if __name__ == "__main__":
    main()
