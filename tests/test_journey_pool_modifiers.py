"""Source-backed pool changes; ordinary Python tests, no native invocation."""
import sys, unittest
from types import SimpleNamespace as S
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_pool_modifiers as pools
from journey_final_state import health_percent


class PoolModifierTests(unittest.TestCase):
    def test_increase_restores_same_health_percentage_with_native_rounding(self):
        self.assertEqual(pools.health_request(100, health_percent(100,105,105),105),5)
        self.assertEqual(pools.health_request(50,health_percent(50,105,105),105),2)
        self.assertEqual(pools.health_request(100,75,2),0)  # 0.5 -> even0
        self.assertEqual(pools.health_request(100,25,2),2)  # 1.5 -> even2

    def test_upper_limit_and_decrease(self):
        ratio=pools.upper_limit_ratio(10,105)
        self.assertEqual(pools.health_request(100,0,105,limit_ratio=ratio),10)
        self.assertEqual(pools.health_request(50,60,90),0)
        self.assertEqual(pools.upper_limit_ratio(None,105),1)

    def test_shield_delta_uses_maximum_not_current_pool(self):
        self.assertEqual(pools.shield_delta(120,130.9,5),15)
        self.assertEqual(pools.shield_delta(120,110.9,5),-5)

    def hooks(self, unit, events):
        return pools.PoolHooks(lambda u:health_percent(u.health,u.maximum,u.maximum),
            lambda u,stat:u.maximum if stat==1 else u.shield_max,
            lambda u:0,lambda u,maximum:None,
            lambda u,tracker,request:events.append(('heal',tracker.id,request)),
            lambda u,tracker,delta:events.append(('shield',tracker.id,delta)))

    def test_snapshot_before_mutation_but_resolution_after_real_callbacks(self):
        unit=S(health=100,maximum=100,shield_max=50);events=[];hooks=self.hooks(unit,events)
        before=pools.snapshot(unit,hooks)
        unit.maximum=105 # actual installed passive
        unit.health=90 # preceding real tag reaction must be visible
        expected=pools.health_request(100,health_percent(90,105,105),105)
        self.assertEqual(pools.resolve_modified_pool(unit,S(kind=8,stat=1,id='passive'),before,hooks=hooks),expected)
        self.assertEqual(events,[('heal','passive',15)])

    def test_zero_health_request_still_calls_real_heal_boundary(self):
        unit=S(health=100,maximum=100,shield_max=50);events=[];hooks=self.hooks(unit,events)
        before=pools.snapshot(unit,hooks)
        pools.resolve_modified_pool(unit,S(kind=8,stat=1,id='zero'),before,hooks=hooks)
        self.assertEqual(events,[('heal','zero',0)])

    def test_non_pool_modifiers_no_mutation_and_mastery_guards(self):
        unit=S(health=100,maximum=100,shield_max=50);events=[];hooks=self.hooks(unit,events)
        before=pools.snapshot(unit,hooks)
        for kind,stat in ((6,1),(8,6)):
            self.assertIsNone(pools.resolve_modified_pool(unit,S(kind=kind,stat=stat),before,hooks=hooks))
        with self.assertRaises(pools.UnsupportedPoolModifier):
            pools.resolve_modified_pool(unit,S(kind=8,stat=61),before,hooks=hooks)
        self.assertFalse(events)


if __name__=='__main__':unittest.main()
