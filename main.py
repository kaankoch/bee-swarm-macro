"""Bee Swarm Macro - the app window."""
import base64
import queue
import sys
import threading
import tkinter as tk
from tkinter import simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

import cv2
import keyboard

from bssmacro import bot, config, control, patterns, paths, tokens, wizard
from bssmacro.window import Game

GIVERS = ["black_bear", "brown_bear", "mother_bear", "panda_bear", "science_bear",
          "polar_bear", "spirit_bear", "bucko_bee", "riley_bee", "honey_bee"]


class App:
    def __init__(self, root):
        self.root = root
        self.cfg = config.load()
        self.logs = queue.Queue()
        self.worker = None
        control.set_logger(self.logs.put)
        for d in (config.PATHS_DIR, config.TOKENS_DIR):
            d.mkdir(parents=True, exist_ok=True)

        root.title("Bee Swarm Macro")
        root.attributes("-topmost", True)
        root.resizable(False, False)
        f = ttk.Frame(root, padding=10)
        f.grid()
        self.f = f

        s = ttk.LabelFrame(f, text="First-time setup", padding=6)
        s.grid(row=0, column=0, columnspan=2, sticky="we", pady=(0, 6))
        ttk.Button(s, text="1. Calibrate screen", command=self.calibrate).grid(row=0, column=0, padx=2)
        ttk.Button(s, text="2. Add token picture", command=self.add_token).grid(row=0, column=1, padx=2)
        ttk.Label(s, text="Routes to all fields are built in (from Natro Macro). Optional:").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Button(s, text="Record my own field route", command=self.record_field).grid(row=2, column=0, padx=2)
        ttk.Button(s, text="Record my own quest route", command=self.record_bear).grid(row=2, column=1, padx=2)

        self.field = self._combo(f, 1, "Field", self._fields(), self.cfg["field"])
        self.pattern = self._combo(f, 2, "Pattern", patterns.NAMES, self.cfg["pattern"])
        self.size = self._spin(f, 3, "Pattern size", self.cfg["pattern_size"], 0.3, 3.0, 0.1)
        self.minutes = self._spin(f, 4, "Gather minutes", self.cfg["gather_minutes"], 1, 120, 1)
        self.convert = self._spin(f, 5, "Make honey at %", self.cfg["convert_at_percent"], 10, 100, 5)
        self.slot = self._spin(f, 6, "Your hive slot (1-6)", self.cfg["hive_slot"], 1, 6, 1)
        self.speed = self._spin(f, 7, "Move speed (from your stats)", self.cfg["move_speed"], 10, 60, 0.5)

        self.tok_on = tk.BooleanVar(value=self.cfg["tokens"]["enabled"])
        self.tok_vars = {}
        self.tok_frame = None
        self._build_tokens()

        q = ttk.LabelFrame(f, text="AFK quests", padding=6)
        q.grid(row=9, column=0, columnspan=2, sticky="we")
        self.q_on = tk.BooleanVar(value=self.cfg["quests"]["enabled"])
        ttk.Checkbutton(q, text="Do quests from", variable=self.q_on).grid(row=0, column=0, sticky="w")
        self.giver = ttk.Combobox(q, values=GIVERS, width=16)
        self.giver.set(self.cfg["quests"]["giver"])
        self.giver.grid(row=0, column=1, padx=6)

        b = ttk.Frame(f)
        b.grid(row=10, column=0, columnspan=2, pady=8)
        hk = self.cfg["hotkeys"]
        ttk.Button(b, text=f"Start ({hk['start'].upper()})", command=self.start).grid(row=0, column=0, padx=4)
        ttk.Button(b, text=f"Stop ({hk['stop'].upper()})", command=self.stop).grid(row=0, column=1, padx=4)

        self.log = ScrolledText(f, width=62, height=13, state="disabled", font=("Consolas", 9), wrap="word")
        self.log.grid(row=11, column=0, columnspan=2)

        keyboard.add_hotkey(hk["start"], lambda: root.after(0, self.start))
        keyboard.add_hotkey(hk["stop"], self.stop)
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.after(100, self.pump)
        self.logs.put("Before your first run: set your hive slot and move speed, then press "
                      "'1. Calibrate screen'. Then open Bee Swarm and press Start.")

    # ---------- layout helpers ----------
    def _fields(self):
        names = set(config.FIELDS) | {p for p in paths.available() if not p.startswith("quest ")}
        return sorted(names)

    def _combo(self, f, row, label, values, value):
        ttk.Label(f, text=label).grid(row=row, column=0, sticky="w")
        c = ttk.Combobox(f, values=values, width=18)
        c.set(value)
        c.grid(row=row, column=1, sticky="w", pady=1)
        return c

    def _spin(self, f, row, label, value, lo, hi, inc):
        ttk.Label(f, text=label).grid(row=row, column=0, sticky="w")
        v = tk.StringVar(value=str(value))
        ttk.Spinbox(f, from_=lo, to=hi, increment=inc, textvariable=v, width=8).grid(
            row=row, column=1, sticky="w", pady=1)
        return v

    def _build_tokens(self):
        wanted = {n for n, v in self.tok_vars.items() if v.get()} or set(self.cfg["tokens"]["wanted"])
        if self.tok_frame:
            self.tok_frame.destroy()
        tok = ttk.LabelFrame(self.f, text="Token AI - grab these tokens", padding=6)
        tok.grid(row=8, column=0, columnspan=2, sticky="we", pady=6)
        self.tok_frame = tok
        ttk.Checkbutton(tok, text="On", variable=self.tok_on).grid(row=0, column=0, sticky="w")
        self.tok_vars = {}
        names = tokens.available_tokens()
        if not names:
            ttk.Label(tok, text='No tokens yet - use "3. Add token picture"').grid(
                row=1, column=0, columnspan=3, sticky="w")
        for i, name in enumerate(names):
            v = tk.BooleanVar(value=name in wanted)
            ttk.Checkbutton(tok, text=name, variable=v).grid(row=1 + i // 3, column=i % 3, sticky="w")
            self.tok_vars[name] = v

    # ---------- running things in the background ----------
    def _save(self):
        c = self.cfg
        c["field"] = self.field.get().strip().lower()
        c["pattern"] = self.pattern.get()
        c["pattern_size"] = float(self.size.get())
        c["gather_minutes"] = float(self.minutes.get())
        c["convert_at_percent"] = float(self.convert.get())
        c["hive_slot"] = int(float(self.slot.get()))
        c["move_speed"] = float(self.speed.get())
        if not 1 <= c["hive_slot"] <= 6 or c["move_speed"] <= 0:
            raise ValueError("hive slot must be 1-6 and move speed above 0")
        c["tokens"]["enabled"] = self.tok_on.get()
        c["tokens"]["wanted"] = [n for n, v in self.tok_vars.items() if v.get()]
        c["quests"]["enabled"] = self.q_on.get()
        c["quests"]["giver"] = self.giver.get().strip().lower().replace(" ", "_")
        config.save(c)

    def _busy(self):
        if self.worker and self.worker.is_alive():
            self.logs.put("Busy - press Stop (F3) first.")
            return True
        return False

    def _go(self, job, after=None):
        if self._busy():
            return
        try:
            self._save()
        except ValueError as e:
            self.logs.put(f"Check your settings: {e}")
            return
        control.reset_stop()

        def run():
            try:
                job()
            except control.StopMacro:
                control.log("Stopped.")
            except Exception as e:  # show the problem instead of crashing silently
                control.log(f"Error: {e}")
            finally:
                control.release_all()
                if after:
                    self.root.after(0, after)

        self.worker = threading.Thread(target=run, daemon=True)
        self.worker.start()

    def start(self):
        self._go(lambda: bot.run(self.cfg))

    def calibrate(self):
        self._go(lambda: wizard.calibrate(Game(), self.cfg, self.logs.put))

    def _refresh_fields(self):
        self.field.configure(values=self._fields())

    def record_field(self):
        name = self.field.get().strip().lower()
        self._go(lambda: wizard.record_route(Game(), self.cfg, name, self.cfg["hive_slot"], self.logs.put),
                 after=self._refresh_fields)

    def record_bear(self):
        name = "quest_" + self.giver.get().strip().lower().replace(" ", "_")
        self._go(lambda: wizard.record_route(Game(), self.cfg, name, self.cfg["hive_slot"], self.logs.put))

    def add_token(self):
        name = simpledialog.askstring(
            "Add token", "Which token? (for example: haste, precision, inspire, melody, focus)",
            parent=self.root)
        if not name or not name.strip():
            return
        name = name.strip().lower().replace(" ", "_")

        def snap():
            game = Game()
            game.focus()
            for i in (3, 2, 1):
                control.log(f"Stand next to the {name} token... screenshot in {i}")
                control.sleep(1)
            img = game.grab()
            self.root.after(0, lambda: Cropper(self.root, img, name, self._token_saved))

        self._go(snap)

    def _token_saved(self, path):
        self.logs.put(f"Saved {path.name}. Add 2-3 pictures per token for best results.")
        self._build_tokens()

    def stop(self):
        control.request_stop()

    def pump(self):
        while not self.logs.empty():
            self.log.configure(state="normal")
            self.log.insert("end", self.logs.get() + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self.root.after(100, self.pump)

    def quit(self):
        control.request_stop()
        self.root.destroy()


class Cropper:
    """Shows a screenshot; drag a box around the token and press Save."""

    def __init__(self, root, img, name, on_saved):
        self.img, self.name, self.on_saved = img, name, on_saved
        h, w = img.shape[:2]
        self.k = min(1.0, root.winfo_screenwidth() * 0.85 / w, root.winfo_screenheight() * 0.8 / h)
        small = cv2.resize(img, None, fx=self.k, fy=self.k) if self.k < 1 else img
        data = base64.b64encode(cv2.imencode(".png", small)[1].tobytes())
        self.photo = tk.PhotoImage(data=data)

        self.win = tk.Toplevel(root)
        self.win.title(f"Drag a tight box around the {name} token")
        self.win.attributes("-topmost", True)
        self.canvas = tk.Canvas(self.win, width=self.photo.width(), height=self.photo.height(),
                                cursor="crosshair")
        self.canvas.pack()
        self.canvas.create_image(0, 0, image=self.photo, anchor="nw")
        bar = ttk.Frame(self.win, padding=4)
        bar.pack()
        ttk.Button(bar, text="Save", command=self.save).pack(side="left", padx=4)
        ttk.Button(bar, text="Cancel", command=self.win.destroy).pack(side="left", padx=4)
        self.rect = None
        self.start = None
        self.canvas.bind("<ButtonPress-1>", self.down)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.win.bind("<Return>", lambda e: self.save())

    def down(self, e):
        self.start = (e.x, e.y)
        if self.rect:
            self.canvas.delete(self.rect)
        self.rect = self.canvas.create_rectangle(e.x, e.y, e.x, e.y, outline="red", width=2)

    def drag(self, e):
        if self.rect:
            self.canvas.coords(self.rect, *self.start, e.x, e.y)

    def save(self):
        if not self.rect:
            return
        x1, y1, x2, y2 = (int(v / self.k) for v in self.canvas.coords(self.rect))
        x1, x2 = sorted((x1, x2))
        y1, y2 = sorted((y1, y2))
        if x2 - x1 < 5 or y2 - y1 < 5:
            return
        n = 1
        while (config.TOKENS_DIR / (f"{self.name}.png" if n == 1 else f"{self.name}_{n}.png")).exists():
            n += 1
        out = config.TOKENS_DIR / (f"{self.name}.png" if n == 1 else f"{self.name}_{n}.png")
        cv2.imencode(".png", self.img[y1:y2, x1:x2])[1].tofile(str(out))
        self.win.destroy()
        self.on_saved(out)


def selftest():
    """Used after building the .exe to check the packaged text reader works."""
    import numpy as np
    from bssmacro import actions, ocr
    img = np.full((50, 400, 3), 30, np.uint8)
    cv2.putText(img, "45,000/50,000", (8, 33), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    pct = actions.parse_backpack(" ".join(ocr.read_lines(img)))
    from bssmacro import paths
    (config.ROOT / "selftest.txt").write_text(f"backpack={pct} routes={len(paths.NATRO)}\n")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
        sys.exit(0)
    root = tk.Tk()
    App(root)
    root.mainloop()
