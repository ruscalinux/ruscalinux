# capelli.py — RuscaLLisse — GPL-3.0-or-later
#
# I capelli di Ellittica: un caschetto anni Venti a onde, con la riga di lato, fatto di
# peli veri (curve). Tutte le ciocche nascono dalla riga e dalla corona, seguono la testa
# e scendono fino alla mandibola, con le punte in dentro: così la cute resta coperta e le
# onde passano da una ciocca all'altra. Seme fisso: sempre uguale.
import math
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HC = np.array([0.0, -0.025, 0.725])      # centro della testa (circa)
CENTRO = np.array([0.0, -0.020, 0.712])  # da qui si proietta sulla testa
RIGA = (np.array([0.028, -0.118, 0.752]), np.array([0.016, 0.030, 0.806]))   # fronte, corona
FONDO = 0.614                            # il bordo del caschetto, alla mandibola
ONDA = 0.044                             # lunghezza di un'onda (metri)


def hairline_z(p):
    """Quota dell'attaccatura in funzione dell'angolo intorno alla testa (0 = davanti)."""
    phi = math.atan2(p[0] - HC[0], -(p[1] - HC[1]))
    c = math.cos(phi)
    # davanti 0.750, ai lati 0.703 (sopra l'orecchio), dietro 0.640 (nuca)
    return 0.703 + 0.047 * max(c, 0) - 0.063 * max(-c, 0) ** 1.3


def bvh_of(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    return BVHTree.FromObject(ob, dg)


def _smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class _Testa:
    """La superficie della testa vista dal centro, e il cilindro da cui pende il caschetto."""

    def __init__(self, bvh):
        self.bvh = bvh
        self.giro = [self._raggio(math.radians(a), 0.700) for a in range(-180, 181, 6)]

    def _raggio(self, phi, z):
        d = Vector((math.sin(phi), -math.cos(phi), 0))
        hit = self.bvh.ray_cast(Vector((HC[0], HC[1], z)) + d * 0.4, -d)[0]
        return math.hypot(hit.x - HC[0], hit.y - HC[1])

    def poggia(self, p, alto):
        """Il punto p portato sulla testa, a distanza alto dalla pelle."""
        p = np.array(p)
        if p[2] > 0.700:
            d = p - CENTRO
            d /= np.linalg.norm(d)
            hit = self.bvh.ray_cast(Vector(CENTRO + d * 0.4), Vector(-d))[0]
            return np.array(hit) + d * alto if hit is not None else p
        phi = math.atan2(p[0] - HC[0], -(p[1] - HC[1]))
        r = float(np.interp(math.degrees(phi), range(-180, 181, 6), self.giro)) + alto
        return np.array([HC[0] + math.sin(phi) * r, HC[1] - math.cos(phi) * r, p[2]])


def _spline(W, n):
    """Catmull-Rom per i punti W, n punti a passo costante."""
    W = np.array(W)
    P = np.vstack([2 * W[0] - W[1], W, 2 * W[-1] - W[-2]])
    out = []
    for i in range(1, len(P) - 2):
        for t in np.linspace(0, 1, 24, endpoint=False):
            a, b, c, d = P[i - 1:i + 3]
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                              + (3 * b - 3 * c + d - a) * t ** 3))
    out.append(W[-1])
    return _passo(np.array(out), n)


def _passo(P, n):
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    q = np.linspace(0, s[-1], n)
    return np.stack([np.interp(q, s, P[:, k]) for k in range(3)], axis=1)


def _polare(phi, z, r=0.09):
    return np.array([HC[0] + math.sin(phi) * r, HC[1] - math.cos(phi) * r, z])


def _guida(testa, lato, u, strato, n):
    """Una ciocca: lato +1 a sinistra di Ellittica, -1 a destra; u da 0 (fronte) a 1 (nuca);
    strato da 0 (sotto) a 1 (sopra)."""
    a, b = RIGA
    radice = a + (b - a) * min(1.0, u / 0.62)
    radice = radice + np.array([lato * 0.0006, 0, 0])
    phi = lato * math.radians(48 + 132 * u ** 0.85)
    tempia = _polare(phi, 0.738)
    mezzo = (radice + tempia) / 2 + np.array([lato * 0.012, 0, 0.012])
    # davanti la ciocca attraversa la fronte sopra l'attaccatura, poi gira alla tempia
    fronte = max(0.0, 1 - u / 0.30)
    phi_r = math.atan2(radice[0] - HC[0], -(radice[1] - HC[1]))
    phi_m = phi_r + (phi - phi_r) * 0.52
    sopra = _polare(phi_m, hairline_z(_polare(phi_m, 0.75)) - 0.005 + 0.017 * strato, 0.10)
    mezzo = mezzo * (1 - fronte) + sopra * fronte
    phi_f = phi - lato * math.radians(9) * max(0.0, 1 - u / 0.22)    # la punta verso la guancia
    G = _spline([radice, mezzo, tempia, _polare(phi, 0.690), _polare(phi, 0.655),
                 _polare(phi_f, FONDO + 0.012 * (1 - strato) - 0.004 * u)], n)
    t = np.linspace(0, 1, n)
    alto = 0.0010 + (0.0025 + (0.0045 + 0.0055 * min(1, u / 0.3)) * strato) * _smooth(0.0, 0.45, t)
    out = []
    for q, h, tt in zip(G, alto, t):
        p = testa.poggia(q, h - 0.013 * _smooth(0.86, 1.0, tt) + 0.004 * _smooth(0.6, 0.85, tt))
        f = math.atan2(p[0] - HC[0], -(p[1] - HC[1]))
        zl = hairline_z(p) - 0.008 + 0.006 * strato
        if abs(f) < math.radians(56) and p[2] < zl and tt < 0.7:
            p = testa.poggia([p[0], p[1], zl], h)
        out.append(p)
    out = np.array(out)
    for _ in range(3):
        out[1:-1] = (out[:-2] + 2 * out[1:-1] + out[2:]) / 4
    return _passo(out, n)


def make_sleek(body, seed=1927, guides=3000, per=24, npts=48):
    """Le ciocche (guides) e i peli di ognuna (per): una lista di array (npts, 3)."""
    rng = np.random.default_rng(seed)
    testa = _Testa(bvh_of(body))
    strands = []
    for gi in range(guides):
        lato = 1 if rng.random() < 0.46 else -1
        # più ciocche davanti, dove si vedono
        u = float(np.clip(rng.random() ** 1.35, 0, 1))
        strato = float(rng.random() ** 0.7)
        G = _guida(testa, lato, u, strato, npts)
        T = np.gradient(G, axis=0)
        T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
        N = G - CENTRO
        N[G[:, 2] < 0.70, 2] = 0
        N -= T * (N * T).sum(1)[:, None]
        N /= np.linalg.norm(N, axis=1)[:, None] + 1e-9
        B = np.cross(T, N)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=1))])
        # le onde: si contano dal fondo, così le creste si allineano fra le ciocche
        ph = 2 * math.pi * (s[-1] - s) / ONDA + 0.8 * u + rng.normal(0, 0.18)
        amp = _smooth(0.012, 0.05, s)
        G = G + N * (rng.normal(0, 0.0007) * amp)[:, None]
        G = G + B * (0.0046 * amp * np.sin(ph))[:, None] + N * (0.0016 * amp * np.cos(ph))[:, None]
        largo = rng.uniform(0.0007, 0.0014) * (0.45 + 0.55 * _smooth(0, 0.3, np.linspace(0, 1, npts))) \
            * (1 - 0.45 * _smooth(0.75, 1, np.linspace(0, 1, npts)))
        for _j in range(per):
            o = rng.normal(0, 1, 2)
            fuori = 3.0 if rng.random() < 0.012 else 1.0        # qualche capello ribelle
            k = rng.normal(0, 0.00022 * fuori, (5, 3))
            lento = np.stack([np.interp(np.linspace(0, 4, npts), range(5), k[:, c]) for c in range(3)], axis=1)
            pts = G + B * (largo * o[0])[:, None] + N * (largo * 0.45 * o[1])[:, None] + lento
            strands.append(pts[:int(npts * rng.uniform(0.93, 1.0))])
    return strands
