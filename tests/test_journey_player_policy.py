"""Objective choices execute original graphs locally, never submit counters."""
import sys
import unittest
from pathlib import Path
from copy import deepcopy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_combat as combat
import journey_player_policy as policy
import journey_lifecycle as lifecycle
import journey_move_finish as finish
import journey_npc_adapter as contexts
import journey_combat_update as connected
import test_journey_combat_update as update_fixture
import test_native_split_attack_phase as opening_fixture
import test_journey_input_unlocks as input_fixture
from test_journey_combat import unit, allow
from test_seeded_thermal_ability import configure

BASIC = 'basicability_zaalbar'
THERMAL = 'specialability_zamwesell01'
OFFENSE = 'specialability_anakinknight01'
CAL = 'basicability_calkestis'


def captures(runtime, owner):
    actor = runtime.units[owner]
    def row(id):
        return contexts.ContextSnapshot(owner + '/' + id, id, actor.abilities[id]['tier'], actor.cooldowns[id], True, 0)
    primary = next(id for id, value in actor.abilities.items() if value['kind'] == 'basic')
    return row(primary), tuple(row(id) for id, value in actor.abilities.items() if value['kind'] == 'special')


class ObjectivePlayerPolicyTests(unittest.TestCase):
    def runtime(self, ability=THERMAL, tier=-1, extra_allies=0):
        caster = unit('a'); enemy = unit('b', 'opponent', health=1000000, **{'1':1000000, '8':1500, '9':600})
        caster.categories.update(('selftag_anakinknight', 'selftag_zamwesell', 'profession_scoundrel'))
        allies = [caster, *[unit('ally' + str(i)) for i in range(extra_allies)]]
        for actor in [*allies, enemy]:
            allow(actor, BASIC, 5); actor.action_count_min = actor.action_count_max = 1
            actor.death_required_for_encounter = True
            actor.unit_class = 0
        if ability.startswith('basicability_'):
            caster.abilities.clear(); allow(caster, ability, tier)
        else:
            allow(caster, ability, tier, 'special')
        r = configure(combat.CombatRuntime([*allies, enemy]), allow_chance=False)
        for actor in r.units.values():
            for id in actor.abilities: actor.cooldowns[id] = 0
        r.configure_native_targeting(dict(player=[dict(id=actor.id, slot=index, role=1) for index,actor in enumerate(allies)], opponent=[dict(id='b', slot=0, role=1)]), dict(player=0, opponent=0))
        r.configure_native_move_callbacks(finish.OrdinaryPveSpecialProfile('BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule','NoOpAudioSystem'), finish.FreshAbilityObservers(True,0,0))
        r.configure_native_turn_state(lifecycle.TurnMachine('a', status=1))
        r.native_opening_targets = {actor.id:('b' if actor.side == 'player' else 'a') for actor in r.units.values()}
        r.start_round(); r.begin_turn('a', 0); r.round_state.move_started = True
        return r

    def choose(self, r, tag, **kwargs):
        primary, specials = captures(r, 'a')
        options = dict(auto_status=1, allow_basic_fallback=False, primary=primary, specials=specials)
        options.update(kwargs)
        return policy.choose_player_move(r, 'a', (policy.ObjectiveCounter('effects', tag, 100),), **options)

    def snapshot(self, r):
        return deepcopy((r.units, r.action_states, r.round_state, r.turn_machine, r.trace, r.criteria, r.native_rng.seed, r.native_rng.calls, r.native_opening_targets))

    def provider(self, tag):
        return policy.objective_player_provider(objective_provider=lambda r,owner:(policy.ObjectiveCounter('effects',tag,max(0,100-r.criteria.effects.get(tag,0))),), evaluation=opening_fixture.frame, auto_status=1, allow_basic_fallback=False, context_provider=captures)

    def test_planning_thermal_is_read_only_and_never_rolls_or_increments(self):
        r = self.runtime(); before = self.snapshot(r)
        choice = self.choose(r, 'featcounter_bomb_debuff')
        self.assertEqual((choice.ability, choice.tier, choice.move_type, choice.selected), (THERMAL,-1,1,'b'))
        self.assertGreater(choice.potential[0], 0)
        self.assertEqual(self.snapshot(r), before)

    def test_provider_thermal_executes_actual_graph_and_only_then_notifies(self):
        r = self.runtime(); observed = []
        choice = self.provider('featcounter_bomb_debuff')(r,'a',lambda move:observed.append((move,r.criteria.effects.get('featcounter_bomb_debuff',0))))
        self.assertEqual(choice.ability, THERMAL)
        self.assertEqual(observed, [(1,1)])
        self.assertEqual(r.criteria.effects['featcounter_bomb_debuff'],1)
        self.assertEqual(r.turn_machine.next_state,35)
        row = next(row for row in r.trace if row.get('action') == 'objective player move executed')
        self.assertEqual(row['actualLocalCounterChanges'],[1]); self.assertFalse(row['accountProgressVerified'])
        self.assertFalse(r.full_encounter_ready)

    def test_offense_up_chooses_special_and_buffs_all_six_actual_allies(self):
        r = self.runtime(OFFENSE,3,5)
        self.provider('featcounter_attack_buff')(r,'a',lambda move:None)
        self.assertEqual(r.criteria.effects['featcounter_attack_buff'],6)
        for id,actor in r.units.items():
            if actor.side == 'player':
                self.assertIn('attack_buff',actor.tags)
                self.assertEqual(actor.stat(6),1500)
        self.assertEqual(r.units['a'].cooldowns[OFFENSE],3)

    def test_defense_down_uses_cals_actual_rank_and_changes_both_defensive_stats(self):
        r = self.runtime(CAL,2)
        self.provider('featcounter_armor_debuff')(r,'a',lambda move:None)
        self.assertEqual(r.criteria.effects['featcounter_armor_debuff'],1)
        self.assertEqual((r.units['b'].stat(8),r.units['b'].stat(9)),(750,300))
        self.assertIn('armor_debuff',r.units['b'].tags)

    def test_vulnerable_multi_rule_plan_is_read_only_then_executes_one_actual_attempt(self):
        r = self.runtime('specialability_marajade01',6)
        r.units['a'].categories.add('selftag_marajade')
        before = self.snapshot(r)
        choice = self.choose(r,'featcounter_vulnerable_debuff')
        self.assertEqual((choice.ability,choice.potential),('specialability_marajade01',(1,)))
        self.assertEqual(self.snapshot(r),before)
        self.provider('featcounter_vulnerable_debuff')(r,'a',lambda move:None)
        self.assertEqual(r.criteria.effects['featcounter_vulnerable_debuff'],1)
        self.assertEqual((r.units['b'].stat(35),r.units['b'].stat(36)),(-5000,-5000))
        row = next(row for row in r.trace if row.get('action') == 'objective player move executed')
        self.assertFalse(row['accountProgressVerified'])
        self.assertFalse(r.full_encounter_ready)

    def test_cooldown_basic_only_and_ungranted_special_cannot_be_chosen(self):
        for mode in ('cooldown','basic-only','ungranted'):
            r = self.runtime(); kwargs = {}
            if mode == 'cooldown': r.units['a'].cooldowns[THERMAL] = 1
            if mode == 'basic-only': kwargs['auto_status'] = 2
            if mode == 'ungranted':
                primary,specials = captures(r,'a')
                kwargs['specials'] = (contexts.ContextSnapshot(specials[0].context_id,THERMAL,-1,0,False,0),)
            before = self.snapshot(r)
            with self.subTest(mode=mode), self.assertRaisesRegex(policy.UnsupportedPlayerPolicy,'No ready'):
                self.choose(r,'featcounter_bomb_debuff',**kwargs)
            self.assertEqual(self.snapshot(r),before)

    def test_completed_objective_does_not_spend_special_without_explicit_fallback(self):
        r = self.runtime(); primary,specials = captures(r,'a')
        kwargs = dict(auto_status=1,primary=primary,specials=specials)
        objective = (policy.ObjectiveCounter('effects','featcounter_bomb_debuff',0),)
        with self.assertRaises(policy.UnsupportedPlayerPolicy):
            policy.choose_player_move(r,'a',objective,allow_basic_fallback=False,**kwargs)
        choice = policy.choose_player_move(r,'a',objective,allow_basic_fallback=True,**kwargs)
        self.assertEqual(choice.ability,BASIC); self.assertTrue(choice.basic_fallback)

    def test_stale_or_incomplete_contexts_are_rejected_before_execution(self):
        r = self.runtime(); primary,specials = captures(r,'a'); before = self.snapshot(r)
        for replacement in ((), (contexts.ContextSnapshot('special',THERMAL,-1,1,True,0),)):
            with self.assertRaises(policy.UnsupportedPlayerPolicy):
                self.choose(r,'featcounter_bomb_debuff',specials=replacement)
            self.assertEqual(self.snapshot(r),before)

    def test_unsupported_effect_is_not_claimed_as_available_progress(self):
        r = self.runtime(); r.data = dict(r.data,ability=dict(r.data['ability']))
        definition = deepcopy(r.data['ability'][THERMAL]); definition['allyTargetingRuleId'] = 'unverified-ally-rule'
        r.data['ability'][THERMAL] = definition
        with self.assertRaisesRegex(policy.UnsupportedPlayerPolicy,'Selected-ally'):
            self.choose(r,'featcounter_bomb_debuff')

    def test_shared_dispatcher_uses_policy_and_rolls_back_a_late_failure(self):
        fixture = update_fixture.ConnectedCombatUpdateTests(); r = fixture.runtime()
        allow(r.units['a'],THERMAL,-1,'special')
        r.units['a'].cooldowns[BASIC] = r.units['a'].cooldowns[THERMAL] = 0
        options = fixture.options(); options.update(player_move_provider=None,
            player_objective_provider=lambda r,owner:(policy.ObjectiveCounter('effects','featcounter_bomb_debuff',100),),
            player_context_provider=captures,allow_player_basic_fallback=False)
        before = fixture.snapshot(r)
        bad = dict(options,round_end_observer=lambda r:dict(record_index=0))
        with self.assertRaises(ValueError): connected.advance_combat_update(r,**bad)
        self.assertEqual(fixture.snapshot(r),before)
        result = connected.advance_combat_update(r,**options)
        self.assertEqual(r.criteria.effects['featcounter_bomb_debuff'],1)
        self.assertTrue(result['yieldedFrame'])
        self.assertFalse(r.full_encounter_ready)

    def test_priorities_and_remaining_counts_choose_between_real_ready_specials(self):
        r = self.runtime(OFFENSE,3,2)
        allow(r.units['a'],THERMAL,-1,'special'); r.units['a'].cooldowns[THERMAL] = 0
        primary,specials = captures(r,'a')
        kwargs = dict(primary=primary,specials=specials,auto_status=1,allow_basic_fallback=False)
        thermal = policy.ObjectiveCounter('effects','featcounter_bomb_debuff',100)
        offense = policy.ObjectiveCounter('effects','featcounter_attack_buff',100)
        first = policy.choose_player_move(r,'a',(thermal,offense),**kwargs)
        self.assertEqual(first.ability,THERMAL)
        second = policy.choose_player_move(r,'a',(policy.ObjectiveCounter('effects',thermal.tag,0),offense),**kwargs)
        self.assertEqual(second.ability,OFFENSE)
        self.assertEqual(second.potential,(0,3))

    def test_ability_execution_objectives_use_native_ability_tags(self):
        r = self.runtime(CAL,2); primary,specials = captures(r,'a')
        objective = (policy.ObjectiveCounter('abilities',CAL,1),)
        choice = policy.choose_player_move(r,'a',objective,primary=primary,specials=specials,auto_status=1,allow_basic_fallback=False)
        self.assertEqual(choice.ability,CAL); self.assertEqual(choice.potential,(1,))

    def test_shared_policy_uses_actual_basic_only_setting_and_stops_atomically(self):
        fixture = update_fixture.ConnectedCombatUpdateTests(); r = fixture.runtime()
        allow(r.units['a'],THERMAL,-1,'special')
        r.units['a'].cooldowns[BASIC] = r.units['a'].cooldowns[THERMAL] = 0
        options = fixture.options(); options['opening_options'] = dict(options['opening_options'],auto_status=2)
        options.update(player_move_provider=None,
            player_objective_provider=lambda r,owner:(policy.ObjectiveCounter('effects','featcounter_bomb_debuff',100),),
            player_context_provider=captures,allow_player_basic_fallback=False)
        before = fixture.snapshot(r)
        with self.assertRaisesRegex(policy.UnsupportedPlayerPolicy,'No ready'):
            connected.advance_combat_update(r,**options)
        self.assertEqual(fixture.snapshot(r),before)

    def test_unknown_contexts_and_duplicate_objectives_never_default_to_a_move(self):
        r = self.runtime(); before = self.snapshot(r)
        with self.assertRaises(ValueError):
            policy.choose_player_move(r,'a',(),auto_status=1,allow_basic_fallback=True)
        primary,specials = captures(r,'a')
        objective = policy.ObjectiveCounter('effects','featcounter_bomb_debuff',100)
        with self.assertRaisesRegex(policy.UnsupportedPlayerPolicy,'Duplicate'):
            policy.choose_player_move(r,'a',(objective,objective),primary=primary,specials=specials,auto_status=1,allow_basic_fallback=True)
        self.assertEqual(self.snapshot(r),before)

    def test_retained_native_input_contexts_choose_zams_actual_constructed_rank(self):
        state,initial = input_fixture.NativeInputUnlockTests().inputs()
        r = combat.from_native_inputs(state,initial)
        configure(r,allow_chance=False)
        r.configure_native_turn_state(lifecycle.TurnMachine('owned',status=1))
        r.native_opening_targets = {'owned':'enemy','enemy':'owned'}
        r.start_round(); r.begin_turn('owned',0); r.round_state.move_started = True
        before = deepcopy((r.units,r.trace,r.criteria,tuple((stream.seed,stream.calls) for stream in (r.native_random_streams.battle,r.native_random_streams.player_ability,r.native_random_streams.opponent_ability,r.native_random_streams.player_target,r.native_random_streams.opponent_target))))
        choice = policy.choose_player_move(r,'owned',(policy.ObjectiveCounter('effects','featcounter_bomb_debuff',100),),auto_status=1,allow_basic_fallback=False)
        self.assertEqual((choice.ability,choice.tier),(THERMAL,0))
        self.assertEqual(before,(r.units,r.trace,r.criteria,tuple((stream.seed,stream.calls) for stream in (r.native_random_streams.battle,r.native_random_streams.player_ability,r.native_random_streams.opponent_ability,r.native_random_streams.player_target,r.native_random_streams.opponent_target))))
        self.assertFalse(r.full_encounter_ready)

    def test_dead_fled_stunned_or_exhausted_actor_cannot_spend_a_turn(self):
        from dataclasses import replace
        for state in ('dead','fled','stunned','exhausted','commander'):
            r = self.runtime()
            if state == 'dead': r.units['a'].health = 0
            if state == 'fled': r.units['a'].fled = True
            if state == 'commander': r.units['a'].unit_class = 1
            if state == 'exhausted': r.action_states['a'] = replace(r.action_states['a'],actions=r.action_states['a'].maximum)
            if state == 'stunned':
                id = next(id for id,row in r.data['effect'].items() if row['type'] == 3)
                r.units['a'].effects.append(combat.Persistent(id,combat.tags(r.data['effect'][id]),kind=3))
            before = self.snapshot(r)
            with self.subTest(state=state),self.assertRaises(policy.UnsupportedPlayerPolicy):
                self.choose(r,'featcounter_bomb_debuff')
            self.assertEqual(self.snapshot(r),before)


if __name__ == '__main__': unittest.main()
