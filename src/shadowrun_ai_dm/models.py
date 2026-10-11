from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

DamageTrack = Literal["physical", "stun"]
ArmorKind = Literal["ballistic", "impact"]


@dataclass(frozen=True)
class Weapon:
    id: str
    name: str
    skill: str
    damage_value: int
    damage_track: DamageTrack
    armor_penetration: int = 0
    armor_kind: ArmorKind = "ballistic"
    modes: tuple[str, ...] = ("SA",)
    ammo_capacity: int | None = None

    @property
    def damage_code(self) -> str:
        suffix = "P" if self.damage_track == "physical" else "S"
        ap = "0" if self.armor_penetration == 0 else str(self.armor_penetration)
        return f"{self.damage_value}{suffix}, AP {ap}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "skill": self.skill,
            "damage_value": self.damage_value,
            "damage_track": self.damage_track,
            "armor_penetration": self.armor_penetration,
            "armor_kind": self.armor_kind,
            "modes": list(self.modes),
            "ammo_capacity": self.ammo_capacity,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Weapon":
        return cls(
            id=data["id"],
            name=data["name"],
            skill=data["skill"],
            damage_value=data["damage_value"],
            damage_track=data["damage_track"],
            armor_penetration=data.get("armor_penetration", 0),
            armor_kind=data.get("armor_kind", "ballistic"),
            modes=tuple(data.get("modes", ("SA",))),
            ammo_capacity=data.get("ammo_capacity"),
        )


@dataclass(frozen=True)
class Armor:
    id: str
    name: str
    ballistic: int
    impact: int

    def rating_for(self, armor_kind: ArmorKind) -> int:
        return self.ballistic if armor_kind == "ballistic" else self.impact

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "ballistic": self.ballistic,
            "impact": self.impact,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Armor":
        return cls(
            id=data["id"],
            name=data["name"],
            ballistic=data["ballistic"],
            impact=data["impact"],
        )


@dataclass
class Ammunition:
    loaded: int
    spare_magazines: list[int] = field(default_factory=list)

    @property
    def reserve(self) -> int:
        return sum(self.spare_magazines)

    def to_dict(self) -> dict[str, Any]:
        return {"loaded": self.loaded, "spare_magazines": list(self.spare_magazines)}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Ammunition":
        return cls(loaded=data["loaded"], spare_magazines=list(data.get("spare_magazines", [])))


@dataclass
class InventoryItem:
    id: str
    name: str
    category: str = "gear"
    slot: str | None = None
    rating: int = 0
    supplies: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id, "name": self.name, "category": self.category, "slot": self.slot,
            "rating": self.rating, "supplies": self.supplies,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "InventoryItem":
        return cls(
            data["id"], data["name"], data.get("category", "gear"), data.get("slot"),
            data.get("rating", 0), data.get("supplies", 0),
        )


@dataclass
class Wound:
    track: DamageTrack
    boxes: int
    age_seconds: int | None = 0
    first_aid_attempted: bool = False
    magically_healed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return dict(vars(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Wound":
        return cls(**data)


@dataclass
class Contact:
    name: str
    role: str
    connection: int
    loyalty: int

    def to_dict(self) -> dict[str, Any]:
        return dict(vars(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Contact":
        return cls(**data)


@dataclass
class Character:
    name: str
    role: str
    attributes: dict[str, int]
    skills: dict[str, int]
    physical_damage: int = 0
    stun_damage: int = 0
    physical_track: int | None = None
    stun_track: int | None = None
    edge: int = 1
    initiative_passes: int = 1
    armor: Armor | None = None
    weapons: list[Weapon] = field(default_factory=list)
    active_weapon_id: str | None = None
    notes: list[str] = field(default_factory=list)
    ammunition: dict[str, Ammunition] = field(default_factory=dict)
    inventory: list[InventoryItem] = field(default_factory=list)
    carried_armor: list[Armor] = field(default_factory=list)
    worn_item_ids: set[str] = field(default_factory=set)
    nuyen: int = 0
    wounds: list[Wound] = field(default_factory=list)
    recovery_hours: int = 0
    metatype: str = "Human"
    essence: float = 6.0
    native_language: str = "English"
    knowledge_skills: dict[str, int] = field(default_factory=dict)
    knowledge_categories: dict[str, str] = field(default_factory=dict)
    languages: dict[str, int] = field(default_factory=dict)
    contacts: list[Contact] = field(default_factory=list)
    lifestyle: str = "Street"
    metatype_traits: list[str] = field(default_factory=list)
    creation_bp_spent: int | None = None

    def __post_init__(self) -> None:
        if self.physical_track is None:
            self.physical_track = 8 + ((self.attribute("Body") + 1) // 2)
        if self.stun_track is None:
            self.stun_track = 8 + ((self.attribute("Willpower") + 1) // 2)
        if self.active_weapon_id is None and self.weapons:
            self.active_weapon_id = self.weapons[0].id
        for weapon in self.weapons:
            if weapon.ammo_capacity is not None:
                # Legacy saves receive a loaded magazine, but no invented reserves.
                self.ammunition.setdefault(weapon.id, Ammunition(weapon.ammo_capacity))
                ammo = self.ammunition[weapon.id]
                counts = [ammo.loaded, *ammo.spare_magazines]
                if any(type(count) is not int or not 0 <= count <= weapon.ammo_capacity for count in counts):
                    raise ValueError(f"Invalid ammunition count for {weapon.name}")

    def attribute(self, name: str) -> int:
        return self.attributes.get(name.title(), 0)

    def skill(self, name: str) -> int:
        return self.skills.get(name.title(), 0)

    @property
    def wound_modifier(self) -> int:
        return -((self.physical_damage // 3) + (self.stun_damage // 3))

    def dice_pool(self, attribute: str, skill: str, modifier: int = 0) -> int:
        return max(
            0,
            self.attribute(attribute) + self.skill(skill) + self.wound_modifier + modifier,
        )

    @property
    def initiative_attribute(self) -> int:
        return self.attribute("Reaction") + self.attribute("Intuition")

    def active_weapon(self) -> Weapon | None:
        if not self.weapons:
            return None
        if self.active_weapon_id is None:
            return self.weapons[0]
        for weapon in self.weapons:
            if weapon.id == self.active_weapon_id:
                return weapon
        return self.weapons[0]

    def apply_damage(self, amount: int, track: DamageTrack = "physical") -> None:
        if amount < 0:
            raise ValueError("damage cannot be negative")

        self.sync_wounds()
        before = self.physical_damage if track == "physical" else self.stun_damage
        if track == "physical":
            self.physical_damage = min(self.physical_track, self.physical_damage + amount)
        else:
            self.stun_damage = min(self.stun_track, self.stun_damage + amount)
        after = self.physical_damage if track == "physical" else self.stun_damage
        if after > before:
            self.wounds.append(Wound(track, after - before))
            self.recovery_hours = 0

    def sync_wounds(self) -> None:
        # Old saves and direct condition edits may have no injury history.
        for track, damage in (("physical", self.physical_damage), ("stun", self.stun_damage)):
            recorded = sum(wound.boxes for wound in self.wounds if wound.track == track)
            if recorded < damage:
                self.wounds.append(Wound(track, damage - recorded, age_seconds=None))
            elif recorded > damage:
                excess = recorded - damage
                for wound in self.wounds:
                    if wound.track == track:
                        removed = min(excess, wound.boxes)
                        wound.boxes -= removed
                        excess -= removed
        self.wounds = [wound for wound in self.wounds if wound.boxes > 0]

    def heal(self, amount: int, track: DamageTrack = "stun") -> None:
        if amount < 0:
            raise ValueError("healing cannot be negative")

        self.sync_wounds()
        remaining = amount
        for wound in self.wounds:
            if wound.track == track:
                healed = min(remaining, wound.boxes)
                wound.boxes -= healed
                remaining -= healed
        if track == "physical":
            self.physical_damage = max(0, self.physical_damage - amount)
        else:
            self.stun_damage = max(0, self.stun_damage - amount)
        self.wounds = [wound for wound in self.wounds if wound.boxes > 0]

    @property
    def is_down(self) -> bool:
        return self.physical_damage >= self.physical_track or self.stun_damage >= self.stun_track

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "role": self.role,
            "attributes": self.attributes,
            "skills": self.skills,
            "physical_damage": self.physical_damage,
            "stun_damage": self.stun_damage,
            "physical_track": self.physical_track,
            "stun_track": self.stun_track,
            "edge": self.edge,
            "initiative_passes": self.initiative_passes,
            "armor": self.armor.to_dict() if self.armor else None,
            "weapons": [weapon.to_dict() for weapon in self.weapons],
            "active_weapon_id": self.active_weapon_id,
            "notes": self.notes,
            "ammunition": {key: ammo.to_dict() for key, ammo in self.ammunition.items()},
            "inventory": [item.to_dict() for item in self.inventory],
            "carried_armor": [armor.to_dict() for armor in self.carried_armor],
            "worn_item_ids": sorted(self.worn_item_ids),
            "nuyen": self.nuyen,
            "wounds": [wound.to_dict() for wound in self.wounds],
            "recovery_hours": self.recovery_hours,
            "metatype": self.metatype,
            "essence": self.essence,
            "native_language": self.native_language,
            "knowledge_skills": dict(self.knowledge_skills),
            "knowledge_categories": dict(self.knowledge_categories),
            "languages": dict(self.languages),
            "contacts": [contact.to_dict() for contact in self.contacts],
            "lifestyle": self.lifestyle,
            "metatype_traits": list(self.metatype_traits),
            "creation_bp_spent": self.creation_bp_spent,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Character":
        return cls(
            name=data["name"],
            role=data["role"],
            attributes=dict(data["attributes"]),
            skills=dict(data["skills"]),
            physical_damage=data.get("physical_damage", 0),
            stun_damage=data.get("stun_damage", 0),
            physical_track=data.get("physical_track"),
            stun_track=data.get("stun_track"),
            edge=data.get("edge", 1),
            initiative_passes=data.get("initiative_passes", 1),
            armor=Armor.from_dict(data["armor"]) if data.get("armor") else None,
            weapons=[Weapon.from_dict(weapon) for weapon in data.get("weapons", [])],
            active_weapon_id=data.get("active_weapon_id"),
            notes=list(data.get("notes", [])),
            ammunition={
                key: Ammunition.from_dict(ammo)
                for key, ammo in data.get("ammunition", {}).items()
            },
            inventory=[InventoryItem.from_dict(item) for item in data.get("inventory", [])],
            carried_armor=[Armor.from_dict(armor) for armor in data.get("carried_armor", [])],
            worn_item_ids=set(data.get("worn_item_ids", [])),
            nuyen=data.get("nuyen", 0),
            wounds=[Wound.from_dict(wound) for wound in data.get("wounds", [])],
            recovery_hours=data.get("recovery_hours", 0),
            metatype=data.get("metatype", "Human"),
            essence=data.get("essence", 6.0),
            native_language=data.get("native_language", "English"),
            knowledge_skills=dict(data.get("knowledge_skills", {})),
            knowledge_categories=dict(data.get("knowledge_categories", {})),
            languages=dict(data.get("languages", {})),
            contacts=[Contact.from_dict(contact) for contact in data.get("contacts", [])],
            lifestyle=data.get("lifestyle", "Street"),
            metatype_traits=list(data.get("metatype_traits", [])),
            creation_bp_spent=data.get("creation_bp_spent"),
        )


@dataclass
class LogEntry:
    kind: str
    text: str
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )

    def to_dict(self) -> dict[str, str]:
        return {"kind": self.kind, "text": self.text, "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data: dict[str, str]) -> "LogEntry":
        return cls(kind=data["kind"], text=data["text"], created_at=data["created_at"])


@dataclass
class InitiativeEntry:
    actor_id: str
    character_name: str
    initiative_attribute: int
    edge: int
    reaction: int
    wound_modifier: int
    initiative_passes: int
    rolls: tuple[int, ...]
    hits: int
    ones: int
    glitch: bool
    critical_glitch: bool
    score: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "actor_id": self.actor_id,
            "character_name": self.character_name,
            "initiative_attribute": self.initiative_attribute,
            "edge": self.edge,
            "reaction": self.reaction,
            "wound_modifier": self.wound_modifier,
            "initiative_passes": self.initiative_passes,
            "rolls": list(self.rolls),
            "hits": self.hits,
            "ones": self.ones,
            "glitch": self.glitch,
            "critical_glitch": self.critical_glitch,
            "score": self.score,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "InitiativeEntry":
        return cls(
            actor_id=data["actor_id"],
            character_name=data["character_name"],
            initiative_attribute=data["initiative_attribute"],
            edge=data["edge"],
            reaction=data["reaction"],
            wound_modifier=data["wound_modifier"],
            initiative_passes=data["initiative_passes"],
            rolls=tuple(data.get("rolls", ())),
            hits=data["hits"],
            ones=data["ones"],
            glitch=data["glitch"],
            critical_glitch=data["critical_glitch"],
            score=data["score"],
        )


@dataclass
class CombatTracker:
    round_number: int
    pass_number: int
    action_index: int
    entries: list[InitiativeEntry]
    full_defense_actor_ids: set[str] = field(default_factory=set)
    simple_actions_remaining: int = 2
    free_actions_remaining: int = 1
    shots_fired: int = 0

    def reset_actions(self) -> None:
        self.simple_actions_remaining = 2
        self.free_actions_remaining = 1
        self.shots_fired = 0

    def entries_for_pass(self, pass_number: int | None = None) -> list[InitiativeEntry]:
        selected_pass = self.pass_number if pass_number is None else pass_number
        return [
            entry
            for entry in self.entries
            if entry.initiative_passes >= selected_pass
        ]

    @property
    def max_passes(self) -> int:
        return max((entry.initiative_passes for entry in self.entries), default=0)

    def to_dict(self) -> dict[str, Any]:
        return {
            "round_number": self.round_number,
            "pass_number": self.pass_number,
            "action_index": self.action_index,
            "entries": [entry.to_dict() for entry in self.entries],
            "full_defense_actor_ids": sorted(self.full_defense_actor_ids),
            "simple_actions_remaining": self.simple_actions_remaining,
            "free_actions_remaining": self.free_actions_remaining,
            "shots_fired": self.shots_fired,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CombatTracker":
        return cls(
            round_number=data.get("round_number", 1),
            pass_number=data.get("pass_number", 1),
            action_index=data.get("action_index", 0),
            entries=[
                InitiativeEntry.from_dict(entry)
                for entry in data.get("entries", [])
            ],
            full_defense_actor_ids=set(data.get("full_defense_actor_ids", [])),
            simple_actions_remaining=data.get("simple_actions_remaining", 2),
            free_actions_remaining=data.get("free_actions_remaining", 1),
            shots_fired=data.get("shots_fired", 0),
        )


@dataclass
class GameState:
    session_id: str
    scene_title: str
    location: str
    objective: str
    player: Character
    npcs: list[Character] = field(default_factory=list)
    turn_number: int = 1
    clocks: dict[str, int] = field(default_factory=dict)
    combat: CombatTracker | None = None
    log: list[LogEntry] = field(default_factory=list)
    elapsed_seconds: int = 0
    medical_conditions: str = "poor"

    def living_npcs(self) -> list[Character]:
        return [npc for npc in self.npcs if not npc.is_down]

    def add_log(self, kind: str, text: str) -> None:
        if kind == "player" and text.partition(" ")[0].lower() not in {"rest", "sleep"}:
            self.player.recovery_hours = 0
        self.log.append(LogEntry(kind=kind, text=text))

    def advance_time(self, seconds: int) -> None:
        if seconds < 0:
            raise ValueError("Time cannot run backwards")
        self.elapsed_seconds += seconds
        for character in [self.player, *self.npcs]:
            for wound in character.wounds:
                if wound.age_seconds is not None:
                    wound.age_seconds += seconds

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "scene_title": self.scene_title,
            "location": self.location,
            "objective": self.objective,
            "player": self.player.to_dict(),
            "npcs": [npc.to_dict() for npc in self.npcs],
            "turn_number": self.turn_number,
            "clocks": self.clocks,
            "combat": self.combat.to_dict() if self.combat else None,
            "log": [entry.to_dict() for entry in self.log],
            "elapsed_seconds": self.elapsed_seconds,
            "medical_conditions": self.medical_conditions,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GameState":
        return cls(
            session_id=data["session_id"],
            scene_title=data["scene_title"],
            location=data["location"],
            objective=data["objective"],
            player=Character.from_dict(data["player"]),
            npcs=[Character.from_dict(npc) for npc in data.get("npcs", [])],
            turn_number=data.get("turn_number", 1),
            clocks=dict(data.get("clocks", {})),
            combat=CombatTracker.from_dict(data["combat"]) if data.get("combat") else None,
            log=[LogEntry.from_dict(entry) for entry in data.get("log", [])],
            elapsed_seconds=data.get("elapsed_seconds", 0),
            medical_conditions=data.get("medical_conditions", "poor"),
        )
