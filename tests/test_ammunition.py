import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shadowrun_ai_dm.ammunition import ammunition_text, reload_weapon
from shadowrun_ai_dm.cli import handle_command
from shadowrun_ai_dm.combat import resolve_ranged_attack, start_combat_tracker
from shadowrun_ai_dm.data import build_default_state
from shadowrun_ai_dm.dm import OfflineDungeonMaster
from shadowrun_ai_dm.models import Character
from shadowrun_ai_dm.ollama import character_summary
from shadowrun_ai_dm.state import load_game, save_game


class AlwaysTwo:
    def randint(self, _a, _b):
        return 2


class AmmunitionTests(unittest.TestCase):
    def setUp(self):
        self.state = build_default_state()
        self.player = self.state.player
        self.weapon = self.player.active_weapon()
        self.ammo = self.player.ammunition[self.weapon.id]
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "session.json"
        self.dm = OfflineDungeonMaster()

    def command(self, command):
        return handle_command(self.state, self.dm, command, self.path)

    def start_combat(self, npc_first=False):
        self.state.combat = start_combat_tracker(self.state, rng=AlwaysTwo())
        if npc_first:
            self.state.combat.entries.reverse()

    def test_misses_consume_exactly_one_round_and_empty_attack_is_rejected(self):
        self.ammo.loaded = 1
        outcome = resolve_ranged_attack(self.player, self.state.npcs[0], rng=AlwaysTwo())
        self.assertFalse(outcome.hit)
        self.assertEqual(self.ammo.loaded, 0)
        before = self.state.to_dict()
        with self.assertRaisesRegex(ValueError, "empty"):
            resolve_ranged_attack(self.player, self.state.npcs[0], rng=AlwaysTwo())
        self.assertEqual(self.state.to_dict(), before)

    def test_partial_reload_conserves_ammunition_and_selects_fullest_magazine(self):
        self.ammo.loaded = 3
        self.ammo.spare_magazines = [7, 12]
        before = self.ammo.loaded + self.ammo.reserve
        reload_weapon(self.player)
        self.assertEqual(self.ammo.loaded, 12)
        self.assertEqual(self.ammo.spare_magazines, [7, 3])
        self.assertEqual(self.ammo.loaded + self.ammo.reserve, before)

    def test_empty_reload_uses_partial_spare(self):
        self.ammo.loaded = 0
        self.ammo.spare_magazines = [4]
        reload_weapon(self.player)
        self.assertEqual(self.ammo.loaded, 4)
        self.assertEqual(self.ammo.spare_magazines, [])

    def test_empty_shot_does_not_cost_action_or_save(self):
        self.start_combat()
        self.ammo.loaded = 0
        before = self.state.to_dict()
        self.assertIn("empty", self.command("shoot"))
        self.assertEqual(self.state.to_dict(), before)
        self.assertFalse(self.path.exists())

    def test_reload_spends_phase_and_persists_counts(self):
        self.start_combat()
        self.ammo.loaded = 2
        response = self.command("rl")
        self.assertIn("15/15 loaded", response)
        self.assertEqual(self.state.combat.action_index, 1)
        loaded = load_game(self.path)
        self.assertEqual(loaded.player.ammunition[self.weapon.id].spare_magazines, [15, 2])
        self.assertEqual(loaded.combat.action_index, 1)

    def test_reload_rejected_after_simple_action_and_on_wrong_turn(self):
        self.start_combat()
        self.ammo.loaded = 2
        self.command("perc")
        before = self.state.to_dict()
        self.assertIn("Not enough actions", self.command("rl"))
        self.assertEqual(self.state.to_dict(), before)
        self.command("end")
        before = self.state.to_dict()
        self.assertIn("Redline Lookout's action", self.command("rl"))
        self.assertEqual(self.state.to_dict(), before)

    def test_full_and_no_spare_reload_do_not_mutate_state(self):
        self.start_combat()
        for loaded, spares in ((15, [15]), (0, []), (5, [3, 5])):
            self.ammo.loaded = loaded
            self.ammo.spare_magazines = spares
            before = self.state.to_dict()
            self.command("rl")
            self.assertEqual(self.state.to_dict(), before)

    def test_npc_reloads_empty_weapon_instead_of_attacking(self):
        self.start_combat(npc_first=True)
        npc = self.state.npcs[0]
        ammo = npc.ammunition[npc.active_weapon().id]
        ammo.loaded = 0
        response = self.command("cont")
        self.assertIn("Redline Lookout reloads", response)
        self.assertEqual(ammo.loaded, 11)
        self.assertEqual(ammo.reserve, 0)
        self.assertEqual(self.state.combat.action_index, 1)
        self.assertEqual(self.player.physical_damage + self.player.stun_damage, 0)

    def test_npc_without_reserves_ends_phase_without_creating_ammo(self):
        self.start_combat(npc_first=True)
        npc = self.state.npcs[0]
        ammo = npc.ammunition[npc.active_weapon().id]
        ammo.loaded = 0
        ammo.spare_magazines = []
        self.assertIn("cannot reload", self.command("cont"))
        self.assertEqual(ammo.loaded, 0)
        self.assertEqual(self.state.combat.action_index, 1)

    def test_npc_cannot_reload_with_one_simple_action(self):
        self.start_combat(npc_first=True)
        self.state.combat.simple_actions_remaining = 1
        npc = self.state.npcs[0]
        ammo = npc.ammunition[npc.active_weapon().id]
        ammo.loaded = 0
        self.assertIn("not enough time", self.command("cont"))
        self.assertEqual(ammo.loaded, 0)
        self.assertEqual(ammo.reserve, 11)
        self.assertEqual(self.state.combat.action_index, 1)

    def test_empty_save_stays_empty_and_legacy_save_migrates_once(self):
        self.ammo.loaded = 0
        self.ammo.spare_magazines = []
        save_game(self.state, self.path)
        loaded = load_game(self.path)
        self.assertEqual(loaded.player.ammunition[self.weapon.id].loaded, 0)
        data = self.player.to_dict()
        del data["ammunition"]
        migrated = Character.from_dict(data)
        self.assertEqual(migrated.ammunition[self.weapon.id].loaded, 15)
        self.assertEqual(migrated.ammunition[self.weapon.id].reserve, 0)
        migrated.ammunition[self.weapon.id].loaded = 0
        self.assertEqual(Character.from_dict(migrated.to_dict()).ammunition[self.weapon.id].loaded, 0)

    def test_displays_and_narrator_context_show_ammo_without_mutation(self):
        self.ammo.loaded = 4
        before = self.state.to_dict()
        for text in (self.command("st"), self.command("sh"), character_summary(self.player)):
            self.assertIn("4/15 loaded", text)
            self.assertIn("30 reserve rounds", text)
        self.assertEqual(self.state.to_dict(), before)
        self.ammo.loaded = 0
        self.assertIn("EMPTY", ammunition_text(self.player))

    def test_characters_do_not_share_ammo_for_same_weapon(self):
        other = build_default_state().player
        self.ammo.loaded -= 1
        self.ammo.spare_magazines.pop()
        self.assertEqual(other.ammunition[self.weapon.id].loaded, 15)
        self.assertEqual(other.ammunition[self.weapon.id].reserve, 30)

    def test_cli_shots_update_ammo_and_actions_for_both_sides(self):
        self.start_combat()
        with patch("shadowrun_ai_dm.combat.Random", return_value=AlwaysTwo()):
            self.assertIn("14/15 loaded", self.command("shoot"))
            self.assertEqual(self.state.combat.simple_actions_remaining, 1)
            self.assertIn("13/15 loaded", self.command("shoot"))
            self.assertEqual(self.state.combat.action_index, 1)
            self.assertIn("10/11 loaded", self.command("cont"))
        loaded = load_game(self.path)
        self.assertEqual(loaded.player.ammunition[self.weapon.id].loaded, 13)

    def test_reload_outside_combat_and_unarmed_rejection(self):
        self.ammo.loaded = 0
        self.assertIn("15/15 loaded", self.command("rl"))
        self.assertIsNone(self.state.combat)
        self.player.weapons = []
        before = self.state.to_dict()
        self.assertIn("No weapon", self.command("rl"))
        self.assertEqual(self.state.to_dict(), before)


if __name__ == "__main__":
    unittest.main()
