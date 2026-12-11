"""Original immunity applications and effects on actual healing/buff graphs."""
import unittest
from copy import deepcopy
import test_native_healing_runtime as heal_fixture
import test_native_multiple_target_rules as multi_fixture
import test_journey_player_policy as player_fixture
from test_seeded_thermal_ability import configure
from test_journey_combat import allow
import journey_combat as combat
import journey_persistent as persistent

HEAL='featcounter_health_recovery_immunity'
MARKER='basicability_finn_marker_legendary_event'

class NativeImmunityBattleEffectTests(unittest.TestCase):
 def runtime(self,ally=False):
  r=configure(heal_fixture.NativeHealingRuntimeTests().runtime(ally=ally,health=5000),state=1,allow_chance=False)
  for u in r.units.values():u.unit_class=0
  if ally:r.units['b'].health=5000
  return r
 def execute(self,r,owner,ability,target,tier=0):
  allow(r.units[owner],ability,tier,'special' if ability.startswith('special') else 'basic');r.units[owner].cooldowns[ability]=0
  r.execute_seeded_character_ability(owner,ability,tier,target)
 def test_unforced_immunity_marker_uses_native_buff_bypass_without_resistance_draw(self):
  r=multi_fixture.NativeMultipleTargetRuleTests().runtime();configure(r,state=1,allow_chance=True)
  for u in r.units.values():u.categories.add('cannot_evade')
  tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  # An original Journey marker through an isolated original-module phase;
  # this does not claim the entire Finn basic graph is supported.
  r._prepare_native_ability('caster','basicability_fulcrumahsoka',{'references':[{'id':MARKER}]},'x',tape)
  tape.root_effect=('caster',MARKER,0);r._effect(MARKER,'caster','x',[],[],tape)
  self.assertTrue(any(p.id==MARKER for p in r.units['x'].effects))
  self.assertFalse(any(row.get('action')=='native resistance roll' for row in r.trace))
  self.assertFalse(any(row.get('kind')=='resistanceRoll' for row in r.trace))
 def test_immunity_buff_flag_preserves_forced_precedence_instead_of_inferring_from_tags(self):
  for flags,expected in ((set(),True),({'FORCE_DEBUFF'},False),({'FORCE_BUFF'},True),({'FORCE_BUFF','FORCE_DEBUFF'},True)):
   self.assertEqual(persistent.fixed_persistent_is_buff(6,flags),expected)
 def test_actual_healing_immunity_blocks_both_ordinary_healing_and_existing_health_steal(self):
  r=self.runtime();self.execute(r,'a','specialability_visasmarr01','b')
  self.assertEqual(r.units['a'].stat(27),.5)
  self.execute(r,'b','basicability_darthsidious','a')
  self.assertTrue(any(p.kind==6 and 'health_recovery' in p.affected for p in r.units['a'].effects))
  before=r.units['a'].health;healing=r.battle_statistics.unit_stats['a'].healing_dealt
  self.execute(r,'a','basicability_zaalbar','b',5)
  self.assertEqual(r.units['a'].health,before)
  self.assertEqual(r.units['a'].stat(27),.5)
  self.assertEqual(r.battle_statistics.unit_stats['a'].healing_dealt,healing)
  self.assertTrue(any(row.get('action')=='native health steal immune' for row in r.trace))
 def test_anakins_original_basic_can_block_a_buff_and_a_heal_from_one_original_visas_move(self):
  r=self.runtime();self.execute(r,'b','basicability_anakinknight','a')
  self.assertEqual(sum(p.kind==6 for p in r.units['a'].effects),2)
  before=r.units['a'].health
  self.execute(r,'a','specialability_visasmarr01','b')
  self.assertEqual((r.units['a'].health,r.units['a'].stat(27)),(before,0))
  self.assertEqual(r.criteria.effects.get('featcounter_healthsteal_buff',0),0)
  self.assertTrue(any(row.get('action')=='damage' and row['source']=='a' for row in r.trace))
 def test_matching_buff_immunity_excludes_only_that_ally_from_offense_up_attempts(self):
  r=self.runtime(ally=True);self.execute(r,'c','basicability_anakinknight','b')
  self.assertTrue(any('clearable_buff' in p.affected for p in r.units['b'].effects if p.kind==6))
  self.execute(r,'a','specialability_anakinknight01','c')
  self.assertEqual((r.units['a'].stat(6),r.units['b'].stat(6)),(1500,1000))
  self.assertEqual(r.criteria.effects['featcounter_attack_buff'],1)
 def test_original_immunities_expire_and_a_later_original_basic_heals_again(self):
  r=self.runtime();self.execute(r,'b','basicability_anakinknight','a')
  for _ in range(2):r.replay_seeded_lifecycle_checkpoint(25,'a');r.replay_seeded_lifecycle_checkpoint(32,'a')
  self.assertFalse(any(p.kind==6 for p in r.units['a'].effects))
  before=r.units['a'].health;self.execute(r,'a','basicability_zaalbar','b',5)
  self.assertEqual(r.units['a'].health-before,1000)
 def test_player_provider_counts_actual_healing_immunity_attempt_from_sidious_basic(self):
  f=player_fixture.ObjectivePlayerPolicyTests();r=f.runtime('basicability_darthsidious',0)
  choice=f.provider(HEAL)(r,'a',lambda move:None)
  self.assertEqual(choice.ability,'basicability_darthsidious')
  self.assertEqual(r.criteria.effects[HEAL],1)
  self.assertTrue(any('health_recovery' in p.affected for p in r.units['b'].effects if p.kind==6))
  self.assertFalse(r.full_encounter_ready)
 def test_modified_immunity_provenance_still_stops_the_next_graph_atomically(self):
  r=self.runtime();self.execute(r,'b','basicability_anakinknight','a')
  r.units['a'].effects[0].affected.clear()
  allow(r.units['a'],'specialability_visasmarr01',0,'special');r.units['a'].cooldowns['specialability_visasmarr01']=0
  before=deepcopy((r.units,r.criteria,r.trace,r.native_rng.seed,r.battle_statistics))
  with self.assertRaisesRegex(combat.UnsupportedCombat,'immunity tracker provenance'):
   r.execute_seeded_character_ability('a','specialability_visasmarr01',0,'b')
  self.assertEqual((r.units,r.criteria,r.trace,r.native_rng.seed,r.battle_statistics),before)

if __name__=='__main__':unittest.main()
