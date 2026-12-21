#!/usr/bin/env python3
# =============================================================================
# RuscaLinux — banner dell'installer grafico, con la versione
#
#   python3 branding/generators/ruscalinux-banner.py VERSIONE [file-di-uscita]
#   python3 branding/generators/ruscalinux-banner.py --base
#
# Lo lancia build.sh a ogni build, con VERSION di release.conf: il banner
# (800x75, in alto nelle schermate dell'installer) porta sempre la versione
# della ISO che si sta costruendo. Senza file di uscita scrive .gen/banner.png.
#
# Parte da local/banner-base.png, il banner senza versione: fondo, emblema e
# nome. Qui si aggiunge la versione, a destra. Con --base si rifa'
# local/banner-base.png (serve anche librsvg2-bin, per l'emblema): solo
# quando cambia il disegno, non a ogni build.
#
# Il disegno (Paperjet 2.xx): pulito e simmetrico. Fondo Prugna 900 uniforme
# con una luce morbida al centro, emblema e nome ruscalinux centrati
# insieme, un filo rosa sottile sul bordo in basso, la versione discreta a
# destra. L'installer di Debian 13 non ridimensiona il banner: se lo schermo
# e' piu' largo di 800 px lo centra e ripete la prima e l'ultima colonna di
# pixel fino ai bordi (expand-direction=both in logo_installer.ini, che
# steps/30-custom.sh mette accanto al banner). Per questo le due colonne
# estreme devono essere uguali e senza disegni: solo fondo e filo.
#
# Serve: python3-pil. Font: Syne da branding/fonts/DM_Sans,Syne.zip (OFL).
# =============================================================================
import io
import os
import subprocess
import sys
import tempfile
import zipfile

from PIL import Image, ImageDraw, ImageFont

QUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(QUI, "..", ".."))
BASE = os.path.join(REPO, "local", "banner-base.png")
FONT_ZIP = os.path.join(REPO, "branding", "fonts", "DM_Sans,Syne.zip")
EMBLEMA = os.path.join(REPO, "branding", "logos", "emblem-ruscalinux-white.svg")

W, H = 800, 75
K = 4                     # si disegna 4 volte piu' grande, poi si riduce

# Palette del marchio (specifiche, sezione 4.1).
PRUGNA_900 = (0x2d, 0x0a, 0x1d)
PRUGNA_500 = (0x8a, 0x2b, 0x5f)
ROSA_300 = (0xf2, 0xa7, 0xc8)
ROSA_250 = (0xf5, 0xb8, 0xd3)
CREMA = (0xff, 0xf7, 0xf0)

CENTRO_Y = 36             # centro del gruppo emblema + nome (il filo e' sotto)
EMBLEMA_H = 40
NOME_CORPO = 30
SPAZIO = 12
FILO = dict(y=H - 2, spessore=1, opacita=0.38)
VERSIONE = dict(destra=780, corpo=14, opacita=0.85)


def font(nome, corpo):
    with zipfile.ZipFile(FONT_ZIP) as z:
        return ImageFont.truetype(io.BytesIO(z.read(nome)), corpo)


def disegna_base():
    """Fondo, luce, emblema e nome centrati, filo in basso."""
    img = Image.new("RGBA", (W * K, H * K), PRUGNA_900 + (255,))
    # Luce morbida al centro: un'ellisse che si spegne ben prima dei bordi.
    luce = Image.new("L", (W * K, H * K), 0)
    dl = ImageDraw.Draw(luce)
    passi = 60
    for i in range(passi):
        t = i / passi
        rx, ry = (330 - 300 * t) * K, (70 - 52 * t) * K
        dl.ellipse([W * K / 2 - rx, CENTRO_Y * K - ry, W * K / 2 + rx, CENTRO_Y * K + ry],
                   fill=round(120 * t ** 1.6))
    img = Image.composite(Image.new("RGBA", img.size, PRUGNA_500 + (255,)), img,
                          luce.point(lambda v: round(v * 0.55)))
    d = ImageDraw.Draw(img)

    # Emblema bianco.
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        png = f.name
    subprocess.run(["rsvg-convert", "-h", str(EMBLEMA_H * K), EMBLEMA, "-o", png], check=True)
    emblema = Image.open(png).convert("RGBA")
    os.unlink(png)

    nome = font("Syne/static/Syne-ExtraBold.ttf", NOME_CORPO * K)
    b = d.textbbox((0, 0), "ruscalinux", font=nome)
    largo = emblema.width + SPAZIO * K + (b[2] - b[0])
    x = round((W * K - largo) / 2)
    img.alpha_composite(emblema, (x, round(CENTRO_Y * K - emblema.height / 2)))
    d.text((x + emblema.width + SPAZIO * K - b[0],
            round(CENTRO_Y * K - (b[3] - b[1]) / 2 - b[1])),
           "ruscalinux", font=nome, fill=CREMA + (255,))

    # Filo in basso, per tutta la larghezza (si allunga con il banner).
    d.rectangle([0, FILO["y"] * K, W * K - 1, (FILO["y"] + FILO["spessore"]) * K - 1],
                fill=ROSA_300 + (round(255 * FILO["opacita"]),))
    return img.resize((W, H), Image.LANCZOS)


def controlla_bordi(img):
    """Le colonne estreme devono essere identiche: l'installer le ripete."""
    a = [img.getpixel((0, y)) for y in range(H)]
    b = [img.getpixel((W - 1, y)) for y in range(H)]
    if a != b:
        sys.exit("ERRORE: la prima e l'ultima colonna del banner sono diverse")


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--base":
        base = disegna_base()
        controlla_bordi(base)
        base.convert("RGB").save(BASE, optimize=True)
        print(f"    Banner senza versione -> {os.path.relpath(BASE, REPO)}")
        return
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        sys.exit("uso: ruscalinux-banner.py VERSIONE [file-di-uscita] | --base")
    etichetta = "v" + sys.argv[1].strip()
    uscita = sys.argv[2] if len(sys.argv) > 2 else os.path.join(REPO, ".gen", "banner.png")

    base = Image.open(BASE).convert("RGBA")
    if base.size != (W, H):
        sys.exit(f"ERRORE: {BASE} e' {base.size[0]}x{base.size[1]}, deve essere {W}x{H}")

    f = font("Syne/static/Syne-Bold.ttf", VERSIONE["corpo"] * K)
    testo = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    dt = ImageDraw.Draw(testo)
    dt.text((VERSIONE["destra"] * K, CENTRO_Y * K), etichetta, font=f,
            fill=ROSA_250 + (round(255 * VERSIONE["opacita"]),), anchor="rm")
    sinistra = dt.textbbox((VERSIONE["destra"] * K, CENTRO_Y * K), etichetta, font=f,
                           anchor="rm")[0] / K
    if sinistra < 640:
        sys.exit(f"ERRORE: la versione '{etichetta}' e' troppo lunga per il banner")
    banner = Image.alpha_composite(base, testo.resize((W, H), Image.LANCZOS))
    controlla_bordi(banner)

    os.makedirs(os.path.dirname(os.path.abspath(uscita)), exist_ok=True)
    banner.save(uscita, optimize=True)
    print(f"    Banner dell'installer: {etichetta} -> {os.path.relpath(uscita, REPO)}")


if __name__ == "__main__":
    main()
