"""Quest reader: opens your quest log, reads it, and works out exactly what to do.

For Black Bear, Polar Bear, Bucko Bee and Riley Bee it recognises the quest by name and
uses Natro Macro's quest list (GPL-3.0) to know every task. For other givers it reads
the task text itself.
"""
import difflib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import actions, control, ocr, paths
from .config import FIELDS
from .gamedata import COMMON_TOKENS, MOBS

QUEST_DB = json.loads((Path(__file__).parent / "natro_quests.json").read_text(encoding="utf-8"))
_DB_MOBS = {"ladybugs": "ladybug", "rhinobeetles": "rhino beetle", "spider": "spider",
            "mantis": "mantis", "scorpions": "scorpion", "werewolf": "werewolf"}
_DB_BOOSTS = {"blueboost": "blue", "redboost": "red", "mountainboost": "mountain"}

# longest names first so "pine tree" wins over "pine"
_FIELDS = sorted(FIELDS, key=len, reverse=True)
_COLORS = ("white", "red", "blue")
_STARTERS = r"(?=\b(?:collect|defeat|kill|use|feed|craft|gather|make|claim|donate)\b)"


@dataclass
class Task:
    text: str
    kind: str          # field / color / pollen / mob / booster / token / other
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
    if re.match(r"\s*collect\b", low) and "pollen" not in low and "goo" not in low:
        for tok in sorted(set(COMMON_TOKENS) | set(_known_tokens()), key=len, reverse=True):
            if tok.replace("_", " ") in low or tok.replace("_", " ").rstrip("y") + "ies" in low:
                return Task(chunk, "token", tok.replace(" ", "_"), done)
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


def _known_tokens():
    from .tokens import available_tokens
    try:
        return available_tokens()
    except OSError:
        return []


def match_title(lines, giver):
    """Which of this giver's known quests is open, by its title (top lines of the panel)."""
    names = list(QUEST_DB.get(giver, {}))
    if not names:
        return None
    low = {n.lower(): n for n in names}
    for line in lines[:5]:
        hit = difflib.get_close_matches(line.strip().lower(), low, n=1, cutoff=0.75)
        if hit:
            return low[hit[0]]
    return None


def from_database(giver, title, text_tasks):
    """Natro's task list for this quest, with done/not done taken from the text we read."""
    out = []
    for n, action, where in sorted(QUEST_DB[giver][title], key=lambda s: s[0]):
        done = text_tasks[n - 1].done if n - 1 < len(text_tasks) else False
        text = text_tasks[n - 1].text if n - 1 < len(text_tasks) else f"{action} {where}"
        w = where.lower()
        if action == "Collect":
            if w == "any":
                out.append(Task(text, "pollen", "", done))
            elif w in ("white", "red", "blue"):
                out.append(Task(text, "color", w, done))
            else:
                out.append(Task(text, "field", w, done))
        elif action == "Kill" and w in _DB_MOBS:
            out.append(Task(text, "mob", _DB_MOBS[w], done))
        elif action == "Get" and w in _DB_BOOSTS:
            out.append(Task(text, "booster", _DB_BOOSTS[w], done))
        else:                                   # ant challenges, feeding: left to you
            out.append(Task(text, "other", f"{action} {where}", done))
    return out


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
    tasks = parse_quest(lines, MOBS.keys())
    giver = cfg["quests"]["giver"]
    title = match_title(lines, giver)
    if title:
        control.log(f"Quest: {title}")
        tasks = from_database(giver, title, tasks)
    for t in tasks:
        control.log(f"  quest: [{'x' if t.done else ' '}] {t.text[:60]}")
    return tasks


def turn_in(game, cfg):
    giver = cfg["quests"]["giver"]
    control.log(f"Quest done! Taking it to {giver.replace('_', ' ')}")
    actions.reset_character(game, cfg)
    paths.play(f"quest_{giver}", cfg)
    control.tap("e")
    dx, dy = cfg["points"]["dialog"]
    for _ in range(cfg["quests"]["dialog_clicks"]):
        control.sleep(1.0)
        control.click(*game.to_screen(dx, dy))
    control.sleep(1.0)
