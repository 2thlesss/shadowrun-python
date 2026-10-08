from __future__ import annotations

import argparse
from pathlib import Path
from typing import Protocol

from .data import build_default_state
from .dice import roll_d6_pool
from .dm import OfflineDungeonMaster
from .models import GameState
from .ollama import OllamaConfig, OllamaDungeonMaster
from .rules import opposed_test, simple_test
from .state import load_game, save_game

DEFAULT_SAVE = Path("saves/session.json")
DEFAULT_OLLAMA_MODEL = "hf.co/bartowski/mistralai_Mistral-Small-3.2-24B-Instruct-2506-GGUF:Q5_K_M"


class DungeonMaster(Protocol):
    def intro(self, state: GameState) -> str:
        ...

    def describe_scene(self, state: GameState) -> str:
        ...

    def narrate_simple_test(self, outcome, state: GameState | None = None) -> str:
        ...

    def narrate_opposed_test(
        self,
        outcome,
        defender_name: str,
        state: GameState | None = None,
    ) -> str:
        ...

    def narrate_unknown_command(self) -> str:
        ...


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Shadowrun AI DM starter.")
    parser.add_argument("--save", type=Path, default=DEFAULT_SAVE, help="Path to the save file.")
    parser.add_argument("--new", action="store_true", help="Start a new session.")
    parser.add_argument(
        "--dm",
        choices=("offline", "ollama"),
        default="offline",
        help="Narrator backend to use.",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_OLLAMA_MODEL,
        help="Ollama model name to use with --dm ollama.",
    )
    parser.add_argument(
        "--ollama-url",
        default="http://localhost:11434/v1",
        help="OpenAI-compatible Ollama base URL.",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=0.55,
        help="Ollama narration creativity, used with --dm ollama.",
    )
    args = parser.parse_args()

    dm = build_dm(args.dm, args.model, args.ollama_url, args.temperature)
    state = load_or_create_state(args.save, args.new)

    print("\nShadowrun AI DM Starter")
    print("=======================\n")
    print(dm.intro(state) if not state.log else dm.describe_scene(state))
    print("\nType 'help' for commands.\n")

    while True:
        try:
            command = input("runner> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSaving before exit.")
            save_game(state, args.save)
            return 0

        if not command:
            continue

        if command.lower() in {"quit", "exit"}:
            save_game(state, args.save)
            print("Saved. See you in the shadows.")
            return 0

        response = handle_command(state, dm, command, args.save)
        print(f"\n{response}\n")


def build_dm(
    dm_name: str,
    model: str,
    ollama_url: str,
    temperature: float = 0.55,
) -> DungeonMaster:
    if dm_name == "ollama":
        return OllamaDungeonMaster(
            OllamaConfig(model=model, base_url=ollama_url, temperature=temperature)
        )
    return OfflineDungeonMaster()


def load_or_create_state(save_path: Path, force_new: bool) -> GameState:
    if save_path.exists() and not force_new:
        return load_game(save_path)
    return build_default_state()


def handle_command(
    state: GameState,
    dm: DungeonMaster,
    command: str,
    save_path: Path,
) -> str:
    lowered = command.lower()

    if lowered == "help":
        return help_text()
    if lowered == "look":
        return dm.describe_scene(state)
    if lowered == "sheet":
        return character_sheet(state)
    if lowered == "save":
        save_game(state, save_path)
        return f"Saved to {save_path}."
    if lowered == "rest":
        state.player.heal(1, "stun")
        state.add_log("player", command)
        save_game(state, save_path)
        return "You take a breath, check your gear, and clear one box of stun damage."
    if lowered.startswith("roll "):
        return handle_manual_roll(state, command, save_path)
    if lowered in {"perceive", "sneak", "talk"}:
        return handle_simple_action(state, dm, lowered, command, save_path)
    if lowered == "shoot":
        return handle_shoot(state, dm, command, save_path)
    if lowered.startswith("do "):
        return handle_freeform_action(state, dm, command[3:].strip(), command, save_path)

    return dm.narrate_unknown_command()


def handle_manual_roll(state: GameState, command: str, save_path: Path) -> str:
    parts = command.split()
    if len(parts) not in {3, 4}:
        return "Use: roll Attribute Skill [modifier]. Example: roll Agility Pistols -1"

    _, attribute, skill, *modifier_text = parts
    try:
        modifier = int(modifier_text[0]) if modifier_text else 0
    except ValueError:
        return "Modifier must be a number, like -1 or 2."

    pool = state.player.dice_pool(attribute, skill, modifier)
    result = roll_d6_pool(pool)
    state.add_log("player", command)
    state.add_log("roll", f"{attribute} + {skill}: {result.hits} hits")
    save_game(state, save_path)

    return (
        f"{attribute.title()} + {skill.title()}: {pool} dice -> {result.hits} hits "
        f"({result.status_text}; rolls: {result.roll_text})."
    )


def handle_simple_action(
    state: GameState,
    dm: DungeonMaster,
    action: str,
    command: str,
    save_path: Path,
) -> str:
    table = {
        "perceive": ("Read the alley", "Intuition", "Perception", 2),
        "sneak": ("Slip past the lookout", "Agility", "Infiltration", 2),
        "talk": ("Talk down the lookout", "Charisma", "Negotiation", 2),
    }
    label, attribute, skill, threshold = table[action]
    outcome = simple_test(state.player, label, attribute, skill, threshold)

    if action == "talk" and not outcome.success:
        tick_clock(state, "buyer_arrives")
    if action == "sneak" and outcome.result.critical_glitch:
        state.player.apply_damage(1, "stun")

    state.turn_number += 1
    state.add_log("player", command)
    state.add_log("roll", f"{label}: {outcome.result.hits} hits")
    save_game(state, save_path)
    return append_clock_warning(state, dm.narrate_simple_test(outcome, state))


def handle_shoot(
    state: GameState,
    dm: DungeonMaster,
    command: str,
    save_path: Path,
) -> str:
    targets = state.living_npcs()
    if not targets:
        return "There is no active target in the scene."

    target = targets[0]
    outcome = opposed_test(
        state.player,
        target,
        "Fire on the lookout",
        "Agility",
        "Pistols",
        "Reaction",
        "Dodge",
    )

    narration = dm.narrate_opposed_test(outcome, target.name, state)
    if outcome.success:
        damage = max(1, 3 + outcome.net_hits)
        target.apply_damage(damage, "physical")
        narration += f"\n{target.name} takes {damage} physical damage."
        if target.is_down:
            narration += f"\n{target.name} drops out of the fight."
    else:
        state.player.apply_damage(1, "stun")
        narration += "\nThe pressure costs you one box of stun damage."

    tick_clock(state, "buyer_arrives")
    state.turn_number += 1
    state.add_log("player", command)
    state.add_log("roll", f"Shoot: {outcome.result.actor.hits} vs {outcome.result.defender.hits}")
    save_game(state, save_path)
    return append_clock_warning(state, narration)


def handle_freeform_action(
    state: GameState,
    dm: DungeonMaster,
    action: str,
    command: str,
    save_path: Path,
) -> str:
    if not action:
        return "Use: do something specific. Example: do check the clinic door for a maglock."

    state.add_log("player", command)
    save_game(state, save_path)

    narrator = getattr(dm, "narrate_freeform_action", None)
    if narrator is None:
        return (
            "The offline narrator only knows structured commands for now. Try 'perceive', "
            "'sneak', 'talk', 'shoot', or 'roll Attribute Skill'."
        )
    return narrator(state, action)


def tick_clock(state: GameState, clock_name: str) -> None:
    if clock_name not in state.clocks:
        return
    state.clocks[clock_name] = max(0, state.clocks[clock_name] - 1)


def append_clock_warning(state: GameState, narration: str) -> str:
    if state.clocks.get("buyer_arrives") == 1:
        return f"{narration}\nA set of headlights turns onto the block."
    if state.clocks.get("buyer_arrives") == 0:
        return f"{narration}\nThe buyer has arrived. The job just got louder."
    return narration


def help_text() -> str:
    return (
        "Commands:\n"
        "  look                  Describe the current scene.\n"
        "  sheet                 Show your runner.\n"
        "  perceive              Roll Intuition + Perception.\n"
        "  sneak                 Roll Agility + Infiltration.\n"
        "  talk                  Roll Charisma + Negotiation.\n"
        "  shoot                 Roll Agility + Pistols against the lookout.\n"
        "  roll Attribute Skill  Make a manual dice-pool roll.\n"
        "  do <action>           Try a freeform action with the AI narrator.\n"
        "  rest                  Clear one stun damage.\n"
        "  save                  Save the session.\n"
        "  quit                  Save and exit."
    )


def character_sheet(state: GameState) -> str:
    character = state.player
    attributes = ", ".join(
        f"{name} {value}" for name, value in sorted(character.attributes.items())
    )
    skills = ", ".join(f"{name} {value}" for name, value in sorted(character.skills.items()))
    return (
        f"{character.name}, {character.role}\n"
        f"Attributes: {attributes}\n"
        f"Skills: {skills}\n"
        f"Damage: physical {character.physical_damage}/{character.physical_track}, "
        f"stun {character.stun_damage}/{character.stun_track}\n"
        f"Edge: {character.edge}"
    )
