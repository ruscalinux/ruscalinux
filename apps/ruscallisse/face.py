# -*- coding: utf-8 -*-
# face.py — RuscaLinux OS Apps 2.00.0 — GPL-3.0-or-later
#
# Il volto di Ellittica, disegnato con Cairo (specifiche, sezione 1.7.8).
# Una diva del cinema muto: nuvola di ricci biondi in controluce, pelle di
# porcellana, sopracciglia sottili ad arco, occhi chiari bordati di kohl,
# bocca piccola e scura a cuore, cappotto chiaro con i risvolti a smerlo.
# Il suo gesto: ogni tanto una palpebra sola cala, pesante e storta, mentre
# l'altro occhio si spalanca e il sopracciglio si alza. Restano la matita fra
# i ricci e l'orbita intorno alla testa. Illustrazione vettoriale: chiaroscuri
# morbidi fatti di sfumature, nessuna immagine esterna. All'avvio si materializza:
# scie di luce si raccolgono nella sua sagoma, il volto compare dal basso
# dietro una linea di luce, l'orbita si disegna.
#
#   FaceModel  stato e animazione, senza GTK (si prova da solo)
#   draw()     disegna su un contesto Cairo, senza GTK
#   FaceView   il Gtk.DrawingArea della finestra
import math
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
ODD_LID = .62              # quanto copre l'occhio destro, da 0 a 1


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
        self.blink = 0.0
        self.next_blink = 1.8
        self.mouth_w, self.mouth_h, self.mouth_round = .64, 0.0, 0.0
        self.tilt = self.brow = self.squint = self.smile = 0.0
        self.sway = 0.0
        self.gaze = (0.0, 0.0)
        self.saccade = (0.0, 0.0)        # piccoli scatti dello sguardo
        self.next_saccade = 1.0
        self.orbit = 0.0
        self.amp = 0.0
        self.appear = 1.0                # 1: già comparsa
        self._rnd = random.Random(seed)
        self.odd = 0.0                   # la palpebra strana, da 0 a 1
        self.odd_until = 0.0
        self.next_odd = self._rnd.uniform(*ODD_EVERY) * .5

    def set_state(self, state):
        if state in STATES:
            self.state = state

    def start_appear(self):
        """Fa materializzare il volto dal nulla (con «Animazioni ridotte»
        compare subito)."""
        self.appear = 1.0 if self.reduce_motion else 0.0

    @property
    def orbit_sweep(self):
        if self.appear >= 1:
            return 1.0
        x = min(1.0, max(0.0, (self.appear - .55) / .4))
        return x * x * (3 - 2 * x)

    def start_odd_lid(self, seconds=None):
        """Il gesto di Ellittica: la palpebra destra cala lenta e storta,
        l'occhio sinistro si spalanca."""
        self.odd_until = self.t + (seconds if seconds is not None else self._rnd.uniform(*ODD_HOLD))

    def set_emotion(self, emotion, seconds=4.0):
        if emotion in EMOTION:
            self.emotion = emotion
            self.emotion_until = self.t + seconds

    def step(self, dt):
        self.t += dt
        if self.appear < 1:
            self.appear = 1.0 if self.reduce_motion else min(1.0, self.appear + dt / APPEAR_TIME)
        t, s, rm = self.t, self.state, self.reduce_motion
        if self.emotion and t > self.emotion_until:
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
        brow = {"listening": 1.0, "thinking": .6, "speaking": .35 + self.amp * .45}.get(s, .25)
        squint = {"listening": .16, "idle": .05}.get(s, 0.0)
        smile = {"listening": .75, "idle": .55, "speaking": .45}.get(s, .3)
        if self.emotion:
            brow, squint, smile = EMOTION[self.emotion]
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
            self.blink = 1.0
            self.next_blink = 2.3 + self._rnd.random() * 2.7
        if self.blink > 0:
            self.blink = max(0.0, self.blink - dt / .16)
        # bocca: visema e ampiezza dell'audio
        amp, vis = self.speech if s == "speaking" else (0.0, "")
        self.amp = _approach(self.amp, min(1.0, amp * 8), .3, dt)
        w, h, rnd = MOUTH.get(vis, MOUTH["C"])
        if vis == "" and "mouth" in pose:       # bocca a riposo dell'emozione
            w, h, rnd = pose["mouth"]
        if s == "speaking" and vis not in ("", "M"):
            h *= max(.4, min(1.15, self.amp * 1.3))
        self.mouth_w = _approach(self.mouth_w, w, .35, dt)
        self.mouth_h = _approach(self.mouth_h, h, .35, dt)
        self.mouth_round = _approach(self.mouth_round, rnd, .3, dt)
        # orbita
        speed = {"thinking": 2.2, "paused": 0.0}.get(s, .45)
        if not rm:
            self.orbit += speed * dt

    @property
    def lid(self):
        b = math.sin(self.blink * math.pi) if self.blink > 0 else 0.0
        return max(b, self.squint)

    def lid_of(self, side):
        """Chiusura di un occhio (side -1 sinistro, 1 destro): la destra
        porta anche la palpebra strana, la sinistra si apre di più."""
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
# Spazio di disegno: 400 × 400, scalato sulla finestra. La luce viene da
# sinistra, in alto, e da dietro: i ricci biondi fanno un alone chiaro, come
# nei ritratti di studio del cinema muto. Nessun testo è disegnato sul volto.
import cairo  # noqa: E402  (python3-cairo, dipendenza di python3-gi-cairo)

P = {   # palette del volto: RuscaLinux (sezione 4.1) e toni derivati; biondo e trucco solo decorativi
    "hair": (0xe8, 0xcc, 0x8e), "hair_dark": (0xb9, 0x92, 0x52), "hair_deep": (0x7a, 0x58, 0x2c),
    "hair_hi": (0xf6, 0xe7, 0xbe), "hair_shine": (0xff, 0xfa, 0xea),
    "skin": (0xfe, 0xf7, 0xf4), "skin_mid": (0xf7, 0xe8, 0xe7), "skin_shade": (0xec, 0xd5, 0xd7),
    "skin_deep": (0xd6, 0xb2, 0xba), "skin_line": (0xb2, 0x84, 0x93),
    "blush": (0xf2, 0xb4, 0xc8), "lip": (0x8e, 0x1f, 0x48), "lip_dark": (0x52, 0x0c, 0x28),
    "lip_hi": (0xd0, 0x6c, 0x92), "mouth": (0x3a, 0x0c, 0x26), "mouth_deep": (0x22, 0x05, 0x16),
    "teeth": (0xff, 0xf9, 0xf6), "teeth_sh": (0xe9, 0xd6, 0xe0), "tongue": (0xd4, 0x62, 0x92),
    "line": (0x2d, 0x0a, 0x1d), "brow": (0x4e, 0x2a, 0x2e), "kohl": (0x33, 0x14, 0x28),
    "shadow": (0x7a, 0x52, 0x6e),
    "iris_hi": (0xe4, 0xdc, 0xec), "iris": (0xa3, 0x96, 0xb8), "iris_dark": (0x3e, 0x2c, 0x4c),
    "white": (0xff, 0xfc, 0xfd), "white_sh": (0xe6, 0xd6, 0xe0),
    "cream": (0xff, 0xf7, 0xf0), "cream_sh": (0xe9, 0xdb, 0xd6), "cream_deep": (0xcf, 0xbd, 0xbc),
    "sweater": (0x8a, 0x2b, 0x5f), "sweater_hi": (0xa0, 0x3a, 0x72), "sweater_dark": (0x5e, 0x1a, 0x41),
    "plum": (0x7a, 0x23, 0x57), "plum_dark": (0x4a, 0x12, 0x33),
    "orbit": (0xf2, 0xa7, 0xc8), "glow": (0xf8, 0xd7, 0xe6), "spark": (0xff, 0xff, 0xff),
    "wood": (0xec, 0xb5, 0x50), "wood_mid": (0xdb, 0x9c, 0x38), "wood_dark": (0xb8, 0x7c, 0x26),
    "eraser": (0xf5, 0xb8, 0xd3), "ferrule": (0xc9, 0xb8, 0xc2), "lead": (0x3a, 0x10, 0x28),
}
CX, CY = 200.0, 196.0           # centro del volto


def _c(name, a=1.0):
    r, g, b = P[name]
    return (r / 255, g / 255, b / 255, a)


def _src(cr, name, a=1.0):
    cr.set_source_rgba(*_c(name, a))


def _ell(cr, x, y, rx, ry, rot=0.0):
    cr.save()
    cr.translate(x, y)
    cr.rotate(rot)
    cr.scale(max(rx, .1), max(ry, .1))
    cr.new_sub_path()
    cr.arc(0, 0, 1, 0, 2 * math.pi)
    cr.restore()


def _radial(x, y, r0, r1, *stops, fx=None, fy=None):
    g = cairo.RadialGradient(x if fx is None else fx, y if fy is None else fy, r0, x, y, r1)
    if len(stops) == 2 and len(stops[0]) == 4:
        stops = ((0, stops[0]), (1, stops[1]))
    for pos, col in stops:
        g.add_color_stop_rgba(pos, *col)
    return g


def _linear(x0, y0, x1, y1, *stops):
    g = cairo.LinearGradient(x0, y0, x1, y1)
    for pos, col in stops:
        g.add_color_stop_rgba(pos, *col)
    return g


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _soft_fill(cr, path, name, alpha, spread, steps=14, dx=0.0, dy=0.0):
    """Ombra morbida: la stessa sagoma ripetuta, spostata e sempre più
    trasparente (Cairo non ha la sfocatura)."""
    for i in range(steps, 0, -1):
        k = i / steps
        cr.save()
        cr.translate(dx * k, dy * k)
        path()
        cr.set_line_width(spread * k * 2)
        _src(cr, name, alpha / steps * 1.3)
        cr.fill_preserve()
        cr.stroke()
        cr.restore()


# ── sagome ────────────────────────────────────────────────────────────────
def _face_path(cr, hy):
    """Ovale morbido, guance piene, mento piccolo."""
    cr.new_path()
    cr.move_to(CX, hy - 104)
    cr.curve_to(CX + 60, hy - 104, CX + 82, hy - 60, CX + 82, hy - 6)
    cr.curve_to(CX + 82, hy + 34, CX + 72, hy + 62, CX + 50, hy + 86)
    cr.curve_to(CX + 32, hy + 104, CX + 15, hy + 109, CX, hy + 109)
    cr.curve_to(CX - 15, hy + 109, CX - 32, hy + 104, CX - 50, hy + 86)
    cr.curve_to(CX - 72, hy + 62, CX - 82, hy + 34, CX - 82, hy - 6)
    cr.curve_to(CX - 82, hy - 60, CX - 60, hy - 104, CX, hy - 104)
    cr.close_path()


# Nuvola di ricci intorno alla testa: (centro y, semiassi) e ondulazione.
CLOUD = (-34.0, 128.0, 108.0)


def _cloud_r(a):
    """Raggio della nuvola nella direzione a: ellisse con i ricci sul bordo."""
    _, rx, ry = CLOUD
    bump = abs(math.sin(a * 9 + .7)) * 9 + abs(math.sin(a * 14 + 2.1)) * 4
    return rx * math.cos(a), ry * math.sin(a), bump


def _hair_back_path(cr, hy):
    """La sagoma di tutti i capelli: una nuvola di ricci, gonfia sui lati,
    che dietro il collo si stringe in due ciuffi di riccioli."""
    oy = hy + CLOUD[0]
    cr.new_path()
    n = 72
    pts = []
    for i in range(n):
        a = math.pi * .62 + 2 * math.pi * i / n          # parte in basso a sinistra
        x, y, b = _cloud_r(a)
        k = 1 + b / 120
        if math.sin(a) > .55:                             # sotto: dietro il collo, più stretta
            k *= .9
        pts.append((CX + x * k, oy + y * k))
    cr.move_to(*pts[0])
    for i in range(1, n + 1):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i % n]
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        dx, dy = mx - CX, my - oy
        d = math.hypot(dx, dy) or 1
        cr.curve_to(x0 + dx / d * 4, y0 + dy / d * 4, x1 + dx / d * 4, y1 + dy / d * 4, x1, y1)
    cr.close_path()


def _hairline_path(cr, hy):
    """I ricci davanti: dalla sommità della nuvola fino all'attaccatura,
    che scende ondulata sulla fronte con la riga appena a destra."""
    oy = hy + CLOUD[0]
    cr.new_path()
    # bordo esterno: metà alta della nuvola, da sinistra a destra
    first = True
    for i in range(37):
        a = math.pi + math.pi * i / 36
        x, y, b = _cloud_r(a)
        k = 1 + b / 120
        p = (CX + x * k * .99, oy + y * k * .99)
        if first:
            cr.move_to(*p)
            first = False
        else:
            cr.line_to(*p)
    # lato destro: scende sulla tempia
    cr.curve_to(CX + 128, hy - 10, CX + 104, hy + 6, CX + 84, hy - 6)
    # attaccatura ondulata, da destra a sinistra (ogni onda è un riccio)
    waves = ((CX + 76, hy - 40), (CX + 58, hy - 62), (CX + 36, hy - 74), (CX + 14, hy - 80),
             (CX - 6, hy - 76), (CX - 30, hy - 72), (CX - 52, hy - 62), (CX - 70, hy - 44), (CX - 84, hy - 10))
    prev = (CX + 84, hy - 6)
    for x, y in waves:
        mx, my = (prev[0] + x) / 2, (prev[1] + y) / 2
        nx, ny = -(y - prev[1]), (x - prev[0])                  # normale verso il basso
        d = math.hypot(nx, ny) or 1
        cr.curve_to(prev[0] + nx / d * 2, prev[1] + ny / d * 2, mx + nx / d * 9, my + ny / d * 9, x, y)
        prev = (x, y)
    cr.curve_to(CX - 104, hy + 6, CX - 130, hy - 10, CX - 134, hy - 40)
    cr.close_path()


def _eye_path(cr, x, y, s, open_):
    """Occhio grande e tondo, con l'angolo esterno che scende appena;
    s = -1 sinistro, 1 destro; open_ da 0 a 1."""
    top, bot = 19 * open_, 12 * open_
    cr.new_path()
    cr.move_to(x - s * 20, y + 1)
    cr.curve_to(x - s * 15, y - top, x + s * 10, y - top - 2, x + s * 21, y + 1 - 2 * open_)
    cr.curve_to(x + s * 15, y + bot, x - s * 9, y + bot + 2, x - s * 20, y + 1)
    cr.close_path()


# ── parti ─────────────────────────────────────────────────────────────────
def _orbit(cr, m, hy, front):
    """L'orbita: metà dietro la testa, metà davanti."""
    ring = m.ring
    sweep = m.orbit_sweep
    cr.save()
    cr.translate(CX, hy - 8)
    cr.rotate(-.26)
    cr.save()
    cr.scale(166, 46)
    if sweep < 1:
        if not front or sweep <= 0:
            cr.restore()
            cr.restore()
            return
        cr.new_sub_path()
        cr.arc(0, 0, 1, -math.pi / 2, -math.pi / 2 + sweep * 2 * math.pi)
    else:
        cr.new_sub_path()
        cr.arc(0, 0, 1, *((0.0, math.pi) if front else (math.pi, 2 * math.pi)))
    cr.restore()
    cr.set_source_rgba(*_c("orbit", (.14 if front else .10) + ring * .2))
    cr.set_line_width(5 + ring * 6)
    cr.stroke_preserve()
    cr.set_source_rgba(*_c("orbit", .95 if front else .55))
    cr.set_line_width(1.3 + ring * 2.4)
    cr.stroke()
    a = m.orbit
    ox, oy = math.cos(a) * 166, math.sin(a) * 46
    dot_front = math.sin(a) > 0
    if dot_front == front and m.state != "paused" and sweep >= 1:
        r = 4.5 + ring * 2
        cr.set_source(_radial(ox, oy, 0, r * 3.6, _c("glow", .6), _c("glow", 0)))
        _ell(cr, ox, oy, r * 3.6, r * 3.6)
        cr.fill()
        _ell(cr, ox, oy, r, r)
        cr.set_source(_radial(ox - r * .3, oy - r * .3, 0, r, _c("sweater_hi"), _c("plum_dark")))
        cr.fill_preserve()
        _src(cr, "cream")
        cr.set_line_width(1.4)
        cr.stroke()
    cr.restore()


def _shoulders_path(cr):
    cr.new_path()
    cr.move_to(CX - 178, 400)
    cr.curve_to(CX - 172, 350, CX - 120, 330, CX - 46, 322)
    cr.curve_to(CX - 20, 336, CX + 20, 336, CX + 46, 322)
    cr.curve_to(CX + 120, 330, CX + 172, 350, CX + 178, 400)
    cr.close_path()


def _vee_path(cr):
    """Lo scollo a V fra i risvolti, dove si vede l'abito prugna."""
    cr.new_path()
    cr.move_to(CX - 30, 330)
    cr.curve_to(CX - 22, 356, CX - 14, 380, CX - 4, 400)
    cr.line_to(CX + 4, 400)
    cr.curve_to(CX + 14, 380, CX + 22, 356, CX + 30, 330)
    cr.curve_to(CX + 12, 340, CX - 12, 340, CX - 30, 330)
    cr.close_path()


def _body(cr, hy):
    # collo, con l'ombra della testa
    cr.new_path()
    cr.move_to(CX - 24, hy + 80)
    cr.curve_to(CX - 24, hy + 108, CX - 27, hy + 124, CX - 40, hy + 132)
    cr.curve_to(CX - 14, hy + 156, CX + 14, hy + 156, CX + 40, hy + 132)
    cr.curve_to(CX + 27, hy + 124, CX + 24, hy + 108, CX + 24, hy + 80)
    cr.close_path()
    cr.set_source(_linear(CX - 30, 0, CX + 30, 0, (0, _c("skin_mid")), (.6, _c("skin_shade")), (1, _c("skin_deep"))))
    cr.fill()
    # cappotto chiaro, luce da sinistra
    _shoulders_path(cr)
    cr.set_source(_linear(CX - 170, 330, CX + 170, 400, (0, _c("cream")), (.55, _c("cream_sh")), (1, _c("cream_deep"))))
    cr.fill()
    # abito prugna nello scollo
    _vee_path(cr)
    cr.set_source(_linear(0, 330, 0, 400, (0, _c("plum_dark")), (1, _c("sweater"))))
    cr.fill()
    # risvolti a scialle: la piega e il bordo a smerlo lungo lo scollo
    for s in (-1, 1):
        cr.move_to(CX + s * 46, 324)
        cr.curve_to(CX + s * 84, 338, CX + s * 104, 366, CX + s * 108, 400)
        _src(cr, "cream_deep", .9)
        cr.set_line_width(1.8)
        cr.stroke()
        cr.move_to(CX + s * 47, 327)
        cr.curve_to(CX + s * 84, 341, CX + s * 102, 368, CX + s * 105, 400)
        _src(cr, "spark", .5)
        cr.set_line_width(1)
        cr.stroke()
        for i in range(7):                       # smerlo: piccoli archi lungo il bordo
            t0, t1 = i / 7, (i + 1) / 7
            y0, y1 = 332 + t0 * 68, 332 + t1 * 68
            x0 = CX + s * (30 - t0 * 26 + 3)
            x1 = CX + s * (30 - t1 * 26 + 3)
            cr.move_to(x0, y0)
            cr.curve_to(x0 + s * 7, y0 + 1, x1 + s * 7, y1 - 1, x1, y1)
        _src(cr, "cream_deep")
        cr.set_line_width(2.2)
        cr.stroke()
    # ciondolo: una piccola orbita su una catenina sottile
    cr.move_to(CX - 22, 330)
    cr.curve_to(CX - 12, 350, CX + 12, 350, CX + 22, 330)
    _src(cr, "cream", .6)
    cr.set_line_width(.7)
    cr.stroke()
    _ell(cr, CX, 350, 7, 3, -.26)
    _src(cr, "orbit")
    cr.set_line_width(1.2)
    cr.stroke()
    _ell(cr, CX + 5, 348.5, 1.9, 1.9)
    _src(cr, "cream")
    cr.fill()


def _pencil(cr, hy):
    """La matita, infilata fra i ricci sopra l'orecchio destro."""
    cr.save()
    cr.translate(CX + 104, hy - 30)
    cr.rotate(-.98)
    for x0, x1, col in ((-4.5, -1.5, "wood"), (-1.5, 1.5, "wood_mid"), (1.5, 4.5, "wood_dark")):
        cr.rectangle(x0, -40, x1 - x0, 70)
        _src(cr, col)
        cr.fill()
    cr.rectangle(-4.5, -49, 9, 9)
    cr.set_source(_linear(-4.5, 0, 4.5, 0, (0, _c("eraser")), (1, _c("blush"))))
    cr.fill()
    cr.rectangle(-4.7, -41, 9.4, 4)
    cr.set_source(_linear(-4.7, 0, 4.7, 0, (0, _c("spark")), (.5, _c("ferrule")), (1, _c("skin_line"))))
    cr.fill()
    cr.move_to(-4.5, 30)
    cr.line_to(4.5, 30)
    cr.line_to(0, 44)
    cr.close_path()
    cr.set_source(_linear(-4.5, 0, 4.5, 0, (0, _c("cream")), (1, _c("skin_deep"))))
    cr.fill()
    cr.move_to(-1.7, 39)
    cr.line_to(1.7, 39)
    cr.line_to(0, 44)
    cr.close_path()
    _src(cr, "lead")
    cr.fill()
    cr.restore()


def _loops(cr, rnd, n, x0, y0, x1, y1, shade=None):
    """Tanti piccoli anelli aperti, scuri e chiari: la trama dei ricci.
    shade(x, y) dice quanto è in ombra quel punto (0 luce, 1 ombra)."""
    dark, light = [], []
    for _ in range(n):
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        r = rnd.uniform(2.2, 4.6)
        a = rnd.uniform(0, 2 * math.pi)
        sh = shade(x, y) if shade else .5
        (dark if rnd.random() < .35 + sh * .4 else light).append((x, y, r, a, rnd.uniform(1.1, 1.8) * math.pi))
    for group, name, alpha, width in ((dark, "hair_deep", .34, 1.0), (light, "hair_shine", .38, .9)):
        for x, y, r, a, sweep in group:
            cr.save()                            # anelli un po' allungati, come boccoli
            cr.translate(x, y)
            cr.scale(.8, 1.15)
            cr.new_sub_path()
            cr.arc(0, 0, r, a, a + sweep)
            cr.restore()
        _src(cr, name, alpha)
        cr.set_line_width(width)
        cr.stroke()


def _curl(cr, x, y, r, rnd, tone=0.0):
    """Un ciuffo di ricci: una palla morbida, senza contorno, con la trama."""
    hi, mid, dk = ("hair_hi", "hair", "hair_dark") if tone < .5 else ("hair", "hair_dark", "hair_deep")
    cr.set_source(_radial(x, y, 0, r * 1.15, (0, _c(hi)), (.5, _c(mid)), (.85, _c(dk, .9)), (1, _c(dk, 0)),
                          fx=x - r * .35, fy=y - r * .4))
    _ell(cr, x, y, r * 1.15, r * 1.08)
    cr.fill()
    _loops(cr, rnd, int(r * 2.2), x - r * .8, y - r * .8, x + r * .8, y + r * .8, lambda _x, _y: tone)


def _clumps(cr, rnd, n, x0, y0, x1, y1, shade):
    """Rigonfiamenti di luce e d'ombra: il volume della capigliatura."""
    for _ in range(n):
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        r = rnd.uniform(12, 24)
        dark = rnd.random() < .3 + shade(x, y) * .45
        name = "hair_deep" if dark else "hair_shine"
        cr.set_source(_radial(x, y, 0, r, _c(name, .32 if dark else .4), _c(name, 0)))
        _ell(cr, x, y, r, r)
        cr.fill()


def _frizz(cr, hy, rnd, n, alpha):
    """Peli sottili e crespi sul bordo della nuvola: l'alone in controluce."""
    oy = hy + CLOUD[0]
    for _ in range(n):
        a = rnd.uniform(math.pi * .8, math.pi * 2.2)
        x, y, b = _cloud_r(a)
        k = (1 + b / 120) * rnd.uniform(.9, 1.0)
        px, py = CX + x * k, oy + y * k
        d = math.hypot(px - CX, py - oy) or 1
        ux, uy = (px - CX) / d, (py - oy) / d
        ln = rnd.uniform(5, 16)
        bend = rnd.uniform(-6, 6)
        cr.move_to(px, py)
        cr.curve_to(px + ux * ln * .4 - uy * bend, py + uy * ln * .4 + ux * bend,
                    px + ux * ln * .8 + uy * bend, py + uy * ln * .8 - ux * bend,
                    px + ux * ln, py + uy * ln)
    _src(cr, "hair_hi", alpha)
    cr.set_line_width(.7)
    cr.stroke()


def _head_base(cr, hy):
    """Le parti della testa che non si muovono: si disegnano una volta."""
    rnd = random.Random(1920)
    # alone di controluce dietro i capelli
    cr.set_source(_radial(CX, hy - 40, 90, 190, (0, _c("hair_shine", .55)), (1, _c("hair_shine", 0))))
    _ell(cr, CX, hy - 40, 190, 175)
    cr.fill()
    # capelli dietro: la nuvola, il volume, la trama dei ricci
    shade = lambda x, y: min(1.0, max(0.0, (x - CX + 60) / 220 + (y - hy + 40) / 200))
    _hair_back_path(cr, hy)
    cr.set_source(_radial(CX - 30, hy - 90, 20, 170, (0, _c("hair_hi")), (.5, _c("hair")), (1, _c("hair_dark"))))
    cr.fill()
    cr.save()
    _hair_back_path(cr, hy)
    cr.clip()
    _clumps(cr, rnd, 40, CX - 140, hy - 160, CX + 140, hy + 80, shade)
    _loops(cr, rnd, 900, CX - 140, hy - 160, CX + 140, hy + 80, shade)
    cr.restore()
    for s in (-1, 1):                                    # riccioli sulla nuca, dietro la mascella
        for dx, dy, r in ((70, 76, 15), (52, 90, 13), (84, 58, 14)):
            _curl(cr, CX + s * dx, hy + dy, r, rnd, 1.0)
    _frizz(cr, hy, rnd, 220, .45)
    # ombra della testa sul collo
    _ell(cr, CX, hy + 98, 34, 13)
    _src(cr, "skin_deep", .6)
    cr.fill()
    # volto: base, poi chiaroscuro
    _face_path(cr, hy)
    cr.set_source(_radial(CX - 18, hy - 14, 16, 132, (0, _c("skin")), (.62, _c("skin_mid")), (1, _c("skin_shade"))))
    cr.fill()
    cr.save()
    _face_path(cr, hy)
    cr.clip()
    cr.set_source(_linear(CX + 20, 0, CX + 84, 0, (0, _c("skin_shade", 0)), (1, _c("skin_deep", .5))))
    cr.paint()
    cr.set_source(_linear(0, hy + 70, 0, hy + 112, (0, _c("skin_shade", 0)), (1, _c("skin_shade", .7))))
    cr.paint()
    # ombra dei ricci sulla fronte e sulle tempie
    _soft_fill(cr, lambda: _hairline_path(cr, hy), "skin_deep", .5, 3.5, dx=3, dy=7)
    # luce: fronte, zigomi, mento (pelle di porcellana)
    cr.set_source(_radial(CX - 20, hy - 42, 0, 50, _c("spark", .45), _c("spark", 0)))
    cr.paint()
    for s, a in ((-1, .5), (1, .25)):
        cr.set_source(_radial(CX + s * 44, hy + 20, 0, 24, _c("spark", a), _c("spark", 0)))
        cr.paint()
    cr.set_source(_radial(CX - 6, hy + 96, 0, 14, _c("spark", .35), _c("spark", 0)))
    cr.paint()
    for s, a in ((-1, .32), (1, .26)):                  # appena un velo di cipria rosa
        cr.save()
        cr.translate(CX + s * 50, hy + 34)
        cr.scale(1.0, .64)
        cr.set_source(_radial(0, 0, 0, 28, (0, _c("blush", a)), (.6, _c("blush", a * .45)), (1, _c("blush", 0))))
        cr.paint()
        cr.restore()
    # ombretto scuro e sfumato intorno agli occhi (trucco anni Venti)
    for s in (-1, 1):
        cr.save()
        cr.translate(CX + s * 36, hy + 2)
        cr.scale(1.0, .78)
        cr.set_source(_radial(0, 0, 8, 34, (0, _c("shadow", .55)), (.55, _c("shadow", .28)), (1, _c("shadow", 0))))
        cr.paint()
        cr.restore()
    cr.restore()
    _nose(cr, hy)


def _head_live(cr, m, hy):
    """Le parti che cambiano a ogni fotogramma."""
    gx, gy = m.gaze
    _eyes(cr, m, hy, gx, gy)
    _mouth(cr, m, hy)


def _hair_front(cr, hy):
    rnd = random.Random(1927)
    _hairline_path(cr, hy)
    cr.set_source(_radial(CX - 40, hy - 110, 10, 150, (0, _c("hair_hi")), (.55, _c("hair")), (1, _c("hair_dark"))))
    cr.fill()
    shade = lambda x, y: min(1.0, max(0.0, (x - CX + 40) / 200 + (y - hy + 60) / 160))
    cr.save()
    _hairline_path(cr, hy)
    cr.clip()
    _clumps(cr, rnd, 34, CX - 140, hy - 160, CX + 140, hy + 10, shade)
    _loops(cr, rnd, 950, CX - 140, hy - 160, CX + 140, hy + 10, shade)
    cr.restore()
    # riccioli che scendono sulla fronte e sulle tempie
    for x, y, r in ((CX - 60, hy - 56, 8), (CX - 36, hy - 70, 7), (CX + 26, hy - 78, 7), (CX + 50, hy - 64, 8),
                    (CX + 70, hy - 44, 8), (CX - 78, hy - 32, 9)):
        _curl(cr, x, y, r, rnd, 0.0)
    # ciuffi di riccioli sui lati del viso, fino alla mascella
    for s in (-1, 1):
        for dx, dy, r in ((110, -8, 13), (92, -24, 15), (100, 4, 15), (94, 30, 14), (82, 52, 12)):
            _curl(cr, CX + s * dx, hy + dy, r, rnd, 0.0 if s < 0 or dy < 0 else 1.0)
    _pencil(cr, hy)
    for dx, dy, r in ((104, -2, 12), (96, 22, 12)):          # due ricci davanti alla matita
        _curl(cr, CX + dx, hy + dy, r, rnd, 1.0)
    # orecchino a forma d'orbita, che spunta dai ricci
    x, y = CX + 84, hy + 62
    cr.move_to(x, y - 6)
    cr.line_to(x, y)
    _src(cr, "plum_dark", .8)
    cr.set_line_width(.8)
    cr.stroke()
    _ell(cr, x, y + 3, 3, 3)
    _src(cr, "orbit")
    cr.fill()
    _frizz(cr, hy, rnd, 160, .5)


def _rim(cr, m, hy):
    """Riflesso rosa dell'orbita sul bordo destro dei capelli."""
    cr.save()
    cr.rectangle(CX + 80, hy - 160, 80, 230)
    cr.clip()
    _hair_back_path(cr, hy)
    cr.clip_preserve()
    cr.set_source(_linear(CX + 90, 0, CX + 144, 0, (0, _c("orbit", 0)), (1, _c("orbit", .45 + m.ring * .2))))
    cr.set_line_width(7)
    cr.stroke()
    cr.restore()


def _eyes(cr, m, hy, gx, gy):
    ey = hy + 6
    odd = m.odd
    for s in (-1, 1):
        x = CX + s * 36
        lid = m.lid_of(s)
        open_ = max(.05, 1 - lid * .93) * (1 + (.08 * odd if s < 0 else 0))
        heavy = odd if s > 0 else 0.0                    # la palpebra strana: solo la destra
        # piega della palpebra, alta e tonda
        cr.move_to(x - s * 18, ey - 12 - 6 * open_)
        cr.curve_to(x - s * 9, ey - 21 - 7 * open_, x + s * 10, ey - 22 - 7 * open_, x + s * 21, ey - 10 - 4 * open_)
        _src(cr, "kohl", .18)
        cr.set_line_width(2.4)
        cr.stroke()
        # ombretto sulla palpebra, dalla rima alla piega
        cr.new_path()
        cr.move_to(x - s * 21, ey + 1)
        cr.curve_to(x - s * 15, ey - 19 * open_, x + s * 10, ey - 19 * open_ - 2, x + s * 24, ey - 2)
        cr.curve_to(x + s * 18, ey - 14 - 6 * open_, x - s * 6, ey - 24 - 7 * open_, x - s * 20, ey - 12)
        cr.close_path()
        cr.set_source(_linear(0, ey - 26, 0, ey, (0, _c("shadow", .15)), (1, _c("shadow", .55))))
        cr.fill()
        # bianco dell'occhio
        _eye_path(cr, x, ey, s, open_)
        cr.set_source(_linear(0, ey - 19, 0, ey + 12, (0, _c("white_sh")), (.45, _c("white")), (1, _c("white"))))
        cr.fill_preserve()
        cr.save()
        cr.clip()
        ix, iy = x + gx, ey + gy + 1
        # iride chiara (occhi chiari da diva), anello scuro, pupilla grande
        cr.set_source(_radial(ix, iy, 0, 12, (0, _c("iris")), (.5, _c("iris_hi")), (.82, _c("iris")), (1, _c("iris_dark")),
                              fx=ix, fy=iy + 3))
        _ell(cr, ix, iy, 12, 12.5)
        cr.fill()
        for k in range(16):                      # fibre dell'iride
            a = k / 16 * 2 * math.pi
            cr.move_to(ix + math.cos(a) * 5.2, iy + math.sin(a) * 5.4)
            cr.line_to(ix + math.cos(a + .1) * 10.5, iy + math.sin(a + .1) * 11)
        _src(cr, "iris_dark", .3)
        cr.set_line_width(.7)
        cr.stroke()
        _ell(cr, ix, iy, 12, 12.5)
        _src(cr, "iris_dark")
        cr.set_line_width(1.8)
        cr.stroke()
        _ell(cr, ix, iy, 5.4, 5.8)
        _src(cr, "line")
        cr.fill()
        # ombra della palpebra sull'iride
        cr.rectangle(x - 24, ey - 22, 48, 10 + (1 - open_) * 16)
        cr.set_source(_linear(0, ey - 22, 0, ey - 7 + (1 - open_) * 16, (0, _c("iris_dark", .55)), (1, _c("iris_dark", 0))))
        cr.fill()
        _ell(cr, ix + 4, iy - 4.6, 3, 3.3)
        _src(cr, "spark")
        cr.fill()
        _ell(cr, ix - 3.4, iy + 4.4, 1.3, 1.3)
        _src(cr, "spark", .85)
        cr.fill()
        cr.restore()
        top = 19 * open_
        # palpebra che scende quando sbatte gli occhi
        if open_ < .9:
            cr.save()
            _eye_path(cr, x, ey, s, 1.0)
            cr.clip()
            cr.new_path()
            cr.move_to(x - s * 23, ey + 1)
            cr.curve_to(x - s * 15, ey - top, x + s * 10, ey - top - 2, x + s * 23, ey + 1 - 2 * open_)
            cr.line_to(x + s * 23, ey - 24)
            cr.line_to(x - s * 23, ey - 24)
            cr.close_path()
            cr.set_source(_linear(0, ey - 24, 0, ey, (0, _c("skin_mid")), (1, _c("shadow"))))
            cr.fill()
            cr.restore()
        # la palpebra pesante: cala storta, più bassa verso l'esterno,
        # e copre metà dell'iride; trema appena mentre scende
        if heavy > .01:
            drop = heavy * 17
            cr.save()
            _eye_path(cr, x, ey, s, open_)
            cr.clip()
            cr.new_path()
            cr.move_to(x - s * 24, ey - 22)
            cr.line_to(x + s * 24, ey - 22)
            cr.line_to(x + s * 24, ey - 15 + drop + 3 * heavy)
            cr.curve_to(x + s * 10, ey - 18 + drop * 1.05, x - s * 10, ey - 19 + drop * .85, x - s * 24, ey - 17 + drop * .7)
            cr.close_path()
            cr.set_source(_linear(0, ey - 22, 0, ey - 12 + drop, (0, _c("skin_mid")), (.6, _c("shadow")), (1, _c("kohl", .9))))
            cr.fill()
            cr.move_to(x - s * 24, ey - 17 + drop * .7)
            cr.curve_to(x - s * 10, ey - 19 + drop * .85, x + s * 10, ey - 18 + drop * 1.05, x + s * 24, ey - 15 + drop + 3 * heavy)
            _src(cr, "kohl")
            cr.set_line_width(2.8)
            cr.stroke()
            cr.restore()
        # rima ciliare: un tratto di kohl spesso, allungato all'esterno.
        # Sull'occhio dalla palpebra pesante, rima e ciglia scendono con lei.
        cr.save()
        if heavy > .01:
            cr.translate(0, heavy * 17 * .9)
        cr.new_path()
        cr.move_to(x - s * 21, ey + 1)
        cr.curve_to(x - s * 15, ey - top, x + s * 10, ey - top - 2, x + s * 22, ey + 1 - 2 * open_)
        cr.curve_to(x + s * 26, ey - 1, x + s * 28, ey - 2, x + s * 29, ey - 4)
        cr.curve_to(x + s * 22, ey - 6 * open_ - 3, x + s * 10, ey - top - 5.5, x - s * 15, ey - top - 2.6)
        cr.curve_to(x - s * 19, ey - top * .5 - 2, x - s * 21, ey - 1, x - s * 21, ey + 1)
        cr.close_path()
        _src(cr, "kohl")
        cr.fill()
        # ciglia lunghe e folte, da diva
        for k, (bx, cx_, lx, ly) in enumerate(((20, 26, 31, -11), (15, 19, 22, -20), (8, 10, 11, -25), (0, 0, -1, -26))):
            bt = ey - (top * (1 - (bx / 22) ** 2) if abs(bx) < 22 else 0) - 1
            cr.move_to(x + s * bx, bt)
            cr.curve_to(x + s * cx_, bt - 4, x + s * (lx - 1), ey + ly * open_ + 2, x + s * lx, ey + ly * open_)
            cr.set_line_width(1.8 - k * .25)
            cr.stroke()
        cr.restore()
        # kohl sotto l'occhio, sbavato
        cr.move_to(x - s * 18, ey + 7 * open_)
        cr.curve_to(x - s * 8, ey + 13 * open_, x + s * 10, ey + 12 * open_, x + s * 22, ey + 1)
        _src(cr, "kohl", .25)
        cr.set_line_width(5)
        cr.stroke_preserve()
        _src(cr, "kohl", .85)
        cr.set_line_width(1.6)
        cr.stroke()
        # sopracciglio: sottile, disegnato a matita, arco alto e lungo.
        # Con la palpebra strana il sinistro si alza e il destro si abbassa.
        raise_ = m.brow * 3.4 + (5 * odd if s < 0 else -3 * odd)
        by = ey - 36 - raise_
        cr.new_path()
        cr.move_to(x - s * 18, by + 8)
        cr.curve_to(x - s * 10, by - 3, x + s * 6, by - 6 - (2 * odd if s < 0 else 0), x + s * 26, by + 9)
        cr.curve_to(x + s * 6, by - 4.6, x - s * 9, by - 2.2, x - s * 17, by + 9.0)
        cr.close_path()
        cr.set_source(_linear(x - s * 18, 0, x + s * 26, 0, (0, _c("brow", .9)), (.5, _c("brow")), (1, _c("brow", .6))))
        cr.fill()


def _nose(cr, hy):
    for w, a in ((7, .05), (4, .07), (2, .09)):
        cr.move_to(CX + 6, hy + 10)
        cr.curve_to(CX + 8, hy + 22, CX + 9, hy + 32, CX + 9, hy + 40)
        _src(cr, "skin_deep", a)
        cr.set_line_width(w)
        cr.stroke()
    cr.move_to(CX - 6, hy + 42)
    cr.curve_to(CX - 3, hy + 46, CX + 5, hy + 46, CX + 8, hy + 42)
    _src(cr, "skin_line", .7)
    cr.set_line_width(1.3)
    cr.stroke()
    for s in (-1, 1):
        cr.move_to(CX + s * 6 + 1, hy + 41)
        cr.curve_to(CX + s * 9 + 1, hy + 40, CX + s * 9 + 1, hy + 44, CX + s * 5 + 1, hy + 45)
        _src(cr, "skin_line", .5)
        cr.set_line_width(1.0)
        cr.stroke()
    _ell(cr, CX - 1, hy + 37, 3.2, 2.4)
    _src(cr, "spark", .6)
    cr.fill()
    _ell(cr, CX + 1, hy + 49, 9, 2.2)
    _src(cr, "skin_deep", .28)
    cr.fill()


def _mouth(cr, m, hy):
    """Bocca piccola e scura, a cuore, con l'arco di Cupido marcato;
    con la palpebra strana l'angolo destro sale in un mezzo sorriso."""
    my = hy + 68
    rnd = m.mouth_round
    mw = (12 + 9 * m.mouth_w) * (1 - .25 * rnd)
    mh = max(14 * m.mouth_h, 0.0)
    smile = (.8 + m.smile * 3.2) * (1 - rnd * .7)
    sk = 2.6 * m.odd                                       # sbieco: l'angolo destro più in alto
    cyl, cyr = my - smile + sk * .4, my - smile - sk
    top_in = my - mh * (.42 + .18 * rnd)
    bot_in = my + mh * (.58 + .18 * rnd) + smile * .25
    ctl = .5 - .2 * rnd

    def opening():
        cr.new_path()
        cr.move_to(CX - mw, cyl)
        cr.curve_to(CX - mw * ctl, top_in, CX + mw * ctl, top_in, CX + mw, cyr)
        cr.curve_to(CX + mw * ctl, bot_in, CX - mw * ctl, bot_in, CX - mw, cyl)
        cr.close_path()

    _ell(cr, CX + 2, bot_in + 10, mw * .55, 2.8)
    _src(cr, "skin_deep", .35)
    cr.fill()
    if mh > 1.2:
        opening()
        cr.set_source(_linear(0, top_in, 0, bot_in, (0, _c("mouth_deep")), (1, _c("mouth"))))
        cr.fill_preserve()
        cr.save()
        cr.clip()
        tooth = min(5, mh * .42)
        cr.new_path()
        cr.move_to(CX - mw, top_in - 2)
        cr.line_to(CX + mw, top_in - 2)
        cr.line_to(CX + mw * .8, top_in + tooth)
        cr.curve_to(CX + mw * .3, top_in + tooth + 1.2, CX - mw * .3, top_in + tooth + 1.2, CX - mw * .8, top_in + tooth)
        cr.close_path()
        cr.set_source(_linear(0, top_in, 0, top_in + tooth, (0, _c("teeth")), (1, _c("teeth_sh"))))
        cr.fill()
        if m.mouth_w > .78 and mh > 4:
            cr.rectangle(CX - mw * .6, bot_in - 3.5, mw * 1.2, 4)
            _src(cr, "teeth_sh", .9)
            cr.fill()
        elif mh > 6:
            _ell(cr, CX + 1, bot_in + 1, mw * .58, mh * .3 + 1)
            cr.set_source(_linear(0, bot_in - mh * .3, 0, bot_in, (0, _c("tongue")), (1, _c("lip_dark"))))
            cr.fill()
        cr.restore()
    # labbro superiore: due punte alte e una V profonda nel mezzo
    cr.new_path()
    cr.move_to(CX - mw - 1, cyl)
    cr.curve_to(CX - mw * .7, top_in - 4, CX - 8, top_in - 9.5, CX - 5, top_in - 9.5)
    cr.curve_to(CX - 2.5, top_in - 9.3, CX - 1, top_in - 5.5, CX, top_in - 5)
    cr.curve_to(CX + 1, top_in - 5.5, CX + 2.5, top_in - 9.3, CX + 5, top_in - 9.5)
    cr.curve_to(CX + 8, top_in - 9.5, CX + mw * .7, top_in - 4, CX + mw + 1, cyr)
    cr.curve_to(CX + mw * ctl, top_in + .5, CX - mw * ctl, top_in + .5, CX - mw - 1, cyl)
    cr.close_path()
    cr.set_source(_linear(0, top_in - 9, 0, top_in, (0, _c("lip")), (1, _c("lip_dark"))))
    cr.fill()
    # labbro inferiore, pieno e tondo, con il riflesso
    cr.new_path()
    cr.move_to(CX - mw - 1, cyl)
    cr.curve_to(CX - mw * ctl, bot_in - .5, CX + mw * ctl, bot_in - .5, CX + mw + 1, cyr)
    cr.curve_to(CX + mw * .8, bot_in + 7, CX + 7, bot_in + 9, CX, bot_in + 9)
    cr.curve_to(CX - 7, bot_in + 9, CX - mw * .8, bot_in + 7, CX - mw - 1, cyl)
    cr.close_path()
    cr.set_source(_linear(0, bot_in, 0, bot_in + 9, (0, _c("lip_dark")), (.45, _c("lip")), (1, _c("lip"))))
    cr.fill()
    _ell(cr, CX - 3, bot_in + 4, mw * .26, 1.3)
    _src(cr, "lip_hi", .7)
    cr.fill()
    if mh <= 1.2:
        cr.move_to(CX - mw - 1, cyl)
        cr.curve_to(CX - mw * ctl, top_in + 1.2, CX + mw * ctl, top_in + 1.2, CX + mw + 1, cyr)
        _src(cr, "mouth", .9)
        cr.set_line_width(1.2)
        cr.stroke()


# ── la materializzazione ──────────────────────────────────────────────────
def _targets():
    """Punti della sagoma verso cui volano le scie: contorno dei capelli e
    del volto, occhi, bocca, spalle."""
    pts = []
    hy = CY
    for i in range(60):
        a = 2 * math.pi * i / 60
        pts.append((CX + math.cos(a) * 134, hy - 34 + math.sin(a) * 114))
    for i in range(36):
        a = 2 * math.pi * i / 36
        pts.append((CX + math.cos(a) * 84, hy + 4 + math.sin(a) * 106))
    for s in (-1, 1):
        for i in range(14):
            a = 2 * math.pi * i / 14
            pts.append((CX + s * 36 + math.cos(a) * 22, hy + 6 + math.sin(a) * 15))
    for i in range(10):
        pts.append((CX - 18 + i * 4, hy + 66 + math.sin(i / 9 * math.pi) * 4))
    for i in range(24):
        t = i / 23
        pts.append((CX - 166 + t * 332, 392 - math.sin(t * math.pi) * 62))
    return pts


_PARTICLES = None


def _particles():
    global _PARTICLES
    if _PARTICLES is None:
        rnd = random.Random(7)
        out = []
        for tx, ty in _targets():
            a = rnd.uniform(0, 2 * math.pi)
            d = rnd.uniform(220, 380)
            out.append((CX + math.cos(a) * d, CY + math.sin(a) * d, tx, ty,
                        rnd.uniform(0, .3), rnd.uniform(1.2, 2.6), rnd.uniform(-1.6, 1.6)))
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
        cr.set_source(_linear(px, py, x, y, (0, _c("orbit", 0)), (1, _c("orbit", alpha * .55))))
        cr.set_line_width(size * .6)
        cr.stroke()
        cr.set_source(_radial(x, y, 0, size * 3.4, _c("orbit", alpha), _c("orbit", 0)))
        _ell(cr, x, y, size * 3.4, size * 3.4)
        cr.fill()
        _ell(cr, x, y, size * .7, size * .7)
        _src(cr, "spark", alpha)
        cr.fill()


def _device_scale(cr):
    """Pixel veri per pixel logico (schermi ad alta densità: 2)."""
    try:
        return max(1.0, cr.get_target().get_device_scale()[0])
    except (AttributeError, cairo.Error):
        return 1.0


# ── livelli in memoria ────────────────────────────────────────────────────
# Capelli, viso, ombre e maglione non cambiano: si disegnano una volta per
# dimensione della finestra e poi si incollano (il respiro e l'inclinazione
# della testa li spostano soltanto). A ogni fotogramma si ridisegnano solo
# occhi, sopracciglia, bocca, orbita e riflesso: circa un quinto del lavoro.
_LAYERS = {}
_MAX_LAYERS = 10
TILT_STEP = .004       # l'inclinazione si salva a passi di circa un quarto di grado


def _layer(name, scale, paint, tilt=0.0):
    key = (name, round(scale, 3), tilt)
    surf = _LAYERS.pop(key, None)
    if surf is not None:
        _LAYERS[key] = surf                        # il più recente va in fondo
        return surf
    if surf is None:
        while len(_LAYERS) >= _MAX_LAYERS:
            del _LAYERS[next(iter(_LAYERS))]
        side = int(math.ceil(400 * scale)) + 2
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, side, side)
        lc = cairo.Context(surf)
        lc.scale(scale, scale)
        lc.set_line_cap(cairo.LINE_CAP_ROUND)
        lc.set_line_join(cairo.LINE_JOIN_ROUND)
        if tilt:
            # la testa inclinata è l'immagine diritta, ruotata: ridisegnare
            # i ricci a ogni passo d'inclinazione costerebbe troppo
            base = _layer(name, scale, paint)
            lc.translate(CX, 300)
            lc.rotate(tilt)
            lc.translate(-CX, -300)
            lc.scale(1 / scale, 1 / scale)
            lc.set_source_surface(base, 0, 0)
            lc.get_source().set_filter(cairo.FILTER_BILINEAR)
            lc.paint()
        else:
            paint(lc)
        surf.flush()
        _LAYERS[key] = surf
    return surf


def _blit(cr, surf, scale, dx=0.0, dy=0.0):
    cr.save()
    cr.translate(dx, dy)
    cr.scale(1 / scale, 1 / scale)
    cr.set_source_surface(surf, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_BILINEAR)
    cr.paint()
    cr.restore()


def draw(cr, width, height, m):
    """Disegna il volto al centro di width × height (fondo trasparente)."""
    size = min(width, height)
    cr.save()
    cr.translate((width - size) / 2, (height - size) / 2)
    cr.scale(size / 400, size / 400)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    a = m.appear
    br = 0.0 if m.reduce_motion else math.sin(m.t * 1.5) * 1.6       # respiro
    hy = CY + br * .4
    reveal = _smooth((a - .3) / .55) if a < 1 else 1.0

    if reveal > 0:
        dev = size / 400 * _device_scale(cr)
        if reveal < 1:
            cr.push_group()        # serve la maschera della linea di luce
        tq = round(m.tilt / TILT_STEP) * TILT_STEP
        tq = 0.0 if abs(tq) < 1e-9 else round(tq, 4)
        sw = m.sway
        _blit(cr, _layer("body", dev, lambda c: _body(c, CY)), dev, 0, br * .25)
        head = _layer("head", dev, lambda c: _head_base(c, CY), tq)
        hair = _layer("hair", dev, lambda c: _hair_front(c, CY), tq)
        cr.save()
        cr.translate(sw, 0)
        cr.save()
        cr.translate(CX, 300)
        cr.rotate(tq)
        cr.translate(-CX, -300)
        _orbit(cr, m, hy, front=False)
        cr.restore()
        _blit(cr, head, dev, 0, hy - CY)
        cr.translate(CX, 300)
        cr.rotate(tq)
        cr.translate(-CX, -300)
        _head_live(cr, m, hy)
        cr.restore()
        cr.save()
        cr.translate(sw, 0)
        _blit(cr, hair, dev, 0, hy - CY)
        cr.translate(CX, 300)
        cr.rotate(tq)
        cr.translate(-CX, -300)
        _rim(cr, m, hy)
        _orbit(cr, m, hy, front=True)
        cr.restore()
        if reveal < 1:
            group = cr.pop_group()
            line = 400 - reveal * 440
            mask = _linear(0, line - 26, 0, line + 6, (0, (0, 0, 0, 0)), (1, (0, 0, 0, 1)))
            cr.set_source(group)
            cr.mask(mask)
            glow = _linear(0, line - 14, 0, line + 14, (0, _c("glow", 0)), (.5, _c("spark", .9)), (1, _c("glow", 0)))
            cr.save()
            cr.rectangle(CX - 170, line - 14, 340, 28)
            cr.clip()
            cr.set_source(glow)
            cr.mask(_radial(CX, line, 10, 170, (0, 0, 0, 1), (0, 0, 0, 0)))
            cr.restore()
    if a < 1:
        _materialize(cr, a)
    cr.restore()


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
