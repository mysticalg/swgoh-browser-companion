import unittest
from copy import deepcopy
from dataclasses import replace
import test_journey_deaths as deaths
from test_journey_combat import unit
import journey_combat as j
import journey_lifecycle as l

class DeathTurnContinuationTests(unittest.TestCase):
 def runtime(self,survivor=True):
  fixture=deaths.NativeDeathTests();original=fixture.runtime()
  r=j.CombatRuntime([*original.units.values(),*([unit('c','opponent')] if survivor else [])])
  for u in r.units.values():u.death_required_for_encounter=True
  r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id=id,slot=n,role=1) for n,id in enumerate(r.units) if id!='a']),dict(player=4,opponent=0))
  fixture.lethal(r)
  r.configure_native_turn_state(l.TurnMachine('b',status=1,last_unit='a',unit_timer=12))
  r.units['b'].speed_fill=750;r.units['b'].speed_overflow=1200
  r.action_states['b']=replace(r.action_states['b'],awaiting_opening=True)
  r.replay_death_condition_checkpoint('b');r.replay_death_finished_turn_callback('b')
  self.observed=dict(views={id:l.ViewState(True,True) for id in r.units},module='pve',time_ran_out=False,portrait_animating=False,encounter_over=False,is_pvp=False,prevent_before_move=True,check_queues=True)
  return r
 def test_state37_executes_native_writes_then_real_evaluator(self):
  r=self.runtime();r.continue_death_finished_turn(evaluation=self.observed)
  self.assertEqual((r.units['b'].speed_fill,r.units['b'].speed_overflow),(0,0))
  self.assertTrue(r.round_state.move_started);self.assertFalse(r.action_states['b'].awaiting_opening)
  self.assertEqual(r.turn_machine.last_unit,'b');self.assertEqual(r.turn_machine.next_state,38)
  reset=next(x for x in r.trace if x.get('action')=='native speed reset view notification')
  self.assertEqual((reset['fill'],reset['overflow']),(0,1200))
  self.assertTrue(r.round_state.end_reached)
  self.assertEqual(len([x for x in r.trace if not x.get('action') and x.get('event')==32]),1)
  with self.assertRaisesRegex(j.UnsupportedCombat,'State37 is not pending'):r.continue_death_finished_turn(evaluation=self.observed)
 def test_terminal_status_uses_encounter_end_instead_of_guessing_state38(self):
  r=self.runtime(False);r.continue_death_finished_turn(evaluation=self.observed)
  self.assertEqual((r.turn_machine.status,r.turn_machine.immediate_state),(2,42))
  self.assertEqual(r.turn_machine.next_state,0);self.assertFalse(r.round_state.end_reached)
  self.assertIsNone(r.outcome);self.assertFalse(r.full_encounter_ready)
 def test_unready_view_waits_after_handler_without_forcing_a_turn_end(self):
  r=self.runtime();self.observed['views']['b']=l.ViewState(True,False,False)
  r.continue_death_finished_turn(evaluation=self.observed)
  self.assertEqual(r.turn_machine.next_state,0);self.assertFalse(r.round_state.end_reached)
  self.assertFalse(r.action_states['b'].awaiting_opening)
 def test_missing_observation_rolls_back_all_handler_writes(self):
  r=self.runtime();before=deepcopy((r.turn_machine,r.units,r.round_state,r.action_states,r.trace))
  with self.assertRaises(j.UnsupportedCombat):r.continue_death_finished_turn(evaluation={**self.observed,'views':{}})
  self.assertEqual((r.turn_machine,r.units,r.round_state,r.action_states,r.trace),before)

if __name__=='__main__':unittest.main()
