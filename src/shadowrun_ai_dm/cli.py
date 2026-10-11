from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path
from typing import Protocol

from .combat import (
    PLAYER_ACTOR_ID,
    advance_tracker,
    combat_turn_from_tracker,
    combatant_for_actor_id,
    current_tracker_entry,
    is_full_defense_active,
    npc_actor_id,
    resolve_ranged_attack,
    set_full_defense,
    start_combat_tracker,
)
from .data import build_default_state
from .dice import roll_d6_pool
from .dm import OfflineDungeonMaster
from .models import GameState
from .ollama import OllamaConfig, OllamaDungeonMaster
from .rules import simple_test
from .state import load_game, save_game

DEFAULT_SAVE = Path("saves/session.json")
DEFAULT_OLLAMA_MODEL = "hf.co/bartowski/mistralai_Mistral-Small-3.2-24B-Instruct-2506-GGUF:Q5_K_M"
COMMAND_ALIASES = {
    "?": "help",
    "h": "help",
    "l": "look",
    "sh": "sheet",
    "char": "sheet",
    "i": "initiative",
    "init": "initiative",
    "p": "perceive",
    "perc": "perceive",
    "sn": "sneak",
    "t": "talk",
    "tk": "talk",
    "atk": "shoot",
    "fire": "shoot",
    "def": "defend",
    "fd": "defend",
    "d": "defend",
    "r": "rest",
    "sv": "save",
    "q": "quit",
    "x": "quit",
    "cont": "continue",
    "c": "continue",
    "wait": "continue",
    "advance": "continue",
    "order": "turn",
    "who": "turn",
    "status": "turn",
    "st": "turn",
}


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

    def narrate_ranged_attack(self, outcome, state: GameState | None = None) -> str:
        ...

    def narrate_initiative(self, turn) -> str:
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

        if normalize_command(command).lower() in {"quit", "exit"}:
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
    normalized = normalize_command(command)
    lowered = normalized.lower()

    if lowered == "help":
        return help_text()
    if lowered == "look":
        return dm.describe_scene(state)
    if lowered == "sheet":
        return character_sheet(state)
    if lowered == "initiative":
        return handle_initiative(state, dm, normalized, save_path)
    if lowered == "turn":
        return combat_status_text(state)
    if lowered == "continue":
        return handle_continue(state, dm, normalized, save_path)
    if lowered == "defend":
        return handle_defend(state, normalized, save_path)
    if lowered == "save":
        save_game(state, save_path)
        return f"Saved to {save_path}."
    if lowered == "rest":
        blocker = player_action_blocker(state)
        if blocker:
            return blocker
        state.player.heal(1, "stun")
        state.add_log("player", normalized)
        save_game(state, save_path)
        return "You take a breath, check your gear, and clear one box of stun damage."
    if lowered.startswith("roll "):
        return handle_manual_roll(state, normalized, save_path)
    if lowered in {"perceive", "sneak", "talk"}:
        return handle_simple_action(state, dm, lowered, normalized, save_path)
    if lowered == "shoot":
        return handle_shoot(state, dm, normalized, save_path)
    if lowered.startswith("do "):
        return handle_freeform_action(state, dm, normalized[3:].strip(), normalized, save_path)

    return dm.narrate_unknown_command()


def normalize_command(command: str) -> str:
    stripped = command.strip()
    if not stripped:
        return stripped

    first, separator, remainder = stripped.partition(" ")
    expanded = COMMAND_ALIASES.get(first.lower(), first)
    return f"{expanded}{separator}{remainder}".strip()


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
    blocker = player_action_blocker(state)
    if blocker:
        return blocker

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
    blocker = player_action_blocker(state)
    if blocker:
        return blocker

    targets = state.living_npcs()
    if not targets:
        return "There is no active target in the scene."

    target = targets[0]
    outcome = resolve_ranged_attack(
        state.player,
        target,
        full_defense=is_full_defense_active(state, npc_actor_id(target)),
    )
    narration = dm.narrate_ranged_attack(outcome, state)
    if target.is_down:
        narration += f"\n{target.name} drops out of the fight."
        if not state.living_npcs():
            state.combat = None
        elif state.combat is not None:
            advance_tracker(state)
            narration = append_next_actor(narration, state)
    elif state.combat is not None:
        advance_tracker(state)
        narration = append_next_actor(narration, state)

    tick_clock(state, "buyer_arrives")
    state.turn_number += 1
    state.add_log("player", command)
    state.add_log(
        "roll",
        f"Shoot: {outcome.attack_roll.hits} vs {outcome.defense_roll.hits}, "
        f"{outcome.damage_boxes} {outcome.final_damage_track}",
    )
    save_game(state, save_path)
    return append_clock_warning(state, narration)


def handle_initiative(
    state: GameState,
    dm: DungeonMaster,
    command: str,
    save_path: Path,
) -> str:
    state.combat = start_combat_tracker(state)
    turn = combat_turn_from_tracker(state.combat)
    state.add_log("player", command)
    state.add_log(
        "initiative",
        ", ".join(f"{roll.character_name} {roll.score}" for roll in turn.initiative_rolls),
    )
    save_game(state, save_path)
    return append_next_actor(dm.narrate_initiative(turn), state)


def handle_continue(
    state: GameState,
    dm: DungeonMaster,
    command: str,
    save_path: Path,
) -> str:
    if state.player.is_down:
        return "Kestrel is down. The scene cannot advance until she gets help."

    if not state.living_npcs():
        state.combat = None
        return "No active opposition is left in the scene."

    if state.combat is None:
        return "No initiative order is active. Use 'init' to roll initiative first."

    active_entry = current_tracker_entry(state)
    if active_entry is None:
        next_round = state.combat.round_number + 1
        state.combat = start_combat_tracker(state, round_number=next_round)
        turn = combat_turn_from_tracker(state.combat)
        opening = f"Combat Turn {next_round} begins.\n{dm.narrate_initiative(turn)}"
        state.add_log("player", command)
        state.add_log(
            "initiative",
            ", ".join(f"{roll.character_name} {roll.score}" for roll in turn.initiative_rolls),
        )
        save_game(state, save_path)
        return append_next_actor(opening, state)

    if active_entry.actor_id == PLAYER_ACTOR_ID:
        return "It's Kestrel's action. Choose a move like 'shoot', 'sneak', 'talk', or 'do <action>'."

    actor = combatant_for_actor_id(state, active_entry.actor_id)
    if actor is None or actor.is_down:
        advance_tracker(state)
        save_game(state, save_path)
        return append_next_actor(f"{active_entry.character_name} can no longer act.", state)

    try:
        outcome = resolve_ranged_attack(
            actor,
            state.player,
            full_defense=is_full_defense_active(state, PLAYER_ACTOR_ID),
        )
    except ValueError:
        state.add_log("player", command)
        state.add_log("npc", f"{actor.name} has no usable ranged weapon")
        advance_tracker(state)
        save_game(state, save_path)
        return append_next_actor(f"{actor.name} has no usable ranged weapon and hesitates.", state)

    narration = dm.narrate_ranged_attack(outcome, state)
    if state.player.is_down:
        narration += "\nKestrel drops out of the fight."
        state.combat = None
    elif state.combat is not None:
        advance_tracker(state)
        narration = append_next_actor(narration, state)

    tick_clock(state, "buyer_arrives")
    state.turn_number += 1
    state.add_log("player", command)
    state.add_log(
        "roll",
        f"{actor.name} attack: {outcome.attack_roll.hits} vs {outcome.defense_roll.hits}, "
        f"{outcome.damage_boxes} {outcome.final_damage_track}",
    )
    save_game(state, save_path)
    return append_clock_warning(state, narration)


def handle_defend(
    state: GameState,
    command: str,
    save_path: Path,
) -> str:
    if state.combat is None:
        return "No initiative order is active. Use 'init' to roll initiative first."

    blocker = player_action_blocker(state)
    if blocker:
        return blocker

    set_full_defense(state, PLAYER_ACTOR_ID)
    advance_tracker(state)
    tick_clock(state, "buyer_arrives")
    state.turn_number += 1
    state.add_log("player", command)
    state.add_log("defense", "Kestrel enters full defense")
    save_game(state, save_path)

    narration = (
        "Kestrel gives up the attack window and goes on full defense, "
        "ready to dodge, duck, and let the armor do its work."
    )
    return append_clock_warning(state, append_next_actor(narration, state))


def combat_status_text(state: GameState) -> str:
    # Finding the current actor normalizes the tracker and expires defense.
    # Inspect a snapshot so a status command never changes play.
    snapshot = deepcopy(state)
    lines = [initiative_status_text(snapshot), "", "Condition monitors:"]
    for character in [state.player, *state.npcs]:
        condition = "DOWN" if character.is_down else "Active"
        lines.append(
            f"{character.name}: physical {character.physical_damage}/{character.physical_track}, "
            f"stun {character.stun_damage}/{character.stun_track} | "
            f"Wound modifier {character.wound_modifier} | {condition}"
        )
    if state.clocks:
        lines.append("")
        for name, remaining in sorted(state.clocks.items()):
            label = name.replace("_", " ").capitalize()
            progress = f"{remaining} ticks remaining" if remaining > 0 else "Complete"
            lines.append(f"{label}: {progress}.")
    return "\n".join(lines)


def initiative_status_text(state: GameState) -> str:
    if state.combat is None:
        return "No initiative order is active. Use 'init' to start one."

    active_entry = current_tracker_entry(state)
    if active_entry is None:
        return (
            f"Combat Turn {state.combat.round_number} is complete.\n"
            "Use 'cont' to start the next one."
        )

    lines = [
        f"Combat Turn {state.combat.round_number}, Initiative Pass {state.combat.pass_number}.",
    ]
    lines.append(f"Current action: {active_entry.character_name}.")

    pass_entries = state.combat.entries_for_pass()
    if pass_entries:
        order = ", ".join(
            f"{entry.character_name} ({entry.score})"
            for entry in pass_entries
            if (actor := combatant_for_actor_id(state, entry.actor_id)) is not None
            and not actor.is_down
        )
        lines.append(f"Pass order: {order}.")
    if state.combat.full_defense_actor_ids:
        names = [
            combatant_for_actor_id(state, actor_id).name
            for actor_id in sorted(state.combat.full_defense_actor_ids)
            if combatant_for_actor_id(state, actor_id) is not None
        ]
        if names:
            lines.append(f"Full defense: {', '.join(names)}.")
    return "\n".join(lines)


def player_action_blocker(state: GameState) -> str | None:
    if state.combat is None:
        return None

    active_entry = current_tracker_entry(state)
    if active_entry is None:
        return "This combat turn is complete. Use 'cont' to roll the next combat turn."
    if active_entry.actor_id != PLAYER_ACTOR_ID:
        return (
            f"It's {active_entry.character_name}'s action. Use 'cont' to resolve it, "
            "or 'turn' to check the order."
        )
    return None


def append_next_actor(narration: str, state: GameState) -> str:
    if state.combat is None:
        return narration

    active_entry = current_tracker_entry(state)
    if active_entry is None:
        return f"{narration}\nCombat turn complete. Use 'cont' to roll the next combat turn."
    return (
        f"{narration}\nNext action: {active_entry.character_name} "
        f"(Combat Turn {state.combat.round_number}, Pass {state.combat.pass_number})."
    )


def handle_freeform_action(
    state: GameState,
    dm: DungeonMaster,
    action: str,
    command: str,
    save_path: Path,
) -> str:
    blocker = player_action_blocker(state)
    if blocker:
        return blocker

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
        "  help (?)              Show this list.\n"
        "  look (l)              Describe the current scene.\n"
        "  sheet (sh)            Show your runner.\n"
        "  initiative (init)     Roll initiative for the current scene.\n"
        "  turn (status/st)      Show order, injuries, wound penalties, and clocks.\n"
        "  continue (cont/c)     Let the opposition act and advance the scene.\n"
        "  defend (fd)           Spend Kestrel's action on full defense.\n"
        "  perceive (perc)       Roll Intuition + Perception.\n"
        "  sneak (sn)            Roll Agility + Infiltration.\n"
        "  talk (tk)             Roll Charisma + Negotiation.\n"
        "  shoot (atk/fire)      Roll Agility + Pistols against the lookout.\n"
        "  roll Attribute Skill  Make a manual dice-pool roll.\n"
        "  do <action>           Try a freeform action with the AI narrator.\n"
        "  rest (r)              Clear one stun damage.\n"
        "  save (sv)             Save the session.\n"
        "  quit (q)              Save and exit."
    )


def character_sheet(state: GameState) -> str:
    character = state.player
    attributes = ", ".join(
        f"{name} {value}" for name, value in sorted(character.attributes.items())
    )
    skills = ", ".join(f"{name} {value}" for name, value in sorted(character.skills.items()))
    armor = character.armor.name if character.armor else "None"
    weapon = character.active_weapon()
    weapon_text = f"{weapon.name} ({weapon.damage_code})" if weapon else "None"
    return (
        f"{character.name}, {character.role}\n"
        f"Attributes: {attributes}\n"
        f"Skills: {skills}\n"
        f"Armor: {armor}\n"
        f"Active weapon: {weapon_text}\n"
        f"Damage: physical {character.physical_damage}/{character.physical_track}, "
        f"stun {character.stun_damage}/{character.stun_track}\n"
        f"Edge: {character.edge}"
    )
