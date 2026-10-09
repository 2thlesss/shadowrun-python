from __future__ import annotations

from .combat import CombatTurn, RangedAttackResult
from .models import GameState
from .rules import OpposedOutcome, TestOutcome


class OfflineDungeonMaster:
    """A deterministic narrator used until a real AI provider is connected."""

    def intro(self, state: GameState) -> str:
        return (
            f"{state.scene_title}\n"
            f"{state.location}\n\n"
            f"Your job: {state.objective}\n\n"
            "A single sodium light flickers above a shuttered loading bay. "
            "A Redline lookout smokes under the awning, one hand near his jacket. "
            "The commlink is probably inside. The buyer is not far behind."
        )

    def describe_scene(self, state: GameState) -> str:
        npc_text = ", ".join(npc.name for npc in state.living_npcs()) or "no one still standing"
        return (
            f"Scene: {state.scene_title}\n"
            f"Location: {state.location}\n"
            f"Objective: {state.objective}\n"
            f"Visible opposition: {npc_text}."
        )

    def narrate_simple_test(self, outcome: TestOutcome, state: GameState | None = None) -> str:
        roll = outcome.result
        base = (
            f"{outcome.label}: {outcome.pool} dice -> {roll.hits} hits "
            f"({roll.status_text}; rolls: {roll.roll_text})."
        )

        if roll.critical_glitch:
            return f"{base}\nThe move goes sideways in the worst possible way."
        if outcome.success and roll.glitch:
            return f"{base}\nYou get what you wanted, but the situation picks up a sharp complication."
        if outcome.success:
            return f"{base}\nClean enough. You create an opening."
        if roll.glitch:
            return f"{base}\nYou miss the mark, and the failure makes noise."
        return f"{base}\nNot enough. The situation tightens around you."

    def narrate_opposed_test(
        self,
        outcome: OpposedOutcome,
        defender_name: str,
        state: GameState | None = None,
    ) -> str:
        actor = outcome.result.actor
        defender = outcome.result.defender
        base = (
            f"{outcome.label}: you roll {outcome.actor_pool} dice for {actor.hits} hits "
            f"({actor.status_text}; rolls: {actor.roll_text}). "
            f"{defender_name} rolls {outcome.defender_pool} dice for {defender.hits} hits "
            f"({defender.status_text}; rolls: {defender.roll_text})."
        )

        if actor.critical_glitch:
            return f"{base}\nYour timing collapses and {defender_name} gets the better of the exchange."
        if outcome.success:
            return f"{base}\nYou beat {defender_name} by {outcome.net_hits} net hit(s)."
        if actor.glitch:
            return f"{base}\nYou fail, and the attempt leaves you exposed."
        return f"{base}\n{defender_name} keeps the advantage."

    def narrate_ranged_attack(
        self,
        outcome: RangedAttackResult,
        state: GameState | None = None,
    ) -> str:
        attack = outcome.attack_roll
        defense = outcome.defense_roll
        defense_label = "full defense" if outcome.full_defense else "defense"
        base = (
            f"{outcome.attacker_name} fires {outcome.weapon.name}: "
            f"{outcome.attack_pool} dice -> {attack.hits} hits "
            f"({attack.status_text}; rolls: {attack.roll_text}). "
            f"{outcome.defender_name} uses {defense_label} with {outcome.defense_pool} dice -> "
            f"{defense.hits} hits ({defense.status_text}; rolls: {defense.roll_text})."
        )

        if not outcome.hit:
            return f"{base}\nThe shot misses."

        soak = outcome.soak_roll
        assert soak is not None
        damage_word = "Physical" if outcome.final_damage_track == "physical" else "Stun"
        return (
            f"{base}\n"
            f"Net hits: {outcome.net_hits}. Modified DV: {outcome.modified_damage_value}. "
            f"Armor: {outcome.armor_rating}, modified to {outcome.modified_armor_rating} "
            f"by AP {outcome.weapon.armor_penetration}.\n"
            f"{outcome.defender_name} soaks with {outcome.soak_pool} dice -> {soak.hits} hits "
            f"({soak.status_text}; rolls: {soak.roll_text}). "
            f"{outcome.defender_name} takes {outcome.damage_boxes} {damage_word} damage."
        )

    def narrate_initiative(self, turn: CombatTurn) -> str:
        if not turn.initiative_rolls:
            return "No one is able to act this combat turn."

        roll_lines = [
            (
                f"{roll.character_name}: Initiative {roll.initiative_attribute} + "
                f"{roll.roll.hits} hit(s) {roll.wound_modifier:+d} wound modifier = "
                f"{roll.score}"
            )
            for roll in turn.initiative_rolls
        ]
        pass_lines = [
            f"Pass {combat_pass.number}: {', '.join(combat_pass.acting_character_names)}"
            for combat_pass in turn.passes
        ]
        return "Initiative rolled.\n" + "\n".join(roll_lines + pass_lines)

    def narrate_unknown_command(self) -> str:
        return "I do not know that move yet. Type 'help' to see the current command list."
