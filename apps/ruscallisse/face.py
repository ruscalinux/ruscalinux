# -*- coding: utf-8 -*-
# face.py — RuscaLinux OS Apps 2.00.0 — GPL-3.0-or-later
#
# Il volto di Ellittica (specifiche, sezione 1.7.8): una donna degli anni
# Venti che vive in un mondo di parole, renderizzata in 3D con Blender da
# branding/generators/ruscallisse-volto-3d/ (genera_volto_3d.py).
# Il suo gesto: ogni tanto la palpebra sinistra di Ellittica (a destra di
# chi guarda) cala, pesante e storta; il volto resta dolce.
#
# Come e' fatto:
#   - le immagini sono gia' renderizzate, in volto/: la base (posa neutra),
#     i due bulbi, le palpebre a passi (con il buco dove si vede l'occhio),
#     le sopracciglia a passi, la meta' bassa del viso per ogni forma della
#     bocca e sorriso; volto3d.json dice dove va ognuna;
#   - a ogni fotogramma Cairo le compone: il bulbo spostato dallo sguardo
#     sotto la palpebra, fra due passi una dissolvenza, i bordi sfumati;
#   - quando ascolta il volto si illumina di rosa con il microfono, quando
#     pensa delle scintille corrono lungo l'orbita delle parole;
#   - all'avvio si materializza: scie di luce si raccolgono nella sua sagoma
#     e il ritratto compare.
#
#   FaceModel  stato e animazione, senza GTK (si prova da solo)
#   draw()     disegna su un contesto Cairo, senza GTK
#   FaceView   il Gtk.DrawingArea della finestra
import json
import math
import os
import random

STATES = ("idle", "listening", "thinking", "speaking", "paused")

# Forma della bocca per visema: (larghezza, apertura, arrotondamento), da 0 a 1.
MOUTH = {"A": (.70, 1.0, 0.0), "E": (.86, .52, 0.0), "I": (.92, .30, 0.0),
         "O": (.50, .78, .75), "U": (.36, .46, 1.0), "M": (.62, 0.0, 0.0),
         "F": (.74, .16, 0.0), "C": (.66, .34, 0.0), "": (.64, 0.0, 0.0)}
# Espressioni: (sopracciglia, occhi socchiusi, sorriso). Sopracciglia e
# sorriso possono scendere sotto zero: aggrottate, angoli della bocca in giù.
EMOTION = {"sorride": (.3, .35, 1.0), "pensierosa": (.6, .1, .2), "commossa": (1.0, .25, .5),
           "divertita": (.5, .45, 1.3), "perplessa": (.8, 0, 0), "seria": (-.25, .08, 0),
           "stupita": (1.3, 0, .15), "malinconica": (.55, .22, -.3), "ironica": (.35, .25, .75),
           "curiosa": (.9, .05, .5), "dolce": (.45, .4, .85), "assorta": (.3, .2, .05)}
# Il resto della posa, facoltativo: sguardo (x, y), inclinazione della testa,
# la palpebra strana (il gesto di Ellittica), bocca a riposo (come in MOUTH).
POSE = {"stupita": {"gaze": (0.0, -1.5), "mouth": (.42, .32, .8)},
        "malinconica": {"gaze": (-1.5, 3.5)},
        "ironica": {"gaze": (2.5, 0.0), "odd": True},
        "curiosa": {"tilt": -.05},
        "dolce": {"gaze": (0.0, 1.0)},
        "assorta": {"gaze": (-4.0, -4.5)},
        "perplessa": {"odd": True}, "pensierosa": {"odd": True}}

APPEAR_TIME = 2.8          # secondi della materializzazione
ODD_EVERY = (6.0, 14.0)    # secondi fra una palpebra strana e l'altra (a riposo)
ODD_HOLD = (1.6, 3.2)      # quanto resta abbassata
EMOTION_TAIL = 4.0         # secondi di coda dell'emozione, a riposo, dopo la voce


def _approach(cur, target, k, dt):
    return cur + (target - cur) * min(1.0, k * dt * 60)


class FaceModel:
    """Stato del volto, aggiornato a ogni fotogramma con step()."""

    def __init__(self, reduce_motion=False, seed=None):
        self.state = "idle"
        self.reduce_motion = reduce_motion
        self.t = 0.0
        self.level = 0.0                 # microfono
        self.speech = (0.0, "")          # (ampiezza, visema) dell'audio che suona
        self.emotion = None
        self.emotion_until = 0.0
        self.emotion_speech = False      # l'emozione dura quanto la voce
        self.blink = 0.0
        self.blink_time = .2
        self.double = False              # il prossimo battito è il secondo di una coppia
        self.next_blink = 1.8
        self.mouth_w, self.mouth_h, self.mouth_round = .64, 0.0, 0.0
        self.tilt = self.brow = self.squint = self.smile = 0.0
        self.sway = 0.0
        self.gaze = (0.0, 0.0)
        self.saccade = (0.0, 0.0)        # piccoli scatti dello sguardo
        self.next_saccade = 1.0
        self.amp = 0.0
        self.amp_slow = 0.0              # la stessa, lenta: l'intonazione, per le sopracciglia
        self.appear = 1.0                # 1: già comparsa
        self._rnd = random.Random(seed)
        self.odd = 0.0                   # la palpebra strana, da 0 a 1
        self.odd_until = 0.0
        self.next_odd = self._rnd.uniform(*ODD_EVERY) * .5

    def set_state(self, state):
        if state not in STATES:
            return
        # quando torna ad ascoltare (o la voce si interrompe) l'emozione cade
        if self.state == "speaking" and state not in ("speaking", "idle") and self.emotion_speech:
            self.emotion = None
        self.state = state

    def start_appear(self):
        """Fa materializzare il volto dal nulla (con «Animazioni ridotte»
        compare subito)."""
        self.appear = 1.0 if self.reduce_motion else 0.0

    def start_odd_lid(self, seconds=None):
        """Il gesto di Ellittica: la sua palpebra sinistra (a destra di chi
        guarda) cala lenta e storta; l'altro occhio si apre appena."""
        self.odd_until = self.t + (seconds if seconds is not None else self._rnd.uniform(*ODD_HOLD))

    def set_emotion(self, emotion, seconds=None):
        """Senza seconds l'emozione dura finché Ellittica parla, più EMOTION_TAIL
        secondi se poi resta a riposo."""
        if emotion in EMOTION:
            # un cambio d'espressione porta spesso con sé un battito di ciglia
            if emotion != self.emotion and not self.reduce_motion and self.blink <= 0:
                self.start_blink(double=False)
            self.emotion = emotion
            self.emotion_speech = seconds is None
            self.emotion_until = self.t + (EMOTION_TAIL if seconds is None else seconds)

    def start_blink(self, double=True):
        """Un battito di ciglia; uno su sette è doppio."""
        self.blink = 1.0
        self.blink_time = self._rnd.uniform(.18, .24)
        self.double = double and not self.reduce_motion and self._rnd.random() < .14
        self.next_blink = self.blink_time + self._rnd.uniform(.1, .2) if self.double \
            else self._rnd.uniform(2.4, 5.2)

    def step(self, dt):
        self.t += dt
        if self.appear < 1:
            self.appear = 1.0 if self.reduce_motion else min(1.0, self.appear + dt / APPEAR_TIME)
        t, s, rm = self.t, self.state, self.reduce_motion
        if self.emotion and self.emotion_speech and s == "speaking":
            self.emotion_until = t + EMOTION_TAIL
        elif self.emotion and t > self.emotion_until:
            self.emotion = None
        # sguardo: una direzione per stato, più piccoli scatti come negli occhi veri
        self.next_saccade -= dt
        if self.next_saccade <= 0:
            r = self._rnd
            self.saccade = (0.0, 0.0) if rm else (r.uniform(-1.6, 1.6), r.uniform(-.8, .8))
            self.next_saccade = r.uniform(.6, 2.2)
        if s == "thinking":
            gaze = (3.0 if rm else math.sin(t * .6) * 4 + 3, -5.5)
        elif s == "listening":
            gaze = (0.0, .5)
        elif s == "paused":
            gaze = (0.0, 4.0)
        else:
            gaze = (self.saccade[0], self.saccade[1])
        pose = POSE.get(self.emotion, {}) if s in ("idle", "speaking") else {}
        if "gaze" in pose:
            gaze = (pose["gaze"][0] + gaze[0] * .4, pose["gaze"][1] + gaze[1] * .4)
        self.gaze = (_approach(self.gaze[0], gaze[0], .35, dt), _approach(self.gaze[1], gaze[1], .35, dt))
        # testa, sopracciglia, occhi, sorriso
        tilt = {"listening": -.08, "thinking": .045}.get(s, pose.get("tilt", 0.0))
        # a riposo e mentre parla la testa ondeggia appena (uno spostamento,
        # non una rotazione: costa molto meno da disegnare)
        sway = 0.0 if rm or s not in ("idle", "speaking") else math.sin(t * .41) * 1.2 + math.sin(t * 1.13) * .5
        self.sway = _approach(self.sway, sway, .1, dt)
        brow = {"listening": 1.0, "thinking": .6, "speaking": .35 + self.amp_slow * .45}.get(s, .25)
        squint = {"listening": .16, "idle": .05}.get(s, 0.0)
        smile = {"listening": .75, "idle": .55, "speaking": .45}.get(s, .3)
        if self.emotion:
            brow, squint, smile = EMOTION[self.emotion]
            brow += self.amp_slow * .1
        self.tilt = _approach(self.tilt, 0.0 if rm else tilt, .06, dt)
        self.brow = _approach(self.brow, brow, .1, dt)
        self.squint = _approach(self.squint, squint, .08, dt)
        self.smile = _approach(self.smile, smile, .08, dt)
        # la palpebra strana: quando pensa (guarda in alto, come le dive del
        # muto) e, a riposo o in ascolto, ogni tanto da sola. Scende lenta e
        # risale più svelta; con «Animazioni ridotte» solo quando pensa.
        if not rm and s in ("idle", "listening"):
            self.next_odd -= dt
            if self.next_odd <= 0:
                self.start_odd_lid()
                self.next_odd = self._rnd.uniform(*ODD_EVERY)
        if pose.get("odd") and not rm:
            self.odd_until = max(self.odd_until, self.t + .1)
        want = 1.0 if (s == "thinking" or t < self.odd_until) and s != "paused" else 0.0
        if rm:
            self.odd = want if s == "thinking" else 0.0
        else:
            self.odd = _approach(self.odd, want, .035 if want > self.odd else .09, dt)
        # palpebre
        self.next_blink -= dt
        if self.next_blink <= 0:
            self.start_blink(double=not self.double)
        if self.blink > 0:
            self.blink = max(0.0, self.blink - dt / self.blink_time)
        # bocca: visema e ampiezza dell'audio
        amp, vis = self.speech if s == "speaking" else (0.0, "")
        self.amp = _approach(self.amp, min(1.0, amp * 8), .3, dt)
        self.amp_slow = _approach(self.amp_slow, self.amp, .04, dt)
        w, h, rnd = MOUTH.get(vis, MOUTH["C"])
        if vis == "" and "mouth" in pose:       # bocca a riposo dell'emozione
            w, h, rnd = pose["mouth"]
        if s == "speaking" and vis not in ("", "M"):
            h *= max(.4, min(1.15, self.amp * 1.3))
        self.mouth_w = _approach(self.mouth_w, w, .35, dt)
        # m, b, p durano pochissimo: le labbra devono fare in tempo a toccarsi
        self.mouth_h = _approach(self.mouth_h, h, .5 if vis == "M" else .35, dt)
        self.mouth_round = _approach(self.mouth_round, rnd, .3, dt)

    @property
    def lid(self):
        # la palpebra scende in fretta (un terzo del battito) e risale piano
        p = 1 - self.blink
        if self.blink <= 0:
            b = 0.0
        elif p < .32:
            b = math.sin(p / .32 * math.pi / 2)
        else:
            b = math.cos((p - .32) / .68 * math.pi / 2) ** 1.4
        return max(b, self.squint)

    def lid_of(self, side):
        """Chiusura di un occhio (side -1 a sinistra di chi guarda, 1 a
        destra): a destra c'e' anche la palpebra strana (self.odd, disegnata
        a parte), a sinistra l'occhio si apre di piu'."""
        lid = self.lid
        if side > 0:
            return lid
        return lid * (1 - self.odd)

    @property
    def ring(self):
        if self.state == "listening":
            return .3 + self.level
        if self.state == "speaking":
            return self.amp * .8
        return 0.0


# ── disegno ────────────────────────────────────────────────────────────────
# Spazio di disegno 1000 x 1000 (quello delle immagini), scalato sulla finestra.
import cairo  # noqa: E402  (python3-cairo, dipendenza di python3-gi-cairo)

QUI = os.path.dirname(os.path.realpath(__file__))
VOLTO = os.path.join(QUI, "volto")
with open(os.path.join(VOLTO, "volto3d.json"), encoding="utf-8") as _f:
    D = json.load(_f)
LATI = (("sx", -1), ("dx", 1))       # a sinistra e a destra di chi guarda


def _rgb(hexa, a=1.0):
    h = hexa.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)


def _src(cr, hexa, a=1.0):
    cr.set_source_rgba(*_rgb(hexa, a))


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


# ── le immagini, caricate una volta ──────────────────────────────────────────
_IMG = {}


def _img(name):
    s = _IMG.get(name)
    if s is None:
        s = _IMG[name] = cairo.ImageSurface.create_from_png(os.path.join(VOLTO, name))
    return s


_FEATHER = {}


def _feather(w, h):
    """Maschera con i bordi sfumati per uno strato di w x h: si fonde nella base."""
    key = (w, h)
    m = _FEATHER.get(key)
    if m is None:
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, w)
        data = bytearray(stride * h)
        f = max(6.0, min(w, h) * .12)
        for y in range(h):
            ay = min(1.0, min(y, h - 1 - y) / f)
            row = y * stride
            for x in range(w):
                a = min(ay, min(1.0, min(x, w - 1 - x) / f))
                data[row + x] = int(255 * a * a * (3 - 2 * a))
        m = _FEATHER[key] = cairo.ImageSurface.create_for_data(data, cairo.FORMAT_A8, w, h, stride)
    return m


def _paint(cr, name, x, y, alpha=1.0):
    cr.set_source_surface(_img(name), x, y)
    cr.get_source().set_filter(cairo.FILTER_GOOD)
    if alpha >= .999:
        cr.paint()
    elif alpha > .001:
        cr.paint_with_alpha(alpha)


def _between(levels, v):
    """(i, f): v sta fra levels[i] e levels[i+1], a una frazione f."""
    v = min(levels[-1], max(levels[0], v))
    for i in range(len(levels) - 1):
        if v <= levels[i + 1]:
            return i, (v - levels[i]) / (levels[i + 1] - levels[i])
    return len(levels) - 2, 1.0


def _series(cr, files, levels, v, x, y):
    """Due passi vicini con una dissolvenza: il primo pieno, il secondo sopra."""
    i, f = _between(levels, v)
    _paint(cr, files[i], x, y)
    _paint(cr, files[i + 1], x, y, f)


def _layer(cr, box, body):
    """Disegna lo strato (body) nel riquadro, poi lo fonde con i bordi sfumati."""
    x0, y0, x1, y1 = box
    cr.push_group()
    body()
    cr.pop_group_to_source()
    cr.mask_surface(_feather(x1 - x0, y1 - y0), x0, y0)


# ── occhi, sopracciglia, bocca ───────────────────────────────────────────────
def _occhio(cr, m, lato, s):
    o = D["occhi"][lato]
    x0, y0 = o["box"][:2]
    lid = m.lid_of(s)

    def body():
        gx, gy = m.gaze
        k = D["sguardo_px"]
        _paint(cr, o["bulbo"], x0 + gx * k, y0 + gy * k)
        if s > 0 and m.odd > .01 and lid < .5:
            # la palpebra strana: dalla palpebra aperta alla palpebra tutta giù
            _series(cr, [o["chiuso"][0]] + o["strana"], [0.0] + o["livelli_strana"], m.odd, x0, y0)
        else:
            _series(cr, o["chiuso"], o["livelli"], lid, x0, y0)
            if s < 0 and m.odd > .01 and lid < .2:
                _paint(cr, o["aperto"], x0, y0, m.odd * (1 - lid * 5))
    _layer(cr, o["box"], body)


def _sopracciglio(cr, m, lato, s):
    o = D["sopracciglia"][lato]
    # con la palpebra strana il sopracciglio dell'altro occhio sale appena
    b = m.brow + (.35 * m.odd if s < 0 else 0.0)
    _layer(cr, o["box"], lambda: _series(cr, o["file"], o["livelli"], b, *o["box"][:2]))


def _bocca(cr, m):
    o = D["bocca"]
    x0, y0 = o["box"][:2]
    # le due forme più vicine (larghezza, apertura, arrotondamento), pesate
    w, h, r = m.mouth_w, m.mouth_h, m.mouth_round
    near = sorted(((math.sqrt((f["w"] - w) ** 2 + (1.5 * (f["h"] - h)) ** 2 + (f["r"] - r) ** 2), f)
                   for f in o["forme"]), key=lambda t: t[0])[:2]
    (da, fa), (db, fb) = near
    wb = da / (da + db) if da + db > 1e-6 else 0.0
    i, fs = _between(o["sorrisi"], m.smile)

    def forma(k):
        _paint(cr, fa["file"][k], x0, y0)
        _paint(cr, fb["file"][k], x0, y0, wb)

    def body():
        forma(i)
        if fs > .001:
            cr.push_group()
            forma(i + 1)
            cr.pop_group_to_source()
            cr.paint_with_alpha(fs)
    _layer(cr, o["box"], body)


# ── luci: ascolto e pensiero ────────────────────────────────────────────────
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
    """Ascolta: una luce rosa si accende con il microfono. Pensa: scintille che
    corrono lungo l'orbita delle parole. A riposo, ogni tanto una parola brilla."""
    ring = m.ring
    orb = D["orbita"]
    cr.save()
    cr.set_operator(cairo.OPERATOR_SCREEN)
    if ring > 0:
        g = cairo.RadialGradient(500, 470, 150, 500, 470, 620)
        g.add_color_stop_rgba(0, *_rgb("#f2a7c8", 0))
        g.add_color_stop_rgba(.5, *_rgb("#f2a7c8", min(.45, .1 + ring * .32)))
        g.add_color_stop_rgba(1, *_rgb("#f2a7c8", 0))
        cr.set_source(g)
        cr.paint()
    if not m.reduce_motion:
        t, n = m.t, len(orb)
        if m.state == "thinking":
            for k in range(6):
                f = (t * .16 + k / 6) % 1.0
                x, y, front = orb[int(f * n) % n]
                _stella(cr, x, y, 9 if front else 6, .9 if front else .45)
        else:
            for k in range(2):
                ciclo = 4.3 + k * 1.7
                f = ((t + k * 2.3) % ciclo) / ciclo
                if f < .25:
                    x, y, front = orb[(k * 37 + int((t + k * 2.3) / ciclo) * 23) % n]
                    _stella(cr, x, y, 9, math.sin(f / .25 * math.pi) * (1 if front else .5))
    cr.restore()


# ── l'immagine ferma, in memoria ─────────────────────────────────────────────
_CACHE = {}
_MAX = 8
TILT_STEP = .004


def _base():
    return _img(D["base"])


def _colore_fondo():
    return tuple(c / 255 for c in D.get("fondo", (35, 7, 22)))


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
        for lato, s in LATI:
            _occhio(cr, m, lato, s)
        for lato, s in LATI:
            _sopracciglio(cr, m, lato, s)
        _bocca(cr, m)
        _luci(cr, m)
        cr.restore()
        if reveal < 1:
            cr.pop_group_to_source()
            cr.paint_with_alpha(reveal)
    if a < 1:
        _materialize(cr, a)
    cr.restore()


# ── la materializzazione ──────────────────────────────────────────────────
def _targets():
    """Punti della sagoma verso cui volano le scie (spazio 1000): il contorno
    della figura (capelli, viso, spalle), gli occhi, la bocca, l'orbita."""
    pts = [tuple(p) for p in D["sagoma"]]
    for cx, cy in D["punti"]["occhi"]:
        for i in range(12):
            a = 2 * math.pi * i / 12
            pts.append((cx + math.cos(a) * 30, cy + math.sin(a) * 10))
    bx, by = D["punti"]["bocca"]
    for i in range(10):
        pts.append((bx - 22 + i * 5, by + math.sin(i / 9 * math.pi) * 6))
    orb = D["orbita"]
    pts += [tuple(orb[i][:2]) for i in range(0, len(orb), 4)]
    return pts


_PARTICLES = None


def _particles():
    global _PARTICLES
    if _PARTICLES is None:
        rnd = random.Random(7)
        out = []
        for tx, ty in _targets():
            a = rnd.uniform(0, 2 * math.pi)
            d = rnd.uniform(550, 950)
            out.append((500 + math.cos(a) * d, 490 + math.sin(a) * d, tx, ty,
                        rnd.uniform(0, .3), rnd.uniform(3, 6.5), rnd.uniform(-1.6, 1.6)))
        _PARTICLES = out
    return _PARTICLES


def _materialize(cr, a):
    """Scie di luce che arrivano da ogni parte e si raccolgono nella sagoma."""
    fade = 1 - _smooth((a - .72) / .25)
    if fade <= 0:
        return
    for sx, sy, tx, ty, delay, size, swirl in _particles():
        u = (a - delay) / .5
        if u <= 0:
            continue
        u = min(1.0, u)

        def pos(v):
            e = 1 - (1 - v) ** 3
            ang = swirl * (1 - e)
            dx, dy = (sx - tx) * (1 - e), (sy - ty) * (1 - e)
            return (tx + dx * math.cos(ang) - dy * math.sin(ang),
                    ty + dx * math.sin(ang) + dy * math.cos(ang))
        x, y = pos(u)
        px, py = pos(max(0.0, u - .12))
        alpha = fade * min(1.0, u * 3)
        cr.move_to(px, py)
        cr.line_to(x, y)
        g = cairo.LinearGradient(px, py, x, y)
        g.add_color_stop_rgba(0, *_rgb("#f2a7c8", 0))
        g.add_color_stop_rgba(1, *_rgb("#f2a7c8", alpha * .55))
        cr.set_source(g)
        cr.set_line_width(size * .6)
        cr.stroke()
        g = cairo.RadialGradient(x, y, 0, x, y, size * 3.4)
        g.add_color_stop_rgba(0, *_rgb("#f2a7c8", alpha))
        g.add_color_stop_rgba(1, *_rgb("#f2a7c8", 0))
        cr.set_source(g)
        cr.arc(x, y, size * 3.4, 0, 2 * math.pi)
        cr.fill()
        cr.arc(x, y, size * .7, 0, 2 * math.pi)
        _src(cr, "#ffffff", alpha)
        cr.fill()


# ── widget ─────────────────────────────────────────────────────────────────
try:
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk
except (ImportError, ValueError):            # prove senza GTK
    Gtk = None

if Gtk is not None:
    class FaceView(Gtk.DrawingArea):
        """Il volto nella finestra. `speech_source()` restituisce
        (ampiezza, visema) dell'audio che suona in questo momento."""

        def __init__(self, label_for_state):
            super().__init__(hexpand=True, vexpand=True, content_width=240, content_height=240)
            settings = Gtk.Settings.get_default()
            reduce = settings is not None and not settings.props.gtk_enable_animations
            self.model = FaceModel(reduce_motion=reduce)
            self.speech_source = None
            self.label_for_state = label_for_state
            self._last = None
            self.set_draw_func(lambda _w, cr, w, h: draw(cr, w, h, self.model))
            self.add_tick_callback(self._tick)
            if settings is not None:
                settings.connect("notify::gtk-enable-animations",
                                 lambda s, _p: setattr(self.model, "reduce_motion",
                                                       not s.props.gtk_enable_animations))
            self._update_label()

        def set_state(self, state):
            self.model.set_state(state)
            self._update_label()

        def set_level(self, level):
            self.model.level = level

        def set_emotion(self, emotion):
            self.model.set_emotion(emotion)

        def _update_label(self):
            self.update_property([Gtk.AccessibleProperty.LABEL],
                                 [self.label_for_state(self.model.state)])

        def _tick(self, _widget, clock):
            now = clock.get_frame_time() / 1e6
            dt = 0.016 if self._last is None else min(0.1, now - self._last)
            self._last = now
            if self.speech_source is not None:
                import time
                self.model.speech = self.speech_source(time.monotonic())
            self.model.step(dt)
            self.queue_draw()
            return True
