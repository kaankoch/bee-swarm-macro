# Bee Swarm Macro

A free macro for Roblox **Bee Swarm Simulator**. No Python and no installing anything else.

- **Gathering:** walks to your field and goes to the part of it you pick on a 3×3 grid. Then it places your
  sprinklers, runs a pattern and makes honey when your backpack is full.
- **Sprinklers:** pick your sprinkler and its hotbar slot. It places as many as that sprinkler allows,
  using Natro's layouts.
- **Token AI with priority:** rank your tokens and skip the useless ones. It draws a labelled box around
  every token it sees (gold = going for it) and always grabs the best one first.
- **Mobs:** knows every mob's fields and respawn timer, and saves its timers so they still work after a restart.
  It hunts mobs when they're back, for kill quests or just for loot.
- **AFK quests:** reads your quest log, gathers or hunts what it needs, then turns the quest in.
- **Camera:** normal, top-down, flat 90° side view or your own tilt and zoom.
- **Adjusts to you:** everything is timed from your move speed, and sprinkler jumps use your jump power.
- **Clean Windows 11 look** with night mode.

> Onett allows macros in Bee Swarm Simulator. Don't use this in other games that ban them.

## Download and start

1. Go to **[Releases](../../releases/latest)** and download **BeeSwarmMacro.zip**.
2. Right-click the zip → **Extract All** → **Extract**.
3. Open the folder and double-click **BeeSwarmMacro.exe**.
   If Windows says "Windows protected your PC", click **More info** → **Run anyway**.

## First-time setup (about 3 minutes, all in the app)

Open Bee Swarm first. Keep the Roblox window the same size every time you macro (fullscreen is easiest).

1. **Hive slot:** type the number of the hive you claimed (1–6: slot 1 is the hive nearest the ramp, same numbering as Natro Macro).
   Your hive can change between servers, so check it each time you join.
2. **Move speed and jump power:** type them from your in-game stats (move speed without buffs).
3. **Calibrate screen:** the app tells you where to point your mouse. Hover over each spot and press **F8**.
4. **Add token picture:** stand next to a token, click the button, type its name (like `haste`),
   then drag a box around it. Add 2–3 pictures of each token.

**Routes to every field and to 6 quest givers are built in.** They come from Natro Macro.
After each reset, the macro lines your camera up with your hive the same way Natro does, then walks the route.
If a built-in route doesn't work for you, record your own with **Record my own field route**:
press **F6** in the game, walk there with the keyboard, then press **F7**. Your recording replaces the built-in route.

## Macro

Pick your field, pattern and tokens, then press **F1** to start and **F3** to stop.

**Where in the field:** the 3×3 grid's directions are as seen from your hive, looking out at the map
(the way your camera faces right after a reset). The macro counts how much each route turns the camera,
so "upper left" always means the same side of the field.

## Extra settings (config.json, next to the .exe)

| setting | what it does |
|---|---|
| `tokens.threshold` | raise it if it chases wrong things, lower it if it misses tokens |
| `quests.color_fields` | which field to use for "collect red/blue/white pollen" |
| `quests.mob_fields` | which field each mob is in, for "defeat X" quests |
| `reset_wait_seconds` | how long to wait for your character to respawn |

## Limits

- It doesn't do quest tasks like "use a booster" or "feed treats". It skips those and keeps gathering.
- If your movement speed changes (new gear or bees), update **Move speed** in the app.
- Built-in routes don't account for Haste while walking, so a big Haste stack can make you overshoot.
  The next reset fixes it.

## Credits and license

The built-in walking routes and the hive/camera alignment are adapted from
[Natro Macro](https://github.com/NatroTeam/NatroMacro) by the Natro Team, which is licensed under GPL-3.0.
This project is also GPL-3.0 (see `LICENSE.md`). You can use, share and change it for free,
but if you share a changed version you have to share its source too.

## For developers

Run from source with `start.bat`. Build the .exe with `build.bat`.
Update the built-in routes from a NatroMacro checkout with `python tools\import_natro.py <NatroMacro folder>`.
Tests: `.venv\Scripts\python -m unittest tests.test_offline`
