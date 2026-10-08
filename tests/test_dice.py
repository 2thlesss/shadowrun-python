import unittest

from shadowrun_ai_dm.dice import roll_d6_pool, roll_opposed


class SequenceRng:
    def __init__(self, rolls):
        self.rolls = list(rolls)

    def randint(self, _a, _b):
        return self.rolls.pop(0)


class DiceTests(unittest.TestCase):
    def test_hits_and_glitch(self):
        result = roll_d6_pool(4, SequenceRng([1, 5, 6, 1]))

        self.assertEqual(result.hits, 2)
        self.assertEqual(result.ones, 2)
        self.assertTrue(result.glitch)
        self.assertFalse(result.critical_glitch)

    def test_critical_glitch(self):
        result = roll_d6_pool(4, SequenceRng([1, 1, 2, 3]))

        self.assertEqual(result.hits, 0)
        self.assertTrue(result.critical_glitch)

    def test_opposed_result(self):
        result = roll_opposed(3, 3, SequenceRng([5, 6, 2, 5, 4, 4]))

        self.assertEqual(result.actor.hits, 2)
        self.assertEqual(result.defender.hits, 1)
        self.assertEqual(result.net_hits, 1)
        self.assertTrue(result.actor_wins)


if __name__ == "__main__":
    unittest.main()
