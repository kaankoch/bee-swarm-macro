"""Tests that run without Roblox open:  .venv\\Scripts\\python -m unittest"""
import unittest

import cv2
import numpy as np

from bssmacro import actions, align, field, gather, mobs, paths, quests, tokens
from bssmacro.natro_patterns import PATTERNS
from bssmacro.config import DEFAULTS

MOBS = DEFAULTS["quests"]["mob_fields"].keys()


class Backpack(unittest.TestCase):
    def test_parse(self):
        self.assertAlmostEqual(actions.parse_backpack("45,000/50,000"), 90.0)
        self.assertAlmostEqual(actions.parse_backpack("Pollen 1.5M / 2M"), 75.0)
        self.assertAlmostEqual(actions.parse_backpack("0/12,000"), 0.0)
        self.assertIsNone(actions.parse_backpack("hello"))


class Patterns(unittest.TestCase):
    def test_all_natro_patterns_run(self):
        self.assertEqual(len(PATTERNS), 12)
        for name in PATTERNS:
            ops = gather.build(name, 1, 3, gather.key_map("Lower Right"))
            self.assertTrue(ops, name)
            self.assertFalse([o for o in ops if str(o[1]).startswith("@")], name)

    def test_key_map_points_at_corner(self):
        self.assertEqual(gather.key_map("Upper Left")["@TCFBKey"], "w")
        self.assertEqual(gather.key_map("Lower Right")["@TCLRKey"], "d")

    def test_field_defaults_from_natro(self):
        fs = field.settings("sunflower", {"fields": {}})
        self.assertEqual((fs["pattern"], fs["width"]), ("CornerXSnake", 4))
        fs = field.settings("clover", {"fields": {"clover": {"pattern": "Lines"}}})
        self.assertEqual(fs["pattern"], "Lines")

    def test_dead_reckoning(self):
        self.assertEqual(gather.velocity(["w"]), (0, 1))
        vx, vy = gather.velocity(["w", "d"])
        self.assertAlmostEqual(vx, vy)
        self.assertEqual(gather.keys_for(-1, 0), ["a"])


class QuestDatabase(unittest.TestCase):
    def test_title_match_uses_natro_list(self):
        lines = ["Between The Bamboo", "Collect 10,000 Blue Pollen 10,000/10,000",
                 "Collect 50,000 Pollen from the Bamboo Field 1,200/50,000"]
        title = quests.match_title(lines, "black_bear")
        self.assertEqual(title, "Between The Bamboo")
        t = quests.from_database("black_bear", title, quests.parse_quest(lines, MOBS))
        self.assertEqual([(x.kind, x.target, x.done) for x in t],
                         [("color", "blue", True), ("field", "bamboo", False)])

    def test_token_task(self):
        t = quests.parse_quest(["Collect 5 Haste Tokens 0/5"], MOBS)
        self.assertEqual((t[0].kind, t[0].target), ("token", "haste"))


class Vision(unittest.TestCase):
    def test_masked_match_ignores_see_through_pixels(self):
        from bssmacro import vision
        rng = np.random.default_rng(0)
        for name, var in (("redcannon.png", 2), ("died.png", 50)):
            tpl, mask = vision._img(name)
            hay = rng.integers(0, 255, (125, 400, 3)).astype(np.uint8)
            h, w = tpl.shape[:2]
            hay[30:30 + h, 90:90 + w][mask] = tpl[mask]
            self.assertEqual(vision.find(hay, name, var), (90 + w // 2, 30 + h // 2), name)
            self.assertIsNone(vision.find(np.full((125, 400, 3), 100, np.uint8), name, var), name)


class Home(unittest.TestCase):
    def test_every_field_has_a_walk_home_route(self):
        for f in paths.available():
            self.assertIn(f, paths.HOME, f)
            self.assertTrue(all(op[0] != "cannon" for op in paths.HOME[f]), f)

    def test_pineapple_takes_walking_branch(self):
        ops = paths.HOME["pineapple"]
        self.assertNotIn(["tap", "space", 1], ops[:3])
        self.assertEqual(ops[-1], ["walk", 2.7, ["s"]])   # ends centred on the hive pads

    def test_hive_pictures_load(self):
        from bssmacro import vision
        for n in ("makehoney.png", "collectpollen.png", "e_button.png", "hiveballoon.png"):
            self.assertIsNotNone(vision._img(n)[0], n)

    def test_balloon_modes(self):
        from bssmacro import hive
        h = {"balloon": "Every X minutes", "balloon_minutes": 30, "last_balloon": 0}
        self.assertTrue(hive.balloon_due({"hive": h}))
        import time
        h["last_balloon"] = time.time()
        self.assertFalse(hive.balloon_due({"hive": h}))
        self.assertFalse(hive.balloon_due({"hive": {**h, "balloon": "Never"}}))
        self.assertTrue(hive.balloon_due({"hive": {**h, "balloon": "Always"}}))


class QuestLog(unittest.TestCase):
    def test_scroll_pages_merge_and_split_by_giver(self):
        pages = [["Between The Bamboo", "Collect 10,000 Blue Pollen", "10,000/10,000"],
                 ["10,000/10,000", "Brown Bear 12", "Collect 20,000 Pollen from the", "Rose Field. 0/20,000"],
                 ["Rose Field. 0/20,000", "Spirit Bear: Petal Rush", "Defeat 2 Ladybugs 0/2"]]
        lines = quests.merge_pages(pages)
        self.assertEqual(lines.count("10,000/10,000"), 1)
        self.assertEqual(quests.pick_quest(lines, "black_bear")[0], "Between The Bamboo")
        t = quests.parse_quest(sum(map(lambda q: [q[0]] + q[1], [quests.pick_quest(lines, "brown_bear")]), []), MOBS)
        self.assertEqual((t[0].kind, t[0].target), ("field", "rose"))
        self.assertEqual(quests.pick_quest(lines, "spirit_bear")[0], "Spirit Bear: Petal Rush")


class Travel(unittest.TestCase):
    def test_cannon_routes_and_zones(self):
        self.assertIn(["cannon"], paths.CANNON["pine tree"])
        self.assertFalse(paths.unlocked("pepper", {"bees": 20}))
        self.assertTrue(paths.unlocked("rose", {"bees": 15}))
        self.assertEqual(paths.builtin("sunflower", {"travel": "cannon"}), paths.NATRO["sunflower"])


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
        _, x, y, _, _, _ = hits[0]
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


class FieldSpots(unittest.TestCase):
    def test_no_turn_keeps_spot(self):
        self.assertEqual(field.hive_spot_to_camera("Upper Left", 0), "Upper Left")

    def test_camera_turned_right_90(self):
        # camera now faces where "right" was, so the old "up" is on your left
        self.assertEqual(field.hive_spot_to_camera("Upper", 2), "Left")
        self.assertEqual(field.hive_spot_to_camera("Upper Right", 2), "Upper Left")
        self.assertEqual(field.hive_spot_to_camera("Upper", 4), "Lower")
        self.assertEqual(field.hive_spot_to_camera("Center", 3), "Center")

    def test_route_turns(self):
        cfg = {"hive_slot": 1}
        self.assertEqual(field.route_turns("sunflower", cfg), 2)    # RotRight 2
        self.assertEqual(field.route_turns("blue flower", cfg), 6)  # RotLeft 2

    def test_diamond_places_four(self):
        placed, moves = [], []
        cfg = {"move_speed": 28, "jump_power": 70, "sprinkler": {"type": "Diamond Drenchers", "slot": 1}}
        sp = field.Sprinklers(None, cfg)
        sp._jump_place = lambda: placed.append(1)
        sp._move = lambda ms, *k: moves.append(k)
        orig = field.control.sleep
        field.control.sleep = lambda s: None
        try:
            sp.place("Upper Left")
        finally:
            field.control.sleep = orig
        self.assertEqual(len(placed), 4)
        self.assertEqual(moves, [("s",), ("d",), ("w",), ("a",)])  # a square, back to start


class MobTimers(unittest.TestCase):
    def setUp(self):
        self.orig = mobs.TIMERS
        import tempfile, pathlib
        self.tmp = tempfile.TemporaryDirectory()
        mobs.TIMERS = pathlib.Path(self.tmp.name) / "t.json"

    def tearDown(self):
        mobs.TIMERS = self.orig
        self.tmp.cleanup()

    def test_respawn(self):
        cfg = {"mobs": {"respawn_reduction": 0}}
        self.assertEqual(mobs.time_left("ladybug", "clover", cfg), 0)
        mobs.mark_killed("clover", now=1000)
        self.assertEqual(mobs.time_left("ladybug", "clover", cfg, now=1100), 230)
        self.assertEqual(mobs.time_left("rhino beetle", "clover", cfg, now=1100), 230)
        self.assertEqual(mobs.time_left("ladybug", "strawberry", cfg, now=1100), 0)
        cfg["mobs"]["respawn_reduction"] = 50
        self.assertEqual(mobs.time_left("ladybug", "clover", cfg, now=1100), 65)


class TokenPriority(unittest.TestCase):
    def test_priority_beats_distance_and_skip_is_ignored(self):
        rank = {"haste": 0, "precision": 1}
        hits = [("precision", 0, 0, 0.9, 10, 10), ("haste", 0, 0, 0.9, 10, 10), ("honey", 0, 0, 0.9, 10, 10)]
        pos = {"precision": (0.5, 0.6), "haste": (0.9, 0.9), "honey": (0.5, 0.61)}
        best = tokens.pick(hits, rank, (0.5, 0.62), lambda h: pos[h[0]])
        self.assertEqual(best[0], "haste")
        self.assertIsNone(tokens.pick([hits[2]], rank, (0.5, 0.62), lambda h: pos[h[0]]))


if __name__ == "__main__":
    unittest.main()
