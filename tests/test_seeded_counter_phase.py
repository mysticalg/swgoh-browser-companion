"""Real basic graphs plus native seeded counter draws; no battle submission."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_evasion as evasion
from test_journey_combat import unit,allow
from test_seeded_thermal_ability import configure

BASIC='basicability_zaalbar'

class SeededCounterPhaseTests(unittest.TestCase):
 def runtime(self,counter=1):
  a=unit('a');b=unit('b','opponent',**{'58':counter})
  for u in (a,b):allow(u,BASIC,5);u.action_count_min=u.action_count_max=1
  r=configure(j.CombatRuntime([a,b]))
  r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id='b',slot=0,role=1)]),dict(player=4,opponent=0))
  return r
 def snapshot(self,r):return deepcopy((r.units,r.native_rng.seed,r.trace,r.criteria,r.action_states,r.round_state,r.attack_registrations))
 def test_seeded_counter_draws_bound1_target_then_executes_basic_without_chaining(self):
  r=self.runtime();r.execute_seeded_native_attack_phase('a',BASIC,5,'b',end_turn=True,end_round=True)
  self.assertGreater(r.units['a'].health,0);self.assertLess(r.units['a'].health,10000)
  self.assertGreater(r.units['b'].health,0);self.assertLess(r.units['b'].health,10000)
  draws=[x for x in r.trace if x.get('action')=='native random draw']
  self.assertEqual(sum(x['kind']=='counterRoll' for x in draws),1)
  self.assertEqual([x['bound'] for x in draws if x['kind']=='counterTargetIndex'],[1])
  counters=[x for x in r.trace if x.get('action')=='counter executed']
  self.assertEqual([(x['unit'],x['target']) for x in counters],[('b','a')])
  self.assertEqual(r.attack_registrations.attacking_units,{'a':[],'b':[]})
  self.assertEqual(r.round_state.turn_count,1);self.assertFalse(r.full_encounter_ready)
 def test_rating_zero_still_advances_stream_without_target_draw_or_counter(self):
  r=self.runtime(0);r.execute_seeded_native_attack_phase('a',BASIC,5,'b')
  kinds=[x['kind'] for x in r.trace if x.get('action')=='native random draw']
  self.assertEqual(kinds.count('counterRoll'),1);self.assertNotIn('counterTargetIndex',kinds)
  self.assertFalse(any(x.get('action')=='counter executed' for x in r.trace))
  self.assertEqual(r.units['a'].health,10000)
 def test_late_missing_counter_basic_rolls_back_root_damage_rng_and_registration(self):
  r=self.runtime();del r.units['b'].abilities[BASIC];before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'Counter basic'):r.execute_seeded_native_attack_phase('a',BASIC,5,'b')
  self.assertEqual(self.snapshot(r),before)
 def test_post_effect_events_keep_native_association_and_precede_attack_finished(self):
  class Observe(j.CombatRuntime):
   def _emit(self,event,recipient=None,*args,**kwargs):
    if event in (40,41):self.trace.append(dict(postObserved=event,recipient=recipient,associated=kwargs.get('associated'),tags=list(kwargs.get('event_tags') or [])))
    return super()._emit(event,recipient,*args,**kwargs)
  base=self.runtime(0);r=Observe(list(base.units.values()),base.data)
  configure(r);r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id='b',slot=0,role=1)]),dict(player=4,opponent=0))
  r.execute_seeded_native_attack_phase('a',BASIC,5,'b')
  observed=[x for x in r.trace if 'postObserved' in x]
  self.assertEqual([(x['postObserved'],x['recipient'],x['associated']) for x in observed],[(41,'a','a'),(41,'b','a'),(40,'a',None)])
  tags=[x['tag'] for x in r.data['ability'][BASIC]['descriptiveTag']]
  self.assertTrue(all(x['tags']==tags for x in observed))
  events=[x['event'] for x in r.trace if 'event' in x]
  self.assertLess(events.index(41),events.index(40));self.assertLess(events.index(40),events.index(11));self.assertLess(events.index(11),events.index(10))
 def test_pre_effect_events_follow_evasion_and_ability_count_before_root_chance(self):
  class Observe(j.CombatRuntime):
   def _emit(self,event,recipient=None,*args,**kwargs):
    if event in (38,39):self.trace.append(dict(preObserved=event,recipient=recipient,associated=kwargs.get('associated'),tags=kwargs.get('event_tags'),abilityCount=dict(self.criteria.abilities),draws=[x['kind'] for x in self.trace if x.get('action')=='native random draw']))
    return super()._emit(event,recipient,*args,**kwargs)
  base=self.runtime(0);r=Observe(list(base.units.values()),base.data)
  configure(r);r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id='b',slot=0,role=1)]),dict(player=4,opponent=0))
  r.execute_seeded_native_attack_phase('a',BASIC,5,'b')
  observed=[x for x in r.trace if 'preObserved' in x]
  self.assertEqual([(x['preObserved'],x['recipient'],x['associated']) for x in observed],[(38,'a',None),(39,'a','a'),(39,'b','a')])
  self.assertIsNone(observed[0]['tags']);self.assertTrue(observed[0]['abilityCount'])
  self.assertTrue(all('evasionRoll' in x['draws'] and 'chanceRoll' not in x['draws'] for x in observed))
 def test_cached_dodge_repeats_by_apply_type_after_hp_changes_and_counts_evading_player(self):
  r=self.runtime(0);r.units['a'].health=0;r.units['a'].alive=False
  tape=j.SeededAbilityDecisions(r.native_rng,r.trace)
  tape.evasion_cache=evasion.EvasionCache({}, {1:[],2:['a'],3:['a']})
  seed=r.native_rng.seed
  r._native_cached_evasion_notifications('b',['native-ability-tag'],tape)
  rows=[x for x in r.trace if 'event' in x]
  self.assertEqual([(x['event'],x['recipient']) for x in rows],[(30,'a'),(31,'b'),(30,'a'),(31,'b')])
  self.assertEqual(r.native_player_successful_evasions,2);self.assertEqual(r.native_rng.seed,seed)
  r=self.runtime(0);tape=j.SeededAbilityDecisions(r.native_rng,r.trace)
  tape.evasion_cache=evasion.EvasionCache({}, {1:[],2:['b'],3:[]})
  r._native_cached_evasion_notifications('a',[],tape)
  self.assertEqual(r.native_player_successful_evasions,0)

if __name__=='__main__':unittest.main()
