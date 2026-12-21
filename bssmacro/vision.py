"""Small screen checks ported from Natro Macro (GPL-3.0): the red cannon prompt,
the Supreme Saturator (for staying centred in a field) and an empty health bar (death)."""
from pathlib import Path

import cv2
import numpy as np

ASSETS = Path(__file__).parent / "assets"
_cache = {}


def _img(name):
    """(colour image, mask). Natro's pictures use see-through pixels for 'anything goes here'."""
    if name not in _cache:
        img = cv2.imdecode(np.fromfile(str(ASSETS / name), np.uint8), cv2.IMREAD_UNCHANGED)
        if img is not None and img.ndim == 3 and img.shape[2] == 4:
            mask = img[..., 3] > 0
            img = img[..., :3]
        elif img is not None:
            mask = np.ones(img.shape[:2], bool)
        else:
            mask = None
        _cache[name] = (img, mask)
    return _cache[name]


def find(haystack, name, variation=2):
    """Like AutoHotkey's ImageSearch *variation: every visible pixel of the picture must be
    within `variation` on each colour channel. Returns the (x, y) centre or None."""
    tpl, mask = _img(name)
    if tpl is None or haystack.shape[0] < tpl.shape[0] or haystack.shape[1] < tpl.shape[1]:
        return None
    m3 = np.repeat(mask[..., None], 3, axis=2).astype(np.float32)
    res = cv2.matchTemplate(haystack.astype(np.float32), tpl.astype(np.float32), cv2.TM_SQDIFF, mask=m3)
    res = np.nan_to_num(res, nan=np.inf, posinf=np.inf)
    th, tw = tpl.shape[:2]
    # check the best few spots exactly
    flat = np.argsort(res, axis=None)[:5]
    for idx in flat:
        y, x = np.unravel_index(idx, res.shape)
        patch = haystack[y:y + th, x:x + tw].astype(np.int16)
        diff = np.abs(patch - tpl.astype(np.int16)).max(axis=2)
        if diff[mask].max() <= variation:
            return int(x) + tw // 2, int(y) + th // 2
    return None


def prompt_strip(game):
    """Top middle of the screen where Bee Swarm shows the 'E' prompt. Natro looks 125 px
    below Roblox's top bar; the bar's height differs between setups, so look 250 px down."""
    x, y, w, h = game.rect
    region = [max(0, (w / 2 - 200) / w), 0, min(1, (w / 2 + 200) / w), min(1, 250 / h)]
    return game.grab(region)


def cannon_visible(game, img=None):
    """The red cannon's 'E' prompt: Natro's cannon picture, or the white E-prompt bar."""
    img = prompt_strip(game) if img is None else img
    return find(img, "redcannon.png") is not None or find(img, "e_button.png", 6) is not None


def cannon_text(img):
    """Backup check: read the prompt's words."""
    from . import ocr
    text = " ".join(ocr.read_lines(img)).lower()
    return "cannon" in text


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


def you_died(game):
    """Natro's death check: the 'You Died' message in the bottom-right quarter of the screen."""
    return find(game.grab([0.5, 0.5, 1, 1]), "died.png", variation=50) is not None
