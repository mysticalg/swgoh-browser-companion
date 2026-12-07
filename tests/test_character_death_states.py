import unittest
from copy import deepcopy
import test_journey_deaths as deaths
import journey_combat as j

class CharacterDeathStateTests(unittest.TestCase):
 def runtime(self):
  fixture=deaths.NativeDeathTests();r=fixture.runtime();fixture.lethal(r);return r
 def test_suppressed_path_runs_start_then_finish_in_one_dispatch(self):
  r=self.runtime();r.replay_character_death_event('b','PlayDeath',play_sequence=False)
  state=r.character_deaths['b'];self.assertEqual(state.state,'Dead Idle');self.assertTrue(state.finished)
  events=[x['event'] for x in r.trace if 'event' in x]
  self.assertLess(events.index(19),events.index(21));self.assertFalse(r.full_encounter_ready)
 def test_animated_path_waits_for_both_original_completion_events(self):
  r=self.runtime();r.replay_character_death_event('b','PlayDeath',play_sequence=True)
  self.assertEqual(r.character_deaths['b'].state,'Play Death');self.assertFalse(r.deaths['b'].conditions_replayed)
  r.replay_character_death_event('b','FINISHED');self.assertEqual(r.character_deaths['b'].state,'Play Death Fade')
  self.assertFalse(r.deaths['b'].conditions_replayed)
  r.replay_character_death_event('b','MaterializeFinished');self.assertTrue(r.deaths['b'].conditions_replayed)
 def test_wrong_event_and_unknown_configuration_roll_back(self):
  r=self.runtime();before=deepcopy((r.trace,r.deaths,r.character_deaths))
  with self.assertRaises(j.UnsupportedCombat):r.replay_character_death_event('b','PlayDeath')
  self.assertEqual((r.trace,r.deaths,r.character_deaths),before)
  r.replay_character_death_event('b','PlayDeath',play_sequence=True);before=deepcopy((r.trace,r.deaths,r.character_deaths))
  with self.assertRaises(j.UnsupportedCombat):r.replay_character_death_event('b','MaterializeFinished')
  self.assertEqual((r.trace,r.deaths,r.character_deaths),before)
