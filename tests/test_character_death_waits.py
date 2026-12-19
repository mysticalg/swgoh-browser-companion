import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_lifecycle as l

class CharacterDeathWaitTests(unittest.TestCase):
 def test_waits_drive_both_character_states_without_supplied_finish_events(self):
  events=[];state=l.CharacterDeathState();state.play_death(True,lambda:events.append('start'),lambda:events.append('finish'))
  timing=l.CharacterDeathWaits(state,.15,.7);timing.enter(0,lambda:events.append('finish'))
  timing.update(.15,.15,lambda:events.append('finish'));self.assertEqual(state.state,'Play Death Fade')
  timing.update(.85,.7,lambda:events.append('finish'));self.assertEqual(state.state,'Dead Idle');self.assertEqual(events,['start','finish'])
 def test_old_wait_overshoot_is_not_carried_into_new_state(self):
  state=l.CharacterDeathState(state='Play Death',started=True);events=[]
  timing=l.CharacterDeathWaits(state,.15,.7);timing.enter(0,lambda:events.append(1));timing.update(2,2,lambda:events.append(1))
  self.assertEqual(state.state,'Play Death Fade');self.assertEqual(timing.wait.timer,0);self.assertEqual(events,[])
 def test_zero_waits_follow_entry_events_and_finish_once(self):
  state=l.CharacterDeathState(state='Play Death',started=True);events=[]
  timing=l.CharacterDeathWaits(state,0,0);timing.enter(0,lambda:events.append(1))
  self.assertEqual(state.state,'Dead Idle');self.assertEqual(events,[1]);self.assertIsNone(timing.wait)
