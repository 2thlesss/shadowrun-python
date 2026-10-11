# Rules Implementation Notes

This file tracks original implementation notes while we build the rules engine.

Do not paste rulebook prose here. Keep notes short and mechanical: formulas, field names, enum choices, and implementation decisions.

## Character Creation

- Creation rules checked against the local core's printed pp. 81-89. Small gear
  catalog uses existing game definitions and prices from pp. 317-318, 322, 324,
  327 and 337. No rulebook prose is stored in the engine.
- `CreationDraft` is separate from the playable `Character`. Edits may temporarily
  exceed budgets, but finalization validates all ratings, caps, purchases and costs.
- Fixed 400 BP, 200 BP cap for eight standard attributes. Racial base ratings are
  free; each increase costs 10 BP except the natural maximum costs 25. At most one
  standard attribute can be at its natural maximum. Edge uses its own BP cost and
  human/nonhuman minimum/maximum, outside the standard attribute spending cap.
- Individual active skills cost 4 BP/rating. One rating-6 skill OR two rating-5
  skills; all others <=4. Knowledge/languages apply the same high-rating restriction
  within their own combined pool. Native language is free.
- Free knowledge/language points = (Logic + Intuition) x 3. Additional points cost
  2 BP each, up to another free allowance. Contact cost = Connection + Loyalty.
- Resource allocation 0-50 BP at 5,000 nuyen/BP. Purchases and one lifestyle month
  deduct from that budget. Starting cash uses lifestyle dice and multiplier;
  leftover resource money adds min(floor(leftover/100), 3 x dice count) to the roll.
- Full-magazine catalog entries bundle one clip plus regular rounds at a prorated
  two nuyen per round. Weapons are empty unless magazines are bought. Medkit three
  uses and 100-nuyen runner clothes remain explicit prototype loadout choices.
- Separate drafts autosave; games use exclusive creation so an existing session
  is never replaced by the creator. Finished drafts record their resulting game.
- Derived tracks and initiative use existing character mechanics. Troll natural
  armor now stacks with worn armor; vision/reach traits are recorded, not simulated.
- Limitations are presented in creator help and README: mundane runners only;
  no qualities, groups, specializations, augments, magic, licensing, racial equipment
  size pricing, or ongoing lifestyle upkeep. No fabricated benefits for unsupported
  skills. Unspent BP/knowledge points are discarded at finish, not banked as Karma.

## Priority Order

1. Dice pools, hits, glitches, opposed tests.
2. Character attributes, skills, condition monitors, wound modifiers.
3. Initiative and combat turns. Basic meatspace initiative is implemented.
4. Attack, defense, armor, damage resistance, and damage application. Basic ranged combat is implemented.
5. Gear data needed by the starter mission. Started with pistols and armor.
6. Magic, Matrix, vehicles, and advanced subsystems later.

## Implemented Combat Decisions

- Initiative score is Reaction + Intuition plus hits from an initiative test, then adjusted by wound modifiers.
- Initiative ordering breaks score ties with Edge, then Initiative, then Reaction when a strict order is needed.
- The active combat tracker stores combat turn, pass, action index, and initiative entries so turn order survives save/load.
- A completed combat turn is rerolled when `cont` is used again.
- Basic ranged attacks use Agility + weapon skill against Reaction.
- Full defense can spend Kestrel's current tracked action and adds Dodge to later ranged defense tests while active.
- Net hits increase weapon damage value after a successful attack.
- Armor penetration modifies the relevant armor rating, with armor floored at 0.
- Physical damage converts to Stun when the modified physical damage value does not exceed modified armor.
- Soak uses Body + modified armor; wound modifiers do not reduce soak.

## Action Tracking

- Local core reference: printed pages 144 and 146-148 for action phases and costs.
- A phase starts with two Simple action units and one Free action. A Complex
  action requires and spends both Simple units. A further Free action can replace
  a Simple action. Budgets reset when advancing to a new actor or pass.
- Semi-automatic shots and detailed perception use one Simple unit. Full defense
  and the starter's negotiation/infiltration skill tests consume a Complex action.
- `say` records brief speech; it does not perform negotiation or change NPC behavior.
- The last Simple unit automatically advances the phase, forfeiting any unused
  Free action. Deferred Free actions, delayed actions, and interrupts are not yet
  supported; Free actions currently require the player's own phase.
- Each `cont` resolves one NPC Simple attack. Both sides use the same budget.
- A second semi-automatic shot has a -1 recoil modifier. The current starter gear
  has no recoil compensation. Other firing modes are not tracked.
- Manual rolls do not adjudicate actions. Freeform combat requests are blocked
  until structured action classification exists. Rest cannot heal during combat.
- Active initiative cannot be rerolled through `init`; `cont` starts the next
  combat turn after completion. Save data includes the remaining budget and shots.
- Repeated-defense penalties and mid-turn wound changes to initiative remain
  unimplemented. Existing scene-clock pacing remains per applicable command.

## Ammunition

- Ammunition belongs to each character, keyed by weapon ID; static Weapon data
  remains immutable. Looted copies receive distinct IDs when IDs would collide.
- Every resolved single shot removes one loaded round before rolling, hit or miss.
- Reserves are lists of rounds in individual magazines, not a pool for topping up.
- `reload` combines Remove Clip and Insert Clip (one Simple action each) into a
  single command requiring both Simple units. It retains a partly loaded magazine
  and selects the fullest spare. It cannot run midway through a spent phase.
- This is a starter abstraction: no separate ejection/insertion, smartgun Free
  ejection, loose-round loading, ammo types, or empty-magazine inventory yet.
- New starter loadouts explicitly supply two spare magazines for the player and
  one for the NPC. Legacy characters get only a full loaded magazine when the ammo
  entry is absent. An explicitly saved zero is never replaced with a full magazine.
- NPCs reload empty guns when possible, otherwise forfeit the phase. No implicit
  infinite ammo. Unsupported/unconfigured weapon ammunition raises an error.

## Inventory Foundation

- Existing weapon and ammo records remain authoritative. Loot transfers ownership,
  including loaded rounds and spares; no regenerated loot table or ammo refill.
- Equipped armor remains `armor`; unequipped armor lives in `carried_armor`.
  Switching moves the previous armor back to carried storage. Armor does not stack.
- Other possessions are `InventoryItem` records. Clothing has a slot and an ID in
  `worn_item_ids`, independent of armor. Gear/story items cannot be equipped.
- Nuyen is an integer balance. Taking money drains the source balance once.
- NPCs must be down before they can be looted. Mutations are blocked during tracked
  combat or when the player is down; no combat action cost is implied yet.
- Player loadout money/clothes and NPC keycard/money are new-session scenario data.
  Legacy saves gain none of those items; missing inventory fields default empty.
- Item IDs disambiguate identical models. Future acquisition code must preserve
  unique IDs within each owner's possessions, as the loot transfer already does.
- Weight, encumbrance, buying/selling, installation, and functional keycard use
  are deferred. No invented official weights or augmentation effects are stored.

## Healing and Recovery

- Reference: local core rulebook printed pp. 252-253 and 337. No copied prose.
- Natural recovery: Body + Willpower hourly for stun, Body x 2 daily for physical,
  one box per hit; stun must clear before a physical recovery day starts. Standard
  wound penalties are not applied to these tests. No optional diminishing pool.
- `rest` and `sleep` use the same bounded downtime implementation. Physical rest
  progress persists across saves and consecutive rest calls, resets on new damage
  or other logged player actions. Status, inventory, help, and save are read-only.
- Glitches add a full extra interval to the requested downtime before applying
  healing; critical glitches add 1D3 damage. This avoids pending delayed results.
- Wounds store track, remaining boxes, known/unknown age, first-aid attempt, and
  a reserved magical-healing marker. New damage is a separate wound record so
  treatment eligibility cannot be reopened for old wounds. Unknown-age legacy
  damage can recover naturally but cannot receive first aid.
- First aid uses Logic + skill + medkit rating for trained users, or Logic + kit
  rating for untrained users. Without supplies: -3. Scene condition and healer
  wound modifiers apply. Threshold 2; excess hits heal up to the trained skill
  rating (or substituted medkit rating), bounded by eligible remaining damage.
- First aid marks eligible wounds as attempted even on failure, requires age
  <= 12 hours, and cannot follow magical healing. Critical glitches cause 1D3
  damage; the complication does not open another treatment attempt.
- Treatment time is three seconds per attempted box, plus complication boxes.
  Treatment is currently outside combat only. Natural recovery is blocked with
  active opposition or a full Physical monitor; stun unconsciousness is allowed.
- A medkit inventory item has rating and supply count. Each valid treatment uses
  one supply. Three starting uses is an authored prototype resource limit; core
  refill cadence is discretionary. Old saves receive no supplies or training.
- Rest expires scene clocks rather than pausing them. Elapsed seconds and wound
  ages advance during downtime/treatment and at combat-turn rollover. These are
  not yet a complete world calendar or automatic NPC downtime simulation.
- Deferred: Medicine, medkit replenishment, autonomous devices, overflow and
  stabilization, Essence modifiers, magical healing/Drain rules, combat treatment.

## Data Shape Ideas

Weapons:

```text
id, name, category, damage_value, damage_type, armor_piercing, mode, recoil_comp, ammo
```

Armor:

```text
id, name, ballistic, impact, availability, cost
```

Tests:

```text
id, label, attribute, skill, threshold, opposed_attribute, opposed_skill
```
