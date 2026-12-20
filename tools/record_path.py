"""Record a walking route by playing it yourself.

    .venv\\Scripts\\python tools\\record_path.py "sunflower"
    .venv\\Scripts\\python tools\\record_path.py "quest_black_bear"
    .venv\\Scripts\\python tools\\record_path.py "sunflower" --slot 3

1. Click into Roblox and press F6. Your character resets to the hive first.
2. Walk to the spot with WASD / space (jump) / shift / , and . (turn camera).
   Don't use the mouse - mouse moves aren't recorded.
3. Press F7 when you're standing where you want to be. Saved to paths/.
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import keyboard  # noqa: E402

from bssmacro import actions, config, control, paths  # noqa: E402
from bssmacro.window import Game  # noqa: E402

KEYS = {"w", "a", "s", "d", "space", "shift", ",", ".", "e", "i", "o", "page up", "page down", "left shift", "right shift"}
# pydirectinput spells a few keys differently from the keyboard library
RENAME = {"page up": "pageup", "page down": "pagedown", "left shift": "shift", "right shift": "shift"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name", help='field name like "sunflower", or quest_black_bear, or hive_nudge')
    ap.add_argument("--slot", type=int, default=0, help="hive slot this route starts from (0 = any)")
    ap.add_argument("--no-reset", action="store_true", help="don't reset the character first")
    a = ap.parse_args()

    cfg = config.load()
    game = Game()
    print(f"Recording '{a.name}'. Click into Roblox, then press F6 to start.")
    keyboard.wait("f6")
    if not a.no_reset:
        print("Resetting your character...")
        actions.reset_character(game, {**cfg, "hive_slot": a.slot}, nudge=a.name != "hive_nudge")
    print("GO! Walk the route now. Press F7 when you arrive.")

    events, held = [], set()
    start = time.monotonic()

    def on_key(e):
        k = (e.name or "").lower()
        if k not in KEYS:
            return
        k = RENAME.get(k, k)
        t = round(time.monotonic() - start, 3)
        if e.event_type == "down" and k not in held:
            held.add(k)
            events.append([t, "down", k])
        elif e.event_type == "up" and k in held:
            held.discard(k)
            events.append([t, "up", k])

    keyboard.hook(on_key)
    keyboard.wait("f7")
    keyboard.unhook_all()
    t = round(time.monotonic() - start, 3)
    for k in held:
        events.append([t, "up", k])
    control.release_all()
    f = paths.save(a.name, events, a.slot)
    print(f"Saved {len(events)} key events ({t:.1f}s) to {f}")


if __name__ == "__main__":
    main()
