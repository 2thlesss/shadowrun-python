import tempfile
import unittest
from pathlib import Path

from shadowrun_ai_dm.data import build_default_state
from shadowrun_ai_dm.combat import start_combat_tracker
from shadowrun_ai_dm.state import load_game, save_game
from shadowrun_ai_dm.models import GameState


class StateTests(unittest.TestCase):
    def test_legacy_save_defaults_to_fresh_action_budget(self):
        state = build_default_state()
        state.combat = start_combat_tracker(state)
        data = state.to_dict()
        for key in ("simple_actions_remaining", "free_actions_remaining", "shots_fired"):
            del data["combat"][key]
        loaded = GameState.from_dict(data)
        self.assertEqual(loaded.combat.simple_actions_remaining, 2)
        self.assertEqual(loaded.combat.free_actions_remaining, 1)
        self.assertEqual(loaded.combat.shots_fired, 0)

    def test_save_and_load_round_trip(self):
        state = build_default_state()
        state.player.apply_damage(2, "stun")
        state.combat = start_combat_tracker(state)
        state.add_log("test", "round trip")

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "session.json"
            save_game(state, path)
            loaded = load_game(path)

        self.assertEqual(loaded.session_id, state.session_id)
        self.assertEqual(loaded.player.name, "Kestrel")
        self.assertEqual(loaded.player.stun_damage, 2)
        self.assertEqual(loaded.player.armor.name, "Armor Jacket")
        self.assertEqual(loaded.player.active_weapon().name, "Ares Predator IV")
        self.assertIsNotNone(loaded.combat)
        self.assertGreater(len(loaded.combat.entries), 0)
        self.assertEqual(loaded.log[0].text, "round trip")


if __name__ == "__main__":
    unittest.main()
