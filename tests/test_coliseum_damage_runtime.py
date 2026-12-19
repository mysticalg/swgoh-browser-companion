"""Native damage modifiers execute with registration, expiry and rollback."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
import unittest

import journey_combat as combat
from journey_damage import f32
from journey_lifecycle import TurnMachine
import coliseum_battle_score as scores
import journey_resistance as resistance
from journey_rng import JavaRandom
from protocol import field
from test_journey_combat import unit, allow, hit


EPSILON = 1.401298464324817e-45
INCOMING = 'uniqueability_coliseumboss01_modifydamage_incoming_CE'
OUTGOING = 'uniqueability_coliseumboss01_modifydamage_outgoing_CE'
BASIC = 'basicability_zaalbar'
DAMAGE = 'basicability_zaalbar_damage_u06'


class DamageRuntime(unittest.TestCase):
    def fixture(self, *, configured=True, data=None):
        actor = unit('actor'); boss = unit('boss', 'opponent')
        allow(actor, BASIC, 5)
        boss.categories = {'coliseum_boss'}
        boss.squad_role = 2
        runtime = combat.CombatRuntime([actor, boss], data or combat.catalogue())
        if configured:
            runtime.configure_native_damage_modifiers(epsilon=EPSILON)
        return runtime

    def apply(self, runtime, identity, owner, scalar, decisions=()):
        combat.validate_effect(runtime.data['effect'], identity)
        context = [{owner: scalar}]
        runtime._effect(identity, owner, None, context, [], combat.DecisionTape(decisions))
        return context[-1]

    def attack(self, runtime, *, critical=False):
        decision = hit(DAMAGE, 'boss'); decision['critical'] = critical
        runtime.execute('actor', BASIC, 5, 'boss', [decision])
        return next(row['damage'] for row in reversed(runtime.trace) if row.get('action') == 'damage')

    def test_original_incoming_applies_to_damage_then_expires_at_received_damage(self):
        baseline = self.attack(self.fixture())
        runtime = self.fixture()
        self.assertEqual(self.apply(runtime, INCOMING, 'boss', .25), {'boss': 1})
        tracker = runtime.units['boss'].effects[0]
        self.assertEqual(tracker.numeric_amount, -.25)
        self.assertEqual((tracker.is_buff, tracker.is_debuff), (False, False))
        self.assertEqual(self.attack(runtime), f32(baseline * .75))
        self.assertFalse(runtime.units['boss'].effects)
        query = next(row for row in runtime.trace if row.get('action') == 'native damage modifiers queried')
        self.assertEqual((query['outgoing'], query['incoming']), (0, -.25))
        self.assertFalse(runtime.full_encounter_ready)

    def test_original_outgoing_applies_then_expires_at_damage_dealt_condition58(self):
        baseline = self.attack(self.fixture())
        runtime = self.fixture()
        self.apply(runtime, OUTGOING, 'actor', .5)
        self.assertEqual(self.attack(runtime), f32(baseline * 1.5))
        self.assertFalse(runtime.units['actor'].effects)

    def test_modifier_and_score_callbacks_share_the_same_actual_damage(self):
        runtime = self.fixture()
        runtime.configure_native_blackboards({'actor': {}, 'boss': {}}, epsilon=EPSILON)
        mission = dict(campaign='ERA', map='COLISEUM', node='DRYAX', difficulty=4, mission='DIFF01')
        entry = field(1, 10) + field(4, field(3, '1'))
        runtime.configure_native_squad_blackboards(epsilon=EPSILON,
            score=scores.ScoreAccumulator(mission, entry), encounter_id='1')
        runtime.turn_machine = TurnMachine(None); runtime.turn_machine.status = 1
        runtime.install_script(dict(effectRefs=['uniqueability_coliseumboss01_points_increase_handler']), 'boss')
        self.apply(runtime, INCOMING, 'boss', .25)
        self.attack(runtime)
        self.assertEqual(runtime.native_coliseum_score.points, 10000 - runtime.units['boss'].health)
        self.assertGreater(runtime.native_coliseum_score.points, 1)
        self.assertFalse(any(p.kind == 29 for p in runtime.units['boss'].effects))

    def test_zero_context_application_does_not_allocate_a_distinct_line(self):
        runtime = self.fixture()
        # CONEXTUAL_EXECUTE skips the original graph before concrete dispatch.
        self.assertEqual(self.apply(runtime, INCOMING, 'boss', 0), {})
        self.assertEqual(runtime._distinct_line, 0)
        self.assertFalse(runtime.units['boss'].effects)
        definition = deepcopy(runtime.data['effect'][INCOMING]); definition.update(id='zero-context', param=['INCOMING'])
        runtime.data = dict(runtime.data, effect=dict(runtime.data['effect'], **{'zero-context': definition}))
        self.assertEqual(self.apply(runtime, 'zero-context', 'boss', 0), {'boss': 0})
        self.assertEqual(runtime._distinct_line, 0)
        self.assertFalse(runtime.units['boss'].effects)

    def test_independent_distinct_trackers_retain_captured_amounts_and_expire(self):
        runtime = self.fixture()
        self.apply(runtime, INCOMING, 'boss', .25)
        self.apply(runtime, INCOMING, 'boss', .125)
        before = runtime.units['boss'].effects
        self.assertEqual([p.numeric_amount for p in before], [-.25, -.125])
        self.assertNotEqual(before[0].stacking_line, before[1].stacking_line)
        baseline = self.attack(self.fixture())
        self.assertEqual(self.attack(runtime), f32(baseline * .625))
        self.assertFalse(runtime.units['boss'].effects)

    def test_uninitialized_or_tampered_tracker_rolls_back_the_whole_attack(self):
        runtime = self.fixture()
        self.apply(runtime, INCOMING, 'boss', .25)
        runtime.units['boss'].effects[0].numeric_amount = -1
        before = deepcopy((runtime.units, runtime.trace, runtime._distinct_line))
        with self.assertRaises(combat.UnsupportedCombat):
            self.attack(runtime)
        self.assertEqual((runtime.units, runtime.trace, runtime._distinct_line), before)

    def test_application_requires_explicit_native_epsilon(self):
        runtime = self.fixture(configured=False)
        with self.assertRaises(combat.UnsupportedCombat):
            self.apply(runtime, INCOMING, 'boss', .25)
        self.assertFalse(runtime.units['boss'].effects)
        self.assertEqual(runtime._distinct_line, 0)
        for invalid in (None, 0, 1e-6):
            with self.subTest(epsilon=invalid), self.assertRaises(combat.UnsupportedCombat):
                runtime.configure_native_damage_modifiers(epsilon=invalid)
        self.assertIsNone(runtime.native_damage_modifier_epsilon)

    def test_damage_query_uses_other_unit_and_ignores_base_tags_as_active_effects(self):
        native = deepcopy(combat.catalogue()['effect']['uniqueability_tombguardian01_coliseum_damage_boost_CS'])
        native.update(id='filtered', param=['OUTGOING'], effectedTag=[dict(tag='marked', exclude=False)], expirationCondition=[])
        data = dict(combat.catalogue(), effect=dict(combat.catalogue()['effect'], filtered=native))
        runtime = self.fixture(data=data)
        self.apply(runtime, 'filtered', 'actor', 0)
        runtime.units['actor'].categories = {'marked'}
        runtime.units['boss'].base_tags.add('marked'); runtime.units['boss'].refresh_tags()
        baseline = self.attack(self.fixture())
        self.assertEqual(self.attack(runtime), baseline)
        runtime = self.fixture(data=data); runtime.units['boss'].categories = {'marked'}
        self.apply(runtime, 'filtered', 'actor', 0)
        self.assertEqual(self.attack(runtime), f32(baseline * 2))

    def test_actual_persistent_module_checkpoint_consumes_chance_draw_and_rolls_back_failure(self):
        identity = 'uniqueability_tombguardian01_coliseum_damage_boost_CS'
        runtime = self.fixture(); runtime.configure_native_random_state(123)
        expected = JavaRandom(0); expected.seed = 123; expected.next_int(100)
        self.assertEqual(runtime.replay_seeded_effect_checkpoint(identity, 'actor', qualified_targets=['actor']), [{'actor': 1}])
        self.assertEqual(runtime.native_rng.seed, expected.seed)
        self.assertEqual(runtime.units['actor'].effects[0].numeric_amount, 1)
        runtime = self.fixture(configured=False); runtime.configure_native_random_state(123)
        before = deepcopy((runtime.units, runtime.trace, runtime.native_rng.seed, runtime._distinct_line))
        with self.assertRaises(combat.UnsupportedCombat):
            runtime.replay_seeded_effect_checkpoint(identity, 'actor', qualified_targets=['actor'])
        self.assertEqual((runtime.units, runtime.trace, runtime.native_rng.seed, runtime._distinct_line), before)

    def test_positive_hostile_modifier_is_neither_buff_nor_resistance_bypass(self):
        native = deepcopy(combat.catalogue()['effect']['uniqueability_tombguardian01_coliseum_damage_boost_CS'])
        native.update(id='resistible', applyType=2, param=['OUTGOING'])
        native['target'][0].update(unitSelect=1, battleSide=3)
        runtime = self.fixture(data=dict(combat.catalogue(), effect=dict(combat.catalogue()['effect'], resistible=native)))
        runtime.units['boss'].stats['18'] = 10
        runtime.configure_native_resistance(resistance.BUILD_0411, allow_chance_mechanics=True,
                                            allies_by_unit={'actor': ['actor'], 'boss': ['boss']})
        self.apply(runtime, 'resistible', 'actor', 0,
                   [dict(effect='resistible', target='boss', resistanceRoll=99)])
        self.assertFalse(runtime.units['boss'].effects)
        roll = next(row for row in runtime.trace if row.get('action') == 'native resistance roll')
        self.assertTrue(roll['resisted'])
        self.assertEqual(runtime._distinct_line, 0)

    def test_critical_callback_can_install_modifier_before_damage_query(self):
        data = combat.catalogue(); effects = dict(data['effect'])
        modifier = deepcopy(effects[OUTGOING])
        modifier.update(id='crit-modifier', param=['OUTGOING'], contextMultiplierDecimal=0, additiveAmountDecimal='10000')
        handler = deepcopy(effects['uniqueability_coliseumboss01_points_increase_handler'])
        handler.update(id='crit-handler', triggerCondition=[dict(conditionType=8, conditionValue='', priority=0)],
                       effectReference=[dict(id='crit-modifier')])
        effects.update({'crit-modifier': modifier, 'crit-handler': handler})
        baseline = self.attack(self.fixture(), critical=True)
        runtime = self.fixture(data=dict(data, effect=effects))
        runtime.install_script(dict(effectRefs=['crit-handler']), 'actor')
        self.assertEqual(self.attack(runtime, critical=True), f32(baseline * 2))
        critical = next(i for i, row in enumerate(runtime.trace) if row.get('event') == 8)
        query = next(i for i, row in enumerate(runtime.trace) if row.get('action') == 'native damage modifiers queried')
        damage = next(i for i, row in enumerate(runtime.trace) if row.get('action') == 'damage')
        self.assertLess(critical, query); self.assertLess(query, damage)


if __name__ == '__main__':
    unittest.main()
