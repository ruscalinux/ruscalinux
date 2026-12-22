# RuscaPinball — rp_table.py — 2.00.0 — GPL-3.0-or-later
# Copyright (C) 2026 Nunzio Curcuruto <info@ruscalinux.org>
#
# Il tavolo «Amethyst»: tutte le coordinate in px, sul piano del tavolo visto
# dall'alto (480 × 720). La vista in prospettiva sta in rp_view.py.
# Disposizione ispirata ai flipper per home computer degli anni '80: quattro
# corsie in alto, tre bumper, la trappola del bonus a sinistra, l'anello delle
# lampade del bonus al centro. Tavolo originale di RuscaLinux; modulo puro,
# senza pygame.

import math

from rp_physics import BALL_R, Circle, Flipper, Segment, World

WIDTH, HEIGHT = 480, 720          # piano del tavolo
LEFT, RIGHT = 20, 430             # pareti del campo (la corsia è a destra)
LANE_X0, LANE_X1 = 430, 465       # corsia di lancio
LANE_FLOOR = 700                  # piano del pistone a riposo
PLUNGER_TRAVEL = 28               # corsa del pistone in px
BALL_START = ((LANE_X0 + LANE_X1) / 2, LANE_FLOOR - BALL_R - 1)
DRAIN_Y = HEIGHT + 15

ARC_C = ((LEFT + LANE_X1) / 2, 200.0)   # arco superiore (mezza ellisse)
ARC_R = ((LANE_X1 - LEFT) / 2, 180.0)

# ── elementi attivi ─────────────────────────────────────────────────────────
BUMPERS = [(160, 212), (300, 212), (230, 288)]
BUMPER_R = 24
LANE_POSTS = [120, 170, 220, 270, 320]   # paletti delle quattro corsie in alto
TOP_LANES = [145, 195, 245, 295]         # centri delle corsie
TOP_LANE_Y = (72, 112)
LANE_LAMP_Y = 135
DROP_TARGETS = [(300, 325), (332, 357), (364, 389)]   # banco a sinistra
DROP_X = 27
RUSCA = "RUSCA"
RUSCA_X = 423
RUSCA_Y = [280 + i * 30 for i in range(5)]
RUSCA_LEN = 22

# Bersaglio centrale: l'ovale fra i due bumper alti. Accende il fulmine:
# per POWER_SECONDS i bumper valgono il doppio.
# Fisicamente è un cerchio: una sbarra piatta farebbe da mensola e la
# pallina ci resterebbe ferma sopra.
CENTER_TARGET = (230, 200)
CENTER_R = 11
POWER_SECONDS = 15.0
POWER_LAMP = (292, 326)          # il fulmine, accanto alla cupola

# Cupola: sotto il bumper centrale, rimbalza la pallina verso l'alto.
DISH = ((196, 340), (264, 340))
DISH_KICK = 380

# Pulsante del bonus: un bottone a filo del tavolo sopra l'anello; la
# pallina che ci passa sopra fa avanzare il bonus (di due col fulmine).
ROLLOVER = (225, 420)
ROLLOVER_R = 13

# Luci sull'arco: quante sono accese dice il valore dei bumper (100-500).
ARC_LAMP_ANGLES = (188, 197, 206, 215, 224)
ARC_LAMP_INSET = 24

# Trappola del bonus: una buca in alto a sinistra. La pallina che ci passa
# sopra abbastanza piano resta presa, poi viene ributtata verso i bumper.
TRAP = (44, 250)
TRAP_R = 11                      # raggio di cattura
TRAP_MAX_SPEED = 650.0           # oltre questa velocità la pallina salta la buca
TRAP_HOLD = 1.2                  # secondi di attesa prima del calcio
TRAP_KICK = (430.0, -160.0)      # velocità del calcio, verso i bumper
TRAP_ARROW = (80, 284)           # freccia che indica la trappola

# Tunnel obliquo in alto a sinistra: due guide e, in mezzo, una paletta che
# gira quando la pallina passa.
TUNNEL = (((73, 155), (49, 225)), ((121, 155), (97, 225)))
SPIN_Y = 210
SPINNER_POINTS = 750

# Buche Warp: la pallina entra a destra, passa sotto il tavolo ed esce a
# sinistra, verso i bumper. L'entrata sta sopra le lettere R-U-S-C-A, fuori
# dai tiri dei flipper verso i loro bersagli.
WARP_IN, WARP_OUT = (365, 240), (122, 300)
WARP_CATCH = 14                  # raggio di cattura
WARP_TIME = 0.72                 # secondi sotto il tavolo
WARP_KICK = (505.0, -460.0)      # velocità all'uscita
WARP_POINTS = 1500

# Anello del bonus: nove lampade (1-9) attorno alle decine (10, 20, 30) e
# alla lampada SPECIAL, come nei tavoli elettromeccanici.
RING_C = (225, 495)
RING_R = (84, 52)
LAMP_R = 12
BONUS_LAMPS = [(RING_C[0] + RING_R[0] * math.cos(math.radians(a)),
                RING_C[1] + RING_R[1] * math.sin(math.radians(a)))
               for a in range(-70, 290, 40)]            # 1 in alto a destra, poi in senso orario
TENS_LAMPS = [(187, 480), (225, 480), (263, 480)]       # 10, 20, 30
SPECIAL_LAMP = (225, 512, 70, 16)                       # centro, larghezza, altezza
BONUS_MAX = 39
SAVE_LAMP = (225, 600)
TITLE_Y = 366

SLING_L = [(60, 455), (60, 535), (122, 578)]
SLING_R = [(2 * 225 - x, y) for x, y in SLING_L]

FLIP_L = (150, 640)
FLIP_R = (300, 640)
FLIP_LEN = 66
FLIP_REST = math.radians(30)
FLIP_UP = math.radians(-30)


def arc_points(n=48):
    cx, cy = ARC_C
    rx, ry = ARC_R
    return [(cx + rx * math.cos(math.pi + math.pi * i / n),
             cy + ry * math.sin(math.pi + math.pi * i / n)) for i in range(n + 1)]


def guide_end(x0, pivot, r0=11.0, thick=2.0):
    """Fine della guida: il punto del perno tangente alla guida, dal lato del campo."""
    dx, dy = pivot[0] - x0, pivot[1] - 540
    ln = math.hypot(dx, dy)
    nx, ny = dy / ln, -dx / ln            # normale verso l'alto
    if ny > 0:
        nx, ny = -nx, -ny
    return (pivot[0] + nx * (r0 - thick), pivot[1] + ny * (r0 - thick))


def arc_lamps():
    """Posizioni delle cinque luci del valore dei bumper, dentro l'arco."""
    cx, cy = ARC_C
    rx, ry = ARC_R[0] - ARC_LAMP_INSET, ARC_R[1] - ARC_LAMP_INSET
    return [(cx + rx * math.cos(math.radians(a)), cy + ry * math.sin(math.radians(a)))
            for a in ARC_LAMP_ANGLES]


def inlane_lamps():
    """Lampade delle corsie interne: fra la parete e lo slingshot, dove la
    pallina scende verso il flipper."""
    return [(LEFT + 20, 500), (RIGHT - 20, 500)]


INLANE_R = 13


def bonus_lamps_on(bonus):
    """Lampade accese per un bonus da 0 a BONUS_MAX: (unità 1-9, decine 1-3)."""
    bonus = max(0, min(BONUS_MAX, bonus))
    return bonus % 10, bonus // 10


def tunnel_edges(y):
    """Le due x delle guide del tunnel alla quota y."""
    return tuple(a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) for a, b in TUNNEL)


def wall_list():
    """Pareti fisse (a, b) da disegnare in rilievo: arco, pareti, guide."""
    pts = arc_points()
    walls = list(zip(pts, pts[1:]))
    walls += [((LEFT, ARC_C[1]), (LEFT, 540)),
              ((LANE_X1, ARC_C[1]), (LANE_X1, HEIGHT)),
              ((LANE_X0, 232), (LANE_X0, HEIGHT)),
              ((LEFT, 540), guide_end(LEFT, FLIP_L)),
              ((RIGHT, 540), guide_end(RIGHT, FLIP_R))]
    return walls


class Table:
    """Il tavolo con il suo mondo fisico e i riferimenti agli elementi attivi."""

    def __init__(self):
        w = self.world = World()
        S = w.segments

        def wall(a, b, **kw):
            seg = Segment(a, b, **kw)
            S.append(seg)
            return seg

        # arco superiore e pareti esterne
        pts = arc_points()
        for a, b in zip(pts, pts[1:]):
            wall(a, b, e=0.4, friction=0.005)
        wall((LEFT, ARC_C[1]), (LEFT, 540))
        wall((LANE_X1, ARC_C[1]), (LANE_X1, HEIGHT + 40))
        # corsia di lancio: parete interna, cancelletto a senso unico, pistone
        wall((LANE_X0, 232), (LANE_X0, LANE_FLOOR + PLUNGER_TRAVEL + 4))
        wall((LANE_X0, 232), (LANE_X1, 200), one_way=(-32, -35), e=0.3)
        self.plunger = wall((LANE_X0, LANE_FLOOR), (LANE_X1, LANE_FLOOR), e=0.1)
        # guide verso i flipper
        # finiscono sulla sommità del perno, così la pallina scivola sul
        # flipper senza fermarsi nell'angolo
        wall((LEFT, 540), guide_end(LEFT, FLIP_L), e=0.3)
        wall((RIGHT, 540), guide_end(RIGHT, FLIP_R), e=0.3)
        # paletti delle corsie in alto
        for x in LANE_POSTS:
            wall((x, TOP_LANE_Y[0]), (x, TOP_LANE_Y[1]), thick=4, e=0.5)
        # guide del tunnel
        for a, b in TUNNEL:
            wall(a, b, thick=3, e=0.42)
        # slingshot: due lati fermi e il lato che scatta
        self.slings = []
        for (a, b, c), tag in ((SLING_L, ("sling", 0)), (SLING_R, ("sling", 1))):
            wall(a, b, thick=3, e=0.4)
            wall(b, c, thick=3, e=0.4)
            self.slings.append(wall(a, c, thick=3, e=0.5, kick=520, tag=tag))
        # banco di bersagli abbattibili
        self.drops = [wall((DROP_X, y0), (DROP_X, y1), thick=3, e=0.35,
                           tag=("drop", i)) for i, (y0, y1) in enumerate(DROP_TARGETS)]
        # bersaglio centrale e cupola
        self.center = Circle(*CENTER_TARGET, CENTER_R, e=0.45, kick=0, tag=("center", 0))
        w.circles.append(self.center)
        self.dish = wall(*DISH, thick=6, e=0.4, kick=DISH_KICK, tag=("dish", 0))
        # bersagli R-U-S-C-A
        self.rusca = [wall((RUSCA_X, y), (RUSCA_X, y + RUSCA_LEN), thick=3, e=0.4,
                           tag=("rusca", i)) for i, y in enumerate(RUSCA_Y)]
        # bumper
        self.bumpers = [Circle(x, y, BUMPER_R, e=0.4, kick=640, tag=("bumper", i))
                        for i, (x, y) in enumerate(BUMPERS)]
        w.circles.extend(self.bumpers)
        # flipper
        self.left = Flipper(*FLIP_L, FLIP_LEN, FLIP_REST, FLIP_UP, tag="flipper")
        self.right = Flipper(*FLIP_R, FLIP_LEN, math.pi - FLIP_REST,
                             math.pi - FLIP_UP, tag="flipper")
        w.flippers.extend([self.left, self.right])

    def set_plunger(self, pull):
        """pull da 0 (a riposo) a 1 (tutto tirato)."""
        y = LANE_FLOOR + PLUNGER_TRAVEL * pull
        self.plunger.move((LANE_X0, y), (LANE_X1, y))

    @staticmethod
    def in_lane(ball):
        return ball.x > LANE_X0 and ball.y > 225

    @staticmethod
    def on_plunger(ball):
        return ball.x > LANE_X0 and ball.y > LANE_FLOOR - 40

    @staticmethod
    def on_rollover(ball):
        return math.hypot(ball.x - ROLLOVER[0], ball.y - ROLLOVER[1]) < ROLLOVER_R

    @staticmethod
    def on_inlane(ball):
        """Indice della corsia interna sotto la pallina (0 sinistra, 1 destra) o None."""
        for i, (x, y) in enumerate(inlane_lamps()):
            if math.hypot(ball.x - x, ball.y - y) < INLANE_R:
                return i
        return None

    @staticmethod
    def in_trap(ball):
        """La pallina cade nella trappola del bonus?"""
        return (math.hypot(ball.x - TRAP[0], ball.y - TRAP[1]) < TRAP_R
                and ball.speed < TRAP_MAX_SPEED)

    @staticmethod
    def kick_from_trap(ball, jitter=0.0):
        """Rimette la pallina al centro della buca e la ributta in campo."""
        ball.x, ball.y = float(TRAP[0]), float(TRAP[1])
        ball.vx = TRAP_KICK[0] + jitter
        ball.vy = TRAP_KICK[1] - abs(jitter) * 0.3


class PaperFlight:
    """Missione «Paper Flight»: un aeroplanino di carta che vola sul tavolo e
    si colpisce passandoci attraverso. Il tempo avanza solo in gioco."""

    DURATION = 30.0                  # secondi
    PRIZES = (2000, 5000, 10000)     # il colpo dopo l'ultimo premio dà il multiball
    HITS = len(PRIZES) + 1
    RADIUS = 20.0
    ROLL = 0.65                      # secondi di capriola: intanto non si colpisce

    def __init__(self):
        self.age = self.roll = 0.0
        self.hits = 0
        self.touching = False
        self.x, self.y = self.position(0.0)

    @staticmethod
    def position(t):
        """Un otto inclinato fra le due sponde, lontano dai flipper."""
        a = t * 1.24
        return (225 - 142 * math.cos(a),
                367 - 74 * math.sin(2 * a) - 30 * math.sin(a))

    def step(self, dt, ball):
        """Avanza di dt; vero se la pallina ha colpito l'aeroplanino."""
        self.age += dt
        self.roll = max(0.0, self.roll - dt)
        self.x, self.y = self.position(self.age)
        inside = math.hypot(ball.x - self.x, ball.y - self.y) <= self.RADIUS + ball.r
        hit = inside and not self.touching and not self.roll
        self.touching = inside
        if hit:
            self.hits += 1
            self.roll = self.ROLL
        return hit


class Passage:
    """La paletta del tunnel e il passaggio sotterraneo fra le due buche."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.angle = self.speed = 0.0    # paletta: radianti, rad/s
        self.lock = 0.0                  # secondi prima che la paletta riconti
        self.remaining = 0.0             # secondi che mancano all'uscita
        self.hidden = None               # la pallina sotto il tavolo

    def advance(self, dt, balls):
        """Avanza di dt; vero quando la pallina esce dalla buca di sinistra."""
        self.lock = max(0.0, self.lock - dt)
        # gravità e attrito riportano la paletta in verticale
        self.speed -= (19 * math.sin(self.angle) + 2.7 * self.speed) * dt
        self.angle = math.remainder(self.angle + dt * self.speed, math.tau)
        if self.hidden is None:
            return False
        self.remaining = max(0.0, self.remaining - dt)
        if self.remaining:
            return False
        for other in balls:              # l'uscita dev'essere libera
            if other is not None and other is not self.hidden \
                    and math.dist((other.x, other.y), WARP_OUT) < 2 * BALL_R + 3:
                return False
        ball, self.hidden = self.hidden, None
        ball.x, ball.y = map(float, WARP_OUT)
        ball.vx, ball.vy = WARP_KICK
        return True

    def detect(self, ball, prev_y):
        """"warp" se la pallina cade nella buca, "spinner" se attraversa la
        paletta (prev_y è la quota prima del passo), altrimenti None."""
        if self.hidden is None and math.dist((ball.x, ball.y), WARP_IN) <= WARP_CATCH:
            self.hidden = ball
            self.remaining = WARP_TIME
            ball.x, ball.y = map(float, WARP_IN)
            ball.vx = ball.vy = 0.0
            return "warp"
        if not self.lock and (prev_y < SPIN_Y <= ball.y or ball.y <= SPIN_Y < prev_y):
            left, right = tunnel_edges(SPIN_Y)
            if left < ball.x < right:
                self.speed = math.copysign(min(42.0, 15 + abs(ball.vy) * 0.024), ball.vy)
                self.lock = 0.14
                ball.vy *= 0.9
                return "spinner"
        return None
