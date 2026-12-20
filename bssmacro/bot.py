"""The main loop: (quest check) -> walk to field -> gather + grab tokens -> make honey -> repeat."""
import time

from . import actions, control, paths, patterns, quests
from .tokens import TokenHunter, walk_back
from .window import Game


def gather(game, cfg, field, hunter):
    steps = patterns.get(cfg["pattern"], cfg["pattern_size"])
    limit = time.monotonic() + cfg["gather_minutes"] * 60
    next_check = time.monotonic() + cfg["backpack_check_seconds"]
    control.log(f"Gathering in {field} ({cfg['pattern']} pattern)")
    while time.monotonic() < limit:
        for keys, sec in steps:
            control.hold(keys, sec)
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


def go_to_field(game, cfg, field):
    actions.reset_character(game, cfg)
    paths.play(field, cfg["hive_slot"])


def pick_field(game, cfg):
    if not cfg["quests"]["enabled"]:
        return cfg["field"]
    tasks = quests.read_quest(game, cfg)
    if not tasks:
        control.log("Couldn't read the quest log - gathering in your normal field")
        return cfg["field"]
    if quests.all_done(tasks):
        quests.turn_in(game, cfg)
        tasks = quests.read_quest(game, cfg)
    field = quests.next_field(tasks, cfg["quests"])
    if field is None:
        control.log("Nothing on this quest I can do by myself - gathering in your normal field")
        return cfg["field"]
    return field


def run(cfg):
    game = Game()
    game.focus()
    hunter = TokenHunter(cfg) if cfg["tokens"]["enabled"] and cfg["tokens"]["wanted"] else None
    control.log("Macro started (press F3 to stop)")
    while True:
        field = pick_field(game, cfg)
        if not paths.exists(field, cfg["hive_slot"]):
            control.log(f"No path recorded for '{field}', using '{cfg['field']}' instead")
            field = cfg["field"]
        go_to_field(game, cfg, field)
        gather(game, cfg, field, hunter)
        actions.convert(game, cfg)
