"""Token AI: spots the tokens you chose on screen and walks onto them.

Each token is a small picture in templates/tokens/ (e.g. haste.png, haste_2.png).
Capture them with tools/capture_template.py. The finder looks for them at several
sizes, picks the one closest to your character and steps toward it until it's gone.
"""
import re

import cv2
import numpy as np

from . import control
from .config import TOKENS_DIR

SCALES = (0.7, 0.85, 1.0, 1.15, 1.3)


def available_tokens():
    names = {re.sub(r"_\d+$", "", p.stem) for p in TOKENS_DIR.glob("*.png")}
    return sorted(names)


def load_templates(wanted, search_scale):
    out = []
    for name in wanted:
        for p in sorted(TOKENS_DIR.glob(f"{name}*.png")):
            if re.sub(r"_\d+$", "", p.stem) != name:
                continue
            img = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_COLOR)
            if img is None:
                continue
            img = cv2.resize(img, None, fx=search_scale, fy=search_scale, interpolation=cv2.INTER_AREA)
            out.append((name, img))
    return out


def find(img, templates, threshold):
    """Return [(name, x, y, score)] for every token found in img (BGR)."""
    hits = []
    for name, tpl in templates:
        for s in SCALES:
            t = cv2.resize(tpl, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR)
            th, tw = t.shape[:2]
            if th < 6 or tw < 6 or th > img.shape[0] or tw > img.shape[1]:
                continue
            res = cv2.matchTemplate(img, t, cv2.TM_CCOEFF_NORMED)
            ys, xs = np.where(res >= threshold)
            for x, y in zip(xs, ys):
                hits.append((name, x + tw / 2, y + th / 2, float(res[y, x]), max(tw, th)))
    # keep the best hit in each neighborhood
    hits.sort(key=lambda h: -h[3])
    kept = []
    for h in hits:
        if all((h[1] - k[1]) ** 2 + (h[2] - k[2]) ** 2 > (0.6 * k[4]) ** 2 for k in kept):
            kept.append(h)
    return [(n, x, y, sc) for n, x, y, sc, _ in kept]


class TokenHunter:
    def __init__(self, cfg):
        t = cfg["tokens"]
        self.cfg = cfg
        self.scale = t["search_scale"]
        self.threshold = t["threshold"]
        self.move_scale = t["move_scale"]
        self.max_moves = t["max_moves"]
        self.templates = load_templates(t["wanted"], self.scale)
        if t["wanted"] and not self.templates:
            control.log("Token AI: no pictures found for the tokens you picked. "
                        "Capture some with tools/capture_template.py")

    def _look(self, game):
        region = self.cfg["regions"]["ground"]
        img = game.grab(region)
        img = cv2.resize(img, None, fx=self.scale, fy=self.scale, interpolation=cv2.INTER_AREA)
        return img, region

    def hunt(self, game):
        """Walk onto nearby wanted tokens. Returns (x, y) seconds walked, so the
        caller can walk back to the middle of the field."""
        ox = oy = 0.0
        if not self.templates:
            return ox, oy
        px, py = self.cfg["points"]["player"]
        for _ in range(self.max_moves):
            img, (x1, y1, x2, y2) = self._look(game)
            hits = find(img, self.templates, self.threshold)
            if not hits:
                break
            h, w = img.shape[:2]

            def frac(hit):  # token position as a fraction of the whole game window
                return x1 + hit[1] / w * (x2 - x1), y1 + hit[2] / h * (y2 - y1)

            best = min(hits, key=lambda hit: (frac(hit)[0] - px) ** 2 + (frac(hit)[1] - py) ** 2)
            tx, ty = frac(best)
            dx, dy = tx - px, py - ty     # dy > 0 means the token is ahead of you
            if abs(dx) < 0.025 and abs(dy) < 0.025:
                break
            keys = []
            if dy > 0.025:
                keys.append("w")
            elif dy < -0.025:
                keys.append("s")
            if dx > 0.025:
                keys.append("d")
            elif dx < -0.025:
                keys.append("a")
            dist = (dx * dx + dy * dy) ** 0.5
            sec = max(0.1, min(1.0, dist * self.move_scale))
            control.log(f"Token AI: going for {best[0]} ({best[3]:.2f} match)")
            control.hold(tuple(keys), sec)
            ox += sec * (("d" in keys) - ("a" in keys))
            oy += sec * (("w" in keys) - ("s" in keys))
        return ox, oy


def walk_back(ox, oy):
    """Undo the walking the token hunter did."""
    if abs(ox) > 0.05:
        control.hold("a" if ox > 0 else "d", abs(ox))
    if abs(oy) > 0.05:
        control.hold("s" if oy > 0 else "w", abs(oy))
