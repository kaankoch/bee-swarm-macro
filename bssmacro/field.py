"""Things done after arriving in a field: go to your chosen spot, place sprinklers, set the camera.

Spots are picked as if you stand at your hive looking out at the map (the way the
camera faces right after a reset). Routes turn the camera on the way, so we count
those turns and convert your spot into the right keys for the camera you end up with.
Sprinkler layouts are ported from Natro Macro (GPL-3.0).
"""
import json
import math
from pathlib import Path

from . import control, ocr, paths
from .gamedata import FIELD_SIZE, SPRINKLERS

NATRO_FIELDS = json.loads((Path(__file__).parent / "natro_fields.json").read_text(encoding="utf-8"))
SIZES = {"XS": 0.25, "S": 0.5, "M": 1, "L": 1.5, "XL": 2}

_VEC = {"Upper": (0, 1), "Lower": (0, -1), "Left": (-1, 0), "Right": (1, 0)}


def route_turns(name, cfg):
    """How many 45° camera turns to the right a route makes in total."""
    f = paths.path_file(name, cfg["hive_slot"])
    turns = 0
    if f.exists():
        for _, action, key in json.loads(f.read_text(encoding="utf-8"))["events"]:
            if action == "down" and key in ".,":
                turns += 1 if key == "." else -1
    else:
        for op in paths.builtin(name, cfg) or []:
            if op[0] == "tap" and op[1] in ".,":
                turns += op[2] if op[1] == "." else -op[2]
    return turns % 8


def spot_vector(spot):
    x = y = 0
    for word, (dx, dy) in _VEC.items():
        if word in spot:
            x, y = x + dx, y + dy
    return x, y


def vector_spot(x, y):
    v = ("Upper" if y > 0 else "Lower" if y < 0 else "")
    h = ("Left" if x < 0 else "Right" if x > 0 else "")
    return (v + " " + h).strip() or "Center"


def hive_spot_to_camera(spot, turns):
    """The camera turned right by turns*45°, so the spot turns left by the same amount."""
    x, y = spot_vector(spot)
    a = math.radians(45 * turns)
    rx = x * math.cos(a) - y * math.sin(a)
    ry = x * math.sin(a) + y * math.cos(a)
    snap = lambda v: 0 if abs(v) < 0.38 else (1 if v > 0 else -1)  # noqa: E731
    return vector_spot(snap(rx), snap(ry))


def hive_spot_from_camera(spot, turns):
    return hive_spot_to_camera(spot, -turns)


def natro_default(field):
    """Natro's tuned settings for a field: pattern, size, width, spot (as seen from the hive)."""
    d = NATRO_FIELDS.get(field, {})
    turns = route_turns(field, {"hive_slot": 1})
    return {
        "pattern": d.get("pattern", "Snake"),
        "size": d.get("size", "M"),
        "width": int(d.get("width", 3)),
        "spot": hive_spot_from_camera(d.get("sprinkler", "Center"), turns),
        "distance": int(d.get("distance", 8)),
        "invert_fb": bool(d.get("invertFB", 0)),
        "invert_lr": bool(d.get("invertLR", 0)),
        "natro_spot": d.get("sprinkler", "Center"),
    }


def settings(field, cfg):
    """Natro's defaults for this field, with anything you changed in the app on top."""
    s = natro_default(field)
    if field in cfg.get("spots", {}):            # spot picked in an older version
        s["spot"] = cfg["spots"][field]
    s.update(cfg["fields"].get(field, {}))
    return s


def _secs(ms_at_18, cfg):
    """Natro's 'ms at move speed 18' -> seconds at your move speed."""
    return ms_at_18 / 1000 * 18 / cfg["move_speed"]


def go_to_spot(field, spot, dist, cfg):
    """Walk from where the route ends to the chosen spot (Natro's sprinkler start position)."""
    if spot == "Center" or field not in FIELD_SIZE:
        return
    length, width = FIELD_SIZE[field]
    tile = 4 / cfg["move_speed"]
    if "Upper" in spot:
        control.hold("w", length * dist / 10 * tile)
    elif "Lower" in spot:
        control.hold("s", length * dist / 10 * tile)
    if "Left" in spot:
        control.hold("a", width * dist / 10 * tile)
    elif "Right" in spot:
        control.hold("d", width * dist / 10 * tile)


class Sprinklers:
    """Places as many sprinklers as your type allows, jumping so you don't stand on one."""

    def __init__(self, game, cfg):
        self.game, self.cfg = game, cfg
        s = cfg["sprinkler"]
        self.count = SPRINKLERS.get(s["type"], 0)
        self.key = str(s["slot"])
        # higher jump power = you get high enough sooner
        self.jump_delay = max(0.1, min(0.5, 0.2 * 70 / max(10, cfg["jump_power"])))

    def _jump_place(self):
        for _ in range(3):
            control.key_down("space")
            control.sleep(self.jump_delay)
            control.tap(self.key, 1, 0)
            control.key_up("space")
            control.sleep(0.5)
            msg = " ".join(ocr.read_lines(self.game.grab([0.72, 0.6, 1.0, 0.97]), 1.5)).lower()
            if "standing" in msg:            # jumped too high, it landed under us
                self.jump_delay = max(0.1, self.jump_delay - 0.05)
            elif "close" in msg:             # not high enough
                self.jump_delay = min(0.5, self.jump_delay + 0.05)
            else:
                control.sleep(max(0, 0.6 - self.jump_delay))
                return True
            control.sleep(max(0, 0.6 - self.jump_delay))
        return False

    def _move(self, ms, *keys):
        control.hold(keys, _secs(ms, self.cfg))

    def place(self, loc):
        """loc is the spot as seen with the current camera (Natro's logic)."""
        if self.count == 0:
            return
        control.log(f"Placing {self.count} sprinkler(s) from hotbar slot {self.key}")
        t = self.cfg["sprinkler"]["type"]
        if self.count == 1:
            if loc == "Center":
                control.sleep(1)
            control.tap(self.key)
            return
        up, left = "Upper" in loc, "Left" in loc
        self._jump_place()
        self._move(1000, "s" if up else "w")
        control.sleep(0.5)
        self._jump_place()
        if t == "Silver Soakers":
            self._move(1000, "w" if up else "s")
            return
        self._move(1000, "d" if left else "a")
        control.sleep(0.5)
        self._jump_place()
        if t == "Golden Gushers":
            self._move(1400, "w" if up else "s", "a" if left else "d")
            return
        self._move(1000, "w" if up else "s")
        control.sleep(0.5)
        self._jump_place()
        self._move(1000, "a" if left else "d")


# ---------- camera ----------
VIEWS = {"Normal": 7, "Top-down": 0, "Side (90°)": 11}


def normalize_camera():
    """Put the camera tilt back to the normal angle used for lining up at the hive."""
    control.tap("pagedown", 11, 0.03)
    control.tap("pageup", 7, 0.03)


def apply_view(cfg):
    cam = cfg["camera"]
    tilt = VIEWS.get(cam["view"], cam["tilt"]) if cam["view"] != "Custom" else cam["tilt"]
    if cam["view"] == "Normal" and cam["zoom_out"] == 0:
        return
    control.tap("pagedown", 11, 0.03)       # all the way to looking straight down
    control.tap("pageup", int(tilt), 0.03)  # then tilt back up
    control.tap("o", int(cam["zoom_out"]), 0.05)


def arrive(game, cfg, field, route, sprinklers=True):
    """Everything after the route ends: walk to your spot, sprinklers, camera.
    Returns the field settings and the spot as seen by the camera now."""
    fs = settings(field, cfg)
    turns = route_turns(route, cfg)
    cam_spot = hive_spot_to_camera(fs["spot"], turns)
    # Natro's pattern direction only fits its own default spot; otherwise aim at our corner
    if cam_spot != fs["natro_spot"]:
        fs["invert_fb"] = fs["invert_lr"] = None
    fs["size"] = SIZES.get(fs["size"], fs["size"])
    if fs["spot"] != "Center":
        control.log(f"Going to the {fs['spot'].lower()} of {field}")
    go_to_spot(field, cam_spot, fs["distance"], cfg)
    if sprinklers:
        Sprinklers(game, cfg).place(cam_spot)
    apply_view(cfg)
    return fs, cam_spot
