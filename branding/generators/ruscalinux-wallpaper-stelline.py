#!/usr/bin/env python3
# =============================================================================
# RuscaLinux — lo sfondo "Stelline"
#
#   python3 branding/generators/ruscalinux-wallpaper-stelline.py [cartella]
#
# Crea ruscalinux-wallpaper-stelline-3840x2160.png nella cartella indicata, o
# in quella corrente; lo lanciano anche ruscalinux-wallpaper-atelier-export.js
# (sfondi 2.xx.y) e ruscalinux-wallpaper-export.js (1.99.y), che
# preparano tutti gli sfondi della distribuzione insieme. In Impostazioni
# -> Aspetto compare come "RuscaLinux — Stelline", accanto alle coppie
# chiaro e scuro e a "Jolly"; non e' lo sfondo predefinito.
#
# La scena: un cielo di sera nella famiglia prugna del marchio, con un
# banco di nuvole rosa in basso. L'aeroplanino di carta, quello del marchio,
# sale verso destra lasciando una scia a puntini, in mezzo a stelline gialle
# che sorridono: chi strizza l'occhio, chi ride, chi ha le guance rosse.
# Sullo sfondo, tanti puntini di stelle lontane.
#
# Colori: cielo, nuvole e aeroplanino nella famiglia prugna e rosa del
# marchio (specifiche, sezione 4.1); le stelline in giallo caldo, perche' e'
# uno sfondo da guardare con un sorriso, come "Jolly".
#
# Serve: python3, librsvg2-bin (rsvg-convert). Il disegno e' su 1920x1080 e
# si esporta a 3840x2160. Niente casualita' vera: i puntini vengono da un
# generatore con un seme fisso, quindi esce sempre identico.
# =============================================================================
import math
import os
import subprocess
import sys
import tempfile

W, H = 1920, 1080

# --- Palette -----------------------------------------------------------------
PRUGNA_900 = "#2d0a1d"
PRUGNA_800 = "#45112e"
PRUGNA_600 = "#7a2357"
PRUGNA_500 = "#8a2b5f"
ROSA_300 = "#f2a7c8"
ROSA_200 = "#f8d7e6"
CREMA = "#fff7f0"

ORO_CHIARO = "#ffe59a"
ORO = "#ffc94d"
ORO_BORDO = "#e9a92e"
GUANCE = "#ff8fb8"


# --- Numeri pseudo-casuali con seme fisso ------------------------------------
def lcg(seme):
    x = seme
    while True:
        x = (1103515245 * x + 12345) % 2147483648
        yield x / 2147483648


# --- Il cielo ---------------------------------------------------------------------
def cielo():
    return f'''
<rect width="{W}" height="{H}" fill="url(#sera)"/>
<ellipse cx="1180" cy="430" rx="820" ry="520" fill="url(#bagliore)"/>'''


def stelle_lontane():
    r = lcg(4526880)
    punti = []
    for _ in range(170):
        x, y = next(r) * W, next(r) * H * 0.82
        raggio = 0.8 + next(r) * 1.9
        op = 0.25 + next(r) * 0.6
        punti.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{raggio:.2f}" fill="{CREMA}" '
                     f'opacity="{op:.2f}"/>')
    return "\n".join(punti)


def nuvole():
    # un banco morbido in basso, in due strati di rosa
    dietro = [(160, 1010, 320, 120), (560, 1040, 360, 120), (1000, 1020, 380, 130),
              (1450, 1040, 380, 120), (1840, 1000, 300, 130)]
    davanti = [(320, 1090, 360, 110), (820, 1100, 420, 110), (1300, 1095, 400, 110),
               (1760, 1090, 340, 110)]
    out = [f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{PRUGNA_500}" opacity="0.55" '
           f'filter="url(#nuvola)"/>' for x, y, rx, ry in dietro]
    out += [f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{ROSA_300}" opacity="0.40" '
            f'filter="url(#nuvola)"/>' for x, y, rx, ry in davanti]
    return "\n".join(out)


# --- Una stellina che sorride -----------------------------------------------------
def punte(r_est, r_int, n=5):
    pts = []
    for i in range(2 * n):
        r = r_est if i % 2 == 0 else r_int
        a = -math.pi / 2 + i * math.pi / n
        pts.append(f"{r * math.cos(a):.2f},{r * math.sin(a):.2f}")
    return " ".join(pts)


def stellina(x, y, s, ruota=0, viso="sorriso"):
    """Una stella a cinque punte, arrotondata, con un viso. s è il raggio
    esterno in pixel del disegno a 1920x1080."""
    corpo = punte(s, s * 0.52)
    occhio = s * 0.10
    ex, ey = s * 0.22, -s * 0.05
    if viso == "occhiolino":
        occhi = (f'<ellipse cx="{-ex:.1f}" cy="{ey:.1f}" rx="{occhio:.1f}" ry="{occhio * 1.25:.1f}" '
                 f'fill="{PRUGNA_900}"/>'
                 f'<path d="M {ex - occhio * 1.3:.1f},{ey:.1f} Q {ex:.1f},{ey - occhio * 1.6:.1f} '
                 f'{ex + occhio * 1.3:.1f},{ey:.1f}" fill="none" stroke="{PRUGNA_900}" '
                 f'stroke-width="{s * 0.045:.1f}" stroke-linecap="round"/>')
    elif viso == "felice":
        # occhi chiusi dalla contentezza: due archetti
        occhi = "".join(
            f'<path d="M {cx - occhio * 1.3:.1f},{ey + occhio * 0.4:.1f} Q {cx:.1f},'
            f'{ey - occhio * 1.4:.1f} {cx + occhio * 1.3:.1f},{ey + occhio * 0.4:.1f}" fill="none" '
            f'stroke="{PRUGNA_900}" stroke-width="{s * 0.045:.1f}" stroke-linecap="round"/>'
            for cx in (-ex, ex))
    else:
        occhi = "".join(
            f'<ellipse cx="{cx:.1f}" cy="{ey:.1f}" rx="{occhio:.1f}" ry="{occhio * 1.25:.1f}" '
            f'fill="{PRUGNA_900}"/><circle cx="{cx + occhio * 0.35:.1f}" cy="{ey - occhio * 0.45:.1f}" '
            f'r="{occhio * 0.38:.1f}" fill="#ffffff"/>'
            for cx in (-ex, ex))
    if viso == "risata":
        bocca = (f'<path d="M {-s * 0.15:.1f},{s * 0.09:.1f} Q 0,{s * 0.34:.1f} {s * 0.15:.1f},'
                 f'{s * 0.09:.1f} Z" fill="{PRUGNA_900}"/>'
                 f'<path d="M {-s * 0.07:.1f},{s * 0.20:.1f} Q 0,{s * 0.27:.1f} {s * 0.07:.1f},'
                 f'{s * 0.20:.1f}" fill="{GUANCE}" opacity="0.9"/>')
    else:
        bocca = (f'<path d="M {-s * 0.16:.1f},{s * 0.11:.1f} Q 0,{s * 0.30:.1f} {s * 0.16:.1f},'
                 f'{s * 0.11:.1f}" fill="none" stroke="{PRUGNA_900}" stroke-width="{s * 0.05:.1f}" '
                 f'stroke-linecap="round"/>')
    guance = "".join(f'<ellipse cx="{cx:.1f}" cy="{s * 0.10:.1f}" rx="{s * 0.075:.1f}" '
                     f'ry="{s * 0.05:.1f}" fill="{GUANCE}" opacity="0.55"/>'
                     for cx in (-s * 0.30, s * 0.30))
    luce = (f'<path d="M {-s * 0.10:.1f},{-s * 0.62:.1f} Q {-s * 0.04:.1f},{-s * 0.74:.1f} '
            f'{s * 0.02:.1f},{-s * 0.62:.1f}" fill="none" stroke="#ffffff" '
            f'stroke-width="{s * 0.05:.1f}" stroke-linecap="round" opacity="0.7"/>')
    return f'''
<g transform="translate({x},{y}) rotate({ruota})" filter="url(#alone)">
  <polygon points="{corpo}" fill="url(#oro)" stroke="{ORO_BORDO}" stroke-width="{s * 0.16:.1f}"
           stroke-linejoin="round"/>
  <polygon points="{corpo}" fill="url(#oro)" stroke="url(#oro)" stroke-width="{s * 0.10:.1f}"
           stroke-linejoin="round"/>
  {luce}
  {guance}
  {occhi}
  {bocca}
</g>'''


STELLINE = [
    # x, y, raggio, rotazione, viso
    (250, 300, 46, -12, "sorriso"),
    (520, 170, 30, 8, "occhiolino"),
    (700, 420, 58, 6, "felice"),
    (930, 210, 36, -6, "sorriso"),
    (1010, 560, 40, 14, "risata"),
    (1560, 230, 44, 10, "occhiolino"),
    (1720, 520, 62, -8, "sorriso"),
    (1420, 640, 32, -14, "felice"),
    (390, 640, 38, 12, "risata"),
    (1830, 170, 26, 0, "felice"),
    (150, 760, 28, -6, "occhiolino"),
]


def stelline():
    return "\n".join(stellina(*s) for s in STELLINE)


# --- L'aeroplanino ------------------------------------------------------------------
def aeroplanino():
    # La scia parte in basso a sinistra, passa fra le stelline con una
    # morbida onda e sale verso l'aereo: come negli altri sfondi, un volo che sale.
    scia = ("M -40,900 C 220,860 420,760 560,560 C 660,420 820,330 980,380 "
            "C 1120,425 1140,520 1260,480 C 1330,455 1360,410 1395,380")
    # L'aereo: stessa geometria del marchio (due falde, coda e piega).
    aereo = f'''
<g transform="translate(1440,350) rotate(-22) scale(2.9) translate(-39,-22)">
  <polygon points="0,0 78,22 0,44 11,22" fill="#ffffff" stroke="{PRUGNA_600}" stroke-opacity="0.55"
           stroke-width="0.9" stroke-linejoin="round"/>
  <polygon points="78,22 0,44 11,22" fill="{ROSA_300}" stroke="{PRUGNA_600}" stroke-opacity="0.55"
           stroke-width="0.9" stroke-linejoin="round"/>
  <polygon points="0,44 11,22 6,33" fill="{PRUGNA_500}" opacity="0.8"/>
  <line x1="0" y1="0" x2="11" y2="22" stroke="{PRUGNA_600}" stroke-opacity="0.45" stroke-width="0.8"/>
  <line x1="11" y1="22" x2="78" y2="22" stroke="{PRUGNA_600}" stroke-opacity="0.35" stroke-width="0.6"/>
</g>'''
    scintille = "".join(
        f'<path d="M {x},{y - s} L {x + s * 0.3:.1f},{y - s * 0.3:.1f} L {x + s},{y} '
        f'L {x + s * 0.3:.1f},{y + s * 0.3:.1f} L {x},{y + s} L {x - s * 0.3:.1f},{y + s * 0.3:.1f} '
        f'L {x - s},{y} L {x - s * 0.3:.1f},{y - s * 0.3:.1f} Z" fill="{CREMA}" opacity="{o}"/>'
        for x, y, s, o in [(1560, 330, 13, 0.95), (1600, 395, 8, 0.8), (1505, 280, 9, 0.85),
                           (1310, 430, 7, 0.7), (1180, 470, 6, 0.6)])
    return f'''
<path d="{scia}" fill="none" stroke="url(#scia)" stroke-width="22" stroke-linecap="round"
      opacity="0.30" filter="url(#morbido)"/>
<path d="{scia}" fill="none" stroke="{CREMA}" stroke-width="5" stroke-linecap="round"
      stroke-dasharray="2 16" opacity="0.9"/>
<g filter="url(#ombra_aereo)">{aereo}</g>
{scintille}'''


# --- Tutto insieme --------------------------------------------------------------------
def svg():
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<defs>
  <linearGradient id="sera" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="{PRUGNA_900}"/>
    <stop offset="55%" stop-color="{PRUGNA_800}"/>
    <stop offset="100%" stop-color="{PRUGNA_600}"/>
  </linearGradient>
  <radialGradient id="bagliore" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{ROSA_300}" stop-opacity="0.28"/>
    <stop offset="100%" stop-color="{ROSA_300}" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="oro" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="{ORO_CHIARO}"/><stop offset="100%" stop-color="{ORO}"/>
  </linearGradient>
  <linearGradient id="scia" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0%" stop-color="{ROSA_200}" stop-opacity="0"/>
    <stop offset="100%" stop-color="{ROSA_200}" stop-opacity="1"/>
  </linearGradient>
  <radialGradient id="vignetta" cx="50%" cy="45%" r="75%">
    <stop offset="60%" stop-color="{PRUGNA_900}" stop-opacity="0"/>
    <stop offset="100%" stop-color="{PRUGNA_900}" stop-opacity="0.45"/>
  </radialGradient>
  <filter id="morbido" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="9"/></filter>
  <filter id="nuvola" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="28"/></filter>
  <filter id="alone" x="-60%" y="-60%" width="220%" height="220%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="10"/>
    <feFlood flood-color="{ORO_CHIARO}" flood-opacity="0.45"/>
    <feComposite operator="in" in2="SourceAlpha" result="g0"/>
    <feGaussianBlur in="g0" stdDeviation="10" result="alone"/>
    <feMerge><feMergeNode in="alone"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <filter id="ombra_aereo" x="-30%" y="-30%" width="160%" height="180%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="6"/>
    <feOffset dx="6" dy="14" result="o"/>
    <feFlood flood-color="{PRUGNA_900}" flood-opacity="0.45"/>
    <feComposite in2="o" operator="in" result="ombra"/>
    <feMerge><feMergeNode in="ombra"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
</defs>
{cielo()}
{stelle_lontane()}
{nuvole()}
{aeroplanino()}
{stelline()}
<rect width="{W}" height="{H}" fill="url(#vignetta)"/>
</svg>'''


def main():
    cartella = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.getcwd()
    os.makedirs(cartella, exist_ok=True)
    png = os.path.join(cartella, "ruscalinux-wallpaper-stelline-3840x2160.png")
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False, encoding="utf-8") as f:
        f.write(svg())
    try:
        subprocess.run(["rsvg-convert", "-w", "3840", "-h", "2160", "-o", png, f.name], check=True)
    finally:
        os.unlink(f.name)
    print("==> " + png)


if __name__ == "__main__":
    main()
