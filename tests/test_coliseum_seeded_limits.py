"""Seeded limit leaves and native value-clamp semantics, never battle clears.

HealthLimit uses PersistentEffectModule13E2200; BlackboardLimit13D6280
uses the same base chance prepass. Blackboard SetLimit171E480 clamps only
when the current value is strictly outside its new aggregate bound.
"""
from copy import deepcopy
import unittest
from unittest.mock import patch

import journey_combat as combat
from journey_rng import JavaRandom
from test_journey_combat import unit


HEALTH = 'uniqueability_coliseumboss01_health_limit_CS'
BLACKBOARD = 'uniqueability_enfys_blackboard_limit'
NAME = 'profit_blackboard'


class SeededLimitLeaves(unittest.TestCase):
    def runtime(self, changes=None):
        original = combat.catalogue()
        data = dict(original, effect=dict(original['effect']))
        for identity, values in (changes or {}).items():
            data['effect'][identity] = dict(data['effect'][identity], **values)
        result = combat.CombatRuntime([unit('owner'), unit('other', 'opponent')], data)
        result.configure_native_random_state(12345678)
        result.configure_native_health_limit_epsilon(2 ** -149)
        result.configure_native_blackboards({identity: {} for identity in result.units}, epsilon=2 ** -149)
        return result

    def expected_chance(self, runtime, count=1):
        expected = JavaRandom(0)
        expected.seed = runtime.native_rng.seed
        for _ in range(count):
            expected.next_int(100)
        return expected.seed

    def test_actual_dryax_floor_leaf_consumes_only_the_base_chance_draw(self):
        runtime = self.runtime()
        before = runtime.units['owner'].health
        expected = self.expected_chance(runtime)
        result = runtime.replay_seeded_effect_checkpoint(HEALTH, 'owner', qualified_targets=['owner'])
        self.assertEqual(result, [{'owner': 1}])
        self.assertEqual(runtime.native_rng.seed, expected)
        tracker = runtime.units['owner'].effects[0]
        self.assertEqual((tracker.id, tracker.kind, tracker.numeric_amount), (HEALTH, 20, 1.0))
        self.assertEqual(runtime.units['owner'].health, before)
        # Native integer-only encoding uses the full maximum plus additive;
        # this existing query behavior is distinct from the captured Amount1.
        self.assertEqual(runtime._limits(runtime.units['owner'])[0], 10001)
        self.assertEqual([row['kind'] for row in runtime.trace if row.get('action') == 'native random draw'],
                         ['chanceRoll'])
        self.assertFalse(runtime.full_encounter_ready)

    def test_actual_dryax_contextual_skip_precedes_chance_and_application(self):
        runtime = self.runtime()
        before = runtime.native_rng.seed
        checkpoint = dict(effect=HEALTH, owner='owner', targets=['owner'])
        tape = combat.SeededDecisions(runtime.native_rng, runtime.trace, checkpoint)
        context = [{'owner': 1.0}]
        runtime._effect(HEALTH, 'owner', None, context, [], tape)
        self.assertEqual(context, [{'owner': 1.0}, {}])
        self.assertEqual(runtime.native_rng.seed, before)
        self.assertFalse(runtime.units['owner'].effects)

    def test_empty_and_failed_chance_limits_do_not_apply_or_add_draws(self):
        runtime = self.runtime()
        before = runtime.native_rng.seed
        self.assertEqual(runtime.replay_seeded_effect_checkpoint(HEALTH, 'owner', qualified_targets=[]), [{}])
        self.assertEqual(runtime.native_rng.seed, before)
        runtime = self.runtime({BLACKBOARD: dict(chance=0)})
        expected = self.expected_chance(runtime)
        self.assertEqual(runtime.replay_seeded_effect_checkpoint(BLACKBOARD, 'owner', qualified_targets=['owner']),
                         [{'owner': 0}])
        self.assertEqual(runtime.native_rng.seed, expected)
        self.assertFalse(runtime.units['owner'].effects)
        self.assertFalse(runtime.units['owner'].blackboard_limit_trackers)

    def test_actual_blackboard_limit_creates_zero_key_without_spurious_events(self):
        runtime = self.runtime()
        expected = self.expected_chance(runtime)
        self.assertEqual(runtime.replay_seeded_effect_checkpoint(BLACKBOARD, 'owner', qualified_targets=['owner']),
                         [{'owner': 1.0}])
        owner = runtime.units['owner']
        self.assertEqual(owner.blackboard[NAME], 0.0)
        self.assertEqual(owner.blackboard_sources[NAME], BLACKBOARD)
        self.assertEqual(runtime._native_blackboard_limits(owner, NAME), (None, 5.0))
        self.assertEqual([(row.id, row.kind) for row in owner.effects], [(BLACKBOARD, 42)])
        self.assertEqual(runtime.native_rng.seed, expected)
        self.assertFalse([row for row in runtime.trace if 'event' in row])

    def test_max_clamp_has_ordered_protocol_events_and_preserves_existing_source(self):
        runtime = self.runtime()
        runtime.units['owner'].blackboard[NAME] = 7.25
        runtime.units['owner'].blackboard_sources[NAME] = 'previous-modifier'
        runtime.replay_seeded_effect_checkpoint(BLACKBOARD, 'owner', qualified_targets=['owner'])
        self.assertEqual(runtime.units['owner'].blackboard[NAME], 5.0)
        self.assertEqual(runtime.units['owner'].blackboard_sources[NAME], 'previous-modifier')
        self.assertEqual([(row['event'], row['recipient'], row['value'])
                          for row in runtime.trace if 'event' in row],
                         [(101, 'owner', NAME), (99, 'owner', NAME)])
        runtime.trace.clear()
        runtime.replay_seeded_effect_checkpoint(BLACKBOARD, 'owner', qualified_targets=['owner'])
        self.assertFalse([row for row in runtime.trace if 'event' in row])

    def test_min_clamp_uses_exact_comparison_and_directed_applying_owner(self):
        runtime = self.runtime({BLACKBOARD: dict(param=['MIN_STAT_LIMIT'], additiveAmountDecimal='30000')})
        with patch.object(runtime, '_emit', wraps=runtime._emit) as emitted:
            self.assertEqual(runtime._set_native_blackboard_limit(runtime.data['effect'][BLACKBOARD],
                                                                  'other', runtime.units['owner']), 1.0)
        self.assertEqual(runtime.units['owner'].blackboard[NAME], 3.0)
        self.assertEqual([call.args[0] for call in emitted.call_args_list], [100, 98])
        self.assertTrue(all(call.kwargs['associated'] == 'other' for call in emitted.call_args_list))
        # A strict one-float-step clamp is not suppressed by Approximately.
        runtime.units['owner'].blackboard[NAME] = combat.f32(3.0 - 2 ** -22)
        runtime.trace.clear()
        runtime._set_native_blackboard_limit(runtime.data['effect'][BLACKBOARD], 'other', runtime.units['owner'])
        self.assertEqual([row['event'] for row in runtime.trace if 'event' in row], [100, 98])

    def test_same_effect_id_from_another_owner_replaces_one_native_limit_key(self):
        runtime = self.runtime()
        effect = runtime.data['effect'][BLACKBOARD]
        runtime._set_native_blackboard_limit(effect, 'owner', runtime.units['owner'])
        runtime._set_native_blackboard_limit(effect, 'other', runtime.units['owner'])
        self.assertEqual(len(runtime.units['owner'].blackboard_limit_trackers[NAME]), 1)

    def test_blackboard_limit_expiry_removes_only_its_bound_without_reversing_clamp(self):
        expiry = [dict(conditionType=24, conditionValue='', priority=0)]
        runtime = self.runtime({BLACKBOARD: dict(expirationCondition=expiry)})
        runtime.units['owner'].blackboard[NAME] = 7.0
        runtime.replay_seeded_effect_checkpoint(BLACKBOARD, 'owner', qualified_targets=['owner'])
        owner = runtime.units['owner']
        tracker = owner.effects[0]
        self.assertEqual(tracker.expiry, expiry)
        self.assertIsNot(tracker.expiry, runtime.data['effect'][BLACKBOARD]['expirationCondition'])
        owner.blackboard_limit_trackers[NAME][('min', 'another-limit')] = dict(kind='min', value=2.0)
        runtime.trace.clear()
        runtime._emit(24, 'owner')
        self.assertFalse(owner.effects)
        self.assertEqual(runtime._native_blackboard_limits(owner, NAME), (2.0, None))
        self.assertEqual(owner.blackboard[NAME], 5.0)
        self.assertFalse([row for row in runtime.trace if row.get('event') in (98, 99, 100, 101)])

    def test_blackboard_limit_dispel_clears_bound_before_removed_tag_callbacks(self):
        runtime = self.runtime()
        runtime.replay_seeded_effect_checkpoint(BLACKBOARD, 'owner', qualified_targets=['owner'])
        owner = runtime.units['owner']
        with patch.object(runtime, '_emit', wraps=runtime._emit) as emitted:
            runtime._remove_persistent(owner, owner.effects[0], 'other')
        self.assertEqual(runtime._native_blackboard_limits(owner, NAME), (None, None))
        self.assertEqual(owner.blackboard[NAME], 0.0)
        self.assertFalse([call for call in emitted.call_args_list if call.args[0] in (98, 99, 100, 101)])

    def test_missing_health_profile_and_blackboard_bounds_fail_transactionally(self):
        for identity in (HEALTH, BLACKBOARD):
            runtime = self.runtime()
            if identity == HEALTH:
                runtime.native_health_limit_epsilon = None
                runtime.native_death_mode = object()
            else:
                runtime.native_blackboard_bounds = None
            before = deepcopy(runtime.units), runtime.native_rng.seed
            with self.assertRaises(combat.UnsupportedCombat):
                runtime.replay_seeded_effect_checkpoint(identity, 'owner', qualified_targets=['owner'])
            self.assertEqual(runtime.units, before[0])
            self.assertEqual(runtime.native_rng.seed, before[1])
            self.assertFalse(runtime.trace)

    def test_unimplemented_limit_context_resistance_and_flags_remain_guarded(self):
        for values in (dict(contextMultiplierDecimal=10000), dict(multiplierAmountDecimal=10000),
                       dict(contextIndex=[0]), dict(applyType=2), dict(param=['MAX_STAT_LIMIT', 'UNKNOWN'])):
            runtime = self.runtime({BLACKBOARD: values})
            before = runtime.native_rng.seed
            with self.subTest(values=values), self.assertRaises(combat.UnsupportedCombat):
                runtime.replay_seeded_effect_checkpoint(BLACKBOARD, 'owner', qualified_targets=['owner'])
            self.assertEqual(runtime.native_rng.seed, before)


if __name__ == '__main__':
    unittest.main()
