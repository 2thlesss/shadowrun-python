import tempfile
import unittest
from pathlib import Path

from shadowrun_ai_dm.cli import build_dm, combat_status_text, handle_command, normalize_command
from shadowrun_ai_dm.data import build_default_state
from shadowrun_ai_dm.models import CombatTracker, InitiativeEntry
from shadowrun_ai_dm.ollama import OllamaDungeonMaster


class CliTests(unittest.TestCase):
    def test_normalizes_command_aliases(self):
        self.assertEqual(normalize_command("init"), "initiative")
        self.assertEqual(normalize_command("cont"), "continue")
        self.assertEqual(normalize_command("c"), "continue")
        self.assertEqual(normalize_command("fd"), "defend")
        self.assertEqual(normalize_command("wait"), "continue")
        self.assertEqual(normalize_command("perc"), "perceive")
        self.assertEqual(normalize_command("q"), "quit")
        self.assertEqual(normalize_command("r Agility Pistols"), "rest Agility Pistols")
        self.assertEqual(
            normalize_command("do inspect the keypad"),
            "do inspect the keypad",
        )

    def test_builds_ollama_dm(self):
        dm = build_dm("ollama", "test-model", "http://localhost:11434/v1", 0.3)

        self.assertIsInstance(dm, OllamaDungeonMaster)
        self.assertEqual(dm.config.model, "test-model")
        self.assertEqual(dm.config.temperature, 0.3)

    def test_freeform_action_has_offline_fallback(self):
        state = build_default_state()
        dm = build_dm("offline", "unused", "http://localhost:11434/v1")

        with tempfile.TemporaryDirectory() as tmp:
            response = handle_command(
                state,
                dm,
                "do inspect the keypad",
                Path(tmp) / "session.json",
            )

        self.assertIn("structured commands", response)
        self.assertEqual(state.log[-1].text, "do inspect the keypad")

    def test_continue_resolves_npc_action(self):
        state = build_default_state()
        state.combat = CombatTracker(
            round_number=1,
            pass_number=1,
            action_index=0,
            entries=[
                initiative_entry("npc:Redline Lookout", "Redline Lookout", 12),
                initiative_entry("player", "Kestrel", 10),
            ],
        )
        dm = build_dm("offline", "unused", "http://localhost:11434/v1")

        with tempfile.TemporaryDirectory() as tmp:
            response = handle_command(
                state,
                dm,
                "cont",
                Path(tmp) / "session.json",
            )

        self.assertIn("Redline Lookout fires Colt America L36", response)
        self.assertEqual(state.log[-2].text, "continue")
        self.assertIn("Redline Lookout attack:", state.log[-1].text)

    def test_player_attack_waits_when_npc_has_current_action(self):
        state = build_default_state()
        state.combat = CombatTracker(
            round_number=1,
            pass_number=1,
            action_index=0,
            entries=[
                initiative_entry("npc:Redline Lookout", "Redline Lookout", 12),
                initiative_entry("player", "Kestrel", 10),
            ],
        )
        dm = build_dm("offline", "unused", "http://localhost:11434/v1")

        with tempfile.TemporaryDirectory() as tmp:
            response = handle_command(
                state,
                dm,
                "shoot",
                Path(tmp) / "session.json",
            )

        self.assertIn("It's Redline Lookout's action", response)

    def test_defend_sets_full_defense_and_advances_turn(self):
        state = build_default_state()
        state.combat = CombatTracker(
            round_number=1,
            pass_number=1,
            action_index=0,
            entries=[
                initiative_entry("player", "Kestrel", 12),
                initiative_entry("npc:Redline Lookout", "Redline Lookout", 10),
            ],
        )
        dm = build_dm("offline", "unused", "http://localhost:11434/v1")

        with tempfile.TemporaryDirectory() as tmp:
            response = handle_command(
                state,
                dm,
                "fd",
                Path(tmp) / "session.json",
            )

        self.assertIn("full defense", response)
        self.assertIn("Next action: Redline Lookout", response)
        self.assertIn("player", state.combat.full_defense_actor_ids)

    def test_continue_uses_player_full_defense(self):
        state = build_default_state()
        state.combat = CombatTracker(
            round_number=1,
            pass_number=1,
            action_index=0,
            entries=[
                initiative_entry("npc:Redline Lookout", "Redline Lookout", 12),
                initiative_entry("player", "Kestrel", 10),
            ],
            full_defense_actor_ids={"player"},
        )
        dm = build_dm("offline", "unused", "http://localhost:11434/v1")

        with tempfile.TemporaryDirectory() as tmp:
            response = handle_command(
                state,
                dm,
                "cont",
                Path(tmp) / "session.json",
            )

        self.assertIn("Kestrel uses full defense with 8 dice", response)

    def test_continue_requires_active_initiative_order(self):
        state = build_default_state()
        dm = build_dm("offline", "unused", "http://localhost:11434/v1")

        with tempfile.TemporaryDirectory() as tmp:
            response = handle_command(
                state,
                dm,
                "cont",
                Path(tmp) / "session.json",
            )

        self.assertIn("Use 'init'", response)

    def test_continue_waits_on_player_turn(self):
        state = build_default_state()
        state.combat = CombatTracker(
            round_number=1,
            pass_number=1,
            action_index=0,
            entries=[
                initiative_entry("player", "Kestrel", 12),
                initiative_entry("npc:Redline Lookout", "Redline Lookout", 10),
            ],
        )
        dm = build_dm("offline", "unused", "http://localhost:11434/v1")

        with tempfile.TemporaryDirectory() as tmp:
            response = handle_command(
                state,
                dm,
                "cont",
                Path(tmp) / "session.json",
            )

        self.assertIn("It's Kestrel's action", response)

    def test_combat_status_for_completed_turn(self):
        state = build_default_state()
        state.combat = CombatTracker(
            round_number=1,
            pass_number=2,
            action_index=0,
            entries=[
                initiative_entry("player", "Kestrel", 12),
                initiative_entry("npc:Redline Lookout", "Redline Lookout", 10),
            ],
        )

        response = combat_status_text(state)

        self.assertIn("Combat Turn 1 is complete", response)

    def test_status_aliases_show_wounds_outside_combat_without_saving(self):
        state = build_default_state()
        state.player.apply_damage(3, "physical")
        state.player.apply_damage(6, "stun")
        state.npcs[0].apply_damage(99, "physical")
        before = state.to_dict()
        dm = build_dm("offline", "unused", "http://localhost:11434/v1")

        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "session.json"
            for command in ("turn", "status", "st", "order", "who"):
                response = handle_command(state, dm, command, save_path)
                self.assertIn("No initiative order", response)
                self.assertIn("Kestrel: physical 3/", response)
                self.assertIn("stun 6/", response)
                self.assertIn("Wound modifier -3", response)
                self.assertIn("DOWN", response)
                self.assertIn("Buyer arrives:", response)
            self.assertFalse(save_path.exists())
        self.assertEqual(state.to_dict(), before)

    def test_status_skips_downed_actor_without_mutating_tracker(self):
        state = build_default_state()
        state.npcs[0].apply_damage(99, "physical")
        state.combat = CombatTracker(
            round_number=1,
            pass_number=1,
            action_index=0,
            entries=[
                initiative_entry("npc:Redline Lookout", "Redline Lookout", 12),
                initiative_entry("player", "Kestrel", 10),
            ],
            full_defense_actor_ids={"player"},
        )
        before = state.to_dict()

        response = combat_status_text(state)

        self.assertIn("Current action: Kestrel", response)
        self.assertIn("Pass order: Kestrel (10).", response)
        self.assertIn("Redline Lookout: physical", response)
        self.assertEqual(state.to_dict(), before)

    def test_continue_handles_no_living_npcs(self):
        state = build_default_state()
        state.npcs[0].apply_damage(99, "physical")
        dm = build_dm("offline", "unused", "http://localhost:11434/v1")

        with tempfile.TemporaryDirectory() as tmp:
            response = handle_command(
                state,
                dm,
                "cont",
                Path(tmp) / "session.json",
            )

        self.assertIn("No active opposition", response)


def initiative_entry(actor_id: str, name: str, score: int) -> InitiativeEntry:
    return InitiativeEntry(
        actor_id=actor_id,
        character_name=name,
        initiative_attribute=6,
        edge=1,
        reaction=3,
        wound_modifier=0,
        initiative_passes=1,
        rolls=(5, 4, 3, 2, 1, 1),
        hits=1,
        ones=2,
        glitch=False,
        critical_glitch=False,
        score=score,
    )


if __name__ == "__main__":
    unittest.main()
