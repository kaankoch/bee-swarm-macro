# Bee Swarm Macro

A free, open-source macro for Roblox **Bee Swarm Simulator**. It does three things:

- **Gathering:** walks to your field, runs a pattern and makes honey when your backpack is full.
- **Token AI:** spots the tokens you pick (Haste, Precision, Inspire…) on screen and walks onto them.
- **AFK quests:** reads your quest log, gathers in the right field or fights the right mobs, then turns the quest in.

> Onett allows macros in Bee Swarm Simulator. Don't use this in other games that ban them.

## 1. Install (once)

1. Install **Python 3.12** from python.org. On the first screen, tick **"Add python.exe to PATH"**.
2. Download this repo (green **Code** button → **Download ZIP**) and unzip it.
3. Double-click **`start.bat`**. The first run installs everything it needs (about 1 minute).

Run the tools below from a terminal opened in the macro folder (in File Explorer, click the
address bar, type `cmd` and press Enter).

## 2. Set it up for your screen (once)

Use the **same Roblox window size** every time you macro. Fullscreen is easiest.

**a) Calibrate:** tell the macro where the backpack numbers, quest button and other things are.
```
.venv\Scripts\python tools\calibrate.py
```

**b) Record your walking routes.** Press F6 in game: you reset to your hive, then you walk to the
field yourself with the keyboard, and press F7 when you're there. Record one route for each field you want:
```
.venv\Scripts\python tools\record_path.py "sunflower"
.venv\Scripts\python tools\record_path.py "blue flower"
```
For quests, also record a route from your hive to the quest bear. Stop right next to the bear:
```
.venv\Scripts\python tools\record_path.py quest_black_bear
```
Tips:
- Use only the keyboard while recording: WASD, Space, Shift, and `,` `.` to turn the camera.
- **Your hive position changes between servers.** Either join the same hive slot each time, or record
  routes for each slot with `--slot 1` … `--slot 6`, then set "Hive slot" in the app.
- If a reset doesn't put you right on the hive pad, record a short `hive_nudge` route.
  It plays after every reset.

**c) Teach the token AI.** Stand next to a token, run this command, then draw a box around the token:
```
.venv\Scripts\python tools\capture_template.py haste
```
Capture each token 2–3 times for better results.

## 3. Macro

Open Bee Swarm, double-click `start.bat`, choose your field, pattern, tokens and quests,
then press **F1** to start and **F3** to stop.

## Settings in config.json

| setting | what it does |
|---|---|
| `tokens.threshold` | how closely something must match a token picture. Raise it if it chases wrong things, lower it if it misses tokens |
| `tokens.move_scale` | how far it walks toward a token per step |
| `quests.color_fields` | which field to use for "collect red/blue/white pollen" |
| `quests.mob_fields` | which field each mob spawns in, for "defeat X" quests |
| `reset_wait_seconds` | how long to wait for your character to respawn |

## Limits

- It doesn't do quest tasks like "use a booster" or "feed treats". It skips those and keeps gathering.
- Recorded routes break if your movement speed changes a lot (new gear or bees). Record them again.
- Running tests (no game needed): `.venv\Scripts\python -m unittest tests.test_offline`
