"""Gathering: runs a Natro pattern non-stop while holding MB1, grabs tokens without
losing its place, and always comes back to the exact start spot before the next loop.

- Movement never waits for the screen. Token spotting, the backpack check and the death
  check run in a background thread, so blur, menus or lag never freeze the pattern.
- Every step is tracked (dead reckoning). Token detours are walked back in reverse, and
  at the end of each loop any leftover distance is walked back, so each loop starts
  where the first one did.
- With a Supreme Saturator it also re-centres on it after each loop (Natro's drift check).
"""
import threading
import time

from . import actions, control, vision
from .natro_patterns import PATTERNS
from .tokens import TokenHunter

VEC = {"w": (0, 1), "s": (0, -1), "a": (-1, 0), "d": (1, 0)}


class Died(Exception):
    """The character died (not a reset we did)."""


def key_map(cam_spot, invert_fb=None, invert_lr=None):
    """Natro patterns use 'towards corner' keys. Point them at the corner you start in."""
    fb = ("Lower" in cam_spot) if invert_fb is None else invert_fb
    lr = ("Right" in cam_spot) if invert_lr is None else invert_lr
    return {"@TCFBKey": "s" if fb else "w", "@AFCFBKey": "w" if fb else "s",
            "@TCLRKey": "d" if lr else "a", "@AFCLRKey": "a" if lr else "d"}


def build(pattern, size, reps, keymap, facingcorner=0):
    ops = []
    for op in PATTERNS[pattern](size, reps, facingcorner, []):
        if op[0] in ("down", "up", "tap"):
            op = (op[0], keymap.get(op[1], op[1])) + tuple(op[2:])
        ops.append(op)
    return ops


def velocity(keys):
    dx = sum(VEC[k][0] for k in keys if k in VEC)
    dy = sum(VEC[k][1] for k in keys if k in VEC)
    m = (dx * dx + dy * dy) ** 0.5
    return (dx / m, dy / m) if m else (0.0, 0.0)


def keys_for(dx, dy):
    keys = []
    if dy > 0.3:
        keys.append("w")
    elif dy < -0.3:
        keys.append("s")
    if dx > 0.3:
        keys.append("d")
    elif dx < -0.3:
        keys.append("a")
    return keys


class Watcher(threading.Thread):
    """Background eyes: token spotting, backpack %, death. Never blocks movement."""

    def __init__(self, game, cfg, hunter):
        super().__init__(daemon=True)
        self.game, self.cfg, self.hunter = game, cfg, hunter
        self.alive = True
        self.token = None          # (name, dx, dy, time): best token now, dy > 0 = ahead of you
        self.backpack = None
        self.dead = False
        self.lock = threading.Lock()

    def run(self):
        next_pack = 0
        dead_hits = 0
        while self.alive and not control.stopped():
            try:
                if self.hunter:
                    t = self.hunter.best(self.game)
                    with self.lock:
                        self.token = (*t, time.monotonic()) if t else None
                if time.monotonic() >= next_pack:
                    next_pack = time.monotonic() + self.cfg["backpack_check_seconds"]
                    self.backpack = actions.backpack_percent(self.game, self.cfg)
                # ignore the first 20 s after one of our own resets (like Natro)
                if time.monotonic() - actions.LAST_RESET[0] > 20 and vision.you_died(self.game):
                    dead_hits += 1
                else:
                    dead_hits = 0
                if dead_hits >= 2:
                    self.dead = True
            except Exception:
                pass  # a bad frame (blur, loading) must never stop gathering
            time.sleep(0.15)

    def peek(self, newer_than=0.0):
        with self.lock:
            t = self.token
        return t if t and t[3] > newer_than else None


class Gatherer:
    def __init__(self, game, cfg, fs, cam_spot):
        self.game, self.cfg = game, cfg
        self.tile = 4 / cfg["move_speed"]
        km = key_map(cam_spot, fs.get("invert_fb"), fs.get("invert_lr"))
        self.ops = build(fs["pattern"], fs["size"], fs["width"], km, fs.get("facingcorner", 0))
        self.pattern = fs["pattern"]
        self.saturator = cfg["sprinkler"]["type"] == "The Supreme Saturator"
        self.x = self.y = 0.0     # where we are compared to the start spot, in tiles
        hunter = TokenHunter(cfg, cfg.get("_show_tokens")) if cfg["tokens"]["enabled"] else None
        self.watch = Watcher(game, cfg, hunter if hunter and hunter.templates else None)

    # --- moving while keeping track of where we are ---
    def _walk(self, tiles):
        vx, vy = velocity(control.held())
        end = time.monotonic() + tiles * self.tile
        while True:
            left = end - time.monotonic()
            if left <= 0:
                break
            if self.watch.dead:
                raise Died()
            control.sleep(min(left, 0.05))
        self.x += vx * tiles
        self.y += vy * tiles

    def _go(self, dx, dy):
        """Walk a straight line of (dx, dy) tiles (diagonals allowed)."""
        dist = (dx * dx + dy * dy) ** 0.5
        if dist < 0.2:
            return
        keys = keys_for(dx / dist, dy / dist)
        before = control.held()
        control.set_keys(keys)
        vx, vy = velocity(keys)
        # walk long enough to cover the bigger part of the move along this direction
        along = dx * vx + dy * vy
        self._walk(max(0.0, along))
        control.set_keys(before)
        rx, ry = dx - vx * along, dy - vy * along
        if (rx * rx + ry * ry) ** 0.5 > 0.3:
            self._go(rx, ry)

    def _token_detour(self):
        """Steer onto the best token while watching it, then walk straight back."""
        t = self.watch.peek()
        if not t:
            return
        name = t[0]
        control.log(f"Token AI: grabbing {name}")
        held = control.held()
        sx, sy = self.x, self.y
        limit = time.monotonic() + self.cfg["tokens"]["max_tiles"] * self.tile
        seen = time.monotonic()
        while time.monotonic() < limit:
            t = self.watch.peek()
            if t and t[0] == name:
                seen = time.monotonic()
                if abs(t[1]) < 0.025 and abs(t[2]) < 0.025:
                    break
                keys = keys_for(t[1] * 10, t[2] * 10)
            elif time.monotonic() - seen > 0.6:
                break                       # gone: we picked it up (or it vanished)
            control.set_keys(keys)
            vx, vy = velocity(keys)
            t0 = time.monotonic()
            control.sleep(0.05)
            dt = time.monotonic() - t0
            self.x += vx * dt / self.tile
            self.y += vy * dt / self.tile
        self._go(sx - self.x, sy - self.y)     # straight back to where the pattern was
        control.set_keys(held)

    def _recentre(self):
        if self.saturator:
            for _ in range(3):
                off = vision.saturator_offset(self.game)
                if not off or (abs(off[0]) < 0.03 and abs(off[1]) < 0.03):
                    break
                self._go(off[0] * self.cfg["tokens"]["screen_tiles"], -off[1] * self.cfg["tokens"]["screen_tiles"])
        # undo whatever the pattern itself didn't close
        self._go(-self.x, -self.y)
        self.x = self.y = 0.0

    def run(self, minutes, until_percent):
        x, y, w, h = self.game.rect
        control.tool_down(x + min(350, w * 0.3), y + min(100, h * 0.15))
        self.watch.start()
        end = time.monotonic() + minutes * 60
        try:
            while time.monotonic() < end:
                for op in self.ops:
                    kind = op[0]
                    if kind == "down":
                        control.key_down(op[1])
                    elif kind == "up":
                        control.key_up(op[1])
                    elif kind == "tap":
                        control.tap(op[1], op[2], 0.03)
                    elif kind == "walk":
                        self._walk(op[1])
                        self._token_detour()
                    elif kind == "sleep":
                        end_s = time.monotonic() + op[1]
                        while time.monotonic() < end_s:
                            self._token_detour()
                            control.sleep(0.1)
                control.set_keys(())
                self._recentre()
                pct = self.watch.backpack
                if pct is not None and pct >= until_percent:
                    control.log(f"Backpack {pct:.0f}% full")
                    return "full"
            control.log("Gather time is up")
            return "time"
        finally:
            self.watch.alive = False
            control.release_all()
