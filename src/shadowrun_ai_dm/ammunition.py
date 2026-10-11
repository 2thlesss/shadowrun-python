from __future__ import annotations

from .models import Ammunition, Character, Weapon


def weapon_ammunition(character: Character, weapon: Weapon) -> Ammunition:
    if weapon.ammo_capacity is None or weapon.id not in character.ammunition:
        raise ValueError(f"Ammunition is not configured for {weapon.name}.")
    return character.ammunition[weapon.id]


def expend_round(character: Character, weapon: Weapon) -> None:
    ammo = weapon_ammunition(character, weapon)
    if ammo.loaded <= 0:
        raise ValueError(f"{weapon.name} is empty. Use 'reload' (rl).")
    ammo.loaded -= 1


def reload_weapon(character: Character) -> Weapon:
    weapon = character.active_weapon()
    if weapon is None:
        raise ValueError("No weapon is equipped.")
    ammo = weapon_ammunition(character, weapon)
    if ammo.loaded == weapon.ammo_capacity:
        raise ValueError(f"{weapon.name} is already fully loaded.")
    if not ammo.spare_magazines or max(ammo.spare_magazines) <= ammo.loaded:
        raise ValueError("No spare magazine has more rounds than the loaded magazine.")
    index = max(range(len(ammo.spare_magazines)), key=ammo.spare_magazines.__getitem__)
    replacement = ammo.spare_magazines.pop(index)
    if ammo.loaded:
        ammo.spare_magazines.append(ammo.loaded)
    ammo.loaded = replacement
    return weapon


def ammunition_text(character: Character) -> str:
    weapon = character.active_weapon()
    if weapon is None:
        return "Ammo: no weapon equipped."
    ammo = character.ammunition.get(weapon.id)
    if weapon.ammo_capacity is None or ammo is None:
        return f"Ammo: {weapon.name} - not configured."
    magazines = ", ".join(str(count) for count in ammo.spare_magazines if count > 0) or "none"
    empty = " EMPTY; reload required." if ammo.loaded == 0 else ""
    return (
        f"Ammo: {weapon.name} {ammo.loaded}/{weapon.ammo_capacity} loaded; "
        f"{ammo.reserve} reserve rounds (spare magazines: {magazines}).{empty}"
    )
