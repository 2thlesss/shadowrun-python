# Shadowrun AI DM Starter

A small Python foundation for a Shadowrun 4e-style game host with an AI dungeon master.

This starter keeps the rules math in code and the narration in a DM layer. That makes the game easier to test and keeps the eventual AI focused on story, NPCs, and pacing instead of silently inventing dice results.

## What is Included

- Shadowrun-style d6 dice pools, hits, glitches, and critical glitches.
- Simple character and game-state models.
- JSON save/load support.
- A playable command-line mission loop.
- An offline narrator so the game runs before any AI API is connected.
- A reusable AI DM prompt scaffold for the next step.
- Unit tests for the dice and save/load behavior.

## Run the Game

```bash
PYTHONPATH=src python3 -m shadowrun_ai_dm
```

Start a fresh session:

```bash
PYTHONPATH=src python3 -m shadowrun_ai_dm --new
```

Use a custom save file:

```bash
PYTHONPATH=src python3 -m shadowrun_ai_dm --save saves/my-run.json
```

Use a local Ollama model as the narrator:

```bash
PYTHONPATH=src python3 -m shadowrun_ai_dm --new --dm ollama
```

Use a different local model:

```bash
PYTHONPATH=src python3 -m shadowrun_ai_dm --new --dm ollama --model llama3.1:8b
```

Lower the AI narrator's creativity if it starts inventing too much:

```bash
PYTHONPATH=src python3 -m shadowrun_ai_dm --new --dm ollama --temperature 0.3
```

## Run Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

Or:

```bash
make test
```

## First Commands

Inside the game, try:

```text
look
sheet
initiative
init
turn
defend
fd
continue
cont
perceive
sneak
talk
shoot
roll Agility Pistols
do check the clinic door for a maglock
save
quit
```

Common shorthand works too: `l`, `sh`, `init`, `turn`, `order`, `who`, `fd`, `cont`, `c`, `perc`, `sn`, `tk`, `atk`, `r`, `sv`, and `q`.

For tracked combat:

```text
init
turn
shoot
cont
fd
turn
```

`init` rolls and saves the initiative order. `turn` (also `status` or `st`) shows the current actor, initiative scores, full defense, everyone's physical and stun damage, wound modifiers, and scene clocks. It also works outside combat and never spends an action. Downed characters remain visible in the condition monitors but are omitted from the active pass order. `shoot` works on Kestrel's action. `fd` spends Kestrel's action on full defense. `cont` resolves the current NPC action, or starts the next combat turn when the current one is complete.

## Next Build Steps

1. Replace or augment `OfflineDungeonMaster` with a real AI provider.
2. Add structured AI responses, such as narration plus requested rolls plus state updates.
3. Expand the rules engine in small, tested chunks. Basic tracked initiative, ranged attack, armor, soak, and damage are now started.
4. Move the CLI loop behind a FastAPI backend and build a browser UI.

This project intentionally avoids copying official rulebook text. It implements original code and summaries for game mechanics.
