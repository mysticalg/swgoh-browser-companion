"""Native speed advance connected to cooldowns and successive unit turns."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_turns as t
import journey_clock as c
from journey_rng import JavaRandom
from test_journey_combat import unit,allow,hit

BASIC='basicability_zaalbar';DAMAGE='basicability_zaalbar_damage_u06'
SPEED='kraytdragonraid_grantedability_fireballista_primary'

class NativeSpeedTests(unittest.TestCase):
 def runtime(self):
  a=unit('a',**{'5':200});b=unit('b','opponent',**{'5':100})
  for u in (a,b):allow(u,BASIC,5);u.action_count_min=u.action_count_max=1
  r=j.CombatRuntime([a,b]);r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id='b',slot=0,role=1)]),dict(player=4,opponent=0))
  return r
 def snapshot(self,r):return deepcopy((r.units,r.action_states,r.round_state,r.trace,r.criteria,r.deaths,r.outcome))
 def test_seeded_speed_tie_uses_battle_stream_only_when_multiple_final_candidates_remain(self):
  r=self.runtime();r.configure_native_random_state(JavaRandom(0).seed);r.start_round();seed=r.native_rng.seed
  self.assertEqual(r.select_turn(native_rolls=True)['unit'],'a')
  self.assertEqual(r.native_rng.seed,seed)
  self.assertFalse(any(x.get('kind')=='turnTieIndex' for x in r.trace))
  r=self.runtime();r.units['b'].stats['5']=200;r.configure_native_random_state(JavaRandom(0).seed);r.start_round()
  self.assertEqual(r.select_turn(native_rolls=True)['unit'],'b')
  self.assertEqual([(x['bound'],x['roll']) for x in r.trace if x.get('kind')=='turnTieIndex'],[(2,1)])
 def test_late_clock_failure_rolls_back_the_consumed_native_tie_draw(self):
  r=self.runtime();r.units['b'].stats['5']=200;r.units['b'].effects.append(j.Persistent('unknown',set(),kind=37))
  r.configure_native_random_state(JavaRandom(0).seed);r.start_round();before=(self.snapshot(r),r.native_rng.seed)
  with self.assertRaises(j.UnsupportedCombat):r.select_turn(native_rolls=True)
  self.assertEqual((self.snapshot(r),r.native_rng.seed),before)
 def phase(self,r,owner):
  target='b' if owner=='a' else 'a'
  r.replay_native_attack_phase(owner,BASIC,5,target,[hit(DAMAGE,target,counterRoll=99)],end_turn=True,end_round=True)
 def test_speed_definition_uses_protocol_cooldown_as_signed_rate_and_native_fill_max(self):
  definition=j.catalogue()['ability'][SPEED]
  self.assertEqual(t.cooldown_definition(definition,-1),(1000,2));self.assertEqual(t.speed_cooldown_definition(definition,-1),(1000,100))
  self.assertEqual(t.speed_cooldown_definition(dict(cooldownType=2,cooldown=65535),-1),(1000,-1))
  with self.assertRaises(t.UnsupportedTurn):t.cooldown_definition(dict(cooldownType=2,tier=[dict(cooldownMaxOverride=4)]),0)
 def test_native_fractional_decrements_clamp_and_signed_conversion_edges(self):
  self.assertEqual(t.speed_cooldown(800,1000,100,2.75),525)
  self.assertEqual(t.speed_cooldown(800,1000,100,2.75,10),498)
  self.assertEqual(t.speed_cooldown(800,1000,-100,10),1000)
  self.assertEqual(t.speed_cooldown(800,1000,100,100),0)
  self.assertEqual(t.speed_cooldown(0,1000,32767,1e38),0)
  self.assertEqual(t.speed_cooldown(-2147483648,1000,32767,1e38),0)
  for ticks in (-1,float('nan'),float('inf')):
   with self.assertRaises(t.UnsupportedTurn):t.speed_cooldown(10,1000,100,ticks)
 def test_all_registered_units_get_cooldowns_but_dead_fled_and_basic_have_native_different_rules(self):
  a=unit('a');dead=unit('dead',health=0);dead.alive=False;fled=unit('fled');fled.fled=True;reserve=unit('reserve');reserve.deployed=False;zero=unit('zero',**{'5':0})
  for u in (a,dead,fled,reserve,zero):
   allow(u,SPEED,-1,'special');u.cooldowns[SPEED]=800;u.speed_fill=10;u.speed_overflow=20
  allow(a,'specialability_zaalbar01',4,'special');a.cooldowns['specialability_zaalbar01']=3
  r=j.CombatRuntime([a,dead,fled,reserve,zero]);r.advance_time(2.75)
  for id in ('a','dead','fled','reserve','zero'):self.assertEqual(r.units[id].cooldowns[SPEED],525)
  for id in ('dead','fled','zero'):self.assertEqual((r.units[id].speed_fill,r.units[id].speed_overflow),(10,20))
  for id in ('a','reserve'):self.assertEqual((r.units[id].speed_fill,r.units[id].speed_overflow),(285,295))
  self.assertEqual(r.units['a'].cooldowns['specialability_zaalbar01'],3)
  self.assertEqual(sum(x.get('action')=='native cooldown update boundary replayed' for x in r.trace),5)
  self.assertFalse(any('event' in x for x in r.trace))
  basic=unit('basic');allow(basic,SPEED,-1,'basic');basic.cooldowns[SPEED]=800
  r=j.CombatRuntime([basic]);r.advance_time(2.75);self.assertEqual(r.units['basic'].cooldowns[SPEED],800)
 def test_unique_speed_context_is_processed_after_special_and_late_failure_rolls_back_every_unit(self):
  r=self.runtime();allow(r.units['a'],SPEED,-1,'unique');r.units['a'].cooldowns[SPEED]=800
  allow(r.units['b'],'unknown-definition',-1,'special');before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'definition is absent'):r.advance_time(2.75)
  self.assertEqual(self.snapshot(r),before)
  del r.units['b'].abilities['unknown-definition'];r.advance_time(2.75);self.assertEqual(r.units['a'].cooldowns[SPEED],525)
 def test_selected_owner_cooldowns_and_meters_connect_to_successive_native_rounds(self):
  r=self.runtime();allow(r.units['a'],SPEED,-1,'special');r.units['a'].cooldowns[SPEED]=800
  r.start_round();first=r.select_turn();self.assertEqual((first['unit'],first['ticks']),('a',5))
  self.assertEqual(r.units['a'].cooldowns[SPEED],300);self.assertEqual(r.units['b'].speed_fill,500)
  before=self.snapshot(r)
  for call in (lambda:r.select_turn(),lambda:r.advance_time(1),lambda:r.begin_turn('b',0),lambda:self.phase(r,'b'),lambda:r.execute('a',BASIC,5,'b',[hit(DAMAGE,'b')]),lambda:r.dispatch_lifecycle(25,'a')):
   with self.assertRaises(j.UnsupportedCombat):call()
   self.assertEqual(self.snapshot(r),before)
  r.begin_turn('a',0);self.phase(r,'a');self.assertFalse(r.round_state.clock_advanced)
  # Both meters reach1000 together; overflow ties, so the faster unit gets
  # its second turn first. The already-full slow unit then needs zero ticks.
  r.start_round();second=r.select_turn();self.assertEqual((second['unit'],second['ticks']),('a',5))
  self.assertEqual(r.units['a'].cooldowns[SPEED],0);r.begin_turn('a',0);self.phase(r,'a')
  r.start_round();third=r.select_turn();self.assertEqual((third['unit'],third['ticks']),('b',0));r.begin_turn('b',0);self.phase(r,'b')
  self.assertEqual((r.round_state.player_turn_count,r.round_state.opponent_turn_count),(2,1))
  self.assertFalse(r.full_encounter_ready);self.assertFalse(r.criteria.snapshot()['complete'])
 def test_tie_requires_actual_draw_priority_is_guarded_and_fled_unit_cannot_win_speed_selection(self):
  r=self.runtime();r.units['b'].stats['5']=200;r.start_round();before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'tie decision'):r.select_turn()
  self.assertEqual(self.snapshot(r),before);self.assertEqual(r.select_turn(1)['unit'],'b')
  r=self.runtime();r.turn_priority=['b'];r.start_round();before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'priority'):r.select_turn()
  self.assertEqual(self.snapshot(r),before)
  r=self.runtime();r.units['a'].fled=True;r.start_round();self.assertEqual(r.select_turn()['unit'],'b')
 def test_unknown_cooldown_modifier_and_invalid_time_fail_atomically(self):
  r=self.runtime();r.units['a'].effects.append(j.Persistent('unimplemented-cooldown',set(),kind=37));before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'cooldown modifiers'):r.advance_time(1)
  self.assertEqual(self.snapshot(r),before)
  for ticks in (True,'1',-1,float('inf'),float('nan')):
   r=self.runtime();before=self.snapshot(r)
   with self.assertRaises(j.UnsupportedCombat):r.advance_time(ticks)
   self.assertEqual(self.snapshot(r),before)
 def test_time_advance_does_not_bypass_active_unit_turn_or_pending_round(self):
  r=self.runtime();r.start_round();r.begin_turn('a',0);before=self.snapshot(r)
  with self.assertRaises(j.UnsupportedCombat):r.advance_time(1)
  self.assertEqual(self.snapshot(r),before)
  r.replay_native_attack_phase('a',BASIC,5,'b',[hit(DAMAGE,'b',counterRoll=99)],end_turn=True);before=self.snapshot(r)
  with self.assertRaises(j.UnsupportedCombat):r.advance_time(1)
  self.assertEqual(self.snapshot(r),before)
 def test_four_native_uniques_clock_selection_and_deferred_counter_combine_across_rounds(self):
  mission=unit('mission');mission.categories={'selftag_missionvao'}
  zaalbar=unit('zaalbar');zaalbar.categories={'selftag_zaalbar'}
  for u,ids,tier in ((mission,('uniqueability_missionvao01','uniqueability_missionvao02'),3),(zaalbar,('uniqueability_zaalbar01','uniqueability_zaalbar02'),4)):
   for id in ids:allow(u,id,tier,'unique')
  foe=unit('foe','opponent',**{'5':200})
  for u in (mission,zaalbar,foe):u.action_count_min=u.action_count_max=1
  allow(zaalbar,BASIC,5);allow(foe,BASIC,5)
  r=j.CombatRuntime([mission,zaalbar,foe]);r.initialize_passives();self.assertEqual(len(r.opening_applied),4)
  r.configure_native_targeting(dict(player=[dict(id='mission',slot=0,role=1),dict(id='zaalbar',slot=1,role=1)],opponent=[dict(id='foe',slot=0,role=1)]),dict(player=4,opponent=0))
  r.start_round();self.assertEqual(r.select_turn()['unit'],'foe');r.begin_turn('foe',0)
  r.replay_native_attack_phase('foe',BASIC,5,'mission',[hit(DAMAGE,'mission',counterRoll=99)],end_turn=True,end_round=True)
  self.assertEqual(r.units['zaalbar'].stat(58),1);self.assertEqual(r.units['zaalbar'].stat(59),1)
  r.start_round();self.assertEqual(r.select_turn()['unit'],'foe');r.begin_turn('foe',0)
  r.replay_native_attack_phase('foe',BASIC,5,'zaalbar',[hit(DAMAGE,'zaalbar',counterRoll=0,counterTargetIndex=0),hit(DAMAGE,'foe')],end_turn=True,end_round=True)
  self.assertEqual(sum(x.get('action')=='counter executed' for x in r.trace),1)
  self.assertLess(r.units['foe'].health,10000);self.assertEqual(r.round_state.opponent_turn_count,2)
  self.assertFalse(r.full_encounter_ready);self.assertFalse(r.criteria.snapshot()['complete'])

if __name__=='__main__':unittest.main()
