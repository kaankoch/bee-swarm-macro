"""A see-through layer over the game that draws a box and a name around each token
the AI sees. It is click-through, and hidden from screenshots so it never confuses
the token finder or the text reader."""
import ctypes
import tkinter as tk

user32 = ctypes.windll.user32
KEY = "#010203"  # this colour becomes fully transparent
COLOURS = {"target": "#FFC531", "seen": "#4FC3F7", "skip": "#8A8A8A"}


class Overlay:
    def __init__(self, root):
        self.root = root
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=KEY)
        self.win.attributes("-transparentcolor", KEY)
        vx, vy = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
        vw, vh = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
        self.origin = (vx, vy)
        self.win.geometry(f"{vw}x{vh}+{vx}+{vy}")
        self.canvas = tk.Canvas(self.win, bg=KEY, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.win.update_idletasks()
        hwnd = int(self.win.wm_frame(), 16)
        GWL_EXSTYLE, LAYERED, TRANSPARENT, TOOLWINDOW, NOACTIVATE = -20, 0x80000, 0x20, 0x80, 0x8000000
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | LAYERED | TRANSPARENT | TOOLWINDOW | NOACTIVATE)
        user32.SetWindowDisplayAffinity(hwnd, 0x11)  # WDA_EXCLUDEFROMCAPTURE
        self.win.withdraw()

    def show(self, boxes):
        """Thread-safe: boxes = [(x1, y1, x2, y2, name, kind)] in screen pixels."""
        self.root.after(0, self._draw, list(boxes))

    def _draw(self, boxes):
        c = self.canvas
        c.delete("all")
        if not boxes:
            self.win.withdraw()
            return
        ox, oy = self.origin
        for x1, y1, x2, y2, name, kind in boxes:
            col = COLOURS[kind]
            x1, y1, x2, y2 = x1 - ox, y1 - oy, x2 - ox, y2 - oy
            c.create_rectangle(x1, y1, x2, y2, outline=col, width=3 if kind == "target" else 2,
                               dash=(4, 3) if kind == "skip" else None)
            label = {"target": f"→ {name}", "skip": f"{name} (skip)", "seen": name}[kind]
            t = c.create_text(x1 + 4, y1 - 4, text=label, anchor="sw", fill="#101010",
                              font=("Segoe UI Semibold", 10))
            bx1, by1, bx2, by2 = c.bbox(t)
            bg = c.create_rectangle(bx1 - 4, by1 - 1, bx2 + 4, by2 + 1, fill=col, outline=col)
            c.tag_raise(t, bg)
        self.win.deiconify()
        self.win.attributes("-topmost", True)
