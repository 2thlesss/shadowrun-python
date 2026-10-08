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

    def __post_init__(self) -> None:
        if self.physical_track is None:
            self.physical_track = 8 + ((self.attribute("Body") + 1) // 2)
        if self.stun_track is None:
            self.stun_track = 8 + ((self.attribute("Willpower") + 1) // 2)
        if self.active_weapon_id is None and self.weapons:
            self.active_weapon_id = self.weapons[0].id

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

        if track == "physical":
            self.physical_damage = min(self.physical_track, self.physical_damage + amount)
        else:
            self.stun_damage = min(self.stun_track, self.stun_damage + amount)

    def heal(self, amount: int, track: DamageTrack = "stun") -> None:
        if amount < 0:
            raise ValueError("healing cannot be negative")

        if track == "physical":
            self.physical_damage = max(0, self.physical_damage - amount)
        else:
            self.stun_damage = max(0, self.stun_damage - amount)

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
class GameState:
    session_id: str
    scene_title: str
    location: str
    objective: str
    player: Character
    npcs: list[Character] = field(default_factory=list)
    turn_number: int = 1
    clocks: dict[str, int] = field(default_factory=dict)
    log: list[LogEntry] = field(default_factory=list)

    def living_npcs(self) -> list[Character]:
        return [npc for npc in self.npcs if not npc.is_down]

    def add_log(self, kind: str, text: str) -> None:
        self.log.append(LogEntry(kind=kind, text=text))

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
            "log": [entry.to_dict() for entry in self.log],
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
            log=[LogEntry.from_dict(entry) for entry in data.get("log", [])],
        )
