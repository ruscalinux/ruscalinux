# -*- coding: utf-8 -*-
# face.py — RuscaLinux OS Apps 2.00.0 — GPL-3.0-or-later
#
# Il volto di Ellittica (specifiche, sezione 1.7.8): una donna degli anni
# Venti, renderizzata in 3D con Blender da
# branding/generators/ruscallisse-volto-3d/ (genera_volto_3d.py).
# Il suo gesto: ogni tanto la palpebra sinistra di Ellittica (a destra di
# chi guarda) cala, pesante e storta; il volto resta dolce.
#
# Come e' fatto:
#   - le immagini sono gia' renderizzate, in volto/: la base (il fondo, gli
#     abiti e il collo), la testa con il fondo trasparente (posa neutra), i
#     due bulbi, le palpebre a passi (con il buco dove si vede l'occhio), le
#     sopracciglia a passi, la meta' bassa del viso per ogni forma della
#     bocca e sorriso; volto3d.json dice dove va ognuna;
#   - a ogni fotogramma Cairo le compone. Si inclina solo la testa, intorno
#     al collo, dove sfuma nel busto: il fondo e le spalle stanno fermi;
#   - quando ascolta una luce rosa si accende dietro di lei con il microfono,
#     quando pensa la luce respira piano;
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
         "O": (.50, .50, .75), "U": (.36, .24, 1.0), "M": (.62, 0.0, 0.0),
         "F": (.74, .16, 0.0), "C": (.66, .34, 0.0), "": (.64, 0.0, 0.0)}
# Espressioni: (sopracciglia, occhi socchiusi, sorriso). Sopracciglia e
# sorriso possono scendere sotto zero: aggrottate, angoli della bocca in giù.
EMOTION = {"sorride": (.3, .35, 1.0), "pensierosa": (.6, .1, .25), "commossa": (1.0, .25, .5),
           "divertita": (.5, .45, 1.3), "perplessa": (.8, 0, 0), "seria": (-.25, .08, 0),
           "stupita": (1.3, 0, .1), "malinconica": (.55, .22, -.3), "ironica": (.35, .25, .75),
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
        self.brow = self.squint = self.smile = 0.0
        self.tilt = self._tilt = 0.0     # inclinazione della testa (e il suo passo intermedio)
        self.sway = 0.0                  # quanto ondeggia la testa a riposo
        self.luce = 0.0                  # la luce dietro la testa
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
        """Avanza di dt secondi, a passi di un sessantesimo: con pochi fotogrammi
        al secondo i movimenti hanno lo stesso andamento, senza salti."""
        n = max(1, math.ceil(dt * 60 - .01))
        for _ in range(n):
            self._step(dt / n)

    def _step(self, dt):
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
            gaze = (2.0 if rm else math.sin(t * .6) * 3 + 2, -4.5)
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
        tilt = {"listening": -.055, "thinking": .035}.get(s, pose.get("tilt", 0.0))
        # la testa non sta mai del tutto ferma: tre oscillazioni lente che non
        # si ripetono insieme, meno di un grado, più piccole quando ascolta
        sway = 0.0 if rm or s == "paused" else \
            (math.sin(t * .37) * .0055 + math.sin(t * .83 + 1.3) * .003 + math.sin(t * 1.61 + .4) * .0012) \
            * (1.0 if s in ("idle", "speaking") else .5)
        self.sway = _approach(self.sway, sway, .05, dt)
        brow = {"listening": 1.0, "thinking": .6, "speaking": .35 + self.amp_slow * .45}.get(s, .25)
        squint = {"listening": .16, "idle": .05}.get(s, 0.0)
        smile = {"listening": .75, "idle": .55, "speaking": .45}.get(s, .3)
        if self.emotion:
            brow, squint, smile = EMOTION[self.emotion]
            brow += self.amp_slow * .1
        # due filtri in fila: la testa parte e si ferma piano, senza scatti
        self._tilt = _approach(self._tilt, 0.0 if rm else tilt, .07, dt)
        self.tilt = _approach(self.tilt, self._tilt, .07, dt)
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
        # la luce dietro la testa: il microfono, la voce, il respiro del pensiero
        luce = {"listening": min(.32, .08 + self.level * .24),
                "speaking": .04 + self.amp_slow * .08}.get(s, 0.0)
        if s == "thinking":
            luce = .13 if rm else .13 + .06 * math.sin(t * 1.6)
        self.luce = _approach(self.luce, luce, .12, dt)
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
            h *= max(.4, min(1.0, self.amp * 1.3))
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
    """Uno strato, già ridotto alla misura della finestra (_PX[0]): a ogni
    fotogramma si copia, non si riscala."""
    cr.save()
    cr.translate(x, y)
    cr.scale(1000 / _PX[0], 1000 / _PX[0])
    cr.set_source_surface(_scaled(name, _PX[0]), 0, 0)
    cr.get_source().set_filter(cairo.FILTER_BILINEAR)
    if alpha >= .999:
        cr.paint()
    elif alpha > .001:
        cr.paint_with_alpha(alpha)
    cr.restore()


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


_FOGLI = {}


def _layer(cr, box, body):
    """Compone lo strato (body, in coordinate 1000) su un foglio suo, dritto e
    alla misura della finestra, sfuma i bordi e lo incolla: così a inclinarsi
    con la testa è un'immagine sola, non una per ogni passo e dissolvenza."""
    x0, y0, x1, y1 = box
    k = _PX[0] / 1000
    w, h = max(1, math.ceil((x1 - x0) * k)), max(1, math.ceil((y1 - y0) * k))
    foglio = _FOGLI.get((w, h))
    if foglio is None:
        if len(_FOGLI) > 8:                           # la finestra ha cambiato misura
            _FOGLI.clear()
        foglio = _FOGLI[w, h] = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(foglio)
    c.set_operator(cairo.OPERATOR_CLEAR)
    c.paint()
    c.set_operator(cairo.OPERATOR_OVER)
    c.save()
    c.scale(k, k)
    c.translate(-x0, -y0)
    body(c)
    c.restore()
    c.set_operator(cairo.OPERATOR_DEST_IN)
    c.set_source_surface(_feather(w, h), 0, 0)
    c.paint()
    foglio.flush()
    cr.save()
    cr.translate(x0, y0)
    cr.scale(1 / k, 1 / k)
    cr.set_source_surface(foglio, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_BILINEAR)
    cr.paint()
    cr.restore()


# ── occhi, sopracciglia, bocca ───────────────────────────────────────────────
def _occhio(cr, m, lato, s):
    o = D["occhi"][lato]
    x0, y0 = o["box"][:2]
    lid = m.lid_of(s)

    def body(cr):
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
    _layer(cr, o["box"], lambda c: _series(c, o["file"], o["livelli"], b, *o["box"][:2]))


def _bocca(cr, m):
    o = D["bocca"]
    x0, y0 = o["box"][:2]
    # le due forme più vicine (larghezza, apertura, arrotondamento), pesate
    w, h, r = m.mouth_w, m.mouth_h, m.mouth_round
    near = sorted(((math.sqrt((f["w"] - w) ** 2 + (1.5 * (f["h"] - h)) ** 2 + (f["r"] - r) ** 2), f)
                   for f in o["forme"]), key=lambda t: t[0])[:2]
    (da, fa), (db, fb) = near
    wb = da / (da + db) if da + db > 1e-6 else 0.0
    # la dissolvenza sta solo a metà strada fra le due forme: più lunga, le
    # labbra e i denti si vedrebbero doppi
    wb = _smooth((wb - .35) / .3)
    i, fs = _between(o["sorrisi"], m.smile)
    fs = _smooth((fs - .35) / .3)                       # anche fra due sorrisi

    def forma(cr, k):
        _paint(cr, fa["file"][k], x0, y0)
        _paint(cr, fb["file"][k], x0, y0, wb)

    def body(cr):
        forma(cr, i)
        if fs > .001:
            cr.push_group()
            forma(cr, i + 1)
            cr.pop_group_to_source()
            cr.paint_with_alpha(fs)
    _layer(cr, o["box"], body)


# ── luci: ascolto e pensiero ────────────────────────────────────────────────
def _luci(cr, m):
    """La luce dietro la testa. Ascolta: si accende con il microfono. Pensa:
    respira piano. Parla: segue appena la voce."""
    if m.luce < .004:
        return
    cr.save()
    cr.scale(1000 / _PX[0], 1000 / _PX[0])
    cr.set_source_surface(_scaled(ALONE, _PX[0]), 0, 0)
    cr.get_source().set_filter(cairo.FILTER_FAST)
    cr.paint_with_alpha(min(1.0, m.luce * .85))
    cr.restore()


# ── le immagini alla dimensione della finestra, in memoria ───────────────────
_CACHE = {}
_PX = [1000]             # il lato del ritratto, in pixel veri, nel fotogramma di adesso
ALONE = "alone"          # la luce rosa dietro la testa: non è un file, si disegna


def _scaled(name, px):
    """Un'immagine dello spazio 1000 ridotta per un ritratto di px pixel. Si
    tiene una misura sola: se la finestra cambia, si ricomincia."""
    surf = _CACHE.get((px, name))
    if surf is not None:
        return surf
    if _CACHE and next(iter(_CACHE))[0] != px:
        _CACHE.clear()
    k = px / 1000
    if name == ALONE:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
        c = cairo.Context(surf)
        c.scale(k, k)
        g = cairo.RadialGradient(500, 430, 120, 500, 430, 520)
        g.add_color_stop_rgba(0, *_rgb("#f2a7c8", 1))
        g.add_color_stop_rgba(.35, *_rgb("#f2a7c8", .7))
        g.add_color_stop_rgba(1, *_rgb("#f2a7c8", 0))
        c.set_source(g)
    else:
        b = _img(name)
        fmt = cairo.FORMAT_RGB24 if name == D["base"] else cairo.FORMAT_ARGB32
        surf = cairo.ImageSurface(fmt, math.ceil(b.get_width() * k), math.ceil(b.get_height() * k))
        c = cairo.Context(surf)
        c.scale(k, k)
        c.set_source_surface(b, 0, 0)
        c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    surf.flush()
    _CACHE[px, name] = surf
    return surf


def _dev(cr):
    try:
        return max(1.0, cr.get_target().get_device_scale()[0])
    except (AttributeError, cairo.Error):
        return 1.0


RAGGIO = 36                          # gli angoli arrotondati della cornice
BUSTO = (120, 690, 760, 310)         # x, y, larghezza, altezza: dove si vede il respiro


def _angoli(cr):
    """Toglie i quattro angoli. Un ritaglio arrotondato su tutto il disegno
    costerebbe molto di più: Cairo passerebbe ogni immagine da una maschera."""
    r = RAGGIO
    cr.save()
    cr.set_operator(cairo.OPERATOR_DEST_OUT)
    cr.set_source_rgba(0, 0, 0, 1)
    for x, y, sx, sy in ((0, 0, 1, 1), (1000, 0, -1, 1), (0, 1000, 1, -1), (1000, 1000, -1, -1)):
        cr.save()
        cr.translate(x, y)
        cr.scale(sx, sy)
        cr.move_to(-2, -2)
        cr.line_to(r, -2)
        cr.line_to(r, 0)
        cr.arc_negative(r, r, r, 1.5 * math.pi, math.pi)
        cr.line_to(-2, r)
        cr.close_path()
        cr.fill()
        cr.restore()
    cr.restore()


def draw(cr, width, height, m):
    """Disegna il volto al centro di width x height, in una cornice arrotondata."""
    size = min(width, height)
    cr.save()
    dev = _dev(cr)
    # l'origine su un pixel intero: le immagini si copiano senza ricampionarle
    cr.translate(round((width - size) / 2 * dev) / dev, round((height - size) / 2 * dev) / dev)
    px = _PX[0] = max(1, int(round(size * dev)))
    k = size / 1000
    cr.rectangle(0, 0, size, size)
    cr.clip()
    cr.scale(k, k)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    a = m.appear
    reveal = _smooth((a - .3) / .55) if a < 1 else 1.0
    # il respiro: il busto si alza appena, dal basso (mai sotto la misura vera,
    # così il bordo in fondo resta coperto)
    br = 1.0 if m.reduce_motion else 1.003 + math.sin(m.t * 1.5) * .003

    if reveal > 0:
        if reveal < 1:
            cr.push_group()
        cr.save()
        cr.scale(1000 / px, 1000 / px)
        cr.set_source_surface(_scaled(D["base"], px), 0, 0)
        cr.get_source().set_filter(cairo.FILTER_FAST)
        cr.paint()
        cr.restore()

        def respiro():
            cr.translate(500, 1000)
            cr.scale(br, br)
            cr.translate(-500, -1000)
        if br > 1.0:                                 # solo il busto si riscala
            cr.save()
            cr.rectangle(*BUSTO)
            cr.clip()
            respiro()
            cr.scale(1000 / px, 1000 / px)
            cr.set_source_surface(_scaled(D["base"], px), 0, 0)
            cr.get_source().set_filter(cairo.FILTER_BILINEAR)
            cr.paint()
            cr.restore()
        _luci(cr, m)
        # la testa, con le parti vive: si inclina intorno al collo
        cr.save()
        respiro()
        px0, py0 = D["testa"]["perno"]
        cr.translate(px0, py0)
        cr.rotate(m.tilt + m.sway)
        cr.translate(-px0, -py0)
        _paint(cr, D["testa"]["file"], *D["testa"]["box"][:2])
        for lato, s in LATI:
            _occhio(cr, m, lato, s)
        for lato, s in LATI:
            _sopracciglio(cr, m, lato, s)
        _bocca(cr, m)
        cr.restore()
        if reveal < 1:
            cr.pop_group_to_source()
            cr.paint_with_alpha(reveal)
    if a < 1:
        _materialize(cr, a)
    _angoli(cr)
    cr.restore()


# ── la materializzazione ──────────────────────────────────────────────────
def _targets():
    """Punti della sagoma verso cui volano le scie (spazio 1000): il contorno
    della figura (capelli, viso, spalle), gli occhi e la bocca."""
    pts = [tuple(p) for p in D["sagoma"]]
    for cx, cy in D["punti"]["occhi"]:
        for i in range(12):
            a = 2 * math.pi * i / 12
            pts.append((cx + math.cos(a) * 30, cy + math.sin(a) * 10))
    bx, by = D["punti"]["bocca"]
    for i in range(10):
        pts.append((bx - 22 + i * 5, by + math.sin(i / 9 * math.pi) * 6))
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
            self._costo = 0.0                # secondi per disegnare un fotogramma (media)
            self._salta = False
            self.set_draw_func(self._draw)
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

        def _draw(self, _widget, cr, width, height):
            # il contesto di GTK registra i comandi e li esegue dopo: si disegna su
            # un'immagine propria, così il costo si misura davvero e GTK copia e basta
            import time
            t = time.perf_counter()
            dev = self.get_scale_factor()
            foglio = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, width * dev), max(1, height * dev))
            foglio.set_device_scale(dev, dev)
            draw(cairo.Context(foglio), width, height, self.model)
            foglio.flush()
            cr.set_source_surface(foglio, 0, 0)
            cr.paint()
            self._costo += (time.perf_counter() - t - self._costo) * .1

        def _tick(self, _widget, clock):
            now = clock.get_frame_time() / 1e6
            dt = 0.016 if self._last is None else min(0.1, now - self._last)
            self._last = now
            if self.speech_source is not None:
                import time
                self.model.speech = self.speech_source(time.monotonic())
            self.model.step(dt)
            # se il disegno costa (finestra grande), un fotogramma sì e uno no: 30 al
            # secondo regolari valgono più di 40 a scatti, e i motori hanno il processore
            self._salta = self._costo > .012 and dt < .022 and not self._salta
            if not self._salta:
                self.queue_draw()
            return True
