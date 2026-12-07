"""Source-backed damage kill checkpoints, not automatic encounter clears."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
from test_journey_combat import unit,allow,hit

DAMAGE='basicability_zaalbar_damage_u06'
BASIC='basicability_zaalbar'
SIDIOUS='uniqueability_darthsidious01_heal_handler_BASE'

class NativeDeathTests(unittest.TestCase):
 def runtime(self,player=True,**stats):
  a=unit('a','player' if player else 'opponent',**stats)
  b=unit('b','opponent' if player else 'player',health=1000)
  allow(a,BASIC,5);allow(b,BASIC,5)
  return j.CombatRuntime([a,b])
 def lethal(self,r):return r.execute('a',BASIC,5,'b',[hit(DAMAGE,'b')])
 def handlers(self,r,rows):
  data=dict(r.data,effect=dict(r.data['effect']))
  for owner,key,event,value,priority in rows:
   data['effect'][key]=dict(id=key,type=9,target=[dict(unitSelect=4,battleSide=2,healthState=1,battleDeploymentState=1)],triggerCondition=[dict(conditionType=event,conditionValue=value,priority=priority)],effectReference=[dict(id='observe')])
  data['effect']['observe']=dict(id='observe',type=11,target=[dict(unitSelect=4,battleSide=2,healthState=1,battleDeploymentState=1)])
  r.data=data;r.scripts.effects=data['effect']
  for owner,key,*_ in rows:r.install_script(dict(effectRefs=[key]),owner)
 def test_lethal_native_basic_latches_killer_and_credits_inline_before_death_finish(self):
  r=self.runtime();self.lethal(r)
  self.assertEqual(r.criteria.unit_kills,{'a':1})
  self.assertEqual((r.deaths['b'].killer,r.deaths['b'].effect),('a',DAMAGE))
  self.assertIn('physical_damage',r.deaths['b'].tags)
  events=[t['event'] for t in r.trace if 'event' in t]
  self.assertLess(events.index(58),events.index(17));self.assertLess(events.index(17),events.index(13))
  self.assertNotIn(21,events);self.assertNotIn(19,events);self.assertNotIn(20,events)
  self.assertFalse(r.deaths['b'].conditions_replayed)
  self.assertFalse(r.criteria.snapshot()['killCreditsReady']);self.assertFalse(r.full_encounter_ready)
 def test_native_on_kill_handler_runs_during_damage_before_death_conditions(self):
  r=self.runtime(**{'28':2000});r.units['a'].protection=50
  r.install_script(dict(effectRefs=['uniqueability_bobafett_kill_trigger']),'a')
  self.lethal(r)
  self.assertEqual(r.units['a'].protection,2000)
  self.assertFalse(r.deaths['b'].conditions_replayed)
  trigger=next(i for i,t in enumerate(r.trace) if t.get('effect')=='uniqueability_bobafett_kill_trigger' and t.get('action')=='triggered')
  credit=next(i for i,t in enumerate(r.trace) if t.get('action')=='kill callback')
  self.assertLess(trigger,credit)
 def test_nonlethal_no_kill_limit_and_missed_damage_do_not_make_kill_credit(self):
  for mode in ('nonlethal','no-kill','miss'):
   r=self.runtime();decisions=[hit(DAMAGE,'b')]
   if mode=='nonlethal':r.units['b'].health=10000
   elif mode=='miss':decisions=[dict(effect=DAMAGE,target='b',hit=False)]
   else:
    data=dict(r.data,effect=dict(r.data['effect']));effect=deepcopy(data['effect'][DAMAGE]);effect['param'].append('NO_KILL');data['effect'][DAMAGE]=effect;r.data=data;r.scripts.effects=data['effect']
   r.execute('a',BASIC,5,'b',decisions)
   self.assertEqual(r.deaths,{});self.assertEqual(r.criteria.unit_kills,{})
 def test_opponent_kill_still_dispatches_kill_condition_without_player_stat_credit(self):
  r=self.runtime(player=False);self.handlers(r,[('a','kill',17,'',0)]);self.lethal(r)
  self.assertEqual(r.criteria.unit_kills,{})
  self.assertTrue(any(t.get('effect')=='kill' and t.get('action')=='triggered' for t in r.trace))
 def test_native_sidious_heals_only_at_explicit_death_condition_checkpoint(self):
  r=self.runtime();r.units['a'].health=1000
  ally=unit('c','opponent',health=1000);r=j.CombatRuntime([*r.units.values(),ally])
  for id in ('a','c'):r.install_script(dict(effectRefs=[SIDIOUS]),id)
  self.lethal(r);before={id:u.health for id,u in r.units.items()}
  r.replay_death_condition_checkpoint('b')
  self.assertEqual((r.units['a'].health-before['a'],r.units['c'].health-before['c']),(1000,1000))
  self.assertEqual(r.criteria.unit_kills,{'a':1}) # No second kill callback at death finish.
  self.assertTrue(r.deaths['b'].conditions_replayed)
  with self.assertRaisesRegex(j.UnsupportedCombat,'already replayed'):r.replay_death_condition_checkpoint('b')
 def test_death_start_global_priority_batch_precedes_own_death_and_uses_correct_associates(self):
  r=self.runtime();r.units['a'].categories={'killer'};r.units['b'].categories={'victim'}
  c=unit('c','opponent');d=unit('d');r=j.CombatRuntime([*r.units.values(),c,d])
  self.handlers(r,[('b','own-death',21,'killer',1),('c','ally-low',20,'victim',100),('d','enemy-high',19,'victim',200),('b','exclude-victim',20,'victim',900),('c','wrong-associate',20,'killer',900)])
  self.lethal(r);start=len(r.trace);r.replay_death_condition_checkpoint('b')
  triggered=[t['effect'] for t in r.trace[start:] if t.get('action')=='triggered']
  self.assertEqual(triggered,['enemy-high','ally-low','own-death'])
 def test_death_effect_tags_are_retained_but_not_broadcast_as_grouped_tags(self):
  r=self.runtime();self.handlers(r,[('b','own-tag',21,'physical_damage',0),('a','group-tag',19,'physical_damage',0),('a','kill-tag',17,'physical_damage',0)])
  self.lethal(r);r.replay_death_condition_checkpoint('b')
  triggered=[t['effect'] for t in r.trace if t.get('action')=='triggered']
  self.assertEqual(triggered,['kill-tag','own-tag'])
 def test_missing_death_trigger_decision_rolls_back_entire_checkpoint(self):
  r=self.runtime();self.handlers(r,[('a','enemy',19,'',0)]);self.lethal(r)
  before=deepcopy((r.units,r.trace,r.criteria,r.deaths))
  # A supported triggered damage graph still needs an observed hit decision.
  r.data['effect']['observe'].update(type=1,param=['ATTACK_DAMAGE'],multiplierAmountDecimal=1000)
  with self.assertRaises(j.UnsupportedCombat):r.replay_death_condition_checkpoint('b')
  self.assertEqual((r.units,r.trace,r.criteria,r.deaths),before)
 def test_healing_dead_hp_does_not_clear_killer_latch_or_allow_implicit_revive(self):
  r=self.runtime();self.lethal(r);r.update_health(r.units['b'],500)
  with self.assertRaisesRegex(j.UnsupportedCombat,'revive'):r.replay_death_condition_checkpoint('b')
  with self.assertRaisesRegex(j.UnsupportedCombat,'unavailable'):r.execute('b',BASIC,5,'a',[hit(DAMAGE,'a')])
  self.assertEqual(r.deaths['b'].killer,'a')
 def test_lethal_counter_phase_remains_atomic_and_guarded(self):
  r=self.runtime();r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id='b',slot=0,role=1)]),dict(player=4,opponent=0))
  before=deepcopy((r.units,r.trace,r.criteria,r.deaths))
  with self.assertRaisesRegex(j.UnsupportedCombat,'death/resolution'):r.replay_native_attack_phase('a',BASIC,5,'b',[hit(DAMAGE,'b')])
  self.assertEqual((r.units,r.trace,r.criteria,r.deaths),before)
 def test_unknown_reinforcement_membership_is_not_inferred_from_owner(self):
  r=self.runtime();self.lethal(r);r.units['a'].squad_role=5
  before=deepcopy((r.trace,r.deaths))
  with self.assertRaisesRegex(j.UnsupportedCombat,'reinforcement membership'):r.replay_death_condition_checkpoint('b')
  self.assertEqual((r.trace,r.deaths),before)
 def test_separate_start_and_finish_callbacks_do_not_fire_own_death_early(self):
  r=self.runtime();r.units['a'].health=1000
  r.install_script(dict(effectRefs=[SIDIOUS]),'a');self.handlers(r,[('b','own',21,'',0)])
  self.lethal(r);before=r.units['a'].health;r.replay_death_started_checkpoint('b')
  self.assertEqual(r.units['a'].health,before+1000)
  self.assertTrue(r.deaths['b'].started_conditions_replayed);self.assertFalse(r.deaths['b'].conditions_replayed)
  self.assertNotIn(21,[x.get('event') for x in r.trace])
  r.replay_death_finished_checkpoint('b')
  self.assertTrue(r.deaths['b'].conditions_replayed);self.assertEqual(r.units['a'].health,before+1000)
  self.assertEqual(len([x for x in r.trace if x.get('effect')=='own' and x.get('action')=='triggered']),1)
 def test_finish_before_start_and_duplicate_start_are_guarded(self):
  r=self.runtime();self.lethal(r);before=deepcopy((r.trace,r.deaths,r.criteria))
  with self.assertRaisesRegex(j.UnsupportedCombat,'death-start'):r.replay_death_finished_checkpoint('b')
  self.assertEqual((r.trace,r.deaths,r.criteria),before)
  r.replay_death_started_checkpoint('b');before=deepcopy((r.trace,r.deaths,r.criteria))
  with self.assertRaisesRegex(j.UnsupportedCombat,'already replayed'):r.replay_death_started_checkpoint('b')
  self.assertEqual((r.trace,r.deaths,r.criteria),before)
 def test_finished_checkpoint_failure_retains_the_previously_committed_start(self):
  r=self.runtime();self.handlers(r,[('b','own',21,'',0)]);self.lethal(r);r.replay_death_started_checkpoint('b')
  effect=r.data['effect']['observe'];effect.update(type=1,param=['ATTACK_DAMAGE'],multiplierAmountDecimal=1000,target=[dict(unitSelect=4,battleSide=2,healthState=1,battleDeploymentState=1)])
  before=deepcopy((r.units,r.trace,r.deaths,r.criteria))
  with self.assertRaises(j.UnsupportedCombat):r.replay_death_finished_checkpoint('b')
  self.assertEqual((r.units,r.trace,r.deaths,r.criteria),before)
  self.assertTrue(r.deaths['b'].started_conditions_replayed);self.assertFalse(r.deaths['b'].conditions_replayed)
 def test_pair_failure_rolls_back_earlier_start_healing_as_well_as_finish(self):
  r=self.runtime();r.units['a'].health=1000;r.install_script(dict(effectRefs=[SIDIOUS]),'a')
  self.handlers(r,[('b','own',21,'',0)]);self.lethal(r)
  r.data['effect']['observe'].update(type=1,param=['ATTACK_DAMAGE'],multiplierAmountDecimal=1000,target=[dict(unitSelect=4,battleSide=2,healthState=1,battleDeploymentState=1)])
  before=deepcopy((r.units,r.trace,r.deaths,r.criteria))
  with self.assertRaises(j.UnsupportedCombat):r.replay_death_condition_checkpoint('b')
  self.assertEqual((r.units,r.trace,r.deaths,r.criteria),before)
  self.assertFalse(r.deaths['b'].started_conditions_replayed)
 def test_known_native_membership_groups_a_player_reserve_with_nonplayer_main_units(self):
  r=self.runtime();reserve=unit('reserve');reserve.squad_role=5
  r=j.CombatRuntime([*r.units.values(),reserve])
  r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1),dict(id='reserve',slot=1,role=5)],opponent=[dict(id='b',slot=0,role=1)]),dict(player=4,opponent=0))
  self.handlers(r,[('reserve','native-ally',20,'',0),('reserve','wrong-owner-group',19,'',0)])
  self.lethal(r);r.replay_death_started_checkpoint('b')
  triggered=[x['effect'] for x in r.trace if x.get('action')=='triggered']
  self.assertIn('native-ally',triggered);self.assertNotIn('wrong-owner-group',triggered)
 def test_start_batch_has_no_extra_alive_or_deployed_filter(self):
  r=self.runtime();observer=unit('observer',health=0);observer.alive=False;observer.deployed=False
  r=j.CombatRuntime([*r.units.values(),observer])
  self.handlers(r,[('observer','dead-observer',19,'',0)])
  # Installation's native target predicate is ANY in this isolated fixture;
  # the grouped tracker dispatch itself does not add an alive/view filter.
  self.lethal(r);r.replay_death_started_checkpoint('b')
  self.assertTrue(any(x.get('effect')=='dead-observer' and x.get('action')=='triggered' for x in r.trace))

if __name__=='__main__':unittest.main()
