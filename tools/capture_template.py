"""Teach the token AI what a token looks like.

    .venv\\Scripts\\python tools\\capture_template.py haste

Stand in a field next to the token. You get 3 seconds to click into Roblox, then a
screenshot pops up: drag a tight box around the token and press ENTER (C = cancel).
Capture each token 2-3 times from different spots for better results.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2  # noqa: E402

from bssmacro.config import TOKENS_DIR  # noqa: E402
from bssmacro.window import Game  # noqa: E402


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    name = sys.argv[1].strip().lower().replace(" ", "_")
    game = Game()
    for i in (3, 2, 1):
        print(f"Screenshot in {i}...")
        time.sleep(1)
    img = game.grab()
    box = cv2.selectROI("Drag a box around the token, ENTER = save, C = cancel", img, showCrosshair=False)
    cv2.destroyAllWindows()
    x, y, w, h = map(int, box)
    if w < 5 or h < 5:
        print("Cancelled.")
        return
    TOKENS_DIR.mkdir(parents=True, exist_ok=True)
    n = 1
    while (TOKENS_DIR / (f"{name}.png" if n == 1 else f"{name}_{n}.png")).exists():
        n += 1
    out = TOKENS_DIR / (f"{name}.png" if n == 1 else f"{name}_{n}.png")
    cv2.imencode(".png", img[y:y + h, x:x + w])[1].tofile(str(out))
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
