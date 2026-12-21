"""Mob timers and kill runs.

Every field's mobs respawn on their own timer after you kill them. The macro saves
when it last cleared each field (mob_timers.json, next to the app) so it knows when
they are back, even after you close it.
"""
import json
import time

from . import actions, control, paths
from .config import ROOT
from .gamedata import FIGHT_SECONDS, MOBS

TIMERS = ROOT / "mob_timers.json"


def _load():
    try:
        return json.loads(TIMERS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(t):
    TIMERS.write_text(json.dumps(t, indent=1), encoding="utf-8")


def respawn_seconds(mob, cfg):
    return MOBS[mob]["respawn"] * (1 - cfg["mobs"]["respawn_reduction"] / 100)


def time_left(mob, field, cfg, now=None):
    """Seconds until this mob is back in this field (0 = it's there now)."""
    now = time.time() if now is None else now
    last = _load().get(f"{mob}|{field}", 0)
    return max(0.0, last + respawn_seconds(mob, cfg) - now)


def mark_killed(field, now=None):
    now = time.time() if now is None else now
    t = _load()
    for mob, info in MOBS.items():
        if field in info["fields"]:
            t[f"{mob}|{field}"] = now
    _save(t)


def best_field(mob, cfg):
    """The ready field with the most of this mob, or None."""
    ready = [(n, f) for f, n in MOBS[mob]["fields"].items()
             if time_left(mob, f, cfg) == 0 and paths.exists(f, cfg["hive_slot"])]
    return max(ready)[1] if ready else None


def wanted(cfg, quest_mobs=()):
    """Mobs to hunt now: ones a quest needs, plus ones ticked in the Mobs tab."""
    hunt = set(quest_mobs)
    if cfg["mobs"]["enabled"]:
        hunt |= {m for m, on in cfg["mobs"]["hunt"].items() if on}
    return [m for m in MOBS if m in hunt]


def kill_run(game, cfg, field):
    mobs_here = [m for m, i in MOBS.items() if field in i["fields"]]
    fight = max(FIGHT_SECONDS[m] for m in mobs_here)
    control.log(f"Hunting {', '.join(mobs_here)} in {field}")
    actions.reset_character(game, cfg)
    paths.play(field, cfg)
    tile = 4 / cfg["move_speed"]
    x, y, w, h = game.rect
    control.tool_down(x + min(350, w * 0.3), y + min(100, h * 0.15))   # swing your collector too
    end = time.monotonic() + fight
    # keep moving in a small square so you dodge while your bees fight
    while time.monotonic() < end:
        for k in ("w", "d", "s", "a"):
            control.hold(k, 2 * tile)
    # sweep the area for loot
    for _ in range(3):
        control.hold("w", 8 * tile)
        control.hold("a", 1.5 * tile)
        control.hold("s", 8 * tile)
        control.hold("a", 1.5 * tile)
    control.hold("d", 9 * tile)
    mark_killed(field)


def status(cfg):
    """Lines like 'spider in spider: ready' for the app."""
    out = []
    for mob, info in MOBS.items():
        for f in info["fields"]:
            left = time_left(mob, f, cfg)
            out.append((mob, f, left))
    return out
