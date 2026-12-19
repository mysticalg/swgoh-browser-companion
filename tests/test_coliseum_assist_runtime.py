"""Native assist leaf, reference quota and nested RNG integrated in the owner."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
from dataclasses import replace
import unittest
import test_journey_bonus_runtime as fixtures
import journey_combat as combat
import journey_death_scheduler as scheduler
from test_journey_combat import allow


EFFECT='specialability_dryax02_coliseum_assist'
ABILITY='fixture_dryax_assist_only'


class AssistRuntime(unittest.TestCase):
    def runtime(self,*,chance=100):
        runtime,_=fixtures.BonusRuntimeTests().runtime()
        effects=dict(runtime.data['effect']);effects[EFFECT]=dict(effects[EFFECT],chance=chance)
        abilities=dict(runtime.data['ability'])
        # Only the retained native assist reference is under test. The rest
        # of Dryax's special is outside this bounded component fixture.
        abilities[ABILITY]=dict(abilities['specialability_dryax02_coliseum'],id=ABILITY,tier=[],
            effectReference=[dict(id=EFFECT,maxBonusMove=1,contextIndex=[])])
        runtime.data=dict(runtime.data,effect=effects,ability=abilities)
        allow(runtime.units['caller'],ABILITY,-1,'special')
        def unexpected_target(current,owner):raise AssertionError('Retained enemy target was lost')
        runtime.configure_native_bonus_moves(
            {identity:dict(enemy=None,ally=None) for identity in runtime.units},
            select_enemy=unexpected_target,before_move=lambda current,actor:None,
            finish_evaluate=lambda current:None)
        runtime._active_tape=None
        return runtime

    def execute(self,runtime):
        runtime.execute_seeded_character_ability('caller',ABILITY,-1,'enemy')

    def test_native_leaf_executes_assistant_basic_and_keeps_parent_registration(self):
        runtime=self.runtime();self.execute(runtime)
        # The parent's genuine module/chance draws precede the child's evasion
        # draws. A requested assist can miss; execution is not guaranteed damage.
        self.assertEqual(runtime.criteria.abilities[fixtures.BASIC],1)
        self.assertTrue(any(row.get('ability')==fixtures.BASIC and row.get('action')=='native ability targeting and evasion replayed' for row in runtime.trace))
        self.assertEqual(runtime.move_statistics.out_of_turn_moves,1)
        self.assertEqual(runtime.action_states['assistant'].maximum,1)
        self.assertEqual(runtime.native_selected_targets['caller']['enemy'],'enemy')
        self.assertEqual(runtime.attack_registrations.attacking_units['enemy'],[])
        self.assertTrue(any(row.get('effect')==EFFECT and row.get('action')=='native bonus-move module executed' for row in runtime.trace))
        self.assertFalse(runtime.full_encounter_ready)

    def test_chance_failure_uses_reference_quota_but_requests_no_basic(self):
        runtime=self.runtime(chance=0);self.execute(runtime)
        self.assertEqual(runtime.units['enemy'].health,10000)
        self.assertEqual(runtime.move_statistics.out_of_turn_moves,0)
        self.assertEqual(sum(runtime.units['caller'].bonus_moves_given.values()),1)
        row=next(row for row in runtime.trace if row.get('action')=='native bonus-move module executed')
        self.assertEqual(row['result'],{'assistant':0.0})

    def test_unknown_assistant_reentry_rolls_back_parent_rng_targets_and_quota(self):
        runtime=self.runtime();runtime.action_states['assistant']=replace(runtime.action_states['assistant'],move_state=1)
        before=deepcopy((runtime.units,runtime.native_rng.seed,runtime.trace,runtime.native_selected_targets))
        with self.assertRaisesRegex(combat.UnsupportedCombat,'reentry'):
            self.execute(runtime)
        self.assertEqual((runtime.units,runtime.native_rng.seed,runtime.trace,runtime.native_selected_targets),before)

    def test_leaf_without_actual_reference_cannot_invent_a_bonus_quota(self):
        runtime=self.runtime();before=deepcopy((runtime.units,runtime.native_rng.seed,runtime.trace))
        with self.assertRaisesRegex(combat.UnsupportedCombat,'reference and quota'):
            runtime.replay_seeded_effect_checkpoint(EFFECT,'caller','enemy',qualified_targets=['assistant'])
        self.assertEqual((runtime.units,runtime.native_rng.seed,runtime.trace),before)

    def test_nonnull_retained_ally_is_forwarded_to_assistant_instead_of_discarded(self):
        runtime=self.runtime();runtime.native_selected_targets['caller']['ally']='caller'
        self.execute(runtime)
        self.assertEqual(runtime.native_selected_targets['assistant'],dict(enemy='enemy',ally='caller'))
        self.assertEqual(runtime.native_selected_targets['caller'],dict(enemy='enemy',ally='caller'))
        self.assertEqual(runtime.criteria.abilities[fixtures.BASIC],1)

    def test_lethal_assist_defers_play_death_until_parent_registration_resolves(self):
        runtime=self.runtime()
        # The ordinary assist-only fixture selects no enemy for its parent.
        # Add a nondamaging native count module so the real selection stage
        # registers both caller and assistant on the enemy as Dryax's full
        # damage-plus-assist special does.
        query='fixture_parent_enemy_count'
        effects=dict(runtime.data['effect'])
        template=next(row for row in effects.values() if row['type']==11
            and not row['triggerCondition'] and not row['effectReference'])
        effects[query]=dict(template,id=query,param=[],chance=100,triggerCondition=[],
            expirationCondition=[],effectReference=[],contextIndex=[],
            target=deepcopy(effects['basicability_dryax_coliseum_damage']['target']),
            additiveAmountDecimal=0,multiplierAmountDecimal=0,contextMultiplierDecimal=0)
        abilities=dict(runtime.data['ability'])
        abilities[ABILITY]=dict(abilities[ABILITY],effectReference=[dict(id=query,maxBonusMove=0,contextIndex=[])]
            +abilities[ABILITY]['effectReference'])
        runtime.data=dict(runtime.data,effect=effects,ability=abilities)
        runtime.units['enemy'].health=1
        # Explicit category input takes the native evasion bypass. The assist
        # fixture's normal seeded evasion may otherwise legitimately miss.
        runtime.units['enemy'].categories.add('cannot_evade')
        runtime.native_statistics_units['enemy']=replace(runtime.native_statistics_units['enemy'],
            categories=tuple(runtime.units['enemy'].categories))
        runtime.configure_native_death_wait_profiles({'enemy':scheduler.WaitProfile(.15,.7,True,0)})
        runtime.configure_native_death_frame(now=0)
        self.execute(runtime)
        self.assertEqual(runtime.units['enemy'].health,0)
        self.assertEqual(runtime.deaths['enemy'].killer,'assistant')
        self.assertEqual(runtime.attack_registrations.attacking_units['enemy'],[])
        deferred=[row for row in runtime.trace if row.get('action')=='native inline death deferred for active attackers']
        self.assertEqual(deferred[0]['attackers'],('caller','assistant'))
        positions={}
        for index,row in enumerate(runtime.trace):
            if row.get('action')=='native ability affected targets resolved':positions[row['unit']]=index
            elif row.get('action')=='native character death scheduler started':positions['death']=index
        self.assertLess(positions['assistant'],positions['death'])
        self.assertLess(positions['death'],positions['caller'])
        self.assertEqual(sum(row.get('action')=='native character death scheduler started' for row in runtime.trace),1)
        self.assertEqual(runtime.death_statistics.unit_deaths,{'enemy':1})
        self.assertFalse(runtime.deaths['enemy'].conditions_replayed)


if __name__=='__main__':unittest.main()
