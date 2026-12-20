"""Find the Roblox window and take screenshots of it."""
import ctypes
import ctypes.wintypes as wt
import threading

import mss
import numpy as np

user32 = ctypes.windll.user32
try:  # real pixel coordinates on scaled (125%, 150%) displays
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

_local = threading.local()


def _sct():
    if not hasattr(_local, "sct"):
        _local.sct = mss.mss()
    return _local.sct


def find_roblox():
    return user32.FindWindowW(None, "Roblox") or None


class Game:
    def __init__(self):
        self.hwnd = find_roblox()
        if not self.hwnd:
            raise RuntimeError("Roblox window not found. Open Bee Swarm Simulator first.")

    def focus(self):
        if user32.IsIconic(self.hwnd):
            user32.ShowWindow(self.hwnd, 9)  # restore
        user32.SetForegroundWindow(self.hwnd)

    @property
    def rect(self):
        """(left, top, width, height) of the game area on screen."""
        r = wt.RECT()
        user32.GetClientRect(self.hwnd, ctypes.byref(r))
        pt = wt.POINT(0, 0)
        user32.ClientToScreen(self.hwnd, ctypes.byref(pt))
        return pt.x, pt.y, r.right - r.left, r.bottom - r.top

    def to_screen(self, fx, fy):
        """Turn a fraction of the game area (0..1) into screen pixels."""
        x, y, w, h = self.rect
        return x + fx * w, y + fy * h

    def to_fraction(self, sx, sy):
        x, y, w, h = self.rect
        return (sx - x) / w, (sy - y) / h

    def grab(self, region=None):
        """Screenshot as a BGR numpy array. region = [x1, y1, x2, y2] fractions."""
        x, y, w, h = self.rect
        if region:
            x1, y1, x2, y2 = region
            box = {"left": int(x + x1 * w), "top": int(y + y1 * h),
                   "width": max(1, int((x2 - x1) * w)), "height": max(1, int((y2 - y1) * h))}
        else:
            box = {"left": x, "top": y, "width": w, "height": h}
        img = np.array(_sct().grab(box))
        return img[:, :, :3].copy()


def cursor_pos():
    pt = wt.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y
