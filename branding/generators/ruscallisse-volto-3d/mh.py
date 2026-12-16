# mh.py — RuscaLLisse — GPL-3.0-or-later
#
# Caricatore dei dati CC0 di MakeHuman (mesh di base e target), senza codice MPFB.
# I dati stanno in makehuman/ (vedi makehuman/PROVENIENZA.md).
import gzip, os
import numpy as np

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "makehuman")
TGT = os.path.join(DATA, "targets")


def read_obj(path=os.path.join(DATA, "3dobjs", "base.obj")):
    V, VT, faces = [], [], {}
    group = None
    with open(path) as f:
        for line in f:
            if line.startswith("v "):
                V.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("vt "):
                VT.append([float(x) for x in line.split()[1:3]])
            elif line.startswith("g "):
                group = line.split()[1]
            elif line.startswith("f "):
                vs, ts = [], []
                for tok in line.split()[1:]:
                    p = tok.split("/")
                    vs.append(int(p[0]) - 1)
                    ts.append(int(p[1]) - 1 if len(p) > 1 and p[1] else -1)
                faces.setdefault(group, []).append((vs, ts))
    return np.array(V, dtype=np.float64), np.array(VT, dtype=np.float64), faces


def read_target(rel):
    path = os.path.join(TGT, rel if rel.endswith(".gz") else rel + ".target.gz")
    idx, d = [], []
    with gzip.open(path, "rt") as f:
        for line in f:
            p = line.split()
            if len(p) == 4 and not line.startswith("#"):
                idx.append(int(p[0]))
                d.append([float(x) for x in p[1:]])
    return np.array(idx, dtype=np.int64), np.array(d, dtype=np.float64)


def apply(V, rel, w=1.0):
    i, d = read_target(rel)
    V[i] += w * d
    return V


def delta(nverts, rel, w=1.0):
    out = np.zeros((nverts, 3))
    i, d = read_target(rel)
    out[i] = w * d
    return out


def to_blender(V):
    """MakeHuman: y in alto, decimetri. Blender: z in alto, metri."""
    return np.stack([V[:, 0], -V[:, 2], V[:, 1]], axis=1) * 0.1
