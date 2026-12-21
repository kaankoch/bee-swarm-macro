"""Built-in routes from Natro Macro (GPL-3.0): hive -> every field, quest giver and booster,
by walking or by the red cannon. Measured in tiles and timed with your move speed and hive slot.

Routes you recorded with an older version (paths/*.json) still work and win if present.
"""
import json
import time
from pathlib import Path

from . import control, vision
from .config import PATHS_DIR

_DATA = json.loads((Path(__file__).parent / "natro_routes.json").read_text(encoding="utf-8"))
NATRO = _DATA["walk"]
CANNON = _DATA["cannon"]
HOME = _DATA["home"]       # field -> by the hives (Natro's wf-*.ahk)
TRIPS = [0]                # counts trips, so the bot knows if you left the hive

# Bee gates: how many bees you need to enter each field
ZONE_BEES = {"sunflower": 0, "dandelion": 0, "mushroom": 0, "blue flower": 0, "clover": 0,
             "spider": 5, "strawberry": 5, "bamboo": 5, "pineapple": 10, "stump": 10,
             "cactus": 15, "pumpkin": 15, "pine tree": 15, "rose": 15,
             "mountain top": 25, "pepper": 35, "coconut": 35}


def _slug(name):
    return name.replace(" ", "_").lower()


def _key(name):
    return name.replace("_", " ").lower() if not name.startswith(("quest_", "booster_")) else name


def unlocked(name, cfg):
    return cfg["bees"] >= ZONE_BEES.get(name, 0)


def path_file(name, slot=0):
    if slot:
        slotted = PATHS_DIR / f"slot{slot}" / f"{_slug(name)}.json"
        if slotted.exists():
            return slotted
    return PATHS_DIR / f"{_slug(name)}.json"


def builtin(name, cfg=None):
    k = _key(name)
    if cfg and cfg.get("travel") == "cannon" and k in CANNON:
        return CANNON[k]
    return NATRO.get(k)


def exists(name, slot=0):
    return path_file(name, slot).exists() or builtin(name) is not None


def available():
    return sorted(n for n in NATRO if not n.startswith(("quest_", "booster_")))


def run_ops(name, ops, cfg):
    TRIPS[0] += 1
    try:
        _play_builtin(name, ops, cfg, announce=False)
    finally:
        control.release_all()


def play(name, cfg):
    TRIPS[0] += 1
    f = path_file(name, cfg["hive_slot"])
    try:
        if f.exists():
            _play_recorded(name, f)
        elif builtin(name, cfg) is not None:
            try:
                _play_builtin(name, builtin(name, cfg), cfg)
            except CannonMissed:
                from .actions import reset_character
                from .window import Game
                control.release_all()
                control.log("Couldn't find the red cannon's E prompt - walking instead this time")
                reset_character(Game(), cfg)
                _play_builtin(name, NATRO[_key(name)], cfg)
        else:
            raise FileNotFoundError(f"No route for '{name}'.")
    finally:
        control.release_all()


def _play_recorded(name, f):
    events = json.loads(f.read_text(encoding="utf-8"))["events"]
    control.log(f"Walking your recorded route '{name}'")
    start = time.monotonic()
    for t, action, key in events:
        control.sleep(t - (time.monotonic() - start))
        (control.key_down if action == "down" else control.key_up)(key)


class CannonMissed(Exception):
    pass


def go_to_ramp(cfg, keep_right=False):
    """Off your hive to the back wall, then straight right to the ramp (Natro's nm_gotoRamp).
    keep_right: leave D held so the cannon run carries straight on."""
    tile = 4 / cfg["move_speed"]
    control.hold("w", 5 * tile)
    control.key_down("d")
    control.sleep((9.2 * cfg["hive_slot"] - 4) * tile)
    if not keep_right:
        control.key_up("d")


def _save_miss(game):
    """Keep a picture of what the top of the screen looked like, to fix detection later."""
    try:
        import cv2
        from .config import ROOT
        d = ROOT / "debug"
        d.mkdir(exist_ok=True)
        cv2.imencode(".png", game.grab())[1].tofile(str(d / "cannon_missed.png"))
        control.log(f"Saved a screenshot to {d / 'cannon_missed.png'} - send it if this keeps happening")
    except Exception:
        pass


def _cannon_here(game, use_text):
    img = vision.prompt_strip(game)
    return vision.cannon_visible(game, img) or (use_text and vision.cannon_text(img))


def go_to_cannon(game, cfg):
    """From the ramp: hop up and keep holding right until the red cannon's E prompt shows
    (Natro's nm_gotoCannon). Gives up quickly instead of pushing into the wall."""
    tile = 4 / cfg["move_speed"]
    control.log("Heading up to the red cannon")
    control.key_down("space")
    control.key_down("d")
    control.sleep(0.1)
    control.key_up("space")
    control.sleep(2 * tile)
    control.key_down("w")
    control.sleep(1.5 * tile)
    control.key_up("w")
    found = False
    end = time.monotonic() + max(cfg["cannon_search_seconds"], 25 * tile)   # slow characters get longer
    n = 0
    try:
        while time.monotonic() < end:
            n += 1
            if vision.cannon_visible(game):          # fast picture check only
                found = True
                break
            control.sleep(0.02)
        # keep holding D a bit longer so we end up ON the cannon, not just before it
        control.sleep(cfg["cannon_extra_hold"])
    finally:
        control.key_up("d")
        control.release_all()
    if found:
        control.log("Reached the red cannon - stopping")
    control.sleep(0.4)
    if _cannon_here(game, use_text=True):
        control.log("At the red cannon - firing")
        return
    # stopped just short: a couple more steps to the right, a little at a time
    extra = cfg["cannon_extra_tiles"]
    step = 0.5
    done = 0.0
    while done < extra:
        control.hold("d", step * tile)
        done += step
        control.sleep(0.25)
        if _cannon_here(game, use_text=False):
            control.log("At the red cannon - firing")
            control.sleep(0.25)
            return
    # still nothing: maybe we ran past it after all, so step back (Natro's overrun check)
    for _ in range(4):
        control.hold("a", 1.5 * tile)
        control.sleep(0.4)
        if _cannon_here(game, use_text=True):
            control.log("At the red cannon - firing")
            return
    _save_miss(game)
    raise CannonMissed()


class _FireWatch:
    """After pressing E on the cannon, check in the background (so the flight timing isn't
    delayed) whether the E prompt is still there, which means we didn't launch."""

    def __init__(self, game):
        import threading
        self.misfire = False
        self._t = threading.Thread(target=self._run, args=(game,), daemon=True)
        self._t.start()

    def _run(self, game):
        time.sleep(0.35)
        try:
            self.misfire = vision.cannon_visible(game)
        except Exception:
            pass


def _play_builtin(name, ops, cfg, announce=True):
    from .window import Game
    slot = cfg["hive_slot"]
    if not 1 <= slot <= 6:
        raise ValueError("Set your hive slot (1-6) so the built-in routes know where you start.")
    tile = 4 / cfg["move_speed"]  # Natro: 1 tile = 4 studs, move speed is studs per second
    if announce:
        control.log(f"Going to {name.replace('_', ' ')}" + (" by cannon" if ["cannon"] in ops else ""))
    game = None
    watch = None       # running right after E is pressed on the cannon
    clock = None       # after launch, waits are timed from the launch so key presses add no delay
    relaunch_at = None
    e_down_at = None
    tries = 0
    i = 0
    while i < len(ops):
        op = ops[i]
        kind = op[0]
        if watch is not None and watch.misfire and tries < 3:
            tries += 1
            control.release_all()
            control.log("Cannon didn't fire - pressing E again")
            watch = None
            i = e_down_at                        # back to the E press
            continue
        if kind == "ramp":           # from your hive over to the ramp (Natro's nm_gotoRamp)
            go_to_ramp(cfg, keep_right=i + 1 < len(ops) and ops[i + 1] == ["cannon"])
        elif kind == "cannon":
            game = Game()
            go_to_cannon(game, cfg)
        elif kind == "walk":
            control.hold(tuple(op[2]), op[1] * tile)
        elif kind in ("wait_tiles", "sleep"):
            secs = op[1] * tile if kind == "wait_tiles" else op[1]
            if clock is not None:
                clock += secs
                control.sleep(max(0.0, clock - time.monotonic()))
            else:
                control.sleep(secs)
        elif kind == "down":
            if game is not None and op[1] == "e" and e_down_at is None:
                e_down_at = i
            control.key_down(op[1])
        elif kind == "up":
            control.key_up(op[1])
            if game is not None and op[1] == "e" and relaunch_at in (None, i + 1):
                clock = time.monotonic()         # launched: time the flight from here
                relaunch_at = i + 1
                watch = _FireWatch(game)
        elif kind == "tap":
            control.tap(op[1], op[2], 0.02)
        i += 1
    if watch is not None:
        watch._t.join(timeout=1)
