import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_lifecycle as l

class MaterializeCompletionTests(unittest.TestCase):
 def test_stopped_renderer_restores_without_a_finish_event(self):
  state=l.MaterializeCompletion(2);events=[]
  state.renderer_stopped(lambda:events.append('restore'));self.assertEqual(events,[])
  state.renderer_stopped(lambda:events.append('restore'));self.assertEqual(events,['restore'])
  self.assertEqual(state.remaining,0)
 def test_mixed_finish_and_stop_callbacks_keep_distinct_event_semantics(self):
  state=l.MaterializeCompletion(2);events=[]
  state.renderer_finished(lambda:events.append('restore'),lambda:events.append('finished'))
  state.renderer_stopped(lambda:events.append('restore'))
  self.assertEqual(events,['restore'])
 def test_entry_restores_prior_state_then_counts_only_successful_launches(self):
  state=l.MaterializeCompletion(7);observed=[]
  state.begin(lambda:observed.append(state.remaining));self.assertEqual(observed,[7]);self.assertEqual(state.remaining,0)
  state.registered(False);self.assertEqual(state.remaining,0)
  state.registered(True);self.assertEqual(state.remaining,1)
 def test_no_renderers_do_not_invent_a_completion_callback(self):
  state=l.MaterializeCompletion(4);events=[];state.begin(lambda:events.append('restore'))
  self.assertEqual(events,['restore']);self.assertEqual(state.remaining,0)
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
