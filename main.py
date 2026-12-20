"""Bee Swarm Macro - the app window."""
import base64
import ctypes
import queue
import sys
import threading
import tkinter as tk
from tkinter import simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

import cv2
import keyboard
import sv_ttk

from bssmacro import bot, config, control, field, mobs, patterns, paths, tokens, wizard
from bssmacro.gamedata import COMMON_TOKENS, MOBS, SPOT_ICONS, SPOTS, SPRINKLERS
from bssmacro.overlay import Overlay
from bssmacro.window import Game

GIVERS = ["black_bear", "brown_bear", "polar_bear", "bucko_bee", "riley_bee", "honey_bee",
          "mother_bear", "panda_bear", "science_bear", "spirit_bear"]
LOG_COLOURS = {"dark": ("#1f1f1f", "#e8e8e8"), "light": ("#fbfbfb", "#1b1b1b")}


def dark_title_bar(win, dark):
    try:
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        val = ctypes.c_int(1 if dark else 0)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), 4)
        win.withdraw()
        win.deiconify()  # repaint the title bar
    except Exception:
        pass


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
        root.minsize(600, 720)
        root.attributes("-topmost", True)
        sv_ttk.set_theme(self.cfg["theme"])
        self._styles()

        self.overlay = Overlay(root)
        outer = ttk.Frame(root, padding=(16, 12))
        outer.pack(fill="both", expand=True)

        # header
        head = ttk.Frame(outer)
        head.pack(fill="x")
        ttk.Label(head, text="🐝  Bee Swarm Macro", style="Title.TLabel").pack(side="left")
        hk = self.cfg["hotkeys"]
        ttk.Button(head, text=f"■  Stop  {hk['stop'].upper()}", command=self.stop).pack(side="right")
        ttk.Button(head, text=f"▶  Start  {hk['start'].upper()}", style="Accent.TButton",
                   command=self.start).pack(side="right", padx=8)
        self.night = tk.BooleanVar(value=self.cfg["theme"] == "dark")
        ttk.Checkbutton(head, text="Night mode", style="Switch.TCheckbutton", variable=self.night,
                        command=self.toggle_theme).pack(side="right", padx=12)

        nb = ttk.Notebook(outer)
        nb.pack(fill="both", expand=True, pady=(12, 8))
        self._tab_gather(nb)
        self._tab_sprinkler(nb)
        self._tab_tokens(nb)
        self._tab_quests(nb)
        self._tab_setup(nb)

        self.log = ScrolledText(outer, height=6, state="disabled", font=("Cascadia Mono", 9),
                                wrap="word", relief="flat", borderwidth=8)
        self.log.pack(fill="x")
        self._log_colours()

        keyboard.add_hotkey(hk["start"], lambda: root.after(0, self.start))
        keyboard.add_hotkey(hk["stop"], self.stop)
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.after(100, self.pump)
        root.after(200, lambda: dark_title_bar(root, self.cfg["theme"] == "dark"))
        root.after(1000, self.refresh_mobs)
        self.logs.put("First time? Open the Setup tab. Then open Bee Swarm and press Start.")

    # ---------- small helpers ----------
    def _styles(self):
        """Our own styles; the theme wipes them when it switches, so this runs after every switch."""
        st = ttk.Style()
        st.configure("Spot.TButton", font=("Segoe UI Symbol", 15), padding=(6, 4))
        st.configure("Spot.Accent.TButton", font=("Segoe UI Symbol", 15), padding=(6, 4))
        st.configure("Title.TLabel", font=("Segoe UI Semibold", 17))
        st.configure("Hint.TLabel", font=("Segoe UI", 9), foreground="#8a8a8a")

    def _row(self, parent, row, label, widget, hint=None):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=4, padx=(0, 12))
        widget.grid(row=row, column=1, sticky="w", pady=4)
        if hint:
            ttk.Label(parent, text=hint, style="Hint.TLabel").grid(row=row, column=2, sticky="w", padx=8)
        return widget

    def _combo(self, parent, values, value, width=20):
        c = ttk.Combobox(parent, values=values, width=width, state="readonly")
        c.set(value)
        return c

    def _spin(self, parent, value, lo, hi, inc, width=8):
        v = tk.StringVar(value=str(value))
        s = ttk.Spinbox(parent, from_=lo, to=hi, increment=inc, textvariable=v, width=width)
        s.var = v
        return s

    def _card(self, parent, title):
        f = ttk.LabelFrame(parent, text=title, padding=12)
        f.pack(fill="x", pady=(0, 10))
        return f

    # ---------- tabs ----------
    def _tab_gather(self, nb):
        tab = ttk.Frame(nb, padding=12)
        nb.add(tab, text="Gather")
        c = self.cfg
        top = self._card(tab, "Field")
        self.field = self._row(top, 0, "Field", self._combo(top, config.FIELDS, c["field"]))
        self.field.bind("<<ComboboxSelected>>", lambda e: self._show_spot())
        self.pattern = self._row(top, 1, "Pattern", self._combo(top, patterns.NAMES, c["pattern"]))
        self.size = self._row(top, 2, "Pattern size", self._spin(top, c["pattern_size"], 0.3, 3, 0.1))
        self.minutes = self._row(top, 3, "Gather minutes", self._spin(top, c["gather_minutes"], 1, 120, 1))
        self.convert = self._row(top, 4, "Make honey at", self._spin(top, c["convert_at_percent"], 10, 100, 5),
                                 "% full")

        row = ttk.Frame(tab)
        row.pack(fill="x")
        spot = ttk.LabelFrame(row, text="Where in the field", padding=12)
        spot.pack(side="left", fill="y", padx=(0, 10))
        grid = ttk.Frame(spot)
        grid.pack()
        self.spot_btns = {}
        for i, (name, icon) in enumerate(zip(SPOTS, SPOT_ICONS)):
            b = ttk.Button(grid, text=icon, width=3, style="Spot.TButton",
                           command=lambda n=name: self._set_spot(n))
            b.grid(row=i // 3, column=i % 3, padx=2, pady=2)
            self.spot_btns[name] = b
        self.spot_label = ttk.Label(spot, text="")
        self.spot_label.pack(pady=(6, 0))
        ttk.Label(spot, text="Directions are as seen from your hive,\nlooking out at the map (how your\n"
                  "camera faces right after a reset).", style="Hint.TLabel", justify="center").pack(pady=(4, 0))
        dist = ttk.Frame(spot)
        dist.pack(pady=(8, 0))
        ttk.Label(dist, text="Distance from middle").pack(side="left")
        self.spot_dist = self._spin(dist, c["spot_distance"], 1, 10, 1, 4)
        self.spot_dist.pack(side="left", padx=6)
        self._show_spot()

        cam = ttk.LabelFrame(row, text="Camera", padding=12)
        cam.pack(side="left", fill="both", expand=True)
        self.view = self._combo(cam, list(field.VIEWS) + ["Custom"], c["camera"]["view"], 14)
        self.view.grid(row=0, column=0, columnspan=2, sticky="w")
        self.view.bind("<<ComboboxSelected>>", lambda e: self._view_changed())
        ttk.Label(cam, text="Tilt (0 = top-down, 11 = flat)").grid(row=1, column=0, columnspan=2,
                                                                     sticky="w", pady=(10, 0))
        self.tilt = tk.IntVar(value=c["camera"]["tilt"])
        ttk.Scale(cam, from_=0, to=11, variable=self.tilt, command=lambda v: self._tilt_moved()).grid(
            row=2, column=0, sticky="we")
        self.tilt_txt = ttk.Label(cam, width=3)
        self.tilt_txt.grid(row=2, column=1)
        ttk.Label(cam, text="Zoom out").grid(row=3, column=0, sticky="w", pady=(10, 0))
        self.zoom = tk.IntVar(value=c["camera"]["zoom_out"])
        ttk.Scale(cam, from_=0, to=10, variable=self.zoom,
                  command=lambda v: self.zoom_txt.config(text=int(float(v)))).grid(row=4, column=0, sticky="we")
        self.zoom_txt = ttk.Label(cam, text=c["camera"]["zoom_out"], width=3)
        self.zoom_txt.grid(row=4, column=1)
        cam.columnconfigure(0, weight=1)
        ttk.Label(cam, text="Set when you arrive in a field.\nIf you change it, redo step 2 of\n"
                  "Calibrate so the token AI knows\nwhere your character is.",
                  style="Hint.TLabel").grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self._view_changed(init=True)

    def _tab_sprinkler(self, nb):
        tab = ttk.Frame(nb, padding=12)
        nb.add(tab, text="Sprinkler")
        s = self.cfg["sprinkler"]
        card = self._card(tab, "Sprinkler")
        self.spr_type = self._row(card, 0, "Your sprinkler", self._combo(card, list(SPRINKLERS), s["type"], 24))
        self.spr_slot = self._row(card, 1, "Hotbar slot", self._spin(card, s["slot"], 1, 7, 1, 4),
                                  "the number key it's on")
        self.spr_info = ttk.Label(card, style="Hint.TLabel")
        self.spr_info.grid(row=2, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.spr_type.bind("<<ComboboxSelected>>", lambda e: self._spr_info())
        self._spr_info()
        ttk.Label(tab, text="Sprinklers are placed every time you arrive at a field, starting at the\n"
                  "spot you picked in the Gather tab. Multi-sprinkler types are placed in\n"
                  "Natro Macro's square layout, jumping so they don't land under you.",
                  style="Hint.TLabel", justify="left").pack(anchor="w")

    def _tab_tokens(self, nb):
        tab = ttk.Frame(nb, padding=12)
        nb.add(tab, text="Tokens")
        t = self.cfg["tokens"]
        top = ttk.Frame(tab)
        top.pack(fill="x", pady=(0, 8))
        self.tok_on = tk.BooleanVar(value=t["enabled"])
        ttk.Checkbutton(top, text="Token AI", style="Switch.TCheckbutton", variable=self.tok_on).pack(side="left")
        self.tok_boxes = tk.BooleanVar(value=t["show_boxes"])
        ttk.Checkbutton(top, text="Show boxes around tokens", style="Switch.TCheckbutton",
                        variable=self.tok_boxes).pack(side="left", padx=16)
        ttk.Button(top, text="＋ Add token picture", command=self.add_token).pack(side="right")

        body = ttk.Frame(tab)
        body.pack(fill="both", expand=True)
        self.tok_tree = ttk.Treeview(body, columns=("rank", "token", "grab"), show="headings", height=9,
                                     selectmode="browse")
        for col, txt, w in (("rank", "#", 40), ("token", "Token", 200), ("grab", "Grab it?", 110)):
            self.tok_tree.heading(col, text=txt)
            self.tok_tree.column(col, width=w, anchor="w" if col == "token" else "center")
        self.tok_tree.pack(side="left", fill="both", expand=True)
        side = ttk.Frame(body, padding=(10, 0))
        side.pack(side="left", fill="y")
        ttk.Button(side, text="▲  Higher", command=lambda: self._tok_move(-1)).pack(fill="x")
        ttk.Button(side, text="▼  Lower", command=lambda: self._tok_move(1)).pack(fill="x", pady=6)
        ttk.Button(side, text="Grab / Skip", command=self._tok_toggle).pack(fill="x")
        ttk.Label(tab, text="It always goes for the highest token on screen first and never walks to "
                  "skipped ones.\nOn screen: gold box = going for it, blue = seen, grey dashed = skipped.",
                  style="Hint.TLabel", justify="left").pack(anchor="w", pady=(8, 0))
        self.tok_order = tokens.ordered(self.cfg)
        self.tok_skip = set(t["skip"])
        self._tok_fill()

    def _tab_quests(self, nb):
        tab = ttk.Frame(nb, padding=12)
        nb.add(tab, text="Quests & Mobs")
        q = self.cfg["quests"]
        card = self._card(tab, "AFK quests")
        self.q_on = tk.BooleanVar(value=q["enabled"])
        ttk.Checkbutton(card, text="Do quests from", style="Switch.TCheckbutton",
                        variable=self.q_on).grid(row=0, column=0, sticky="w")
        self.giver = self._combo(card, GIVERS, q["giver"], 16)
        self.giver.grid(row=0, column=1, padx=10)
        ttk.Label(card, text="Kill quests go to the field where that mob is back.", style="Hint.TLabel").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))

        m = self.cfg["mobs"]
        card = self._card(tab, "Mobs")
        self.mob_on = tk.BooleanVar(value=m["enabled"])
        ttk.Checkbutton(card, text="Kill mobs when they respawn (even without a quest)",
                        style="Switch.TCheckbutton", variable=self.mob_on).grid(row=0, column=0, columnspan=3,
                                                                              sticky="w")
        self.mob_vars = {}
        for i, mob in enumerate(MOBS):
            v = tk.BooleanVar(value=m["hunt"].get(mob, False))
            ttk.Checkbutton(card, text=mob.title(), variable=v).grid(row=1 + i // 3, column=i % 3, sticky="w",
                                                                      pady=2, padx=(0, 18))
            self.mob_vars[mob] = v
        r = ttk.Frame(card)
        r.grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Label(r, text="Monster respawn buffs").pack(side="left")
        self.respawn = self._spin(r, m["respawn_reduction"], 0, 60, 1, 4)
        self.respawn.pack(side="left", padx=6)
        ttk.Label(r, text="% (Vicious Bee, amulets...)", style="Hint.TLabel").pack(side="left")

        self.mob_tree = ttk.Treeview(tab, columns=("mob", "field", "count", "when"), show="headings", height=7)
        for col, txt, w in (("mob", "Mob", 120), ("field", "Field", 120), ("count", "How many", 80),
                            ("when", "Back in", 120)):
            self.mob_tree.heading(col, text=txt)
            self.mob_tree.column(col, width=w, anchor="w")
        self.mob_tree.pack(fill="both", expand=True)

    def _tab_setup(self, nb):
        tab = ttk.Frame(nb, padding=12)
        nb.add(tab, text="Setup")
        c = self.cfg
        card = self._card(tab, "You")
        self.slot = self._row(card, 0, "Hive slot", self._spin(card, c["hive_slot"], 1, 6, 1, 4),
                              "1 = the hive nearest the ramp")
        self.speed = self._row(card, 1, "Move speed", self._spin(card, c["move_speed"], 10, 80, 0.5),
                               "from your stats, without buffs")
        self.jump = self._row(card, 2, "Jump power", self._spin(card, c["jump_power"], 10, 200, 1),
                              "from your stats")
        ttk.Label(card, text="Routes, patterns, sprinkler spacing and token walking are all timed from your "
                  "move speed.\nJump power sets how long to jump before dropping a sprinkler (it also "
                  "corrects itself).", style="Hint.TLabel", justify="left").grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))

        card = self._card(tab, "Screen")
        ttk.Button(card, text="Calibrate screen", style="Accent.TButton", command=self.calibrate).pack(
            side="left")
        ttk.Label(card, text="Shows the app where the backpack, quests\nand your character are on your screen.",
                  style="Hint.TLabel").pack(side="left", padx=12)

        card = self._card(tab, "Routes (optional)")
        ttk.Label(card, text="Routes to every field are built in (from Natro Macro). Record your own\n"
                  "only if one doesn't work for you: press F6 in game, walk there, press F7.",
                  style="Hint.TLabel", justify="left").pack(anchor="w")
        b = ttk.Frame(card)
        b.pack(anchor="w", pady=(8, 0))
        ttk.Button(b, text="Record route to selected field", command=self.record_field).pack(side="left")
        ttk.Button(b, text="Record route to quest giver", command=self.record_bear).pack(side="left", padx=8)

    # ---------- gather tab logic ----------
    def _set_spot(self, name):
        self.cfg["spots"][self.field.get()] = name
        self._show_spot()

    def _show_spot(self):
        cur = self.cfg["spots"].get(self.field.get(), "Center")
        for name, b in self.spot_btns.items():
            b.configure(style="Spot.Accent.TButton" if name == cur else "Spot.TButton")
        self.spot_label.configure(text=f"{self.field.get().title()}: {cur.lower()}")

    def _view_changed(self, init=False):
        v = self.view.get()
        if v in field.VIEWS and not init:
            self.tilt.set(field.VIEWS[v])
        self.tilt_txt.configure(text=self.tilt.get())

    def _tilt_moved(self):
        self.tilt.set(int(round(self.tilt.get())))
        self.tilt_txt.configure(text=self.tilt.get())
        match = [k for k, v in field.VIEWS.items() if v == self.tilt.get()]
        self.view.set(match[0] if match else "Custom")

    def _spr_info(self):
        n = SPRINKLERS[self.spr_type.get()]
        self.spr_info.configure(text="No sprinkler will be placed." if n == 0 else
                                f"Places {n} sprinkler{'s' if n > 1 else ''} each time you arrive at a field.")

    # ---------- tokens tab logic ----------
    def _tok_fill(self, select=None):
        self.tok_tree.delete(*self.tok_tree.get_children())
        if not self.tok_order:
            self.tok_tree.insert("", "end", values=("", "No tokens yet - add a picture", ""))
        rank = 0
        for name in self.tok_order:
            skip = name in self.tok_skip
            if not skip:
                rank += 1
            self.tok_tree.insert("", "end", iid=name,
                                 values=("–" if skip else rank, name, "Skip" if skip else "✔ Grab"))
        if select:
            self.tok_tree.selection_set(select)

    def _tok_sel(self):
        s = self.tok_tree.selection()
        return s[0] if s and s[0] in self.tok_order else None

    def _tok_move(self, d):
        n = self._tok_sel()
        if not n:
            return
        i = self.tok_order.index(n)
        j = max(0, min(len(self.tok_order) - 1, i + d))
        self.tok_order.insert(j, self.tok_order.pop(i))
        self._tok_fill(n)

    def _tok_toggle(self):
        n = self._tok_sel()
        if n:
            self.tok_skip ^= {n}
            self._tok_fill(n)

    # ---------- mobs tab logic ----------
    def refresh_mobs(self):
        try:
            cfg = {**self.cfg, "mobs": {**self.cfg["mobs"],
                                        "respawn_reduction": float(self.respawn.var.get() or 0)}}
        except ValueError:
            cfg = self.cfg
        self.mob_tree.delete(*self.mob_tree.get_children())
        for mob, fld, left in mobs.status(cfg):
            when = "ready now" if left == 0 else f"{int(left // 60)}m {int(left % 60):02d}s"
            self.mob_tree.insert("", "end", values=(mob.title(), fld.title(), MOBS[mob]["fields"][fld], when))
        self.root.after(5000, self.refresh_mobs)

    # ---------- theme ----------
    def toggle_theme(self):
        theme = "dark" if self.night.get() else "light"
        self.cfg["theme"] = theme
        sv_ttk.set_theme(theme)
        self._styles()
        self._log_colours()
        self._show_spot()
        dark_title_bar(self.root, theme == "dark")
        config.save(self.cfg)

    def _log_colours(self):
        bg, fg = LOG_COLOURS[self.cfg["theme"]]
        self.log.configure(bg=bg, fg=fg, insertbackground=fg)

    # ---------- running things in the background ----------
    def _save(self):
        c = self.cfg
        c["field"] = self.field.get()
        c["pattern"] = self.pattern.get()
        c["pattern_size"] = float(self.size.var.get())
        c["gather_minutes"] = float(self.minutes.var.get())
        c["convert_at_percent"] = float(self.convert.var.get())
        c["spot_distance"] = int(float(self.spot_dist.var.get()))
        c["camera"] = {"view": self.view.get(), "tilt": int(self.tilt.get()), "zoom_out": int(self.zoom.get())}
        c["sprinkler"] = {"type": self.spr_type.get(), "slot": int(float(self.spr_slot.var.get()))}
        c["tokens"]["enabled"] = self.tok_on.get()
        c["tokens"]["show_boxes"] = self.tok_boxes.get()
        c["tokens"]["priority"] = list(self.tok_order)
        c["tokens"]["skip"] = sorted(self.tok_skip)
        c["quests"]["enabled"] = self.q_on.get()
        c["quests"]["giver"] = self.giver.get()
        c["mobs"]["enabled"] = self.mob_on.get()
        c["mobs"]["hunt"] = {m: v.get() for m, v in self.mob_vars.items()}
        c["mobs"]["respawn_reduction"] = float(self.respawn.var.get())
        c["hive_slot"] = int(float(self.slot.var.get()))
        c["move_speed"] = float(self.speed.var.get())
        c["jump_power"] = float(self.jump.var.get())
        if not 1 <= c["hive_slot"] <= 6 or c["move_speed"] <= 0 or not 1 <= c["sprinkler"]["slot"] <= 7:
            raise ValueError("hive slot must be 1-6, hotbar slot 1-7 and move speed above 0")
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
                self.overlay.show([])
                if after:
                    self.root.after(0, after)

        self.worker = threading.Thread(target=run, daemon=True)
        self.worker.start()

    def start(self):
        self._go(lambda: bot.run(self.cfg, self.overlay.show))

    def calibrate(self):
        self._go(lambda: wizard.calibrate(Game(), self.cfg, self.logs.put))

    def record_field(self):
        name = self.field.get()
        self._go(lambda: wizard.record_route(Game(), self.cfg, name, self.cfg["hive_slot"], self.logs.put))

    def record_bear(self):
        name = "quest_" + self.giver.get()
        self._go(lambda: wizard.record_route(Game(), self.cfg, name, self.cfg["hive_slot"], self.logs.put))

    def add_token(self):
        name = simpledialog.askstring(
            "Add token", "Which token?\nFor example: " + ", ".join(COMMON_TOKENS[:8]), parent=self.root)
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
        name = path.stem.rsplit("_", 1)[0] if path.stem[-1].isdigit() and "_" in path.stem else path.stem
        if name not in self.tok_order:
            self.tok_order.append(name)
        self._tok_fill(name)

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
        try:
            self._save()
        except ValueError:
            pass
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
                                cursor="crosshair", highlightthickness=0)
        self.canvas.pack()
        self.canvas.create_image(0, 0, image=self.photo, anchor="nw")
        bar = ttk.Frame(self.win, padding=8)
        bar.pack(fill="x")
        ttk.Button(bar, text="Save", style="Accent.TButton", command=self.save).pack(side="right", padx=4)
        ttk.Button(bar, text="Cancel", command=self.win.destroy).pack(side="right", padx=4)
        self.rect = None
        self.start = None
        self.canvas.bind("<ButtonPress-1>", self.down)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.win.bind("<Return>", lambda e: self.save())

    def down(self, e):
        self.start = (e.x, e.y)
        if self.rect:
            self.canvas.delete(self.rect)
        self.rect = self.canvas.create_rectangle(e.x, e.y, e.x, e.y, outline="#FFC531", width=2)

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
    """Used after building the .exe to check the packaged parts work."""
    import numpy as np
    from bssmacro import actions, ocr
    img = np.full((50, 400, 3), 30, np.uint8)
    cv2.putText(img, "45,000/50,000", (8, 33), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    pct = actions.parse_backpack(" ".join(ocr.read_lines(img)))
    (config.ROOT / "selftest.txt").write_text(
        f"backpack={pct} routes={len(paths.NATRO)} theme={sv_ttk.__name__}\n")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
        sys.exit(0)
    root = tk.Tk()
    App(root)
    root.mainloop()
