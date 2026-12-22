# sfondo.py — RuscaLLisse — GPL-3.0-or-later
#
# Il fondo del ritratto: un velluto prugna con una luce morbida dietro la testa, come nei
# ritratti di studio. Nessuna scritta e nessun oggetto.
import math
import bpy
from nodi import xyz, mix_color, lin, noise, S


def build():
    bpy.ops.mesh.primitive_plane_add(size=2.6, location=(0, 1.2, 0.68), rotation=(math.radians(90), 0, 0))
    pl = bpy.context.object
    pl.name = "sfondo"
    m = bpy.data.materials.new("sfondo")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    x, y, _z, tc = xyz(nt)
    r = ((x / 0.62) ** 2 + ((y - 0.06) / 0.70) ** 2).sqrt()
    nube = S(nt, noise(nt, tc.outputs["Object"], 2.2, 2, 0.5))
    luce = (1 - r.smooth(0.0, 1.0)) * (nube * 0.5 + 0.7)
    nt.links.new(mix_color(nt, luce.clamp(), lin("#1c0612"), lin("#6a2450")), em.inputs["Color"])
    em.inputs["Strength"].default_value = 0.8
    nt.links.new(em.outputs[0], out.inputs[0])
    pl.data.materials.append(m)
    pl.visible_shadow = False
    return pl
