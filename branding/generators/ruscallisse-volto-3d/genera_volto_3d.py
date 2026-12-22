#!/usr/bin/env python3
# genera_volto_3d.py — RuscaLLisse — GPL-3.0-or-later
#
# Il volto 3D di Ellittica: renderizza con Blender (Cycles) le immagini che face.py
# compone a ogni fotogramma, e l'icona di RuscaLLisse.
#
#   blender --background --python branding/generators/ruscallisse-volto-3d/genera_volto_3d.py -- [opzioni]
#   (oppure python3 genera_volto_3d.py [opzioni], con il modulo bpy)
#
# Opzioni:
#   --campioni N   campioni di Cycles (64 se omesso)
#   --solo TESTO   solo gli strati il cui nome contiene TESTO (per rifarne alcuni)
#   --riprendi     salta gli strati che esistono già (per riprendere una generazione interrotta)
#
# Crea, in apps/ruscallisse/volto/:
#   base.png          il fondo, gli abiti e il collo, 1000 x 1000: non si inclinano
#   testa.png         la testa con i capelli, con la posa neutra: il collo sfuma nella base
#   bulbo-sx/dx.png   i due occhi da soli: face.py li sposta per lo sguardo
#   occhio-*.png      le palpebre a passi (con il buco dove si vede l'occhio), la palpebra
#                     strana (a destra di chi guarda: la sinistra di Ellittica), l'occhio
#                     che si apre un poco
#   sopracciglio-*.png  le sopracciglia a passi, da aggrottate a altissime
#   bocca-*.png       la metà bassa del viso per ogni forma della bocca (visemi) e sorriso
#   volto3d.json      dove va ogni strato, i livelli, il perno della testa, la sagoma
# e apps/ruscallisse/ruscallisse.svg, l'icona.
#
# Serve: Blender 5 (pacchetto blender), python3-numpy, python3-pil.
# I dati della testa sono quelli CC0 di MakeHuman in makehuman/ (vedi PROVENIENZA.md).
# Tutto è a seme fisso: la stessa versione di Blender dà le stesse immagini.
import base64
import io
import json
import math
import os
import sys
import tempfile
import time

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
DEST = os.path.normpath(os.path.join(QUI, "..", "..", "..", "apps", "ruscallisse", "volto"))
ICONA = os.path.normpath(os.path.join(DEST, "..", "ruscallisse.svg"))

import numpy as np                      # noqa: E402
import bpy                              # noqa: E402
from mathutils import Vector            # noqa: E402
from PIL import Image, ImageDraw        # noqa: E402

LATO = 1000

# ── i livelli: devono restare quelli che face.py si aspetta (li legge da volto3d.json) ──
PALPEBRE = [0.0, 0.25, 0.5, 0.75, 1.0]          # chiusura (battito di ciglia, occhi socchiusi)
STRANA = [0.33, 0.66, 1.0]                      # la palpebra strana, da 0 a 1
ODD_LID = 0.62                                  # chiave «palpebra-strana.L» con la palpebra tutta giù
SOPRACCIGLIA = [-0.3, 0.0, 0.35, 0.7, 1.0, 1.35]
# I sorrisi sono i valori che FaceModel tiene più a lungo (EMOTION e gli stati in face.py): a
# riposo si vede un'immagine sola. Fra due passi vicini gli angoli della bocca si spostano di
# 3 o 4 pixel: con passi più lontani, nella dissolvenza le labbra si vedono doppie.
SORRISI = [-0.3, 0.05, 0.3, 0.5, 0.75, 1.05]
# forme della bocca, come MOUTH di face.py: (larghezza, arrotondamento) e le aperture. Le
# famiglie: larga (e, i), neutra (a, f, socchiusa e la bocca chiusa), mezza tonda (il passaggio
# fra la neutra e la o), tonda (o), stretta (u)
BOCCA = {"larga": (.90, 0.0, [0.0, .17, .34, .52]),
         "neutra": (.68, 0.0, [.16, .34, .50, .67, .84, 1.0]),
         "mezza": (.59, .38, [.10, .28, .46]),
         "tonda": (.50, .75, [.12, .25, .38, .50]),
         "stretta": (.36, 1.0, [.06, .15, .24])}
# quanto scende la mandibola con apertura 1: circa un centimetro fra i denti, come in una «a»
# detta parlando (con 0.75 erano 13 mm: la bocca di chi canta)
MANDIBOLA = 0.52

# la testa si inclina da sola, intorno al collo: il riquadro, il perno e la fascia del collo
# in cui sfuma nel busto (il mento finisce a 662)
TESTA = [270, 170, 730, 700]
PERNO = [500, 722]
SFUMA = (664, 698)

# lati a schermo: «sx» a sinistra di chi guarda (l'occhio destro di Ellittica, chiavi "right"),
# «dx» a destra di chi guarda (il sinistro di Ellittica, chiavi "left", la palpebra strana)
LATI = {"sx": ("r", "right", -1), "dx": ("l", "left", 1)}


def chiavi_bocca(w, h, r, sorriso):
    k = {"mouth-open": h * MANDIBOLA, "mouth-parling": min(1.0, h * 0.6), "mouth-protusion": r * 0.3}
    pursing = r * 0.7
    wd = w - 0.64
    if wd > 0:
        k["mouth-retraction"] = wd * 2.2
    else:
        pursing += -wd * 0.8
    k["mouth-pursing"] = pursing
    if sorriso > 0:
        k["mouth-corner-puller"] = sorriso * 0.75
        k["mouth-upward-retraction"] = max(0.0, sorriso - 0.8) * 0.4
    else:
        k["mouth-depression"] = -sorriso * 1.6
    return k


def chiavi_sopracciglio(side, b):
    if b >= 0:
        return {f"eyebrows-{side}-up": b * 1.1, f"eyebrows-{side}-inner-up": b * 0.35}
    return {f"eyebrows-{side}-down": -b * 2.4}


def argomenti():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    opt = {"campioni": 64, "solo": None, "riprendi": False}
    i = 0
    while i < len(a):
        if a[i] == "--campioni":
            opt["campioni"] = int(a[i + 1]); i += 2
        elif a[i] == "--solo":
            opt["solo"] = a[i + 1]; i += 2
        elif a[i] == "--riprendi":
            opt["riprendi"] = True; i += 1
        else:
            sys.exit(f"opzione sconosciuta: {a[i]}")
    return opt


# ── riquadri e render ────────────────────────────────────────────────────────
def riquadro(sc, pts, pad=6):
    xy = [sc.project(p) for p in pts]
    xs, ys = [p[0] for p in xy], [p[1] for p in xy]
    return [max(0, int(min(xs)) - pad), max(0, int(min(ys)) - pad),
            min(LATO, int(math.ceil(max(xs))) + pad), min(LATO, int(math.ceil(max(ys))) + pad)]


def piano(cx, cz, x0, x1, z0, z1, y):
    return [Vector((cx + x, y, cz + z)) for x in (x0, x1) for z in (z0, z1)]


def render(sc, box, path):
    """Renderizza solo il riquadro box (spazio 1000) e lo salva in path. I bordi non si
    sfumano qui: li sfuma face.py, dopo averci messo sotto il bulbo dell'occhio."""
    r = sc.sc.render
    x0, y0, x1, y1 = box
    r.use_border = True
    r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = x0 / LATO, x1 / LATO
    r.border_min_y, r.border_max_y = 1 - y1 / LATO, 1 - y0 / LATO
    r.filepath = os.path.join(sc.tmpdir, "r.png")
    bpy.ops.render.render(write_still=True)
    im = Image.open(r.filepath).convert("RGBA")
    if im.size != (x1 - x0, y1 - y0):
        im = im.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    im.save(path)
    r.use_border = False


def sclera_pulita(path, box, centro, iride, chiaro):
    """Il bulbo da solo resta in ombra dentro l'orbita, e il bianco dell'occhio viene arancione
    o nero: quando lo sguardo si sposta sembrerebbe un buco. Fuori dall'iride il colore torna
    quello di una sclera, più scura verso gli angoli, e riempie tutto il riquadro."""
    im = np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)
    h, w = im.shape[:2]
    y, x = np.mgrid[0:h, 0:w] + 0.5
    dx, dy = x + box[0] - centro[0], y + box[1] - centro[1]
    ombra = np.clip(1.0 - 0.0085 * np.abs(dx) - 0.012 * np.maximum(0, -dy - 4), 0.45, 1.0)
    bianco = np.array([176.0, 160.0, 156.0]) * chiaro * ombra[..., None]
    t = np.clip((np.hypot(dx, dy) - iride) / 2.5, 0, 1)
    t = (t * t * (3 - 2 * t))[..., None]
    rgb = im[..., :3] * (1 - t) + bianco * t
    # il riflesso della luce sulla cornea resta anche se esce dall'iride
    luce = im[..., :3].min(-1, keepdims=True)
    rgb = np.maximum(rgb, luce)
    Image.fromarray(np.dstack([rgb, np.full((h, w), 255.0)]).round().astype(np.uint8), "RGBA").save(path)


def tieni(nome, opt):
    p = os.path.join(DEST, nome)
    if opt["solo"] and opt["solo"] not in nome:
        return None
    if opt["riprendi"] and os.path.exists(p):
        return None
    return p


def main():
    opt = argomenti()
    os.makedirs(DEST, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="volto3d-")
    t0 = time.time()
    import scena
    sc = scena.Scena(tmp, res=LATO, samples=opt["campioni"])
    print(f"scena pronta in {time.time() - t0:.0f} s", flush=True)
    occhi_3d = {k: (Vector(c), r) for k, (c, r) in sc.eyes.items()}
    man = {"lato": LATO, "base": "base.png", "testa": {"file": "testa.png"}, "occhi": {}, "sopracciglia": {}}

    # riquadri: palpebre, sopracciglia (sopra le palpebre), bocca (la metà bassa del viso)
    for lato, (side, _nome, sx) in LATI.items():
        c, _r = occhi_3d[side]
        man["occhi"][lato] = {"box": riquadro(sc, piano(c.x, c.z, *sorted((sx * -0.019, sx * 0.027)),
                                                     -0.014, 0.0105, -0.12))}
        man["sopracciglia"][lato] = {"box": riquadro(sc, piano(c.x, c.z, *sorted((sx * -0.022, sx * 0.037)),
                                                             0.0085, 0.034, -0.115))}
    man["bocca"] = {"box": riquadro(sc, piano(0, 0, -0.047, 0.047, 0.568, 0.668, -0.13), pad=4),
                    "sorrisi": SORRISI, "forme": []}

    # 1. la base, con la posa neutra
    p = tieni("base.png", opt)
    if p:
        sc.set_pose({})
        sc.mostra("busto")
        render(sc, [0, 0, LATO, LATO], p)
        im = Image.open(p).convert("RGB")
        im.save(p)
        print("base.png", flush=True)
    man["testa"]["box"] = TESTA
    man["testa"]["perno"] = PERNO
    p = tieni("testa.png", opt)
    if p:
        sc.set_pose({})
        sc.mostra("testa")
        render(sc, TESTA, p)
        im = Image.open(p)
        a = np.asarray(im).astype(np.float32).copy()
        y = np.arange(TESTA[1], TESTA[3]) + 0.5
        t = np.clip((y - SFUMA[0]) / (SFUMA[1] - SFUMA[0]), 0, 1)
        a[..., 3] *= (1 - t * t * (3 - 2 * t))[:, None]
        Image.fromarray(a.round().astype(np.uint8)).save(p)
        print("testa.png", flush=True)

    # 2. i bulbi da soli (il resto invisibile alla camera ma non alla luce: le ombre restano),
    #    con un fondo di sclera più largo, così lo sguardo può spostarli senza scoprire il vuoto
    sc.set_pose({})
    tolti = [o for o in bpy.data.objects
             if o.type in ("MESH", "CURVES", "CURVE", "FONT") and not o.name.startswith(("occhio-", "cornea-"))]
    for lato, (side, _nome, sx) in LATI.items():
        man["occhi"][lato]["bulbo"] = f"bulbo-{lato}.png"
        c3, _r = occhi_3d[side]
        man["occhi"][lato]["centro"] = list(sc.project(c3 + Vector((0, -0.012, 0))))
        p = tieni(f"bulbo-{lato}.png", opt)
        if not p:
            continue
        eb, co, ctr, rad = sc.eyeballs[side]
        bpy.ops.mesh.primitive_uv_sphere_add(radius=rad * 1.35, location=ctr + Vector((0, rad * 0.55, 0)))
        fondo = bpy.context.object
        fondo.data.materials.append(scena.flat_mat("sclera-fondo", (0.52, 0.44, 0.42), 0.4))
        altri = [sc.eyeballs[s][0] for s in sc.eyeballs if s != side] + [sc.eyeballs[s][1] for s in sc.eyeballs if s != side]
        for o in tolti + altri:
            o.visible_camera = False
        sc.sc.render.film_transparent = True
        render(sc, man["occhi"][lato]["box"], p)
        a, b = (sc.project(ctr + Vector((k * rad * 0.52, -rad * 0.85, 0))) for k in (0, 1))
        sclera_pulita(p, man["occhi"][lato]["box"], man["occhi"][lato]["centro"], abs(b[0] - a[0]),
                      1.0 if lato == "sx" else 0.8)              # la luce viene da sinistra
        sc.mostra("tutto")
        bpy.data.objects.remove(fondo)
        print(p, flush=True)

    # 3. le palpebre: i bulbi sono «holdout», cioè buchi trasparenti da cui face.py fa vedere
    #    il bulbo spostato dallo sguardo
    sc.mostra("testa")
    for side in sc.eyeballs:
        for o in sc.eyeballs[side][:2]:
            o.is_holdout = True
    for lato, (side, nome, sx) in LATI.items():
        box = man["occhi"][lato]["box"]
        voci = [(f"occhio-{lato}-{k}.png", {f"eye-{nome}-closure": v}, v) for k, v in enumerate(PALPEBRE)]
        man["occhi"][lato]["livelli"] = PALPEBRE
        man["occhi"][lato]["chiuso"] = [n for n, _, _ in voci]
        if lato == "dx":
            st = [(f"occhio-dx-strana-{k}.png", {"palpebra-strana.L": v * ODD_LID}, v * 0.6) for k, v in enumerate(STRANA)]
            man["occhi"][lato]["strana"] = [n for n, _, _ in st]
            man["occhi"][lato]["livelli_strana"] = STRANA
            voci += st
        else:
            voci.append(("occhio-sx-aperto.png", {"eye-right-opened-up": 0.35}, 0.0))
            man["occhi"][lato]["aperto"] = "occhio-sx-aperto.png"
        eb, co, ctr, rad = sc.eyeballs[side]
        for nome_f, keys, chiusa in voci:
            p = tieni(nome_f, opt)
            if p:
                # la palpebra che scende passerebbe dentro il bulbo (le palpebre di MakeHuman
                # sono fatte per un occhio più piccolo): il buco si stringe e arretra con lei
                k = 1 - 0.12 * chiusa
                for o in (eb, co):
                    o.scale = (k, k, k)
                    o.location = ctr + Vector((0, 0.002 * chiusa, 0))
                sc.set_pose(keys)
                render(sc, box, p)
                print(nome_f, flush=True)
        for o in (eb, co):
            o.scale = (1, 1, 1)
            o.location = ctr
    for side in sc.eyeballs:
        for o in sc.eyeballs[side][:2]:
            o.is_holdout = False

    # 4. le sopracciglia
    for lato, (side, nome, sx) in LATI.items():
        man["sopracciglia"][lato]["livelli"] = SOPRACCIGLIA
        man["sopracciglia"][lato]["file"] = []
        for k, b in enumerate(SOPRACCIGLIA):
            nome_f = f"sopracciglio-{lato}-{k}.png"
            man["sopracciglia"][lato]["file"].append(nome_f)
            p = tieni(nome_f, opt)
            if p:
                sc.set_pose(chiavi_sopracciglio(nome, b))
                render(sc, man["sopracciglia"][lato]["box"], p)
                print(nome_f, flush=True)

    # 5. la bocca: ogni forma, più o meno aperta, con ogni sorriso
    forme = [("chiusa", (.64, 0.0, 0.0))]
    for v, (w, r, aperture) in BOCCA.items():
        forme += [(f"{v}{k}", (w, h, r)) for k, h in enumerate(aperture)]
    # sono tante (126): bastano meno campioni, la differenza dopo il denoise non si vede
    sc.sc.cycles.samples = min(opt["campioni"], 40)
    for nome_v, (w, h, r) in forme:
        files = []
        for k, s in enumerate(SORRISI):
            nome_f = f"bocca-{nome_v}-{k}.png"
            files.append(nome_f)
            p = tieni(nome_f, opt)
            if p:
                sc.set_pose(chiavi_bocca(w, h, r, s))
                render(sc, man["bocca"]["box"], p)
                print(nome_f, flush=True)
        man["bocca"]["forme"].append({"nome": nome_v, "w": w, "h": h, "r": r, "file": files})

    # 6. per face.py: quanto si sposta l'occhio, la sagoma, il fondo
    sc.mostra("tutto")
    eb, co, ctr, rad = sc.eyeballs["l"]
    a = sc.project(ctr + Vector((0, -rad, 0)))
    b = sc.project(ctr + Vector((rad * math.sin(math.radians(12)), -rad * math.cos(math.radians(12)), 0)))
    man["sguardo_px"] = round(abs(b[0] - a[0]) / 5.0, 3)     # 5 unità di FaceModel = 12 gradi
    man["punti"] = {"occhi": [man["occhi"][l]["centro"] for l in ("sx", "dx")],
                    "bocca": list(sc.project(Vector((0, -0.135, 0.628))))}
    man["sagoma"] = sagoma(sc, opt)
    base = os.path.join(DEST, "base.png")
    if os.path.exists(base):
        im = Image.open(base).convert("RGBA")
        im.alpha_composite(Image.open(os.path.join(DEST, "testa.png")), tuple(TESTA[:2]))
        im = im.convert("RGB")
        man["fondo"] = list(im.getpixel((12, 12)))          # in alto a sinistra: il fondo
        icona(sc, im)
    with open(os.path.join(DEST, "volto3d.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, indent=1)
    print(f"fatto in {(time.time() - t0) / 60:.1f} minuti", flush=True)


def sagoma(sc, opt):
    """Punti del contorno della figura (per la materializzazione): un render piccolo senza
    sfondo, poi i pixel del bordo."""
    cache = os.path.join(sc.tmpdir, "sagoma.png")
    nascosti = [o for o in bpy.data.objects if o.name == "sfondo"]
    for o in nascosti:
        o.hide_render = True
    r = sc.sc.render
    old = (r.resolution_percentage, sc.sc.cycles.samples, r.film_transparent)
    r.resolution_percentage, sc.sc.cycles.samples, r.film_transparent = 20, 4, True
    sc.set_pose({})
    r.filepath = cache
    bpy.ops.render.render(write_still=True)
    r.resolution_percentage, sc.sc.cycles.samples, r.film_transparent = old
    for o in nascosti:
        o.hide_render = False
    a = np.asarray(Image.open(cache).getchannel("A")) > 128
    bordo = a & ~(np.roll(a, 1, 0) & np.roll(a, -1, 0) & np.roll(a, 1, 1) & np.roll(a, -1, 1))
    ys, xs = np.nonzero(bordo)
    k = LATO / a.shape[0]
    pts = [(float(x * k), float(y * k)) for x, y in zip(xs, ys) if y * k < LATO - 8]
    rng = np.random.default_rng(7)
    sel = rng.choice(len(pts), size=min(220, len(pts)), replace=False)
    return [[round(pts[i][0], 1), round(pts[i][1], 1)] for i in sorted(sel)]


def icona(sc, im):
    """Il ritratto ritagliato in un cerchio con l'anello Rosa 300: un PNG di 512 px dentro
    un SVG (il programma e il pacchetto usano l'icona scalabile)."""
    cx, cy = sc.project(Vector((0, -0.05, 0.705)))
    r = 300
    im = im.convert("RGBA").crop((int(cx - r), int(cy - r), int(cx + r), int(cy + r))).resize((512, 512), Image.LANCZOS)
    mask = Image.new("L", (2048, 2048), 0)
    ImageDraw.Draw(mask).ellipse((24, 24, 2024, 2024), fill=255)
    im.putalpha(mask.resize((512, 512), Image.LANCZOS))
    anello = Image.new("RGBA", (2048, 2048), (0, 0, 0, 0))
    ImageDraw.Draw(anello).ellipse((24, 24, 2024, 2024), outline=(0xf2, 0xa7, 0xc8, 255), width=44)
    im.alpha_composite(anello.resize((512, 512), Image.LANCZOS))
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    dati = base64.b64encode(buf.getvalue()).decode("ascii")
    with open(ICONA, "w", encoding="utf-8") as f:
        f.write(f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="128" height="128" viewBox="0 0 128 128">
  <title>RuscaLLisse</title>
  <desc>Icona di RuscaLLisse: Ellittica, il volto 3D. Generata da branding/generators/ruscallisse-volto-3d/genera_volto_3d.py.</desc>
  <image width="128" height="128" xlink:href="data:image/png;base64,{dati}"/>
</svg>
''')


if __name__ == "__main__":
    main()
