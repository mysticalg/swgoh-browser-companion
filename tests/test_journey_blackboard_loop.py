"""Source-derived loop bounds, context lifetime and real Pirate DOT reapply."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from copy import deepcopy
import unittest

import journey_blackboard_loop as loop
import journey_combat as j
from test_journey_combat import unit, allow
from test_seeded_thermal_ability import configure

EFFECT = 'uniqueability_pirateatst01_coliseum_dot_reapply_loop'
BOARD = 'uniqueability_pirateatst01_coliseum_dot_tracker'
CHILD = 'uniqueability_pirateatst01_coliseum_dot_self'


class BlackboardLoopTests(unittest.TestCase):
    def test_native_floor_cap_zero_and_negative_result(self):
        for value, step, expected in ((3.9, 1, 3), (2, .75, 2), (1001, 1, 100),
                                      (-1.1, 1, -2), (7, 0, 0)):
            self.assertEqual(loop.count(value, step, 0, 0, epsilon=2**-149), expected)
        self.assertEqual(loop.count(5, 1, .5, 2, epsilon=2**-149), 2)

    def runtime(self, count):
        r = configure(j.CombatRuntime([unit('boss'), unit('enemy', 'opponent')]))
        r.configure_native_blackboards({name: {} for name in r.units}, epsilon=2**-149)
        r.units['boss'].blackboard[BOARD] = count
        # This test executes application only, not the deferred DOT tick.
        r.defer_triggered_effects = True
        data = dict(r.data, ability=dict(r.data['ability']))
        data['ability']['loop-fixture'] = dict(abilityType=7, effectReference=[dict(id=EFFECT)])
        r.data = data
        allow(r.units['boss'], 'loop-fixture')
        return r

    def test_actual_pirate_definition_reapplies_exact_stack_count_with_seeded_children(self):
        r = self.runtime(3)
        j.validate_effect(r.data['effect'], EFFECT, defer_triggered_effects=True)
        r.execute_seeded_character_ability('boss', 'loop-fixture')
        self.assertEqual(sum(p.id == CHILD for p in r.units['boss'].effects), 3)
        self.assertEqual(r.units['enemy'].effects, [])
        row = next(row for row in r.trace if row.get('action') == 'native blackboard loop executed')
        self.assertEqual(row['result'], {'boss': 3.0})
        children = [row for row in r.trace if row.get('action') == 'native triggered module initialized']
        self.assertEqual([row['effect'] for row in children], [CHILD] * 3)
        self.assertEqual([row['creator'] for row in children], ['boss'] * 3)
        self.assertEqual(r.units['boss'].blackboard[BOARD], 3)

    def test_loop_concrete_module_ignores_chance_failure_after_consuming_base_draw(self):
        r = self.runtime(2)
        r.data = dict(r.data, effect=dict(r.data['effect']))
        definition = deepcopy(r.data['effect'][EFFECT])
        definition['chance'] = 0
        r.data['effect'][EFFECT] = definition
        r.execute_seeded_character_ability('boss', 'loop-fixture')
        self.assertEqual(sum(p.id == CHILD for p in r.units['boss'].effects), 2)
        draws = [row for row in r.trace if row.get('action') == 'native random draw' and row.get('effect') == EFFECT]
        self.assertTrue(any(row['kind'] == 'chanceRoll' for row in draws))

    def test_later_unknown_child_rolls_back_prior_iterations_and_rng(self):
        r = self.runtime(3)
        r.data = dict(r.data, effect=dict(r.data['effect']))
        definition = deepcopy(r.data['effect'][EFFECT])
        definition['effectReference'].append(dict(id='not-a-real-native-effect'))
        r.data['effect'][EFFECT] = definition
        before = deepcopy((r.units, r.trace, r.native_rng.seed, r.native_rng.calls))
        with self.assertRaises(j.UnsupportedCombat):
            r.execute_seeded_character_ability('boss', 'loop-fixture')
        self.assertEqual((r.units, r.trace, r.native_rng.seed, r.native_rng.calls), before)


if __name__ == '__main__':
    unittest.main()
