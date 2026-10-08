import tempfile
import unittest
from pathlib import Path

from shadowrun_ai_dm.cli import build_dm, handle_command, normalize_command
from shadowrun_ai_dm.data import build_default_state
from shadowrun_ai_dm.ollama import OllamaDungeonMaster


class CliTests(unittest.TestCase):
    def test_normalizes_command_aliases(self):
        self.assertEqual(normalize_command("init"), "initiative")
        self.assertEqual(normalize_command("cont"), "continue")
        self.assertEqual(normalize_command("c"), "continue")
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


if __name__ == "__main__":
    unittest.main()
