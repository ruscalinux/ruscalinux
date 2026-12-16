# nodi.py — RuscaLLisse — GPL-3.0-or-later
#
# Piccolo linguaggio per costruire alberi di nodi shader con le operazioni di Python.
import bpy


class S:
    """Un'uscita di nodo (scalare) su cui si fanno i conti con + - * /."""

    def __init__(self, nt, sock):
        self.nt, self.sock = nt, sock

    def _m(self, op, *others):
        n = self.nt.nodes.new("ShaderNodeMath")
        n.operation = op
        ins = [self] + list(others)
        for i, o in enumerate(ins):
            if isinstance(o, S):
                self.nt.links.new(o.sock, n.inputs[i])
            else:
                n.inputs[i].default_value = float(o)
        return S(self.nt, n.outputs[0])

    def __add__(s, o): return s._m("ADD", o)
    def __radd__(s, o): return s._m("ADD", o)
    def __sub__(s, o): return s._m("SUBTRACT", o)
    def __rsub__(s, o): return S.const(s.nt, o)._m("SUBTRACT", s)
    def __mul__(s, o): return s._m("MULTIPLY", o)
    def __rmul__(s, o): return s._m("MULTIPLY", o)
    def __truediv__(s, o): return s._m("DIVIDE", o)
    def __pow__(s, o): return s._m("POWER", o)
    def __neg__(s): return s * -1
    def abs(s): return s._m("ABSOLUTE")
    def sqrt(s): return s._m("SQRT")
    def clamp(s): return s._m("MAXIMUM", 0.0)._m("MINIMUM", 1.0)
    def max(s, o): return s._m("MAXIMUM", o)
    def min(s, o): return s._m("MINIMUM", o)
    def sin(s): return s._m("SINE")
    def atan2(s, o): return s._m("ARCTAN2", o)

    def smooth(s, a, b):
        """0 sotto a, 1 sopra b, sfumato (anche con a > b, invertito)."""
        if not isinstance(a, S) and not isinstance(b, S) and a > b:
            return 1 - s.smooth(b, a)
        t = ((s - a) / (b - a)).clamp()
        return t * t * (3 - 2 * t)

    @staticmethod
    def const(nt, v):
        n = nt.nodes.new("ShaderNodeValue")
        n.outputs[0].default_value = v
        return S(nt, n.outputs[0])


def xyz(nt, space="Object"):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    if space == "rest":
        at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "rest"
        nt.links.new(at.outputs["Vector"], sep.inputs[0])
    else:
        nt.links.new(tc.outputs[space], sep.inputs[0])
    return S(nt, sep.outputs[0]), S(nt, sep.outputs[1]), S(nt, sep.outputs[2]), tc


def mix_color(nt, fac, a, b):
    """a e b: tuple RGBA o socket di colore; restituisce il socket."""
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    nt.links.new(fac.sock, n.inputs["Factor"]) if isinstance(fac, S) else None
    for sockname, v in (("A", a), ("B", b)):
        sock = n.inputs[sockname]
        if isinstance(v, tuple):
            sock.default_value = v if len(v) == 4 else v + (1,)
        else:
            nt.links.new(v, sock)
    return n.outputs["Result"]


def lin(hexstr):
    """Colore esadecimale sRGB -> lineare RGBA."""
    h = hexstr.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out) + (1.0,)


def noise(nt, vec_sock, scale, detail=2.0, rough=0.5, out="Fac", dim="3D"):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.noise_dimensions = dim
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    if vec_sock is not None:
        nt.links.new(vec_sock, n.inputs["Vector"])
    return n.outputs[out]


def image_mask(nt, path, uv="UVMap"):
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = "Non-Color"
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    u = nt.nodes.new("ShaderNodeUVMap"); u.uv_map = uv
    nt.links.new(u.outputs[0], t.inputs[0])
    return S(nt, t.outputs["Color"])  # scalare (grigio): Blender converte colore->float
