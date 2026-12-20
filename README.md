# Bee Swarm Macro

A free macro for Roblox **Bee Swarm Simulator**. No Python and no installing anything else.

- **Gathering:** walks to your field, runs a pattern and makes honey when your backpack is full.
- **Token AI:** spots the tokens you pick (Haste, Precision, Inspire…) and walks onto them.
- **AFK quests:** reads your quest log, gathers in the right field or fights the right mobs, then turns the quest in.

> Onett allows macros in Bee Swarm Simulator. Don't use this in other games that ban them.

## Download and start

1. Go to **[Releases](../../releases/latest)** and download **BeeSwarmMacro.zip**.
2. Right-click the zip → **Extract All** → **Extract**.
3. Open the folder and double-click **BeeSwarmMacro.exe**.
   If Windows says "Windows protected your PC", click **More info** → **Run anyway**.

## First-time setup (about 5 minutes, all in the app)

Open Bee Swarm first. Keep the Roblox window the same size every time you macro (fullscreen is easiest).

1. **Calibrate screen:** the app tells you where to point your mouse. Hover over each spot and press **F8**.
2. **Record route to field:** pick a field, click the button, then press **F6** in the game.
   You reset to your hive. Walk to the field with the keyboard (WASD, Space, Shift, `,` `.` to turn),
   then press **F7** when you're there. Do this once for each field you want.
3. **Add token picture:** stand next to a token, click the button, type its name (like `haste`),
   then drag a box around it. Add 2–3 pictures of each token.

For quests, pick the bear and click **Record route to quest bear**.

**Your hive changes between servers.** Either join the same hive each time, or set "Hive slot"
and record your routes again for each slot you use.

## Macro

Pick your field, pattern and tokens, then press **F1** to start and **F3** to stop.

## Extra settings (config.json, next to the .exe)

| setting | what it does |
|---|---|
| `tokens.threshold` | raise it if it chases wrong things, lower it if it misses tokens |
| `quests.color_fields` | which field to use for "collect red/blue/white pollen" |
| `quests.mob_fields` | which field each mob is in, for "defeat X" quests |
| `reset_wait_seconds` | how long to wait for your character to respawn |

## Limits

- It doesn't do quest tasks like "use a booster" or "feed treats". It skips those and keeps gathering.
- If your movement speed changes a lot (new gear or bees), record your routes again.

## For developers

Run from source with `start.bat`. Build the .exe with `build.bat`.
Tests: `.venv\Scripts\python -m unittest tests.test_offline`
