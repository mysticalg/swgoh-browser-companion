import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_lifecycle as lifecycle

class NativeWaitTests(unittest.TestCase):
 def test_zero_enter_event_precedes_finish_but_update_finish_precedes_event(self):
  events=[];w=lifecycle.NativeWait();finish=lambda:events.append('finish');event=lambda:events.append('event')
  w.enter(0,100,finish,event);self.assertEqual(events,['event','finish'])
  events.clear();w.enter(.15,100,finish,event);w.update(.15,100,.1,finish,event);self.assertEqual(events,[])
  w.update(.15,100,.05,finish,event);self.assertEqual(events,['finish','event'])
 def test_scaled_clock_accumulates_delta_and_real_clock_uses_start_difference(self):
  for real in (False,True):
   events=[];w=lifecycle.NativeWait(real);w.enter(1,10,lambda:None,None)
   w.update(1,11,0,lambda:events.append('done'),None)
   self.assertEqual(events,['done'] if real else [])
 def test_duration_is_requeried_each_update_and_duplicate_completion_is_rejected(self):
  events=[];w=lifecycle.NativeWait();w.enter(10,0,lambda:None,None)
  w.update(.1,0,.2,lambda:events.append('done'),None);self.assertEqual(events,['done'])
  with self.assertRaises(lifecycle.UnsupportedLifecycle):w.update(10,0,1,lambda:None,None)
