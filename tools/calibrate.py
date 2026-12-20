"""Tell the macro where things are on YOUR screen. Run once (again if you change window size).

    .venv\\Scripts\\python tools\\calibrate.py

For each item, move your mouse to the spot in Roblox and press F8.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import keyboard  # noqa: E402

from bssmacro import actions, config, ocr  # noqa: E402
from bssmacro.window import Game, cursor_pos  # noqa: E402


def point(game, what):
    print(f"  -> hover over {what} and press F8")
    keyboard.wait("f8")
    fx, fy = game.to_fraction(*cursor_pos())
    print(f"     got ({fx:.3f}, {fy:.3f})")
    return [round(fx, 4), round(fy, 4)]


def region(game, what):
    print(f"{what}:")
    a = point(game, "the TOP-LEFT corner")
    b = point(game, "the BOTTOM-RIGHT corner")
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]


def main():
    cfg = config.load()
    game = Game()
    print("Calibration. Keep Roblox in the same size you'll macro in.\n")

    cfg["regions"]["backpack"] = region(game, "1) The pollen/backpack numbers at the top (like 12,345/50,000)")
    pct = actions.backpack_percent(game, cfg)
    text = " ".join(ocr.read_lines(game.grab(cfg["regions"]["backpack"])))
    print(f"   I read: '{text}' = {pct if pct is None else round(pct, 1)}% full\n")

    print("2) Your character (stand still in a field):")
    cfg["points"]["player"] = point(game, "your character's body")

    print("\n3) The quest log button (top-left menu icon that opens Quests):")
    cfg["points"]["quest_button"] = point(game, "the quest button")
    print("   Now click it yourself so the quest log is open.")
    cfg["regions"]["quest_panel"] = region(game, "4) The quest text area")
    lines = ocr.read_lines(game.grab(cfg["regions"]["quest_panel"]))
    print("   I read:", " | ".join(lines) or "(nothing - try a bigger box)")

    print("\n5) Where to click to skip through NPC talking (the dialog box):")
    cfg["points"]["dialog"] = point(game, "the NPC dialog box")

    config.save(cfg)
    print("\nSaved to config.json. All done!")


if __name__ == "__main__":
    main()
