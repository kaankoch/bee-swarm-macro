"""Keyboard/mouse input that the macro can stop at any moment (F3)."""
import threading
import time

import pydirectinput

pydirectinput.PAUSE = 0
pydirectinput.FAILSAFE = False


class StopMacro(Exception):
    """Raised inside the bot thread when the user presses Stop."""


_stop = threading.Event()
_held = set()
_mouse_held = False
_logger = print


def set_logger(fn):
    global _logger
    _logger = fn


def log(msg):
    _logger(time.strftime("%H:%M:%S ") + msg)


def request_stop():
    _stop.set()


def reset_stop():
    _stop.clear()


def stopped():
    return _stop.is_set()


def check():
    if _stop.is_set():
        release_all()
        raise StopMacro()


def sleep(seconds):
    end = time.monotonic() + max(0.0, seconds)
    while True:
        check()
        left = end - time.monotonic()
        if left <= 0:
            return
        time.sleep(min(left, 0.03))


def key_down(key):
    check()
    pydirectinput.keyDown(key)
    _held.add(key)


def key_up(key):
    pydirectinput.keyUp(key)
    _held.discard(key)


def release_all():
    global _mouse_held
    for key in list(_held):
        pydirectinput.keyUp(key)
    _held.clear()
    if _mouse_held:
        pydirectinput.mouseUp()
        _mouse_held = False


def held():
    return set(_held)


def set_keys(keys):
    """Switch to holding exactly `keys`, pressing new ones before letting go of old ones,
    so there is never a moment where you stand still."""
    keys = set(keys)
    for k in keys - _held:
        key_down(k)
    for k in list(_held - keys):
        key_up(k)


def tool_down(x, y):
    """Hold the left mouse button (MB1) over the game so your collector keeps swinging."""
    global _mouse_held
    check()
    pydirectinput.moveTo(int(x), int(y))
    if not _mouse_held:
        pydirectinput.mouseDown()
        _mouse_held = True


def tool_up():
    global _mouse_held
    if _mouse_held:
        pydirectinput.mouseUp()
        _mouse_held = False


def tap(key, times=1, gap=0.1):
    for _ in range(times):
        key_down(key)
        time.sleep(0.05)
        key_up(key)
        sleep(gap)


def hold(keys, seconds):
    if isinstance(keys, str):
        keys = (keys,) if keys else ()
    for k in keys:
        key_down(k)
    try:
        sleep(seconds)
    finally:
        for k in keys:
            key_up(k)


def move(x, y):
    check()
    pydirectinput.moveTo(int(x), int(y))
    pydirectinput.moveRel(1, 0)     # Roblox notices the mouse only after it really moves


def wheel(clicks):
    """Mouse wheel: positive = up, negative = down (one notch each)."""
    import ctypes
    for _ in range(abs(int(clicks))):
        check()
        ctypes.windll.user32.mouse_event(0x0800, 0, 0, 120 if clicks > 0 else -120, 0)
        time.sleep(0.03)


def click(x, y):
    check()
    pydirectinput.moveTo(int(x), int(y))
    time.sleep(0.05)
    # Roblox sometimes ignores a click unless the mouse moved a pixel first.
    pydirectinput.moveRel(1, 0)
    pydirectinput.click()
