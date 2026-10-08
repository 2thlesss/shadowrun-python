from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

DamageTrack = Literal["physical", "stun"]


@dataclass
class Character:
    name: str
    role: str
    attributes: dict[str, int]
    skills: dict[str, int]
    physical_damage: int = 0
    stun_damage: int = 0
    physical_track: int = 10
    stun_track: int = 10
    edge: int = 1
    notes: list[str] = field(default_factory=list)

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
            physical_track=data.get("physical_track", 10),
            stun_track=data.get("stun_track", 10),
            edge=data.get("edge", 1),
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
