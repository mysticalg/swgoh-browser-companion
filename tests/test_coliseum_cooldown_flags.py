"""Terentatek's actual tagged cooldown leaves use no resistance draw."""
import unittest

from test_journey_combat import unit, allow
from test_seeded_thermal_ability import configure, raw_rng
import journey_combat as combat
import journey_turns as turns


SPECIAL = 'specialability_terentatek02_coliseum'
OTHER = 'specialability_terentatek01_coliseum'


class ColiseumCooldownFlags(unittest.TestCase):
    def runtime(self):
        result = configure(combat.CombatRuntime([unit('boss'), unit('enemy', 'opponent')]))
        result.units['boss'].categories.add('selftag_terentatek')
        for ability in (SPECIAL, OTHER):
            allow(result.units['boss'], ability, -1, 'special')
            maximum, _ = turns.cooldown_definition(result.data['ability'][ability], -1)
            result.units['boss'].cooldowns[ability] = maximum
        return result

    def test_real_leaves_change_only_tagged_special_and_preserve_rng_order(self):
        for effect, decrease in (('specialability_terentatek02_coliseum_reduce_cooldown_after_use', 4),
                                 ('recover_terentatek_special02_cooldown', 1)):
            with self.subTest(effect=effect):
                result = self.runtime()
                before = dict(result.units['boss'].cooldowns)
                reference = raw_rng(result.native_rng.seed)
                reference.next_int(100)
                owner = 'enemy' if effect == 'recover_terentatek_special02_cooldown' else 'boss'
                context = result.replay_seeded_effect_checkpoint(effect, owner, 'boss', qualified_targets=['boss'])
                actual = result.units['boss'].cooldowns
                self.assertEqual(actual[SPECIAL], max(0, before[SPECIAL] - decrease))
                self.assertEqual(actual[OTHER], before[OTHER])
                self.assertEqual(context[0]['boss'], actual[SPECIAL] - before[SPECIAL])
                self.assertEqual(result.native_rng.seed, reference.seed)
                self.assertFalse(any(row.get('kind') == 'resistanceRoll' for row in result.trace))


if __name__ == '__main__':
    unittest.main()
