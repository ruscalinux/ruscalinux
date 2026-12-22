# testa.py — RuscaLLisse — GPL-3.0-or-later
#
# La testa di Ellittica dai dati CC0 di MakeHuman: forma del viso, chiavi di forma
# per le espressioni (anche destra e sinistra separate) e la palpebra strana.
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import mh

# --- forma del viso: un'attrice del muto, 23 anni, viso ovale, occhi grandi ---
MACRO = [
    ("macrodetails/caucasian-female-young", 1.0),
    ("macrodetails/universal-female-young-averagemuscle-minweight", 1.0),
]
SHAPE = [
    ("head/head-oval", 0.7),
    ("head/head-scale-horiz-decr", 0.15),
    ("head/head-fat-decr", 0.4),
    ("chin/chin-width-decr", 0.4),
    ("chin/chin-height-decr", 0.2),
    ("chin/chin-triangle", 0.3),
    ("l-cheek-bones-incr", 0.5), ("r-cheek-bones-incr", 0.5),
    ("l-cheek-volume-incr", 0.25), ("r-cheek-volume-incr", 0.25),
    ("l-eye-scale-incr", 0.45), ("r-eye-scale-incr", 0.45),
    ("l-eye-height2-incr", 0.35), ("r-eye-height2-incr", 0.35),
    ("l-eye-corner1-down", 0.25), ("r-eye-corner1-down", 0.25),
    ("l-eye-eyefold-down", 0.4), ("r-eye-eyefold-down", 0.4),
    ("nose/nose-scale-horiz-decr", 0.35),
    ("nose/nose-point-width-decr", 0.4),
    ("nose/nose-volume-decr", 0.3),
    ("nose/nose-point-up", 0.2),
    ("nose/nose-flaring-decr", 0.3),
    ("mouth/mouth-scale-horiz-decr", 0.35),
    ("mouth/mouth-cupidsbow-incr", 0.9),
    ("mouth/mouth-upperlip-volume-incr", 0.4),
    ("mouth/mouth-lowerlip-volume-incr", 0.4),
    ("mouth/mouth-upperlip-middle-up", 0.3),
    ("eyebrows/eyebrows-angle-up", 0.3),
    ("neck/measure-neck-height-incr", 0.4),
    ("neck/measure-neck-circ-decr", 0.4),
]
EXPR = "expression/units/caucasian/"
UNITS = sorted(f.replace(".target.gz", "") for f in os.listdir(os.path.join(mh.TGT, EXPR)))


def tpath(rel):
    if "/" in rel:
        return rel
    return ("cheek/" if "cheek" in rel else "eyes/") + rel


def spalle(V):
    """Il corpo di MakeHuman ha le braccia aperte: viste di fronte, le spalle sembrano
    larghissime. Oltre la base del collo si stringono e scendono, come con le braccia lungo
    i fianchi. Coordinate di MakeHuman (decimetri, y in alto); la testa non si tocca."""
    a = np.maximum(0.0, np.abs(V[:, 0]) - 0.80)
    fuori = 1.25 * (1 - np.exp(-a / 1.25))              # sempre meno, quanto più si va in fuori
    sotto = V[:, 1] < 5.8
    V[sotto, 0] = np.where(a > 0, np.sign(V[:, 0]) * (0.80 + fuori), V[:, 0])[sotto]
    V[sotto, 1] -= (0.40 * np.minimum(a - fuori, 1.2))[sotto]


def build_shape():
    V0, VT, F = mh.read_obj()
    V = V0.copy()
    for r, w in MACRO + SHAPE:
        mh.apply(V, tpath(r), w)
    spalle(V)
    return V, VT, F


def make_mesh(name, V, VT, faces, keep):
    """keep: maschera dei vertici da tenere (solo facce con tutti i vertici tenuti)."""
    fl = [(vs, ts) for vs, ts in faces if all(keep[v] for v in vs)]
    used = sorted({v for vs, _ in fl for v in vs})
    remap = {v: i for i, v in enumerate(used)}
    me = bpy.data.meshes.new(name)
    me.from_pydata(mh.to_blender(V[used]).tolist(), [], [[remap[v] for v in vs] for vs, _ in fl])
    uv = me.uv_layers.new(name="UVMap")
    k = 0
    for vs, ts in fl:
        for t in ts:
            uv.data[k].uv = VT[t] if t >= 0 else (0, 0)
            k += 1
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob, np.array(used)


def _key(ob, name, co):
    k = ob.shape_key_add(name=name, from_mix=False)
    k.data.foreach_set("co", co.astype(np.float32).ravel())
    k.value = 0.0
    k.slider_min = -1.0
    k.slider_max = 2.0
    return k


def add_keys(ob, used, nverts, V):
    ob.shape_key_add(name="Basis")
    base = mh.to_blender(V[used])
    # coordinate di riposo: il trucco dipinto segue la pelle quando il viso si muove
    at = ob.data.attributes.new("rest", "FLOAT_VECTOR", "POINT")
    at.data.foreach_set("vector", base.astype(np.float32).ravel())
    x = base[:, 0]
    left = 1 / (1 + np.exp(-x / 0.005))          # 1 a sinistra di Ellittica (x > 0)
    for u in UNITS:
        d = mh.delta(nverts, EXPR + u)[used]
        if not np.any(d):
            continue
        db = mh.to_blender(V[used] + d) - base
        _key(ob, u, base + db)
        if u.startswith(("mouth", "nose", "neck")):
            _key(ob, u + ".L", base + db * left[:, None])
            _key(ob, u + ".R", base + db * (1 - left)[:, None])
    # la palpebra strana: la destra cala pesante e storta, più bassa verso l'esterno
    d = mh.to_blender(V[used] + mh.delta(nverts, EXPR + "eye-right-closure")[used]) - base
    outer = np.clip((-x - 0.016) / 0.024, 0, 1)
    _key(ob, "palpebra-strana", base + d * (0.45 + 0.85 * outer)[:, None])
    d = mh.to_blender(V[used] + mh.delta(nverts, EXPR + "eye-left-closure")[used]) - base
    outer = np.clip((x - 0.016) / 0.024, 0, 1)
    _key(ob, "palpebra-strana.L", base + d * (0.45 + 0.85 * outer)[:, None])


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    V, VT, F = build_shape()
    nv = len(V)
    # taglio: testa, collo e spalle (y del modello MakeHuman in decimetri)
    keep = V[:, 1] > 3.8
    body, used = make_mesh("Ellittica", V, VT, F["body"], keep)
    add_keys(body, used, nv, V)
    parts = {"corpo": body}
    for g in ("helper-upper-teeth", "helper-lower-teeth", "helper-tongue"):
        ob, u = make_mesh(g, V, VT, F[g], np.ones(nv, bool))
        parts[g] = ob
    eyes = {}
    for side in ("l", "r"):
        vs = sorted({v for f, _ in F[f"helper-{side}-eye"] for v in f})
        P = mh.to_blender(V[vs])
        c = P.mean(axis=0)
        r = np.linalg.norm(P - c, axis=1).mean()
        eyes[side] = (c, r)
    return parts, eyes


