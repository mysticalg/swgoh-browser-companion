"""Source-backed null-summon proof; never guesses free deployment slots."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as combat
import journey_ability_grants as grants
import journey_npc_adapter as adapter
import journey_npc_moves as npc
import test_journey_input_unlocks as inputs_fixture
import test_native_opponent_specials as opponent_fixture


class NativeSummonAvailabilityTests(unittest.TestCase):
    def runtime(self):
        state,initial=inputs_fixture.NativeInputUnlockTests().inputs()
        r=combat.from_native_inputs(state,initial)
        owner='owned';unit=r.units[owner]
        primary,specials=adapter.retained_runtime_contexts(r,owner)
        context=npc.build_context(self_unit=unit,actor=npc.ActorEligibility(unit.health,unit.fled,False,False,0,1),
            primary=adapter.ability_snapshot(r.data,primary,active_effects=()),
            specials=tuple(adapter.ability_snapshot(r.data,row,active_effects=()) for row in specials),
            enemy_options=(r.units['enemy'],),enemies=(r.units['enemy'],),allies=(unit,),
            forced_ability_ids=(),forced_refresh_completed=True,chance=70)
        return r,context

    def test_real_native_input_contexts_retain_null_summon_proof_at_actual_rank(self):
        r,context=self.runtime();unit=r.units['owned']
        for ability in (context.original_primary,)+context.original_specials:
            row=unit.abilities[ability.definition_id]
            self.assertTrue(row['nativeSummonEffectAbsent'])
            self.assertEqual(row['nativeSummonProofTier'],row['tier'])
        before=deepcopy((r.units,r.trace,r.criteria,tuple((s.seed,s.calls) for s in (r.native_random_streams.battle,r.native_random_streams.player_ability,r.native_random_streams.opponent_ability,r.native_random_streams.player_target,r.native_random_streams.opponent_target))))
        self.assertFalse(adapter.retained_summon_available(r,'owned',context))
        self.assertEqual(before,(r.units,r.trace,r.criteria,tuple((s.seed,s.calls) for s in (r.native_random_streams.battle,r.native_random_streams.player_ability,r.native_random_streams.opponent_ability,r.native_random_streams.player_target,r.native_random_streams.opponent_target))))
        self.assertFalse(r.full_encounter_ready)

    def test_real_summon_bearing_graph_is_not_proven_unavailable(self):
        data=combat.catalogue()
        self.assertFalse(grants.native_summon_effect_absent(data,'specialability_geonosianbroodalpha02',0))
        self.assertTrue(grants.native_summon_effect_absent(data,'specialability_geonosianbroodalpha01',0))

    def test_unknown_stale_or_summon_bearing_capture_requires_actual_controller(self):
        for mode in ('missing','positive','rank','provenance'):
            r,context=self.runtime();row=r.units['owned'].abilities[context.original_primary.definition_id]
            if mode=='missing':row.pop('nativeSummonEffectAbsent')
            if mode=='positive':row['nativeSummonEffectAbsent']=False
            if mode=='rank':row['nativeSummonProofTier']+=1
            if mode=='provenance':row['freshContext']=False
            with self.subTest(mode=mode),self.assertRaises(npc.UnsupportedNpcMove):
                adapter.retained_summon_available(r,'owned',context)

    def test_missing_cyclic_and_inline_metadata_cannot_be_assumed_empty(self):
        source=combat.catalogue();id='specialability_zamwesell01'
        root=source['ability'][id]['tier'][0]['effectReference'][0]['id']
        for mode in ('missing','cycle','inline'):
            data=dict(source,effect=dict(source['effect']));effect=deepcopy(source['effect'][root]);data['effect'][root]=effect
            if mode=='missing':effect.pop('summonId')
            if mode=='cycle':effect['effectReference']=[dict(id=root)]
            if mode=='inline':effect['effectDefinition']=[dict(id='unknown-inline')]
            with self.subTest(mode=mode),self.assertRaises(grants.UnsupportedAbilityGrants):
                grants.native_summon_effect_absent(data,id,0)

    def test_full_opponent_tree_uses_retained_null_proof_without_a_summon_hook(self):
        fixture=opponent_fixture.NativeOpponentSpecialTests();r,primary,special=fixture.runtime()
        # Controlled ordinary constructor metadata, using the same real
        # catalogue proof and tier state as the input adapter above.
        r.native_input_connected=True
        r.native_input_battle_type=1
        r.native_ability_context_order={'b':dict(special=(special.definition_id,),unique=())}
        for id,row in r.units['b'].abilities.items():
            row.update(nativeSkillTier=row['tier'],hasBeenGranted=True,freshContext=True,unlockVerified=True,
                nativeSummonEffectAbsent=grants.native_summon_effect_absent(r.data,id,row['tier']),nativeSummonProofTier=row['tier'])
            r.units['b'].cooldowns[id]=0
        options=fixture.options(r,primary,special);options.pop('primary');options.pop('specials')
        options['availability_queries']=adapter.AvailabilityQueries(reinforce_available=lambda runtime,owner,context:False)
        r.execute_seeded_native_opponent_move('b',**options)
        selected=next(row for row in r.trace if row.get('action')=='native opponent move selected')
        self.assertEqual((selected['ability'],selected['moveType']),(opponent_fixture.ORDINARY_SPECIAL,1))
        self.assertLess(r.units['a'].health,10000)
        self.assertFalse(r.full_encounter_ready)


if __name__=='__main__':unittest.main()
