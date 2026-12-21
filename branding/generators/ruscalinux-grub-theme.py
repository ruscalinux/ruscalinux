#!/usr/bin/env python3
# =============================================================================
# RuscaLinux — generatore del tema GRUB
#
#   python3 branding/generators/ruscalinux-grub-theme.py [cartella-di-uscita]
#
# Crea anche il menu BIOS della ISO (isolinux): local/isolinux/splash.png e
# local/isolinux/stdmenu.cfg, nello stesso stile; e local/grub/splash.png,
# che nella ISO serve solo perche' theme.cfg di live-build attivi il tema.
#
# Crea il tema completo in local/grub/ruscalinux/ (o nella cartella
# indicata): immagine di fondo, fondo neutro per l'editor e la riga di
# comando (console.png), forme della voce selezionata, della barra del conto
# alla rovescia e della barra di scorrimento, font in formato GRUB (.pf2) e
# theme.txt. L'anteprima del menu (preview.png) va nella cartella superiore:
# serve solo per controllo e non deve finire nella ISO.
#
# In theme.txt la versione e' il segnaposto {{VERSION}}: lo sostituisce
# steps/30-custom.sh quando copia il tema nella build.
#
# Serve: python3-pil, librsvg2-bin (rsvg-convert), grub-common (grub-mkfont).
# Font: Syne e DM Sans da branding/fonts/DM_Sans,Syne.zip (OFL).
#
# Idea grafica (Paperjet 2.xx): pulita e professionale, ma aggraziata. Tutto
# e' centrato: in alto l'emblema e il nome ruscalinux, sotto un filo breve,
# poi il menu in una colonna al centro; in basso, aiuto e versione. Il fondo
# e' prugna scuro e quasi uniforme, con una luce morbida dietro il marchio e,
# in fondo allo schermo, due nastri di seta rosa appena accennati: gli stessi
# dello sfondo predefinito, «Incanto di Ametista». Niente sotto il menu: li'
# il fondo resta uniforme, per leggere bene. Il fondo scuro e' una scelta di
# leggibilita': GRUB non ha antialiasing sui bordi delle finestre e un fondo
# chiaro metterebbe in evidenza ogni imperfezione dei font bitmap.
#
# Il tema e' disegnato su 1920x1080 ma usa posizioni in percentuale: con
# GRUB_GFXMODE=1920x1080,auto la resa e' quella dell'anteprima sulla maggior
# parte degli schermi; a risoluzioni minori il menu resta proporzionato.
# =============================================================================
import os
import subprocess
import sys
import tempfile
import zipfile

from PIL import Image, ImageDraw, ImageFont

QUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(QUI, "..", ".."))
USCITA = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else \
    os.path.join(REPO, "local", "grub", "ruscalinux")

W, H = 1920, 1080

# --- Palette (specifiche, sezione 4.1) --------------------------------------
PRUGNA_950 = "#1a0510"   # bordi del fondo
PRUGNA_900 = "#2d0a1d"   # fondo della zona del menu, testo sulla selezione
PRUGNA_500 = "#8a2b5f"   # onde del marchio
ROSA_300 = "#f2a7c8"     # voce selezionata, barra del conto alla rovescia
ROSA_250 = "#f5b8d3"     # frase sotto il nome
CREMA = "#fff7f0"        # nome e voci del menu
VOCE = "#ecdbe4"         # voci non selezionate (crema appena attenuato)
TENUE = "#b994a9"        # conto alla rovescia, aiuto in basso
TRACCIA = "#4a1834"      # binario della barra di scorrimento
TRACCIA_TESTO = "#8f6a80"  # la versione, in basso: piu' discreta dell'aiuto

# Zona del menu: una colonna al centro, larga quanto basta perche' le voci
# lunghe ("Live system (amd64) with NVIDIA driver") stiano su una riga.
# GRUB accetta solo percentuali intere: niente decimali qui sotto.
MENU = dict(left=0.33, top=0.31, width=0.34, height=0.52)
TESTATA_Y = 118          # cima dell'emblema, a 1080p
FILO_Y = 290             # il filo breve sotto la testata
FILO_LUNGO = 180
# Voce: GRUB disegna la barra della selezione FUORI dall'altezza della voce,
# con i bordi delle forme (SEL_BX ai lati, SEL_BY sopra e sotto). Passo fra
# una voce e l'altra: VOCE_ALTEZZA + VOCE_SPAZIO = 58 px; la barra selezionata
# e' alta VOCE_ALTEZZA + 2*SEL_BY = 56 px, quindi non tocca le voci vicine.
# Le voci del menu principale sono nove (con «Update RuscaLinux», che l'hook
# 9020 aggiunge dopo «Start installer»): 9 x 58 = 522 px, dentro il 52% di
# 1080 (561 px), senza barra di scorrimento.
VOCE_ALTEZZA, VOCE_SPAZIO, VOCE_RIENTRO = 36, 22, 0
SEL_BX, SEL_BY, SEL_RAGGIO = 22, 10, 10
FONT_VOCE, FONT_TESTO = 28, 21


# =============================================================================
# Utilita'
# =============================================================================
def esadecimale(c, alfa=255):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (alfa,)


def luminanza(c):
    def canale(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = esadecimale(c)[:3]
    return 0.2126 * canale(r) + 0.7152 * canale(g) + 0.0722 * canale(b)


def contrasto(a, b):
    la, lb = sorted((luminanza(a), luminanza(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def font_marchio():
    """Estrae dallo zip i TTF che servono, in una cartella temporanea."""
    tmp = tempfile.mkdtemp(prefix="ruscalinux-font-")
    servono = {
        "Syne/static/Syne-ExtraBold.ttf": "syne-extrabold",
        "DM_Sans/static/DMSans-Regular.ttf": "dmsans-regular",
        "DM_Sans/static/DMSans-Medium.ttf": "dmsans-medium",
        "DM_Sans/static/DMSans-Bold.ttf": "dmsans-bold",
    }
    percorsi = {}
    with zipfile.ZipFile(os.path.join(REPO, "branding", "fonts", "DM_Sans,Syne.zip")) as z:
        for nome, chiave in servono.items():
            dest = os.path.join(tmp, os.path.basename(nome))
            with open(dest, "wb") as f:
                f.write(z.read(nome))
            percorsi[chiave] = dest
    return percorsi


def rsvg(svg, png, w, h):
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f:
        f.write(svg)
    subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-o", png, f.name], check=True)
    os.unlink(f.name)


# =============================================================================
# Fondo: prugna, luce morbida, nastri di seta; testata e filo centrati
# =============================================================================
def nastri(w, h, k=1.0):
    """I due nastri di seta in fondo allo schermo, come nello sfondo
    «Incanto di Ametista»: curve morbide che si spengono ai lati."""
    import math
    out = []
    for i, (y0, amp, fase, spessore, colore, opacita) in enumerate((
            (0.86, 0.040, 0.6, 0.055, ROSA_300, 0.10),
            (0.90, 0.030, 2.1, 0.040, PRUGNA_500, 0.22))):
        su, giu = [], []
        for j in range(61):
            t = j / 60
            x = t * w
            y = h * (y0 + amp * math.sin(t * math.pi * 2 + fase)
                     + 0.012 * math.sin(t * math.pi * 5 - fase))
            su.append(f"{x:.1f},{y:.1f}")
            giu.append(f"{x:.1f},{y + h * spessore * (0.55 + 0.45 * math.sin(t * math.pi)):.1f}")
        punti = " ".join(su + list(reversed(giu)))
        out.append(f'<polygon points="{punti}" fill="url(#nastro{i})" opacity="{opacita}"/>')
        out.append(f'<polyline points="{" ".join(su)}" fill="none" stroke="{ROSA_250}" '
                   f'stroke-width="{1.2 * k:.2f}" stroke-opacity="{opacita * 1.6:.2f}" '
                   f'stroke-linecap="round" mask="url(#lati)"/>')
    return "\n".join(out)


def fondo_svg(w=W, h=H, k=1.0):
    """Il fondo: prugna scuro, una luce morbida dietro il marchio, poche
    stelle lontane, i nastri in basso e una vignetta leggera. k: spessore
    delle linee rispetto al 1080p."""
    import random
    rnd = random.Random(1992)
    stelle = []
    for _ in range(70):
        x, y = w * rnd.random(), h * rnd.random() * 0.8
        # Niente stelle nella colonna del menu: li' il fondo resta pulito.
        if 0.26 * w < x < 0.74 * w and 0.25 * h < y < 0.86 * h:
            continue
        r = rnd.choice([0.6, 0.8, 1.0, 1.3]) * k
        o = round(rnd.uniform(0.10, 0.35), 2)
        stelle.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.2f}" fill="{CREMA}" opacity="{o}"/>')
    colori = ((ROSA_300, PRUGNA_500), (PRUGNA_500, ROSA_300))
    gradienti = "".join(
        f'<linearGradient id="nastro{i}" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{a}" stop-opacity="0"/>'
        f'<stop offset="0.35" stop-color="{a}"/><stop offset="0.65" stop-color="{b}"/>'
        f'<stop offset="1" stop-color="{b}" stop-opacity="0"/></linearGradient>'
        for i, (a, b) in enumerate(colori))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
<defs>
  <radialGradient id="luce" gradientUnits="userSpaceOnUse" cx="{w / 2}" cy="{h * 0.22}" r="{w * 0.55}">
    <stop offset="0%" stop-color="{PRUGNA_500}" stop-opacity="0.42"/>
    <stop offset="60%" stop-color="{PRUGNA_500}" stop-opacity="0.10"/>
    <stop offset="100%" stop-color="{PRUGNA_500}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="vignetta" cx="50%" cy="45%" r="75%">
    <stop offset="65%" stop-color="{PRUGNA_950}" stop-opacity="0"/>
    <stop offset="100%" stop-color="{PRUGNA_950}" stop-opacity="0.75"/>
  </radialGradient>
  <linearGradient id="latiG" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#fff" stop-opacity="0"/>
    <stop offset="0.3" stop-color="#fff"/><stop offset="0.7" stop-color="#fff"/>
    <stop offset="1" stop-color="#fff" stop-opacity="0"/>
  </linearGradient>
  <mask id="lati"><rect width="{w}" height="{h}" fill="url(#latiG)"/></mask>
  {gradienti}
</defs>
<rect width="{w}" height="{h}" fill="{PRUGNA_900}"/>
<rect width="{w}" height="{h}" fill="url(#luce)"/>
{"".join(stelle)}
{nastri(w, h, k)}
<rect width="{w}" height="{h}" fill="url(#vignetta)"/>
</svg>'''


def emblema_bianco(altezza):
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        percorso = f.name
    subprocess.run(["rsvg-convert", "-h", str(altezza),
                    os.path.join(REPO, "branding", "logos", "emblem-ruscalinux-white.svg"),
                    "-o", percorso], check=True)
    img = Image.open(percorso).convert("RGBA")
    os.unlink(percorso)
    return img


def testata(img, font, cx, y, k=1.0, frase=True):
    """Emblema e nome, centrati insieme su cx; sotto, la frase, centrata.
    Le misure sono quelle del 1080p, moltiplicate per k."""
    d = ImageDraw.Draw(img)
    emblema = emblema_bianco(round(76 * k))
    nome = ImageFont.truetype(font["syne-extrabold"], round(58 * k))
    spazio = round(20 * k)
    b = d.textbbox((0, 0), "ruscalinux", font=nome)
    largo = emblema.width + spazio + (b[2] - b[0])
    x = round(cx - largo / 2)
    img.alpha_composite(emblema, (x, y))
    # Il nome centrato in verticale sull'emblema (sulla sua parte visibile).
    yt = y + (emblema.height - (b[3] - b[1])) // 2 - b[1]
    d.text((x + emblema.width + spazio - b[0], yt), "ruscalinux", font=nome,
           fill=esadecimale(CREMA))
    if frase:
        f = ImageFont.truetype(font["dmsans-regular"], round(22 * k))
        t = "Free, complete, and ready to go."
        bf = d.textbbox((0, 0), t, font=f)
        d.text((round(cx - (bf[2] - bf[0]) / 2) - bf[0], y + emblema.height + round(22 * k)),
               t, font=f, fill=esadecimale(ROSA_250))


def filo(img, cx, y, lungo, k=1.0):
    """Il filo breve sotto la testata: rosa, sfumato alle estremita'."""
    strato = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(strato)
    r, g, b = esadecimale(ROSA_300)[:3]
    x0 = round(cx - lungo / 2)
    for i in range(round(lungo)):
        t = i / max(1, lungo - 1)
        alfa = round(150 * (1 - abs(2 * t - 1) ** 2.2))
        d.line([(x0 + i, y), (x0 + i, y + max(1, round(1.5 * k)) - 1)], fill=(r, g, b, alfa))
    img.alpha_composite(strato)


def fondo(font, png):
    rsvg(fondo_svg(), png, W, H)
    img = Image.open(png).convert("RGBA")
    testata(img, font, W / 2, TESTATA_Y)
    filo(img, W / 2, FILO_Y, FILO_LUNGO)
    img.convert("RGB").save(png, optimize=True)


# =============================================================================
# isolinux (avvio BIOS della ISO): stesso disegno, a 640x480
# =============================================================================
# vesamenu scrive con un font fisso di 8x16 pixel: lo schermo e' una griglia
# di 80 colonne x 30 righe. Il menu e' largo ISO_LARGO colonne e sta al
# centro: (80 - ISO_LARGO) / 2 colonne a sinistra. Testata e filo sono
# centrati sullo schermo, il filo sotto la riga ISO_RIGA_FILO.
ISO_W, ISO_H = 640, 480
ISO_LARGO = 48
ISO_COLONNA = (80 - ISO_LARGO) // 2      # 16: menu hshift
ISO_RIGA_FILO = 7        # il filo sta sotto la riga 7 (y = 128 px); il menu
                         # comincia una riga piu' in basso, staccato dal filo


def isolinux_splash(font, png):
    k = 1080 / ISO_H                       # si disegna a 1440x1080 e si riduce
    gw, gh = round(ISO_W * k), 1080
    rsvg(fondo_svg(gw, gh, k=1.3), png, gw, gh)
    img = Image.open(png).convert("RGBA")
    s = 0.5 * k                            # la testata del 1080p, piu' piccola
    testata(img, font, gw / 2, round(30 * k), k=s, frase=True)
    filo(img, gw / 2, round(ISO_RIGA_FILO * 16 * k) - round(4 * k), round(30 * 8 * k), k=k)
    img.convert("RGB").resize((ISO_W, ISO_H), Image.LANCZOS).save(png, optimize=True)


def argb(c, alfa="ff"):
    return "#" + alfa + c.lstrip("#").lower()


def isolinux_stdmenu():
    """stdmenu.cfg per vesamenu: lo includono il menu principale e tutti i
    sottomenu, quindi vale ovunque. Sostituisce quello di live-build."""
    trasp = "#00000000"
    return f"""# RuscaLinux — menu isolinux (avvio BIOS della ISO)
# Generato da branding/generators/ruscalinux-grub-theme.py: non modificare
# qui, rigenera. Lo installa l'hook 9010-ruscalinux-grub-theme.hook.binary.
menu background splash.png
menu color screen      * {trasp} {trasp} none
menu color border      * {trasp} {trasp} none
menu color title       * {trasp} {trasp} none
menu color unsel       * {argb(VOCE)} {trasp} none
menu color hotkey      * {argb(ROSA_250)} {trasp} none
menu color sel         * {argb(PRUGNA_900)} {argb(ROSA_300)} none
menu color hotsel      * {argb(PRUGNA_900)} {argb(ROSA_300)} none
menu color disabled    * {argb(TENUE)} {trasp} none
menu color scrollbar   * {argb(ROSA_300)} {argb(TRACCIA)} none
menu color tabmsg      * {argb(TENUE)} {trasp} none
menu color cmdmark     * {argb(ROSA_300)} {trasp} none
menu color cmdline     * {argb(VOCE)} {trasp} none
menu color timeout_msg * {argb(TENUE)} {trasp} none
menu color timeout     * {argb(ROSA_300)} {trasp} none
menu color help        * {argb(VOCE)} {trasp} none
menu width {ISO_LARGO}
menu margin 0
menu hshift {ISO_COLONNA}
menu vshift {ISO_RIGA_FILO}
menu rows 14
menu helpmsgrow 24
menu helpmsgendrow 25
menu cmdlinerow 25
menu timeoutrow 25
menu tabmsgrow 26
menu tabmsg Enter: start    Tab: edit the entry
"""


# =============================================================================
# Forme a nove pezzi (GRUB "styled box"): angoli arrotondati senza scaletta
# =============================================================================
def nove_pezzi(cartella, prefisso, colore, raggio, bx=None, by=None, trasparente=False):
    """Forma a nove pezzi per GRUB: angoli fissi, lati e centro stirati.

    GRUB disegna i pezzi del bordo FUORI dall'area del contenuto: bx e by
    sono quindi lo spazio che la forma aggiunge a sinistra/destra e
    sopra/sotto (per la voce selezionata: il rientro del testo e il margine
    verticale della barra). Il raggio non puo' superare by, altrimenti l'arco
    finirebbe nei lati, che GRUB stira.

    La forma si disegna 4 volte piu' grande e poi si riduce: cosi' gli
    angoli hanno l'antialiasing."""
    bx = raggio if bx is None else bx
    by = raggio if by is None else by
    assert raggio <= min(bx, by)
    k = 4
    lw, lh = bx * 2 + 1, by * 2 + 1
    grande = Image.new("RGBA", (lw * k, lh * k), (0, 0, 0, 0))
    ImageDraw.Draw(grande).rounded_rectangle([0, 0, lw * k - 1, lh * k - 1],
                                            radius=raggio * k,
                                            fill=esadecimale(colore, 0 if trasparente else 255))
    img = grande.resize((lw, lh), Image.LANCZOS)
    pezzi = {
        "nw": (0, 0, bx, by), "n": (bx, 0, bx + 1, by), "ne": (bx + 1, 0, lw, by),
        "w": (0, by, bx, by + 1), "c": (bx, by, bx + 1, by + 1), "e": (bx + 1, by, lw, by + 1),
        "sw": (0, by + 1, bx, lh), "s": (bx, by + 1, bx + 1, lh), "se": (bx + 1, by + 1, lw, lh),
    }
    for nome, box in pezzi.items():
        img.crop(box).save(os.path.join(cartella, f"{prefisso}_{nome}.png"))


# =============================================================================
# Font GRUB
# =============================================================================
# Latino di base ed esteso, trattini e puntini, frecce.
INTERVALLI = "0x20-0x7E,0xA0-0x17F,0x2010-0x2027,0x2190-0x2193"


def font_grub(ttf, dimensione, file_pf2):
    subprocess.run(["grub-mkfont", "-s", str(dimensione), "-r", INTERVALLI,
                    "-o", file_pf2, ttf], check=True)
    # Il nome con cui theme.txt richiama il font sta nella sezione NAME.
    dati = open(file_pf2, "rb").read()
    i = dati.index(b"NAME") + 8
    return dati[i:dati.index(b"\0", i)].decode()


# =============================================================================
# theme.txt
# =============================================================================
def theme_txt(f_voce, f_scelta, f_testo):
    m = MENU
    return f'''# RuscaLinux — tema GRUB
# Generato da branding/generators/ruscalinux-grub-theme.py: non modificare
# qui, rigenera. {{{{VERSION}}}} viene sostituito durante la build.

title-text: ""
desktop-image: "background.png"
desktop-image-scale-method: "crop"
desktop-color: "{PRUGNA_900}"
message-font: "{f_testo}"
message-color: "{VOCE}"

+ boot_menu {{
    left = {m["left"]*100:g}%
    top = {m["top"]*100:g}%
    width = {m["width"]*100:g}%
    height = {m["height"]*100:g}%
    item_font = "{f_voce}"
    selected_item_font = "{f_scelta}"
    item_color = "{VOCE}"
    selected_item_color = "{PRUGNA_900}"
    item_height = {VOCE_ALTEZZA}
    item_spacing = {VOCE_SPAZIO}
    item_padding = {VOCE_RIENTRO}
    icon_width = 0
    icon_height = 0
    item_icon_space = 0
    item_pixmap_style = "item_*.png"
    selected_item_pixmap_style = "select_*.png"
    scrollbar = true
    scrollbar_width = 6
    scrollbar_frame = "scrollbar_frame_*.png"
    scrollbar_thumb = "scrollbar_thumb_*.png"
}}

# Conto alla rovescia sotto il menu: GRUB lo mostra solo quando c'e' un
# tempo di attesa. Niente barra: GRUB le impone un'altezza minima di circa
# 28 px, troppo pesante per questo disegno.
+ label {{
    id = "__timeout__"
    left = 0
    top = 85%
    width = 100%
    height = 30
    align = "center"
    font = "{f_testo}"
    color = "{TENUE}"
    text = "Starting the selected entry in %d s"
}}

# Aiuto e versione, in basso, centrati.
+ label {{
    left = 0
    top = 90%
    width = 100%
    height = 30
    align = "center"
    font = "{f_testo}"
    color = "{TENUE}"
    text = "↑ ↓  Select      Enter  Start      E  Edit      C  Command line"
}}
+ label {{
    left = 0
    top = 94%
    width = 100%
    height = 30
    align = "center"
    font = "{f_testo}"
    color = "{TRACCIA_TESTO}"
    text = "RuscaLinux {{{{VERSION}}}}"
}}
'''


# =============================================================================
# Anteprima: il menu disegnato come lo disegna GRUB (solo per controllo)
# =============================================================================
VOCI_ANTEPRIMA = [
    "Live system (amd64)",
    "Live system (amd64) with NVIDIA driver",
    "Live system (amd64 fail-safe mode)",
    "Start installer",
    "Update RuscaLinux",
    "Start installer with NVIDIA driver",
    "Start installer with speech synthesis",
    "Advanced install options ...",
    "Utilities ...",
]


def anteprima(font, cartella, png):
    """Ridisegna il menu come lo disegna GRUB: la barra della selezione
    sporge di SEL_BY sopra e sotto la voce e il testo rientra di SEL_BX."""
    img = Image.open(os.path.join(cartella, "background.png")).convert("RGBA")
    d = ImageDraw.Draw(img)
    voce = ImageFont.truetype(font["dmsans-medium"], FONT_VOCE)
    scelta = ImageFont.truetype(font["dmsans-bold"], FONT_VOCE)
    testo = ImageFont.truetype(font["dmsans-regular"], FONT_TESTO)
    x = round(W * MENU["left"])
    y = round(H * MENU["top"]) + SEL_BY
    larghezza = round(W * MENU["width"]) - 2 * SEL_BX - 6
    pill = Image.new("RGBA", (larghezza + 2 * SEL_BX, VOCE_ALTEZZA + 2 * SEL_BY), (0, 0, 0, 0))
    ImageDraw.Draw(pill).rounded_rectangle([0, 0, pill.width - 1, pill.height - 1],
                                           radius=SEL_RAGGIO, fill=esadecimale(ROSA_300))
    for i, t in enumerate(VOCI_ANTEPRIMA):
        yy = y + i * (VOCE_ALTEZZA + VOCE_SPAZIO)
        if i == 0:
            img.alpha_composite(pill, (x, yy - SEL_BY))
        f = scelta if i == 0 else voce
        alto = f.getbbox("Ag")
        ty = yy + (VOCE_ALTEZZA - (alto[3] - alto[1])) // 2 - alto[1]
        d.text((x + SEL_BX, ty), t, font=f, fill=esadecimale(PRUGNA_900 if i == 0 else VOCE))
    for t, y, c in (("Starting the selected entry in 5 s", 0.85, TENUE),
                    ("↑ ↓  Select      Enter  Start      E  Edit      C  Command line", 0.90, TENUE),
                    ("RuscaLinux 2.00.0", 0.94, TRACCIA_TESTO)):
        d.text((round(W / 2 - d.textlength(t, font=testo) / 2), round(H * y)), t,
               font=testo, fill=esadecimale(c))
    img.convert("RGB").save(png, optimize=True)


# =============================================================================
def main():
    os.makedirs(USCITA, exist_ok=True)
    font = font_marchio()

    print("Contrasti (WCAG, minimo 4,5:1 per il testo):")
    for nome, a, b in [("voci", VOCE, PRUGNA_900), ("voce selezionata", PRUGNA_900, ROSA_300),
                       ("aiuto e conto alla rovescia", TENUE, PRUGNA_900),
                       ("versione", TRACCIA_TESTO, PRUGNA_900),
                       ("frase sotto il nome", ROSA_250, PRUGNA_900)]:
        print(f"  {nome:30s} {contrasto(a, b):5.1f}:1")

    fondo(font, os.path.join(USCITA, "background.png"))
    nove_pezzi(USCITA, "select", ROSA_300, SEL_RAGGIO, SEL_BX, SEL_BY)
    # Stessi bordi, ma trasparente: GRUB sposta il testo di ogni voce in base
    # ai bordi della sua forma. Con questa le voci non selezionate hanno lo
    # stesso spostamento di quella selezionata, e il testo non "salta".
    nove_pezzi(USCITA, "item", "#000000", SEL_RAGGIO, SEL_BX, SEL_BY, trasparente=True)
    nove_pezzi(USCITA, "scrollbar_frame", TRACCIA, 3)
    nove_pezzi(USCITA, "scrollbar_thumb", ROSA_300, 3)

    f_voce = font_grub(font["dmsans-medium"], FONT_VOCE, os.path.join(USCITA, "dmsans-medium-28.pf2"))
    f_scelta = font_grub(font["dmsans-bold"], FONT_VOCE, os.path.join(USCITA, "dmsans-bold-28.pf2"))
    f_testo = font_grub(font["dmsans-regular"], FONT_TESTO, os.path.join(USCITA, "dmsans-regular-21.pf2"))
    print(f"Font GRUB: {f_voce} / {f_scelta} / {f_testo}")

    testo = theme_txt(f_voce, f_scelta, f_testo)
    import re
    if re.search(r"\d+\.\d+%", testo):
        sys.exit("ERRORE: theme.txt contiene percentuali con decimali, che GRUB rifiuta")
    with open(os.path.join(USCITA, "theme.txt"), "w", encoding="utf-8") as f:
        f.write(testo)

    console = Image.new("RGB", (W, H), esadecimale(PRUGNA_900)[:3])
    console.save(os.path.join(USCITA, "console.png"), optimize=True)

    anteprima(font, USCITA, os.path.join(os.path.dirname(USCITA), "preview.png"))

    # local/grub/splash.png: nella ISO va in boot/grub/splash.png. Non si
    # vede (il menu usa il tema), ma theme.cfg di live-build attiva il tema
    # solo se il file esiste: e' lo stesso fondo del tema, cosi' resta coerente.
    os.makedirs(os.path.join(REPO, "local", "grub"), exist_ok=True)
    Image.open(os.path.join(USCITA, "background.png")).save(
        os.path.join(REPO, "local", "grub", "splash.png"), optimize=True)

    # Menu BIOS (isolinux): immagine e colori, accanto agli altri file
    # d'avvio della ISO.
    iso = os.path.join(REPO, "local", "isolinux")
    os.makedirs(iso, exist_ok=True)
    isolinux_splash(font, os.path.join(iso, "splash.png"))
    with open(os.path.join(iso, "stdmenu.cfg"), "w", encoding="utf-8") as f:
        f.write(isolinux_stdmenu())
    print(f"Menu isolinux scritto in {iso}")
    print(f"Tema scritto in {USCITA}")


if __name__ == "__main__":
    main()
