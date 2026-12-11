"""Original contextual/conditional dispel graphs and retained target results."""
import unittest
from copy import deepcopy
import test_native_multiple_target_rules as fixture
from test_journey_combat import allow
from test_seeded_thermal_ability import configure
import journey_combat as j
PALP='specialability_emperorpalpatine01'
BASIC='basicability_emperorpalpatine'
DISPEL='specialability_emperorpalpatine01_dispel_shock'
CONDITIONAL='generic_dispel_buffs_all_unavoidable_CE_CF'

class NativeFilteredDispelTests(unittest.TestCase):
 def runtime(self):
  r=fixture.NativeMultipleTargetRuleTests().runtime()
  r.configure_native_blackboards({id:{} for id in r.units},epsilon=2**-149)
  return r
 def execute(self,r,ability,target='x'):
  allow(r.units['caster'],ability,0,'special' if ability.startswith('special') else 'basic')
  r.units['caster'].cooldowns[ability]=0
  start=len(r.trace);r.execute_seeded_character_ability('caster',ability,0,target);return r.trace[start:]
 def shock(self,r):
  self.execute(r,BASIC)
  self.assertIn('shock_debuff',r.units['x'].tags)
 def test_original_palp_basic_then_full_special_replaces_only_shocked_target_with_stun(self):
  r=self.runtime();self.shock(r);trace=self.execute(r,PALP)
  self.assertNotIn('shock_debuff',r.units['x'].tags)
  self.assertIn('specialability_emperorpalpatine01_stun_shock',[p.id for p in r.units['x'].effects])
  row=next(row for row in trace if row.get('effect')==DISPEL and row.get('action')=='native ability module qualified')
  self.assertEqual(row['targets'],['x'])
  self.assertEqual([(row['target'],row['effect']) for row in trace if row.get('action')=='dispelled'],[('x','basicability_emperorpalpatine_shock_BASE')])
  self.assertFalse(r.full_encounter_ready)
 def test_original_special_without_shock_qualifies_no_dispel_targets(self):
  r=self.runtime();trace=self.execute(r,PALP)
  row=next(row for row in trace if row.get('effect')==DISPEL and row.get('action')=='native ability module qualified')
  self.assertEqual(row['targets'],[])
  self.assertFalse(any(row.get('action')=='dispelled' for row in trace))
 def test_failed_shock_stun_does_not_remove_the_existing_shock(self):
  r=self.runtime();self.shock(r)
  # Controlled zero chance exercises a failed retained result; not an altered
  # original ability completion claim.
  effects=dict(r.data['effect']);id='specialability_emperorpalpatine01_stun_shock'
  effects[id]=dict(effects[id],chance=0);r.data=dict(r.data,effect=effects)
  trace=self.execute(r,PALP)
  self.assertIn('shock_debuff',r.units['x'].tags)
  self.assertFalse(any(row.get('action')=='dispelled' for row in trace))
 def test_original_resisted_stun_retains_shock_without_supplying_a_resist_outcome(self):
  r=self.runtime();self.shock(r);configure(r,state=12345679,allow_chance=True)
  r.units['x'].stats['18']=10
  trace=self.execute(r,PALP)
  rolls=[row for row in trace if row.get('action')=='native resistance roll' and row.get('effect')=='specialability_emperorpalpatine01_stun_shock']
  self.assertEqual(len(rolls),1);self.assertTrue(rolls[0]['resisted'])
  self.assertIn('shock_debuff',r.units['x'].tags)
  self.assertFalse(any(row.get('action')=='dispelled' for row in trace))

 def test_native_conditional_dispel_intersects_context_gate_and_associated_target(self):
  r=self.runtime()
  for u in r.units.values():u.force_alignment=2
  self.execute(r,'specialability_anakinknight01')
  # Buff original opponent squad with its actual Anakin graph too.
  a='specialability_anakinknight01';allow(r.units['x'],a,0,'special');r.execute_seeded_character_ability('x',a,0,'caster')
  context=[dict(x=1,y=1)]
  tape=j.SeededAbilityDecisions(r.native_rng,r.trace)
  r._seeded_triggered_child({'id':CONDITIONAL},r.units['caster'],j.Persistent('controlled-parent',set(),source='caster'),None,context,tape,'x')
  self.assertEqual(context[-1],{'x':2})
  self.assertFalse(any('clearable_buff' in p.tags for p in r.units['x'].effects))
  self.assertTrue(any('clearable_buff' in p.tags for p in r.units['y'].effects))
 def test_missing_associated_target_does_not_broaden_conditional_dispel(self):
  r=self.runtime();context=[dict(x=1)]
  tape=j.SeededAbilityDecisions(r.native_rng,r.trace)
  r._seeded_triggered_child({'id':CONDITIONAL},r.units['caster'],j.Persistent('controlled-parent',set(),source='caster'),None,context,tape,None)
  self.assertEqual(context[-1],{})
 def test_bad_retained_result_rolls_back_prior_damage_and_stun(self):
  r=self.runtime();self.shock(r)
  effects=dict(r.data['effect']);effects[DISPEL]=dict(effects[DISPEL],contextIndex=[999]);r.data=dict(r.data,effect=effects)
  allow(r.units['caster'],PALP,0,'special');r.units['caster'].cooldowns[PALP]=0;before=deepcopy((r.units,r.trace,r.native_rng.seed,r.criteria))
  with self.assertRaisesRegex(j.UnsupportedCombat,'context index'):self.execute(r,PALP)
  self.assertEqual((r.units,r.trace,r.native_rng.seed,r.criteria),before)

if __name__=='__main__':unittest.main()
