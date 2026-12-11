"""Real NPC special selection/execution with explicit native query contracts."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as combat
import journey_npc_adapter as adapter
import journey_npc_moves as npc
import journey_combat_update as connected
import journey_lifecycle as lifecycle
from journey_rng import BattleRandomStreams
import test_native_opponent_execution as execution_fixture
import test_journey_combat_update as update_fixture
from test_journey_combat import allow

SPECIAL='specialability_zamwesell01'
ORDINARY_SPECIAL='specialability_luminaraunduli01'


class NativeOpponentSpecialTests(unittest.TestCase):
    def runtime(self,special=ORDINARY_SPECIAL,seed=1):
        r=execution_fixture.split_fixture.SplitNativeAttackTests().runtime()
        for actor in r.units.values():actor.unit_class=0
        r.configure_native_turn_state(lifecycle.TurnMachine('b',status=1))
        r.native_random_streams=BattleRandomStreams.fresh(r.data['version'],seed)
        r.native_rng=r.native_random_streams.battle
        r.start_round();r.begin_turn('b',0);r.round_state.move_started=True
        primary=adapter.ContextSnapshot('actual-primary',execution_fixture.BASIC,5,0,True,0)
        allow(r.units['b'],special,0,'special');r.units['b'].cooldowns[special]=0
        return r,primary,adapter.ContextSnapshot('actual-constructed-special',special,0,0,True,0)

    def options(self,r,primary,special,seen=None):
        def query(name,runtime,owner,context):
            # Controlled component profile: these are functional observation
            # hooks, not a claim that native availability capture is connected.
            self.assertIs(runtime.units[owner],context.self_unit)
            if seen is not None:seen.append((name,owner,tuple(row.definition_id for row in context.specials)))
            return False
        return dict(current_enemy_target=None,primary=primary,specials=(special,),evaluation=execution_fixture.frame,
            provider_constants=npc.default_provider_constants(r.data['version']),
            availability_queries=adapter.AvailabilityQueries(lambda r,o,c:query('reinforce',r,o,c),lambda r,o,c:query('summon',r,o,c)))

    def test_full_original_tree_selects_and_executes_real_damage_special(self):
        r,primary,special=self.runtime();seen=[]
        battle=r.native_random_streams.battle.seed;player=r.native_random_streams.player_ability.seed
        r.execute_seeded_native_opponent_move('b',**self.options(r,primary,special,seen))
        row=next(row for row in r.trace if row.get('action')=='native opponent move selected')
        self.assertEqual((row['ability'],row['moveType'],row['specialIndex'],row['enemy']),(ORDINARY_SPECIAL,1,0,'a'))
        self.assertEqual([name for name,_,_ in seen],['reinforce','summon'])
        self.assertTrue(all(owner=='b' and ids==(ORDINARY_SPECIAL,) for _,owner,ids in seen))
        self.assertLess(r.units['a'].health,10000)
        self.assertGreater(r.units['b'].cooldowns[ORDINARY_SPECIAL],0)
        self.assertEqual(r.criteria.effects,{}) # NPC effects cannot satisfy player quests.
        self.assertEqual(r.turn_machine.next_state,35)
        self.assertNotEqual(r.native_random_streams.battle.seed,battle)
        self.assertEqual(r.native_random_streams.player_ability.seed,player)
        self.assertFalse(r.full_encounter_ready)

    def test_missing_or_unknown_availability_stops_without_committing_choice_rng(self):
        for mode in ('missing','unknown','desired-boolean'):
            r,primary,special=self.runtime();options=self.options(r,primary,special)
            if mode=='missing':options['availability_queries']=None
            if mode=='unknown':options['availability_queries']=adapter.AvailabilityQueries(lambda *args:None,lambda *args:False)
            if mode=='desired-boolean':options['availability_queries']=adapter.AvailabilityQueries(False,False)
            before=execution_fixture.NativeOpponentExecutionTests().snapshot(r)
            with self.subTest(mode=mode),self.assertRaises(combat.UnsupportedCombat):
                r.execute_seeded_native_opponent_move('b',**options)
            self.assertEqual(execution_fixture.NativeOpponentExecutionTests().snapshot(r),before)

    def test_persistent_query_reads_applied_tags_and_rejects_corrupt_identity(self):
        r,_,_=self.runtime();actor=r.units['a'];tag='daze_debuff'
        actor.base_tags.add(tag);actor.refresh_tags()
        self.assertFalse(adapter.persistent_effect_active(r,actor,tag))
        id='generic_daze_all_part1_mental';definition=r.data['effect'][id]
        actor.effects.append(combat.Persistent(id,combat.tags(definition),kind=definition['type']))
        self.assertTrue(adapter.persistent_effect_active(r,actor,tag))
        actor.effects[0].tags.add('invented')
        with self.assertRaises(npc.UnsupportedNpcMove):adapter.persistent_effect_active(r,actor,tag)

    def test_late_evaluator_failure_rolls_back_ai_effects_and_callbacks(self):
        r,primary,special=self.runtime();options=self.options(r,primary,special);options['evaluation']={}
        before=execution_fixture.NativeOpponentExecutionTests().snapshot(r)
        with self.assertRaises(TypeError):r.execute_seeded_native_opponent_move('b',**options)
        self.assertEqual(execution_fixture.NativeOpponentExecutionTests().snapshot(r),before)

    def test_shared_update_accepts_full_provider_and_executes_opponent_special(self):
        fixture=update_fixture.ConnectedCombatUpdateTests();r=fixture.runtime();options=fixture.options()
        allow(r.units['b'],SPECIAL,0,'special');r.units['b'].cooldowns[SPECIAL]=0
        def contexts(runtime,owner):
            primary=adapter.ContextSnapshot(owner+'/primary',execution_fixture.BASIC,5,runtime.units[owner].cooldowns.get(execution_fixture.BASIC,0),True,0)
            return primary,(adapter.ContextSnapshot(owner+'/special',SPECIAL,0,runtime.units[owner].cooldowns[SPECIAL],True,0),)
        options.update(npc_context_provider=contexts,npc_options=dict(provider_constants=npc.default_provider_constants(r.data['version']),availability_queries=adapter.AvailabilityQueries(lambda *args:False,lambda *args:False)))
        connected.advance_combat_update(r,**options)
        result=connected.advance_combat_update(r,**options)
        self.assertTrue(result['yieldedFrame'])
        selected=[row for row in r.trace if row.get('action')=='native opponent move selected']
        self.assertEqual([(row['ability'],row['moveType']) for row in selected],[(SPECIAL,1)])
        self.assertGreater(r.units['b'].cooldowns[SPECIAL],0)
        self.assertFalse(r.full_encounter_ready)

    def test_real_priority_special_does_not_query_unvisited_availability_nodes(self):
        r,primary,special=self.runtime(SPECIAL,77);options=self.options(r,primary,special)
        options['availability_queries']=None
        r.execute_seeded_native_opponent_move('b',**options)
        row=next(row for row in r.trace if row.get('action')=='native opponent move selected')
        self.assertEqual((row['ability'],row['moveType']),(SPECIAL,1))
        self.assertGreater(r.units['b'].cooldowns[SPECIAL],0)

    def test_full_tree_calls_the_bound_actual_persistent_tag_query(self):
        r,primary,special=self.runtime();original=adapter.persistent_effect_active;seen=[]
        def observe(runtime,actor,tag):
            # Identity is checked at the query checkpoint; the subsequent
            # transactional ability execution replaces copied controllers.
            self.assertIs(runtime.units[actor.id],actor)
            self.assertIn(tag,('target_lock','clearable_debuff','clearable_buff'))
            seen.append(tag)
            return original(runtime,actor,tag)
        with patch.object(adapter,'persistent_effect_active',side_effect=observe) as query:
            r.execute_seeded_native_opponent_move('b',**self.options(r,primary,special))
            self.assertGreater(query.call_count,0)
            self.assertEqual(len(seen),query.call_count)

    def test_missing_constants_or_ambiguous_tree_are_rejected_before_selection(self):
        for mode in ('missing-constants','ambiguous'):
            r,primary,special=self.runtime();options=self.options(r,primary,special)
            if mode=='missing-constants':options['provider_constants']={}
            else:options['tree']=npc.basic_only_provider_tree(r.data['version'])
            before=execution_fixture.NativeOpponentExecutionTests().snapshot(r)
            with self.subTest(mode=mode),self.assertRaises(combat.UnsupportedCombat):
                r.execute_seeded_native_opponent_move('b',**options)
            self.assertEqual(execution_fixture.NativeOpponentExecutionTests().snapshot(r),before)


if __name__=='__main__':unittest.main()
