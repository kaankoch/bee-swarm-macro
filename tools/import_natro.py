"""Developer tool: convert Natro Macro's walking routes (GPL-3.0) into bssmacro/natro_routes.json.

    python tools/import_natro.py <path to NatroMacro checkout>

Only the walking version of each route is kept (cannon routes need Natro's cannon detection).
Distances stay in Natro's "tiles" (1 tile = 4 studs); the app turns them into seconds
using your move speed.
"""
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "bssmacro" / "natro_routes.json"

KEYS = {"FwdKey": "w", "BackKey": "s", "LeftKey": "a", "RightKey": "d",
        "RotLeft": ",", "RotRight": ".", "RotUp": "pageup", "RotDown": "pagedown",
        "ZoomIn": "i", "ZoomOut": "o", "SC_Space": "space", "SC_E": "e",
        "space": "space", "e": "e"}

FIELD_NAMES = {"blueflower": "blue flower", "mountaintop": "mountain top", "pinetree": "pine tree"}
QUEST_NAMES = {"black": "black_bear", "brown": "brown_bear", "polar": "polar_bear",
               "bucko": "bucko_bee", "riley": "riley_bee", "honey": "honey_bee"}


_KEYS_LOWER = {k.lower(): v for k, v in KEYS.items()}


def key(name):
    name = name.strip().lower()
    if name not in _KEYS_LOWER:
        raise ValueError(f"unknown key {name!r}")
    return _KEYS_LOWER[name]


def split_statements(line):
    """'send(x), sleep(100)' -> ['send(x)', 'sleep(100)'] (commas inside quotes/brackets kept)."""
    out, cur, depth, quoted = [], "", 0, False
    for ch in line:
        if ch == '"':
            quoted = not quoted
        elif not quoted and ch == "(":
            depth += 1
        elif not quoted and ch == ")":
            depth -= 1
        if ch == "," and depth == 0 and not quoted:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    out.append(cur.strip())
    return [x for x in out if x]


def parse_send(args):
    parts = []
    for s, ident in re.findall(r'"([^"]*)"|(\w+)', args):
        parts.append(s if ident == "" else "\x00" + ident + "\x00")
    text = "".join(parts)
    ops = []
    for body in re.findall(r"\{([^}]*)\}", text):
        body = body.strip()
        m = re.match(r"\x00(\w+)\x00\s*(.*)$", body) or re.match(r"(\w+)\s*(.*)$", body)
        k, rest = key(m.group(1)), m.group(2).strip()
        if rest in ("down", "up"):
            ops.append([rest, k])
        elif rest.isdigit():
            ops.append(["tap", k, int(rest)])
        elif rest == "":
            ops.append(["tap", k, 1])
        else:
            raise ValueError(f"can't read send {{{body}}}")
    return ops


def parse_line(line):
    parts = split_statements(line)
    if len(parts) > 1:
        return [op for p in parts for op in parse_line(p)]
    if m := re.match(r"(send|sendinput)\((.*)\)$", line, re.I):
        line = f"{m.group(1)} {m.group(2)}"
    if m := re.match(r"nm_gotoramp\(\)$", line, re.I):
        return [["ramp"]]
    if re.match(r"nm_gotocannon", line, re.I):
        raise ValueError("cannon step in walking route")
    if m := re.match(r"nm_Walk\(([\d.]+)\s*,\s*(\w+)\s*(?:,\s*(\w+))?\)$", line):
        keys = [key(m.group(2))] + ([key(m.group(3))] if m.group(3) else [])
        return [["walk", float(m.group(1)), keys]]
    if m := re.match(r"Walk\(([\d.]+)\)$", line):
        return [["wait_tiles", float(m.group(1))]]
    if m := re.match(r"(?:HyperSleep|Sleep)\s*\(?\s*(\d+)\s*\)?$", line, re.I):
        return [["sleep", int(m.group(1)) / 1000]]
    if m := re.match(r"(?:send|sendinput)\s+(.*)$", line, re.I):
        return parse_send(m.group(1))
    raise ValueError(f"can't read line {line!r}")


def convert(text):
    ops, stack, pending, last_popped = [], [], None, None
    for raw in text.replace("﻿", "").splitlines():
        line = re.sub(r"\s;.*$|^;.*$", "", raw).strip()
        if not line:
            continue
        if m := re.match(r'if\s*\(MoveMethod\s*=\s*"(\w+)"\)\s*(\{)?$', line, re.I):
            pending = m.group(1).lower() == "walk"
            if m.group(2):
                stack.append(pending)
            continue
        if line == "{":
            stack.append(pending)
            continue
        if re.match(r"\}\s*else\s*\{?$", line, re.I):
            last_popped = stack.pop()
            pending = not last_popped
            if line.endswith("{"):
                stack.append(pending)
            continue
        if line == "}":
            last_popped = stack.pop()
            continue
        if line.lower() == "else":
            pending = not last_popped
            continue
        if all(stack):
            ops += parse_line(line)
    return ops


def main():
    src = Path(sys.argv[1]) / "paths"
    routes = {}
    for f in sorted(src.glob("gtf-*.ahk")):
        slug = f.stem[4:]
        routes[FIELD_NAMES.get(slug, slug)] = convert(f.read_text(encoding="utf-8-sig"))
    for f in sorted(src.glob("gtq-*.ahk")):
        slug = f.stem[4:]
        routes["quest_" + QUEST_NAMES.get(slug, slug)] = convert(f.read_text(encoding="utf-8-sig"))
    OUT.write_text(json.dumps(routes, indent=1), encoding="utf-8")
    print(f"Wrote {len(routes)} routes to {OUT}")


if __name__ == "__main__":
    main()
