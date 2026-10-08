import tempfile
import unittest
from pathlib import Path

from shadowrun_ai_dm.cli import build_dm, handle_command
from shadowrun_ai_dm.data import build_default_state
from shadowrun_ai_dm.ollama import OllamaDungeonMaster


class CliTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
