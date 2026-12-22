# abiti.py — RuscaLLisse — GPL-3.0-or-later
#
# Abito prugna con lo scollo a V, cappotto Rosa 100 con i risvolti a scialle e il bordo a
# smerlo, catenina con il ciondolo a orbita, orecchini con l'aeroplanino di RuscaLinux.
import math
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix


def shell(body, name, keep, offset, thick, mat, cuts=3, snap=None):
    """Copia le facce del corpo dove keep(centro) è vero, le allontana di offset e dà spessore."""
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.verts.ensure_lookup_table()
    # niente chiavi di forma nelle vesti
    for f in list(bm.faces):
        if f.calc_center_median().z > 0.62:
            bm.faces.remove(f)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True, smooth=0.6)
    dead = [f for f in bm.faces if not keep(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    if snap:
        for _ in range(2):
            for v in bm.verts:
                if v.is_boundary:
                    v.co = snap(v.co.copy())
            # leviga il bordo: media con i vicini sul bordo
            new = {}
            for v in bm.verts:
                if v.is_boundary:
                    nb = [e.other_vert(v).co for e in v.link_edges if e.other_vert(v).is_boundary]
                    if len(nb) == 2:
                        new[v] = (v.co * 2 + nb[0] + nb[1]) / 4
            for v, c in new.items():
                v.co = c
        for v in bm.verts:
            if v.is_boundary:
                v.co = snap(v.co.copy())
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * offset
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if thick:
        so = ob.modifiers.new("spessore", "SOLIDIFY")
        so.thickness = thick
        so.offset = 1.0
        so.use_even_offset = True
    sub = ob.modifiers.new("sub", "SUBSURF"); sub.levels = 1; sub.render_levels = 2
    ob.data.materials.append(mat)
    return ob


def fabric(name, color, sheen=0.6, rough=0.8, scale=900.0, bump=0.25):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Sheen Weight"].default_value = sheen
    b.inputs["Sheen Roughness"].default_value = 0.35
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave"); wave.inputs["Scale"].default_value = scale
    wave.inputs["Distortion"].default_value = 2.0
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale * 0.4
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMath"); mix.operation = "ADD"
    nt.links.new(wave.outputs["Fac"], mix.inputs[0]); nt.links.new(nz.outputs["Fac"], mix.inputs[1])
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump
    bp.inputs["Distance"].default_value = 0.0005
    nt.links.new(mix.outputs[0], bp.inputs["Height"]); nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return m


def metal(name, color, rough=0.18):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = color
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = rough
    return m


def plain(name, color, rough=0.5, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    return m


def tube(name, pts, radius, mat, closed=False, res=6):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"
    cu.bevel_depth = radius; cu.bevel_resolution = res // 2
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts):
        p.co = (q[0], q[1], q[2], 1)
    sp.use_cyclic_u = closed
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    cu.materials.append(mat)
    return ob


def orbit(name, center, rx, ry, rot, wire, mat, dot_mat, dot_t=0.3, dot_r=None):
    """Un'ellisse sottile con un punto che la percorre: il segno di Ellittica."""
    M = Matrix.Translation(center) @ rot
    pts = []
    for k in range(96):
        a = 2 * math.pi * k / 96
        pts.append(M @ Vector((rx * math.cos(a), 0, ry * math.sin(a))))
    ring = tube(name, pts, wire, mat, closed=True)
    a = 2 * math.pi * dot_t
    bpy.ops.mesh.primitive_uv_sphere_add(radius=dot_r or wire * 2.6,
                                         location=M @ Vector((rx * math.cos(a), 0, ry * math.sin(a))),
                                         segments=24, ring_count=12)
    d = bpy.context.object; d.name = name + "-punto"; bpy.ops.object.shade_smooth()
    d.data.materials.append(dot_mat)
    return ring, d


def surface_point(body, p, direction=(0, -1, 0), lift=0.0):
    """Punto della pelle davanti a p (raycast), più lift lungo la normale."""
    dg = bpy.context.evaluated_depsgraph_get()
    from mathutils.bvhtree import BVHTree
    bvh = BVHTree.FromObject(body, dg)
    d = Vector(direction)
    hit, n, i, dist = bvh.ray_cast(Vector(p) - d * 0.3, d)
    if hit is None:
        return Vector(p), Vector((0, -1, 0))
    return hit + n * lift, n


def masked(mat, keep_fn):
    """Il bordo del capo è un taglio esatto nel materiale: fuori dalla maschera è trasparente."""
    from nodi import xyz
    nt = mat.node_tree
    out = nt.nodes["Material Output"]
    bsdf = nt.nodes["Principled BSDF"]
    x, y, z, tc = xyz(nt)
    keep = keep_fn(x, y, z)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(keep.sock, mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(bsdf.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    # un'ombra sottile vicino al taglio, come lo spessore della stoffa
    return mat


def dress_and_coat(body, palette, only=None):
    DT, CT, CB, LW = 0.556, 0.566, 0.566, 0.050
    E = 0.0004                                     # sfumatura del bordo (antialias)

    def below(z, top):
        return 1 - z.smooth(top - E, top + E)

    def outside_v(x, y, z, k, apex, extra=0.0, largo=0.066):
        w = ((z - apex) * k).min(largo)          # in alto lo scollo resta vicino al collo
        front = 1 - y.smooth(-0.004, 0.004)
        inside = 1 - (x.abs() - w - extra).smooth(-E, E)
        return 1 - inside * front * z.smooth(apex - E, apex + E)

    def top_of(y, a, b):
        t = y.smooth(0.02, 0.04)
        return t * (b - a) + a

    def dress_keep(x, y, z):
        return below(z, DT) * outside_v(x, y, z, 0.55, 0.47)

    def coat_keep(x, y, z):
        return below(z, top_of(y, CT, CB)) * outside_v(x, y, z, 1.15, 0.452)

    def lapel_keep(x, y, z):
        scal = (z * 140).sin().abs() * 0.0045 + LW
        band = 1 - outside_v(x, y, z, 1.15, 0.452, scal)     # dentro la fascia larga
        frontband = band * (1 - y.smooth(-0.004, 0.004))
        back = y.smooth(-0.004, 0.004) * z.smooth(CB - 0.03 - E, CB - 0.03 + E)
        return coat_keep(x, y, z) * frontband.max(back)

    keep_all = lambda c: c.z < 0.575
    made = []
    for name, keep, off in (("abito", dress_keep, 0.0035), ("cappotto", coat_keep, 0.010), ("risvolto", lapel_keep, 0.0165)):
        if only and name not in only:
            continue
        masked(palette[name], keep)
        made.append(shell(body, name, keep_all, off, 0, palette[name], cuts=1))
    return made



def aeroplanino(name, hook, scale, rot, mat_paper, mat_edge, mat_metal):
    """L'orecchino: un aeroplanino di carta, come quello dell'emblema di RuscaLinux,
    appeso al lobo con un filo d'oro. hook: il punto del lobo; il naso punta in avanti."""
    import bmesh as _bm
    # pianta dell'aeroplanino (come nell'emblema): punta, due ali, la chiglia in mezzo
    P = [Vector(v) * scale for v in ((0, -1.0, 0), (0.55, 0.45, 0.10), (0.0, 0.25, -0.05),
                                     (-0.55, 0.45, 0.10), (0.0, 0.25, -0.28))]
    me = bpy.data.meshes.new(name)
    bm = _bm.new()
    vs = [bm.verts.new(p) for p in P]
    for f in ((0, 1, 2), (0, 2, 3), (0, 2, 4)):
        bm.faces.new([vs[k] for k in f])
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    so = ob.modifiers.new("spessore", "SOLIDIFY"); so.thickness = scale * 0.04
    ob.data.materials.append(mat_paper)
    drop = hook + Vector((0, 0, -scale * 1.6))
    ob.location = drop
    ob.rotation_euler = rot
    # il filo d'oro dal lobo al dorso dell'aeroplanino, e il bordo delle ali
    tube(name + "-filo", [hook, hook + Vector((0, 0, -scale * 0.8)), drop + Vector((0, 0, scale * 0.05))],
         scale * 0.035, mat_metal, res=4)
    edge = [ob.matrix_world @ P[k] for k in (1, 0, 3)]
    bpy.context.view_layer.update()
    edge = [ob.matrix_world @ P[k] for k in (1, 0, 3)]
    tube(name + "-bordo", edge, scale * 0.03, mat_edge, res=4)
    return ob
