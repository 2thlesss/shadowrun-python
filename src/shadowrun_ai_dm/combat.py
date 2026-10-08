from __future__ import annotations

from dataclasses import dataclass
from random import Random

from .dice import DiceResult, DiceRng, roll_d6_pool
from .models import ArmorKind, Character, DamageTrack, Weapon


@dataclass(frozen=True)
class InitiativeRoll:
    character_name: str
    initiative_attribute: int
    edge: int
    reaction: int
    wound_modifier: int
    initiative_passes: int
    roll: DiceResult
    score: int


@dataclass(frozen=True)
class InitiativePass:
    number: int
    acting_character_names: tuple[str, ...]


@dataclass(frozen=True)
class CombatTurn:
    initiative_rolls: tuple[InitiativeRoll, ...]
    passes: tuple[InitiativePass, ...]


@dataclass(frozen=True)
class RangedAttackResult:
    attacker_name: str
    defender_name: str
    weapon: Weapon
    attack_pool: int
    defense_pool: int
    attack_roll: DiceResult
    defense_roll: DiceResult
    net_hits: int
    hit: bool
    base_damage_value: int
    modified_damage_value: int
    armor_kind: ArmorKind
    armor_rating: int
    modified_armor_rating: int
    final_damage_track: DamageTrack
    soak_pool: int
    soak_roll: DiceResult | None
    damage_boxes: int

    @property
    def missed(self) -> bool:
        return not self.hit


def roll_initiative(character: Character, rng: DiceRng | None = None) -> InitiativeRoll:
    roller = rng or Random()
    attribute = character.initiative_attribute
    roll = roll_d6_pool(attribute, roller)
    score = max(0, attribute + roll.hits + character.wound_modifier)
    return InitiativeRoll(
        character_name=character.name,
        initiative_attribute=attribute,
        edge=character.edge,
        reaction=character.attribute("Reaction"),
        wound_modifier=character.wound_modifier,
        initiative_passes=max(1, min(4, character.initiative_passes)),
        roll=roll,
        score=score,
    )


def start_combat_turn(
    combatants: list[Character],
    rng: DiceRng | None = None,
) -> CombatTurn:
    roller = rng or Random()
    rolls = tuple(roll_initiative(character, roller) for character in combatants)
    acting_rolls = tuple(roll for roll in rolls if roll.score > 0)
    sorted_rolls = tuple(
        sorted(
            acting_rolls,
            key=lambda roll: (
                roll.score,
                roll.edge,
                roll.initiative_attribute,
                roll.reaction,
            ),
            reverse=True,
        )
    )
    max_passes = max((roll.initiative_passes for roll in sorted_rolls), default=0)
    passes = tuple(
        InitiativePass(
            number=pass_number,
            acting_character_names=tuple(
                roll.character_name
                for roll in sorted_rolls
                if roll.initiative_passes >= pass_number
            ),
        )
        for pass_number in range(1, max_passes + 1)
    )
    return CombatTurn(initiative_rolls=sorted_rolls, passes=passes)


def resolve_ranged_attack(
    attacker: Character,
    defender: Character,
    weapon: Weapon | None = None,
    attacker_modifier: int = 0,
    defender_modifier: int = 0,
    full_defense: bool = False,
    previous_defenses: int = 0,
    rng: DiceRng | None = None,
) -> RangedAttackResult:
    roller = rng or Random()
    selected_weapon = weapon or attacker.active_weapon()
    if selected_weapon is None:
        raise ValueError(f"{attacker.name} has no weapon for a ranged attack")

    attack_pool = attacker.dice_pool("Agility", selected_weapon.skill, attacker_modifier)
    attack_roll = roll_d6_pool(attack_pool, roller)

    defense_pool = ranged_defense_pool(
        defender,
        modifier=defender_modifier,
        full_defense=full_defense,
        previous_defenses=previous_defenses,
    )
    defense_roll = roll_d6_pool(defense_pool, roller)
    net_hits = attack_roll.hits - defense_roll.hits
    hit = net_hits > 0 and not attack_roll.critical_glitch

    armor_rating = armor_rating_for(defender, selected_weapon.armor_kind)
    modified_armor = modified_armor_rating(armor_rating, selected_weapon.armor_penetration)
    modified_damage = selected_weapon.damage_value + max(0, net_hits)
    final_track = final_damage_track(
        selected_weapon.damage_track,
        modified_damage,
        modified_armor,
    )

    soak_pool = 0
    soak_roll: DiceResult | None = None
    damage_boxes = 0
    if hit:
        soak_pool = defender.attribute("Body") + modified_armor
        soak_roll = roll_d6_pool(soak_pool, roller)
        damage_boxes = max(0, modified_damage - soak_roll.hits)
        if damage_boxes:
            defender.apply_damage(damage_boxes, final_track)

    return RangedAttackResult(
        attacker_name=attacker.name,
        defender_name=defender.name,
        weapon=selected_weapon,
        attack_pool=attack_pool,
        defense_pool=defense_pool,
        attack_roll=attack_roll,
        defense_roll=defense_roll,
        net_hits=max(0, net_hits),
        hit=hit,
        base_damage_value=selected_weapon.damage_value,
        modified_damage_value=modified_damage,
        armor_kind=selected_weapon.armor_kind,
        armor_rating=armor_rating,
        modified_armor_rating=modified_armor,
        final_damage_track=final_track,
        soak_pool=soak_pool,
        soak_roll=soak_roll,
        damage_boxes=damage_boxes,
    )


def ranged_defense_pool(
    defender: Character,
    modifier: int = 0,
    full_defense: bool = False,
    previous_defenses: int = 0,
) -> int:
    skill_bonus = defender.skill("Dodge") if full_defense else 0
    pool = (
        defender.attribute("Reaction")
        + defender.wound_modifier
        + skill_bonus
        + modifier
        - max(0, previous_defenses)
    )
    return max(0, pool)


def armor_rating_for(character: Character, armor_kind: ArmorKind) -> int:
    if character.armor is None:
        return 0
    return character.armor.rating_for(armor_kind)


def modified_armor_rating(armor_rating: int, armor_penetration: int) -> int:
    if armor_rating <= 0 and armor_penetration > 0:
        return 0
    return max(0, armor_rating + armor_penetration)


def final_damage_track(
    weapon_damage_track: DamageTrack,
    modified_damage_value: int,
    modified_armor: int,
) -> DamageTrack:
    if weapon_damage_track == "physical" and modified_damage_value <= modified_armor:
        return "stun"
    return weapon_damage_track
