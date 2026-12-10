# -*- coding: utf-8 -*-
# face_raggiera.py — RuscaLLisse — GPL-3.0-or-later
#
# Il volto di Ellittica: il copricapo a raggiera, disegnata come il ritratto
# vettoriale (branding/generators/ruscallisse-volto/).
#
# Come e' fatto:
#   - la parte ferma (raggiera, cuffia, viso con le ombre, vestito, effetti
#     di pellicola) e' un'immagine gia' disegnata, volto/volto-base.png, con
#     gli occhi chiusi e senza sopracciglia e labbra (branding/generators/ruscallisse-volto/genera_volto.py);
#   - a ogni fotogramma Cairo disegna sopra, nello stesso stile, gli occhi
#     (che si aprono sulla palpebra chiusa), le sopracciglia e la bocca;
#   - lo stato e l'animazione (sguardo, battito di ciglia, palpebra strana,
#     espressioni, visemi) sono quelli di RuscaLLisse: FaceModel di face.py;
#   - l'orbita non c'e': quando ascolta la raggiera si accende con il
#     microfono, quando pensa delle scintille corrono lungo le stecche.
#
# Spazio di disegno 1000 x 1000 (quello del ritratto), scalato sulla finestra.
import json
import math
import os

import cairo

import face as _face            # FaceModel e la materializzazione di RuscaLLisse

FaceModel = _face.FaceModel
STATES = _face.STATES

QUI = os.path.dirname(os.path.realpath(__file__))
VOLTO = os.path.join(QUI, "volto")
with open(os.path.join(VOLTO, "colori.json"), encoding="utf-8") as _f:
    _DATI = json.load(_f)
C = _DATI["colori"]
G = _DATI["geometria"]

S = G["scala"]                   # la figura, rimpicciolita come nel ritratto
OCCHI_Y = G["occhi_y"]
GAZE = 2.4                       # lo sguardo di FaceModel (spazio 400) negli occhi del ritratto


def _rgb(hexa, a=1.0):
    h = hexa.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)


def _src(cr, hexa, a=1.0):
    cr.set_source_rgba(*_rgb(hexa, a))


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _bez(p0, p1, p2, p3, t):
    u = 1 - t
    return (u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
            u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1])


def _figura(cr):
    """Dallo spazio del ritratto (figura grande) allo spazio 1000 x 1000."""
    cr.translate(500, 440)
    cr.scale(S, S)
    cr.translate(-500, -OCCHI_Y)


# ── la raggiera (per le luci): stessa geometria di volto/ritratto2.py ──────────
_K = 280 / 147


def _ell(c, rx, ry, th):
    return c[0] + rx * math.sin(th), c[1] - ry * math.cos(th)


def _raggi(n):
    cuf = (500, 478 + (265 - 300) * _K)
    rag = (500, 478 + (262 - 300) * _K)
    out = []
    for i in range(n):
        u = -1 + 2 * i / (n - 1)
        out.append((_ell(cuf, 124 * _K - 18, 158 * _K - 18, u * math.radians(103)),
                    _ell(rag, 305 * _K, 257 * _K, u * math.radians(112))))
    return out


RAGGI = _raggi(58)


# ── occhi ─────────────────────────────────────────────────────────────────────
def _occhio_punti(s, extra=(0, 0)):
    cx, cy = 500 + s * G["occhi_dx"], OCCHI_Y
    w, h = G["occhio_w"], G["apertura"]
    ix_ = -s
    pa, pb = (cx - w, cy + 2), (cx + w, cy - 2)
    c1 = (cx - w * 0.45 + ix_ * w * 0.1, cy - h * 1.12)
    c2 = (cx + w * 0.45 + ix_ * w * 0.1, cy - h * 1.05)
    l1 = (cx + w * 0.45 - ix_ * w * 0.15, cy + h * 0.78)
    l2 = (cx - w * 0.45 - ix_ * w * 0.15, cy + h * 0.78)
    return cx, cy, w, h, pa, pb, c1, c2, l1, l2


def _occhio(cr, m, s):
    cx, cy, w, h, pa, pb, c1, c2, l1, l2 = _occhio_punti(s)
    odd = m.odd
    lid = m.lid_of(s)
    apre = max(0.0, 1 - lid * 1.02) * (1 + (.10 * odd if s < 0 else 0))
    if s > 0:                                   # la palpebra strana: solo la destra
        apre *= 1 - .55 * odd
    if apre < .04:
        return
    # la palpebra superiore scende dalla sua curva verso quella inferiore;
    # con la palpebra strana scende storta, piu' bassa verso l'esterno
    u1 = _lerp(l2, c1, min(apre, 1.08))
    u2 = _lerp(l1, c2, min(apre, 1.08))
    if s > 0 and odd > 0:
        u2 = (u2[0], u2[1] + odd * h * .35)
    # occhi in alto quando sorride: le guance spingono
    sq = m.squint
    l1b = (l1[0], l1[1] - sq * h * .25)
    l2b = (l2[0], l2[1] - sq * h * .25)

    def apertura():
        cr.new_path()
        cr.move_to(*pa)
        cr.curve_to(*u1, *u2, *pb)
        cr.curve_to(*l1b, *l2b, *pa)
        cr.close_path()

    cr.save()
    apertura()
    cr.clip()
    # bianco dell'occhio, in ombra sotto la palpebra e ai lati
    g = cairo.LinearGradient(0, cy - h, 0, cy + h)
    g.add_color_stop_rgba(0, *_rgb(C["sclera_ombra"]))
    g.add_color_stop_rgba(.42, *_rgb(C["sclera"]))
    g.add_color_stop_rgba(1, *_rgb(C["sclera"]))
    cr.set_source(g)
    cr.paint()
    for lato in (-1, 1):
        r = cairo.RadialGradient(cx + lato * w * .9, cy, 0, cx + lato * w * .9, cy, w * .55)
        r.add_color_stop_rgba(0, *_rgb(C["sclera_ombra"], .45))
        r.add_color_stop_rgba(1, *_rgb(C["sclera_ombra"], 0))
        cr.set_source(r)
        cr.paint()
    # iride, con l'anello del colore del marchio, le fibre, la pupilla
    gx, gy = m.gaze
    ix, iy = cx + G["sguardo_x"] + gx * GAZE, cy + G["sguardo_y"] + gy * GAZE
    R = G["iride_r"]
    rg = cairo.RadialGradient(ix, iy, 0, ix, iy, R)
    rg.add_color_stop_rgba(0, *_rgb(C["iride_media"]))
    rg.add_color_stop_rgba(.55, *_rgb(C["iride_chiara"]))
    rg.add_color_stop_rgba(1, *_rgb(C["iride_scura"]))
    cr.set_source(rg)
    cr.arc(ix, iy, R, 0, 2 * math.pi)
    cr.fill()
    rg = cairo.RadialGradient(ix, iy, 0, ix, iy, R)
    rg.add_color_stop_rgba(.22, *_rgb(C["iride_colore"], 0))
    rg.add_color_stop_rgba(.32, *_rgb(C["iride_colore"], C["iride_op"]))
    rg.add_color_stop_rgba(.85, *_rgb(C["iride_colore"], C["iride_op"]))
    rg.add_color_stop_rgba(1, .06, .02, .04, .6)
    cr.set_source(rg)
    cr.arc(ix, iy, R, 0, 2 * math.pi)
    cr.fill()
    for k in range(40):
        a = 2 * math.pi * k / 40 + (k % 3) * .03
        cr.move_to(ix + 7 * math.cos(a), iy + 7 * math.sin(a))
        cr.line_to(ix + (14 + (k * 7) % 5) * math.cos(a), iy + (14 + (k * 7) % 5) * math.sin(a))
    _src(cr, C["iride_chiara"], .28)
    cr.set_line_width(.7)
    cr.stroke()
    cr.arc(ix, iy, R, 0, 2 * math.pi)
    _src(cr, C["iride_bordo"])
    cr.set_line_width(2.2)
    cr.stroke()
    pup = G["pupilla"] * (1.15 if m.state == "listening" else 1.0)
    cr.arc(ix, iy, pup, 0, 2 * math.pi)
    _src(cr, C["pupilla"])
    cr.fill()
    # ombra della palpebra sull'occhio, poi i riflessi
    cr.new_path()
    cr.move_to(pa[0] - 4, pa[1])
    cr.curve_to(u1[0], u1[1] - 2, u2[0], u2[1] - 2, pb[0] + 4, pb[1])
    cr.curve_to(u2[0], u2[1] + h * .5, u1[0], u1[1] + h * .5, pa[0] - 4, pa[1])
    cr.close_path()
    _src(cr, "#1a0510", .28)
    cr.fill()
    cr.arc(ix - 5, iy - 6, 3.6, 0, 2 * math.pi)
    _src(cr, "#ffffff", .95)
    cr.fill()
    cr.arc(ix + 6, iy + 5, 1.4, 0, 2 * math.pi)
    _src(cr, "#ffffff", .7)
    cr.fill()
    # angolo interno
    cr.arc(cx - s * (w - 6), cy, 6, 0, 2 * math.pi)
    _src(cr, C["caruncola"], .7)
    cr.fill()
    cr.restore()

    # la rima di kohl lungo la palpebra, e le ciglia
    cr.move_to(*pa)
    cr.curve_to(*u1, *u2, *pb)
    _src(cr, C["rima"], .45)
    cr.set_line_width(6.5)
    cr.stroke()
    cr.move_to(*pa)
    cr.curve_to(*u1, *u2, *pb)
    _src(cr, C["rima"])
    cr.set_line_width(3.2)
    cr.stroke()
    if apre > .2:
        for k in range(46):
            t = .04 + .94 * k / 45
            x, y = _bez(pa, u1, u2, pb, t)
            u = 1 - t if s < 0 else t                # da 0 all'angolo interno a 1 all'esterno
            lung = G["ciglia"] * (.55 + .95 * u) * (.85 + .3 * ((k * 37) % 7) / 6) * min(1.0, apre)
            dx, dy = s * (u - .3) * 1.4, -.62
            n = math.hypot(dx, dy)
            dx, dy = dx / n * lung, dy / n * lung
            cr.move_to(x, y)
            cr.curve_to(x + dx * .15, y + dy * .5, x + dx * .5, y + dy * .95, x + dx, y + dy * .9)
        _src(cr, C["ciglia"], .92)
        cr.set_line_width(1.3)
        cr.stroke()
    # ciglia di sotto, corte e rade
    for k in range(9):
        t = .18 + .7 * k / 8
        x, y = _bez(pa, l2b, l1b, pb, t)
        u = 1 - t if s < 0 else t
        cr.move_to(x, y + 1)
        cr.line_to(x + s * (u - .4) * 3, y + 4 + u * 3)
    _src(cr, C["ciglia_sotto"], .6)
    cr.set_line_width(.9)
    cr.stroke()


def _sopracciglio(cr, m, s):
    cx = 500 + s * G["occhi_dx"]
    odd = m.odd
    # quanto si alza: le espressioni, e con la palpebra strana il sinistro su
    # e il destro giu'. Mai sotto il bordo della cuffia.
    alza = m.brow * 6.5 + (9 * odd if s < 0 else -5 * odd)
    alza = max(-6.0, min(10.0, alza))
    by = OCCHI_Y - G["sopr_alto"] - alza
    arco = G["sopr_arco"] + (3 * odd if s < 0 else 0)
    p0 = (cx - s * 52, by + 16)
    p1 = (cx - s * 30, by - arco)
    p2 = (cx + s * 20, by - arco - 2)
    p3 = (cx + s * 62, by + 12)
    cr.move_to(*p0)
    cr.curve_to(*p1, *p2, *p3)
    _src(cr, C["sopracciglia"][3], .45)
    cr.set_line_width(4)
    cr.stroke()
    for k in range(70):
        t = k / 69
        x, y = _bez(p0, p1, p2, p3, t)
        ln = (5 + (k * 13) % 5) * (1.2 - .6 * t)
        cr.move_to(x - s * 2, y + 1.5)
        cr.line_to(x + s * ln, y - ln * .25)
        cr.set_source_rgba(*_rgb(C["sopracciglia"][k % 3], .75))
        cr.set_line_width(.9)
        cr.stroke()


# ── bocca ─────────────────────────────────────────────────────────────────────
def _bocca(cr, m):
    my = G["bocca_y"]
    rnd = m.mouth_round
    L = G["bocca_l"] * (1 + (m.mouth_w - .64) * .6) * (1 - .3 * rnd)
    gap = max(0.0, m.mouth_h) * 17 * (1 + .25 * rnd)
    go, gl = gap * .4, gap * .6
    yc = my + G["angoli"] - m.smile * 6.5             # gli angoli: in su quando sorride
    # labbro superiore
    cr.new_path()
    cr.move_to(500 - L, yc)
    cr.curve_to(500 - .7 * L, my - 10 - go * .3, 500 - .45 * L, my - 20 - go * .3, 500 - .22 * L, my - 19 - go * .3)
    cr.curve_to(500 - .1 * L, my - 18 - go * .3, 496, my - 10 - go * .3, 500, my - 9 - go * .3)
    cr.curve_to(504, my - 10 - go * .3, 500 + .1 * L, my - 18 - go * .3, 500 + .22 * L, my - 19 - go * .3)
    cr.curve_to(500 + .45 * L, my - 20 - go * .3, 500 + .7 * L, my - 10 - go * .3, 500 + L, yc)
    cr.curve_to(500 + .5 * L, my + 2 - go, 500 - .5 * L, my + 2 - go, 500 - L, yc)
    cr.close_path()
    sup = cairo.LinearGradient(0, my - 20, 0, my + 2)
    sup.add_color_stop_rgba(0, *_rgb(C["labbro_sopra"]))
    sup.add_color_stop_rgba(1, *_rgb(C["labbra_riga"]))
    cr.set_source(sup)
    cr.fill()
    # l'interno, quando parla
    if gap > .6:
        cr.new_path()
        cr.move_to(500 - .92 * L, yc + .5)
        cr.curve_to(500 - .5 * L, my + 2 - go, 500 + .5 * L, my + 2 - go, 500 + .92 * L, yc + .5)
        cr.curve_to(500 + .5 * L, my + 4 + gl, 500 - .5 * L, my + 4 + gl, 500 - .92 * L, yc + .5)
        cr.close_path()
        cr.save()
        _src(cr, C["bocca_dentro"])
        cr.fill_preserve()
        cr.clip()
        cr.rectangle(500 - L, my - go - 2, 2 * L, min(7.0, 3 + gap * .3))
        _src(cr, C["denti"], .85)
        cr.fill()
        cr.arc(500, my + 4 + gl + 4, L * .45, math.pi, 2 * math.pi)
        _src(cr, C["lingua"], .55)
        cr.fill()
        cr.restore()
    # labbro inferiore, pieno, con la luce
    cr.new_path()
    cr.move_to(500 - .92 * L, yc + 1)
    cr.curve_to(500 - .5 * L, my + 4 + gl, 500 + .5 * L, my + 4 + gl, 500 + .92 * L, yc + 1)
    cr.curve_to(500 + .6 * L, my + 26 + gl, 500 + .25 * L, my + 30 + gl, 500, my + 30 + gl)
    cr.curve_to(500 - .25 * L, my + 30 + gl, 500 - .6 * L, my + 26 + gl, 500 - .92 * L, yc + 1)
    cr.close_path()
    inf = cairo.LinearGradient(0, my + gl, 0, my + 30 + gl)
    inf.add_color_stop_rgba(0, *_rgb(C["labbra_riga"]))
    inf.add_color_stop_rgba(.35, *_rgb(C["labbro_sotto"]))
    inf.add_color_stop_rgba(1, *_rgb(C["labbro_sopra"]))
    cr.set_source(inf)
    cr.fill()
    luce = cairo.RadialGradient(500, my + 15 + gl, 0, 500, my + 15 + gl, L * .45)
    luce.add_color_stop_rgba(0, 1, 1, 1, .32)
    luce.add_color_stop_rgba(1, 1, 1, 1, 0)
    cr.set_source(luce)
    cr.save()
    cr.translate(0, my + 15 + gl)
    cr.scale(1, .35)
    cr.translate(0, -(my + 15 + gl))
    cr.arc(500, my + 15 + gl, L * .45, 0, 2 * math.pi)
    cr.restore()
    cr.fill()
    if gap <= .6:                                # la riga fra le labbra
        cr.move_to(500 - L, yc)
        cr.curve_to(500 - .5 * L, my + 3, 500 + .5 * L, my + 3, 500 + L, yc)
        _src(cr, C["labbra_riga"])
        cr.set_line_width(2.2)
        cr.stroke()


# ── luci sulla raggiera ──────────────────────────────────────────────────────
def _stella(cr, x, y, r, a):
    cr.move_to(x, y - r)
    for px, py in ((.22, -.22), (1, 0), (.22, .22), (0, 1), (-.22, .22), (-1, 0), (-.22, -.22), (0, -1)):
        cr.line_to(x + px * r, y + py * r)
    cr.close_path()
    _src(cr, "#ffffff", a)
    cr.fill()
    g = cairo.RadialGradient(x, y, 0, x, y, r * 2.2)
    g.add_color_stop_rgba(0, *_rgb("#f8d7e6", a * .6))
    g.add_color_stop_rgba(1, *_rgb("#f8d7e6", 0))
    cr.set_source(g)
    cr.arc(x, y, r * 2.2, 0, 2 * math.pi)
    cr.fill()


def _luci(cr, m):
    """Ascolta: la raggiera si accende con il microfono. Pensa: scintille
    che corrono lungo le stecche. A riposo, ogni tanto una perlina brilla."""
    ring = m.ring
    cr.save()
    cr.set_operator(cairo.OPERATOR_SCREEN)
    if ring > 0:
        g = cairo.RadialGradient(500, 300, 120, 500, 300, 560)
        g.add_color_stop_rgba(0, *_rgb("#f2a7c8", 0))
        g.add_color_stop_rgba(.55, *_rgb("#f2a7c8", min(.5, .12 + ring * .35)))
        g.add_color_stop_rgba(1, *_rgb("#f2a7c8", 0))
        cr.set_source(g)
        cr.paint()
    if not m.reduce_motion:
        t = m.t
        if m.state == "thinking":
            for k in range(10):
                (x0, y0), (x1, y1) = RAGGI[(k * 13 + int(t * 3)) % len(RAGGI)]
                f = (t * .9 + k * .37) % 1.0
                _stella(cr, x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, 9, math.sin(f * math.pi))
        else:
            for k in range(3):
                ciclo = 3.7 + k * 1.3
                f = ((t + k * 1.9) % ciclo) / ciclo
                if f < .25:
                    (x0, y0), (x1, y1) = RAGGI[(k * 19 + int((t + k * 1.9) / ciclo) * 7) % len(RAGGI)]
                    _stella(cr, x0 + (x1 - x0) * .7, y0 + (y1 - y0) * .7, 10, math.sin(f / .25 * math.pi))
    cr.restore()


# ── l'immagine ferma, in memoria ─────────────────────────────────────────────
_BASE = None
_CACHE = {}
_MAX = 8
TILT_STEP = .004


def _base():
    global _BASE
    if _BASE is None:
        _BASE = cairo.ImageSurface.create_from_png(os.path.join(VOLTO, "volto-base.png"))
    return _BASE


_FONDO = None


def _colore_fondo():
    """Il colore del fondo del ritratto, letto vicino a un angolo."""
    global _FONDO
    if _FONDO is None:
        b = _base()
        dati = b.get_data()
        st = b.get_stride()
        x, y = 12, b.get_height() - 12                  # in basso a sinistra, fuori dalla figura
        bgr = dati[y * st + x * 4: y * st + x * 4 + 3]
        _FONDO = (bgr[2] / 255, bgr[1] / 255, bgr[0] / 255)
    return _FONDO


def _scaled(px, tilt):
    """L'immagine ferma alla dimensione della finestra (e inclinata)."""
    key = (px, tilt)
    surf = _CACHE.pop(key, None)
    if surf is None:
        while len(_CACHE) >= _MAX:
            del _CACHE[next(iter(_CACHE))]
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
        c = cairo.Context(surf)
        k = px / 1000
        c.scale(k, k)
        if tilt:
            # inclinata, l'immagine lascerebbe scoperti gli angoli: sotto, il
            # colore del fondo del ritratto
            c.set_source_rgb(*_colore_fondo())
            c.paint()
            c.translate(500, 900)
            c.rotate(tilt)
            c.scale(1.03, 1.03)                         # e i bordi restano fuori dalla cornice
            c.translate(-500, -900)
        b = _base()
        c.scale(1000 / b.get_width(), 1000 / b.get_height())
        c.set_source_surface(b, 0, 0)
        c.get_source().set_filter(cairo.FILTER_GOOD)
        c.paint()
        surf.flush()
    _CACHE[key] = surf
    return surf


def _dev(cr):
    try:
        return max(1.0, cr.get_target().get_device_scale()[0])
    except (AttributeError, cairo.Error):
        return 1.0


def draw(cr, width, height, m):
    """Disegna il volto al centro di width x height, in una cornice arrotondata."""
    size = min(width, height)
    cr.save()
    cr.translate((width - size) / 2, (height - size) / 2)
    k = size / 1000
    cr.scale(k, k)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    a = m.appear
    reveal = _smooth((a - .3) / .55) if a < 1 else 1.0
    br = 0.0 if m.reduce_motion else math.sin(m.t * 1.5) * 1.6

    # la cornice: un ritratto con gli angoli arrotondati
    r = 36
    cr.new_path()
    cr.arc(r, r, r, math.pi, 1.5 * math.pi)
    cr.arc(1000 - r, r, r, 1.5 * math.pi, 2 * math.pi)
    cr.arc(1000 - r, 1000 - r, r, 0, .5 * math.pi)
    cr.arc(r, 1000 - r, r, .5 * math.pi, math.pi)
    cr.close_path()
    cr.clip()

    if reveal > 0:
        if reveal < 1:
            cr.push_group()
        tq = round(m.tilt / TILT_STEP) * TILT_STEP
        tq = 0.0 if abs(tq) < 1e-9 else round(tq, 4)
        px = max(1, int(round(size * _dev(cr))))
        cr.save()
        cr.translate(m.sway * 2.5, br)
        cr.scale(1000 / px, 1000 / px)
        cr.set_source_surface(_scaled(px, tq), 0, 0)
        cr.paint()
        cr.restore()
        # le parti vive, inclinate con la testa
        cr.save()
        cr.translate(m.sway * 2.5, br)
        cr.translate(500, 900)
        cr.rotate(tq)
        if tq:
            cr.scale(1.03, 1.03)                         # come l'immagine ferma inclinata
        cr.translate(-500, -900)
        _luci(cr, m)
        _figura(cr)
        for s in (-1, 1):
            _occhio(cr, m, s)
            _sopracciglio(cr, m, s)
        _bocca(cr, m)
        cr.restore()
        if reveal < 1:
            cr.pop_group_to_source()
            cr.paint_with_alpha(reveal)
    if a < 1:
        cr.save()
        cr.scale(2.5, 2.5)
        _face._materialize(cr, a)
        cr.restore()
    cr.restore()


# ── widget ────────────────────────────────────────────────────────────────────
if _face.Gtk is not None:
    class FaceView(_face.FaceView):
        """Il FaceView di face.py, con il disegno del ritratto."""

        def __init__(self, label_for_state):
            super().__init__(label_for_state)
            self.set_draw_func(lambda _w, cr, w, h: draw(cr, w, h, self.model))
