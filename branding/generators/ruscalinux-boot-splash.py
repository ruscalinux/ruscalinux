#!/usr/bin/env python3
# =============================================================================
# RuscaLinux — le immagini della schermata di avvio (Plymouth)
#
#   python3 branding/generators/ruscalinux-boot-splash.py [cartella]
#
# Crea in local/plymouth/ (o nella cartella indicata) le immagini del tema
# Plymouth "ruscalinux", che steps/30-custom.sh copia nella build:
#
#   wordmark.png   la scritta "ruscalinux" in Syne ExtraBold, color crema
#   plane.png      l'aeroplanino di carta del marchio, inclinato in salita
#   star-1.png     tre stelline che sorridono, quelle dello sfondo
#   star-2.png     "Stelline" (ruscalinux-wallpaper-stelline.py)
#   star-3.png
#   bar-track.png  la barra: un pixel di larghezza, il colore del binario
#   bar-fill.png   e quello della scia (Plymouth non sa disegnare un
#                  rettangolo pieno: lo script allunga queste due immagini)
#   preview.png    anteprima a 1920x1080 con la barra all'85% (solo per
#                  controllo: non va nella build)
#
# Le immagini sono disegnate al doppio della grandezza che hanno su uno
# schermo 1920x1080: lo script di Plymouth le riduce secondo la larghezza
# dello schermo, così restano nitide anche su un 4K.
#
# L'idea: su un fondo prugna (gli stessi colori del menu di GRUB) la scritta
# del marchio; sotto, una barra sottile rosa che fa da scia all'aeroplanino;
# mentre l'aeroplanino avanza, al suo passaggio si accendono le stelline.
#
# Serve: python3-pil, librsvg2-bin (rsvg-convert).
# Font: Syne da branding/fonts/DM_Sans,Syne.zip (OFL).
# =============================================================================
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import zipfile

from PIL import Image, ImageDraw, ImageFont

QUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(QUI, "..", ".."))

SCALA = 2                     # le immagini sono il doppio di quelle a 1080p
WORDMARK_PT = 100             # corpo della scritta a 1080p: larga come la barra (43%)
STAR_PX = 60                  # stelline a 1080p
PLANE_PX = (45, 28)           # aeroplanino a 1080p, prima dell'inclinazione
PLANE_TILT = 8                # gradi, in salita

CREMA = (0xff, 0xf7, 0xf0, 255)
PRUGNA_900 = (0x2d, 0x0a, 0x1d)
PRUGNA_TOP_BAR = (0x45, 0x11, 0x2e)
BINARIO = (0x5c, 0x1a, 0x40, 255)
ROSA_300 = (0xf2, 0xa7, 0xc8, 255)

AEREO_SVG = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="-6 -6 90 56" width="90" height="56">
<polygon points="0,0 78,22 0,44 11,22" fill="#ffffff" stroke="#7a2357" stroke-opacity="0.55"
         stroke-width="0.9" stroke-linejoin="round"/>
<polygon points="78,22 0,44 11,22" fill="#f2a7c8" stroke="#7a2357" stroke-opacity="0.55"
         stroke-width="0.9" stroke-linejoin="round"/>
<polygon points="0,44 11,22 6,33" fill="#8a2b5f" opacity="0.8"/>
<line x1="11" y1="22" x2="78" y2="22" stroke="#7a2357" stroke-opacity="0.35" stroke-width="0.6"/>
</svg>'''

STELLINA_DEFS = '''<defs>
  <linearGradient id="oro" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="#ffe59a"/><stop offset="100%" stop-color="#ffc94d"/>
  </linearGradient>
  <filter id="alone" x="-60%" y="-60%" width="220%" height="220%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="6"/>
    <feFlood flood-color="#ffe59a" flood-opacity="0.5"/>
    <feComposite operator="in" in2="SourceAlpha" result="g0"/>
    <feGaussianBlur in="g0" stdDeviation="6" result="a"/>
    <feMerge><feMergeNode in="a"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
</defs>'''


def svg_png(svg, w, h):
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False, encoding="utf-8") as f:
        f.write(svg)
    try:
        out = subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), f.name],
                             check=True, capture_output=True).stdout
    finally:
        os.unlink(f.name)
    return Image.open(io.BytesIO(out)).convert("RGBA")


def stelline_mod():
    spec = importlib.util.spec_from_file_location(
        "stelline", os.path.join(QUI, "ruscalinux-wallpaper-stelline.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def syne(size):
    with zipfile.ZipFile(os.path.join(REPO, "branding", "fonts", "DM_Sans,Syne.zip")) as z:
        data = z.read("Syne/static/Syne-ExtraBold.ttf")
    return ImageFont.truetype(io.BytesIO(data), size)


def wordmark():
    font = syne(WORDMARK_PT * SCALA)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    x0, y0, x1, y1 = probe.textbbox((0, 0), "ruscalinux", font=font)
    pad = 4 * SCALA
    im = Image.new("RGBA", (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad - x0, pad - y0), "ruscalinux", font=font, fill=CREMA)
    return im


def plane():
    w, h = PLANE_PX
    im = svg_png(AEREO_SVG, w * SCALA, h * SCALA)
    return im.rotate(PLANE_TILT, resample=Image.BICUBIC, expand=True)


def stars():
    st = stelline_mod()
    out = []
    for viso in ("sorriso", "occhiolino", "felice"):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-80 -80 160 160" '
               f'width="160" height="160">{STELLINA_DEFS}{st.stellina(0, 0, 50, 0, viso)}</svg>')
        out.append(svg_png(svg, STAR_PX * SCALA, STAR_PX * SCALA))
    return out


def preview(word, pl, st):
    """La schermata a 1920x1080 con la barra all'85%, come la disegna lo
    script di Plymouth (stesse proporzioni)."""
    W, H = 1920, 1080
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(round(PRUGNA_900[i] + (PRUGNA_TOP_BAR[i] - PRUGNA_900[i]) * t)
                                            for i in range(3)))
    im = im.convert("RGBA")
    half = lambda img: img.resize((img.width // SCALA, img.height // SCALA), Image.LANCZOS)  # noqa: E731
    w, p = half(word), half(pl)
    s = [half(x) for x in st]
    im.alpha_composite(w, ((W - w.width) // 2, H // 2 - w.height - 20))
    bw = int(W * 0.45)
    bx, by = (W - bw) // 2, H // 2 + 110
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([bx, by, bx + bw, by + 4], radius=2, fill=BINARIO)
    fx = bx + int(bw * 0.85)
    d.rounded_rectangle([bx, by, fx, by + 4], radius=2, fill=ROSA_300)
    for img, (fr, dy) in zip(s, ((0.16, -44), (0.80, -52))):
        im.alpha_composite(img, (bx + int(bw * fr) - img.width // 2, by + dy - img.height // 2))
    im.alpha_composite(p, (fx - p.width + 12, by - p.height + 6))
    return im.convert("RGB")


def main():
    cartella = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else \
        os.path.join(REPO, "local", "plymouth")
    os.makedirs(cartella, exist_ok=True)
    word, pl, st = wordmark(), plane(), stars()
    word.save(os.path.join(cartella, "wordmark.png"))
    pl.save(os.path.join(cartella, "plane.png"))
    for n, img in enumerate(st, 1):
        img.save(os.path.join(cartella, f"star-{n}.png"))
    for name, col in (("bar-track", BINARIO), ("bar-fill", ROSA_300)):
        Image.new("RGBA", (1, 4 * SCALA), col).save(os.path.join(cartella, name + ".png"))
    preview(word, pl, st).save(os.path.join(cartella, "preview.png"))
    print("==> " + cartella)


if __name__ == "__main__":
    main()
