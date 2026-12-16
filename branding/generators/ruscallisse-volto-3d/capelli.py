# capelli.py — RuscaLLisse — GPL-3.0-or-later
#
# I capelli di Ellittica: un caschetto liscio anni Venti a onde, con la riga di lato,
# fatto di curve (peli veri) che seguono la testa. Seme fisso: sempre uguale.
import math
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HC = np.array([0.0, -0.025, 0.725])      # centro della testa (circa)


def hairline_z(p):
    """Quota dell'attaccatura in funzione dell'angolo intorno alla testa (0 = davanti)."""
    phi = math.atan2(p[0] - HC[0], -(p[1] - HC[1]))
    c = math.cos(phi)
    # davanti 0.750, ai lati 0.703 (sopra l'orecchio), dietro 0.640 (nuca)
    z = 0.703 + 0.047 * max(c, 0) - 0.063 * max(-c, 0) ** 1.3
    # attaccatura ondulata sulla fronte
    z += 0.003 * math.sin(phi * 9) * max(c, 0)
    return z


def bvh_of(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    return BVHTree.FromObject(ob, dg)


def push_out(bvh, p, margin):
    loc, nrm, idx, dist = bvh.find_nearest(Vector(p))
    if loc is None:
        return p
    d = np.array(p) - np.array(loc)
    n = np.array(nrm)
    s = d.dot(n)
    if s < margin:
        return np.array(loc) + n * margin + (d - n * s)
    return p


def make_sleek(body, seed=1927, guides=700, per=9, npts=40):
    """Caschetto liscio a onde anni Venti, con la riga di lato (a sinistra di Ellittica)."""
    rng = np.random.default_rng(seed)
    bvh = bvh_of(body)
    verts = np.array([v.co for v in body.data.vertices])
    norms = np.array([v.normal for v in body.data.vertices])
    scalp = np.array([i for i, p in enumerate(verts) if p[2] > hairline_z(p) - 0.002 and p[2] > 0.6])
    PART_X = 0.028
    strands = []
    for gi in range(guides):
        vi = rng.choice(scalp)
        p0 = verts[vi] + rng.normal(0, 0.0025, 3)
        n0 = norms[vi]
        phi = math.atan2(p0[0] - HC[0], -(p0[1] - HC[1]))
        front = max(math.cos(phi), 0)
        side = 1.0 if p0[0] > PART_X else -1.0          # da che parte della riga
        zb = 0.625 - 0.012 * max(-math.cos(phi), 0)       # il bordo del caschetto
        L = max(0.04, (p0[2] - zb) * 1.25 + 0.02 * (1 - front))
        steps = 24
        G = [p0]
        for k in range(1, steps + 1):
            t = k / steps
            q = G[-1]
            loc, nrm, _, _ = bvh.find_nearest(Vector(q))
            n = np.array(nrm) if nrm is not None else n0
            # direzione: lontano dalla riga in cima, poi giù
            away = np.array([side, 0.0, 0.0])
            if front > 0.6 and q[2] > 0.74:
                away = away + np.array([0, 0.5, 0])       # sulla fronte l'onda va di lato e indietro
            down = np.array([0, 0, -1.0])
            w = min(1.0, max(0.0, (0.80 - q[2]) / 0.06))
            d = away * (1 - w) + down * (0.3 + w)
            if q[1] < -0.045 and abs(q[0]) < 0.068:
                # davanti al viso: l'onda gira di lato sopra la fronte, non scende sugli occhi
                d = np.array([side * 1.0, 0.25, 0]) + down * min(0.5, max(-0.3, (q[2] - 0.742) / 0.01))
            d = d - n * d.dot(n)                          # sul piano tangente
            d /= np.linalg.norm(d) + 1e-9
            nxt = q + d * L / steps
            vol = 0.0035 + 0.006 * math.sin(math.pi * min(1, t * 1.2)) * (1 - 0.6 * front)
            nxt = push_out(bvh, nxt, vol)
            # sotto l'orecchio il caschetto cade dritto
            if nxt[2] < 0.70:
                hr_prev = math.hypot(q[0] - HC[0], q[1] - HC[1])
                hr = math.hypot(nxt[0] - HC[0], nxt[1] - HC[1])
                if hr < hr_prev:
                    k2 = hr_prev / (hr + 1e-9)
                    nxt = np.array([HC[0] + (nxt[0] - HC[0]) * k2, HC[1] + (nxt[1] - HC[1]) * k2, nxt[2]])
            if nxt[2] < zb:
                break
            G.append(np.array(nxt))
        if len(G) < 4:
            continue
        G = np.array(G)
        # punte che girano verso dentro
        k0 = int(len(G) * 0.82)
        for k in range(k0, len(G)):
            f = (k - k0) / max(1, len(G) - k0)
            G[k, :2] = HC[:2] + (G[k, :2] - HC[:2]) * (1 - 0.06 * f * f)
        T = np.gradient(G, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
        Nn = []
        for q in G:
            loc, nrm, _, _ = bvh.find_nearest(Vector(q))
            Nn.append(np.array(nrm) if nrm is not None else np.array([0, 0, 1.0]))
        Nn = np.array(Nn)
        Bn = np.cross(T, Nn); Bn /= np.linalg.norm(Bn, axis=1)[:, None] + 1e-9
        # onde: creste coerenti fra le ciocche (fase dalla posizione), in fuori e di lato
        ph = G[:, 2] * 190 + np.arctan2(G[:, 0] - HC[0], -(G[:, 1] - HC[1])) * 2.0
        G = G + Nn * (0.0017 * np.sin(ph))[:, None] + Bn * (0.0022 * np.cos(ph))[:, None]
        s_g = np.linspace(0, 1, len(G))
        for j in range(per):
            off = rng.normal(0, 0.0013, 2)
            s = np.linspace(0, 1, npts)
            g = np.stack([np.interp(s, s_g, G[:, c]) for c in range(3)], axis=1)
            bn = np.stack([np.interp(s, s_g, Bn[:, c]) for c in range(3)], axis=1)
            nn = np.stack([np.interp(s, s_g, Nn[:, c]) for c in range(3)], axis=1)
            pts = g + bn * off[0] + nn * (off[1] * 0.4) + rng.normal(0, 0.00008, (npts, 3))
            cut = int(npts * rng.uniform(0.9, 1.0))
            strands.append(pts[:cut])
    return strands
