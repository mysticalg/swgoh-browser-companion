import sys, unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_npc_moves as npc
import journey_rng as rng


class NativeNpcMoveTests(unittest.TestCase):
    def unit(self, id, **values):
        fields = dict(id=id, health=50, fled=False, unit_class=0, hp_percent=50)
        fields.update(values); return SimpleNamespace(**fields)

    def ability(self, id, **values):
        fields = dict(context_id='ctx-'+id, definition_id=id, tags=('DAMAGE',), cooldown=0,
            has_been_granted=True, ultimate_thresholds=(), ultimate_charge=0,
            is_ultimate=False, blocking_effect_active=False, ally_rule=None,
            preferred_ally_rules=(), require_ally_targets=False,
            preferred_enemy_rules=(), require_enemy_preferred_targets=False)
        fields.update(values); return npc.Ability(**fields)

    def actor(self, **values):
        fields = dict(health=100, fled=False, paralysis_active=False, curse_active=False,
            actions_performed=0, maximum_actions=1)
        fields.update(values); return npc.ActorEligibility(**fields)

    def context(self, **values):
        unit = self.unit('self'); enemy = self.unit('enemy')
        args = dict(self_unit=unit, actor=self.actor(), primary=self.ability('basic'),
            specials=(), enemy_options=(enemy,), enemies=(enemy,), allies=(unit,),
            forced_ability_ids=(), forced_refresh_completed=True, chance=100)
        args.update(values); return npc.build_context(**args)

    def hooks(self, **changes):
        values = dict(rule_exists=lambda id: False,
            evaluate_rule=lambda id,pool,ctx,seed: (), current_health=lambda u: u.health,
            health_percent=lambda u: u.hp_percent)
        values.update(changes); return npc.Hooks(**values)

    def basic_result(self):
        return npc.Result(True, None, None, 0)

    def node(self, **values):
        args = dict(type=4, target=2, exclude_self=False, chance=0, negate=False,
            modifier=0, param=0, success=npc.Result(False,None,'DAMAGE',0), failure=self.basic_result())
        args.update(values); return npc.Node(**args)

    def test_native_opponent_eligibility_does_not_ignore_actions_disabled_or_readiness(self):
        ability = self.ability('special')
        self.assertTrue(npc.can_perform(self.actor(), ability, move_type=1))
        for values in (dict(health=0),dict(fled=True),dict(paralysis_active=True),dict(actions_performed=1)):
            self.assertFalse(npc.can_perform(self.actor(**values), ability, move_type=1))
        for values in (dict(cooldown=1),dict(has_been_granted=False),dict(blocking_effect_active=True)):
            self.assertFalse(npc.can_perform(self.actor(),self.ability('s',**values),move_type=1))
        self.assertFalse(npc.can_perform(self.actor(curse_active=True),ability,move_type=1))
        self.assertTrue(npc.can_perform(self.actor(curse_active=True),replace(ability,is_ultimate=True),move_type=1))
        self.assertTrue(npc.can_perform(self.actor(curse_active=True),move_type=0))

    def test_native_ultimate_first_charge_requirement_bypasses_cooldown(self):
        ability = self.ability('u',cooldown=9,ultimate_thresholds=(50,100),ultimate_charge=50)
        self.assertTrue(ability.ready()); self.assertFalse(replace(ability,ultimate_charge=49).ready())
        self.assertTrue(self.ability('s',cooldown=-1).ready())
        self.assertEqual(npc.pve_opponent_node_chance(npc.DATA_VERSION,
            reduce_coliseum_random=False,coliseum_module=False),70)
        self.assertEqual(npc.pve_opponent_node_chance(npc.DATA_VERSION,
            reduce_coliseum_random=True,coliseum_module=True),100)

    def test_forced_ids_filter_after_special_eligibility_and_override_node_chance(self):
        locked=self.ability('locked',cooldown=1); chosen=self.ability('chosen')
        context=self.context(specials=(locked,chosen),forced_ability_ids=('chosen',),chance=0)
        self.assertEqual(context.specials,(chosen,)); self.assertIsNone(context.primary)
        self.assertEqual(context.chance,100)
        self.assertEqual(context.original_specials,(locked,chosen))
        with self.assertRaises(npc.UnsupportedNpcMove):
            self.context(forced_refresh_completed=False)

    def test_no_specials_and_tree_no_basic_evaluation_uses_real_primary_without_node_draws(self):
        ai=npc.NativeAI(rng.JavaRandom(3),self.hooks()); context=self.context()
        choice=ai.evaluate(context,npc.basic_only_provider_tree(npc.DATA_VERSION))
        self.assertIs(choice.ability,context.primary); self.assertEqual(ai.random.calls,0)
        self.assertEqual(choice.enemy_targets,context.enemy_options)
        with self.assertRaises(npc.UnsupportedNpcMove):
            ai.evaluate(self.context(specials=(self.ability('special'),)),npc.basic_only_provider_tree(npc.DATA_VERSION))
        with self.assertRaises(npc.UnsupportedNpcMove):
            npc.basic_only_provider_tree('changed')

    def test_node_context_chance_always_draws_but_second_draw_is_conditional(self):
        context=self.context(chance=0); ai=npc.NativeAI(rng.JavaRandom(3),self.hooks())
        ai.evaluate(context,npc.Tree(self.node(type=99,negate=True),True))
        self.assertEqual([r['operation'] for r in ai.trace],['AI context chance'])
        self.assertEqual(ai.random.calls,1) # chance failure skips unknown module and Negate.
        ai=npc.NativeAI(rng.JavaRandom(3),self.hooks()); context=self.context()
        ai.evaluate(context,npc.Tree(self.node(),True))
        self.assertEqual([r['operation'] for r in ai.trace],['AI context chance','AI node chance'])

    def test_node_chance_is_native_greater_equal_draw_threshold_not_intuitive_success_percent(self):
        context=self.context(); ai=npc.NativeAI(rng.JavaRandom(3),self.hooks())
        result=ai.evaluate(context,npc.Tree(self.node(chance=100,type=99),True))
        self.assertIs(result.ability,context.primary)
        self.assertEqual(ai.random.calls,2)

    def test_tagged_specials_keep_native_order_and_fallback_when_first_has_no_targets(self):
        first=self.ability('first',require_enemy_preferred_targets=True)
        second=self.ability('second'); context=self.context(specials=(first,second))
        ai=npc.NativeAI(rng.JavaRandom(3),self.hooks())
        choice=ai.evaluate(context,npc.Tree(self.node(),False))
        self.assertIs(choice.ability,second)
        plan=ai.select_move_targets(choice,context,select_enemy=lambda targets:targets[0])
        self.assertEqual((plan['move_type'],plan['special_index']),(1,1))

    def test_move_index_uses_original_special_list_not_eligible_subset(self):
        locked=self.ability('locked',cooldown=3); special=self.ability('chosen')
        context=self.context(specials=(locked,special)); ai=npc.NativeAI(rng.JavaRandom(3),self.hooks())
        choice=ai.evaluate(context,npc.Tree(self.node(),False))
        seen=[]
        plan=ai.select_move_targets(choice,context,select_enemy=lambda targets:(seen.append('target-controller') or targets[0]))
        self.assertEqual(plan['special_index'],1)
        self.assertEqual(seen,['target-controller'])
        self.assertEqual(ai.trace[-1]['operation'],'AI ally choice')
        self.assertEqual(ai.trace[-1]['bound'],1) # nextInt(1) still consumes a draw.

    def test_target_rules_use_next32_owner_stream_only_after_actual_nonempty_lookup(self):
        calls=[]
        def evaluate(id,pool,context,seed):
            calls.append((id,pool,seed)); return pool
        hooks=self.hooks(rule_exists=lambda id:id=='known',evaluate_rule=evaluate)
        ability=self.ability('basic',preferred_enemy_rules=('missing','known'),ally_rule='known')
        context=self.context(primary=ability); ai=npc.NativeAI(rng.JavaRandom(3),hooks)
        ai.evaluate(context,npc.Tree(self.node(type=99),False))
        expected=rng.JavaRandom(3)
        self.assertEqual([r[2] for r in calls],[expected.next(32),expected.next(32)])
        self.assertEqual(ai.random.calls,2)
        self.assertEqual([r[0] for r in calls],['known','known'])

    def test_enemy_preferences_use_all_enemy_options_not_only_decision_targets(self):
        outside=self.unit('outside'); first=self.unit('first')
        context=self.context(enemy_options=(first,outside)); captured=[]
        hooks=self.hooks(rule_exists=lambda id:True,
            evaluate_rule=lambda id,pool,ctx,seed:(captured.append(pool) or (outside,)))
        ability=self.ability('s',preferred_enemy_rules=('preferred',))
        ai=npc.NativeAI(rng.JavaRandom(3),hooks)
        self.assertEqual(ai.enemy_targets(ability,context,0,(first,)),(outside,))
        self.assertEqual(captured,[context.enemy_options])

    def test_lowest_absolute_health_keeps_first_tie_and_ally_base_missing_rules_do_not_guess(self):
        a=self.unit('a',health=2); b=self.unit('b',health=2); context=self.context(enemy_options=(a,b))
        ai=npc.NativeAI(rng.JavaRandom(3),self.hooks()); ability=self.ability('s')
        self.assertEqual(ai.enemy_targets(ability,context,1,(a,b)),(a,))
        self.assertEqual(ai.ally_targets(ability,context),context.allies)
        self.assertEqual(ai.ally_targets(replace(ability,ally_rule='missing'),context),())

    def test_health_threshold_and_enemy_count_exclude_fled_dead_commanders(self):
        self_unit=self.unit('self',hp_percent=10)
        special=self.ability('heal',tags=('HEAL',))
        context=self.context(self_unit=self_unit,allies=(self_unit,),specials=(special,))
        ai=npc.NativeAI(rng.JavaRandom(3),self.hooks())
        node=self.node(type=0,target=0,param=20,modifier=2,success=npc.Result(False,None,'HEAL',0))
        self.assertIs(ai.evaluate(context,npc.Tree(node,False)).ability,special)
        context=replace(context,enemies=(self.unit('dead',health=0),self.unit('fled',fled=True),self.unit('commander',unit_class=1)))
        self.assertEqual(ai._condition(self.node(param=0,modifier=1),context,True)[0],True)

    def test_unknown_module_dead_ally_and_comparator_are_guarded(self):
        ai=npc.NativeAI(rng.JavaRandom(3),self.hooks()); context=self.context()
        for node in (self.node(type=99),self.node(type=0,modifier=1)):
            with self.assertRaises(npc.UnsupportedNpcMove):
                ai.evaluate(context,npc.Tree(node,True))
        with self.assertRaises(npc.UnsupportedNpcMove):
            ai._pool(self.node(target=3),replace(context,allies=(self.unit('dead',health=0),)))


if __name__=='__main__':unittest.main()
