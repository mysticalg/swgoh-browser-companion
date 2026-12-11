"""Retained native result contexts feed real damage, markers and dispels."""
import unittest
from copy import deepcopy
import test_native_multiple_target_rules as multi_fixture
from test_journey_combat import allow
import journey_combat as combat
from journey_damage import f32

FINN='basicability_finn'
VADER='specialability_vader01'
MORGAN='uniqueability_morganelsbeth02_defense_down_suppression_1turn'

class NativeDamageContextTests(unittest.TestCase):
 def runtime(self):
  r=multi_fixture.NativeMultipleTargetRuleTests().runtime()
  r.configure_native_blackboards({id:{} for id in r.units},epsilon=2**-149)
  return r
 def execute(self,r,ability,tier=0):
  allow(r.units['caster'],ability,tier,'special' if ability.startswith('special') else 'basic');r.units['caster'].cooldowns[ability]=0
  start=len(r.trace);r.execute_seeded_character_ability('caster',ability,tier,'x')
  return r.trace[start:]
 def damage(self,trace):return next(row for row in trace if row.get('action')=='damage')
 def expected(self,r,row,trace,context):
  definition=r.data['effect'][row['effect']]
  # Independent float32 reconstruction of the audited native instruction order.
  coefficient=f32(int(definition['multiplierAmountDecimal'])/10000)
  base=f32(f32(1000*coefficient)+f32(int(definition.get('additiveAmountDecimal') or 0)/10000))
  term=f32(f32(context)*f32(int(definition.get('contextMultiplierDecimal') or 0)/10000))
  value=f32(f32(term+1)*base)
  spread=int(f32(value*f32(int(definition.get('resultVarianceDecimal') or 0)/10000)))
  roll=next(x['roll'] for x in trace if x.get('kind')=='varianceRoll' and x['effect']==row['effect'])
  return f32(value+f32(roll-spread))
 def countable(self,r,id):return sum('countable_debuff' in p.tags for p in r.units[id].effects)
 def test_original_finn_repeated_basics_use_retained_marker_query_then_add_one_marker(self):
  r=self.runtime()
  for count in range(3):
   trace=self.execute(r,FINN);row=self.damage(trace)
   self.assertEqual(row['contextValue'],count)
   self.assertEqual(row['damage'],self.expected(r,row,trace,count))
   self.assertEqual(sum(p.id=='basicability_finn_marker' for p in r.units['x'].effects),count+1)
   self.assertEqual(r.units['x'].blackboard['basicability_finn_write_marker_board'],count)
  self.assertFalse(r.full_encounter_ready)
 def test_original_finn_marker_limit_is_enforced_by_its_real_blackboard_comparison(self):
  r=self.runtime()
  for _ in range(11):trace=self.execute(r,FINN)
  self.assertEqual(sum(p.id=='basicability_finn_marker' for p in r.units['x'].effects),10)
  self.assertEqual(self.damage(trace)['contextValue'],10)
  self.assertEqual(r.units['x'].blackboard['basicability_finn_write_marker_board'],10)
 def test_original_culling_blade_uses_query_not_later_dispel_result(self):
  r=self.runtime();r.units['x'].stats['9']=100
  self.execute(r,'specialability_vader02')
  counted=self.countable(r,'x');other=self.countable(r,'y')
  # Original non-countable companion module through a controlled root phase.
  # This does not claim Morgan Elsbeth's whole unique is supported.
  tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  r._prepare_native_ability('caster','basicability_fulcrumahsoka',{'references':[{'id':MORGAN}]},'x',tape)
  tape.root_effect=('caster',MORGAN,0);r._effect(MORGAN,'caster','x',[],[],tape)
  self.assertTrue(any(p.id==MORGAN for p in r.units['x'].effects))
  self.assertEqual(self.countable(r,'x'),counted)
  removable=sum('clearable_debuff' in p.tags for p in r.units['x'].effects)
  self.assertGreater(removable,counted)
  trace=self.execute(r,VADER);row=self.damage(trace)
  self.assertEqual(row['contextValue'],counted)
  self.assertNotEqual(row['contextValue'],removable)
  self.assertEqual(row['damage'],self.expected(r,row,trace,counted))
  self.assertEqual(self.countable(r,'x'),0)
  self.assertEqual(self.countable(r,'y'),other)
  self.assertFalse(r.full_encounter_ready)
 def test_zero_context_still_executes_original_culling_blade_damage(self):
  r=self.runtime();trace=self.execute(r,VADER);row=self.damage(trace)
  self.assertEqual(row['contextValue'],0)
  self.assertEqual(row['damage'],self.expected(r,row,trace,0))
 def test_percentage_context_replaces_source_damage_and_truncates_maximum_health(self):
  r=self.runtime();self.execute(r,'basicability_gamorreanguard')
  r.units['x'].stats['1']=1000000.75;r.units['caster'].stats['7']=999999
  data=dict(r.data,effect=dict(r.data['effect']),ability=dict(r.data['ability']))
  query='specialability_vader01_count_countable_debuffs'
  effect='controlled-percentage-context'
  data['effect'][effect]=dict(id=effect,type=1,param=['ABILITY_POWER','DAMAGE_HEALTH_PERCENTAGE','NO_COUNTER_ATTACK','NO_HEALTH_STEAL'],damageType=1,multiplierAmountDecimal=5000,contextMultiplierDecimal=1000,target=[dict(unitSelect=2,battleSide=3,healthState=2,battleDeploymentState=2)])
  data['ability']['controlled-context-ability']=dict(abilityType=7,effectReference=[dict(id=query),dict(id=effect)])
  r.data=data;r.scripts.effects=data['effect']
  allow(r.units['caster'],'controlled-context-ability')
  count=self.countable(r,'x');before=r.units['x'].health
  r.execute_seeded_character_ability('caster','controlled-context-ability',-1,'x')
  row=next(row for row in reversed(r.trace) if row.get('action')=='damage')
  self.assertEqual(row['contextValue'],count)
  expected=f32(f32(f32(count)*f32(.1)+f32(.5))*1000000)
  self.assertEqual(row['damage'],expected)
  self.assertEqual(before-r.units['x'].health,int(expected))
 def test_unavailable_context_rolls_back_prior_query_and_dispel(self):
  r=self.runtime();self.execute(r,'specialability_vader02')
  r.data=dict(r.data,effect=dict(r.data['effect']),ability=dict(r.data['ability']))
  id='specialability_vader01_damage_u01';definition=deepcopy(r.data['effect'][id]);definition['contextIndex']=[999];r.data['effect'][id]=definition
  ability=deepcopy(r.data['ability'][VADER]);r.data['ability'][VADER]=ability
  for references in [ability.get('effectReference',[]),*[tier.get('effectReference',[]) for tier in ability.get('tier',[])]]:
   for ref in references:
    if ref['id']==id:ref['contextIndex']=[999]
  allow(r.units['caster'],VADER,0,'special');r.units['caster'].cooldowns[VADER]=0
  before=deepcopy((r.units,r.criteria,r.trace,r.native_rng.seed,r.native_rng.calls))
  with self.assertRaisesRegex(combat.UnsupportedCombat,'context index'):
   r.execute_seeded_character_ability('caster',VADER,0,'x')
  self.assertEqual((r.units,r.criteria,r.trace,r.native_rng.seed,r.native_rng.calls),before)
 def test_unverified_context_max_damage_flag_remains_guarded(self):
  r=self.runtime();effects=dict(r.data['effect']);id='specialability_vader01_damage_u01'
  definition=deepcopy(effects[id]);definition['param'].append('CONTEXT_MAX_MULTIPLIER');effects[id]=definition
  with self.assertRaisesRegex(combat.UnsupportedCombat,'Effect parameters'):
   combat.validate_effect(effects,id)

if __name__=='__main__':unittest.main()
