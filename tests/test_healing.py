import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shadowrun_ai_dm.cli import handle_command
from shadowrun_ai_dm.combat import start_combat_tracker
from shadowrun_ai_dm.data import build_default_state
from shadowrun_ai_dm.dm import OfflineDungeonMaster
from shadowrun_ai_dm.healing import first_aid, recover
from shadowrun_ai_dm.models import Character, GameState
from shadowrun_ai_dm.state import load_game, save_game


class FixedRng:
    def __init__(self, value):
        self.value = value

    def randint(self, _a, _b):
        return self.value


class SequenceRng:
    def __init__(self, rolls):
        self.rolls = iter(rolls)

    def randint(self, _a, _b):
        return next(self.rolls)


class HealingTests(unittest.TestCase):
    def setUp(self):
        self.state = build_default_state()
        self.state.npcs = []
        self.state.medical_conditions = "good"
        self.player = self.state.player
        self.kit = next(item for item in self.player.inventory if item.category == "medkit")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "session.json"

    def command(self, text):
        return handle_command(self.state, OfflineDungeonMaster(), text, self.path)

    def test_stun_recovery_uses_hour_and_ignores_wound_penalty(self):
        self.player.apply_damage(8, "stun")
        response = recover(self.state, 1, FixedRng(5))
        self.assertEqual(self.player.stun_damage, 1)
        self.assertEqual(self.state.elapsed_seconds, 3600)
        self.assertIn("7 dice", response)

    def test_unconscious_stun_can_recover_but_full_physical_needs_help(self):
        self.player.apply_damage(99, "stun")
        recover(self.state, 1, FixedRng(5))
        self.assertFalse(self.player.is_down)
        self.player.apply_damage(99, "physical")
        before = self.state.to_dict()
        with self.assertRaisesRegex(ValueError, "outside medical help"):
            recover(self.state, 8)
        self.assertEqual(self.state.to_dict(), before)

    def test_physical_requires_full_day_and_progress_survives_save(self):
        self.player.apply_damage(5, "physical")
        recover(self.state, 8, FixedRng(5))
        self.assertEqual(self.player.physical_damage, 5)
        save_game(self.state, self.path)
        self.state = load_game(self.path)
        recover(self.state, 16, FixedRng(5))
        self.assertEqual(self.state.player.physical_damage, 0)
        self.assertEqual(self.state.elapsed_seconds, 24 * 3600)

    def test_stun_must_clear_before_physical_recovery_begins(self):
        self.player.apply_damage(3, "physical")
        self.player.apply_damage(2, "stun")
        recover(self.state, 24, FixedRng(5))
        self.assertEqual(self.player.physical_damage, 3)
        self.assertEqual(self.player.recovery_hours, 23)
        recover(self.state, 1, FixedRng(5))
        self.assertEqual(self.player.physical_damage, 0)

    def test_ordinary_actions_interrupt_physical_rest_but_inspection_does_not(self):
        self.player.apply_damage(3, "physical")
        self.command("sleep")
        self.assertEqual(self.player.recovery_hours, 8)
        for command in ("st", "sh", "inv", "help", "save"):
            self.command(command)
            self.assertEqual(self.player.recovery_hours, 8)
        self.command("perc")
        self.assertEqual(self.player.recovery_hours, 0)

    def test_recovery_glitch_doubles_interval_before_healing(self):
        self.player.apply_damage(3, "stun")
        response = recover(self.state, 1, SequenceRng([1, 1, 1, 1, 5, 2, 2]))
        self.assertEqual(self.player.stun_damage, 2)
        self.assertEqual(self.state.elapsed_seconds, 7200)
        self.assertIn("Rested 2 hours", response)

    def test_recovery_critical_glitch_adds_damage(self):
        self.player.apply_damage(2, "stun")
        recover(self.state, 1, SequenceRng([1] * 7 + [6]))
        self.assertEqual(self.player.stun_damage, 5)
        self.assertEqual(self.state.elapsed_seconds, 7200)

    def test_successful_first_aid_caps_at_skill_consumes_supply_and_time(self):
        self.player.apply_damage(6, "physical")
        response = first_aid(self.state, self.player, "physical", FixedRng(5))
        self.assertEqual(self.player.physical_damage, 4)
        self.assertEqual(self.kit.supplies, 2)
        self.assertEqual(self.state.elapsed_seconds, 6)
        self.assertIn("6 dice", response)
        before = self.state.to_dict()
        with self.assertRaisesRegex(ValueError, "No eligible"):
            first_aid(self.state, self.player, "physical", FixedRng(5))
        self.assertEqual(self.state.to_dict(), before)

    def test_failed_first_aid_cannot_be_repeated_after_save(self):
        self.player.apply_damage(3, "physical")
        first_aid(self.state, self.player, "physical", FixedRng(2))
        save_game(self.state, self.path)
        loaded = load_game(self.path)
        with self.assertRaisesRegex(ValueError, "No eligible"):
            first_aid(loaded, loaded.player, "physical", FixedRng(5))
        self.assertEqual(loaded.player.physical_damage, 3)

    def test_new_wound_does_not_reopen_old_treated_wounds(self):
        self.player.apply_damage(5, "physical")
        first_aid(self.state, self.player, "physical", FixedRng(2))
        self.player.apply_damage(1, "physical")
        first_aid(self.state, self.player, "physical", FixedRng(5))
        self.assertEqual(self.player.physical_damage, 5)
        self.assertEqual(sum(wound.boxes for wound in self.player.wounds), 5)

    def test_first_aid_twelve_hour_window_and_unknown_legacy_age(self):
        self.player.apply_damage(4, "physical")
        self.state.advance_time(43201)
        with self.assertRaisesRegex(ValueError, "No eligible"):
            first_aid(self.state, self.player, "physical", FixedRng(5))
        data = self.player.to_dict()
        del data["wounds"]
        self.state.player = Character.from_dict(data)
        with self.assertRaisesRegex(ValueError, "No eligible"):
            first_aid(self.state, self.state.player, "physical", FixedRng(5))

    def test_exact_twelve_hour_boundary_is_eligible(self):
        self.player.apply_damage(2, "physical")
        self.state.advance_time(43200)
        first_aid(self.state, self.player, "physical", FixedRng(5))
        self.assertEqual(self.player.physical_damage, 0)

    def test_expired_wounds_not_healed_when_new_wound_is_treated(self):
        self.player.apply_damage(4, "physical")
        self.state.advance_time(43201)
        self.player.apply_damage(1, "physical")
        first_aid(self.state, self.player, "physical", FixedRng(5))
        self.assertEqual(self.player.physical_damage, 4)

    def test_untrained_operator_uses_medkit_rating_as_skill(self):
        self.player.skills.pop("First Aid")
        self.player.apply_damage(4, "stun")
        response = first_aid(self.state, self.player, "stun", FixedRng(5))
        self.assertIn("5 dice", response)
        self.assertEqual(self.player.stun_damage, 1)

    def test_no_training_and_no_supplies_reject_without_mutation(self):
        self.player.skills.pop("First Aid")
        self.kit.supplies = 0
        self.player.apply_damage(2, "physical")
        before = self.state.to_dict()
        with self.assertRaisesRegex(ValueError, "requires training"):
            first_aid(self.state, self.player, "physical")
        self.assertEqual(self.state.to_dict(), before)

    def test_first_aid_critical_glitch_cannot_create_repeatable_treatment(self):
        self.player.apply_damage(2, "physical")
        first_aid(self.state, self.player, "physical", FixedRng(1))
        self.assertEqual(self.player.physical_damage, 3)
        with self.assertRaisesRegex(ValueError, "No eligible"):
            first_aid(self.state, self.player, "physical")

    def test_magic_marker_blocks_first_aid_without_implementing_magic(self):
        self.player.apply_damage(3, "physical")
        self.player.wounds[0].magically_healed = True
        with self.assertRaisesRegex(ValueError, "No eligible"):
            first_aid(self.state, self.player, "physical")

    def test_rest_blocks_active_encounter_and_combat_without_mutation(self):
        self.state.npcs = build_default_state().npcs
        before = self.state.to_dict()
        self.assertIn("Active opposition", self.command("rest"))
        self.assertEqual(self.state.to_dict(), before)
        self.state.combat = start_combat_tracker(self.state)
        before = self.state.to_dict()
        self.assertIn("tracked combat", self.command("sleep"))
        self.assertIn("outside tracked combat", self.command("aid stun"))
        self.assertEqual(self.state.to_dict(), before)

    def test_cli_alias_defaults_validation_and_time_clocks(self):
        self.player.apply_damage(3, "stun")
        with patch("shadowrun_ai_dm.healing.Random", return_value=FixedRng(5)):
            self.assertIn("Rested 1 hour", self.command("r"))
        self.assertEqual(self.state.clocks["buyer_arrives"], 0)
        before = self.state.to_dict()
        for command in ("sleep zero", "rest 0", "rest 169", "sleep -1", "aid", "aid magic"):
            self.command(command)
            self.assertEqual(self.state.to_dict(), before)
        self.assertEqual(load_game(self.path).elapsed_seconds, 3600)

    def test_cli_first_aid_on_npc_and_inventory_supplies(self):
        npc = build_default_state().npcs[0]
        npc.apply_damage(3, "physical")
        self.state.npcs = [npc]
        with patch("shadowrun_ai_dm.healing.Random", return_value=FixedRng(5)):
            self.assertIn("First aid on Redline Lookout", self.command("fa physical lookout"))
        self.assertEqual(npc.physical_damage, 1)
        self.assertIn("2 treatments left", self.command("inv"))
        self.assertEqual(load_game(self.path).npcs[0].physical_damage, 1)

    def test_legacy_game_time_defaults_and_no_medkit_grant(self):
        data = self.state.to_dict()
        data.pop("elapsed_seconds")
        data.pop("medical_conditions")
        data["player"]["inventory"] = []
        loaded = GameState.from_dict(data)
        self.assertEqual(loaded.elapsed_seconds, 0)
        self.assertEqual(loaded.player.inventory, [])


if __name__ == "__main__":
    unittest.main()
