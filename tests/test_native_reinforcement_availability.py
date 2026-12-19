"""Native empty reinforcement pool rule from complete fresh squad inputs."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as combat
import journey_npc_adapter as adapter
import journey_npc_moves as npc
import journey_ability_grants as grants
import test_journey_input_unlocks as input_fixture
import test_native_summon_availability as summon_fixture
import test_native_opponent_specials as opponent_fixture


class NativeReinforcementAvailabilityTests(unittest.TestCase):
    def context(self,r,owner):
        unit=r.units[owner];primary,specials=adapter.retained_runtime_contexts(r,owner)
        enemies=tuple(r.units[id] for id in r.native_targeting.members['opponent' if unit.side=='player' else 'player'])
        return npc.build_context(self_unit=unit,actor=npc.ActorEligibility(unit.health,unit.fled,False,False,0,1),
            primary=adapter.ability_snapshot(r.data,primary,active_effects=()),
            specials=tuple(adapter.ability_snapshot(r.data,row,active_effects=()) for row in specials),
            enemy_options=enemies,enemies=enemies,allies=(unit,),forced_ability_ids=(),forced_refresh_completed=True,chance=70)

    def test_empty_pool_is_derived_from_decoded_native_inputs_without_mutation(self):
        r,context=summon_fixture.NativeSummonAvailabilityTests().runtime()
        self.assertEqual(r.native_initial_reinforcements,{'player':(),'opponent':()})
        def snapshot():return deepcopy((r.units,r.trace,r.criteria,r.native_initial_reinforcements,r.native_initial_reinforcement_membership,tuple((s.seed,s.calls) for s in (r.native_random_streams.battle,r.native_random_streams.player_ability,r.native_random_streams.opponent_ability,r.native_random_streams.player_target,r.native_random_streams.opponent_target))))
        before=snapshot()
        self.assertFalse(adapter.retained_reinforce_available(r,'owned',context))
        self.assertEqual(before,snapshot())
        self.assertFalse(r.full_encounter_ready)

    def test_real_role5_cells_require_marker_query_instead_of_being_assumed_available(self):
        state,initial=input_fixture.NativeInputUnlockTests().inputs()
        reserve=deepcopy(state['encounters'][0]['cells'][0]);reserve.update(id='reserve',role=5,slot=1)
        state['encounters'][0]['cells'].append(reserve)
        r=combat.from_native_inputs(state,initial);context=self.context(r,'enemy')
        self.assertEqual(r.native_initial_reinforcements['opponent'],('reserve',))
        self.assertNotIn('reserve',r.native_targeting.members['opponent'])
        with self.assertRaisesRegex(npc.UnsupportedNpcMove,'deployment-marker'):
            adapter.retained_reinforce_available(r,'enemy',context)
        # Opposing reserves do not make this side's empty pool nonempty.
        self.assertFalse(adapter.retained_reinforce_available(r,'owned',self.context(r,'owned')))

    def test_missing_changed_resumed_and_later_wave_inputs_cannot_infer_empty(self):
        for mode in ('missing','changed-role','resumed','later-wave','changed-pool','battle-type'):
            r,context=summon_fixture.NativeSummonAvailabilityTests().runtime()
            if mode=='missing':del r.native_initial_reinforcements
            if mode=='changed-role':r.units['enemy'].squad_role=5
            if mode=='resumed':r.native_input_units['enemy']['resumed']=True
            if mode=='later-wave':r.native_current_encounter_id='next'
            if mode=='changed-pool':r.native_initial_reinforcements['player']=('not-captured',)
            if mode=='battle-type':r.native_input_battle_type=2
            with self.subTest(mode=mode),self.assertRaises(npc.UnsupportedNpcMove):
                adapter.retained_reinforce_available(r,'owned',context)

    def test_full_tree_uses_both_native_empty_proofs_without_external_availability_hooks(self):
        fixture=opponent_fixture.NativeOpponentSpecialTests();r,primary,special=fixture.runtime()
        r.native_input_connected=True
        r.native_input_battle_type=1
        r.native_ability_context_order={'b':dict(special=(special.definition_id,),unique=())}
        r.native_initial_reinforcements={'player':(),'opponent':()}
        r.native_initial_reinforcement_membership={id:(unit.side,unit.squad_role) for id,unit in r.units.items()}
        r.native_input_units={id:dict(resumed=False) for id in r.units}
        r.native_reinforcement_input_encounter='1'
        for id,row in r.units['b'].abilities.items():
            row.update(nativeSkillTier=row['tier'],hasBeenGranted=True,freshContext=True,unlockVerified=True,
                nativeSummonEffectAbsent=grants.native_summon_effect_absent(r.data,id,row['tier']),nativeSummonProofTier=row['tier'])
            r.units['b'].cooldowns[id]=0
        options=fixture.options(r,primary,special);options.pop('primary');options.pop('specials');options['availability_queries']=None
        r.execute_seeded_native_opponent_move('b',**options)
        selected=next(row for row in r.trace if row.get('action')=='native opponent move selected')
        self.assertEqual((selected['ability'],selected['moveType']),(opponent_fixture.ORDINARY_SPECIAL,1))
        self.assertLess(r.units['a'].health,10000)
        self.assertFalse(r.full_encounter_ready)


if __name__=='__main__':unittest.main()
