# scena.py — RuscaLLisse — GPL-3.0-or-later
#
# La scena di Ellittica in Blender: pelle e trucco, occhi, ciglia e sopracciglia (peli veri),
# capelli, denti, abiti, gioielli, sfondo, luci e camera. La scena si costruisce una
# volta (Scena()); set_pose() cambia le chiavi di forma e rifà ciglia e sopracciglia, che
# seguono la pelle. Il trucco segue la pelle da solo (coordinate di riposo, attributo "rest").
import math
import os
import numpy as np
import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import mh
import testa
from nodi import S, xyz, mix_color, lin, noise, image_mask

TEX = os.path.join(mh.DATA, "textures")
KOHL, SHADOW, LIPS = lin("#331428"), lin("#7a526e"), lin("#8e1f48")

# sopracciglia anni Venti, ma morbide: u = distanza dal centro dell'occhio verso l'esterno;
# picco a due terzi, coda che scende oltre l'angolo dell'occhio
BROW_U0, BROW_U1, BROW_XP, BROW_ZP = -0.015, 0.030, 0.009, 0.0168
BROW_KIN, BROW_KOUT = 10.0, 27.0
BROW_COL = lin("#3b2026")

# camera e inquadratura del ritratto (spazio del volto di face.py: 1000 x 1000)
LOOK = Vector((0, -0.06, 0.665))
DIST = 1.15
FOCUS = Vector((0, -0.125, 0.69))


def brow_arc(u, cz):
    k = BROW_KIN if u < BROW_XP else BROW_KOUT
    return cz + BROW_ZP - k * (u - BROW_XP) ** 2


def _brow_arc_shader(u, cz):
    k = u.smooth(BROW_XP - 0.002, BROW_XP + 0.002) * (BROW_KOUT - BROW_KIN) + BROW_KIN
    return k * -1 * (u - BROW_XP) * (u - BROW_XP) + (cz + BROW_ZP)


# ---------------------------------------------------------------- materiali
def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    return m, nt, nt.nodes["Principled BSDF"]


def skin_material(eyes):
    """Pelle calda con un velo di cipria rosa, trucco anni Venti dipinto sulla pelle a riposo."""
    m, nt, b = new_mat("pelle")
    x, y, z, tc = xyz(nt, "rest")
    _x, _y, z_now, _tc = xyz(nt)                 # dove sta adesso (con le chiavi di forma)
    scesa = z - z_now                             # quanto è scesa la pelle: la palpebra che si chiude
    front = y.smooth(-0.07, -0.10)          # solo la parte davanti del viso

    def ellipse(cx, cz, rx, rz):
        return (((x - cx) / rx) ** 2 + ((z - cz) / rz) ** 2).sqrt()

    var = S(nt, noise(nt, tc.outputs["Object"], 60, 3, 0.6))
    base = mix_color(nt, var, (0.56, 0.34, 0.26, 1), (0.63, 0.40, 0.31, 1))
    cheeks = None
    for sx in (1, -1):
        c = (1 - ellipse(sx * 0.040, 0.660, 0.022, 0.016).smooth(0.2, 1.0)) * front
        cheeks = c if cheeks is None else cheeks.max(c)
    base = mix_color(nt, cheeks * 0.5, base, (0.66, 0.30, 0.34, 1))

    # occhi: ombretto sfumato, rima di kohl allungata all'esterno, kohl sbavato sotto
    shadow = kohl = lids = None
    for side, (c, r) in eyes.items():
        sx = 1 if side == "l" else -1
        cx, cz = c[0], c[2] - 0.0005
        u = (x - cx) * sx
        v = z - cz
        sh = (1 - (((u - 0.002) / 0.024) ** 2 + ((v - 0.004) / 0.016) ** 2).sqrt().smooth(0.35, 1.0))
        sh = sh * (v + 0.006).smooth(-0.004, 0.004) * front
        d = (((u - 0.0005) / 0.0165) ** 2 + (v / 0.0085) ** 2).sqrt()
        rim = d.smooth(0.72, 0.92) * (1 - d.smooth(1.0, 1.5))
        wing = (1 - ((v + 0.0010 + (u - 0.012) * 0.12).abs()
                     / (0.0034 - (u - 0.012).max(0) * 0.2).max(0.0004)).smooth(0.45, 1.0)) \
            * u.smooth(0.008, 0.012) * (1 - u.smooth(0.021, 0.027))
        smudge = (1 - (((u - 0.002) / 0.019) ** 2 + ((v + 0.006) / 0.009) ** 2).sqrt().smooth(0.5, 1.05)) \
            * (1 - v.smooth(-0.006, 0.0)) * 0.55
        k = (rim.max(wing.clamp()).max(smudge)) * front
        # la palpebra pesante: l'ombretto è pieno sulla palpebra di sopra, che a occhio chiuso
        # copre l'occhio (come nei ritratti del muto)
        lidband = 1 - (((u - 0.001) / 0.019) ** 2 + ((v - 0.010) / 0.0075) ** 2).sqrt().smooth(0.55, 1.0)
        # e la parte della palpebra che a occhio aperto sta dentro, nascosta: stesso ombretto,
        # così quando la palpebra scende si vede una palpebra sola, truccata
        near = 1 - (((u - 0.001) / 0.022) ** 2 + ((v - 0.006) / 0.016) ** 2).sqrt().smooth(0.7, 1.0)
        lid = (lidband.max(1 - d.smooth(0.55, 0.85)).max(scesa.smooth(0.0015, 0.005) * near)) * front
        sh = sh.max(lid * 0.95)
        lids = lid if lids is None else lids.max(lid)
        shadow = sh if shadow is None else shadow.max(sh)
        kohl = k if kohl is None else kohl.max(k)
    grain = S(nt, noise(nt, tc.outputs["Object"], 900, 2, 0.5))
    base = mix_color(nt, (shadow * 0.85).clamp(), base, SHADOW)
    base = mix_color(nt, (lids * 0.55).clamp(), base, lin("#4f2c45"))      # la palpebra, più scura
    base = mix_color(nt, (kohl * (grain * 0.3 + 0.75)).clamp(), base, KOHL)

    # l'ombra di matita sotto i peli delle sopracciglia (i peli sono curve: brow_strands)
    brows = None
    for side, (c, r) in eyes.items():
        sx = 1 if side == "l" else -1
        u = (x - c[0]) * sx
        arc = _brow_arc_shader(u, c[2])
        t = ((u - BROW_U0) / (BROW_U1 - BROW_U0)).clamp()
        width = 0.0017 - t * 0.0011
        line = 1 - ((z - arc).abs() / width).smooth(0.15, 1.0)
        span = u.smooth(BROW_U0 - 0.002, BROW_U0 + 0.003) * (1 - u.smooth(BROW_U1 - 0.004, BROW_U1 + 0.001))
        br = line * span * front * (1 - t * 0.45)
        brows = br if brows is None else brows.max(br)
    base = mix_color(nt, (brows * (grain * 0.3 + 0.7)).clamp(), base, BROW_COL)

    # labbra e interno della bocca dalle maschere UV di MakeHuman
    lips = image_mask(nt, os.path.join(TEX, "mpfb_lips.jpg")).smooth(0.35, 0.6)
    base = mix_color(nt, lips, base, LIPS)
    inner = image_mask(nt, os.path.join(TEX, "mpfb_inside-mouth.jpg")).smooth(0.2, 0.6)
    base = mix_color(nt, inner, base, (0.10, 0.02, 0.025, 1))

    # la cute sotto i capelli, prugna scuro: fra le ciocche non si vede la pelle
    phi = x.atan2(-(y + 0.025))
    c = (phi + math.pi / 2).sin()
    zh = 0.703 + c.max(0) * 0.047 - ((-c).max(0) ** 1.3) * 0.063
    base = mix_color(nt, z.smooth(zh - 0.002, zh + 0.010), base, lin("#3a1028"))
    # pieghe un po' più rosse, naso e orecchie appena rosati
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 8
    ao.inputs["Distance"].default_value = 0.01
    base = mix_color(nt, (1 - S(nt, ao.outputs["AO"])) * 0.6, base, (0.45, 0.16, 0.14, 1))
    nose = (1 - (((x / 0.012) ** 2) + (((z - (eyes["l"][0][2] - 0.030)) / 0.014) ** 2)).sqrt()
            .smooth(0.3, 1.0)) * front
    ears = x.abs().smooth(0.072, 0.085)
    base = mix_color(nt, (nose * 0.12 + ears * 0.3).clamp(), base, (0.62, 0.30, 0.28, 1))
    nt.links.new(base, b.inputs["Base Color"])
    b.inputs["Subsurface Weight"].default_value = 1.0
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.3)
    b.inputs["Subsurface Scale"].default_value = 0.0022
    nt.links.new((0.55 - lips * 0.2 - kohl * 0.05).sock, b.inputs["Roughness"])
    nt.links.new((lips * 0.12).sock, b.inputs["Coat Weight"])
    b.inputs["Coat Roughness"].default_value = 0.25
    b.inputs["Specular IOR Level"].default_value = 0.45
    pores = nt.nodes.new("ShaderNodeTexVoronoi")
    pores.inputs["Scale"].default_value = 2600
    nt.links.new(tc.outputs["Object"], pores.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.0002
    fine = S(nt, noise(nt, tc.outputs["Object"], 700, 4, 0.6))
    nt.links.new((S(nt, pores.outputs["Distance"]) * 0.6 + fine * 0.4).sock, bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    # il busto da solo (strato «base»): la testa sopra il collo sparisce per la camera, ma
    # fa ancora ombra. Lo accende Scena.mostra().
    taglia = nt.nodes.new("ShaderNodeValue")
    taglia.name = "taglia-testa"
    taglia.outputs[0].default_value = 0.0
    lp = nt.nodes.new("ShaderNodeLightPath")
    via = z.smooth(0.603, 0.605).max(z.smooth(0.583, 0.585) * y.smooth(-0.084, -0.086))
    via = via * S(nt, taglia.outputs[0]) * S(nt, lp.outputs["Is Camera Ray"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(via.sock, mix.inputs[0])
    nt.links.new(b.outputs[0], mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return m


def eye_material(radius):
    """Bulbo: sclera, iride grigio-lilla con le fibre, anello scuro, pupilla grande."""
    m, nt, b = new_mat("occhio")
    x, y, z, tc = xyz(nt)
    rr = (x * x + z * z).sqrt() / radius
    front = (-y).smooth(0.0, radius * 0.3)
    iris_r, pupil_r = 0.50, 0.24
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new((x.atan2(z) * 30).sock, comb.inputs[0])
    nt.links.new((rr * 6).sock, comb.inputs[1])
    fib = S(nt, noise(nt, comb.outputs[0], 1.0, 6, 0.7))
    iris = mix_color(nt, fib, lin("#4f4859"), lin("#a59cb6"))
    iris = mix_color(nt, rr.smooth(iris_r * 0.72, iris_r * 0.97), iris, lin("#211b29"))
    iris = mix_color(nt, (1 - rr.smooth(pupil_r, pupil_r + 0.12)) * 0.5, iris, lin("#d8c890"))
    sn = S(nt, noise(nt, tc.outputs["Object"], 300, 3, 0.6))
    sclera = mix_color(nt, sn * 0.25 + rr.smooth(0.5, 1.0) * 0.4, (0.60, 0.56, 0.54, 1), (0.55, 0.40, 0.38, 1))
    col = mix_color(nt, (1 - rr.smooth(iris_r - 0.015, iris_r + 0.01)) * front, sclera, iris)
    col = mix_color(nt, (1 - rr.smooth(pupil_r - 0.01, pupil_r + 0.005)) * front, col, (0.004, 0.004, 0.005, 1))
    nt.links.new(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.35
    b.inputs["Subsurface Weight"].default_value = 0.3
    b.inputs["Subsurface Scale"].default_value = 0.002
    return m


def flat_mat(name, color, rough=0.5, sss=0.0, coat=0.0):
    m, nt, b = new_mat(name)
    b.inputs["Base Color"].default_value = color if len(color) == 4 else color + (1,)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Scale"].default_value = 0.002
    return m


def hair_material():
    """Prugna scuro con riflessi ciliegia."""
    m = bpy.data.materials.new("capelli")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    h = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    h.parametrization = "COLOR"
    info = nt.nodes.new("ShaderNodeHairInfo")
    nt.links.new(mix_color(nt, S(nt, info.outputs["Random"]) ** 1.6, lin("#12050c"), lin("#3e1429")),
                 h.inputs["Color"])
    h.inputs["Roughness"].default_value = 0.30
    h.inputs["Radial Roughness"].default_value = 0.40
    h.inputs["Random Roughness"].default_value = 0.25
    nt.links.new(h.outputs[0], out.inputs[0])
    return m


# ---------------------------------------------------------------- peli
def make_curves(name, strands, radius_root, radius_tip, mat):
    """strands: lista di array (n,3). Un oggetto Curves (peli) per Cycles."""
    cv = bpy.data.hair_curves.new(name)
    sizes = [len(s) for s in strands]
    cv.add_curves(sizes)
    pos = np.concatenate(strands).astype(np.float32)
    cv.attributes["position"].data.foreach_set("vector", pos.ravel())
    rad = np.concatenate([np.linspace(radius_root, radius_tip, n) for n in sizes]).astype(np.float32)
    if "radius" not in cv.attributes:
        cv.attributes.new("radius", "FLOAT", "POINT")
    cv.attributes["radius"].data.foreach_set("value", rad)
    cv.materials.append(mat)
    ob = bpy.data.objects.new(name, cv)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def lash_strands(rim, center, n, length, lift, rng, lower=False, closed=0.0):
    """Ciglia lungo la rima, più lunghe verso l'esterno come le ciglia finte degli anni Venti.
    closed (0..1): quanto è chiusa la palpebra; chiusa, le ciglia scendono in avanti."""
    seg = np.linalg.norm(np.diff(rim, axis=0), axis=1)
    t = np.concatenate([[0], np.cumsum(seg)]); t /= t[-1]
    out = []
    for i in range(n):
        s = min(max((i + rng.uniform(-0.4, 0.4)) / (n - 1), 0), 1)
        p = np.array([np.interp(s, t, rim[:, k]) for k in range(3)])
        outw = p - center; outw /= np.linalg.norm(outw)
        up = np.array([0, 0, -1.0 if lower else 1.0])
        side = np.sign(p[0] - center[0]) * np.array([1.0, 0, 0])
        L = length * (0.55 + 0.6 * math.sin(math.pi * min(1, 0.15 + 0.85 * s)) ** 0.7) * rng.uniform(0.85, 1.1)
        if lower:
            d = 0.35 * outw + np.array([0, -1.0, 0]) + 0.1 * up + 0.25 * side * s
            bend = up * lift / 6
        else:
            # aperta: in avanti e in su; chiusa: in avanti e in giù, sopra la guancia
            k = min(1.0, closed)
            d = 0.35 * (1 - k) * outw + np.array([0, -1.0, 0]) + (0.1 - 0.7 * k) * up + 0.25 * side * s
            bend = up * lift * (1 - 1.6 * k) / 6
        d /= np.linalg.norm(d)
        pts = [p]
        q = p.copy()
        for k in range(1, 7):
            d = d + bend
            d /= np.linalg.norm(d)
            q = q + d * L / 6
            pts.append(q.copy())
        out.append(np.array(pts))
    return out


def brow_strands(body, eyes, P_eval, rng, per_side=340):
    """Peli corti che seguono l'arco: in su all'inizio, poi distesi verso la coda.
    Le radici stanno sulla pelle a riposo e si spostano con le chiavi di forma."""
    Pb = np.array([v.co for v in body.data.vertices])
    polys = [tuple(p.vertices) for p in body.data.polygons]
    bvh = BVHTree.FromPolygons([tuple(v) for v in Pb], polys)
    out = []
    for side, (c, r) in eyes.items():
        sx = 1 if side == "l" else -1
        for i in range(per_side):
            t = rng.beta(1.3, 1.1)
            u = BROW_U0 + (BROW_U1 - BROW_U0) * t
            z = brow_arc(u, c[2]) + rng.normal(0, (0.0017 - t * 0.0011) * 0.45)
            hit, n, fi, d = bvh.ray_cast(Vector((c[0] + sx * u, -0.3, z)), Vector((0, 1, 0)))
            if hit is None:
                continue
            vs = list(polys[fi])
            w = np.array([1.0 / ((Vector(Pb[j]) - hit).length + 1e-5) for j in vs]); w /= w.sum()
            root = np.array(hit) + sum(wi * (P_eval[j] - Pb[j]) for wi, j in zip(w, vs))
            n = np.array(n)
            slope = (brow_arc(u + 0.002, c[2]) - brow_arc(u, c[2])) / 0.002
            along = np.array([sx, 0, slope]); along /= np.linalg.norm(along)
            mixu = max(0.0, 1 - t * 2.2)
            d0 = along * (1 - mixu) + np.array([0, 0, 1.0]) * mixu * 1.2 + rng.normal(0, 0.15, 3)
            d0 = d0 - n * d0.dot(n); d0 /= np.linalg.norm(d0) + 1e-9
            L = (0.0055 - 0.0025 * t) * rng.uniform(0.7, 1.1)
            pts = [root + n * 0.0001]
            for k in range(1, 6):
                pts.append(pts[-1] + d0 * L / 5 + n * (0.00025 if k < 3 else -0.0002))
            out.append(np.array(pts))
    return out


# ---------------------------------------------------------------- scena
class Scena:
    """Ellittica, costruita una volta. Le pose cambiano con set_pose()."""

    def __init__(self, tmpdir, res=1000, samples=96):
        import capelli
        import abiti as A
        import denti
        import sfondo
        self.tmpdir = tmpdir
        parts, eyes = testa.build()
        self.parts, self.eyes = parts, eyes
        sc = self.sc = bpy.context.scene
        body = self.body = parts["corpo"]
        body.data.materials.append(skin_material(eyes))
        sub = self.sub = body.modifiers.new("sub", "SUBSURF"); sub.levels = 1; sub.render_levels = 2
        # bocca: denti uno per uno, lingua, una cavità scura dietro le labbra
        for n in ("helper-upper-teeth", "helper-lower-teeth"):
            bpy.data.objects.remove(parts.pop(n))
        self.arcate = denti.build()
        self.lingua = parts["helper-tongue"]
        self.lingua.data.materials.append(flat_mat("lingua", (0.42, 0.13, 0.13), 0.4, 0.5))
        s2 = self.lingua.modifiers.new("sub", "SUBSURF"); s2.levels = 1; s2.render_levels = 2
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.016, location=(0, -0.106, 0.672), segments=32, ring_count=16)
        cav = bpy.context.object; cav.name = "cavita"; cav.scale = (1.3, 1.0, 0.85)
        bpy.ops.object.shade_smooth()
        cav.data.materials.append(flat_mat("gola", (0.06, 0.012, 0.015), 0.6))

        # occhi: bulbo e cornea con il rigonfiamento davanti
        self.eyeballs = {}
        em = cm = None
        for side, (c, r) in eyes.items():
            rad = r * 0.86
            c = c + np.array([0, 0.0016, 0])
            bpy.ops.mesh.primitive_uv_sphere_add(radius=rad, location=c, segments=64, ring_count=32)
            eb = bpy.context.object; eb.name = f"occhio-{side}"
            bpy.ops.object.shade_smooth()
            em = em or eye_material(rad)
            eb.data.materials.append(em)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=rad * 1.015, location=c, segments=64, ring_count=32)
            co = bpy.context.object; co.name = f"cornea-{side}"
            bpy.ops.object.shade_smooth()
            for v in co.data.vertices:
                if v.co.y < -rad * 0.55:
                    k = (-v.co.y - rad * 0.55) / (rad * 0.45)
                    v.co.y -= rad * 0.06 * k * k
            if cm is None:
                cm, nt, b = new_mat("cornea")
                b.inputs["Transmission Weight"].default_value = 1.0
                b.inputs["Roughness"].default_value = 0.0
                b.inputs["IOR"].default_value = 1.376
            co.data.materials.append(cm)
            self.eyeballs[side] = (eb, co, Vector(c), rad)

        # le radici delle ciglia: i vertici della pelle più vicini alle strisce di MakeHuman
        V, VT, F = testa.build_shape()
        Pb = np.array([v.co for v in body.data.vertices])
        self.lash_roots = []
        for side, (c, r) in eyes.items():
            for grp, lower in ((f"helper-{side}-eyelashes-2", False), (f"helper-{side}-eyelashes-1", True)):
                vs = sorted({v for f, _ in F[grp] for v in f})
                Q = mh.to_blender(V[vs])
                bins = np.linspace(Q[:, 0].min(), Q[:, 0].max(), 12)
                roots = []
                for a, b in zip(bins[:-1], bins[1:]):
                    msk = (Q[:, 0] >= a) & (Q[:, 0] <= b)
                    if msk.any():
                        qq = Q[msk]; roots.append(qq[np.argmin(np.linalg.norm(qq - c, axis=1))])
                idx = [int(np.argmin(np.linalg.norm(Pb - q, axis=1))) for q in roots]
                self.lash_roots.append((c, idx, lower))
        self.lash_mat = flat_mat("ciglia", (0.012, 0.008, 0.01), 0.4)
        self.brow_mat = flat_mat("peli-sopracciglia", BROW_COL, 0.5)
        self.curves = []

        # capelli, abiti, gioielli, sfondo
        self.capelli = make_curves("capelli", capelli.make_sleek(body), 0.00007, 0.00003, hair_material())
        pal = {"abito": A.fabric("velluto", lin("#7a2357"), sheen=1.0, rough=0.7, scale=1400, bump=0.15),
               "cappotto": A.fabric("lana", lin("#f6e4ec"), sheen=0.6, rough=0.9, scale=700, bump=0.4),
               "risvolto": A.fabric("risvolto", lin("#f8d7e6"), sheen=0.8, rough=0.7, scale=1100, bump=0.25)}
        A.dress_and_coat(body, pal)
        self.sfondo = sfondo.build()
        gold = A.metal("oro", (0.83, 0.62, 0.32, 1), 0.2)
        enamel = A.plain("smalto", lin("#7a2357"), 0.15, coat=1.0)
        pend, n = A.surface_point(body, (0, 0, 0.492), (0, 1, 0), 0.004)
        chain = []
        for k in range(41):
            a = (k / 40 - 0.5) * 2
            # davanti posa sul petto; ai lati gira intorno al collo e sparisce dietro
            f = max(0.0, abs(a) - 0.75) / 0.25
            g = math.radians(100 * f)
            z = 0.492 + 0.056 * min(1.0, abs(a) / 0.9) ** 1.6 + 0.010 * f
            q, _ = A.surface_point(body, (0.041 * abs(a) / 0.75 if f == 0 else 0.0, 0, z), (0, 1, 0),
                                   0.0035 + 0.0065 * min(1.0, abs(a) / 0.4))
            if f:
                d = Vector((math.sin(math.radians(48) + g), -math.cos(math.radians(48) + g), 0))
                q, _ = A.surface_point(body, Vector((0, -0.020, z)), -d, 0.0095)
            chain.append(Vector((math.copysign(q.x, a), q.y, q.z)))
        for _ in range(4):                           # niente spigoli dove gira intorno al collo
            chain[1:-1] = [(p + q * 2 + r) / 4 for p, q, r in zip(chain, chain[1:], chain[2:])]
        A.tube("catenina", chain, 0.00035, gold, res=4)
        A.orbit("ciondolo", pend + Vector((0, -0.001, -0.009)), 0.0085, 0.0052,
                Matrix.Rotation(math.radians(-18), 4, "Y"), 0.0007, gold, enamel, dot_t=0.62, dot_r=0.0016)
        # gli orecchini: l'aeroplanino di RuscaLinux, appeso sotto il caschetto
        paper = A.plain("carta", lin("#f6e4ec"), 0.6)
        edge = A.plain("bordo-prugna", lin("#3a1028"), 0.4)
        for sx in (1, -1):
            A.aeroplanino(f"orecchino-{'l' if sx > 0 else 'r'}", Vector((sx * 0.073, -0.052, 0.617)), 0.0065,
                          (math.radians(-12), math.radians(sx * 18), math.radians(sx * 10)), paper, edge, gold)

        # luce: da sinistra in alto e da dietro, come nei ritratti di studio
        target = Vector((0, -0.10, 0.665))

        def light(name, loc, energy, size, color):
            lt = bpy.data.lights.new(name, "AREA"); lt.energy = energy; lt.size = size; lt.color = color
            o = bpy.data.objects.new(name, lt); sc.collection.objects.link(o); o.location = loc
            o.rotation_euler = (target - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        light("chiave", (-0.7, -0.75, 1.05), 80, 1.0, (1.0, 0.86, 0.74))
        light("controluce", (0.35, 0.55, 0.95), 26, 0.35, (1.0, 0.66, 0.74))
        light("controluce2", (-0.4, 0.5, 0.85), 13, 0.35, (1.0, 0.66, 0.74))
        light("riempimento", (0.7, -0.7, 0.62), 1.5, 1.2, (0.95, 0.9, 1.0))
        sc.world = bpy.data.worlds.new("mondo"); sc.world.use_nodes = True
        sc.world.node_tree.nodes["Background"].inputs[0].default_value = lin("#230716")
        sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.25

        cam = self.cam = bpy.data.cameras.new("cam"); cam.lens = 85
        co = self.cam_ob = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
        co.location = LOOK + Vector((0, -DIST, 0.02))
        co.rotation_euler = (LOOK - co.location).to_track_quat("-Z", "Y").to_euler()
        cam.dof.use_dof = True
        cam.dof.focus_distance = (co.location - FOCUS).length
        cam.dof.aperture_fstop = 6.3

        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
        sc.cycles.seed = 1929
        sc.cycles.max_bounces = 8
        sc.cycles.transparent_max_bounces = 32
        # tanti render della stessa scena: Cycles tiene i dati fra un render e l'altro
        sc.render.use_persistent_data = True
        sc.render.resolution_x = sc.render.resolution_y = res
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        sc.view_settings.view_transform = "AgX"
        try:
            sc.view_settings.look = "AgX - Medium High Contrast"
        except TypeError:
            pass
        sc.view_settings.exposure = -0.8
        self.set_pose({})

    # -- pose
    def set_pose(self, keys):
        """Chiavi di forma (le altre a zero); ciglia e sopracciglia rifatte sulla pelle nuova."""
        kb = self.body.data.shape_keys.key_blocks
        for k in kb[1:]:
            k.value = 0.0
        for k, v in keys.items():
            kb[k].value = v
        # i denti di sotto e la lingua scendono con la mandibola (chiave mouth-open)
        a = kb["mouth-open"].value
        self.arcate[1].location = (0, 0.013 * a, -0.0215 * a)
        self.lingua.location = (0, 0.010 * a, -0.0170 * a)
        # ciglia e sopracciglia dipendono solo da occhi e sopracciglia: se quelle chiavi non
        # cambiano restano, e Cycles non ricostruisce i peli per ogni forma della bocca
        occhi = {k: v for k, v in keys.items() if k.startswith(("eye", "palpebra"))}
        if self.curves and occhi == self._occhi:
            return
        self._occhi = occhi
        for ob in self.curves:
            bpy.data.objects.remove(ob)
        self.sub.show_viewport = False
        dg = bpy.context.evaluated_depsgraph_get()
        P = np.array([v.co for v in self.body.evaluated_get(dg).data.vertices])
        self.sub.show_viewport = True
        rng = np.random.default_rng(1926)
        strands = []
        rest = np.array([v.co for v in self.body.data.vertices])
        lowers = {tuple(np.round(c, 5)): P[idx][np.argsort(P[idx][:, 0])]
                  for c, idx, lower in self.lash_roots if lower}
        for c, idx, lower in self.lash_roots:
            if lower:
                strands += lash_strands(P[idx], c, 40, 0.0045, -0.6, rng, lower=True)
            else:
                # quanto è scesa la rima di sopra (l'occhio aperto misura circa 9 mm)
                closed = float(np.clip((rest[idx, 2] - P[idx, 2]).mean() / 0.008, 0, 1))
                # la rima, in ordine da un angolo all'altro e senza scalini: quando la
                # palpebra scende i vertici possono incrociarsi
                rim = P[idx][np.argsort(P[idx][:, 0])]
                rim[1:-1, 1:] = (rim[:-2, 1:] + 2 * rim[1:-1, 1:] + rim[2:, 1:]) / 4
                if closed > 0.2:
                    # chiusa, la rima di sopra arriva su quella di sotto: le ciglia nascono lì
                    low = lowers[tuple(np.round(c, 5))]
                    lz = np.interp(rim[:, 0], low[:, 0], low[:, 2]) + 0.0008
                    ly = np.interp(rim[:, 0], low[:, 0], low[:, 1]) - 0.0008
                    k = (closed - 0.2) / 0.8 * 0.9
                    rim[:, 2] = rim[:, 2] * (1 - k) + lz * k
                    rim[:, 1] = rim[:, 1] * (1 - k) + ly * k
                strands += lash_strands(rim, c, 110, 0.0115, 0.9, rng, closed=closed)
        self.curves = [make_curves("ciglia", strands, 0.00013, 0.00002, self.lash_mat),
                       make_curves("sopracciglia", brow_strands(self.body, self.eyes, P, rng),
                                   0.00006, 0.000012, self.brow_mat)]
        for ob in self.curves:                       # come i capelli (mostra())
            ob.visible_camera = self.capelli.visible_camera

    # -- strati
    BUSTO = ("abito", "cappotto", "risvolto", "catenina", "ciondolo", "sfondo")

    def mostra(self, che):
        """Che cosa vede la camera: "tutto", "busto" (fondo, abiti e collo) o "testa" (con il
        fondo trasparente). Il resto non si vede ma fa ancora luce e ombra."""
        self.body.visible_camera = True              # la pelle si vede sempre (o è tagliata)
        for o in bpy.data.objects:
            if o.type not in ("MESH", "CURVES", "CURVE") or o == self.body:
                continue
            busto = o.name.startswith(self.BUSTO)
            o.visible_camera = che == "tutto" or busto == (che == "busto")
        nt = self.body.data.materials[0].node_tree
        nt.nodes["taglia-testa"].outputs[0].default_value = 1.0 if che == "busto" else 0.0
        self.sc.render.film_transparent = che == "testa"

    # -- dal mondo all'immagine
    def project(self, p):
        """Punto 3D -> (x, y) nello spazio 1000 x 1000 dell'immagine (y in basso)."""
        from bpy_extras.object_utils import world_to_camera_view
        v = world_to_camera_view(self.sc, self.cam_ob, Vector(p))
        return (v.x * 1000.0, (1 - v.y) * 1000.0)
