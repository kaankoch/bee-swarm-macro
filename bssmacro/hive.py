"""Coming home without resetting, making honey, and emptying the hive balloon.
Ported from Natro Macro (GPL-3.0): the wf-*.ahk walk-home routes, nm_findHiveSlot and nm_convert.
"""
import time

from . import actions, control, paths, vision


def _top(game):
    """Top-middle strip where Bee Swarm shows the E prompt (400 x 125 px)."""
    x, y, w, h = game.rect
    return game.grab([max(0, (w / 2 - 200) / w), 0, min(1, (w / 2 + 200) / w), min(1, 125 / h)])


def make_honey_prompt(game):
    return vision.find(_top(game), "makehoney.png", 2) is not None


def at_hive(game):
    img = _top(game)
    return vision.find(img, "makehoney.png", 2) is not None or vision.find(img, "collectpollen.png", 2) is not None


def e_prompt(game):
    return vision.find(_top(game), "e_button.png", 6) is not None


def balloon_empty(game):
    """Natro's check: the small blue 'hive balloon' bar shows once the balloon is empty."""
    return vision.find(game.grab([0.5, 0.45, 1, 1]), "hiveballoon.png", 40) is not None


def find_hive_slot(game, cfg):
    """After a walk-home route (ends by the ramp): walk along the hives until your hive's
    prompt shows, then make sure we didn't walk past it."""
    if at_hive(game):
        return True
    tile = 4 / cfg["move_speed"]
    found = False
    control.key_down("a")
    try:
        end = time.monotonic() + 15
        while time.monotonic() < end:
            if at_hive(game):
                found = True
                break
            control.sleep(0.02)
    finally:
        control.key_up("a")
    if not found:
        return False
    for _ in range(9):
        control.sleep(0.5)
        if at_hive(game):
            return True
        control.hold("d", 1.5 * tile)
    return False


def walk_home(game, cfg, field):
    """Walk from the field to your hive with Natro's route. True if we're at the hive."""
    route = paths.HOME.get(field)
    if not route:
        return False
    control.log(f"Walking home from {field}")
    paths.run_ops(field, route, cfg)
    if find_hive_slot(game, cfg):
        return True
    control.log("Couldn't find your hive after walking - resetting instead")
    return False


def balloon_due(cfg):
    h = cfg["hive"]
    mode = h["balloon"]
    if mode == "Always":
        return True
    if mode == "Every X minutes":
        return time.time() - h.get("last_balloon", 0) >= h["balloon_minutes"] * 60
    return False


def _press_make_honey(game):
    if make_honey_prompt(game):
        control.tap("e")


def convert(game, cfg):
    """We're standing on the hive: make honey, then the balloon if it's on, then wait a bit."""
    control.log("Making honey")
    _press_make_honey(game)
    start = time.monotonic()
    last_pct = None
    balloon_done = False
    while time.monotonic() - start < cfg["convert_timeout_seconds"]:
        control.sleep(1)
        _press_make_honey(game)                  # in case it stopped (bees busy, etc.)
        if balloon_empty(game):
            balloon_done = True
            break
        if int(time.monotonic() - start) % 4 == 0:
            pct = actions.backpack_percent(game, cfg)
            if pct is not None:
                last_pct = pct
                if pct <= 0.5:
                    break
        if not e_prompt(game):                   # walked/knocked off the hive
            break
    control.log(f"Backpack emptied ({'?' if last_pct is None else round(last_pct)}%)")

    if balloon_due(cfg) and not balloon_done and not balloon_empty(game):
        control.log("Converting your hive balloon")
        start = time.monotonic()
        while time.monotonic() - start < cfg["hive"]["balloon_timeout_seconds"]:
            control.sleep(1)
            _press_make_honey(game)
            if balloon_empty(game) or not e_prompt(game):
                break
        control.log(f"Balloon done ({int(time.monotonic() - start)} s)")
        cfg["hive"]["last_balloon"] = time.time()
    elif balloon_due(cfg):
        cfg["hive"]["last_balloon"] = time.time()

    wait = cfg["hive"]["wait_after_convert"]
    control.log(f"Waiting {wait:g} s, then back to gathering")
    control.sleep(wait)
