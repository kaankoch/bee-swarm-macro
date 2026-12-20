"""Read text off the screen (runs locally, no internet needed)."""
import cv2

_engine = None


def _get():
    global _engine
    if _engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _engine = RapidOCR()
    return _engine


def read_lines(img, upscale=2.0):
    """Return the text lines in a BGR image, top to bottom."""
    if upscale != 1.0:
        img = cv2.resize(img, None, fx=upscale, fy=upscale, interpolation=cv2.INTER_CUBIC)
    result, _ = _get()(img)
    if not result:
        return []
    # result rows: [box(4 points), text, score]. Group boxes into lines by height,
    # then read each line left to right.
    items = []
    for box, text, _ in result:
        ys = [p[1] for p in box]
        items.append(((min(ys) + max(ys)) / 2, max(ys) - min(ys), min(p[0] for p in box), text))
    items.sort()
    lines, cur, cur_y, cur_h = [], [], None, 0
    for cy, h, x, text in items:
        if cur and abs(cy - cur_y) > 0.6 * max(h, cur_h):
            lines.append(cur)
            cur = []
        if not cur:
            cur_y, cur_h = cy, h
        cur.append((x, text))
    if cur:
        lines.append(cur)
    return ["".join(t for _, t in sorted(line)) if _numeric(line) else " ".join(t for _, t in sorted(line))
            for line in lines]


def _numeric(line):
    return all(any(ch.isdigit() for ch in t) or t.strip() in "/,." for _, t in line)
