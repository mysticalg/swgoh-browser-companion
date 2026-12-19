"""Static-source model regressions; no executable native code or server calls."""
import sys, unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_npc_moves as npc
import journey_rng as rng

class NativeNpcDefaultTests(unittest.TestCase):
    def unit(self,id,**kw):
        values=dict(id=id,health=50,fled=False,unit_class=0,hp_percent=50)
        values.update(kw); return SimpleNamespace(**values)
    def ability(self,id,**kw):
        values=dict(context_id='ctx-'+id,definition_id=id,tags=('untagged',),cooldown=0,
            has_been_granted=True,ultimate_thresholds=(),ultimate_charge=0,is_ultimate=False,
            blocking_effect_active=False,ally_rule=None,preferred_ally_rules=(),
            require_ally_targets=False,preferred_enemy_rules=(),require_enemy_preferred_targets=False)
        values.update(kw); return npc.Ability(**values)
    def context(self,**kw):
        owner=self.unit('self');enemy=self.unit('enemy')
        values=dict(self_unit=owner,actor=npc.ActorEligibility(100,False,False,False,0,1),
            primary=self.ability('basic'),specials=(),enemy_options=(enemy,),enemies=(enemy,),
            allies=(owner,),forced_ability_ids=(),forced_refresh_completed=True,chance=100)
        values.update(kw); return npc.build_context(**values)
    def hooks(self,**kw):
        values=dict(rule_exists=lambda id:False,evaluate_rule=lambda *args:(),
            current_health=lambda u:u.health,health_percent=lambda u:u.hp_percent)
        values.update(kw);return npc.Hooks(**values)
    def node(self,**kw):
        values=dict(type=2,target=0,exclude_self=False,chance=0,negate=False,modifier=0,param=0,
            success=npc.Result(False,None,'priority',0),failure=npc.Result(True,None,None,0))
        values.update(kw);return npc.Node(**values)
    def tree(self):
        return npc.default_provider_tree(npc.DATA_VERSION,constants=npc.default_provider_constants(npc.DATA_VERSION))
    def test_source_order_twenty_nodes_and_actual_basic_fallback(self):
        tree=self.tree();self.assertFalse(tree.should_evaluate_basic);tags=[];node=tree.root
        while node is not None:
            tags.append(node.success.ability_tag);self.assertEqual((node.chance,node.negate),(0.0,False))
            if node.failure.select_basic:
                self.assertEqual(node.success.ability_tag,'default_special');break
            node=node.failure.next_node
        self.assertEqual(tags,[row[0] for row in npc.DEFAULT_PROVIDER_ROWS]);self.assertEqual(len(tags),20)
        with self.assertRaises(npc.UnsupportedNpcMove):npc.default_provider_tree(npc.DATA_VERSION,constants={})
    def test_priority_count_tag_forwards_real_decision_pool(self):
        special=self.ability('special',tags=('priority',));context=self.context(specials=(special,))
        ai=npc.NativeAI(rng.JavaRandom(3),self.hooks());choice=ai.evaluate(context,self.tree())
        self.assertIs(choice.ability,special);self.assertEqual(ai.random.calls,4)
        self.assertEqual(choice.enemy_targets,(context.self_unit,))
    def test_all_nodes_native_fallback_and_exact_chance_draw_count(self):
        special=self.ability('untagged');context=self.context(specials=(special,));seen=[]
        ai=npc.NativeAI(rng.JavaRandom(3),self.hooks(
            persistent_effect_active=lambda u,tag:(seen.append(tag) or False),
            reinforce_available=lambda ctx:False,summon_available=lambda ctx:False))
        self.assertIs(ai.evaluate(context,self.tree()).ability,context.primary)
        self.assertEqual(ai.random.calls,40)
        self.assertEqual(seen,['target_lock','clearable_debuff','clearable_debuff','clearable_buff'])
    def test_dead_ally_pool_uses_summon_cell_exclusion_even_when_fled(self):
        dead=self.unit('dead',health=0,summoned=False,transformed=False,cell_index=1)
        fled=self.unit('fled',health=-1,fled=True,summoned=False,transformed=False,cell_index=2)
        summon=self.unit('summon',health=0,summoned=True,transformed=False,cell_index=1)
        transformed=self.unit('transformed',summoned=True,transformed=True,cell_index=2)
        ai=npc.NativeAI(rng.JavaRandom(3),self.hooks());context=self.context(allies=(dead,fled,summon,transformed))
        self.assertEqual(ai._pool(self.node(target=3),context),(fled,))
        self.assertEqual(ai._pool(self.node(target=3),self.context()),())
    def test_median_sorts_targets_and_even_float32_threshold(self):
        a=self.unit('a',hp_percent=80);b=self.unit('b',hp_percent=10)
        c=self.unit('c',hp_percent=40);d=self.unit('d',hp_percent=60)
        context=self.context(allies=(a,b,c,d));ai=npc.NativeAI(rng.JavaRandom(3),self.hooks())
        self.assertEqual(ai._condition(self.node(type=1,target=1,param=51,modifier=2),context,True),
            (True,(b,c,d,a)))
        self.assertEqual(ai._condition(self.node(type=1,target=1,param=50,modifier=2),context,True),(False,()))
    def test_persistent_tag_module_ignores_modifier_and_missing_availability_guards(self):
        context=self.context();ai=npc.NativeAI(rng.JavaRandom(3),self.hooks(
            persistent_effect_active=lambda u,tag:tag=='target_lock'))
        self.assertEqual(ai._condition(self.node(type=3,target=2,param='target_lock',modifier=1),context,True),
            (True,context.enemy_options))
        for kind in (5,8):
            with self.assertRaises(npc.UnsupportedNpcMove):ai._condition(self.node(type=kind),context,True)

if __name__=='__main__':unittest.main()
