"""The main loop:
quests -> boosters -> mobs that are back -> walk/cannon to the field -> spot, sprinklers,
camera -> gather (pattern + tokens, back to the start spot every loop) -> make honey -> repeat.

If you die while gathering (not a reset we did), it respawns, goes back to the same
field and carries on with the time that was left.
"""
import time

from . import actions, control, field, hive, mobs, paths, quests
from .gather import Died, Gatherer
from .window import Game


def lowest_graphics(game):
    """Shift+F10 lowers Roblox graphics one step; 10 presses = lowest."""
    game.focus()
    control.key_down("shift")
    try:
        control.tap("f10", 10, 0.05)
    finally:
        control.key_up("shift")
    control.log("Graphics set to lowest")


def gather_field(game, cfg, name, minutes, from_hive=False):
    """Go to a field and gather there for up to `minutes`, coming back after deaths.
    from_hive: we're standing on our hive already (walked home), so no reset needed."""
    end = time.monotonic() + minutes * 60
    realign = cfg["realign_minutes"] * 60
    first = True
    while time.monotonic() < end:
        if not from_hive:
            actions.reset_character(game, cfg)
        from_hive = False
        paths.play(name, cfg)
        fs, cam_spot = field.arrive(game, cfg, name, name, sprinklers=first or cfg["sprinkler_every_trip"])
        first = False
        left = (end - time.monotonic()) / 60
        chunk = min(left, realign / 60) if realign else left
        try:
            result = Gatherer(game, cfg, fs, cam_spot).run(chunk, cfg["convert_at_percent"])
        except Died:
            control.release_all()
            control.log("You died - going back to keep gathering")
            control.sleep(cfg["reset_wait_seconds"])
            continue
        if result == "full":
            return
        if time.monotonic() < end:
            control.log("Re-lining up at the start spot")
    control.log("Gather time is up")


def go_home_and_convert(game, cfg, name):
    """Walk home (no reset) and make honey there. Returns True if we're on the hive now."""
    if cfg["hive"]["walk_home"] and name in paths.HOME:
        if hive.walk_home(game, cfg, name):
            hive.convert(game, cfg)
            return True
    actions.reset_character(game, cfg)
    if hive.at_hive(game):
        hive.convert(game, cfg)
        return True
    actions.convert(game, cfg)
    return False


def check_quests(game, cfg):
    """Returns (field to gather in, mobs the quest needs, boosters, quest tokens)."""
    if not cfg["quests"]["enabled"]:
        return cfg["field"], [], [], []
    tasks = quests.read_quest(game, cfg)
    if not tasks:
        control.log("Couldn't read the quest log - gathering in your normal field")
        return cfg["field"], [], [], []
    if quests.all_done(tasks):
        giver = cfg["quests"]["giver"]
        if paths.exists(f"quest_{giver}"):
            quests.turn_in(game, cfg)
            tasks = quests.read_quest(game, cfg)
        else:
            control.log(f"*** {giver.replace('_', ' ').title()} quest is done! Turn it in yourself, "
                        "then the macro picks up the next one. Gathering meanwhile. ***")
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            except Exception:
                pass
            return cfg["field"], [], [], []
    open_tasks = [t for t in tasks if not t.done]
    need_mobs = [t.target for t in open_tasks if t.kind == "mob"]
    boosters = [t.target for t in open_tasks if t.kind == "booster"]
    want_tokens = [t.target for t in open_tasks if t.kind == "token"]
    for t in open_tasks:
        if t.kind == "other":
            control.log(f"Skipping a task the macro can't do: {t.text[:50]}")
    name = quests.next_field([t for t in tasks if t.kind in ("field", "color", "pollen")], cfg["quests"])
    if name and not paths.unlocked(name, cfg):
        control.log(f"Quest wants {name}, but you need {paths.ZONE_BEES[name]} bees for it")
        name = None
    return name or cfg["field"], need_mobs, boosters, want_tokens


def use_booster(game, cfg, which):
    route = f"booster_{which}"
    if not paths.exists(route):
        return
    control.log(f"Using the {which} field booster for the quest")
    actions.reset_character(game, cfg)
    paths.play(route, cfg)
    control.tap("e")
    control.sleep(2)


def hunt_mobs(game, cfg, need):
    for mob in mobs.wanted(cfg, need):
        where = mobs.best_field(mob, cfg)
        if where:
            mobs.kill_run(game, cfg, where)
        elif mob in need:
            ready = [mobs.time_left(mob, f, cfg) for f in mobs.MOBS[mob]["fields"] if paths.unlocked(f, cfg)]
            if ready:
                control.log(f"Quest needs {mob}s - next one is back in {min(ready) / 60:.0f} min")
            else:
                control.log(f"Quest needs {mob}s, but their fields aren't unlocked yet")


def run(cfg, show_tokens=None):
    game = Game()
    game.focus()
    cfg["_show_tokens"] = show_tokens
    if cfg["lowest_graphics"]:
        lowest_graphics(game)
    control.log("Macro started (press F3 to stop)")
    import threading
    from . import ocr
    threading.Thread(target=lambda: ocr.read_lines(game.grab([0, 0, 0.1, 0.1])), daemon=True).start()  # warm up OCR
    home = False
    try:
        while True:
            trips = paths.TRIPS[0]
            name, need, boosters, want_tokens = check_quests(game, cfg)
            cfg["_quest_tokens"] = want_tokens
            for b in boosters:
                use_booster(game, cfg, b)
            hunt_mobs(game, cfg, need)
            if name != cfg["field"] and (not paths.exists(name, cfg["hive_slot"]) or not paths.unlocked(name, cfg)):
                control.log(f"Can't go to '{name}', using '{cfg['field']}' instead")
                name = cfg["field"]
            # still standing on the hive from last time? then go straight from here
            gather_field(game, cfg, name, cfg["gather_minutes"], from_hive=home and paths.TRIPS[0] == trips)
            home = go_home_and_convert(game, cfg, name)
    finally:
        cfg.pop("_show_tokens", None)
        cfg.pop("_quest_tokens", None)
