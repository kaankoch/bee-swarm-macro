"""Gather patterns. Every pattern ends where it started, so you don't drift out of the field."""

# Each step: (keys held together, seconds)


def get(name, size=1.0):
    L = 1.2 * size      # long stroke
    s = 0.3 * size      # side step
    if name == "snake":
        return [("w", L), ("d", s), ("s", L), ("d", s),
                ("w", L), ("d", s), ("s", L), ("a", 3 * s)]
    if name == "square":
        return [("w", L), ("d", L), ("s", L), ("a", L)]
    if name == "zigzag":
        return [(("w", "d"), L), (("w", "a"), L), (("s", "d"), L), (("s", "a"), L)]
    if name == "circle":
        h = L / 2
        return [("w", h), (("w", "d"), h), ("d", h), (("s", "d"), h),
                ("s", h), (("s", "a"), h), ("a", h), (("w", "a"), h)]
    if name == "stand":
        return [("w", 0.15), ("s", 0.15), ("", 2.0)]
    raise ValueError(f"Unknown pattern '{name}'")


NAMES = ["snake", "square", "zigzag", "circle", "stand"]

_VEC = {"w": (0, 1), "s": (0, -1), "a": (-1, 0), "d": (1, 0)}


def net_offset(steps):
    """How far a pattern moves you in total (should be ~0)."""
    x = y = 0.0
    for keys, sec in steps:
        if isinstance(keys, str):
            keys = (keys,) if keys else ()
        for k in keys:
            dx, dy = _VEC[k]
            x += dx * sec
            y += dy * sec
    return round(x, 6), round(y, 6)
