import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from shadowrun_ai_dm.creation import ATTRIBUTES, METATYPES, CreationDraft
from shadowrun_ai_dm.creation_cli import edit_draft, run_creator, save_draft, starter_build
from shadowrun_ai_dm.combat import armor_rating_for
from shadowrun_ai_dm.models import Character
from shadowrun_ai_dm.state import load_game


class FixedRng:
    def randint(self, _a, _b):
        return 3


class CreationTests(unittest.TestCase):
    def test_all_metatypes_have_valid_editable_starter_builds(self):
        for metatype, rule in METATYPES.items():
            draft = CreationDraft(name="Echo")
            draft.select_metatype(metatype)
            self.assertEqual(tuple(draft.attributes.values()), rule.minimums)
            draft = starter_build(draft)
            self.assertEqual(draft.errors(), [], metatype)
            character = draft.build_character(FixedRng())
            self.assertEqual(character.metatype, metatype)
            self.assertEqual(character.physical_track, 8 + (character.attribute("Body") + 1) // 2)
            self.assertEqual(character.stun_track, 8 + (character.attribute("Willpower") + 1) // 2)
            self.assertEqual(character.initiative_passes, 1)
            self.assertEqual(character.essence, 6)

    def test_attribute_cost_maximum_premium_and_limit(self):
        draft = CreationDraft()
        draft.attributes["Agility"] = 6
        self.assertEqual(draft.costs()["Attributes"], 65)
        draft.attributes["Body"] = 6
        self.assertTrue(any("Only one" in error for error in draft.errors()))
        draft.attributes = dict.fromkeys(ATTRIBUTES, 4)
        self.assertTrue(any("200 BP" in error for error in draft.errors()))
        draft.attributes["Body"] = 0
        self.assertTrue(any("Body must" in error for error in draft.errors()))

    def test_edge_is_separate_from_attribute_cap_and_has_maximum_premium(self):
        draft = CreationDraft()
        draft.edge = 7
        self.assertEqual(draft.costs()["Edge"], 65)
        self.assertEqual(draft.costs()["Attributes"], 0)
        draft.select_metatype("Elf")
        self.assertEqual(draft.edge, 1)
        draft.edge = 6
        self.assertEqual(draft.costs()["Edge"], 65)
        draft.edge = 7
        self.assertTrue(any("Edge must" in error for error in draft.errors()))

    def test_skill_caps_and_forbidden_magic_skill(self):
        draft = CreationDraft()
        for ratings, valid in (({"Pistols": 6, "Dodge": 4}, True), ({"Pistols": 5, "Dodge": 5}, True),
                               ({"Pistols": 6, "Dodge": 5}, False), ({"Pistols": 7}, False),
                               ({"Spellcasting": 4}, False)):
            draft.skills = ratings
            self.assertEqual(not draft.errors(), valid)

    def test_knowledge_free_points_extra_cost_and_cap(self):
        draft = CreationDraft()
        draft.knowledge = {"Local Gangs": 4}
        draft.knowledge_categories = {"Local Gangs": "Street"}
        draft.languages = {"Spanish": 4}
        self.assertEqual(draft.costs()["Extra knowledge/languages"], 4)
        self.assertEqual(draft.errors(), [])
        draft.languages.update({"Japanese": 4, "German": 4})
        self.assertTrue(any("twice the free" in error for error in draft.errors()))
        draft.languages = {"English": 2}
        self.assertTrue(any("native language is free" in error for error in draft.errors()))

    def test_knowledge_and_language_high_rating_caps_are_shared(self):
        draft = starter_build(CreationDraft())
        draft.knowledge = {"Biology": 6}
        draft.knowledge_categories = {"Biology": "Academic"}
        draft.languages = {"Spanish": 5}
        self.assertTrue(any("Knowledge/languages: choose" in error for error in draft.errors()))

    def test_resources_contacts_and_total_budget(self):
        draft = starter_build(CreationDraft())
        draft.resource_bp = 51
        self.assertTrue(any("0-50" in error for error in draft.errors()))
        draft.resource_bp = 0
        self.assertTrue(any("exceed the allocated" in error for error in draft.errors()))
        draft.contacts[0].loyalty = 7
        self.assertTrue(any("Connection/Loyalty" in error for error in draft.errors()))
        draft = starter_build(CreationDraft())
        draft.resource_bp = 50
        draft.skills.update({"Blades": 4, "Clubs": 4, "Automatics": 4, "Longarms": 4, "Armorer": 4})
        self.assertTrue(any("exceeds 400" in error for error in draft.errors()))

    def test_starting_cash_is_lifestyle_roll_not_leftover_resource_balance(self):
        draft = starter_build(CreationDraft())
        runner = draft.build_character(FixedRng())
        # Low lifestyle: 3d6, leftover bonus capped at 9, then x50.
        self.assertEqual(runner.nuyen, (9 + 9) * 50)
        self.assertNotEqual(runner.nuyen, draft.resource_bp * 5000 - draft.gear_cost())

    def test_gear_requires_payment_and_ammo_is_never_free(self):
        draft = CreationDraft(resource_bp=1, purchases={"ares-predator-iv": 1})
        runner = draft.build_character(FixedRng())
        self.assertEqual(runner.ammunition["ares-predator-iv"].loaded, 0)
        draft.purchases["predator-mag"] = 3
        runner = draft.build_character(FixedRng())
        self.assertEqual(runner.ammunition["ares-predator-iv"].loaded, 15)
        self.assertEqual(runner.ammunition["ares-predator-iv"].spare_magazines, [15, 15])
        draft.purchases.pop("ares-predator-iv")
        with self.assertRaisesRegex(ValueError, "before its magazines"):
            draft.build_character()

    def test_bad_purchases_and_unowned_equipment_cannot_finish(self):
        for purchases in ({"unknown": 1}, {"medkit-3": -2}, {"ares-predator-iv": 2}):
            with self.assertRaises(ValueError):
                CreationDraft(purchases=purchases).build_character()
        draft = CreationDraft(weapon_id="ares-predator-iv")
        self.assertTrue(any("Selected weapon" in error for error in draft.errors()))

    def test_troll_natural_armor_applies_without_and_with_worn_armor(self):
        draft = CreationDraft()
        draft.select_metatype("Troll")
        runner = draft.build_character(FixedRng())
        self.assertEqual(armor_rating_for(runner, "ballistic"), 1)
        runner = starter_build(draft).build_character(FixedRng())
        self.assertEqual(armor_rating_for(runner, "ballistic"), 9)
        self.assertEqual(armor_rating_for(runner, "impact"), 7)

    def test_draft_edits_do_not_mutate_original_and_zero_removes_skills(self):
        draft = CreationDraft()
        changed = edit_draft(draft, "skill First Aid 3")
        self.assertEqual(draft.skills, {})
        self.assertEqual(changed.skills, {"First Aid": 3})
        changed = edit_draft(changed, "skill First Aid 0")
        self.assertEqual(changed.skills, {})
        with self.assertRaises(ValueError):
            edit_draft(draft, "resources -10")

    def test_character_roundtrip_and_old_characters(self):
        runner = starter_build(CreationDraft(name="Echo")).build_character(FixedRng())
        self.assertEqual(Character.from_dict(runner.to_dict()).to_dict(), runner.to_dict())
        old = {"name": "Legacy", "role": "Runner", "attributes": {"Body": 3}, "skills": {}}
        loaded = Character.from_dict(old)
        self.assertEqual(loaded.metatype, "Human")
        self.assertEqual(loaded.contacts, [])

    def test_draft_resume_cancel_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "draft.json"
            commands = iter(["name Echo", "metatype Elf", "starter", "edge 9", "finish", "cancel"])
            messages = []
            self.assertIsNone(run_creator(path, read=lambda _: next(commands), write=messages.append))
            self.assertTrue(any("Cannot finish" in message for message in messages))
            commands = iter(["edge 3", "finish"])
            draft = run_creator(path, read=lambda _: next(commands), write=messages.append)
            self.assertEqual(draft.name, "Echo")
            self.assertEqual(draft.metatype, "Elf")
            self.assertEqual(draft.errors(), [])
            draft.finalized_session = "existing.json"
            save_draft(draft, path)
            with self.assertRaisesRegex(ValueError, "already created"):
                run_creator(path)

    def test_create_play_resume_and_existing_save_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "echo.json"
            env = {**os.environ, "PYTHONPATH": "src"}
            base = [sys.executable, "-m", "shadowrun_ai_dm", "--save", str(path)]
            result = subprocess.run(base + ["--create"], input="name Echo\nmetatype Elf\nstarter\nfinish\nsh\ninit\nfd\nq\n",
                                    capture_output=True, text=True, env=env)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertIn("Created Echo", result.stdout)
            self.assertIn("Echo, Elf", result.stdout)
            self.assertNotIn("Kestrel", result.stdout)
            state = load_game(path)
            self.assertEqual(state.player.name, "Echo")
            self.assertEqual(state.player.metatype, "Elf")
            before = path.read_bytes()
            blocked = subprocess.run(base + ["--create"], capture_output=True, text=True, env=env)
            self.assertNotEqual(blocked.returncode, 0)
            self.assertEqual(path.read_bytes(), before)
            resumed = subprocess.run(base, input="sh\nq\n", capture_output=True, text=True, env=env)
            self.assertEqual(resumed.returncode, 0)
            self.assertIn("Echo, Elf", resumed.stdout)
            finished = json.loads(path.with_suffix(".draft.json").read_text())
            self.assertEqual(finished["finalized_session"], str(path.resolve()))

    def test_malformed_draft_ratings_rejected(self):
        data = CreationDraft().to_dict()
        data["attributes"]["Body"] = True
        with self.assertRaises(ValueError):
            CreationDraft.from_dict(data)


if __name__ == "__main__":
    unittest.main()
