"""Quest reader: opens your quest log, reads it, and works out where to go."""
import re
from dataclasses import dataclass

from . import actions, control, ocr, paths
from .config import FIELDS

# longest names first so "pine tree" wins over "pine"
_FIELDS = sorted(FIELDS, key=len, reverse=True)
_COLORS = ("white", "red", "blue")
_STARTERS = r"(?=\b(?:collect|defeat|kill|use|feed|craft|gather|make|claim|donate)\b)"


@dataclass
class Task:
    text: str
    kind: str          # field / color / pollen / mob / other
    target: str = ""
    done: bool = False


def _is_done(chunk):
    if re.search(r"\bcomplete", chunk, re.I):
        return True
    m = re.search(r"([\d,]+)\s*/\s*([\d,]+)", chunk)
    if m:
        try:
            a, b = (int(g.replace(",", "")) for g in m.groups())
            return b > 0 and a >= b
        except ValueError:
            pass
    return False


def parse_task(chunk, mob_names):
    low = chunk.lower()
    done = _is_done(chunk)
    if re.match(r"\s*(defeat|kill)\b", low):
        for mob in sorted(mob_names, key=len, reverse=True):
            if mob[:-1] in low:  # "werewolves" still matches "werewolf"
                return Task(chunk, "mob", mob, done)
        return Task(chunk, "other", "", done)
    if "pollen" in low or "goo" in low:
        for f in _FIELDS:
            if f in low:
                return Task(chunk, "field", f, done)
        for c in _COLORS:
            if re.search(rf"\b{c}\b", low):
                return Task(chunk, "color", c, done)
        return Task(chunk, "pollen", "", done)
    return Task(chunk, "other", "", done)


def parse_quest(lines, mob_names):
    text = " ".join(lines)
    chunks = [c.strip() for c in re.split(_STARTERS, text, flags=re.I) if c.strip()]
    return [parse_task(c, mob_names) for c in chunks if re.match(_STARTERS, c, re.I)]


def next_field(tasks, qcfg):
    """Field to gather in for the first unfinished task we can do, else None."""
    for t in tasks:
        if t.done:
            continue
        if t.kind == "field":
            return t.target
        if t.kind == "color":
            return qcfg["color_fields"].get(t.target, qcfg["fallback_field"])
        if t.kind == "mob":
            return qcfg["mob_fields"].get(t.target, qcfg["fallback_field"])
        if t.kind == "pollen":
            return qcfg["fallback_field"]
    return None


def all_done(tasks):
    return bool(tasks) and all(t.done for t in tasks)


def read_quest(game, cfg):
    fx, fy = cfg["points"]["quest_button"]
    game.focus()
    control.click(*game.to_screen(fx, fy))
    control.sleep(1.0)
    lines = ocr.read_lines(game.grab(cfg["regions"]["quest_panel"]))
    control.click(*game.to_screen(fx, fy))  # close it again
    control.sleep(0.5)
    tasks = parse_quest(lines, cfg["quests"]["mob_fields"].keys())
    for t in tasks:
        control.log(f"  quest: [{'x' if t.done else ' '}] {t.text[:60]}")
    return tasks


def turn_in(game, cfg):
    giver = cfg["quests"]["giver"]
    control.log(f"Quest done! Taking it to {giver.replace('_', ' ')}")
    actions.reset_character(game, cfg)
    paths.play(f"quest_{giver}", cfg["hive_slot"])
    control.tap("e")
    dx, dy = cfg["points"]["dialog"]
    for _ in range(cfg["quests"]["dialog_clicks"]):
        control.sleep(1.0)
        control.click(*game.to_screen(dx, dy))
    control.sleep(1.0)
