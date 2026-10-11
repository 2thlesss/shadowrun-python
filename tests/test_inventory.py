import tempfile
import unittest
from pathlib import Path

from shadowrun_ai_dm.cli import handle_command
from shadowrun_ai_dm.combat import start_combat_tracker
from shadowrun_ai_dm.data import build_default_state
from shadowrun_ai_dm.dm import OfflineDungeonMaster
from shadowrun_ai_dm.inventory import equip_item, take_item
from shadowrun_ai_dm.models import Character, InventoryItem
from shadowrun_ai_dm.state import load_game


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.state = build_default_state()
        self.npc = self.state.npcs[0]
        self.npc.apply_damage(99, "stun")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "session.json"

    def command(self, text):
        return handle_command(self.state, OfflineDungeonMaster(), text, self.path)

    def test_loot_inspection_is_read_only_and_lists_real_items(self):
        before = self.state.to_dict()
        response = self.command("loot")
        self.assertIn("Clinic keycard", response)
        self.assertIn("11/11 loaded", response)
        self.assertNotIn("stolen commlink", response.lower())
        self.assertEqual(self.state.to_dict(), before)
        self.assertFalse(self.path.exists())

    def test_take_weapon_preserves_ammo_and_cannot_duplicate_it(self):
        weapon = self.npc.active_weapon()
        self.npc.ammunition[weapon.id].loaded = 0
        self.npc.ammunition[weapon.id].spare_magazines = [3]
        self.assertIn("Took Colt", self.command("take colt from lookout"))
        self.assertEqual(self.npc.weapons, [])
        self.assertNotIn(weapon.id, self.npc.ammunition)
        self.assertIsNone(self.npc.active_weapon())
        self.assertEqual(self.state.player.ammunition[weapon.id].loaded, 0)
        self.assertEqual(self.state.player.ammunition[weapon.id].spare_magazines, [3])
        before = self.state.to_dict()
        self.assertIn("No matching item", self.command("take colt"))
        self.assertEqual(self.state.to_dict(), before)
        self.assertIn("Equipped Colt", self.command("eq colt"))
        loaded = load_game(self.path)
        self.assertEqual(loaded.player.active_weapon().id, weapon.id)
        self.assertEqual(loaded.player.ammunition[weapon.id].loaded, 0)
        self.assertEqual(loaded.npcs[0].weapons, [])

    def test_money_transfer_is_once_only(self):
        self.assertIn("40 nuyen", self.command("take nuyen"))
        self.assertEqual(self.state.player.nuyen, 540)
        self.assertEqual(self.npc.nuyen, 0)
        self.assertIn("No nuyen", self.command("take money"))
        self.assertEqual(self.state.player.nuyen, 540)

    def test_armor_swap_retains_old_armor_and_changes_equipped_rating(self):
        jacket = self.state.player.armor
        self.command("take armor clothing")
        self.assertIsNone(self.npc.armor)
        self.assertEqual(self.state.player.armor, jacket)
        self.command("equip armor clothing")
        self.assertEqual(self.state.player.armor.ballistic, 4)
        self.assertIn(jacket, self.state.player.carried_armor)
        self.command("equip armor jacket")
        self.assertEqual(self.state.player.armor, jacket)
        loaded = load_game(self.path)
        self.assertEqual(len(loaded.player.carried_armor), 1)
        self.assertIsNone(loaded.npcs[0].armor)

    def test_clothing_is_separate_from_armor_and_replaces_same_slot(self):
        shirt = InventoryItem("spare-outfit", "Spare outfit", "clothing", "outfit")
        self.npc.inventory.append(shirt)
        self.npc.worn_item_ids.add(shirt.id)
        armor = self.state.player.armor
        self.command("take spare outfit")
        self.assertNotIn(shirt.id, self.npc.worn_item_ids)
        self.command("wear spare outfit")
        self.assertEqual(self.state.player.worn_item_ids, {shirt.id})
        self.assertEqual(self.state.player.armor, armor)
        self.assertIn("Runner clothes", self.command("inv"))
        self.assertIn("Clothing: Spare outfit", self.command("sh"))
        self.assertEqual(load_game(self.path).player.worn_item_ids, {shirt.id})

    def test_identical_weapon_models_remain_independent(self):
        source = build_default_state().player
        source.apply_damage(99, "stun")
        source.ammunition[source.active_weapon().id].loaded = 2
        recipient = self.state.player
        take_item(source, recipient, "ares")
        first, second = recipient.weapons
        self.assertNotEqual(first.id, second.id)
        self.assertEqual(recipient.ammunition[first.id].loaded, 15)
        self.assertEqual(recipient.ammunition[second.id].loaded, 2)
        with self.assertRaisesRegex(ValueError, "More than one"):
            equip_item(recipient, "Ares Predator IV")
        equip_item(recipient, second.id)
        self.assertEqual(recipient.active_weapon().id, second.id)

    def test_combat_and_downed_player_block_transfers_without_mutation(self):
        self.state.combat = start_combat_tracker(self.state)
        before = self.state.to_dict()
        for command in ("take colt", "eq armor jacket"):
            self.assertIn("after combat", self.command(command))
            self.assertEqual(self.state.to_dict(), before)
        self.state.combat = None
        self.state.player.apply_damage(99, "physical")
        before = self.state.to_dict()
        self.assertIn("is down", self.command("take nuyen"))
        self.assertEqual(self.state.to_dict(), before)

    def test_living_npc_and_ambiguous_source_are_rejected(self):
        self.npc.stun_damage = 0
        self.assertIn("No matching downed", self.command("loot"))
        self.assertIn("No matching downed", self.command("take colt"))
        self.npc.apply_damage(99, "stun")
        other = build_default_state().npcs[0]
        other.name = "Second lookout"
        other.apply_damage(99, "stun")
        self.state.npcs.append(other)
        self.assertIn("Choose a downed", self.command("loot"))
        self.assertIn("Took Clinic", self.command("take keycard from Redline Lookout"))
        self.assertTrue(other.inventory)

    def test_story_items_cannot_be_equipped_and_invalid_queries_do_not_save(self):
        self.command("take keycard")
        before = self.state.to_dict()
        self.assertIn("not equippable", self.command("eq keycard"))
        self.assertIn("No matching item", self.command("take nonexistent"))
        self.assertEqual(self.state.to_dict(), before)

    def test_legacy_character_does_not_gain_new_loot_or_money(self):
        data = self.state.player.to_dict()
        for key in ("inventory", "carried_armor", "worn_item_ids", "nuyen"):
            del data[key]
        character = Character.from_dict(data)
        self.assertEqual(character.inventory, [])
        self.assertEqual(character.nuyen, 0)
        self.assertEqual(character.armor.name, "Armor Jacket")
        self.assertEqual(character.active_weapon().name, "Ares Predator IV")


if __name__ == "__main__":
    unittest.main()
