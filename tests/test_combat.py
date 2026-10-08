import unittest

from shadowrun_ai_dm.combat import (
    final_damage_track,
    modified_armor_rating,
    resolve_ranged_attack,
    roll_initiative,
    start_combat_turn,
)
from shadowrun_ai_dm.data import build_default_state


class SequenceRng:
    def __init__(self, rolls):
        self.rolls = list(rolls)

    def randint(self, _a, _b):
        return self.rolls.pop(0)


class CombatTests(unittest.TestCase):
    def test_initiative_score_adds_hits_to_attribute(self):
        state = build_default_state()
        rng = SequenceRng([5, 6, 2, 2, 3, 4, 1, 2, 3])

        initiative = roll_initiative(state.player, rng)

        self.assertEqual(initiative.initiative_attribute, 9)
        self.assertEqual(initiative.roll.hits, 2)
        self.assertEqual(initiative.score, 11)

    def test_combat_turn_orders_by_initiative_score(self):
        state = build_default_state()
        rng = SequenceRng(
            [
                5, 6, 2, 2, 3, 4, 1, 2, 3,
                5, 2, 2, 3, 4, 1,
            ]
        )

        turn = start_combat_turn([state.player, *state.npcs], rng)

        self.assertEqual(turn.passes[0].acting_character_names[0], "Kestrel")
        self.assertEqual(turn.passes[0].acting_character_names[1], "Redline Lookout")

    def test_armor_penetration_reduces_armor(self):
        self.assertEqual(modified_armor_rating(8, -1), 7)
        self.assertEqual(modified_armor_rating(0, 5), 0)
        self.assertEqual(modified_armor_rating(2, -5), 0)

    def test_physical_damage_converts_to_stun_when_armor_holds(self):
        self.assertEqual(final_damage_track("physical", 7, 7), "stun")
        self.assertEqual(final_damage_track("physical", 8, 7), "physical")
        self.assertEqual(final_damage_track("stun", 8, 7), "stun")

    def test_ranged_attack_applies_soaked_damage(self):
        state = build_default_state()
        defender = state.npcs[0]
        rng = SequenceRng(
            [
                5, 5, 5, 1, 2, 3, 4, 2, 1,
                5, 2, 3,
                5, 6, 2, 3, 4, 1,
            ]
        )

        result = resolve_ranged_attack(state.player, defender, rng=rng)

        self.assertTrue(result.hit)
        self.assertEqual(result.net_hits, 2)
        self.assertEqual(result.modified_damage_value, 7)
        self.assertEqual(result.modified_armor_rating, 3)
        self.assertEqual(result.final_damage_track, "physical")
        self.assertEqual(result.damage_boxes, 5)
        self.assertEqual(defender.physical_damage, 5)

    def test_tie_misses_and_deals_no_damage(self):
        state = build_default_state()
        defender = state.npcs[0]
        rng = SequenceRng(
            [
                5, 2, 2, 1, 2, 3, 4, 2, 1,
                5, 2, 3,
            ]
        )

        result = resolve_ranged_attack(state.player, defender, rng=rng)

        self.assertFalse(result.hit)
        self.assertEqual(result.damage_boxes, 0)
        self.assertEqual(defender.physical_damage, 0)
        self.assertEqual(defender.stun_damage, 0)


if __name__ == "__main__":
    unittest.main()
