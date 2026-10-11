import unittest

from shadowrun_ai_dm.combat import (
    PLAYER_ACTOR_ID,
    advance_tracker,
    current_tracker_entry,
    final_damage_track,
    is_full_defense_active,
    modified_armor_rating,
    npc_actor_id,
    resolve_ranged_attack,
    roll_initiative,
    start_combat_tracker,
    start_combat_turn,
    set_full_defense,
    spend_action,
)
from shadowrun_ai_dm.data import build_default_state


class SequenceRng:
    def __init__(self, rolls):
        self.rolls = list(rolls)

    def randint(self, _a, _b):
        return self.rolls.pop(0)


class CombatTests(unittest.TestCase):
    def test_action_budget_resets_between_passes(self):
        state = build_default_state()
        state.npcs = []
        state.player.initiative_passes = 2
        state.combat = start_combat_tracker(state)
        spend_action(state, "free")
        spend_action(state, "simple")
        with self.assertRaises(ValueError):
            spend_action(state, "complex")
        self.assertEqual(state.combat.simple_actions_remaining, 1)
        spend_action(state, "simple")
        self.assertEqual(state.combat.pass_number, 2)
        self.assertEqual(state.combat.simple_actions_remaining, 2)
        self.assertEqual(state.combat.free_actions_remaining, 1)
        spend_action(state, "complex")
        self.assertIsNone(current_tracker_entry(state))
        with self.assertRaises(ValueError):
            spend_action(state, "simple")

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

    def test_full_defense_adds_dodge_to_ranged_defense(self):
        state = build_default_state()
        defender = state.npcs[0]
        rng = SequenceRng(
            [
                5, 2, 2, 1, 2, 3, 4, 2, 1,
                5, 2, 3, 4, 4, 4,
            ]
        )

        result = resolve_ranged_attack(
            state.player,
            defender,
            full_defense=True,
            rng=rng,
        )

        self.assertTrue(result.full_defense)
        self.assertEqual(result.defense_pool, 5)

    def test_full_defense_status_is_tracked(self):
        state = build_default_state()
        state.combat = start_combat_tracker(state)

        set_full_defense(state, PLAYER_ACTOR_ID)

        self.assertTrue(is_full_defense_active(state, PLAYER_ACTOR_ID))

    def test_tracked_combat_advances_current_actor(self):
        state = build_default_state()
        rng = SequenceRng(
            [
                5, 6, 2, 2, 3, 4, 1, 2, 3,
                5, 2, 2, 3, 4, 1,
            ]
        )
        state.combat = start_combat_tracker(state, rng)

        first = current_tracker_entry(state)
        second = advance_tracker(state)

        self.assertEqual(first.actor_id, PLAYER_ACTOR_ID)
        self.assertEqual(second.actor_id, npc_actor_id(state.npcs[0]))

    def test_tracked_combat_skips_down_combatants(self):
        state = build_default_state()
        rng = SequenceRng(
            [
                5, 6, 2, 2, 3, 4, 1, 2, 3,
                5, 2, 2, 3, 4, 1,
            ]
        )
        state.combat = start_combat_tracker(state, rng)
        state.npcs[0].apply_damage(99, "physical")

        advance_tracker(state)

        self.assertIsNone(current_tracker_entry(state))


if __name__ == "__main__":
    unittest.main()
