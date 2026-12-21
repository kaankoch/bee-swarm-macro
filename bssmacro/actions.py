"""Basic in-game actions: reset, read the backpack, make honey."""
import re
import time

from . import align, control, ocr

_SUFFIX = {"k": 1e3, "m": 1e6, "b": 1e9, "t": 1e12}


def _num(s):
    s = s.lower().replace(",", "").replace(" ", "")
    mult = 1
    if s and s[-1] in _SUFFIX:
        mult, s = _SUFFIX[s[-1]], s[:-1]
    else:
        s = s.replace(".", "")  # without K/M/B a dot is a misread comma
    return float(s) * mult


def parse_backpack(text):
    """'1,234,567/2,000,000' -> percent full (0-100), or None."""
    text = text.replace("O", "0").replace("o", "0")
    m = re.search(r"([\d][\d,\.]*\s*[kmbt]?)\s*[/|\\]\s*([\d][\d,\.]*\s*[kmbt]?)", text, re.I)
    if not m:
        return None
    try:
        cur, cap = _num(m.group(1)), _num(m.group(2))
    except ValueError:
        return None
    if cap <= 0:
        return None
    return max(0.0, min(100.0, 100.0 * cur / cap))


def backpack_percent(game, cfg):
    img = game.grab(cfg["regions"]["backpack"])
    return parse_backpack(" ".join(ocr.read_lines(img)))


LAST_RESET = [0.0]


def reset_character(game, cfg):
    LAST_RESET[0] = time.monotonic()      # so our own resets aren't counted as deaths
    game.focus()
    control.sleep(0.2)
    control.tap("esc")
    control.sleep(0.5)
    control.tap("r")
    control.sleep(0.5)
    control.tap("enter")
    control.sleep(cfg["reset_wait_seconds"])
    # Get onto your hive and point the camera the same way every time (from Natro Macro)
    align.after_reset(game, cfg)


def convert(game, cfg):
    control.log("Going home to make honey")
    reset_character(game, cfg)
    control.tap("e")
    start = time.monotonic()
    last = None
    while time.monotonic() - start < cfg["convert_timeout_seconds"]:
        control.sleep(4)
        pct = backpack_percent(game, cfg)
        if pct is not None:
            last = pct
            if pct <= 1:
                break
    control.log(f"Done converting (backpack {last if last is None else round(last)}%)")
    control.sleep(3)  # let the last pollen turn into honey
