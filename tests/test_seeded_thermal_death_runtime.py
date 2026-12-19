"""Real Zam detonator graph through inline death start and timed finish."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_lifecycle as l
import journey_death_callbacks as d
import journey_death_scheduler as s
from test_seeded_thermal_ability import configure
from test_journey_combat import unit,allow
from test_thermal_combat import ABILITY

class SeededThermalDeathRuntimeTests(unittest.TestCase):
 def runtime(self,attacking_count=1):
  units=[unit('zam'),unit('foe','opponent',health=1000),unit('survivor','opponent')]
  r=configure(j.CombatRuntime(units))
  allow(r.units['zam'],ABILITY,-1,'special');r.units['zam'].categories.update(('selftag_zamwesell','profession_scoundrel'))
  for u in r.units.values():u.death_required_for_encounter=True
  r.configure_native_targeting(dict(player=[dict(id='zam',slot=0,role=1)],opponent=[dict(id='foe',slot=0,role=1),dict(id='survivor',slot=1,role=1)]),dict(player=4,opponent=0))
  r.configure_native_headless_death_callbacks(d.CallbackMode(1,'BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule',1,'NoOpBattleView','HeadlessUnitComponent','GameObjectHeadless'),{id:dict(summoned=False,transformed=False,active=True) for id in r.units})
  # Explicit resolved test profile. This does not assert that an arbitrary
  # enemy prefab uses Zam's recorded duration or that a live tween returned0.
  r.configure_native_death_wait_profiles({'foe':s.WaitProfile(.15,.7,True,0)})
  r.configure_native_death_frame(now=0,attacking_units={'zam':[],'foe':['zam']*attacking_count,'survivor':[]})
  r.configure_native_turn_state(l.TurnMachine('foe',status=1,last_unit='zam'))
  r.action_states['foe']=replace(r.action_states['foe'],awaiting_opening=True)
  self.frame=dict(views={id:l.ViewState(True,True) for id in r.units},module='pve',time_ran_out=False,portrait_animating=False,encounter_over=False,is_pvp=False,prevent_before_move=True,check_queues=True)
  r.execute_seeded_character_ability('zam',ABILITY)
  r.replay_seeded_lifecycle_checkpoint(25,'foe')
  return r
 def snapshot(self,r):return deepcopy((r.units,r.deaths,r.native_rng.seed,r.trace,r.native_character_schedulers,r.native_death_units,r.death_statistics))
 def test_detonation_starts_native_death_inline_then_frames_finish_without_supplied_events(self):
  r=self.runtime();r.replay_seeded_lifecycle_checkpoint(25,'foe')
  self.assertEqual(r.units['foe'].health,0);self.assertEqual(r.native_character_schedulers['foe'].state,'Play Death')
  self.assertEqual(r.death_statistics.unit_deaths,{'foe':1})
  self.assertTrue(r.deaths['foe'].started_conditions_replayed);self.assertFalse(r.deaths['foe'].conditions_replayed)
  r.start_native_character_death('foe',now=0,native_rolls=True)
  self.assertEqual(r.death_statistics.unit_deaths,{'foe':1})
  self.assertEqual(r.trace[-1]['action'],'native repeated PlayDeath ignored')
  actions=[x.get('action') for x in r.trace]
  start=actions.index('native character death scheduler started')
  kill=max(i for i in range(start) if actions[i]=='kill callback')
  received=next(i for i,x in enumerate(r.trace) if i>start and x.get('event')==13)
  self.assertLess(kill,start);self.assertLess(start,received)
  seed=r.native_rng.seed
  r.advance_native_character_death('foe',now=1,scaled_delta=1,evaluation=self.frame,native_rolls=True)
  self.assertEqual(r.native_character_schedulers['foe'].state,'Play Death Fade')
  self.assertFalse(r.deaths['foe'].conditions_replayed)
  r.advance_native_character_death('foe',now=2,scaled_delta=1,evaluation=self.frame,native_rolls=True)
  self.assertEqual(r.native_character_schedulers['foe'].state,'Dead Idle')
  self.assertTrue(d.callbacks_complete(r.native_death_units['foe']))
  self.assertEqual(r.turn_machine.next_state,37);self.assertEqual(r.native_rng.seed,seed)
  self.assertFalse(r._pending_death_lifecycle());self.assertFalse(r.full_encounter_ready)
 def test_missing_frame_rolls_back_native_detonation_rng_and_start_reactions(self):
  r=self.runtime();r.native_death_frame_time=None
  before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'attacking-unit'):r.replay_seeded_lifecycle_checkpoint(25,'foe')
  self.assertEqual(self.snapshot(r),before)
 def test_observed_attackers_without_real_ability_resolution_keep_lifecycle_guard(self):
  r=self.runtime(2);before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'triggered death lifecycle'):
   r.replay_seeded_lifecycle_checkpoint(25,'foe')
  self.assertEqual(self.snapshot(r),before)
 def test_finish_callback_failure_restores_active_state_wait_and_death_conditions(self):
  r=self.runtime();r.replay_seeded_lifecycle_checkpoint(25,'foe')
  r.advance_native_character_death('foe',now=1,scaled_delta=1,evaluation=self.frame,native_rolls=True)
  before=self.snapshot(r)
  with self.assertRaises(j.UnsupportedCombat):r.advance_native_character_death('foe',now=2,scaled_delta=1,evaluation={},native_rolls=True)
  self.assertEqual(self.snapshot(r),before)
  with self.assertRaisesRegex(j.UnsupportedCombat,'frame driver'):r.replay_character_death_event('foe','MaterializeFinished',evaluation=self.frame)
 def test_lethal_early_detonation_keeps_first_killer_but_outer_basic_gets_native_kill_callback(self):
  r=self.runtime();allow(r.units['zam'],'basicability_zamwesell')
  r.configure_native_death_frame(now=0,attacking_units={id:[] for id in r.units})
  r.execute_seeded_character_ability('zam','basicability_zamwesell',selected='foe')
  self.assertEqual(r.units['foe'].health,0)
  self.assertEqual(r.deaths['foe'].killer,'foe')
  self.assertEqual(r.criteria.unit_kills,{'zam':1})
  self.assertEqual(r.death_statistics.unit_deaths,{'foe':1})
  kills=[x['unit'] for x in r.trace if x.get('action')=='kill callback']
  self.assertEqual(kills,['foe','zam'])
  self.assertEqual(sum(x.get('action')=='native character death scheduler started' for x in r.trace),1)
  self.assertEqual(sum(x.get('action')=='native repeated PlayDeath ignored' for x in r.trace),2)
  self.assertEqual(r.attack_registrations.attacking_units,{'zam':[],'foe':[],'survivor':[]})

if __name__=='__main__':unittest.main()
