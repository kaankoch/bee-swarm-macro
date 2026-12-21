"""After a reset: get to your hive and point the camera the same way every time,
so routes always start from the same spot facing the same direction.

Ported from Natro Macro's reset logic (https://github.com/NatroTeam/NatroMacro, GPL-3.0):
it looks for big patches of the hive's / spawn pad's exact colours on screen.
"""
import cv2
import numpy as np

from . import control, ocr

# Natro's colours (RGB) for the hive honeycomb and the spawn pad, by time of day / UI style
HIVE = [0xD28F0C, 0xC08200, 0x916507, 0x845C00, 0xB97E03, 0xAA7400, 0xFFB325, 0x694A00, 0xE39D1F, 0xA28645]
SPAWN = [0x937B1F, 0x796615, 0xC1AE55, 0x957A70, 0x988A55, 0xC3BCA5]

# Walk from the spawn pad to each hive slot (Natro's slotMove), in tiles
SLOT_MOVES = [
    [(("d",), 4), (("d", "w"), 20)],
    [(("w", "d"), 13), (("w",), 6)],
    [(("w",), 20), (("s",), 4)],
    [(("a", "w"), 13), (("w",), 6)],
    [(("a",), 4), (("a", "w"), 20)],
    [(("a", "w"), 12), (("a",), 13), (("a", "w"), 10)],
]


def colour_patches(img, colours, variation=4):
    """How many 22x4 blocks of one of the colours are on screen (like Natro's image search)."""
    total = 0
    kernel = np.ones((4, 22), np.uint8)
    for c in colours:
        bgr = np.array([c & 0xFF, (c >> 8) & 0xFF, (c >> 16) & 0xFF], np.int16)
        mask = (np.abs(img.astype(np.int16) - bgr) <= variation).all(axis=2).astype(np.uint8)
        total = max(total, int(cv2.countNonZero(cv2.erode(mask, kernel))))
    return total


def at_hive(game):
    """True when the 'Make Honey' / 'Collect Pollen' prompt is showing."""
    text = " ".join(ocr.read_lines(game.grab([0.36, 0.03, 0.64, 0.13]))).lower()
    return "make honey" in text or "collect pollen" in text


def detect_spawn(game):
    """Look around for the spawn pad. Leaves the camera facing so the slot moves work."""
    w = game.rect[2]
    control.tap("pagedown", 11, 0.03)
    control.tap("pageup", 5, 0.03)
    control.tap("i", 5, 0.05)
    found = False
    for _ in range(4):
        control.sleep(0.25)
        if colour_patches(game.grab([0, 0, 1, 0.25]), SPAWN) >= w * w // 3200:
            found = True
            break
        control.tap(".", 4, 0.03)
    control.tap("pageup", 2, 0.03)
    control.tap("o", 5, 0.05)
    return found


def face_away_from_hive(game):
    """Spin the camera until the hive fills the bottom of the screen, then turn around."""
    w = game.rect[2]
    looking_down = False
    for i in range(4):
        control.sleep(0.3)
        if colour_patches(game.grab([0, 0.75, 1, 1]), HIVE) >= w * w // 3200:
            control.tap(".", 4, 0.03)
            if looking_down:
                control.tap("pageup")
            control.tap("o", 5, 0.05)
            return True
        control.tap(".", 4, 0.03)
        if i == 1:
            looking_down = True
            control.tap("pagedown")
    if looking_down:
        control.tap("pageup")
    return False


def after_reset(game, cfg):
    from .field import normalize_camera
    tile = 4 / cfg["move_speed"]
    slot = cfg["hive_slot"]
    from .hive import at_hive as on_hive_pad      # quick picture check (Natro)
    normalize_camera()
    if cfg.get("spawn_at_hive", True):
        pass                                     # you respawn on your hive: go straight on
    elif not (on_hive_pad(game) or at_hive(game)) and 1 <= slot <= 6 and detect_spawn(game):
        control.log("Walking from the spawn to your hive")
        control.tap("o", 8, 0.05)
        for keys, tiles in SLOT_MOVES[slot - 1]:
            control.hold(keys, tiles * tile)
        control.sleep(0.5)
    if face_away_from_hive(game):
        return True
    control.log("Couldn't line the camera up with your hive - the route may be off")
    return False
