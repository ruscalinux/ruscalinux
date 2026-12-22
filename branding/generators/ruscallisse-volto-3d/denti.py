# denti.py — RuscaLLisse — GPL-3.0-or-later
#
# I denti di Ellittica, uno per uno: incisivi, canini e premolari lungo l'arcata, con la
# loro forma, piccole differenze di misura e di posizione, e la gengiva. Quelli di MakeHuman
# sono una fascia unica che da davanti sembra una dentiera.
import math
import numpy as np
import bpy
from nodi import S, xyz, mix_color, noise

# (larghezza, altezza, spessore, punta) in millimetri, dal centro verso l'esterno
SOPRA = [(8.0, 9.6, 3.4, 0.0), (6.3, 8.4, 3.1, 0.1), (7.2, 9.4, 3.8, 0.8), (6.6, 8.0, 5.0, 0.5),
         (6.3, 7.6, 5.2, 0.4), (8.6, 7.0, 6.0, 0.2)]
SOTTO = [(5.0, 8.0, 3.0, 0.0), (5.5, 8.0, 3.0, 0.0), (6.4, 9.0, 3.6, 0.6), (6.4, 8.0, 4.8, 0.4),
         (6.6, 7.6, 5.2, 0.3), (8.8, 7.0, 6.0, 0.2)]


def smalto():
    m = bpy.data.materials.new("smalto-denti")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    _x, _y, z, tc = xyz(nt)                       # z: -1 al taglio, +1 al colletto
    info = nt.nodes.new("ShaderNodeObjectInfo")
    caso = S(nt, info.outputs["Random"])
    nz = S(nt, noise(nt, tc.outputs["Object"], 3.0, 3, 0.6))
    col = mix_color(nt, z.smooth(-0.6, 1.0) * 0.75 + caso * 0.2, (0.60, 0.545, 0.47, 1), (0.50, 0.40, 0.29, 1))
    col = mix_color(nt, (1 - z.smooth(-1.0, -0.72)) * 0.45, col, (0.42, 0.42, 0.43, 1))   # il taglio, traslucido
    nt.links.new(col, b.inputs["Base Color"])
    nt.links.new((nz * 0.15 + 0.22).sock, b.inputs["Roughness"])
    b.inputs["Subsurface Weight"].default_value = 0.6
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.7, 0.45)
    b.inputs["Subsurface Scale"].default_value = 0.0012
    return m


def gengiva_mat():
    m = bpy.data.materials.new("gengiva")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.36, 0.10, 0.10, 1)
    b.inputs["Roughness"].default_value = 0.35
    b.inputs["Subsurface Weight"].default_value = 0.5
    b.inputs["Subsurface Scale"].default_value = 0.002
    return m


def _corona(punta, su):
    """Un dente in coordinate da -1 a 1: faccia davanti (-y) appena bombata, angoli tondi,
    più stretto al colletto; su = 1 se il taglio sta in basso (arcata di sopra)."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=1)
    o = bpy.context.object
    for v in o.data.vertices:
        c = np.array(v.co)
        # superquadrica: un blocco con gli spigoli molto arrotondati
        q = np.sign(c) * np.abs(c) ** 0.55
        x, y, z = q
        x *= 1 - 0.20 * max(0.0, z) ** 1.5              # il colletto è più stretto
        y *= 1 - 0.35 * max(0.0, -z)                    # il taglio è più sottile
        z += (punta * 0.32 * abs(x)) if z < 0 else 0.0  # canini a punta
        v.co = (x, y, z * su)
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    return o


def _arcata(nome, denti, y0, z0, su, k_curva, mat, gmat, rng, scala):
    """z0: la quota del taglio. Restituisce gli oggetti."""
    out, bordo = [], []
    for lato in (1, -1):
        s = 0.0
        x = y = 0.0
        ang = 0.0
        for i, (w, h, d, punta) in enumerate(denti):
            w, h, d = (q * 0.001 * scala * rng.uniform(0.97, 1.03) for q in (w, h, d))
            # avanza lungo l'arcata: y = y0 + k x^2
            for _ in range(20):
                ang = math.atan(2 * k_curva * x)
                x += math.cos(ang) * w / 40
            cx, a = x, math.atan(2 * k_curva * x)
            for _ in range(20):
                ang = math.atan(2 * k_curva * x)
                x += math.cos(ang) * (w + 0.00012) / 40
            cy = y0 + k_curva * cx * cx
            o = _corona(punta, su)
            o.name = f"dente-{nome}-{'l' if lato > 0 else 'r'}{i}"
            o.scale = (w / 2 * 1.02, d / 2, h / 2)
            corto = 0.0007 if i == 1 else 0.0           # gli incisivi laterali, un po' più corti
            dz = corto + rng.uniform(0, 0.00025) + 0.0004 * max(0, i - 2)
            o.location = (lato * cx, cy + d / 2 + rng.uniform(-0.0002, 0.0002), z0 + su * (h / 2 + dz))
            o.rotation_euler = (su * math.radians(-7 + rng.uniform(-1.5, 1.5)),
                                math.radians(rng.uniform(-1.6, 1.6)), lato * a + math.radians(rng.uniform(-2.5, 2.5)))
            o.data.materials.append(mat)
            out.append(o)
            bordo.append((lato * cx, cy + d * 0.62, z0 + su * h * 1.02, d))
            s += w
    bordo.sort()
    cu = bpy.data.curves.new(f"gengiva-{nome}", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.0030
    cu.bevel_resolution = 6
    sp = cu.splines.new("NURBS")
    sp.points.add(len(bordo) - 1)
    for p, (a, b, c, _d) in zip(sp.points, bordo):
        p.co = (a, b, c, 1)
    sp.use_endpoint_u = True
    g = bpy.data.objects.new(f"gengiva-{nome}", cu)
    bpy.context.scene.collection.objects.link(g)
    cu.materials.append(gmat)
    out.append(g)
    return out


def build(seed=1903):
    """(arcata di sopra, arcata di sotto): due vuoti con i denti come figli."""
    rng = np.random.default_rng(seed)
    mat, gmat = smalto(), gengiva_mat()
    fatti = []
    for nome, denti, y0, z0, su, k in (("sopra", SOPRA, -0.1312, 0.6243, 1, 40.0),
                                       ("sotto", SOTTO, -0.1262, 0.6268, -1, 42.0)):
        padre = bpy.data.objects.new(f"arcata-{nome}", None)
        bpy.context.scene.collection.objects.link(padre)
        for o in _arcata(nome, denti, y0, z0, su, k, mat, gmat, rng, 0.90):
            o.parent = padre
        fatti.append(padre)
    return fatti
