from __future__ import annotations

from dataclasses import dataclass

from .dice import DiceResult, OpposedResult, roll_d6_pool, roll_opposed
from .models import Character


@dataclass(frozen=True)
class TestOutcome:
    label: str
    pool: int
    result: DiceResult
    threshold: int

    @property
    def success(self) -> bool:
        return self.result.hits >= self.threshold and not self.result.critical_glitch

    @property
    def net_hits(self) -> int:
        return self.result.hits - self.threshold


@dataclass(frozen=True)
class OpposedOutcome:
    label: str
    actor_pool: int
    defender_pool: int
    result: OpposedResult

    @property
    def success(self) -> bool:
        return self.result.actor_wins and not self.result.actor.critical_glitch

    @property
    def net_hits(self) -> int:
        return self.result.net_hits


def simple_test(
    character: Character,
    label: str,
    attribute: str,
    skill: str,
    threshold: int,
    modifier: int = 0,
) -> TestOutcome:
    pool = character.dice_pool(attribute, skill, modifier)
    result = roll_d6_pool(pool)
    return TestOutcome(label=label, pool=pool, result=result, threshold=threshold)


def opposed_test(
    actor: Character,
    defender: Character,
    label: str,
    actor_attribute: str,
    actor_skill: str,
    defender_attribute: str,
    defender_skill: str,
    actor_modifier: int = 0,
    defender_modifier: int = 0,
) -> OpposedOutcome:
    actor_pool = actor.dice_pool(actor_attribute, actor_skill, actor_modifier)
    defender_pool = defender.dice_pool(defender_attribute, defender_skill, defender_modifier)
    result = roll_opposed(actor_pool, defender_pool)
    return OpposedOutcome(
        label=label,
        actor_pool=actor_pool,
        defender_pool=defender_pool,
        result=result,
    )
