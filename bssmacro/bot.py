"""The main loop:
quests -> hunt any mobs that are back -> walk to field -> spot, sprinklers, camera ->
gather + grab tokens -> make honey -> repeat."""
import time

from . import actions, control, field, mobs, paths, patterns, quests
from .tokens import TokenHunter, walk_back
from .window import Game


def gather(game, cfg, name, hunter):
    steps = patterns.get(cfg["pattern"], cfg["pattern_size"])
    limit = time.monotonic() + cfg["gather_minutes"] * 60
    next_check = time.monotonic() + cfg["backpack_check_seconds"]
    control.log(f"Gathering in {name} ({cfg['pattern']} pattern)")
    while time.monotonic() < limit:
        for keys, tiles in steps:
            control.hold(keys, patterns.seconds(tiles, cfg))
            if hunter:
                ox, oy = hunter.hunt(game)
                walk_back(ox, oy)
        if time.monotonic() >= next_check:
            next_check = time.monotonic() + cfg["backpack_check_seconds"]
            pct = actions.backpack_percent(game, cfg)
            if pct is not None and pct >= cfg["convert_at_percent"]:
                control.log(f"Backpack {pct:.0f}% full")
                return
    control.log("Gather time is up")


def go_to_field(game, cfg, name):
    actions.reset_character(game, cfg)
    paths.play(name, cfg)
    field.arrive(game, cfg, name, name)


def check_quests(game, cfg):
    """Returns (field to gather in, mobs the quest needs)."""
    if not cfg["quests"]["enabled"]:
        return cfg["field"], []
    tasks = quests.read_quest(game, cfg)
    if not tasks:
        control.log("Couldn't read the quest log - gathering in your normal field")
        return cfg["field"], []
    if quests.all_done(tasks):
        quests.turn_in(game, cfg)
        tasks = quests.read_quest(game, cfg)
    need_mobs = [t.target for t in tasks if t.kind == "mob" and not t.done]
    gather_tasks = [t for t in tasks if t.kind != "mob"]
    name = quests.next_field(gather_tasks, cfg["quests"])
    if name is None:
        name = cfg["field"]
    return name, need_mobs


def hunt_mobs(game, cfg, need):
    for mob in mobs.wanted(cfg, need):
        where = mobs.best_field(mob, cfg)
        if where:
            mobs.kill_run(game, cfg, where)
        elif mob in need:
            wait = min(mobs.time_left(mob, f, cfg) for f in mobs.MOBS[mob]["fields"])
            control.log(f"Quest needs {mob}s - next one is back in {wait / 60:.0f} min")


def run(cfg, show_tokens=None):
    game = Game()
    game.focus()
    hunter = TokenHunter(cfg, show_tokens) if cfg["tokens"]["enabled"] else None
    control.log("Macro started (press F3 to stop)")
    while True:
        name, need = check_quests(game, cfg)
        hunt_mobs(game, cfg, need)
        if not paths.exists(name, cfg["hive_slot"]):
            control.log(f"No route for '{name}', using '{cfg['field']}' instead")
            name = cfg["field"]
        go_to_field(game, cfg, name)
        gather(game, cfg, name, hunter)
        actions.convert(game, cfg)
