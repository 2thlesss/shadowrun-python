from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

from .models import Armor, Character, GameState, InventoryItem, Weapon

Possession = Weapon | Armor | InventoryItem


def possessions(character: Character) -> list[Possession]:
    return [
        *character.weapons,
        *([character.armor] if character.armor else []),
        *character.carried_armor,
        *character.inventory,
    ]


def find_possession(character: Character, query: str) -> Possession:
    items = possessions(character)
    query = query.strip().casefold()
    exact = [item for item in items if item.id.casefold() == query or item.name.casefold() == query]
    matches = exact or [item for item in items if query and query in item.name.casefold()]
    if not matches:
        raise ValueError("No matching item. Use 'inv' or 'loot' to see item names and IDs.")
    if len(matches) > 1:
        raise ValueError("More than one item matches. Use its exact ID: " + ", ".join(item.id for item in matches))
    return matches[0]


def inventory_text(character: Character) -> str:
    lines = [f"{character.name}'s inventory | {character.nuyen} nuyen"]
    for item in possessions(character):
        detail = ""
        if isinstance(item, Weapon):
            if character.active_weapon() == item:
                detail += " [equipped]"
            ammo = character.ammunition.get(item.id)
            if ammo is not None:
                mags = ", ".join(map(str, ammo.spare_magazines)) or "none"
                detail += f" | {ammo.loaded}/{item.ammo_capacity} loaded; spare magazines: {mags}"
        elif isinstance(item, Armor):
            detail = f" | armor {item.ballistic}/{item.impact}"
            if character.armor == item:
                detail += " [equipped]"
        elif item.category == "medkit":
            detail = f" | rating {item.rating}; {item.supplies} treatments left"
        elif item.id in character.worn_item_ids:
            detail = " [worn]"
        lines.append(f"- {item.name} ({item.id}){detail}")
    if len(lines) == 1:
        lines.append("No items.")
    return "\n".join(lines)


def loot_source(state: GameState, query: str = "") -> Character:
    candidates = [npc for npc in state.npcs if npc.is_down]
    if query:
        exact = [npc for npc in candidates if npc.name.casefold() == query.casefold()]
        candidates = exact or [npc for npc in candidates if query.casefold() in npc.name.casefold()]
    if not candidates:
        raise ValueError("No matching downed NPC to loot.")
    if len(candidates) != 1:
        raise ValueError("Choose a downed NPC by name: " + ", ".join(npc.name for npc in candidates))
    return candidates[0]


def take_item(source: Character, recipient: Character, query: str) -> str:
    if not source.is_down:
        raise ValueError("Only downed NPCs can be looted.")
    if query.casefold() in {"money", "nuyen"}:
        if source.nuyen <= 0:
            raise ValueError("No nuyen left to take.")
        amount = source.nuyen
        recipient.nuyen += amount
        source.nuyen = 0
        return f"Took {amount} nuyen from {source.name}."
    item = find_possession(source, query)
    # Physical copies of the same model must have independent ammo and equipment IDs.
    existing_ids = {owned.id for owned in possessions(recipient)}
    transferred = replace(item, id=f"{item.id}-{uuid4().hex[:8]}") if item.id in existing_ids else item
    if isinstance(item, Weapon):
        ammo = source.ammunition.get(item.id)
        if item.ammo_capacity is not None and ammo is None:
            raise ValueError("This weapon has no ammunition record; cannot transfer it safely.")
        source.weapons.remove(item)
        recipient.weapons.append(transferred)
        if ammo is not None:
            recipient.ammunition[transferred.id] = source.ammunition.pop(item.id)
        if source.active_weapon_id == item.id:
            source.active_weapon_id = source.weapons[0].id if source.weapons else None
    elif isinstance(item, Armor):
        if source.armor == item:
            source.armor = None
        else:
            source.carried_armor.remove(item)
        recipient.carried_armor.append(transferred)
    else:
        source.inventory.remove(item)
        source.worn_item_ids.discard(item.id)
        recipient.inventory.append(transferred)
    return f"Took {item.name} from {source.name}."


def equip_item(character: Character, query: str) -> str:
    item = find_possession(character, query)
    if isinstance(item, Weapon):
        if character.active_weapon_id == item.id:
            raise ValueError(f"{item.name} is already equipped.")
        character.active_weapon_id = item.id
    elif isinstance(item, Armor):
        if character.armor == item:
            raise ValueError(f"{item.name} is already equipped.")
        character.carried_armor.remove(item)
        if character.armor is not None:
            character.carried_armor.append(character.armor)
        character.armor = item
    elif item.category == "clothing" and item.slot:
        if item.id in character.worn_item_ids:
            raise ValueError(f"{item.name} is already worn.")
        for other in character.inventory:
            if other.slot == item.slot:
                character.worn_item_ids.discard(other.id)
        character.worn_item_ids.add(item.id)
    else:
        raise ValueError("This item is carried, not equippable.")
    return f"Equipped {item.name}."
