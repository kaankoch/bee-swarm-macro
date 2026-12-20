"""Bee Swarm Macro - control panel. Run start.bat (or: python main.py)."""
import queue
import threading
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

import keyboard

from bssmacro import bot, config, control, patterns, paths, tokens


class App:
    def __init__(self, root):
        self.root = root
        self.cfg = config.load()
        self.logs = queue.Queue()
        self.thread = None
        control.set_logger(self.logs.put)

        root.title("Bee Swarm Macro")
        root.attributes("-topmost", True)
        root.resizable(False, False)
        f = ttk.Frame(root, padding=10)
        f.grid()

        fields = sorted(set(config.FIELDS) | set(paths.available()) - {"hive nudge"})
        fields = [x for x in fields if not x.startswith("quest ")]
        self.field = self._combo(f, 0, "Field", fields, self.cfg["field"])
        self.pattern = self._combo(f, 1, "Pattern", patterns.NAMES, self.cfg["pattern"])
        self.size = self._spin(f, 2, "Pattern size", self.cfg["pattern_size"], 0.3, 3.0, 0.1)
        self.minutes = self._spin(f, 3, "Gather minutes", self.cfg["gather_minutes"], 1, 120, 1)
        self.convert = self._spin(f, 4, "Make honey at %", self.cfg["convert_at_percent"], 10, 100, 5)
        self.slot = self._spin(f, 5, "Hive slot (0 = any)", self.cfg["hive_slot"], 0, 6, 1)

        tok = ttk.LabelFrame(f, text="Token AI - grab these tokens", padding=6)
        tok.grid(row=6, column=0, columnspan=2, sticky="we", pady=6)
        self.tok_on = tk.BooleanVar(value=self.cfg["tokens"]["enabled"])
        ttk.Checkbutton(tok, text="On", variable=self.tok_on).grid(row=0, column=0, sticky="w")
        self.tok_vars = {}
        names = tokens.available_tokens()
        if not names:
            ttk.Label(tok, text="No token pictures yet - run tools\\capture_template.py").grid(
                row=1, column=0, columnspan=3, sticky="w")
        for i, name in enumerate(names):
            v = tk.BooleanVar(value=name in self.cfg["tokens"]["wanted"])
            ttk.Checkbutton(tok, text=name, variable=v).grid(row=1 + i // 3, column=i % 3, sticky="w")
            self.tok_vars[name] = v

        q = ttk.LabelFrame(f, text="AFK quests", padding=6)
        q.grid(row=7, column=0, columnspan=2, sticky="we")
        self.q_on = tk.BooleanVar(value=self.cfg["quests"]["enabled"])
        ttk.Checkbutton(q, text="Do quests", variable=self.q_on).grid(row=0, column=0, sticky="w")
        givers = ["black_bear", "brown_bear", "mother_bear", "panda_bear", "science_bear",
                  "polar_bear", "spirit_bear", "bucko_bee", "riley_bee", "honey_bee"]
        self.giver = ttk.Combobox(q, values=givers, width=16)
        self.giver.set(self.cfg["quests"]["giver"])
        self.giver.grid(row=0, column=1, padx=6)

        b = ttk.Frame(f)
        b.grid(row=8, column=0, columnspan=2, pady=8)
        hk = self.cfg["hotkeys"]
        ttk.Button(b, text=f"Start ({hk['start'].upper()})", command=self.start).grid(row=0, column=0, padx=4)
        ttk.Button(b, text=f"Stop ({hk['stop'].upper()})", command=self.stop).grid(row=0, column=1, padx=4)

        self.log = ScrolledText(f, width=58, height=12, state="disabled", font=("Consolas", 9))
        self.log.grid(row=9, column=0, columnspan=2)

        keyboard.add_hotkey(hk["start"], lambda: root.after(0, self.start))
        keyboard.add_hotkey(hk["stop"], self.stop)
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.after(100, self.pump)
        self.logs.put("Ready. Open Bee Swarm, then press Start.")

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

    def _save(self):
        c = self.cfg
        c["field"] = self.field.get().strip().lower()
        c["pattern"] = self.pattern.get()
        c["pattern_size"] = float(self.size.get())
        c["gather_minutes"] = float(self.minutes.get())
        c["convert_at_percent"] = float(self.convert.get())
        c["hive_slot"] = int(float(self.slot.get()))
        c["tokens"]["enabled"] = self.tok_on.get()
        c["tokens"]["wanted"] = [n for n, v in self.tok_vars.items() if v.get()]
        c["quests"]["enabled"] = self.q_on.get()
        c["quests"]["giver"] = self.giver.get().strip().lower()
        config.save(c)

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        try:
            self._save()
        except ValueError as e:
            self.logs.put(f"Check your settings: {e}")
            return
        control.reset_stop()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        try:
            bot.run(self.cfg)
        except control.StopMacro:
            control.log("Stopped.")
        except Exception as e:  # show the problem instead of crashing silently
            control.log(f"Error: {e}")
        finally:
            control.release_all()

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


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
