"""Game facts, mostly taken from Natro Macro (https://github.com/NatroTeam/NatroMacro, GPL-3.0)."""

# How far to walk from a field's drop-off point to reach its edge, in tiles (1 tile = 4 studs).
# Natro stores these as milliseconds at move speed 18: tiles = ms / 1000 * 18 / 4.
_MS = {
    "sunflower": (1250, 2000), "dandelion": (2500, 1000), "mushroom": (1250, 1750),
    "blue flower": (2750, 750), "clover": (2000, 1500), "spider": (2000, 2000),
    "strawberry": (1500, 2000), "bamboo": (3000, 1250), "pineapple": (1750, 3000),
    "stump": (1500, 1500), "cactus": (1500, 2500), "pumpkin": (1500, 2500),
    "pine tree": (2500, 1750), "rose": (2500, 1500), "mountain top": (2250, 1500),
    "pepper": (1500, 2250), "coconut": (1500, 2250),
}
# (forward/back length, left/right width) in tiles, as seen with the camera the route ends with
FIELD_SIZE = {f: (a * 18 / 4000, b * 18 / 4000) for f, (a, b) in _MS.items()}

# Sprinkler types and how many you can place at once
SPRINKLERS = {
    "None": 0,
    "Basic Sprinkler": 1,
    "Silver Soakers": 2,
    "Golden Gushers": 3,
    "Diamond Drenchers": 4,
    "The Supreme Saturator": 1,
}

# The 9 spots in a field (row by row, top-left first) with their arrow icons
SPOTS = ["Upper Left", "Upper", "Upper Right",
         "Left", "Center", "Right",
         "Lower Left", "Lower", "Lower Right"]
SPOT_ICONS = ["↖", "↑", "↗", "←", "●", "→", "↙", "↓", "↘"]

# Mobs: respawn time in seconds (Natro's values, already +30 s safety) and how many
# spawn in each field.
MOBS = {
    "ladybug": {"respawn": 330, "fields": {"strawberry": 2, "mushroom": 1, "clover": 1}},
    "rhino beetle": {"respawn": 330, "fields": {"blue flower": 1, "clover": 1, "bamboo": 2, "pineapple": 1}},
    "spider": {"respawn": 1830, "fields": {"spider": 1}},
    "mantis": {"respawn": 1230, "fields": {"pineapple": 1, "pine tree": 2}},
    "scorpion": {"respawn": 1230, "fields": {"rose": 2}},
    "werewolf": {"respawn": 3630, "fields": {"pumpkin": 1}},
}
# Seconds to stand and fight before looting (bigger mobs take longer)
FIGHT_SECONDS = {"ladybug": 12, "rhino beetle": 15, "spider": 30, "mantis": 25,
                 "scorpion": 25, "werewolf": 40}

# Token names the app suggests (you still add a picture of each one)
COMMON_TOKENS = ["haste", "precision", "inspire", "melody", "focus", "bomb", "bomb+",
                 "blue boost", "red boost", "baby love", "honey", "treat", "ticket",
                 "pollen haze", "glitter", "token link", "scratch", "festive blessing",
                 # item tokens that quests sometimes ask for
                 "blueberry", "strawberry", "sunflower seed", "pineapple", "royal jelly",
                 "gumdrops", "glue", "oil", "enzymes", "red extract", "blue extract"]
