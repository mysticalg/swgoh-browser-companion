"""Original resistible turn-meter graphs, native RNG and callback ordering."""
import unittest
from copy import deepcopy
import test_seeded_random_effects as fixture
from test_seeded_thermal_ability import configure
from test_journey_combat import allow
import journey_combat as j
import journey_results as results
import journey_death_callbacks as death
DELAY='specialability_clonesergeantphasei_reduce_speed'
ABILITY='specialability_clonesergeantphasei01'

class NativeResistibleRecoveryTests(unittest.TestCase):
 def runtime(self,tenacity=0):
  r=configure(fixture.SeededRandomEffectTests().runtime())
  r.configure_native_targeting({side:[dict(id=u.id,slot=i,role=1) for i,u in enumerate(x for x in r.units.values() if x.side==side)] for side in ('player','opponent')},dict(player=4,opponent=0))
  r.configure_native_headless_death_callbacks(death.CallbackMode(1,'BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule',1,'NoOpBattleView','HeadlessUnitComponent','GameObjectHeadless'),{id:dict(summoned=False,transformed=False,active=True) for id in r.units})
  r.configure_native_battle_statistics({id:results.StatisticsUnit(id,id,0 if u.side=='player' else 1,tuple(u.categories)) for id,u in r.units.items()},original_basic_ids={id:'basicability_zaalbar' for id in r.units})
  r.configure_native_blackboards({id:{} for id in r.units},epsilon=2**-149)
  for id in ('x','y','z'):r.units[id].stats['18']=tenacity;r.units[id].speed_fill=750
  return r
 def child(self,r,id=DELAY,owner='caster'):
  context=[];tape=j.SeededAbilityDecisions(r.native_rng,r.trace)
  r._seeded_triggered_child({'id':id},r.units[owner],j.Persistent('controlled-parent',set(),source=owner),None,context,tape,None)
  return context
 def execute(self,r,ability=ABILITY):
  allow(r.units['caster'],ability,0,'special');r.execute_seeded_character_ability('caster',ability,0,'x')
 def test_original_aoe_damage_then_resistible_meter_removal(self):
  r=self.runtime();self.execute(r)
  rolls=[x for x in r.trace if x.get('action')=='native recovery resistance roll']
  self.assertTrue(rolls)
  removed=sum(750-r.units[id].speed_fill for id in ('x','y','z'))
  self.assertGreater(removed,0);self.assertEqual(r.move_statistics.turn_meter_removed,removed)
  self.assertTrue(any(r.units[id].health<1000000 for id in ('x','y','z'))) # Native evasion can skip damage.
  self.assertFalse(r.full_encounter_ready)
 def test_native_resist_returns_zero_and_emits_both_directed_conditions(self):
  r=self.runtime(tenacity=10);context=self.child(r)
  self.assertEqual(context,[dict(x=0,y=0,z=0)])
  self.assertTrue(all(r.units[id].speed_fill==750 for id in ('x','y','z')))
  self.assertEqual(r.move_statistics.turn_meter_removed,0)
  self.assertFalse(any('RECENT_RECOVER_VALUE' in r.units[id].blackboard for id in ('x','y','z')))
  rows=[(x['event'],x['recipient']) for x in r.trace if x.get('event') in (33,34)]
  self.assertEqual(rows,[(33,'x'),(34,'caster'),(33,'y'),(34,'caster'),(33,'z'),(34,'caster')])
  self.assertFalse(any(x.get('event') in (66,69) for x in r.trace))
 def test_chance_failure_does_not_draw_resistance_or_notify_resist(self):
  r=self.runtime(10);es=dict(r.data['effect']);es[DELAY]=dict(es[DELAY],chance=0);r.data=dict(r.data,effect=es)
  self.child(r)
  self.assertFalse(any(x.get('kind')=='resistanceRoll' for x in r.trace))
  self.assertFalse(any(x.get('event') in (33,34,66,69) for x in r.trace))
 def test_original_self_quicken_bypasses_resistance_after_chance_pass(self):
  r=self.runtime(10);r.units['caster'].stats['18']=10
  # Choose a fixed RNG state whose real module/chance rolls pass25%.
  r.configure_native_random_state(12345679)
  self.child(r,'basicability_admiralackbar_quicken_BASE')
  self.assertEqual(r.units['caster'].speed_fill,300)
  self.assertFalse(any(x.get('kind')=='resistanceRoll' for x in r.trace))
 def test_positive_hostile_recovery_is_not_misclassified_as_a_buff(self):
  r=self.runtime(10);es=dict(r.data['effect']);es[DELAY]=dict(es[DELAY],multiplierAmountDecimal=3000);r.data=dict(r.data,effect=es)
  self.assertEqual(self.child(r),[dict(x=0,y=0,z=0)])
  self.assertEqual(sum(row.get('kind')=='resistanceRoll' for row in r.trace),3)
  self.assertTrue(all(r.units[id].speed_fill==750 for id in ('x','y','z')))
 def test_unresistable_flag_bypasses_draw_and_removes_meter(self):
  r=self.runtime(10);es=dict(r.data['effect']);es[DELAY]=dict(es[DELAY],param=['SPEED_FILL','UNRESISTABLE']);r.data=dict(r.data,effect=es)
  self.assertEqual(self.child(r),[dict(x=-300,y=-300,z=-300)])
  self.assertEqual(r.move_statistics.turn_meter_removed,900)
  self.assertFalse(any(row.get('kind')=='resistanceRoll' for row in r.trace))

 def test_original_unresistable_reaper_module_admitted_but_ship_target_is_not_invented(self):
  r=self.runtime();id='uniqueability_tiereaper01_capship_delay_reaperdeath_BASE'
  j.validate_effect(r.data['effect'],id)
  # No ship fixtures: validation alone is not a completed Reaper unique.
  self.assertFalse(r.full_encounter_ready)
 def test_missing_required_stats_rolls_back_whole_original_ability(self):
  r=self.runtime();r.move_statistics=None;allow(r.units['caster'],ABILITY,0,'special')
  before=deepcopy((r.units,r.native_rng.seed,r.trace,r.criteria))
  with self.assertRaisesRegex(j.UnsupportedCombat,'initialized statistics'):r.execute_seeded_character_ability('caster',ABILITY,0,'x')
  self.assertEqual((r.units,r.native_rng.seed,r.trace,r.criteria),before)

if __name__=='__main__':unittest.main()
