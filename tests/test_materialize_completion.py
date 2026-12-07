import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_lifecycle as l

class MaterializeCompletionTests(unittest.TestCase):
 def test_each_renderer_counts_down_and_last_restores_vfx_before_event(self):
  state=l.MaterializeCompletion(2);events=[]
  callback=lambda:events.append('event');restore=lambda:events.append('restore')
  state.renderer_finished(restore,callback);self.assertEqual(events,[])
  state.renderer_finished(restore,callback);self.assertEqual(events,['restore','event'])
 def test_native_nonpositive_and_signed_overflow_are_preserved(self):
  for initial,expected,fires in [(0,-1,True),(-1,-2,True),(-(1<<31),(1<<31)-1,False)]:
   state=l.MaterializeCompletion(initial);events=[];state.renderer_finished(lambda:events.append(1))
   self.assertEqual(state.remaining,expected);self.assertEqual(bool(events),fires)
 def test_unknown_renderer_count_does_not_infer_completion(self):
  with self.assertRaises(l.UnsupportedLifecycle):l.MaterializeCompletion(None).renderer_finished(lambda:None)
