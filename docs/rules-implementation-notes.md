# Rules Implementation Notes

This file tracks original implementation notes while we build the rules engine.

Do not paste rulebook prose here. Keep notes short and mechanical: formulas, field names, enum choices, and implementation decisions.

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
