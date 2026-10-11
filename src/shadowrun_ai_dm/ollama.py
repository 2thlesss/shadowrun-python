from __future__ import annotations

import json
from json import JSONDecoder
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .ammunition import ammunition_text
from .inventory import inventory_text
from .healing import recovery_status
from .combat import CombatTurn, RangedAttackResult
from .dm import OfflineDungeonMaster
from .models import Character, GameState
from .prompts import AI_DM_NARRATION_PROMPT, AI_DM_SYSTEM_PROMPT
from .rules import OpposedOutcome, TestOutcome


class OllamaError(RuntimeError):
    """Raised when the local Ollama server cannot return a usable response."""


@dataclass(frozen=True)
class OllamaConfig:
    model: str = "hf.co/bartowski/mistralai_Mistral-Small-3.2-24B-Instruct-2506-GGUF:Q5_K_M"
    base_url: str = "http://localhost:11434/v1"
    temperature: float = 0.55
    timeout_seconds: int = 120


class OllamaDungeonMaster(OfflineDungeonMaster):
    def __init__(self, config: OllamaConfig | None = None) -> None:
        self.config = config or OllamaConfig()
        self._fallback = OfflineDungeonMaster()

    def intro(self, state: GameState) -> str:
        prompt = (
            "Write the opening narration for this campaign scene.\n\n"
            f"{state_summary(state)}\n\n"
            "Use the saved state as truth. Introduce the immediate situation and choices."
        )
        return self._complete_or_fallback(prompt, self._fallback.intro(state))

    def describe_scene(self, state: GameState) -> str:
        prompt = (
            "Describe the current scene from the player's point of view.\n\n"
            f"{state_summary(state)}\n\n"
            "Mention visible threats and useful affordances. Do not change the state."
        )
        return self._complete_or_fallback(prompt, self._fallback.describe_scene(state))

    def narrate_simple_test(self, outcome: TestOutcome, state: GameState | None = None) -> str:
        mechanical_text = self._fallback.narrate_simple_test(outcome)
        state_text = f"\n\nCurrent state:\n{state_summary(state)}" if state else ""
        prompt = (
            "Narrate the consequence of this exact test result.\n\n"
            f"Mechanical result:\n{mechanical_text}\n\n"
            f"{state_text}\n\n"
            "Preserve the outcome exactly. Add atmosphere, NPC reaction, and a clear next choice."
        )
        return f"{mechanical_text}\n\n{self._complete_or_fallback(prompt, '')}".rstrip()

    def narrate_opposed_test(
        self,
        outcome: OpposedOutcome,
        defender_name: str,
        state: GameState | None = None,
    ) -> str:
        mechanical_text = self._fallback.narrate_opposed_test(outcome, defender_name)
        state_text = f"\n\nCurrent state:\n{state_summary(state)}" if state else ""
        prompt = (
            "Narrate the consequence of this exact opposed test result.\n\n"
            f"Mechanical result:\n{mechanical_text}\n\n"
            f"{state_text}\n\n"
            "Preserve the outcome exactly. Add atmosphere, combat texture, and a clear next choice."
        )
        return f"{mechanical_text}\n\n{self._complete_or_fallback(prompt, '')}".rstrip()

    def narrate_ranged_attack(
        self,
        outcome: RangedAttackResult,
        state: GameState | None = None,
    ) -> str:
        mechanical_text = self._fallback.narrate_ranged_attack(outcome, state)
        state_text = f"\n\nCurrent state:\n{state_summary(state)}" if state else ""
        prompt = (
            "Narrate this exact ranged combat result.\n\n"
            f"Mechanical result:\n{mechanical_text}\n\n"
            f"{state_text}\n\n"
            "Preserve every mechanical result exactly. Do not add unlisted wounds, gear, NPCs, "
            "reinforcements, return fire, counterattacks, or extra shots. The defender may react "
            "to being attacked, but does not attack back unless a separate defender attack result "
            "is provided. Treat the defender's defense roll as dodging, bracing, or armor taking "
            "the hit, never as firing back. Focus on the immediate aftermath and the player's next choice."
        )
        return f"{mechanical_text}\n\n{self._complete_or_fallback(prompt, '')}".rstrip()

    def narrate_initiative(self, turn: CombatTurn) -> str:
        return self._fallback.narrate_initiative(turn)

    def narrate_freeform_action(self, state: GameState, action: str) -> str:
        prompt = (
            "The player is attempting a freeform action that the rules host has not modeled yet.\n\n"
            f"{state_summary(state)}\n\n"
            f"Player action: {action}\n\n"
            "Respond as the GM. If the action is risky, describe the risk and suggest an existing "
            "command such as perceive, sneak, talk, shoot, or roll Attribute Skill. Do not resolve "
            "major uncertainty without a roll."
        )
        fallback = (
            "That is a good move, but this prototype needs a roll or a known command for risky actions. "
            "Try 'perceive', 'sneak', 'talk', 'shoot', or 'roll Attribute Skill'."
        )
        return self._complete_or_fallback(prompt, fallback)

    def _complete_or_fallback(self, prompt: str, fallback: str) -> str:
        try:
            return self.complete(prompt)
        except OllamaError as exc:
            if fallback:
                return f"{fallback}\n\n[Local AI unavailable: {exc}]"
            return f"[Local AI unavailable: {exc}]"

    def complete(self, prompt: str) -> str:
        payload = {
            "model": self.config.model,
            "messages": [
                {
                    "role": "system",
                    "content": f"{AI_DM_SYSTEM_PROMPT}\n\n{AI_DM_NARRATION_PROMPT}",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": self.config.temperature,
            "stream": False,
        }
        body = json.dumps(payload).encode("utf-8")
        request = Request(
            f"{self.config.base_url.rstrip('/')}/chat/completions",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.config.timeout_seconds) as response:
                raw = response.read().decode("utf-8")
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise OllamaError(f"Ollama returned HTTP {exc.code}: {detail}") from exc
        except URLError as exc:
            raise OllamaError(f"could not reach Ollama at {self.config.base_url}") from exc
        except TimeoutError as exc:
            raise OllamaError("the local model timed out") from exc

        try:
            data = json.loads(raw)
            content = data["choices"][0]["message"]["content"].strip()
            return extract_narration(content)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise OllamaError("Ollama returned an unexpected response shape") from exc


def state_summary(state: GameState) -> str:
    return "\n".join(
        [
            f"Session: {state.session_id}",
            f"Turn: {state.turn_number}",
            f"Scene: {state.scene_title}",
            f"Location: {state.location}",
            f"Objective: {state.objective}",
            f"Player: {character_summary(state.player)}",
            f"NPCs: {npc_summary(state.npcs)}",
            f"Clocks: {state.clocks}",
            recovery_status(state),
            f"Recent log: {recent_log(state)}",
        ]
    )


def character_summary(character: Character) -> str:
    armor = character.armor.name if character.armor else "no armor"
    weapon = character.active_weapon().name if character.active_weapon() else "no weapon"
    return (
        f"{character.name}, {character.metatype}, {character.role}; "
        f"Essence {character.essence}; native language {character.native_language}; "
        f"knowledge {character.knowledge_skills}; languages {character.languages}; "
        f"contacts (not present in scene): {[contact.to_dict() for contact in character.contacts]}; "
        f"background notes {character.notes}; "
        f"physical {character.physical_damage}/{character.physical_track}, "
        f"stun {character.stun_damage}/{character.stun_track}; "
        f"wound modifier {character.wound_modifier}; "
        f"armor {armor}; active weapon {weapon}; {ammunition_text(character)}\n"
        f"{inventory_text(character)}"
    )


def npc_summary(npcs: list[Character]) -> str:
    if not npcs:
        return "none"
    return "; ".join(character_summary(npc) for npc in npcs)


def recent_log(state: GameState, limit: int = 6) -> str:
    if not state.log:
        return "none"
    entries = state.log[-limit:]
    return " | ".join(f"{entry.kind}: {entry.text}" for entry in entries)


def extract_narration(content: str) -> str:
    stripped = content.strip()
    if not stripped:
        return stripped

    decoded = _decode_json_objects(stripped)
    narration_parts = [
        item["narration"].strip()
        for item in decoded
        if isinstance(item, dict)
        and isinstance(item.get("narration"), str)
        and item["narration"].strip()
    ]
    if narration_parts:
        return "\n\n".join(narration_parts)

    try:
        data = json.loads(stripped)
    except json.JSONDecodeError:
        return stripped

    if isinstance(data, dict) and isinstance(data.get("narration"), str):
        return data["narration"].strip()
    return stripped


def _decode_json_objects(content: str) -> list[Any]:
    decoder = JSONDecoder()
    objects: list[Any] = []
    index = 0

    while index < len(content):
        brace_index = content.find("{", index)
        if brace_index == -1:
            break
        try:
            value, end_index = decoder.raw_decode(content, brace_index)
        except json.JSONDecodeError:
            index = brace_index + 1
            continue
        objects.append(value)
        index = end_index

    return objects
