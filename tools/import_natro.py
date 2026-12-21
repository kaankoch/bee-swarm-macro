"""Developer tool: import game knowledge from Natro Macro (GPL-3.0) into bssmacro/.

    python tools/import_natro.py <path to NatroMacro checkout>

Writes:
  bssmacro/natro_routes.json    walking + cannon routes to every field, quest giver and booster
  bssmacro/natro_patterns.py    Natro's 12 gather patterns, translated to Python
  bssmacro/natro_fields.json    Natro's recommended pattern/size/width/spot for each field
  bssmacro/natro_quests.json    what every Black/Polar/Bucko/Riley quest asks for
  bssmacro/assets/*.png         images Natro uses to spot the red cannon and the Supreme Saturator
Distances stay in Natro's "tiles" (1 tile = 4 studs); the app turns them into seconds
using your move speed.
"""
import json
import re
import shutil
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent / "bssmacro"

KEYS = {"FwdKey": "w", "BackKey": "s", "LeftKey": "a", "RightKey": "d",
        "RotLeft": ",", "RotRight": ".", "RotUp": "pageup", "RotDown": "pagedown",
        "ZoomIn": "i", "ZoomOut": "o", "SC_Space": "space", "SC_E": "e", "SC_1": "1",
        "space": "space", "e": "e"}
PATTERN_KEYS = {"TCFBKey", "AFCFBKey", "TCLRKey", "AFCLRKey"}

FIELD_NAMES = {"blueflower": "blue flower", "mountaintop": "mountain top", "pinetree": "pine tree"}
QUEST_NAMES = {"black": "black_bear", "brown": "brown_bear", "polar": "polar_bear",
               "bucko": "bucko_bee", "riley": "riley_bee", "honey": "honey_bee"}
_KEYS_LOWER = {k.lower(): v for k, v in KEYS.items()}


def key(name, pattern=False):
    if pattern and name.strip() in PATTERN_KEYS:
        return "@" + name.strip()          # filled in at run time (depends on your field spot)
    name = name.strip().lower()
    if name not in _KEYS_LOWER:
        raise ValueError(f"unknown key {name!r}")
    return _KEYS_LOWER[name]


def split_top(line, sep=","):
    """Split on sep outside quotes/brackets."""
    out, cur, depth, quoted = [], "", 0, False
    for ch in line:
        if ch == '"':
            quoted = not quoted
        elif not quoted and ch == "(":
            depth += 1
        elif not quoted and ch == ")":
            depth -= 1
        if ch == sep and depth == 0 and not quoted:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    out.append(cur.strip())
    return [x for x in out if x]


def parse_send(args, pattern=False):
    parts = []
    for s, ident in re.findall(r'"([^"]*)"|(\w+)', args):
        parts.append(s if ident == "" else "\x00" + ident + "\x00")
    text = "".join(parts)
    ops = []
    for body in re.findall(r"\{([^{}]*)\}", text):
        body = body.strip()
        m = re.match(r"\x00(\w+)\x00\s*(.*)$", body) or re.match(r"(\w+)\s*(.*)$", body)
        k, rest = key(m.group(1), pattern), m.group(2).strip()
        if rest in ("down", "up"):
            ops.append([rest, k])
        elif rest.isdigit():
            ops.append(["tap", k, int(rest)])
        elif rest == "":
            ops.append(["tap", k, 1])
        else:
            raise ValueError(f"can't read send {{{body}}}")
    return ops


# ---------------- routes ----------------
def parse_route_line(line):
    parts = split_top(line)
    if len(parts) > 1:
        return [op for p in parts for op in parse_route_line(p)]
    if m := re.match(r"(send|sendinput)\((.*)\)$", line, re.I):
        line = f"{m.group(1)} {m.group(2)}"
    if re.match(r"nm_gotoramp\(\)$", line, re.I):
        return [["ramp"]]
    if re.match(r"nm_gotocannon\(\)$", line, re.I):
        return [["cannon"]]
    if m := re.match(r"nm_Walk\(([\d.]+)\s*,\s*(\w+)\s*(?:,\s*(\w+))?\)$", line, re.I):
        keys = [key(m.group(2))] + ([key(m.group(3))] if m.group(3) else [])
        return [["walk", float(m.group(1)), keys]]
    if m := re.match(r"Walk\(([\d.]+)\)$", line, re.I):
        return [["wait_tiles", float(m.group(1))]]
    if m := re.match(r"(?:HyperSleep|Sleep)\s*\(?\s*(\d+)\s*\)?$", line, re.I):
        return [["sleep", int(m.group(1)) / 1000]]
    if m := re.match(r"(?:send|sendinput)\s+(.*)$", line, re.I):
        return parse_send(m.group(1))
    raise ValueError(f"can't read line {line!r}")


def convert_route(text, method):
    """method 'walk' or 'cannon': which branch of `if (MoveMethod = ...)` to keep."""
    ops, stack, pending, last_popped = [], [], None, None
    for raw in text.replace("\ufeff", "").splitlines():
        line = re.sub(r"\s;.*$|^;.*$", "", raw).strip()
        if not line:
            continue
        if m := re.match(r'if\s*\(MoveMethod\s*=\s*"(\w+)"\)\s*(\{)?$', line, re.I):
            pending = m.group(1).lower() == method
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
            ops += parse_route_line(line)
    return ops


def convert_home(text):
    """Natro's wf-*.ahk (field -> hive). Keeps the walking branches: `if` conditions about
    bee count / move method take the walk side, `switch HiveSlot` takes `default:`
    (ends by the ramp; the app then walks along the hives until it sees your hive)."""
    ops, stack, popped = [], [], None   # stack of [keep_this_block, is_switch]
    case_keep = None
    lines = [re.sub(r"\s;.*$|^;.*$", "", r).strip() for r in text.replace("\ufeff", "").splitlines()]
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line:
            continue
        if m := re.match(r"if\s*\((.*)\)\s*\{?$", line, re.I):
            cond = m.group(1)
            keep = bool(re.search(r'HiveBees\s*<|MoveMethod\s*=\s*"Walk"', cond))
            stack.append([keep, False])
            if not line.endswith("{"):
                i += 1               # brace on the next line
            continue
        if m := re.match(r"(\}?)\s*else\s*\{?$", line, re.I):
            if not m.group(1):           # "}" was on its own line: reopen that if-block
                stack.append(popped)
            stack[-1][0] = not stack[-1][0]
            if not line.endswith("{"):
                i += 1
            continue
        if re.match(r"switch\s+HiveSlot", line, re.I):
            stack.append([False, True])
            if not line.endswith("{"):
                i += 1
            continue
        if stack and stack[-1][1] and (m := re.match(r"(case\s+.*|default)\s*:$", line, re.I)):
            stack[-1][0] = m.group(1).lower() == "default"
            continue
        if re.match(r"loop\s+(\d+)\s*\{?$", line, re.I):
            n = int(re.match(r"loop\s+(\d+)", line, re.I).group(1))
            body, depth = [], 1
            if not line.endswith("{"):
                i += 1
            while depth:
                ln = lines[i]
                i += 1
                depth += ln.count("{") - ln.count("}")
                if depth:
                    body.append(ln)
            if all(s[0] for s in stack):
                inner = [op for b in body if b for op in parse_route_line(b)]
                ops += inner * n
            continue
        if line == "{":
            continue
        if line == "}":
            popped = stack.pop()
            continue
        if all(s[0] for s in stack):
            ops += parse_route_line(line)
    return ops


NATRO_BITMAPS = {"convert": ["makehoney", "collectpollen"], "general": ["e_button", "hiveballoon"]}


def bitmaps(src):
    import base64
    for folder, names in NATRO_BITMAPS.items():
        text = (src / "nm_image_assets" / folder / "bitmaps.ahk").read_text(encoding="utf-8-sig")
        for name in names:
            m = re.search(rf'bitmaps\["{name}"\]\s*:=\s*Gdip_BitmapFromBase64\("([^"]+)"\)', text)
            (PKG / "assets" / f"{name}.png").write_bytes(base64.b64decode(m.group(1)))


def routes(src):
    out = {"walk": {}, "cannon": {}}
    groups = [("gtf", lambda s: FIELD_NAMES.get(s, s)),
              ("gtq", lambda s: "quest_" + QUEST_NAMES.get(s, s)),
              ("gtb", lambda s: "booster_" + s)]
    for prefix, name in groups:
        for f in sorted((src / "paths").glob(f"{prefix}-*.ahk")):
            text = f.read_text(encoding="utf-8-sig")
            n = name(f.stem[len(prefix) + 1:])
            out["walk"][n] = convert_route(text, "walk")
            if re.search(r"MoveMethod", text):
                out["cannon"][n] = convert_route(text, "cannon")
    out["home"] = {}
    for f in sorted((src / "paths").glob("wf-*.ahk")):
        slug = f.stem[3:]
        out["home"][FIELD_NAMES.get(slug, slug)] = convert_home(f.read_text(encoding="utf-8-sig"))
    return out


# ---------------- patterns ----------------
def py_expr(e):
    e = re.sub(r"\bsqrt\(", "math.sqrt(", e, flags=re.I)
    e = re.sub(r"\bMod\(", "math.fmod(", e)
    e = re.sub(r"\bRound\(", "round(", e, flags=re.I)
    e = re.sub(r"\bFloor\(", "math.floor(", e, flags=re.I)
    e = re.sub(r"\bCeil\(", "math.ceil(", e, flags=re.I)
    e = re.sub(r"\bMax\(", "max(", e)
    e = re.sub(r"\bMin\(", "min(", e)
    return e


def convert_pattern(name, text):
    lines = [f"def {name}(size, reps, facingcorner, out):"]
    depth = 1
    pad = lambda: "    " * depth  # noqa: E731
    for raw in text.replace("\ufeff", "").splitlines():
        line = re.sub(r"\s*;.*$", "", raw).strip()
        if not line:
            continue
        while line.startswith("}"):
            depth -= 1
            line = line[1:].strip()
            if re.match(r"else\s*\{$", line):
                lines.append(pad() + "else:")
                depth += 1
                line = ""
        if not line:
            continue
        if m := re.match(r"loop\s+(.+?)\s*\{$", line, re.I):
            lines.append(pad() + f"for A_Index in range(1, int({py_expr(m.group(1))}) + 1):")
            depth += 1
        elif m := re.match(r"if\s*\((.*)\)\s*\{$", line, re.I):
            lines.append(pad() + f"if {py_expr(m.group(1))}:")
            depth += 1
        elif m := re.match(r"(\w+)\s*:=\s*(.+)$", line):
            lines.append(pad() + f"{m.group(1)} = {py_expr(m.group(2))}")
        elif m := re.match(r"Walk\((.*)\)$", line):
            lines.append(pad() + f"out.append(('walk', {py_expr(split_top(m.group(1))[0])}))")
        elif m := re.match(r"(?:HyperSleep|Sleep)\s*\(?\s*(\d+)\s*\)?$", line, re.I):
            lines.append(pad() + f"out.append(('sleep', {int(m.group(1)) / 1000}))")
        elif m := re.match(r"(?:send|sendinput)\s*\(?\s*(.*?)\)?$", line, re.I):
            for op in parse_send(m.group(1), pattern=True):
                lines.append(pad() + f"out.append({tuple(op)!r})")
        else:
            raise ValueError(f"{name}: can't read {line!r}")
    lines.append("    return out")
    return "\n".join(lines)


def patterns(src):
    names, funcs = [], []
    for f in sorted((src / "patterns").glob("*.ahk")):
        fn = re.sub(r"\W", "_", f.stem)
        funcs.append(convert_pattern(fn, f.read_text(encoding="utf-8-sig")))
        names.append((f.stem, fn))
    body = "\n\n\n".join(funcs)
    table = ",\n".join(f"    {n!r}: {fn}" for n, fn in names)
    return ('"""Natro Macro\'s gather patterns (GPL-3.0), translated by tools/import_natro.py.\n'
            "Do not edit by hand. Each returns a list of ('down'|'up', key), ('walk', tiles),\n"
            "('sleep', seconds) or ('tap', key, times). Keys starting with @ depend on your spot.\"\"\"\n"
            "import math  # noqa: F401\n\n\n" + body + "\n\n\nPATTERNS = {\n" + table + ",\n}\n")


# ---------------- field defaults + quests ----------------
def field_defaults(src):
    text = (src / "submacros" / "natro_macro.ahk").read_text(encoding="utf-8-sig")
    out = {}
    for m in re.finditer(r'FieldDefault\["([^"]+)"\]\s*:=\s*Map\((.*?)\)\s*\n', text, re.S):
        items = re.findall(r'"(\w+)",\s*("?[^",\n]*"?)', m.group(2))
        d = {}
        for k, v in items:
            v = v.strip()
            d[k] = v.strip('"') if v.startswith('"') else float(v) if "." in v else int(v)
        out[m.group(1).lower()] = d
    return out


def quests(src):
    text = (src / "submacros" / "natro_macro.ahk").read_text(encoding="utf-8-sig")
    out = {}
    for bear, giver in (("PolarBear", "polar_bear"), ("BlackBear", "black_bear"),
                        ("BuckoBee", "bucko_bee"), ("RileyBee", "riley_bee")):
        start = text.index(f"{bear} := Map(")
        end = text.index("\n)", start)
        block = text[start:end]
        qs = {}
        for name, steps in re.findall(r'"([^"]+)",\s*\[(\[.*?\])\]', block, re.S):
            qs[name] = [[int(n), a, w] for n, a, w in re.findall(r'\[(\d+),\s*"(\w+)",\s*"([^"]+)"\]', steps)]
        out[giver] = qs
    return out


def main():
    src = Path(sys.argv[1])
    r = routes(src)
    (PKG / "natro_routes.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    (PKG / "natro_patterns.py").write_text(patterns(src), encoding="utf-8")
    (PKG / "natro_fields.json").write_text(json.dumps(field_defaults(src), indent=1), encoding="utf-8")
    (PKG / "natro_quests.json").write_text(json.dumps(quests(src), indent=1), encoding="utf-8")
    (PKG / "assets").mkdir(exist_ok=True)
    for f in ("general/redcannon.png", "fdc/saturator.png", "fdc/saturatorWS.png", "died.png"):
        shutil.copy(src / "nm_image_assets" / f, PKG / "assets" / Path(f).name)
    bitmaps(src)
    print(f"routes: {len(r['walk'])} walk, {len(r['cannon'])} cannon, {len(r['home'])} home")


if __name__ == "__main__":
    main()
