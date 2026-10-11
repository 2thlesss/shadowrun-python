from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import Literal

from .dice import DiceResult, DiceRng, roll_d6_pool
from .ammunition import expend_round
from .models import (
    ArmorKind,
    Character,
    CombatTracker,
    DamageTrack,
    GameState,
    InitiativeEntry,
    Weapon,
)

PLAYER_ACTOR_ID = "player"
NPC_ACTOR_PREFIX = "npc:"
ActionKind = Literal["simple", "complex", "free"]


def action_available(tracker: CombatTracker, kind: ActionKind) -> bool:
    if kind == "free":
        return tracker.free_actions_remaining > 0 or tracker.simple_actions_remaining > 0
    return tracker.simple_actions_remaining >= (2 if kind == "complex" else 1)


def spend_action(state: GameState, kind: ActionKind) -> None:
    tracker = state.combat
    if tracker is None:
        return
    if current_tracker_entry(state) is None or not action_available(tracker, kind):
        raise ValueError(f"No {kind} action available")
    if kind == "free" and tracker.free_actions_remaining:
        tracker.free_actions_remaining -= 1
    else:
        tracker.simple_actions_remaining -= 2 if kind == "complex" else 1
    if tracker.simple_actions_remaining == 0:
        advance_tracker(state)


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
    full_defense: bool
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


def start_combat_tracker(
    state: GameState,
    rng: DiceRng | None = None,
    round_number: int = 1,
) -> CombatTracker:
    roller = rng or Random()
    entries = [
        initiative_entry_from_roll(PLAYER_ACTOR_ID, roll_initiative(state.player, roller))
    ]
    entries.extend(
        initiative_entry_from_roll(npc_actor_id(npc), roll_initiative(npc, roller))
        for npc in state.living_npcs()
    )
    entries = [
        entry
        for entry in sorted(
            entries,
            key=lambda entry: (
                entry.score,
                entry.edge,
                entry.initiative_attribute,
                entry.reaction,
            ),
            reverse=True,
        )
        if entry.score > 0
    ]
    tracker = CombatTracker(
        round_number=round_number,
        pass_number=1,
        action_index=0,
        entries=entries,
        full_defense_actor_ids=set(),
    )
    normalize_tracker_position(state, tracker)
    return tracker


def initiative_entry_from_roll(actor_id: str, roll: InitiativeRoll) -> InitiativeEntry:
    return InitiativeEntry(
        actor_id=actor_id,
        character_name=roll.character_name,
        initiative_attribute=roll.initiative_attribute,
        edge=roll.edge,
        reaction=roll.reaction,
        wound_modifier=roll.wound_modifier,
        initiative_passes=roll.initiative_passes,
        rolls=roll.roll.rolls,
        hits=roll.roll.hits,
        ones=roll.roll.ones,
        glitch=roll.roll.glitch,
        critical_glitch=roll.roll.critical_glitch,
        score=roll.score,
    )


def combat_turn_from_tracker(tracker: CombatTracker) -> CombatTurn:
    rolls = tuple(initiative_roll_from_entry(entry) for entry in tracker.entries)
    max_passes = max((entry.initiative_passes for entry in tracker.entries), default=0)
    passes = tuple(
        InitiativePass(
            number=pass_number,
            acting_character_names=tuple(
                entry.character_name
                for entry in tracker.entries
                if entry.initiative_passes >= pass_number
            ),
        )
        for pass_number in range(1, max_passes + 1)
    )
    return CombatTurn(initiative_rolls=rolls, passes=passes)


def initiative_roll_from_entry(entry: InitiativeEntry) -> InitiativeRoll:
    roll = DiceResult(
        pool_size=entry.initiative_attribute,
        rolls=entry.rolls,
        hits=entry.hits,
        ones=entry.ones,
        glitch=entry.glitch,
        critical_glitch=entry.critical_glitch,
    )
    return InitiativeRoll(
        character_name=entry.character_name,
        initiative_attribute=entry.initiative_attribute,
        edge=entry.edge,
        reaction=entry.reaction,
        wound_modifier=entry.wound_modifier,
        initiative_passes=entry.initiative_passes,
        roll=roll,
        score=entry.score,
    )


def current_tracker_entry(state: GameState) -> InitiativeEntry | None:
    if state.combat is None:
        return None
    entry = normalize_tracker_position(state, state.combat)
    if entry is not None:
        clear_full_defense(state, entry.actor_id)
    return entry


def normalize_tracker_position(
    state: GameState,
    tracker: CombatTracker,
) -> InitiativeEntry | None:
    while tracker.pass_number <= tracker.max_passes:
        pass_entries = tracker.entries_for_pass()
        while tracker.action_index < len(pass_entries):
            entry = pass_entries[tracker.action_index]
            if combatant_is_active(state, entry.actor_id):
                return entry
            tracker.action_index += 1
            tracker.reset_actions()

        tracker.pass_number += 1
        tracker.action_index = 0

    return None


def advance_tracker(state: GameState) -> InitiativeEntry | None:
    if state.combat is None:
        return None
    state.combat.action_index += 1
    state.combat.reset_actions()
    entry = normalize_tracker_position(state, state.combat)
    if entry is not None:
        clear_full_defense(state, entry.actor_id)
    return entry


def set_full_defense(state: GameState, actor_id: str) -> None:
    if state.combat is None:
        return
    state.combat.full_defense_actor_ids.add(actor_id)


def clear_full_defense(state: GameState, actor_id: str) -> None:
    if state.combat is None:
        return
    state.combat.full_defense_actor_ids.discard(actor_id)


def is_full_defense_active(state: GameState, actor_id: str) -> bool:
    if state.combat is None:
        return False
    return actor_id in state.combat.full_defense_actor_ids


def combatant_for_actor_id(state: GameState, actor_id: str) -> Character | None:
    if actor_id == PLAYER_ACTOR_ID:
        return state.player
    if actor_id.startswith(NPC_ACTOR_PREFIX):
        npc_name = actor_id.removeprefix(NPC_ACTOR_PREFIX)
        for npc in state.npcs:
            if npc.name == npc_name:
                return npc
    return None


def combatant_is_active(state: GameState, actor_id: str) -> bool:
    combatant = combatant_for_actor_id(state, actor_id)
    return combatant is not None and not combatant.is_down


def npc_actor_id(npc: Character) -> str:
    return f"{NPC_ACTOR_PREFIX}{npc.name}"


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
    expend_round(attacker, selected_weapon)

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
        full_defense=full_defense,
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
    natural = 1 if character.metatype == "Troll" else 0
    return natural + (character.armor.rating_for(armor_kind) if character.armor else 0)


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
