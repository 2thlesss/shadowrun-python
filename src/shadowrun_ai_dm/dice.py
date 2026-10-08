from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import Protocol


class DiceRng(Protocol):
    def randint(self, a: int, b: int) -> int:
        """Return a random integer in the inclusive range [a, b]."""


@dataclass(frozen=True)
class DiceResult:
    pool_size: int
    rolls: tuple[int, ...]
    hits: int
    ones: int
    glitch: bool
    critical_glitch: bool

    @property
    def roll_text(self) -> str:
        return ", ".join(str(roll) for roll in self.rolls) if self.rolls else "none"

    @property
    def status_text(self) -> str:
        if self.critical_glitch:
            return "critical glitch"
        if self.glitch:
            return "glitch"
        return "clean"


@dataclass(frozen=True)
class OpposedResult:
    actor: DiceResult
    defender: DiceResult
    net_hits: int

    @property
    def actor_wins(self) -> bool:
        return self.net_hits > 0


def roll_d6_pool(pool_size: int, rng: DiceRng | None = None) -> DiceResult:
    if pool_size < 0:
        raise ValueError("pool_size cannot be negative")

    roller = rng or Random()
    rolls = tuple(roller.randint(1, 6) for _ in range(pool_size))
    hits = sum(1 for roll in rolls if roll >= 5)
    ones = sum(1 for roll in rolls if roll == 1)
    glitch = pool_size > 0 and ones >= (pool_size + 1) // 2
    critical_glitch = glitch and hits == 0

    return DiceResult(
        pool_size=pool_size,
        rolls=rolls,
        hits=hits,
        ones=ones,
        glitch=glitch,
        critical_glitch=critical_glitch,
    )


def roll_opposed(
    actor_pool: int,
    defender_pool: int,
    rng: DiceRng | None = None,
) -> OpposedResult:
    roller = rng or Random()
    actor = roll_d6_pool(actor_pool, roller)
    defender = roll_d6_pool(defender_pool, roller)

    return OpposedResult(
        actor=actor,
        defender=defender,
        net_hits=actor.hits - defender.hits,
    )
