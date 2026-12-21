"""Small screen checks ported from Natro Macro (GPL-3.0): the red cannon prompt,
the Supreme Saturator (for staying centred in a field) and an empty health bar (death)."""
from pathlib import Path

import cv2
import numpy as np

ASSETS = Path(__file__).parent / "assets"
_cache = {}


def _img(name):
    if name not in _cache:
        _cache[name] = cv2.imdecode(np.fromfile(str(ASSETS / name), np.uint8), cv2.IMREAD_COLOR)
    return _cache[name]


def find(haystack, name, variation=2):
    """Find an exact-pixel image (each colour channel within `variation`). Returns (x, y) centre or None."""
    tpl = _img(name)
    if tpl is None or haystack.shape[0] < tpl.shape[0] or haystack.shape[1] < tpl.shape[1]:
        return None
    res = cv2.matchTemplate(haystack.astype(np.float32), tpl.astype(np.float32), cv2.TM_SQDIFF)
    min_val, _, loc, _ = cv2.minMaxLoc(res)
    # every pixel within `variation` on every channel -> average squared error is small
    if min_val / tpl.size <= variation ** 2:
        return loc[0] + tpl.shape[1] // 2, loc[1] + tpl.shape[0] // 2
    return None


def cannon_visible(game):
    """The red cannon's 'E' prompt, in the top middle of the screen."""
    x, y, w, h = game.rect
    region = [max(0, (w / 2 - 200) / w), 0, min(1, (w / 2 + 200) / w), min(1, 125 / h)]
    return find(game.grab(region), "redcannon.png") is not None


def saturator_offset(game):
    """Where the Supreme Saturator is compared to the middle of the screen, as fractions
    (-0.5..0.5), or None if it isn't visible."""
    x, y, w, h = game.rect
    img = game.grab([0, min(0.5, 75 / h), 1, 1])
    for name in ("saturator.png", "saturatorWS.png"):
        hit = find(img, name, variation=6)
        if hit:
            fx = hit[0] / w - 0.5
            fy = (hit[1] + 75) / h - 0.5
            return fx, fy
    return None


def health_empty(game):
    """Natro's death check: the pixel in the health bar turns plain grey when you're dead."""
    x, y, w, h = game.rect
    if w < 120 or h < 50:
        return False
    px = game.grab([(w - 75) / w, 36 / h, (w - 74) / w, 37 / h])[0, 0]
    return all(0x4D <= int(c) <= 0x83 for c in px)
