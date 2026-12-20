"""Tests that run without Roblox open:  .venv\\Scripts\\python -m unittest"""
import unittest

import cv2
import numpy as np

from bssmacro import actions, align, paths, patterns, quests, tokens
from bssmacro.config import DEFAULTS

MOBS = DEFAULTS["quests"]["mob_fields"].keys()


class Backpack(unittest.TestCase):
    def test_parse(self):
        self.assertAlmostEqual(actions.parse_backpack("45,000/50,000"), 90.0)
        self.assertAlmostEqual(actions.parse_backpack("Pollen 1.5M / 2M"), 75.0)
        self.assertAlmostEqual(actions.parse_backpack("0/12,000"), 0.0)
        self.assertIsNone(actions.parse_backpack("hello"))


class Patterns(unittest.TestCase):
    def test_patterns_come_back_to_start(self):
        for name in patterns.NAMES:
            self.assertEqual(patterns.net_offset(patterns.get(name, 1.7)), (0, 0), name)


class Quests(unittest.TestCase):
    def test_parse(self):
        lines = ["Collect 50,000 Pollen from the", "Sunflower Field. 12,000/50,000",
                 "Defeat 3 Ladybugs. Complete!", "Collect 10,000 Blue Pollen 0/10,000",
                 "Defeat 2 Werewolves 0/2"]
        t = quests.parse_quest(lines, MOBS)
        self.assertEqual([(x.kind, x.target, x.done) for x in t], [
            ("field", "sunflower", False), ("mob", "ladybug", True),
            ("color", "blue", False), ("mob", "werewolf", False)])
        self.assertEqual(quests.next_field(t, DEFAULTS["quests"]), "sunflower")
        self.assertFalse(quests.all_done(t))

    def test_pine_tree_not_pineapple(self):
        t = quests.parse_quest(["Collect 100 Pollen from the Pine Tree Forest"], MOBS)
        self.assertEqual(t[0].target, "pine tree")

    def test_done(self):
        t = quests.parse_quest(["Collect 5 pollen 5/5", "Defeat 1 Spider Complete"], MOBS)
        self.assertTrue(quests.all_done(t))
        self.assertIsNone(quests.next_field(t, DEFAULTS["quests"]))


class TokenFinder(unittest.TestCase):
    def test_finds_token_in_scene(self):
        rng = np.random.default_rng(1)
        scene = rng.integers(0, 80, (400, 600, 3), dtype=np.uint8)
        tpl = np.zeros((40, 40, 3), np.uint8)
        cv2.circle(tpl, (20, 20), 18, (40, 200, 255), -1)
        cv2.putText(tpl, "H", (11, 29), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        big = cv2.resize(tpl, None, fx=1.15, fy=1.15)
        scene[300:300 + big.shape[0], 100:100 + big.shape[1]] = big
        hits = tokens.find(scene, [("haste", tpl)], 0.75)
        self.assertEqual(len(hits), 1)
        _, x, y, _ = hits[0]
        self.assertLess(abs(x - 123), 5)
        self.assertLess(abs(y - 323), 5)


class NatroRoutes(unittest.TestCase):
    def test_every_field_has_a_builtin_route(self):
        from bssmacro.config import FIELDS
        for f in FIELDS:
            self.assertIsNotNone(paths.builtin(f), f)
        for g in ["black_bear", "brown_bear", "polar_bear", "bucko_bee", "riley_bee", "honey_bee"]:
            self.assertIsNotNone(paths.builtin("quest_" + g), g)

    def test_sunflower_matches_natro(self):
        self.assertEqual(paths.builtin("sunflower"), [
            ["ramp"], ["walk", 9.0, ["s"]], ["walk", 6.75, ["s", "d"]],
            ["tap", ".", 2], ["walk", 29.0, ["d"]]])

    def test_hive_colour_detection(self):
        img = np.zeros((270, 1920, 3), np.uint8)
        self.assertEqual(align.colour_patches(img, align.HIVE), 0)
        img[50:150, 300:1500] = (0x0C, 0x8F, 0xD2)   # hive gold (BGR)
        self.assertGreaterEqual(align.colour_patches(img, align.HIVE), 1920 * 1920 // 3200)


if __name__ == "__main__":
    unittest.main()
