from __future__ import annotations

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

    def narrate_unknown_command(self) -> str:
        return "I do not know that move yet. Type 'help' to see the current command list."
