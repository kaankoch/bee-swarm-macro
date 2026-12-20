"""Recorded walking routes (hive -> field, hive -> quest giver).

A route is a list of key presses with timings, recorded with tools/record_path.py
and replayed here exactly as you played it.
"""
import json
import time

from . import control
from .config import PATHS_DIR


def path_file(name, slot=0):
    name = name.replace(" ", "_").lower()
    if slot:
        slotted = PATHS_DIR / f"slot{slot}" / f"{name}.json"
        if slotted.exists():
            return slotted
    return PATHS_DIR / f"{name}.json"


def exists(name, slot=0):
    return path_file(name, slot).exists()


def available():
    return sorted({p.stem.replace("_", " ") for p in PATHS_DIR.rglob("*.json")})


def save(name, events, slot=0):
    folder = PATHS_DIR / f"slot{slot}" if slot else PATHS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{name.replace(' ', '_').lower()}.json"
    f.write_text(json.dumps({"name": name, "events": events}, indent=1), encoding="utf-8")
    return f


def play(name, slot=0):
    f = path_file(name, slot)
    if not f.exists():
        raise FileNotFoundError(
            f"No recorded path '{name}'. Record it with: tools\\record_path.py \"{name}\"")
    events = json.loads(f.read_text(encoding="utf-8"))["events"]
    control.log(f"Walking path '{name}' ({len(events)} key events)")
    start = time.monotonic()
    try:
        for t, action, key in events:
            control.sleep(t - (time.monotonic() - start))
            if action == "down":
                control.key_down(key)
            else:
                control.key_up(key)
    finally:
        control.release_all()
