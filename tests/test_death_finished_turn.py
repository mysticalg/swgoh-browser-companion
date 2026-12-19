import unittest
from dataclasses import replace
import test_journey_deaths as deaths
import journey_lifecycle as l
import journey_combat as j

class DeathFinishedTurnTests(unittest.TestCase):
 def test_native_terminal_statuses_block_but_retreat_is_not_a_terminal_guard(self):
  for status in range(6):
   m=l.TurnMachine('a',status=status)
   self.assertEqual(l.death_finished_turn_decision(m,'a',0,True),None if status in (2,3,4) else 37)
   m.status=1;m.override=status
   self.assertEqual(l.death_finished_turn_decision(m,'a',0,True),None if status in (2,3,4) else 37)
 def test_only_current_awaiting_unit_requests_a_transition(self):
  m=l.TurnMachine('a',status=1)
  self.assertIsNone(l.death_finished_turn_decision(m,'b',0,True))
  self.assertIsNone(l.death_finished_turn_decision(m,'a',0,False))
  self.assertEqual(l.death_finished_turn_decision(m,'a',1,True),'trigger_turn_started')
 def test_runtime_requires_finished_conditions_and_requests_native_dots_state(self):
  fixture=deaths.NativeDeathTests();r=fixture.runtime();fixture.lethal(r)
  r.configure_native_turn_state(l.TurnMachine('b',status=1))
  r.action_states['b']=replace(r.action_states['b'],awaiting_opening=True)
  with self.assertRaises(j.UnsupportedCombat):r.replay_death_finished_turn_callback('b')
  r.replay_death_condition_checkpoint('b');r.replay_death_finished_turn_callback('b')
  self.assertEqual(r.turn_machine.next_state,37);self.assertFalse(r.full_encounter_ready)
