"""RuscaEnglish: dettato a parole e stanza senza modelli. Dalla radice: python3 -m unittest tests/test_ruscaenglish_practice.py"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "apps", "ruscaenglish"))

import rusca_listen as listen
import stanza_world as world


class WordTest(unittest.TestCase):
    def test_free(self):
        g = listen.WordGuess("I don't know what you're talking about.")
        for word in ("talking", "KNOW", "about"):
            self.assertTrue(g.guess(word))
        self.assertEqual(g.found, {2, 5, 6})
        self.assertFalse(g.guess("walk"))
        self.assertEqual(g.remaining, [0, 1, 3, 4])
        self.assertNotIn("what", str(list(g.display())))
        self.assertTrue(g.guess("I do not know"))
        self.assertTrue(g.guess("what you are"))
        self.assertFalse(g.remaining)

    def test_order(self):
        g = listen.WordGuess("I like tea.")
        self.assertFalse(g.guess("tea", True))
        self.assertFalse(g.guess("I tea", True))
        self.assertEqual(g.found, set())
        self.assertTrue(g.guess("i like", True))
        self.assertTrue(g.guess("TEA", True))

    def test_repeat(self):
        g = listen.WordGuess("Go, go, go!")
        for n in range(1, 4):
            self.assertTrue(g.guess("go"))
            self.assertEqual(len(g.found), n)
        self.assertFalse(g.guess("go"))

    def test_punctuation_and_numbers(self):
        g = listen.WordGuess("— I’m 21.")
        self.assertFalse(g.guess("!"))
        self.assertTrue(g.guess("i am twenty one", True))
        self.assertEqual(len(g.found), 2)

    def test_hints(self):
        g = listen.WordGuess("Cold tea")
        g.help_next()
        self.assertEqual(list(g.display())[0], ("C‒‒‒", "hidden"))
        g.help_next(True)
        self.assertEqual(g.remaining, [1])
        self.assertEqual(g.given, {0})
        self.assertFalse(g.hints)
        self.assertTrue(g.guess("tea"))
        self.assertEqual(list(g.display())[0][1], "assisted")

    def test_bad_snapshot(self):
        g = listen.WordGuess("one two", {"found": [-1, 3, "2", True], "hints": None})
        self.assertEqual(g.remaining, [0, 1])

    def test_extra(self):
        self.assertEqual(listen.compare("I like coffee", "I like hot coffee")["score"], .75)
        self.assertEqual(listen.compare("I'm good", "I am good")["score"], 1.)
        self.assertEqual(listen.compare("their", "there")["score"], .5)

    def test_keys(self):
        s = dict(start=0, end=500, text="Hello")
        key = listen.guess_key(s, "free")
        self.assertNotEqual(key, listen.guess_key(s, "ordered"))
        self.assertNotEqual(key, listen.guess_key(dict(s, text="Bye"), "free"))

    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as base:
            media = Path(base, "a.wav")
            media.touch()
            p = listen.new_project(str(media))
            rows = [[0, 1000, "I like coffee."]]
            listen.set_transcript(p, None, rows, key="a")
            g = listen.WordGuess(rows[0][2])
            g.guess("coffee")
            g.help_next()
            p["guesses"]["test"] = g.snapshot()
            listen.record(p, 0, score=.5)
            listen.save_project(p, base)
            p = listen.load_project(str(media), base)
            resumed = listen.WordGuess(rows[0][2], p["guesses"]["test"])
            self.assertEqual(resumed.snapshot(), g.snapshot())
            listen.set_transcript(p, None, [[0, 2000, "Bye"]], key="a")
            self.assertEqual(listen.done_count(p), 0)
            listen.set_transcript(p, None, rows, key="b")
            self.assertEqual(p["results"]["0"]["best"], .5)

    def test_old_project(self):
        with tempfile.TemporaryDirectory() as base:
            path = str(Path(base, "a.mp3"))
            Path(path).touch()
            p = listen.new_project(path)
            del p["guesses"], p["history"]
            listen.record(p, 0, shown=True)
            listen.save_project(p, base)
            loaded = listen.load_project(path, base)
            self.assertFalse(loaded["guesses"])
            self.assertEqual(listen.done_count(loaded), 1)


class RoomTest(unittest.TestCase):
    def test_all_nights(self):
        ids = {c["id"] for c in world.characters()}
        for number in range(1, 12):
            plan = world.night_plan(number)
            lines = world.local_scene(plan, world.expressions()[:3])
            self.assertTrue(all(c in ids and t for c, t in lines))
            self.assertEqual(lines[-1][0], plan["lead"])
            self.assertTrue(lines[-1][1].endswith("?"))

    def test_models(self):
        for llm in (True, False):
            for vosk in (True, False):
                for piper in (True, False):
                    reqs = world.requirements(vosk, llm, piper)
                    self.assertEqual(world.voice_enabled(reqs), llm and vosk)

    def test_completion(self):
        state = world.new_state()
        for step in ("note", "meaning"):
            world.mark_done(state, step)
        self.assertFalse(world.night_complete(state, False))
        world.mark_done(state, "scene")
        self.assertTrue(world.night_complete(state, False))
        self.assertFalse(world.night_complete(state))
        world.mark_done(state, "voice")
        self.assertTrue(world.night_complete(state))
        world.next_night(state)
        self.assertFalse(world.night_complete(state, False))

    def test_local_note(self):
        with tempfile.TemporaryDirectory() as base:
            path = str(Path(base, "state.json"))
            state = world.new_state()
            world.tonight(state)["local_answer"] = "I would look for a key."
            world.save_state(state, path)
            self.assertEqual(world.tonight(world.load_state(path)), world.tonight(state))
