# RuscaPinball — test — GPL-3.0-or-later
# python3 -m unittest tests/test_ruscapinball.py   (dalla radice del repository)
# Le prove della vista e della partita usano pygame con SDL_VIDEODRIVER=dummy;
# senza pygame si saltano.

import json
import math
import os
import random
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "apps", "ruscapinball")
sys.path.insert(0, ROOT)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

try:
    import pygame
except ImportError:
    pygame = None

import rp_table as T  # noqa: E402
from rp_physics import Ball  # noqa: E402

DT = 1 / 120


class Auto:
    """Giocatore automatico imperfetto: a volte sbaglia, così la pallina cade."""

    def __init__(self, miss=0.25):
        self.t, self.miss = {}, miss

    def __call__(self, table, ball):
        for f in (table.left, table.right):
            hold, cool = self.t.get(id(f), (0, 0))
            hold -= DT
            cool -= DT
            dx, dy = ball.x - f.px, ball.y - f.py
            along = dx if f is table.left else -dx
            near = math.hypot(dx, dy) < T.FLIP_LEN + 12 and -35 < dy < 30 and along > 10
            if near and cool <= 0 and hold <= 0 and ball.vy > -30:
                cool = 0.45
                if random.random() > self.miss:
                    hold = 0.18
            f.pressed = hold > 0
            self.t[id(f)] = (hold, cool)


def launch(table, ball, power):
    for _ in range(60):
        table.world.step(ball, DT, 5)
    ball.vy = -(500 + 1700 * power)


class PhysicsTest(unittest.TestCase):
    def test_ball_never_escapes_or_sticks(self):
        drains = 0
        for seed in range(24):
            random.seed(seed)
            table, ball, auto = T.Table(), Ball(*T.BALL_START), Auto()
            launch(table, ball, random.uniform(0.55, 1.0))
            still = 0.0
            for _ in range(int(90 / DT)):
                auto(table, ball)
                table.world.step(ball, DT, 5)
                self.assertFalse(math.isnan(ball.x) or math.isnan(ball.y))
                self.assertTrue(T.LEFT - 2 < ball.x < T.LANE_X1 + 2, (seed, ball.x, ball.y))
                self.assertGreater(ball.y, 0, seed)
                if ball.y > T.DRAIN_Y:
                    drains += 1
                    break
                if ball.speed < 6 and not T.Table.in_lane(ball) \
                        and not (table.left.pressed or table.right.pressed):
                    still += DT
                    self.assertLess(still, 2.5, f"pallina ferma: seed {seed} a {ball.x:.0f},{ball.y:.0f}")
                else:
                    still = 0.0
        self.assertGreater(drains, 6)   # con errori del giocatore la pallina deve cadere

    def test_launch_reaches_playfield(self):
        for power in (0.5, 0.75, 1.0):
            table, ball = T.Table(), Ball(*T.BALL_START)
            launch(table, ball, power)
            for _ in range(int(3 / DT)):
                table.world.step(ball, DT, 5)
                if ball.x < T.LANE_X0 - 20:
                    break
            self.assertLess(ball.x, T.LANE_X0, f"il lancio a {power} non esce dalla corsia")

    def test_gate_blocks_return_to_lane(self):
        table = T.Table()
        ball = Ball(445, 170, 0, 300)    # scende lungo la parete destra
        for _ in range(int(1.5 / DT)):
            table.world.step(ball, DT, 5)
        self.assertFalse(T.Table.in_lane(ball) and ball.y > 300)

    def test_no_flippers_drains(self):
        table, ball = T.Table(), Ball(225, 520, 0, 0)
        for _ in range(int(5 / DT)):
            table.world.step(ball, DT, 5)
            if ball.y > T.DRAIN_Y:
                break
        self.assertGreater(ball.y, T.DRAIN_Y)

    def test_two_balls_collide(self):
        table = T.Table()
        a, b = Ball(200, 440, 200), Ball(217, 440, -200)
        table.world.step_balls([a, b], DT, 5)
        self.assertLess(a.vx, 0)
        self.assertGreater(b.vx, 0)
        self.assertGreaterEqual(math.dist((a.x, a.y), (b.x, b.y)), a.r + b.r - 0.5)

    def test_flippers_move_once_with_two_balls(self):
        one, two = T.Table(), T.Table()
        one.left.pressed = two.left.pressed = True
        one.world.step(Ball(200, 440), DT, 5)
        two.world.step_balls([Ball(200, 440), Ball(300, 440)], DT, 5)
        self.assertEqual(one.left.angle, two.left.angle)

    def test_flipper_shoots_ball_up(self):
        table = T.Table()
        ball = Ball(195, 640, 0, 0)       # pallina ferma sul flipper sinistro
        for _ in range(30):
            table.world.step(ball, DT, 5)
        table.left.pressed = True
        best = 0.0
        for _ in range(20):
            table.world.step(ball, DT, 5)
            best = min(best, ball.vy)
        self.assertLess(best, -700)


class AmethystTableTest(unittest.TestCase):
    def test_trap_catches_slow_ball_and_kicks_it_into_play(self):
        ball = Ball(T.TRAP[0] + 3, T.TRAP[1] + 2, 0, 400)
        self.assertTrue(T.Table.in_trap(ball))
        fast = Ball(*T.TRAP, 0, T.TRAP_MAX_SPEED + 100)
        self.assertFalse(T.Table.in_trap(fast))
        table = T.Table()
        T.Table.kick_from_trap(ball)
        for _ in range(int(1.0 / DT)):
            table.world.step(ball, DT, 5)
        self.assertGreater(ball.x, T.TRAP[0] + 40, "il calcio deve portare la pallina in campo")
        self.assertFalse(T.Table.in_trap(ball))

    def test_trap_is_reachable_but_not_too_easy(self):
        """In gioco la pallina finisce nella trappola ogni tanto, non di continuo."""
        caught, seconds = 0, 0.0
        for seed in range(6):
            random.seed(100 + seed)
            table, ball, auto = T.Table(), Ball(*T.BALL_START), Auto(miss=0.0)
            launch(table, ball, random.uniform(0.6, 1.0))
            cool = 0.0
            for _ in range(int(60 / DT)):
                auto(table, ball)
                table.world.step(ball, DT, 5)
                seconds += DT
                cool = max(0.0, cool - DT)
                if not cool and T.Table.in_trap(ball):
                    caught += 1
                    T.Table.kick_from_trap(ball, random.uniform(-60, 60))
                    cool = 0.6
                if ball.y > T.DRAIN_Y:
                    break
        self.assertGreater(caught, 0)
        self.assertLess(caught / seconds, 1 / 8, "trappola troppo facile")

    def test_dish_bounces_the_ball_up(self):
        table = T.Table()
        (x0, y), (x1, _) = T.DISH
        ball = Ball((x0 + x1) / 2, y - 30, 0, 300)
        hit = False
        for _ in range(int(0.5 / DT)):
            for tag, _speed in table.world.step(ball, DT, 5):
                hit = hit or tag == ("dish", 0)
            if hit:
                break
        self.assertTrue(hit)
        self.assertLess(ball.vy, -200, "la cupola deve rimbalzare la pallina verso l'alto")

    def test_new_elements_are_on_the_field(self):
        """Lampade nuove dentro il campo e lontane da bumper e trappola."""
        pts = T.arc_lamps() + T.inlane_lamps() + [T.ROLLOVER, T.POWER_LAMP, T.CENTER_TARGET]
        for x, y in pts:
            self.assertTrue(T.LEFT < x < T.RIGHT and 0 < y < T.HEIGHT, (x, y))
        for x, y in T.arc_lamps():
            for px in T.LANE_POSTS:
                self.assertFalse(abs(x - px) < 10 and T.TOP_LANE_Y[0] - 8 < y, (x, y))

    def test_warp_hole_leaves_the_letters_free(self):
        """I tiri dai due flipper verso ogni lettera non passano sulla buca."""
        hx, hy = T.WARP_IN
        x1 = T.RUSCA_X - 12
        for pivot, side in ((T.FLIP_L, 1), (T.FLIP_R, -1)):
            for along in range(20, T.FLIP_LEN + 1, 5):
                x0, y0 = pivot[0] + side * along, pivot[1] - 20
                for y in T.RUSCA_Y:
                    for y1 in (y, y + T.RUSCA_LEN):
                        dx, dy = x1 - x0, y1 - y0
                        t = ((hx - x0) * dx + (hy - y0) * dy) / (dx * dx + dy * dy)
                        t = max(0.0, min(1.0, t))
                        d = math.hypot(x0 + dx * t - hx, y0 + dy * t - hy)
                        self.assertGreater(d, T.WARP_CATCH, (pivot, along, y1))

    def test_bonus_lamps(self):
        self.assertEqual(T.bonus_lamps_on(0), (0, 0))
        self.assertEqual(T.bonus_lamps_on(7), (7, 0))
        self.assertEqual(T.bonus_lamps_on(20), (0, 2))
        self.assertEqual(T.bonus_lamps_on(39), (9, 3))
        self.assertEqual(T.bonus_lamps_on(99), (9, 3))
        self.assertEqual(len(T.BONUS_LAMPS), 9)
        # la lampada 1 è in alto a destra, la 5 in basso al centro
        self.assertGreater(T.BONUS_LAMPS[0][0], T.RING_C[0])
        self.assertLess(T.BONUS_LAMPS[0][1], T.RING_C[1])
        self.assertAlmostEqual(T.BONUS_LAMPS[4][0], T.RING_C[0], delta=1)


@unittest.skipIf(pygame is None, "serve pygame")
class ViewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((800, 600))
        import rp_view as V
        cls.V = V

    def test_projection_round_trip(self):
        V = self.V
        for y in (-20, 0, 200, 500, 720):
            sx, sy = V.project(240, y)
            self.assertAlmostEqual(sx, V.CX)
            self.assertAlmostEqual(V.unproject_row(sy), y, places=6)
        # il fondo del tavolo è più stretto del bordo vicino al giocatore
        far = V.project(500, -20)[0] - V.project(-20, -20)[0]
        near = V.project(500, 720)[0] - V.project(-20, 720)[0]
        self.assertAlmostEqual(near / far, V.depth(-20), places=6)
        # il tavolo sta dentro lo schermo, con lo spazio per i punteggi
        self.assertGreater(V.project(-20, -20)[1], 30)
        self.assertLess(V.SB + V.FACE, V.SCREEN_H - 50)

    def test_lit_elements_do_not_spill(self):
        """Il rettangolo di un elemento acceso non deve accendere i vicini."""
        V = self.V
        fonts = {k: V.font(n) for k, n in (("table_title", 34), ("table_small", 13),
                                           ("lamp", 13), ("lamp_small", 11), ("letter", 15),
                                           ("brand", 15))}
        layers = V.StaticLayers(fonts)
        base, lit = pygame.PixelArray(layers.base), pygame.PixelArray(layers.lit)
        keys = list(layers.rects)
        for i, a in enumerate(keys):
            ra = layers.rects[a]
            self.assertTrue(pygame.Rect(0, 0, 800, 600).contains(ra), a)
            changed = any(base[x, y] != lit[x, y] for x in range(ra.left, ra.right)
                          for y in range(ra.top, ra.bottom))
            self.assertTrue(changed, f"{a}: acceso e spento sono uguali")
            for b in keys[i + 1:]:
                clip = ra.clip(layers.rects[b])
                for x in range(clip.left, clip.right):
                    for y in range(clip.top, clip.bottom):
                        self.assertEqual(base[x, y], lit[x, y], f"{a} e {b} si toccano")
        del base, lit

    def test_front_guides_cover_only_the_guides(self):
        V = self.V
        s = pygame.Surface((800, 600))
        V.draw_front_guides(s)
        lit = [(x, y) for x in range(0, 800, 2) for y in range(0, 600, 2)
               if s.get_at((x, y))[:3] != (0, 0, 0)]
        self.assertTrue(lit)
        top = V.project(T.LEFT, 540, V.RAIL_Z)[1] - 6
        self.assertTrue(all(y >= top for _x, y in lit))

    def test_text_colors_contrast(self):
        """Testi dell'HUD sul bordo dello schermo: almeno 4,5:1 (specifiche, 3.11)."""
        V = self.V
        for col in (V.CREMA, V.ROSA_250, V.ROSA_300, V.ROSA_200, V.AMETISTA_300):
            self.assertGreaterEqual(V.contrast(col, V.BORDER), 4.5, col)
            self.assertGreaterEqual(V.contrast(col, V.PRUGNA_750), 4.5, col)
        # testo scuro sulle lampade accese
        self.assertGreaterEqual(V.contrast(V.PRUGNA_900, V.ROSA_250), 4.5)
        # scritte del tavolo (lettere R-U-S-C-A, sottotitolo) sul campo
        for col in (V.CREMA, V.AMETISTA_300):
            self.assertGreaterEqual(V.contrast(col, V.FIELD), 4.5, col)


@unittest.skipIf(pygame is None, "serve pygame")
class GameTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["XDG_DATA_HOME"] = os.environ["XDG_CONFIG_HOME"] = self.tmp.name
        import importlib
        import ruscapinball as R
        self.R = importlib.reload(R)
        pygame.init()
        screen = pygame.display.set_mode((R.SCREEN_W, R.SCREEN_H))
        self.g = R.Game(screen, R.I18n(), R.Sounds(False), R.Scores(), R.Settings())
        self.g.start_game()

    def tearDown(self):
        self.tmp.cleanup()

    def test_special_at_the_trap_gives_extra_ball(self):
        g = self.g
        g.advance_bonus(50)
        self.assertEqual(g.bonus, T.BONUS_MAX)
        self.assertTrue(g.special)
        g.ball.x, g.ball.y, g.ball.vx, g.ball.vy = T.TRAP[0], T.TRAP[1], 0, 200
        g.tick(1 / 120)
        self.assertGreater(g.trapped, 0)
        self.assertFalse(g.special)
        self.assertEqual(g.balls_total, self.R.BALLS_PER_GAME + 1)
        self.assertTrue(g.extra_pending())
        self.assertGreaterEqual(g.score, self.R.SPECIAL_POINTS)
        for _ in range(int((T.TRAP_HOLD + 0.1) * 120)):
            g.tick(1 / 120)
        self.assertEqual(g.trapped, 0)
        self.assertGreater(g.ball.vx, 0, "dopo l'attesa la trappola ributta la pallina")

    def test_bonus_counts_down_lamp_by_lamp(self):
        g = self.g
        g.launched = True
        g.advance_bonus(12)
        g.mult = 2
        start = g.score
        g.ball.y = T.DRAIN_Y + 1
        g.tick(1 / 120)
        self.assertIsNotNone(g.counting)
        seen = set()
        for _ in range(120 * 6):
            g.tick(1 / 120)
            seen.add(g.bonus)
            if g.counting is None:
                break
        self.assertEqual(g.score - start, 12 * self.R.BONUS_UNIT * 2)
        self.assertTrue({11, 6, 1, 0} <= seen)
        self.assertEqual(g.ball_num, 2)

    def test_center_target_lights_double_bumpers(self):
        g = self.g
        g.on_hit(("bumper", 0))
        single = g.score
        g.on_hit(("center", 0))
        self.assertTrue(g.powered())
        before = g.score
        g.on_hit(("bumper", 0))
        self.assertEqual(g.score - before, 2 * single)
        g.clock_t += T.POWER_SECONDS + 0.1
        self.assertFalse(g.powered())

    def test_rollover_and_inlanes(self):
        g = self.g
        g.ball.x, g.ball.y = T.ROLLOVER
        g.ball.vx = g.ball.vy = 0
        g.tick(1 / 120)
        self.assertEqual(g.bonus, 1)
        g.power_until = g.clock_t + 5
        g.on_rollover()
        self.assertEqual(g.bonus, 3, "col fulmine il pulsante vale due passi")
        g.on_inlane(0)
        self.assertEqual(g.mult, 1)
        g.on_inlane(1)
        self.assertEqual(g.mult, 2)
        self.assertEqual(g.inlanes, [False, False])

    def test_tilt_loses_the_bonus(self):
        g = self.g
        g.advance_bonus(10)
        g.ball.x, g.ball.y = 200, 400
        for _ in range(3):
            g.nudge()
        self.assertTrue(g.tilt)
        self.assertEqual(g.bonus, 0)

    # ── tunnel, buche Warp, Paper Flight e multiball ──
    def play_ball(self, *ball):
        g = self.g
        g.launched = True
        g.ball = Ball(*ball)
        return g

    def bank(self):
        for i in range(3):
            self.g.on_hit(("drop", i))

    def test_spinner_counts_both_ways(self):
        for direction in (1, -1):
            g = self.play_ball(85, T.SPIN_Y - direction * 3, 0, direction * 700)
            g.passage.reset()
            before = g.score
            g.tick(1 / 120)
            self.assertEqual(g.score - before, T.SPINNER_POINTS)
            self.assertGreater(direction * g.passage.speed, 0)
            for _ in range(10):
                g.tick(1 / 120)
            self.assertEqual(g.score - before, T.SPINNER_POINTS, "un passaggio, un premio")

    def test_warp_carries_the_ball(self):
        g = self.play_ball(*T.WARP_IN)
        g.tick(1 / 120)
        self.assertIs(g.passage.hidden, g.ball)
        self.assertEqual(g.score, T.WARP_POINTS)
        g.paused = True
        g.update(0.04)
        self.assertEqual(g.passage.remaining, T.WARP_TIME)
        g.paused = False
        for _ in range(int(T.WARP_TIME * 120) + 1):
            g.draw()
            g.tick(1 / 120)
        self.assertIsNone(g.passage.hidden)
        self.assertLess(math.dist((g.ball.x, g.ball.y), T.WARP_OUT), 15)
        self.assertLess(g.ball.vy, 0)

    def test_warp_waits_for_a_free_exit(self):
        g = self.play_ball(*T.WARP_OUT)
        g.second = Ball(*T.WARP_IN)
        g.tick(1 / 120)
        self.assertIs(g.passage.hidden, g.second)
        g.ball = Ball(*T.WARP_OUT)
        g.passage.remaining = 0.001
        g.tick(1 / 120)
        self.assertIs(g.passage.hidden, g.second)
        under = g.second
        g.ball.y = T.DRAIN_Y + 1        # cade quella in campo: resta quella sotto
        g.tick(1 / 120)
        self.assertIs(g.ball, under)
        self.assertIsNone(g.second)
        self.assertIsNone(g.counting)

    def test_tilt_closes_warp_and_flight(self):
        g = self.play_ball(200, 400)
        self.bank()
        self.assertIsNotNone(g.flight)
        for _ in range(3):
            g.nudge()
        self.assertIsNone(g.flight)
        score = g.score
        g.ball = Ball(*T.WARP_IN)
        g.tick(1 / 120)
        self.assertIsNone(g.passage.hidden)
        self.assertEqual(g.score, score)

    def test_paper_flight_ends_in_multiball(self):
        g = self.play_ball(200, 400)
        self.bank()
        f, dt = g.flight, 1 / 120
        g.paused = True
        g.update(0.04)
        self.assertEqual(f.age, 0)
        g.paused = False
        for hit in range(1, f.HITS + 1):
            before = g.score
            g.ball.x, g.ball.y = f.position(f.age + dt)
            g.update_flight(dt)
            self.assertEqual(f.hits, hit)
            g.draw()
            if hit == f.HITS:
                break
            self.assertEqual(g.score - before, f.PRIZES[hit - 1])
            for _ in range(90):         # restare sopra non conta due volte
                g.ball.x, g.ball.y = f.position(f.age + dt)
                g.update_flight(dt)
            self.assertEqual(f.hits, hit)
            g.ball.x, g.ball.y = 40, 640
            g.update_flight(dt)
        self.assertIsNone(g.flight)
        g.ball = Ball(200, 400)
        for _ in range(150):
            g.tick(dt)
            if g.second and g.second.x < T.LANE_X0 - 4:
                break
        self.assertLess(g.second.x, T.LANE_X0, "la seconda pallina deve entrare in campo")
        g.draw()

    def test_paper_flight_expires(self):
        g = self.play_ball(200, 400)
        self.bank()
        g.flight.age = g.flight.DURATION
        g.tick(1 / 120)
        self.assertIsNone(g.flight)

    def test_multiball_drain(self):
        g = self.play_ball(200, T.DRAIN_Y + 5)
        live = g.second = Ball(200, 400)
        g.advance_bonus(5)
        g.tick(1 / 120)
        self.assertIs(g.ball, live)
        self.assertIsNone(g.second)
        self.assertIsNone(g.counting)
        self.assertEqual(g.bonus, 5)
        g.second = Ball(260, T.DRAIN_Y + 5)
        g.ball.y = T.DRAIN_Y + 5
        g.tick(1 / 120)
        self.assertIsNotNone(g.counting, "cadute tutte e due, si conta il bonus")

    def test_multiball_trap_holds_one_ball(self):
        g = self.play_ball(200, 400)
        other, g.second = g.ball, Ball(*T.TRAP)
        g.tick(1 / 120)
        self.assertTrue(g.trapped)
        self.assertIs(g.second, other)
        y = other.y
        g.tick(1 / 120)
        self.assertGreater(other.y, y, "l'altra pallina continua a giocare")

    def test_plunger_launches_the_second_ball_too(self):
        g = self.play_ball(200, 400)
        g.second = Ball(*T.BALL_START)
        g.pull = 1.0
        g.release_plunger()
        self.assertLess(g.second.vy, -1000)
        self.assertEqual(g.ball.vy, 0)

    def test_two_balls_never_escape_or_jam(self):
        for seed in range(8):
            random.seed(seed)
            g = self.play_ball(200, 400)
            g.table = T.Table()
            g.second = Ball(260, 420)
            g.counting, g.tilt, g.trapped = None, False, 0.0
            g.passage.reset()
            g.stuck = g.second_stuck = 0.0
            for _ in range(120 * 20):
                g.tick(1 / 120)
                if g.second is None:
                    break
                for b in (g.ball, g.second):
                    self.assertTrue(T.LEFT - 2 < b.x < T.LANE_X1 + 2 and b.y > 0, (seed, b.x, b.y))
            self.assertIsNone(g.second, f"seed {seed}: senza flipper una pallina deve cadere")

    def test_draw_every_state(self):
        g = self.g
        for state in ("attract", "play", "entry", "gameover"):
            g.state = state
            g.gameover_until = g.clock_t + 5
            g.draw()
        g.paused = True
        g.draw()


class DataTest(unittest.TestCase):
    def test_no_network_modules(self):
        """Il gioco non usa la rete (specifiche, sezione 11)."""
        import ast
        banned = {"socket", "http", "urllib", "requests", "ssl", "ftplib", "smtplib"}
        for name in os.listdir(ROOT):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            for node in ast.walk(tree):
                mods = []
                if isinstance(node, ast.Import):
                    mods = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    mods = [node.module]
                for m in mods:
                    self.assertNotIn(m.split(".")[0], banned, f"{name} importa {m}")

    def test_translations_complete(self):
        def load(code):
            with open(os.path.join(ROOT, "lang", code + ".json"), encoding="utf-8") as fh:
                return json.load(fh)
        it, en = load("it"), load("en")
        self.assertEqual(set(it), set(en))
        self.assertEqual(en["ai_note"], "Design, specifications and testing by the author; "
                         "code written with the assistance of AI tools.")
        self.assertEqual(it["ai_note"], "Progettazione, specifiche e verifica dell’autore; "
                         "codice scritto con l’assistenza di strumenti di intelligenza artificiale.")

    @unittest.skipIf(pygame is None, "serve pygame")
    def test_scores_and_language(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["XDG_DATA_HOME"] = tmp
            os.environ["SDL_VIDEODRIVER"] = "dummy"
            import importlib
            import ruscapinball as R
            R = importlib.reload(R)
            s = R.Scores()
            self.assertTrue(s.qualifies(10001))
            self.assertFalse(s.qualifies(10))
            s.add("ZX", 60000)
            self.assertEqual(R.Scores().table[0], ["ZX", 60000])
            os.environ["LANGUAGE"] = "it_IT:en"
            self.assertEqual(R.I18n().code, "it")
            os.environ["LANGUAGE"] = "de_DE"
            os.environ["LANG"] = "de_DE.UTF-8"
            self.assertEqual(R.I18n().code, "de")
            os.environ["LANGUAGE"] = "sk_SK"           # ripiego: ceco
            self.assertEqual(R.I18n().code, "cs")
            os.environ["LANGUAGE"] = "zh_HK"           # ripiego: cinese tradizionale
            self.assertEqual(R.I18n().code, "zh_TW")
            os.environ["LANGUAGE"] = "eo"              # lingua non tradotta
            os.environ["LANG"] = "eo.UTF-8"
            self.assertEqual(R.I18n().code, "en")
            self.assertEqual(R.I18n()("chiave_inesistente"), "chiave_inesistente")
            os.environ["LANGUAGE"] = "ar_EG"
            ready = R.V.RTL_READY
            try:   # senza arabic-reshaper e bidi l'arabo uscirebbe staccato e al contrario
                R.V.RTL_READY = False
                self.assertEqual(R.I18n().code, "en")
                R.V.RTL_READY = True
                self.assertEqual(R.I18n().code, "ar")
            finally:
                R.V.RTL_READY = ready
                os.environ.pop("LANGUAGE", None)
                os.environ.pop("LANG", None)

    def test_all_languages(self):
        """Le 26 lingue della sezione 9: stesse chiavi e stessi segnaposto dell'inglese."""
        import re
        langs = ("en it zh_CN zh_TW es hi ar pt_BR pt_PT ru ja de fr ko id tr pl nl uk "
                 "cs vi sv ro hu el fi").split()
        files = {f[:-5] for f in os.listdir(os.path.join(ROOT, "lang")) if f.endswith(".json")}
        self.assertEqual(files, set(langs))
        ph = re.compile(r"\{[a-z_0-9]*\}")
        en = _lang("en")
        for code in langs:
            data = _lang(code)
            self.assertEqual(set(data), set(en), code)
            for key, value in en.items():
                self.assertEqual(sorted(ph.findall(data[key])), sorted(ph.findall(value)),
                                 f"{code}: {key}")
                self.assertTrue(data[key].strip(), f"{code}: {key} vuota")


def _lang(code):
    with open(os.path.join(ROOT, "lang", code + ".json"), encoding="utf-8") as fh:
        return json.load(fh)


LANGS = sorted(f[:-5] for f in os.listdir(os.path.join(ROOT, "lang")) if f.endswith(".json"))


@unittest.skipIf(pygame is None, "serve pygame")
class LanguageDrawTest(unittest.TestCase):
    """Ogni schermata in ogni lingua: si disegna e i pannelli stanno nello schermo."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = {k: os.environ.get(k) for k in ("LANGUAGE", "LANG", "XDG_DATA_HOME",
                                                    "XDG_CONFIG_HOME")}
        os.environ["XDG_DATA_HOME"] = os.environ["XDG_CONFIG_HOME"] = self.tmp.name

    def tearDown(self):
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmp.cleanup()

    def test_every_screen_in_every_language(self):
        import importlib
        import ruscapinball as R
        R = importlib.reload(R)
        pygame.init()
        screen = pygame.display.set_mode((R.SCREEN_W, R.SCREEN_H))
        for code in LANGS:
            if code == "ar" and not R.V.RTL_READY:
                continue
            with self.subTest(lang=code):
                os.environ["LANGUAGE"] = code
                i18n = R.I18n()
                self.assertEqual(i18n.code, code)
                g = R.Game(screen, i18n, R.Sounds(False), R.Scores(), R.Settings())
                panels = []
                draw_panel = g.draw_panel
                g.draw_panel = lambda *a, **k: panels.append(draw_panel(*a, **k)) or panels[-1]
                g.clock_t = 0.1
                g.draw()
                g.info = True
                g.draw()
                g.info = False
                g.start_game()
                for state in ("play", "entry", "gameover"):
                    g.state = state
                    g.gameover_until = g.clock_t + 5
                    g.draw()
                g.paused = True
                g.draw()
                self.assertTrue(panels)
                for rect in panels:
                    self.assertGreaterEqual(rect.top, 0)
                    self.assertLessEqual(rect.bottom, R.SCREEN_H)

    def test_wrap_without_spaces(self):
        import rp_view as V
        pygame.init()
        V.set_language("zh_CN")
        f = V.font(16, bold=False, mono=False)
        import ruscapinball as R
        lines = R.wrap("设计、规格说明和测试由作者完成；代码在人工智能工具的辅助下编写。", f, 120)
        self.assertGreater(len(lines), 1)
        self.assertTrue(all(f.size(line)[0] <= 120 for line in lines))
        V.set_language("en")


@unittest.skipIf(pygame is None, "serve pygame")
class GlyphTest(unittest.TestCase):
    """Ogni carattere di ogni lingua è nel carattere principale o nel secondo
    (con i caratteri della ISO: DejaVu, Noto). Si legge la tabella cmap con
    fontTools; senza fontTools o senza i caratteri si salta."""

    def test_every_character_has_a_glyph(self):
        try:
            from fontTools.ttLib import TTFont
        except ImportError:
            self.skipTest("serve fontTools")
        import rp_view as V
        pygame.font.init()

        def cmap(path):
            if path.endswith(".ttc"):
                return TTFont(path, fontNumber=0).getBestCmap()
            return TTFont(path).getBestCmap()

        mono = pygame.font.match_font("dejavusansmono", bold=True)
        sans = pygame.font.match_font("dejavusans", bold=True)
        if not mono or not sans:
            self.skipTest("servono i caratteri DejaVu")
        for code in LANGS:
            data = _lang(code)
            main = cmap(sans if code in V.NO_MONO else mono)
            extra = {}
            if code in V.SCRIPT_FONTS:
                path = pygame.font.match_font(V.SCRIPT_FONTS[code], bold=True)
                if not path:
                    continue   # carattere della ISO assente qui: lo controlla la ISO
                extra = cmap(path)
            text = "".join(data.values())
            if code == "ar":
                if not V.RTL_READY:
                    continue
                text = V.get_display(V.arabic_reshaper.reshape(text))
            missing = sorted({c for c in text if not c.isspace()
                              and ord(c) not in main and ord(c) not in extra})
            self.assertEqual(missing, [], code)


if __name__ == "__main__":
    unittest.main()
