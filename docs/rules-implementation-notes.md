# Rules Implementation Notes

This file tracks original implementation notes while we build the rules engine.

Do not paste rulebook prose here. Keep notes short and mechanical: formulas, field names, enum choices, and implementation decisions.

## Priority Order

1. Dice pools, hits, glitches, opposed tests.
2. Character attributes, skills, condition monitors, wound modifiers.
3. Initiative and combat turns.
4. Attack, defense, armor, damage resistance, and damage application.
5. Gear data needed by the starter mission.
6. Magic, Matrix, vehicles, and advanced subsystems later.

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
