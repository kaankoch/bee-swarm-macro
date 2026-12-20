"""Walking routes (hive -> field, hive -> quest giver).

Two kinds:
- Built-in routes from Natro Macro (natro_routes.json), measured in tiles and timed
  with your move speed and hive slot.
- Routes you record yourself in the app (paths/*.json). A recorded route wins over
  the built-in one with the same name.
"""
import json
import time
from pathlib import Path

from . import control
from .config import PATHS_DIR

NATRO = json.loads((Path(__file__).parent / "natro_routes.json").read_text(encoding="utf-8"))


def _slug(name):
    return name.replace(" ", "_").lower()


def path_file(name, slot=0):
    if slot:
        slotted = PATHS_DIR / f"slot{slot}" / f"{_slug(name)}.json"
        if slotted.exists():
            return slotted
    return PATHS_DIR / f"{_slug(name)}.json"


def builtin(name):
    return NATRO.get(name.replace("_", " ").lower()) or NATRO.get(_slug(name))


def exists(name, slot=0):
    return path_file(name, slot).exists() or builtin(name) is not None


def available():
    recorded = {p.stem.replace("_", " ") for p in PATHS_DIR.rglob("*.json")}
    return sorted(recorded | {n.replace("_", " ") for n in NATRO})


def save(name, events, slot=0):
    folder = PATHS_DIR / f"slot{slot}" if slot else PATHS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{_slug(name)}.json"
    f.write_text(json.dumps({"name": name, "events": events}, indent=1), encoding="utf-8")
    return f


def play(name, cfg):
    f = path_file(name, cfg["hive_slot"])
    try:
        if f.exists():
            _play_recorded(name, f)
        elif builtin(name) is not None:
            _play_builtin(name, builtin(name), cfg)
        else:
            raise FileNotFoundError(f"No route for '{name}'. Record one with the Record button.")
    finally:
        control.release_all()


def _play_recorded(name, f):
    events = json.loads(f.read_text(encoding="utf-8"))["events"]
    control.log(f"Walking your recorded route '{name}'")
    start = time.monotonic()
    for t, action, key in events:
        control.sleep(t - (time.monotonic() - start))
        (control.key_down if action == "down" else control.key_up)(key)


def _play_builtin(name, ops, cfg):
    slot = cfg["hive_slot"]
    if not 1 <= slot <= 6:
        raise ValueError("Set your hive slot (1-6) so the built-in routes know where you start.")
    tile = 4 / cfg["move_speed"]  # Natro: 1 tile = 4 studs, move speed is studs per second
    control.log(f"Walking to {name.replace('_', ' ')}")
    for op in ops:
        kind = op[0]
        if kind == "ramp":           # from your hive over to the ramp (Natro's nm_gotoRamp)
            control.hold("w", 5 * tile)
            control.hold("d", (9.2 * slot - 4) * tile)
        elif kind == "walk":
            control.hold(tuple(op[2]), op[1] * tile)
        elif kind == "wait_tiles":   # keep walking with the keys already held
            control.sleep(op[1] * tile)
        elif kind == "sleep":
            control.sleep(op[1])
        elif kind == "down":
            control.key_down(op[1])
        elif kind == "up":
            control.key_up(op[1])
        elif kind == "tap":
            control.tap(op[1], op[2], 0.03)
