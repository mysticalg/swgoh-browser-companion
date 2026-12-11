"""Original Sidious crit-triggered DoTs: associate, resistance and lifetime."""
import unittest
import test_native_multiple_target_rules as multi_fixture
import test_journey_player_policy as player_fixture
from test_seeded_thermal_ability import configure
from test_journey_combat import allow
import journey_combat as combat
import journey_persistent as persistent

ABILITY='specialability_darthsidious01'
CHILD='specialability_darthsidious01_dot_SOT02_CF'
HANDLER='specialability_darthsidious01_trigger_crit'
TAG='featcounter_dot_debuff'

class NativeEventFilteredDotTests(unittest.TestCase):
 def runtime(self,seed=12345678,crits=('x',)):
  r=multi_fixture.NativeMultipleTargetRuleTests().runtime();configure(r,state=seed,allow_chance=True)
  for u in r.units.values():u.categories.add('cannot_evade')
  for id in ('x','y','z'):r.units[id].stats['35']=-5000 if id in crits else 10000
  allow(r.units['caster'],ABILITY,0,'special');r.units['caster'].cooldowns[ABILITY]=0
  return r
 def execute(self,r):r.execute_seeded_character_ability('caster',ABILITY,0,'z')
 def holders(self,r):return [u.id for u in r.units.values() if any(p.id==CHILD for p in u.effects)]
 def rolls(self,r):return [row for row in r.trace if row.get('action')=='native resistance roll' and row.get('effect')==CHILD]
 def module(self,r,associate):
  tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  # Isolated original module fixture, not an invented critical-hit event.
  r._prepare_native_ability('caster','basicability_fulcrumahsoka',{'references':[{'id':CHILD}]},'z',tape)
  tape.root_effect=('caster',CHILD,0)
  r._effect(CHILD,'caster','z',[],[],tape,condition_target=associate)
 def test_full_graph_adds_conditional_dot_only_to_the_actual_critical_victim(self):
  r=self.runtime();self.execute(r)
  self.assertEqual([(row['target'],row['critical']) for row in r.trace if row.get('action')=='damage'],[('x',True),('y',False),('z',False)])
  self.assertEqual(self.holders(r),['x']) # Selected/UI target was z.
  self.assertEqual(r.criteria.effects[TAG],4)
  self.assertEqual([row['target'] for row in self.rolls(r)],['x'])
  self.assertFalse(r.full_encounter_ready)
 def test_no_crit_adds_no_conditional_attempt_or_resistance_draw(self):
  r=self.runtime(crits=());self.execute(r)
  self.assertEqual(r.criteria.effects[TAG],3)
  self.assertEqual(self.holders(r),[]);self.assertEqual(self.rolls(r),[])
 def test_three_distinct_crit_events_reset_the_handler_between_victims(self):
  r=self.runtime(crits=('x','y','z'));self.execute(r)
  self.assertEqual(r.criteria.effects[TAG],6)
  self.assertEqual([row['target'] for row in self.rolls(r)],['x','y','z'])
  self.assertTrue(all(row['critical'] for row in r.trace if row.get('action')=='damage'))
 def test_resisted_conditional_dot_is_one_attempt_without_fake_application(self):
  r=self.runtime(seed=1);self.execute(r)
  self.assertEqual(r.criteria.effects[TAG],4)
  self.assertEqual(self.holders(r),[])
  self.assertEqual([(row['target'],row['resisted']) for row in self.rolls(r)],[('x',True)])
 def test_missing_associate_is_not_replaced_by_the_ui_selected_enemy(self):
  r=self.runtime();self.module(r,None)
  self.assertEqual(r.criteria.effects.get(TAG,0),0)
  self.assertEqual(self.holders(r),[]);self.assertEqual(self.rolls(r),[])
 def test_associate_cannot_bypass_opposing_side_or_living_target_rules(self):
  for associate in ('ally1','x'):
   r=self.runtime()
   if associate=='x':r.units['x'].health=0;r.units['x'].alive=False
   self.module(r,associate)
   self.assertEqual(r.criteria.effects.get(TAG,0),0)
   self.assertEqual(self.holders(r),[]);self.assertEqual(self.rolls(r),[])
 def test_original_periodic_children_damage_only_their_holder_then_expire(self):
  r=self.runtime();self.execute(r);other=r.units['y'].health;before=r.units['x'].health
  r.replay_seeded_lifecycle_checkpoint(25,'x')
  self.assertLess(r.units['x'].health,before);self.assertEqual(self.holders(r),['x'])
  r.replay_seeded_lifecycle_checkpoint(25,'x');self.assertEqual(self.holders(r),[])
  after=r.units['x'].health;r.replay_seeded_lifecycle_checkpoint(25,'x')
  self.assertEqual(r.units['x'].health,after);self.assertEqual(r.units['y'].health,other)
  self.assertEqual(r.criteria.effects[TAG],4)
 def test_end_of_round_expires_crit_handler_before_a_later_original_basic(self):
  r=self.runtime();self.execute(r)
  self.assertTrue(any(p.id==HANDLER for p in r.units['caster'].effects))
  r.replay_seeded_lifecycle_checkpoint(2)
  self.assertFalse(any(p.id==HANDLER for p in r.units['caster'].effects))
  allow(r.units['caster'],'basicability_zaalbar',5)
  r.execute_seeded_character_ability('caster','basicability_zaalbar',5,'x')
  self.assertEqual(r.criteria.effects[TAG],4)
 def test_player_provider_executes_the_original_graph_without_promising_triggered_children(self):
  f=player_fixture.ObjectivePlayerPolicyTests();r=f.runtime(ABILITY,0)
  choice=f.choose(r,TAG);self.assertEqual(choice.potential,(1,))
  f.provider(TAG)(r,'a',lambda move:None)
  self.assertEqual(r.criteria.effects[TAG],1)
  self.assertFalse(r.full_encounter_ready)
 def test_fixed_persistent_buff_flag_has_native_forced_precedence(self):
  for kind in (3,4,9):
   for flags,expected in ((set(),False),({'FORCE_DEBUFF'},False),({'FORCE_BUFF'},True),({'FORCE_BUFF','FORCE_DEBUFF'},True)):
    self.assertEqual(persistent.fixed_persistent_is_buff(kind,flags),expected)
  for kind in (1,6,8,18,20,3.0):
   with self.assertRaises(ValueError):persistent.fixed_persistent_is_buff(kind,set())

if __name__=='__main__':unittest.main()
