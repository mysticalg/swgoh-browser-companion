"""Native assist quota/context boundaries; no simulated whole-battle claims."""
import unittest
from test_coliseum_upgrades import setUpModule
from journey_bonus_moves import apply,EffectInstance,UnsupportedBonusMove


class BonusMoves(unittest.TestCase):
    def run_module(self, **changes):
        calls=[];counters={};effect=dict(type=7,additiveAmountDecimal=10000)
        values=dict(instance=EffectInstance(b'a'*16,3),counters=counters,targets=['a','b'],
                    context_scalar=0,chance_failures=set(),enemy_target='enemy',ally_target=None,
                    valid_enemy=lambda _:True,paralyzed=lambda _:False,recently_summoned=lambda _:False,
                    before_move=lambda target:calls.append(('queue',target)),
                    perform_move=lambda actor,enemy,ally:calls.append(('move',actor,enemy,ally)))
        effect.update(changes.pop('effect',{}));values.update(changes)
        return apply(effect,**values),calls,values['counters']

    def test_qualified_target_order_and_callback_before_each_move(self):
        result,calls,counters=self.run_module()
        self.assertEqual(result,{'a':1.0,'b':1.0})
        self.assertEqual(calls,[('queue','a'),('move','a','enemy',None),('queue','b'),('move','b','enemy',None)])
        self.assertEqual(counters,{b'a'*16:2})

    def test_global_context_is_truncated_per_target_and_quota_shared(self):
        result,calls,counters=self.run_module(effect=dict(additiveAmountDecimal=4000,contextMultiplierDecimal=10000),context_scalar=2.4)
        self.assertEqual(result,{'a':1.0,'b':1.0})
        self.assertEqual([row[1] for row in calls if row[0]=='move'],['a','a','b'])
        self.assertEqual(counters[b'a'*16],3)

    def test_chance_failure_consumes_quota_before_next_target(self):
        result,calls,counters=self.run_module(instance=EffectInstance(b'a'*16,1),chance_failures={'a'})
        self.assertEqual(result,{'a':0.0});self.assertEqual(calls,[])
        self.assertEqual(counters[b'a'*16],1)

    def test_paralysis_and_recent_summon_do_not_consume_quota(self):
        for kwargs in (dict(paralyzed=lambda target:target=='a'),dict(recently_summoned=lambda target:target=='a')):
            result,calls,counters=self.run_module(**kwargs)
            self.assertEqual(result,{'b':1.0});self.assertEqual(counters[b'a'*16],1)

    def test_distinct_constructed_instances_do_not_share_definition_quota(self):
        counters={b'b'*16:3}
        result,calls,counters=self.run_module(counters=counters)
        self.assertEqual(counters,{b'a'*16:2,b'b'*16:3})

    def test_missing_or_dead_target_returns_before_amount(self):
        for kwargs in (dict(enemy_target=None),dict(valid_enemy=lambda _:False)):
            result,calls,counters=self.run_module(context_scalar=float('nan'),**kwargs)
            self.assertEqual((result,calls,counters),({},[],{}))

    def test_zero_quota_stops_whole_module(self):
        result,calls,counters=self.run_module(instance=EffectInstance(b'a'*16,0))
        self.assertEqual((result,calls,counters),({},[],{}))

    def test_unknown_instance_or_nonfinite_context_cannot_request_moves(self):
        for kwargs in (dict(instance=EffectInstance(b'a',3)),dict(context_scalar=float('nan')),
                       dict(chance_failures={'unknown'})):
            with self.assertRaises(UnsupportedBonusMove):self.run_module(**kwargs)


if __name__=='__main__':unittest.main()
