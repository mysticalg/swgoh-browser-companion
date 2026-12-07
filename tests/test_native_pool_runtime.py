"""Real pool modifier callbacks and baseline Zam unique, no account calls."""
import sys, unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import test_native_healing_runtime as healing
from test_journey_combat import allow


class NativePoolRuntimeTests(unittest.TestCase):
    def runtime(self, kind=j.CombatRuntime, *, health=50, ally=False):
        r=healing.NativeHealingRuntimeTests().runtime(kind, maximum=100, health=health, ally=ally)
        r.units['a'].stats['28']=100;r.units['a'].protection=20
        return r

    def fixture(self,r,param='MAX_HEALTH',multiplier=5000):
        effect=dict(id='native-pool-modifier',type=8,param=[param],applyType=1,
            multiplierAmountDecimal=multiplier,descriptiveTag=[dict(tag='native-pool-tag')],
            target=[dict(unitSelect=4,battleSide=2,healthState=2,battleDeploymentState=2)])
        data=dict(r.data,effect=dict(r.data['effect'],**{effect['id']:effect}),
            ability=dict(r.data['ability'],**{'native-pool-ability':dict(abilityType=7,effectReference=[dict(id=effect['id'])])}))
        r.data=data;r.scripts.effects=data['effect'];allow(r.units['a'],'native-pool-ability')

    def test_health_maximum_increase_preserves_percentage_without_healing_statistics(self):
        r=self.runtime();self.fixture(r);r.execute('a','native-pool-ability')
        self.assertEqual((r.units['a'].stat(1),r.units['a'].health),(150,75))
        self.assertEqual(r.battle_statistics.unit_stats,{})
        # ResolveModifiedHealth invokes ApplyHeal with resolve=false. The
        # health RECENT_RECOVER_VALUE write is inside that guarded branch.
        self.assertNotIn('RECENT_RECOVER_VALUE',r.units['a'].blackboard_sources)
        self.assertFalse(r.full_encounter_ready)

    def test_pool_resolution_follows_all_real_tag_callbacks_and_reads_changed_health(self):
        class Observe(j.CombatRuntime):
            def _emit(self,event,recipient=None,*args,**kwargs):
                if event==50 and args and args[0]=='native-pool-tag':
                    self.trace.append(dict(observedPoolPhase='tag',health=self.units[recipient].health,maximum=self.units[recipient].stat(1)))
                    self.units[recipient].health-=10
                return super()._emit(event,recipient,*args,**kwargs)
        r=self.runtime(Observe);self.fixture(r);r.execute('a','native-pool-ability')
        tag=next(i for i,row in enumerate(r.trace) if row.get('observedPoolPhase')=='tag')
        resolved=next(i for i,row in enumerate(r.trace) if row.get('action')=='native stat pool adjusted')
        self.assertLess(tag,resolved);self.assertEqual(r.units['a'].health,75)
        self.assertEqual(r.trace[resolved]['requested'],35)

    def test_removing_health_modifier_clamps_current_hp_even_when_request_is_zero(self):
        r=self.runtime(health=100);self.fixture(r);r.execute('a','native-pool-ability')
        self.assertEqual(r.units['a'].health,150)
        u=r.units['a'];tracker=next(p for p in u.effects if p.id=='native-pool-modifier')
        r._remove_persistent(u,tracker)
        self.assertEqual((u.stat(1),u.health),(100,100))
        self.assertEqual(r.trace[-1]['requested'],0)

    def test_shield_add_remove_preserves_absolute_missing_protection(self):
        r=self.runtime();self.fixture(r,'MAX_SHIELD');r.execute('a','native-pool-ability')
        self.assertEqual((r.units['a'].stat(28),r.units['a'].protection),(150,70))
        u=r.units['a'];r._remove_persistent(u,next(p for p in u.effects if p.id=='native-pool-modifier'))
        self.assertEqual((u.stat(28),u.protection),(100,20))
        self.assertEqual(r.battle_statistics.unit_stats,{})

    def test_missing_real_healing_profile_is_transactional(self):
        r=self.runtime();self.fixture(r);r.native_heal_mode=None
        before=deepcopy((r.units,r.trace,r.criteria))
        with self.assertRaisesRegex(j.UnsupportedCombat,'healing profile'):r.execute('a','native-pool-ability')
        self.assertEqual((r.units,r.trace,r.criteria),before)

    def test_late_real_reaction_failure_rolls_back_pool_and_effect(self):
        class Fail(j.CombatRuntime):
            def _emit(self,event,recipient=None,*args,**kwargs):
                if event==27:raise j.UnsupportedCombat('actual health-change reaction is unsupported')
                return super()._emit(event,recipient,*args,**kwargs)
        r=self.runtime(Fail);self.fixture(r);before=deepcopy((r.units,r.trace,r.criteria,r.battle_statistics))
        with self.assertRaisesRegex(j.UnsupportedCombat,'actual health-change'):r.execute('a','native-pool-ability')
        self.assertEqual((r.units,r.trace,r.criteria,r.battle_statistics),before)

    def test_actual_baseline_zam_unique_installs_offense_and_pool_graphs(self):
        r=self.runtime(health=100,ally=True);zam=r.units['a']
        zam.categories=set(r.data['unit']['ZAMWESELL:FOUR_STAR']['categories'])
        # The unmodified unique grants max health per Scoundrel healer/support.
        # Zam is an attacker and cannot satisfy that query by herself.
        r.units['b'].categories.update(('profession_scoundrel','role_support'))
        allow(zam,'uniqueability_zamwesell01',0,'unique')
        r.initialize_passives()
        self.assertIn(('a','uniqueability_zamwesell01'),r.opening_applied)
        self.assertEqual((r.units['a'].stat(1),r.units['a'].health),(105,105))
        self.assertEqual(r.battle_statistics.unit_stats,{})
        self.assertFalse(r.full_encounter_ready)

    def test_baseline_zam_without_support_scoundrels_does_not_gain_max_health(self):
        r=self.runtime(health=100);zam=r.units['a']
        zam.categories=set(r.data['unit']['ZAMWESELL:FOUR_STAR']['categories'])
        allow(zam,'uniqueability_zamwesell01',0,'unique')
        r.initialize_passives()
        self.assertEqual((r.units['a'].stat(1),r.units['a'].health),(100,100))

    def test_maximum_health_change_preserves_existing_bonus_grant_amount(self):
        r=healing.NativeHealingRuntimeTests().bonus_runtime()
        self.fixture(r);r.execute('a','native-pool-ability')
        self.assertEqual((r.units['a'].stat(1),r.units['a'].health),(15000,1500))
        self.assertEqual(j.shields.UnitShieldPool(r.units['a']).bonus,1000)
        self.assertEqual(j.shields.UnitShieldPool(r.units['a']).maximum_bonus,1000)

    def test_shield_maximum_removal_routes_loss_through_bonus_pool_first(self):
        r=healing.NativeHealingRuntimeTests().bonus_runtime()
        r.update_health(r.units['a'],0,-400)
        self.fixture(r,'MAX_SHIELD');r.execute('a','native-pool-ability')
        self.assertEqual((r.units['a'].stat(28),r.units['a'].protection),(1500,550))
        self.assertEqual(j.shields.UnitShieldPool(r.units['a']).bonus,600)
        u=r.units['a'];r._remove_persistent(u,next(p for p in u.effects if p.id=='native-pool-modifier'))
        self.assertEqual((u.stat(28),u.protection),(1000,550))
        self.assertEqual(j.shields.UnitShieldPool(u).bonus,100)


if __name__=='__main__':unittest.main()
