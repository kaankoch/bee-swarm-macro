"""Token AI: spots tokens on screen, boxes and labels them, and walks onto the best one.

Each token is a small picture in templates/tokens/ (e.g. haste.png, haste_2.png),
added with the app's "Add token picture" button. Tokens are ranked by your priority
list: it always goes for the highest one on screen first, and never for skipped ones.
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


def ordered(cfg):
    """All tokens you have pictures for, in your priority order."""
    have = available_tokens()
    pri = [n for n in cfg["tokens"]["priority"] if n in have]
    return pri + [n for n in have if n not in pri]


def load_templates(names, search_scale):
    out = []
    for name in names:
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
    """Return [(name, x, y, score, w, h)] for every token found in img (BGR)."""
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
                hits.append((name, x + tw / 2, y + th / 2, float(res[y, x]), tw, th))
    # keep the best hit in each neighborhood
    hits.sort(key=lambda h: -h[3])
    kept = []
    for h in hits:
        if all((h[1] - k[1]) ** 2 + (h[2] - k[2]) ** 2 > (0.6 * max(k[4], k[5])) ** 2 for k in kept):
            kept.append(h)
    return kept


def pick(hits, rank, player_xy, frac):
    """Best target: highest priority first, then the closest one."""
    px, py = player_xy

    def key(h):
        fx, fy = frac(h)
        return rank[h[0]], (fx - px) ** 2 + (fy - py) ** 2
    good = [h for h in hits if h[0] in rank]
    return min(good, key=key) if good else None


class TokenHunter:
    def __init__(self, cfg, show=None):
        t = cfg["tokens"]
        self.cfg = cfg
        self.show = show if t.get("show_boxes", True) else None   # callback that draws boxes
        self.scale = t["search_scale"]
        self.threshold = t["threshold"]
        self.max_moves = t["max_moves"]
        names = ordered(cfg)
        skip = set(t["skip"])
        self.rank = {n: i for i, n in enumerate(n for n in names if n not in skip)}
        self.templates = load_templates(names, self.scale)
        self.step_scale = t["move_scale"] * 28 / cfg["move_speed"]

    def _look(self, game):
        region = self.cfg["regions"]["ground"]
        img = game.grab(region)
        img = cv2.resize(img, None, fx=self.scale, fy=self.scale, interpolation=cv2.INTER_AREA)
        return img, region

    def _draw(self, game, hits, target, region):
        if not self.show:
            return
        x0, y0, w0, h0 = game.rect
        x1, y1, x2, y2 = region
        sx = 1 / self.scale  # the search image was shrunk by self.scale
        boxes = []
        for h in hits:
            cx = x0 + x1 * w0 + h[1] * sx
            cy = y0 + y1 * h0 + h[2] * sx
            hw, hh = h[4] * sx / 2, h[5] * sx / 2
            kind = "target" if h is target else ("skip" if h[0] not in self.rank else "seen")
            boxes.append((cx - hw, cy - hh, cx + hw, cy + hh, h[0], kind))
        self.show(boxes)

    def hunt(self, game):
        """Walk onto wanted tokens nearby. Returns (x, y) seconds walked, so the
        caller can walk back to where it was."""
        ox = oy = 0.0
        if not self.templates:
            return ox, oy
        px, py = self.cfg["points"]["player"]
        for _ in range(self.max_moves):
            img, region = self._look(game)
            x1, y1, x2, y2 = region
            h, w = img.shape[:2]
            hits = find(img, self.templates, self.threshold)

            def frac(hit):  # token position as a fraction of the whole game window
                return x1 + hit[1] / w * (x2 - x1), y1 + hit[2] / h * (y2 - y1)

            best = pick(hits, self.rank, (px, py), frac)
            self._draw(game, hits, best, region)
            if not best:
                break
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
            sec = max(0.1, min(1.0, (dx * dx + dy * dy) ** 0.5 * self.step_scale))
            control.log(f"Token AI: going for {best[0]}")
            control.hold(tuple(keys), sec)
            ox += sec * (("d" in keys) - ("a" in keys))
            oy += sec * (("w" in keys) - ("s" in keys))
        if self.show:
            self.show([])
        return ox, oy


def walk_back(ox, oy):
    """Undo the walking the token hunter did."""
    if abs(ox) > 0.05:
        control.hold("a" if ox > 0 else "d", abs(ox))
    if abs(oy) > 0.05:
        control.hold("s" if oy > 0 else "w", abs(oy))
