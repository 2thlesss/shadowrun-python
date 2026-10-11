from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Callable

from .creation import ACTIVE_SKILLS, ARMORS, ATTRIBUTES, CATALOG, LIFESTYLES, METATYPES, WEAPONS, CreationDraft
from .models import Contact

CREATION_HELP = """Character creation commands:
  name <name> / role <role> / background <text>
  metatype Human|Ork|Dwarf|Elf|Troll   Resets attributes and Edge to racial minimums.
  starter                            Apply an editable starter build for this metatype.
  attribute <name> <rating>           Example: attribute Agility 4
  edge <rating>
  skill <name> <rating>               Example: skill First Aid 3 (0 removes a skill).
  skills                             List supported active skills.
  knowledge <category> <name> <rating>  Categories: Street, Academic, Professional, Interests.
  native <language> / language <name> <rating>
  contact <name> | <role> | <connection> | <loyalty>
  uncontact <name>
  resources <BP>                     0-50 BP, each worth 5,000 gear nuyen.
  lifestyle Street|Squatter|Low|Middle|High|Luxury
  catalog / buy <item-id> [quantity] / remove <item-id>
  weapon <item-id> / armor <item-id>   Choose starting equipped gear.
  show / help / finish / cancel
Edits autosave your draft. Budget errors can be corrected before finishing.
This version creates mundane runners. Qualities, skill groups, specializations,
cyberware, magic, and Matrix-specific creation are not available yet."""


def save_draft(draft: CreationDraft, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(draft.to_dict(), indent=2), encoding="utf-8")
    temporary.replace(path)


def starter_build(draft: CreationDraft) -> CreationDraft:
    result = CreationDraft(name=draft.name, role=draft.role, native_language=draft.native_language, background=draft.background)
    result.select_metatype(draft.metatype)
    result.attributes = {name: low + 2 for name, low in zip(ATTRIBUTES, METATYPES[result.metatype].minimums)}
    result.edge += 1
    result.skills = {"Pistols": 4, "Dodge": 3, "Perception": 3, "Infiltration": 3, "Negotiation": 2,
                     "First Aid": 2, "Etiquette": 2, "Con": 2, "Pilot Ground Craft": 2, "Climbing": 2}
    result.knowledge = {"Local Gangs": 3, "Local Safehouses": 3, "Emergency Procedures": 3, "Urban Sports": 3}
    result.knowledge_categories = {"Local Gangs": "Street", "Local Safehouses": "Street",
                                   "Emergency Procedures": "Professional", "Urban Sports": "Interests"}
    result.contacts = [Contact("Patch", "Street medic", 2, 4), Contact("Switch", "Fixer", 3, 3)]
    result.resource_bp = 2
    result.lifestyle = "Low"
    result.purchases = {"ares-predator-iv": 1, "predator-mag": 3, "armor-jacket": 1, "runner-clothes": 1, "medkit-3": 1}
    result.weapon_id = "ares-predator-iv"
    result.armor_id = "armor-jacket"
    return result


def edit_draft(draft: CreationDraft, command: str) -> CreationDraft:
    result = deepcopy(draft)
    verb, _, argument = command.strip().partition(" ")
    verb = verb.lower()
    argument = argument.strip()
    if verb == "starter":
        return starter_build(result)
    if verb in {"name", "role", "background", "native"}:
        if not argument:
            raise ValueError("Enter a value after the command.")
        setattr(result, {"native": "native_language"}.get(verb, verb), argument)
    elif verb == "metatype":
        result.select_metatype(argument.title())
    elif verb == "lifestyle":
        if argument.title() not in LIFESTYLES:
            raise ValueError("Unknown lifestyle.")
        result.lifestyle = argument.title()
    elif verb in {"edge", "resources"}:
        value = int(argument)
        if value < 0:
            raise ValueError("Value cannot be negative.")
        setattr(result, "resource_bp" if verb == "resources" else "edge", value)
    elif verb in {"attribute", "skill", "language", "knowledge"}:
        name, separator, number = argument.rpartition(" ")
        if not separator:
            raise ValueError("Enter a name followed by a whole-number rating.")
        rating = int(number)
        if not 0 <= rating <= 10:
            raise ValueError("Rating must be between 0 and 10; final limits depend on the choice.")
        name = name.strip().title()
        category = None
        if verb == "knowledge":
            category, _, name = name.partition(" ")
            if not name:
                raise ValueError("Use knowledge <category> <name> <rating>.")
        if verb == "attribute" and name not in ATTRIBUTES:
            raise ValueError("Unknown attribute. Use: " + ", ".join(ATTRIBUTES))
        if verb == "skill" and name not in ACTIVE_SKILLS:
            raise ValueError("Unknown or unsupported skill. Use 'skills'.")
        collection = getattr(result, {"attribute": "attributes", "skill": "skills", "language": "languages", "knowledge": "knowledge"}[verb])
        if rating == 0 and verb != "attribute":
            collection.pop(name, None)
            if verb == "knowledge":
                result.knowledge_categories.pop(name, None)
        else:
            collection[name] = rating
            if category:
                result.knowledge_categories[name] = category
    elif verb == "contact":
        parts = [part.strip() for part in argument.split("|")]
        if len(parts) != 4:
            raise ValueError("Use contact <name> | <role> | <connection> | <loyalty>.")
        contact = Contact(parts[0], parts[1], int(parts[2]), int(parts[3]))
        result.contacts = [existing for existing in result.contacts if existing.name.casefold() != contact.name.casefold()]
        result.contacts.append(contact)
    elif verb == "uncontact":
        result.contacts = [contact for contact in result.contacts if contact.name.casefold() != argument.casefold()]
    elif verb == "buy":
        parts = argument.split()
        if len(parts) not in {1, 2} or parts[0] not in CATALOG:
            raise ValueError("Use buy <catalog-id> [quantity]. See 'catalog'.")
        count = int(parts[1]) if len(parts) == 2 else 1
        if not 1 <= count <= 100:
            raise ValueError("Quantity must be 1-100.")
        result.purchases[parts[0]] = result.purchases.get(parts[0], 0) + count
    elif verb == "remove":
        result.purchases.pop(argument, None)
        if result.weapon_id == argument:
            result.weapon_id = None
        if result.armor_id == argument:
            result.armor_id = None
    elif verb in {"weapon", "armor"}:
        if argument not in (WEAPONS if verb == "weapon" else ARMORS):
            raise ValueError("Use a supported catalog ID.")
        setattr(result, f"{verb}_id", argument)
    else:
        raise ValueError("Unknown creation command. Type 'help'.")
    return result


def run_creator(
    path: Path, read: Callable[[str], str] = input, write: Callable[[str], None] = print,
) -> CreationDraft | None:
    draft = CreationDraft.from_dict(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else CreationDraft()
    if draft.finalized_session:
        raise ValueError(f"This draft already created a game: {draft.finalized_session}. Resume that save or use a new draft path.")
    save_draft(draft, path)
    write(f"Character creator | Draft: {path}\n{CREATION_HELP}")
    write("Start with 'name <your runner>', 'metatype <choice>', then 'starter' or build from scratch.")
    write(draft.summary())
    while True:
        try:
            command = read("create> ").strip()
        except (EOFError, KeyboardInterrupt):
            write("Draft saved. No game session was created.")
            return None
        lowered = command.lower()
        if lowered in {"cancel", "quit", "q"}:
            write("Draft saved. No game session was created.")
            return None
        if lowered in {"help", "?"}:
            write(CREATION_HELP)
        elif lowered == "show":
            write(draft.summary())
        elif lowered == "skills":
            write(", ".join(ACTIVE_SKILLS))
        elif lowered == "catalog":
            write("\n".join(f"{key}: {label} - {price} nuyen" for key, (label, price) in CATALOG.items()))
        elif lowered == "finish":
            errors = draft.errors()
            if errors:
                write("Cannot finish:\n" + "\n".join(errors))
            else:
                write(draft.summary())
                return draft
        elif command:
            try:
                candidate = edit_draft(draft, command)
                candidate.check_shape()
                save_draft(candidate, path)
                draft = candidate
                write(draft.summary())
            except ValueError as exc:
                write(str(exc))
