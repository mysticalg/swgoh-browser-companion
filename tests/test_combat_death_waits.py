import unittest
from copy import deepcopy
import test_journey_deaths as deaths
import journey_combat as j

class CombatDeathWaitTests(unittest.TestCase):
 def runtime(self):
  fixture=deaths.NativeDeathTests();r=fixture.runtime();fixture.lethal(r)
  r.replay_character_death_event('b','PlayDeath',play_sequence=True);return r
 def test_frames_commit_finish_conditions_and_preserve_state_identity(self):
  r=self.runtime();r.advance_character_death_wait('b',now=0,wait_duration=.15,fade_duration=.7)
  r.advance_character_death_wait('b',now=.15,delta=.15)
  self.assertFalse(r.deaths['b'].conditions_replayed)
  r.advance_character_death_wait('b',now=.85,delta=.7)
  self.assertTrue(r.deaths['b'].conditions_replayed);self.assertEqual(r.character_deaths['b'].state,'Dead Idle')
  self.assertIs(r.character_death_waits['b'].character,r.character_deaths['b']);self.assertFalse(r.full_encounter_ready)
 def test_invalid_update_rolls_back_and_manual_events_cannot_race_the_wait(self):
  r=self.runtime();before=deepcopy((r.trace,r.deaths,r.character_deaths,r.character_death_waits))
  with self.assertRaises(j.UnsupportedCombat):r.advance_character_death_wait('b',now=0,delta=1)
  self.assertEqual((r.trace,r.deaths,r.character_deaths,r.character_death_waits),before)
  r.advance_character_death_wait('b',now=0,wait_duration=.15,fade_duration=.7)
  with self.assertRaises(j.UnsupportedCombat):r.replay_character_death_event('b','FINISHED')
