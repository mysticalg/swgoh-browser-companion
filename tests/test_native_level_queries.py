"""Original relic/Era query modules with explicit native unit values."""
import unittest
from copy import deepcopy
import test_native_unit_values as fixture
import test_journey_input_unlocks as inputs
import journey_combat as j
import journey_unit_values as values
from journey_damage import f32
from journey_runtime_state import input_summary

class NativeLevelQueryTests(unittest.TestCase):
 def runtime(self):return fixture.NativeUnitValueTests().runtime()
 def query(self,r,id,context=None):return fixture.NativeUnitValueTests().query(r,id,context)
 def test_native_relic_byte_mapping_keeps_locked_distinct_from_unlocked_zero(self):
  for raw in range(256):self.assertEqual(values.relic_level(raw),raw-1 if 1<=raw<=51 else -1)
  for raw in (None,True,-1,256):
   with self.assertRaises(ValueError):values.relic_level(raw)
 def test_original_self_relic_query_uses_native_enum_not_protocol_tier(self):
  r=self.runtime()
  for raw,expected in ((0,-1),(1,0),(2,1),(10,9),(51,50),(255,-1)):
   r.units['caster'].native_relic_tier=raw
   self.assertEqual(self.query(r,'generic_query_relic_level_self'),{'caster':expected})
 def test_original_ally_query_preserves_each_units_actual_level(self):
  r=self.runtime()
  for id,raw in (('caster',10),('ally1',0),('ally2',1)):r.units[id].native_relic_tier=raw
  self.assertEqual(self.query(r,'generic_query_relic_level_ally_all'),dict(caster=9,ally1=-1,ally2=0))
 def test_original_era_query_reads_signed_native_field_and_rounds_to_single(self):
  r=self.runtime()
  for level in (0,1,85,16777217,-1,2147483647,-2147483648):
   r.units['caster'].native_era_level=level
   self.assertEqual(self.query(r,'generic_query_era_level_self'),{'caster':f32(level)})
 def test_zero_context_gate_skips_missing_era_input_but_nonzero_requires_capture(self):
  r=self.runtime();id='generic_query_era_level_self_CE'
  self.assertEqual(self.query(r,id,[{'caster':0}]),{})
  with self.assertRaises(ValueError):self.query(r,id,[{'caster':1}])
  self.assertIsNone(r.units['caster'].native_era_level)
 def test_actual_owned_input_adapter_retains_relic_enum_and_leaves_era_unknown(self):
  source=inputs.NativeInputUnlockTests();state,initial=source.inputs()
  r=j.from_native_inputs(state,initial,j.catalogue());u=r.units['owned']
  self.assertEqual(u.native_relic_tier,0);self.assertEqual(values.query(u,{'RELIC_LEVEL'}),-1)
  self.assertIsNone(u.native_era_level)
  summary=input_summary(r);self.assertGreaterEqual(summary['nativeRelicTierCount'],1)
  self.assertEqual(summary['nativeEraLevelCount'],0)
  self.assertFalse(summary['fullCombatReady'])
 def test_unknown_ally_level_rolls_back_earlier_queries_and_rng(self):
  r=self.runtime();r.units['caster'].native_relic_tier=10;r.units['ally1'].native_relic_tier=1
  # Original ally query through a controlled ability wrapper supplies a public
  # atomic execution boundary; it is not a claimed original encounter clear.
  a='controlled-level-query';r.data=dict(r.data,ability=dict(r.data['ability'],**{a:dict(abilityType=7,effectReference=[dict(id='generic_query_relic_level_ally_all')])}))
  r.units['caster'].abilities[a]=dict(tier=-1,kind='basic')
  before=deepcopy((r.units,r.trace,r.criteria,r.native_rng.seed))
  with self.assertRaisesRegex(j.UnsupportedCombat,'relic-tier'):r.execute_seeded_character_ability('caster',a,-1,'x')
  self.assertEqual((r.units,r.trace,r.criteria,r.native_rng.seed),before)
 def test_level_modes_and_pool_selectors_cannot_be_combined(self):
  r=self.runtime();base=r.data['effect']['generic_query_relic_level_self']
  for params in (['RELIC_LEVEL','ERA_LEVEL'],['RELIC_LEVEL','CURRENT_NUMERICAL'],['ERA_LEVEL','HEALTH','CURRENT_PERCENTAGE']):
   with self.assertRaises(j.UnsupportedCombat):j.validate_effect({'bad':dict(base,param=params)},'bad')

if __name__=='__main__':unittest.main()
