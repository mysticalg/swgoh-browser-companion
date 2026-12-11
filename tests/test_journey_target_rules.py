"""Native preferred survivability rules over genuine pools; no account calls."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as combat
import journey_target_rules as rules
import journey_npc_adapter as adapter
from journey_targeting_data import catalogue
import test_journey_npc_adapter as adapter_fixture
from test_journey_combat import unit,allow
from test_seeded_thermal_ability import configure


class NativePreferredTargetTests(unittest.TestCase):
    def runtime(self):
        owner=unit('npc','opponent',health=1000000,**{'1':1000000})
        a=unit('a',health=10,protection=100,**{'28':100});b=unit('b',health=20)
        for actor in (owner,a,b):actor.unit_class=0
        r=combat.CombatRuntime([owner,a,b]);return r,SimpleNamespace(self_unit=r.units['npc'])

    def evaluate(self,r,context,id='target_lowest_enemy',ids=('a','b')):
        return rules.evaluate_survivability_rule(r,catalogue()['battleTargetingRule'][id],tuple(r.units[id] for id in ids),context,-2147483648)

    def test_lowest_and_highest_compare_health_plus_shields_not_health_only(self):
        r,context=self.runtime();before=deepcopy((r.units,r.trace,r.criteria))
        self.assertEqual(tuple(u.id for u in self.evaluate(r,context)),('b',))
        self.assertEqual(tuple(u.id for u in self.evaluate(r,context,'target_highest_enemy')),('a',))
        self.assertEqual((rules.current_survivability(r.units['a']),rules.current_survivability(r.units['b'])),(110,20))
        self.assertEqual(before,(r.units,r.trace,r.criteria))

    def test_ties_select_one_using_seed_and_actual_potential_order(self):
        r,context=self.runtime();r.units['a'].protection=10
        self.assertEqual(tuple(u.id for u in self.evaluate(r,context,ids=('b','a'))),('b',))
        self.assertEqual(tuple(u.id for u in self.evaluate(r,context,'target_highest_enemy')),('a',))

    def test_random_signed_seed_order_and_filtered_pool(self):
        r,context=self.runtime()
        rule=deepcopy(catalogue()['battleTargetingRule']['target_random_enemy'])
        # Three candidates distinguish native signed remainder from Python modulo.
        extra=unit('c',health=90);extra.unit_class=0;r.units['c']=extra
        pool=tuple(r.units[id] for id in ('b','a','c'))
        for seed,expected in [(0,'b'),(1,'a'),(-1,'a'),(2,'c'),(-2,'c'),(-2147483648,'c'),(2147483647,'a')]:
            with self.subTest(seed=seed):
                self.assertEqual(tuple(u.id for u in rules.evaluate_preferred_rule(r,rule,pool,context,seed)),(expected,))
        r.units['a'].categories.add('targeting_sets_exclude')
        self.assertEqual(tuple(u.id for u in rules.evaluate_preferred_rule(r,rule,pool,context,-1)),('c',))
        r.units['b'].fled=True;r.units['c'].fled=True
        self.assertEqual(rules.evaluate_preferred_rule(r,rule,pool,context,1),())

    def test_all_and_self_need_no_survivability_stats_or_additional_randomness(self):
        r,context=self.runtime()
        pool=tuple(r.units[id] for id in ('b','npc','a'))
        rule=deepcopy(catalogue()['battleTargetingRule']['target_random_enemy'])
        rule['battleSide']=1;rule['unitSelect']=1
        before=deepcopy((r.trace,r.criteria))
        for u in pool:u.bonus_shields=None
        self.assertEqual(tuple(u.id for u in rules.evaluate_preferred_rule(r,rule,pool,context,0)),('b','npc','a'))
        rule['unitSelect']=4
        self.assertEqual(rules.evaluate_preferred_rule(r,rule,pool,context,0),(r.units['npc'],))
        self.assertEqual(rules.evaluate_preferred_rule(r,rule,(r.units['a'],),context,0),())
        rule['excludeSelf']=True
        self.assertEqual(rules.evaluate_preferred_rule(r,rule,pool,context,0),())
        self.assertEqual(before,(r.trace,r.criteria))

    def test_extrema_tie_break_uses_signed_seed_after_reduction(self):
        r,context=self.runtime();r.units['a'].protection=10
        rule=catalogue()['battleTargetingRule']['target_lowest_enemy']
        for seed,expected in [(0,'a'),(1,'b'),(-1,'b'),(-2147483648,'a')]:
            self.assertEqual(tuple(u.id for u in rules.evaluate_survivability_rule(r,rule,(r.units['a'],r.units['b']),context,seed)),(expected,))

    def test_exclusions_health_flee_and_deployment_apply_before_reduction(self):
        for mode in ('category','fled','dead','inactive','commander'):
            r,context=self.runtime();r.units['a'].protection=0
            if mode=='category':r.units['a'].categories.add('targeting_sets_exclude')
            if mode=='fled':r.units['a'].fled=True
            if mode=='dead':r.units['a'].health=0
            if mode=='inactive':r.units['a'].deployed=False
            if mode=='commander':r.units['a'].unit_class=1
            with self.subTest(mode=mode):self.assertEqual(tuple(u.id for u in self.evaluate(r,context)),('b',))

    def test_current_health_and_shield_are_capped_before_comparison(self):
        r,_=self.runtime();a=r.units['a'];a.stats['1']=100;a.stats['28']=50;a.health=200;a.protection=250
        self.assertEqual(rules.current_survivability(a),150)

    def test_ignore_me_requires_an_actual_active_effect_and_empty_results_stay_empty(self):
        r,context=self.runtime();a=r.units['a'];a.protection=0
        a.base_tags.add('ignore_me');a.refresh_tags()
        self.assertEqual(tuple(u.id for u in self.evaluate(r,context)),('a',))
        id=next(id for id,row in r.data['effect'].items() if row['type']==6 and 'ignore_me' in combat.tags(row))
        a.effects.append(combat.Persistent(id,combat.tags(r.data['effect'][id]),kind=6))
        self.assertEqual(tuple(u.id for u in self.evaluate(r,context)),('b',))
        r.units['b'].fled=True
        self.assertEqual(self.evaluate(r,context),())

    def test_actual_executed_wampa_bonus_shield_affects_preference(self):
        r,_=self.runtime();allow(r.units['a'],'specialability_wampa01',0,'special')
        configure(r,allow_chance=False)
        r.execute_seeded_character_ability('a','specialability_wampa01',0,'npc')
        self.assertEqual(sum(shield.amount for shield in r.units['a'].bonus_shields),10000)
        context=SimpleNamespace(self_unit=r.units['npc'])
        self.assertGreater(rules.current_survivability(r.units['a']),10000)
        self.assertEqual(tuple(u.id for u in self.evaluate(r,context)),('b',))

    def test_native_adapter_executes_character_preference_without_external_callback(self):
        fixture=adapter_fixture.NativeNpcAdapterTests();fixture.data=combat.catalogue()
        r,primary,hooks,writes=fixture.runtime('basicability_badbatchecho')
        r.units['a'].health=30;r.units['b'].health=80
        move,trace=adapter.select_runtime_move(r,'npc',primary=primary,specials=(),battle_type=1,target_hooks=hooks)
        self.assertIs(move['enemy'],r.units['a'])
        self.assertEqual(writes,[r.units['a']])
        self.assertEqual([row['operation'] for row in trace],['AI targeting rule seed','AI ally choice'])
        self.assertEqual(r.native_random_streams.opponent_ability.calls,2)
        self.assertEqual(r.native_random_streams.opponent_target.calls,0)

    def test_selected_exclusion_uses_ally_only_for_ally_side(self):
        r,context=self.runtime();context.selected_enemy=r.units['a'];context.selected_ally=r.units['npc']
        rule=deepcopy(catalogue()['battleTargetingRule']['target_random_enemy']);rule['excludeSelectedTarget']=True
        self.assertEqual(rules.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,0),(r.units['b'],))
        rule['battleSide']=2
        self.assertEqual(rules.evaluate_preferred_rule(r,rule,tuple(r.units.values()),context,0),())
        context.selected_ally=None
        self.assertEqual(rules.evaluate_preferred_rule(r,rule,tuple(r.units.values()),context,0),(r.units['npc'],))
        # BOTH_SIDE uses selected enemy, not both pointers.
        rule['battleSide']=1;rule['unitSelect']=1;context.selected_ally=r.units['npc']
        self.assertEqual(tuple(u.id for u in rules.evaluate_preferred_rule(r,rule,tuple(r.units.values()),context,0)),('npc','b'))

    def test_selected_null_is_distinct_from_missing_or_stale_context(self):
        r,context=self.runtime();rule=deepcopy(catalogue()['battleTargetingRule']['target_random_enemy']);rule['excludeSelectedTarget']=True
        with self.assertRaises(ValueError):rules.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,0)
        context.selected_enemy=None
        self.assertEqual(rules.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,0),(r.units['a'],))
        context.selected_enemy=deepcopy(r.units['a'])
        with self.assertRaises(ValueError):rules.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,0)

    def test_selected_selector_uses_explicit_native_pointer_and_pool(self):
        r,context=self.runtime();rule=deepcopy(catalogue()['battleTargetingRule']['target_enemy_without_distracted'])
        context.selected_enemy=r.units['b'];context.selected_ally=r.units['npc']
        self.assertEqual(rules.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,0),(r.units['b'],))
        self.assertEqual(rules.evaluate_preferred_rule(r,rule,(r.units['a'],),context,0),())
        for side in (1,2,3,4,5):
            rule['battleSide']=side
            expected=(r.units['npc'],) if side==2 else (r.units['b'],) if side in (1,3) else ()
            self.assertEqual(rules.evaluate_preferred_rule(r,rule,tuple(r.units.values()),context,0),expected)
        context.selected_enemy=None;rule['battleSide']=3
        self.assertEqual(rules.evaluate_preferred_rule(r,rule,tuple(r.units.values()),context,0),())

    def test_unknown_filters_or_incomplete_candidate_state_are_not_guessed(self):
        for mode in ('alignment','selected','unknown-deployed','unknown-shield'):
            r,context=self.runtime();rule=deepcopy(catalogue()['battleTargetingRule']['target_lowest_enemy'])
            if mode=='alignment':rule['forceAlignment']=[2]
            if mode=='selected':rule['excludeSelectedTarget']=True
            if mode=='unknown-deployed':r.units['a'].deployed=None
            if mode=='unknown-shield':r.units['a'].bonus_shields=None
            with self.subTest(mode=mode),self.assertRaises(ValueError):
                rules.evaluate_survivability_rule(r,rule,(r.units['a'],r.units['b']),context,1)


if __name__=='__main__':unittest.main()
