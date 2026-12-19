"""Executed type33 registration, recovery callbacks, expiry and rollback."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
from dataclasses import replace
import unittest

import journey_combat as combat
import journey_record_translation as translation
import journey_resistance as resistance
from journey_rng import JavaRandom
import test_native_healing_runtime as healing_fixture
import test_coliseum_record_runtime as record_fixture
from test_journey_combat import allow
from test_native_recovery_modifiers import effect, EPSILON


class RecoveryModifierRuntime(unittest.TestCase):
    def runtime(self):
        runtime=healing_fixture.NativeHealingRuntimeTests().runtime()
        runtime.configure_native_recovery_modifiers(epsilon=EPSILON)
        return record_fixture.RecordRuntime().attach(runtime)

    def install(self,runtime,*,pool='HEALTH',direction='INCOMING',amount=-5000,owner='a',name='modifier'):
        definition=effect(pool=pool,direction=direction,amount=amount)
        definition.update(id=name,target=[dict(unitSelect=4,battleSide=2,healthState=2,battleDeploymentState=2)],
            descriptiveTag=[dict(tag=name)])
        runtime.data=dict(runtime.data,effect=dict(runtime.data['effect'],**{name:definition}),
            ability=dict(runtime.data['ability'],**{name:dict(abilityType=7,effectReference=[dict(id=name)])}))
        runtime.scripts.effects=runtime.data['effect'];allow(runtime.units[owner],name)
        runtime.execute(owner,name)

    def heal(self,runtime,*,shield=False,enemy=False):
        helper=healing_fixture.NativeHealingRuntimeTests();helper.fixture(runtime,shield=shield)
        if enemy:
            runtime.data['effect']['native-shape-recovery']['target']=[dict(unitSelect=2,battleSide=3,
                healthState=2,battleDeploymentState=2)]
        runtime.execute('a','recovery-fixture',selected='b' if enemy else None)

    def test_real_incoming_health_reduces_recovery_amount_and_native_record(self):
        runtime=self.runtime();self.install(runtime)
        tracker=runtime.units['a'].effects[0]
        self.assertEqual((tracker.numeric_amount,tracker.is_buff,tracker.is_debuff),(-.5,False,False))
        self.heal(runtime)
        self.assertEqual(runtime.units['a'].health,3500)
        record=next(row for row in runtime.native_recording.records if isinstance(row,translation.RecoveryRecord))
        self.assertEqual((record.amount,record.excess_amount),(2500,0))

    def test_health_and_shield_discriminators_never_modify_the_other_pool(self):
        runtime=self.runtime();self.install(runtime,pool='SHIELD')
        self.heal(runtime)
        self.assertEqual(runtime.units['a'].health,6000)
        self.heal(runtime,shield=True)
        self.assertEqual(runtime.units['a'].protection,300)

    def test_outgoing_and_incoming_belong_to_the_actual_different_source_and_target(self):
        runtime=self.runtime();runtime.units['b'].health=1000
        self.install(runtime,direction='OUTGOING',amount=5000,name='source-modifier')
        self.install(runtime,owner='b',name='target-modifier')
        self.heal(runtime,enemy=True)
        self.assertEqual(runtime.units['b'].health,4750)
        query=next(row for row in reversed(runtime.trace) if row.get('action')=='native recovery modifiers queried')
        self.assertEqual((query['source'],query['target'],query['outgoing'],query['incoming'],query['multiplier']),
                         ('a','b',.5,-.5,.75))

    def test_native_expiry_removes_modifier_before_later_recovery(self):
        runtime=self.runtime();self.install(runtime)
        runtime._emit(29,'a','generic_poisoned_part1')
        self.assertFalse(runtime.units['a'].effects)
        self.heal(runtime)
        self.assertEqual(runtime.units['a'].health,6000)

    def test_unrelated_units_do_not_enter_the_actual_source_target_modifier_query(self):
        runtime=self.runtime()
        runtime.units['b'].effects.append(combat.Persistent('unrelated-unmodeled-modifier',set(),kind=33))
        self.heal(runtime)
        self.assertEqual(runtime.units['a'].health,6000)

    def test_speed_fill_modifier_uses_its_own_pool_and_native_actual_delta(self):
        runtime=self.runtime();runtime.units['a'].speed_fill=100
        runtime.configure_native_blackboards({'a':{},'b':{}},epsilon=EPSILON)
        self.install(runtime,pool='SPEED_FILL')
        healing_fixture.NativeHealingRuntimeTests().fixture(runtime)
        runtime.data['effect']['native-shape-recovery']['param']=['SPEED_FILL']
        runtime.execute('a','recovery-fixture')
        self.assertEqual(runtime.units['a'].speed_fill,350)
        record=next(row for row in runtime.native_recording.records if isinstance(row,translation.RecoveryRecord))
        self.assertEqual((record.recovery_type,record.amount),(1,250))

    def test_cooldown_modifier_scales_the_actual_tagged_terentatek_leaf(self):
        runtime=self.runtime();self.install(runtime,pool='ABILITY_COOLDOWN')
        special='specialability_terentatek02_coliseum'
        leaf='specialability_terentatek02_coliseum_reduce_cooldown_after_use'
        allow(runtime.units['a'],special,-1,'special')
        runtime.units['a'].cooldowns[special]=8
        runtime.data=dict(runtime.data,ability=dict(runtime.data['ability'],**{
            'modified-cooldown':dict(abilityType=7,effectReference=[dict(id=leaf)])}))
        allow(runtime.units['a'],'modified-cooldown')
        runtime.execute('a','modified-cooldown')
        self.assertEqual(runtime.units['a'].cooldowns[special],6)
        record=next(row for row in runtime.native_recording.records if isinstance(row,translation.RecoveryRecord))
        self.assertEqual((record.recovery_type,record.amount),(2,-2))

    def test_context_is_captured_from_real_parent_query_and_excluded_tags_filter_at_recovery(self):
        runtime=self.runtime()
        target=[dict(unitSelect=4,battleSide=2,healthState=2,battleDeploymentState=2)]
        definition=effect();definition.update(id='context-modifier',target=target,
            contextMultiplierDecimal=2500,descriptiveTag=[dict(tag='context-modifier')],
            effectedTag=[dict(tag='blocked',exclude=True)])
        query=dict(id='recovery-context-query',type=11,param=[],target=target)
        runtime.data=dict(runtime.data,effect=dict(runtime.data['effect'],**{
            definition['id']:definition,query['id']:query}),ability=dict(runtime.data['ability'],**{
            'context-modifier-graph':dict(abilityType=7,effectReference=[dict(id=query['id']),
                dict(id=definition['id'],contextIndex=[0])])}))
        runtime.scripts.effects=runtime.data['effect'];allow(runtime.units['a'],'context-modifier-graph')
        runtime.execute('a','context-modifier-graph')
        self.assertEqual(runtime.units['a'].effects[0].numeric_amount,-.25)
        self.heal(runtime)
        self.assertEqual(runtime.units['a'].health,4750)
        runtime.units['a'].health=1000;runtime.units['a'].categories.add('blocked')
        # Supply the same explicit current category query to the statistics
        # observer; the runtime must keep rejecting mismatched identity data.
        runtime.native_statistics_units['a']=replace(runtime.native_statistics_units['a'],categories=('blocked',))
        self.heal(runtime)
        self.assertEqual(runtime.units['a'].health,6000)

    def test_zero_application_and_invalid_captured_amount_preserve_atomic_boundaries(self):
        runtime=self.runtime();self.install(runtime,amount=0)
        self.assertFalse(runtime.units['a'].effects)
        self.assertEqual([row[0] for row in runtime.native_recording.invocations],['BattleEffectRecordDO'])
        self.install(runtime)
        runtime.units['a'].effects[0].numeric_amount=-1
        healing_fixture.NativeHealingRuntimeTests().fixture(runtime)
        before=deepcopy((runtime.units,runtime.native_recording,runtime.trace))
        with self.assertRaisesRegex(ValueError,'captured-amount provenance'):
            runtime.execute('a','recovery-fixture')
        self.assertEqual((runtime.units,runtime.native_recording,runtime.trace),before)

    def test_positive_type33_is_not_a_native_buff_and_seeded_resistance_consumes_two_draws(self):
        runtime=self.runtime();runtime.units['b'].stats['18']=10
        definition=effect(amount=5000)
        definition.update(id='resistible-recovery-modifier',param=['INCOMING','HEALTH'],applyType=2,
            target=[dict(unitSelect=1,battleSide=3,healthState=2,battleDeploymentState=2)])
        runtime.data=dict(runtime.data,effect=dict(runtime.data['effect'],**{definition['id']:definition}))
        runtime.configure_native_random_state(123)
        runtime.configure_native_resistance(resistance.BUILD_0411,allow_chance_mechanics=True,
            allies_by_unit={'a':['a'],'b':['b']})
        expected=JavaRandom(0);expected.seed=123;expected.next_int(100);expected.next_int(100)
        runtime.replay_seeded_effect_checkpoint(definition['id'],'a',qualified_targets=['b'])
        self.assertFalse(runtime.units['b'].effects)
        self.assertEqual(runtime.native_rng.seed,expected.seed)
        self.assertEqual([row[0] for row in runtime.native_recording.invocations],
                         ['BattleEffectRecordDO','BattleEffectAppliedRecordDO'])


if __name__ == '__main__':unittest.main()
