import copy
import json
import sys
from pathlib import Path

# Next to BeeSwarmMacro.exe when packaged, else the project folder.
if getattr(sys, "frozen", False):
    ROOT = Path(sys.executable).resolve().parent
else:
    ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = ROOT / "config.json"
PATHS_DIR = ROOT / "paths"
TOKENS_DIR = ROOT / "templates" / "tokens"

FIELDS = [
    "sunflower", "dandelion", "mushroom", "blue flower", "clover", "strawberry",
    "spider", "bamboo", "pineapple", "stump", "cactus", "pumpkin", "pine tree",
    "rose", "mountain top", "pepper", "coconut",
]

DEFAULTS = {
    "field": "sunflower",
    "pattern": "snake",
    "pattern_size": 1.0,
    "gather_minutes": 15,
    "convert_at_percent": 95,
    "backpack_check_seconds": 8,
    "hive_slot": 1,
    "move_speed": 28,
    "jump_power": 70,
    "bees": 0,
    "spawn_at_hive": True,
    "travel": "walk",
    "cannon_search_seconds": 5,
    "cannon_extra_tiles": 2,
    "cannon_extra_hold": 0.5,
    "lowest_graphics": True,
    "realign_minutes": 4,
    "sprinkler_every_trip": True,
    "fields": {},
    "hive": {
        "color": "Blue",
        "walk_home": True,
        "balloon": "Always",            # Never / Always / Every X minutes
        "balloon_minutes": 30,
        "balloon_timeout_seconds": 600,
        "wait_after_convert": 4,
    },
    "theme": "dark",
    "spots": {},
    "spot_distance": 8,
    "sprinkler": {"type": "None", "slot": 1},
    "camera": {"view": "Normal", "tilt": 7, "zoom_out": 0},
    "mobs": {"enabled": False, "respawn_reduction": 0,
             "hunt": {"ladybug": True, "rhino beetle": True, "spider": False,
                      "mantis": False, "scorpion": False, "werewolf": False}},
    "reset_wait_seconds": 6,
    "convert_timeout_seconds": 300,
    "hotkeys": {"start": "f1", "stop": "f3"},
    "tokens": {
        "enabled": True,
        "show_boxes": True,
        "max_tiles": 12,
        "priority": [],
        "skip": [],
        "threshold": 0.78,
        "search_scale": 0.5,
        "move_scale": 1.6,
        "max_moves": 6,
    },
    "quests": {
        "enabled": False,
        "giver": "black_bear",
        "dialog_clicks": 12,
        "max_scrolls": 25,
        "scroll_notches": 3,
        "fallback_field": "sunflower",
        "color_fields": {"white": "sunflower", "red": "mushroom", "blue": "blue flower"},
        "mob_fields": {
            "ladybug": "strawberry",
            "rhino beetle": "blue flower",
            "spider": "spider",
            "mantis": "pineapple",
            "scorpion": "rose",
            "werewolf": "pumpkin",
        },
    },
    "regions": {
        "backpack": [0.40, 0.0, 0.62, 0.045],
        "quest_panel": [0.0, 0.15, 0.30, 0.85],
        "ground": [0.05, 0.30, 0.95, 0.97],
    },
    "points": {
        "quest_button": [0.02, 0.13],
        "dialog": [0.5, 0.8],
        "player": [0.5, 0.62],
    },
}


def _merge(base, extra):
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v
    return base


def load():
    cfg = copy.deepcopy(DEFAULTS)
    if CONFIG_FILE.exists():
        _merge(cfg, json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
    return cfg


def save(cfg):
    keep = {k: v for k, v in cfg.items() if not k.startswith("_")}   # skip run-time helpers
    CONFIG_FILE.write_text(json.dumps(keep, indent=2), encoding="utf-8")
