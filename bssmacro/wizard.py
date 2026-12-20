"""One-time setup steps, run from the app's buttons: calibrate the screen, record routes."""
import time

import keyboard

from . import actions, config, control, ocr, paths
from .window import cursor_pos

# Keys recorded while you walk a route (keyboard-library name -> game key)
ROUTE_KEYS = {"w": "w", "a": "a", "s": "s", "d": "d", "space": "space", "shift": "shift",
              "left shift": "shift", "right shift": "shift", ",": ",", ".": ".",
              "e": "e", "i": "i", "o": "o", "page up": "pageup", "page down": "pagedown"}


def _point(game, what, say):
    say(f"   Hover your mouse over {what}, then press F8")
    keyboard.wait("f8")
    fx, fy = game.to_fraction(*cursor_pos())
    return [round(fx, 4), round(fy, 4)]


def _region(game, what, say):
    say(what)
    a = _point(game, "its TOP-LEFT corner", say)
    b = _point(game, "its BOTTOM-RIGHT corner", say)
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]


def calibrate(game, cfg, say):
    say("CALIBRATION - keep Roblox the same size you'll macro in.")
    cfg["regions"]["backpack"] = _region(
        game, "Step 1/5: the pollen numbers at the top of the screen (like 12,345/50,000).", say)
    text = " ".join(ocr.read_lines(game.grab(cfg["regions"]["backpack"])))
    pct = actions.parse_backpack(text)
    say(f"   I read '{text}'" + (f" = {pct:.0f}% full. Good!" if pct is not None
                                 else " - that's not right, press Calibrate again later."))

    say("Step 2/5: stand still in a field.")
    cfg["points"]["player"] = _point(game, "your character", say)

    say("Step 3/5: the Quests button (top-left menu).")
    cfg["points"]["quest_button"] = _point(game, "the Quests button", say)

    cfg["regions"]["quest_panel"] = _region(
        game, "Step 4/5: click the Quests button so your quest is showing. Now box the quest text.", say)
    lines = ocr.read_lines(game.grab(cfg["regions"]["quest_panel"]))
    say("   I read: " + (" | ".join(lines)[:150] or "(nothing - make the box bigger next time)"))

    say("Step 5/5: talk to a bear so the speech box shows (or skip with any spot near the bottom).")
    cfg["points"]["dialog"] = _point(game, "the speech box", say)

    config.save(cfg)
    say("Calibration saved!")


def record_route(game, cfg, name, slot, say):
    say(f"RECORD ROUTE '{name}': click into Roblox and press F6 to start.")
    keyboard.wait("f6")
    say("   Resetting your character...")
    actions.reset_character(game, {**cfg, "hive_slot": slot}, nudge=name != "hive_nudge")
    say("   GO! Walk there using only the keyboard (WASD, Space, Shift, , and . to turn). "
        "Press F7 when you arrive.")
    events, held = [], set()
    start = time.monotonic()

    def on_key(e):
        k = ROUTE_KEYS.get((e.name or "").lower())
        if not k:
            return
        t = round(time.monotonic() - start, 3)
        if e.event_type == "down" and k not in held:
            held.add(k)
            events.append([t, "down", k])
        elif e.event_type == "up" and k in held:
            held.discard(k)
            events.append([t, "up", k])

    hook = keyboard.hook(on_key)
    try:
        keyboard.wait("f7")
    finally:
        keyboard.unhook(hook)
    t = round(time.monotonic() - start, 3)
    events += [[t, "up", k] for k in held]
    control.release_all()
    paths.save(name, events, slot)
    say(f"   Saved route '{name}' ({t:.0f} seconds).")
