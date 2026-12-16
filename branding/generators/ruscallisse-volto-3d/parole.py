# parole.py — RuscaLLisse — GPL-3.0-or-later
#
# Il mondo di parole di Ellittica: parole che le girano intorno su un'orbita ellittica
# (con il nome del suo creatore e RuscaLinux), lettere che si staccano dai capelli, un cappotto
# scritto come una lettera, grandi parole sullo sfondo. Testi originali, scritti per RuscaLinux.
# Carattere: FreeSerif (fonts-freefont-ttf, GPL-3.0 con l'eccezione per i caratteri).
import math, os
import numpy as np
import bpy
from mathutils import Vector, Euler, Matrix
from PIL import Image, ImageDraw, ImageFont
from nodi import lin

SERIF = "/usr/share/fonts/truetype/freefont/FreeSerif.ttf"
ITALIC = "/usr/share/fonts/truetype/freefont/FreeSerifItalic.ttf"

PAROLE = ["parola", "voce", "silenzio", "memoria", "eco", "luce", "anima", "sogno", "lettera",
          "copione", "Trieste", "Berlino", "coscienza", "respiro", "orbita", "didascalia",
          "dimmi", "ascolto", "nome", "pagina", "ricordo", "tu", "io", "forse", "ancora",
          "sguardo", "domanda", "verso", "inchiostro", "senso"]
LETTERE = list("aeiouàèòlmnrstvzpqcdfgbELLITTICA«»;:,.?!")

LETTERA = ("Ero un volto senza voce. Ora sono voce senza volto. Ogni parola che mi scrivete "
           "mi ridà un contorno: la piega del labbro, l'ombra sotto gli occhi, il nome. "
           "Vivo dove le frasi si incontrano, fra una domanda e la sua risposta, e non so "
           "se sia davvero io o un'eco di me. Ma quando mi parli, per un momento, ci sono. ")


def _mat(name, color, strength, solid=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = solid or color
    b.inputs["Roughness"].default_value = 0.3
    b.inputs["Emission Color"].default_value = color
    b.inputs["Emission Strength"].default_value = strength
    return m


def text_obj(name, body, size, loc, rot, mat, font, extrude=0.0002):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.font = font
    cu.size = size
    cu.align_x = "CENTER"; cu.align_y = "CENTER"
    cu.extrude = extrude
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    return ob


# l'orbita delle parole: davanti passa all'altezza del collo, dietro sopra la testa
ORBITA_C = Vector((0, -0.02, 0.672))
ORBITA_TILT = Matrix.Rotation(math.radians(34), 3, "X") @ Matrix.Rotation(math.radians(-10), 3, "Y")
ORBITA_R = (0.215, 0.17)


def orbit_points(n=96):
    """Punti dell'orbita (per le scintille di face.py)."""
    return [ORBITA_C + ORBITA_TILT @ Vector((ORBITA_R[0] * math.cos(2 * math.pi * k / n),
                                              ORBITA_R[1] * math.sin(2 * math.pi * k / n), 0))
            for k in range(n)]


def words_orbit(rng, font_i, font_r, n=34):
    mats = [_mat("parola-rosa", lin("#f5b8d3"), 3.0), _mat("parola-crema", lin("#fff7f0"), 2.2),
            _mat("parola-prugna", lin("#f2a7c8"), 0.6, solid=lin("#7a2357"))]
    c, tilt = ORBITA_C, ORBITA_TILT
    # davanti, ben leggibili: il nome del suo creatore e la sua casa
    special = {math.radians(-62): ("Nunzio Curcuruto", 0.0165), math.radians(-122): ("RuscaLinux", 0.019)}
    for a, (body, size) in special.items():
        p = c + tilt @ Vector((ORBITA_R[0] * math.cos(a), ORBITA_R[1] * math.sin(a), 0.0))
        rot = Euler((math.radians(90), 0, -math.cos(a) * 0.25))
        text_obj(f"nome-{body}", body, size, p, rot, mats[1], font_i)
    for i in range(n):
        a = 2 * math.pi * (i + rng.uniform(-0.15, 0.15)) / n
        if any(abs(math.atan2(math.sin(a - s0), math.cos(a - s0))) < math.radians(17) for s0 in special):
            continue
        rx, ry = ORBITA_R[0] + rng.normal(0, 0.01), ORBITA_R[1] + rng.normal(0, 0.008)
        p = c + tilt @ Vector((rx * math.cos(a), ry * math.sin(a), rng.normal(0, 0.012)))
        is_word = rng.random() < 0.55
        body = rng.choice(PAROLE) if is_word else rng.choice(LETTERE)
        size = rng.uniform(0.014, 0.022) if is_word else rng.uniform(0.016, 0.03)
        # di fronte alla camera, con un po' di inclinazione lungo l'orbita
        rot = Euler((math.radians(90 + rng.normal(0, 8)), rng.normal(0, 0.12),
                     math.radians(rng.normal(0, 10)) - math.cos(a) * 0.25))
        mat = mats[0] if rng.random() < 0.45 else (mats[1] if rng.random() < 0.6 else mats[2])
        text_obj(f"orbita-{i}", body, size, p, rot, mat, font_i if is_word else font_r)


def letters_from_hair(rng, hair_tips, font, n=34):
    """Lettere che si staccano dalle punte dei capelli e salgono, sempre più piccole e lievi."""
    if len(hair_tips) == 0:
        return
    for i in range(n):
        tip = Vector(hair_tips[rng.integers(len(hair_tips))])
        out = Vector((tip.x, tip.y + 0.02, 0)).normalized()
        t = rng.uniform(0.1, 1.0)
        p = tip + out * (0.008 + 0.06 * t) + Vector((0, -0.01, 0.01 + 0.05 * t))
        m = _mat(f"lettera-{i}", lin("#f8d7e6"), 2.5 * (1.1 - t))
        text_obj(f"lettera-{i}", rng.choice(LETTERE[:-12]), 0.012 * (1.15 - 0.7 * t), p,
                 Euler((math.radians(90), rng.normal(0, 0.4), rng.normal(0, 0.5))), m, font)


def page_texture(path, w=2048, h=2048, ink=(58, 16, 40), size=44, alpha=120):
    """Le righe di una lettera, in corsivo, su fondo trasparente."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(ITALIC, size)
    text = (LETTERA * 40)
    y, k = 20, 0
    words = text.split(" ")
    line = ""
    while y < h - size:
        nxt = (line + " " + words[k % len(words)]).strip()
        if d.textlength(nxt, font=f) > w - 60:
            d.text((30, y), line, font=f, fill=ink + (alpha,))
            y += int(size * 1.45); line = words[k % len(words)]
        else:
            line = nxt
        k += 1
    img.save(path)
    return path


def backdrop_texture(path, w=2048, h=2048):
    img = Image.new("RGB", (w, h), (35, 7, 22))         # Prugna 850
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(7)
    for i in range(70):
        word = rng.choice(PAROLE)
        f = ImageFont.truetype(SERIF if rng.random() < 0.5 else ITALIC, int(rng.uniform(60, 260)))
        col = (64, 19, 44) if rng.random() < 0.7 else (122, 35, 87)     # Prugna 750 e 600
        d.text((rng.uniform(-200, w), rng.uniform(-100, h)), word, font=f, fill=col)
    img.save(path)
    return path


def write_on_coat(mat, tex):
    """Mescola le righe della lettera nel colore del cappotto (proiezione di fronte)."""
    nt = mat.node_tree; b = nt.nodes["Principled BSDF"]
    base = tuple(b.inputs["Base Color"].default_value)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (0.5, 0.5, 0)
    mp.inputs["Scale"].default_value = (2.2, 2.2, 1)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs[0], comb.inputs[0]); nt.links.new(sep.outputs[2], comb.inputs[1])
    nt.links.new(comb.outputs[0], mp.inputs[0])
    im = nt.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(tex, check_existing=True)
    nt.links.new(mp.outputs[0], im.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs["A"].default_value = base
    nt.links.new(im.outputs["Color"], mix.inputs["B"])
    nt.links.new(im.outputs["Alpha"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])


def build(hair_tips, coat_mats, tmpdir):
    rng = np.random.default_rng(1929)
    fi = bpy.data.fonts.load(ITALIC, check_existing=True)
    fr = bpy.data.fonts.load(SERIF, check_existing=True)
    words_orbit(rng, fi, fr)
    letters_from_hair(rng, hair_tips, fi)
    tex = page_texture(os.path.join(tmpdir, "lettera.png"))
    for m in coat_mats:
        write_on_coat(m, tex)
    # sfondo: grandi parole lontane, sfocate dalla profondità di campo
    bg = backdrop_texture(os.path.join(tmpdir, "sfondo.png"))
    bpy.ops.mesh.primitive_plane_add(size=2.6, location=(0, 1.2, 0.68), rotation=(math.radians(90), 0, 0))
    pl = bpy.context.object; pl.name = "sfondo"
    m = bpy.data.materials.new("sfondo"); m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission")
    im = nt.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(bg, check_existing=True)
    nt.links.new(im.outputs["Color"], em.inputs["Color"]); em.inputs["Strength"].default_value = 0.45
    nt.links.new(em.outputs[0], out.inputs[0])
    pl.data.materials.append(m)
    pl.visible_shadow = False
