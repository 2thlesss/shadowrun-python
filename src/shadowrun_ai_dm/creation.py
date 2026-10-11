from __future__ import annotations

from dataclasses import dataclass, field
from random import Random
from typing import Any

from .dice import DiceRng
from .gear import ARES_PREDATOR_IV, ARMOR_CLOTHING, ARMOR_JACKET, COLT_AMERICA_L36, LINED_COAT
from .models import Ammunition, Character, Contact, InventoryItem

ATTRIBUTES = ("Body", "Agility", "Reaction", "Strength", "Charisma", "Intuition", "Logic", "Willpower")


@dataclass(frozen=True)
class Metatype:
    cost: int
    minimums: tuple[int, ...]
    maximums: tuple[int, ...]
    traits: tuple[str, ...] = ()


METATYPES = {
    "Human": Metatype(0, (1,) * 8, (6,) * 8, ("Extra Edge",)),
    "Ork": Metatype(20, (4, 1, 1, 3, 1, 1, 1, 1), (9, 6, 6, 8, 5, 6, 5, 6), ("Low-light vision",)),
    "Dwarf": Metatype(25, (2, 1, 1, 3, 1, 1, 1, 2), (7, 6, 5, 8, 6, 6, 6, 7),
                      ("Thermographic vision", "+2 pathogen/toxin resistance dice (subsystem pending)")),
    "Elf": Metatype(30, (1, 2, 1, 1, 3, 1, 1, 1), (6, 7, 6, 6, 8, 6, 6, 6), ("Low-light vision",)),
    "Troll": Metatype(40, (5, 1, 1, 5, 1, 1, 1, 1), (10, 5, 6, 10, 4, 5, 5, 6),
                      ("Thermographic vision", "+1 natural armor", "+1 reach (melee pending)")),
}
ACTIVE_SKILLS = (
    "Pistols", "Dodge", "Perception", "Infiltration", "Negotiation", "First Aid",
    "Etiquette", "Con", "Leadership", "Intimidation", "Disguise", "Shadowing",
    "Climbing", "Gymnastics", "Running", "Swimming", "Palming", "Tracking",
    "Unarmed Combat", "Blades", "Clubs", "Automatics", "Longarms", "Armorer",
    "Computer", "Data Search", "Hardware", "Software", "Hacking", "Medicine",
    "Pilot Ground Craft", "Survival", "Escape Artist", "Locksmith",
)
KNOWLEDGE_CATEGORIES = {"Street", "Academic", "Professional", "Interests"}
LIFESTYLES = {
    "Street": (0, 1, 10), "Squatter": (500, 2, 20), "Low": (2000, 3, 50),
    "Middle": (5000, 4, 100), "High": (10000, 4, 500), "Luxury": (100000, 4, 1000),
}
WEAPONS = {weapon.id: weapon for weapon in (ARES_PREDATOR_IV, COLT_AMERICA_L36)}
ARMORS = {armor.id: armor for armor in (ARMOR_CLOTHING, ARMOR_JACKET, LINED_COAT)}
# Loaded magazines bundle a clip and regular ammunition at two nuyen per round.
CATALOG = {
    "ares-predator-iv": ("Ares Predator IV (empty)", 350),
    "colt-america-l36": ("Colt America L36 (empty)", 150),
    "armor-clothing": ("Armor Clothing", 500),
    "armor-jacket": ("Armor Jacket", 900),
    "lined-coat": ("Lined Coat", 700),
    "predator-mag": ("Loaded Predator magazine, 15 rounds", 35),
    "colt-mag": ("Loaded Colt magazine, 11 rounds", 27),
    "runner-clothes": ("Runner clothes", 100),
    **{f"medkit-{rating}": (f"Medkit rating {rating}, 3 treatment uses", rating * 100) for rating in range(1, 7)},
}
MAGAZINES = {"ares-predator-iv": "predator-mag", "colt-america-l36": "colt-mag"}


@dataclass
class CreationDraft:
    name: str = "New Runner"
    role: str = "Runner"
    metatype: str = "Human"
    attributes: dict[str, int] = field(default_factory=lambda: dict.fromkeys(ATTRIBUTES, 1))
    edge: int = 2
    skills: dict[str, int] = field(default_factory=dict)
    knowledge: dict[str, int] = field(default_factory=dict)
    knowledge_categories: dict[str, str] = field(default_factory=dict)
    languages: dict[str, int] = field(default_factory=dict)
    native_language: str = "English"
    contacts: list[Contact] = field(default_factory=list)
    resource_bp: int = 0
    lifestyle: str = "Street"
    purchases: dict[str, int] = field(default_factory=dict)
    weapon_id: str | None = None
    armor_id: str | None = None
    background: str = ""
    finalized_session: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {**vars(self), "contacts": [contact.to_dict() for contact in self.contacts]}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CreationDraft":
        values = dict(data)
        values["contacts"] = [Contact.from_dict(item) for item in data.get("contacts", [])]
        draft = cls(**values)
        draft.check_shape()
        return draft

    def check_shape(self) -> None:
        for text in (self.name, self.role, self.native_language, self.background, self.metatype, self.lifestyle):
            if not isinstance(text, str):
                raise ValueError("Draft names and descriptions must be text.")
        if not isinstance(self.knowledge_categories, dict) or any(not isinstance(value, str) for value in self.knowledge_categories.values()):
            raise ValueError("Knowledge categories must be text.")
        if any(value is not None and not isinstance(value, str) for value in (self.weapon_id, self.armor_id, self.finalized_session)):
            raise ValueError("Equipment IDs and session paths must be text.")
        if self.metatype not in METATYPES or self.lifestyle not in LIFESTYLES:
            raise ValueError("Unknown metatype or lifestyle in draft.")
        if set(self.attributes) != set(ATTRIBUTES):
            raise ValueError("Draft must contain all eight standard attributes.")
        for values in (self.attributes, self.skills, self.knowledge, self.languages, self.purchases):
            if not isinstance(values, dict) or any(not isinstance(key, str) or type(value) is not int for key, value in values.items()):
                raise ValueError("Draft ratings and quantities must be whole numbers.")
        if type(self.edge) is not int or type(self.resource_bp) is not int:
            raise ValueError("Edge and resources must be whole numbers.")
        for contact in self.contacts:
            if not isinstance(contact.name, str) or not isinstance(contact.role, str):
                raise ValueError("Contact names and roles must be text.")
            if type(contact.connection) is not int or type(contact.loyalty) is not int:
                raise ValueError("Contact ratings must be whole numbers.")

    def select_metatype(self, name: str) -> None:
        if name not in METATYPES:
            raise ValueError("Choose Human, Ork, Dwarf, Elf, or Troll.")
        self.metatype = name
        self.attributes = dict(zip(ATTRIBUTES, METATYPES[name].minimums))
        self.edge = 2 if name == "Human" else 1

    def costs(self) -> dict[str, int]:
        meta = METATYPES[self.metatype]
        attributes = sum(
            10 * (self.attributes[name] - low) + (15 if self.attributes[name] == high else 0)
            for name, low, high in zip(ATTRIBUTES, meta.minimums, meta.maximums)
        )
        edge_min, edge_max = (2, 7) if self.metatype == "Human" else (1, 6)
        free_knowledge = (self.attributes["Logic"] + self.attributes["Intuition"]) * 3
        knowledge_used = sum(self.knowledge.values()) + sum(self.languages.values())
        return {
            "Metatype": meta.cost,
            "Attributes": attributes,
            "Edge": (self.edge - edge_min) * 10 + (15 if self.edge == edge_max else 0),
            "Active skills": sum(self.skills.values()) * 4,
            "Extra knowledge/languages": max(0, knowledge_used - free_knowledge) * 2,
            "Contacts": sum(contact.connection + contact.loyalty for contact in self.contacts),
            "Resources": self.resource_bp,
        }

    def gear_cost(self) -> int:
        return LIFESTYLES[self.lifestyle][0] + sum(CATALOG[key][1] * count for key, count in self.purchases.items() if key in CATALOG)

    def errors(self) -> list[str]:
        self.check_shape()
        errors = []
        if not self.name.strip() or not self.role.strip() or not self.native_language.strip():
            errors.append("Name, role, and native language are required.")
        meta = METATYPES[self.metatype]
        for name, low, high in zip(ATTRIBUTES, meta.minimums, meta.maximums):
            if not low <= self.attributes[name] <= high:
                errors.append(f"{name} must be {low}-{high} for {self.metatype}.")
        if sum(self.attributes[name] == high for name, high in zip(ATTRIBUTES, meta.maximums)) > 1:
            errors.append("Only one standard attribute may start at its natural maximum.")
        edge_min, edge_max = (2, 7) if self.metatype == "Human" else (1, 6)
        if not edge_min <= self.edge <= edge_max:
            errors.append(f"Edge must be {edge_min}-{edge_max}.")
        if any(name not in ACTIVE_SKILLS for name in self.skills):
            errors.append("One or more active skills are outside the supported mundane skill list.")
        for label, ratings in (("Active skills", self.skills), ("Knowledge/languages", {**{f'knowledge:{k}': v for k, v in self.knowledge.items()}, **{f'language:{k}': v for k, v in self.languages.items()}})):
            if any(not name.strip() or not 1 <= rating <= 6 for name, rating in ratings.items()):
                errors.append(f"{label}: named skills must have ratings 1-6.")
            high = [rating for rating in ratings.values() if rating > 4]
            if len(high) > 2 or (6 in high and len(high) > 1):
                errors.append(f"{label}: choose one rating 6 OR up to two rating 5 skills; all others must be <=4.")
            if len({name.casefold() for name in ratings}) != len(ratings):
                errors.append(f"{label}: duplicate names differing only in case are not allowed.")
        if any(self.knowledge_categories.get(name) not in KNOWLEDGE_CATEGORIES for name in self.knowledge):
            errors.append("Knowledge skills need a category: Street, Academic, Professional, or Interests.")
        if any(not name.strip() for name in (*self.knowledge, *self.languages)):
            errors.append("Knowledge and language names cannot be blank.")
        if self.native_language.casefold() in {name.casefold() for name in self.languages}:
            errors.append("Your native language is free; do not also buy a rating for it.")
        free = (self.attributes["Logic"] + self.attributes["Intuition"]) * 3
        if sum(self.knowledge.values()) + sum(self.languages.values()) > free * 2:
            errors.append("Knowledge/language points cannot exceed twice the free allowance.")
        for contact in self.contacts:
            if not contact.name.strip() or not contact.role.strip() or not 1 <= contact.connection <= 6 or not 1 <= contact.loyalty <= 6:
                errors.append("Each contact needs a name, role, and Connection/Loyalty of 1-6.")
        if len({contact.name.casefold() for contact in self.contacts}) != len(self.contacts):
            errors.append("Contact names must be unique.")
        if not 0 <= self.resource_bp <= 50:
            errors.append("Resource allocation must be 0-50 BP.")
        for key, count in self.purchases.items():
            if key not in CATALOG or not 1 <= count <= 100:
                errors.append(f"Invalid purchase: {key}.")
            elif key not in MAGAZINES.values() and count != 1:
                errors.append(f"Only one {key} can be purchased in this creator.")
        for weapon_id, magazine in MAGAZINES.items():
            if magazine in self.purchases and weapon_id not in self.purchases:
                errors.append(f"Buy {weapon_id} before its magazines.")
        if self.weapon_id and (self.weapon_id not in WEAPONS or self.weapon_id not in self.purchases):
            errors.append("Selected weapon must be purchased.")
        if self.armor_id and (self.armor_id not in ARMORS or self.armor_id not in self.purchases):
            errors.append("Selected armor must be purchased.")
        costs = self.costs()
        if costs["Attributes"] > 200:
            errors.append("Standard attributes exceed the 200 BP cap.")
        if sum(costs.values()) > 400:
            errors.append("Build exceeds 400 BP.")
        if self.gear_cost() > self.resource_bp * 5000:
            errors.append("Gear and lifestyle exceed the allocated resource nuyen.")
        return errors

    def summary(self) -> str:
        costs = self.costs()
        free = (self.attributes["Logic"] + self.attributes["Intuition"]) * 3
        lines = [
            f"{self.name} | {self.metatype} | {self.role}",
            f"BP: {sum(costs.values())}/400 ({400 - sum(costs.values())} unspent)",
            "; ".join(f"{key}: {value}" for key, value in costs.items()),
            "Attributes: " + ", ".join(f"{key} {value}" for key, value in self.attributes.items()) + f"; Edge {self.edge}",
            f"Skills: {self.skills or 'none'}",
            f"Knowledge: {self.knowledge or 'none'}; languages: {self.languages or 'none'}; native: {self.native_language}",
            f"Free knowledge/language points: {free}; used: {sum(self.knowledge.values()) + sum(self.languages.values())}",
            f"Contacts: {', '.join(f'{c.name} ({c.role}, {c.connection}/{c.loyalty})' for c in self.contacts) or 'none'}",
            f"Resources: {self.gear_cost()}/{self.resource_bp * 5000} nuyen; lifestyle: {self.lifestyle} (one month)",
            f"Purchases: {self.purchases or 'none'}",
            f"Preferred weapon: {self.weapon_id or 'first purchased'}; armor: {self.armor_id or 'first purchased'}",
            f"Background: {self.background or 'none'}",
        ]
        errors = self.errors()
        lines.extend(["Fix before finishing:", *errors] if errors else ["Build is valid. Unspent BP/knowledge points are not carried into play."])
        return "\n".join(lines)

    def build_character(self, rng: DiceRng | None = None) -> Character:
        errors = self.errors()
        if errors:
            raise ValueError("\n".join(errors))
        roller = rng or Random()
        _, dice, multiplier = LIFESTYLES[self.lifestyle]
        leftover = self.resource_bp * 5000 - self.gear_cost()
        cash = (sum(roller.randint(1, 6) for _ in range(dice)) + min(leftover // 100, dice * 3)) * multiplier
        weapons = [WEAPONS[key] for key in self.purchases if key in WEAPONS]
        armors = [ARMORS[key] for key in self.purchases if key in ARMORS]
        armor = next((item for item in armors if item.id == self.armor_id), armors[0] if armors else None)
        ammunition = {}
        for weapon in weapons:
            count = self.purchases.get(MAGAZINES[weapon.id], 0)
            ammunition[weapon.id] = Ammunition(weapon.ammo_capacity if count else 0, [weapon.ammo_capacity] * max(0, count - 1))
        inventory = []
        if "runner-clothes" in self.purchases:
            inventory.append(InventoryItem("runner-clothes", "Runner clothes", "clothing", "outfit"))
        for rating in range(1, 7):
            if f"medkit-{rating}" in self.purchases:
                inventory.append(InventoryItem(f"medkit-{rating}", f"Medkit R{rating}", "medkit", rating=rating, supplies=3))
        return Character(
            name=self.name.strip(), role=self.role.strip(), metatype=self.metatype,
            attributes=dict(self.attributes), skills=dict(self.skills), edge=self.edge,
            weapons=weapons, active_weapon_id=self.weapon_id, armor=armor,
            carried_armor=[item for item in armors if item != armor], ammunition=ammunition,
            inventory=inventory, worn_item_ids={item.id for item in inventory if item.category == "clothing"},
            native_language=self.native_language, knowledge_skills=dict(self.knowledge),
            knowledge_categories=dict(self.knowledge_categories), languages=dict(self.languages),
            contacts=[Contact.from_dict(contact.to_dict()) for contact in self.contacts],
            lifestyle=self.lifestyle, nuyen=cash, creation_bp_spent=sum(self.costs().values()),
            metatype_traits=list(METATYPES[self.metatype].traits),
            notes=[self.background] if self.background.strip() else [],
        )
