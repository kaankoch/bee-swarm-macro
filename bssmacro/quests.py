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


GIVER_WORDS = {g: g.replace("_", " ") for g in
               ("black_bear", "brown_bear", "polar_bear", "bucko_bee", "riley_bee", "honey_bee",
                "mother_bear", "panda_bear", "science_bear", "spirit_bear")}


def merge_pages(pages):
    """Join the text of each scroll position, dropping the lines two pages share."""
    out = []
    for page in pages:
        best = 0
        for k in range(min(len(out), len(page)), 0, -1):
            if [l.lower() for l in out[-k:]] == [l.lower() for l in page[:k]]:
                best = k
                break
        out += page[best:]
    return out


def _is_title(line):
    low = line.strip().lower()
    if not low or re.match(_STARTERS, low) or re.search(r"\d", low) or low.endswith("."):
        return False
    return len(low.split()) <= 6 and line.strip()[0].isupper()


def split_quests(lines):
    """[(title, [lines])] for every quest in the log, found by their title lines.
    A title is a known quest name, a line naming a quest giver, or a short Title Case line."""
    known = {n.lower() for qs in QUEST_DB.values() for n in qs}
    quests, cur = [], None
    for line in lines:
        low = line.strip().lower()
        hit = difflib.get_close_matches(low, known, n=1, cutoff=0.8)
        if hit or any(w in low for w in GIVER_WORDS.values()) or _is_title(line):
            if cur and not cur[1] and not hit:     # two title-ish lines in a row: same header
                cur = (cur[0] + " " + line.strip(), [])
                quests[-1] = cur
                continue
            cur = (line.strip(), [])
            quests.append(cur)
        elif cur:
            cur[1].append(line)
        else:
            cur = ("", [line])
            quests.append(cur)
    return quests


def giver_of(title):
    low = title.lower()
    for g, words in GIVER_WORDS.items():
        if words in low:
            return g
    for g, qs in QUEST_DB.items():
        if difflib.get_close_matches(low, [n.lower() for n in qs], n=1, cutoff=0.8):
            return g
    return None


def pick_quest(lines, giver):
    """The title and lines of your chosen giver's quest out of the whole log."""
    qs = split_quests(lines)
    mine = [q for q in qs if giver_of(q[0]) == giver]
    if mine:
        return mine[0]
    unknown = [q for q in qs if giver_of(q[0]) is None and q[1]]
    if len(unknown) == 1:          # only one quest we can't place: assume it's theirs
        return unknown[0]
    return None


def looks_like_quests(lines):
    """True if the text is from an open quest log (tasks or progress like 1,200/50,000)."""
    text = " ".join(lines).lower()
    return bool(re.search(_STARTERS + r"(collect|defeat|kill|use|feed|craft|gather|make|claim|donate)", text)
                or re.search(r"\d\s*/\s*\d", text) or "complete" in text)


def open_log(game, cfg):
    """Make sure the quest log is open. Returns (first page lines, we_opened_it) or (None, False)."""
    fx, fy = cfg["points"]["quest_button"]
    panel = cfg["regions"]["quest_panel"]
    game.focus()
    lines = ocr.read_lines(game.grab(panel))
    if looks_like_quests(lines):
        return lines, False                    # already open
    for _ in range(2):
        control.click(*game.to_screen(fx, fy))
        control.sleep(1.0)
        lines = ocr.read_lines(game.grab(panel))
        if looks_like_quests(lines):
            return lines, True
    return None, False


def same_page(a, b):
    """True if the quest text didn't move. Compares only the bright text pixels, so bees
    flying behind the see-through log don't count as movement."""
    if a.shape != b.shape:
        return False
    ta, tb = a.min(axis=2) > 200, b.min(axis=2) > 200     # white-ish text
    changed = (ta ^ tb).sum()
    return changed <= max(20, 0.004 * ta.size)


def read_log(game, cfg):
    """Open the quest log, scroll to the top, then read it a page at a time going down.
    Never scrolls unless the log is open (scrolling the game itself would zoom the camera)."""
    fx, fy = cfg["points"]["quest_button"]
    panel = cfg["regions"]["quest_panel"]
    first, opened = open_log(game, cfg)
    if first is None:
        control.log("The quest log didn't open - check 'the Quests button' in Setup > Calibrate screen")
        return []
    x, y, w, h = game.rect
    # mouse over the log, near its left edge like Natro (x + 30 px)
    mx, my = game.to_screen(panel[0] + 30 / w, panel[1] + (panel[3] - panel[1]) * 0.3)
    control.move(mx, my)
    control.wheel(50)                      # all the way up
    control.sleep(0.4)
    # 1) scroll down taking pictures only (fast). Stop as soon as the scroll bar can't go
    #    further down: the log (scroll bar included) looks exactly the same after a scroll.
    shots = [game.grab(panel)]
    for _ in range(cfg["quests"]["max_scrolls"]):
        control.move(mx, my)
        control.wheel(-cfg["quests"]["scroll_notches"])
        control.sleep(0.25)
        img = game.grab(panel)
        if same_page(img, shots[-1]):
            break                          # scroll bar at the bottom
        shots.append(img)
    if opened:
        control.click(*game.to_screen(fx, fy))  # close it again
        control.sleep(0.3)
    # 2) read the pictures
    pages = [ocr.read_lines(img) for img in shots]
    pages = [p for p in pages if p]
    return merge_pages(pages) or first


def read_quest(game, cfg):
    lines = read_log(game, cfg)
    giver = cfg["quests"]["giver"]
    picked = pick_quest(lines, giver)
    if picked:
        title, body = picked
        lines = [title] + body
    elif lines:
        control.log(f"Couldn't tell which quest is {giver.replace('_', ' ')}'s - reading the whole log")
    tasks = parse_quest(lines, MOBS.keys())
    title = match_title(lines, giver)
    if title:
        control.log(f"Quest: {title}")
        tasks = from_database(giver, title, tasks)
    elif picked and picked[0]:
        control.log(f"Quest: {picked[0]}")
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
