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

## Create Your Runner

Start the guided command-line creator with a separate game save:

```bash
PYTHONPATH=src python3 -m shadowrun_ai_dm --create --save saves/echo.json
```

Example creator commands:

```text
name Echo
metatype Elf
starter
show
attribute Agility 5
skill Pistols 5
catalog
finish
```

`starter` supplies an editable build for the selected metatype. It deliberately
leaves BP available; use `show` to review spending and adjust the build before
`finish`. The creator validates a 400 BP ceiling, the 200 BP standard-attribute
cap, racial minimums/maximums, the maximum-attribute premium, skill-rating caps,
knowledge/language allowance, contact ratings, and resource spending. Invalid
intermediate drafts may be saved, but cannot become a playable character.
Unspent BP and free knowledge points are discarded, not banked as advancement.

`help` inside the creator lists editing commands. `skills` lists the supported
mundane skills. `catalog` lists the current small equipment selection. Weapons
are purchased empty; loaded magazines are separate purchases, with the first
magazine loaded and any others held as spares. All gear and one month of lifestyle
come out of resource nuyen. Resource BP converts at 5,000 nuyen per BP, up to 50 BP.
Unused resource nuyen does not become spending cash directly: lifestyle determines
starting cash, rolled once when the game is created, with the capped leftover bonus.

Edits autosave to `saves/echo.draft.json`. `cancel`, EOF, or Ctrl-C leaves the draft
and creates no game. Resume an unfinished draft with:

```bash
PYTHONPATH=src python3 -m shadowrun_ai_dm --create --draft saves/echo.draft.json --save saves/echo.json
```

Once finished, resume the game without `--create`:

```bash
PYTHONPATH=src python3 -m shadowrun_ai_dm --save saves/echo.json --dm ollama --temperature 0.2
```

Creation refuses to overwrite an existing game and marks finished drafts with
their game path. Without `--save`, `--create` selects a separate generated path.
Normal startup and `--new` still use the Kestrel starter; existing saves load as before.

The current scope is mundane Human, Ork, Dwarf, Elf, and Troll runners. Name,
background, attributes, Edge, knowledge, languages, contacts, gear, and lifestyle
are saved and displayed. Troll natural armor is applied to ranged defense/soak;
vision and reach traits are recorded for their future subsystems. Other skills
can be rolled manually, but do not add unsupported combat, driving, or hacking commands.
Contacts are background records, not extra NPCs automatically added to the scene.

Qualities, skill groups, specializations, cyberware/bioware, magic, technomancers,
racial gear sizing surcharges, licenses, a full gear catalog, ongoing lifestyle
billing, and multi-runner sessions are not implemented yet. This is a tested
creation foundation for the current game, not a complete SR4A character generator.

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

## Combat Actions

Each active character gets two Simple actions or one Complex action per action phase,
plus one Free action. `st` shows the remaining budget. Actions and the second-shot
recoil counter survive saving and loading; older saves start with a fresh budget.

- `shoot` / `atk`: one Simple action with the starter semi-automatic pistols.
  The second shot in a phase has a -1 recoil modifier.
- `perceive` / `perc`: one Simple action.
- `defend` / `fd`: one Complex action. It cannot follow a Simple action.
- `sneak` / `sn` and `talk` / `tk`: one Complex action for these skill tests.
  `talk` attempts negotiation; it is different from saying a short phrase.
- `say <phrase>`: one Free action; further phrases use Simple actions.
- `end` / `done`: give up unused actions and move to the next character.
- `cont`: resolve one NPC shot. An NPC with two actions can shoot twice, using
  two `cont` commands. Follow the displayed current actor.

For example, on Kestrel's phase:

```text
say Watch the door!
perc
st
shoot
cont
cont
```

Using the last Simple action or a Complex action automatically finishes the phase.
For now, use Free actions on your own phase, before that final action; holding a
Free action for a later character's phase and interrupt actions are not implemented.
`look`, `sheet`, `st`, and `help` do not cost actions. Manual `roll` is a dice utility
and does not resolve an action. `init` cannot reset an existing combat tracker.
Rest and unadjudicated `do` actions are unavailable during tracked combat.
Burst fire and cumulative defense penalties remain future work.

## Ammunition and Reloading

`st` and `sheet` show loaded rounds, capacity, reserve rounds, and the rounds in
each spare magazine. Every shot uses one round, including misses and glitches.
The result displays the updated ammo count. An empty gun cannot fire; a rejected
shot does not spend an action. Ammo is also included in the AI narrator's context.

Use `reload` or `rl` to exchange the loaded magazine for the fullest spare. During
combat this requires both Simple actions, combining removal and insertion into
one command. Reloading after shooting must wait until your next phase. You can
also reload outside combat. The old magazine is retained if it has rounds left;
loose ammunition, smartgun ejection, and reloading in separate steps are not yet
implemented. No reload occurs if the gun is full or no spare has more rounds.

New sessions give Kestrel 15 loaded rounds and two 15-round spares. The lookout
gets 11 loaded rounds and one 11-round spare. Empty NPC guns reload on `cont` if
both actions and a spare are available; otherwise the NPC ends the phase.

Existing saves without ammunition data receive one full magazine per weapon and
no spare magazines. Once recorded, counts persist exactly, including empty guns.
Start a new session with a separate save path to try the starter reserve loadout
without overwriting your current game.

## Inventory and Looting

- `inventory` / `inv`: list weapons, their loaded/spare ammunition, equipped and
  carried armor, clothing, other items, and nuyen.
- `loot [NPC name]`: inspect a downed NPC's actual belongings without taking them.
- `take <item> [from <NPC name>]`: transfer one item. Weapon transfers include
  that weapon's loaded ammunition and spare magazines. `take nuyen` takes money.
- `equip <item>` / `eq <item>`: select a carried weapon or armor.
- `wear <item>`: equip clothing in its clothing slot, independently of armor.

Names, unique portions of names, and exact item IDs work. If several items match,
use the ID shown by `inv` or `loot`. Specify `from <NPC name>` when multiple downed
NPCs are present. Taking items removes them from the source. Duplicate weapon
models receive distinct IDs so their ammunition stays independent.

After defeating the lookout and ending combat, try:

```text
loot
take colt
eq colt
take armor clothing
take nuyen
inv
```

Looting and equipment changes currently require no active combat tracker and a
conscious player. Inspection remains available during combat. Swapping armor keeps
the old armor in your inventory. Clothing does not add armor ratings. New sessions
give Kestrel runner clothes and 500 nuyen, and the lookout a clinic keycard and
40 nuyen; these are authored starter possessions, not rulebook starting allowances.
The keycard can be carried but has no door interaction yet. The stolen commlink
has not been moved onto the lookout. Older saves keep their gear and receive no
new clothing, money, or story items. All transfers and equipment choices save.

Weight/encumbrance, loose magazines, shops, containers, installed augmentations,
and inventory interactions during combat are later steps. Mundane character creation
is available; cyberware and magic remain separate milestones.

## Healing and Recovery

```text
aid physical
aid stun
aid physical Redline Lookout
rest
sleep
sleep 24
st
```

- `rest` / `r [hours]` defaults to one hour; `sleep [hours]` defaults to eight.
  Both accept 1-168 whole hours and use the same natural recovery rules.
- Stun recovery rolls Body + Willpower each full hour; hits remove damage boxes.
  Unconsciousness from stun does not prevent recovery.
- Once stun clears, physical recovery requires 24 uninterrupted hours and rolls
  Body x 2. Partial days persist across consecutive rests and saves. Other logged
  actions or new damage interrupt this progress; inspecting status/inventory and
  saving do not. An eight-hour sleep alone does not erase physical injuries.
- A recovery glitch extends the requested rest by one extra recovery interval
  before healing is applied (one hour for stun, one day for physical). Critical
  glitches also add damage. Output reports the actual time spent.
- Rest is blocked during tracked combat or while active opposition remains.
  A full Physical monitor needs outside medical help. Extended downtime expires
  existing scene clocks; it is not a free pause of the mission.
- `firstaid` / `aid` / `fa physical|stun [NPC name]` treats yourself by default,
  or one named NPC. It is currently out-of-combat only and needs a conscious healer.
  The best supplied medkit is selected automatically. Training can also be used
  without a medkit, with a supply penalty.
- First aid applies to known, untreated wounds up to 12 hours old. Failures still
  use the attempt. Newly received damage can be treated without reopening old
  wounds. Treatment rolls, wound penalties, condition penalties, and skill limits
  are handled in code. Treatment advances time and uses supplies even on failure.
- `inv`, `st`, and `sheet` show medkit supplies; `st` and `sheet` also show recovery
  progress, eligible damage, and elapsed time.

New sessions give Kestrel First Aid 2 and a rating-3 medkit with three treatment
uses. The three-use supply counter is a prototype mission allowance, not an
official fixed number of medkit uses. The rainy alley has bad treatment conditions.
Older saves gain no training or medkit. Injuries without a recorded age remain
eligible for natural recovery, but not first aid; fresh injuries are recorded.

Magical healing is reserved for the magic milestone. Wound records have a marker
for future magical treatment so first-aid restrictions can be enforced later.
Medicine-assisted recovery, medkit refills/shops, combat treatment, overflow,
stabilization, Drain-specific damage, and autonomous medical devices are not yet
implemented. Time currently advances through recovery, treatment, and completed
combat turns; the scene still uses its original abstract event clocks.

## Next Build Steps

Deferred inventory feature: `take all [from <NPC>]` to collect all available loot
and nuyen from a downed NPC, preserving ammunition and preventing duplicate transfers.
Recorded for a later update; not implemented yet.

1. Replace or augment `OfflineDungeonMaster` with a real AI provider.
2. Add structured AI responses, such as narration plus requested rolls plus state updates.
3. Expand the rules engine in small, tested chunks. Basic tracked initiative, ranged attack, armor, soak, and damage are now started.
4. Move the CLI loop behind a FastAPI backend and build a browser UI.

This project intentionally avoids copying official rulebook text. It implements original code and summaries for game mechanics.
