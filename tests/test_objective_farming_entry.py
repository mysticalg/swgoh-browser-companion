"""Exercise the actual wrapped farming entry without game/account traffic."""
import sys,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import objective_resources as resources,operation_progress as op,smart_task_failures as failures

class Session:
 def __init__(self):self._initial={};self.calls=0
 def account(self):return dict(allyCode='123456789',serverTime=100,level=85,currencies=[],energy=[])
 def rpc(self,*args):self.calls+=1;raise AssertionError('No live RPC in regression')

class EntryTests(unittest.TestCase):
 def test_no_route_still_publishes_the_real_plan_without_name_error(self):
  session=Session();frames=[]
  with ExitStack() as stack:
   stack.enter_context(patch.object(resources,'needs',return_value={}))
   stack.enter_context(patch.object(resources,'farm_targets',return_value=[]))
   stack.enter_context(patch.object(resources,'energy_plan',return_value=[]))
   stack.enter_context(patch('private_run_log.append'))
   profile,result=resources.farm(session,None,0,frames.append)
  self.assertIsNone(result['error']);self.assertEqual(session.calls,0)
  self.assertIn('route plan ready',frames[0]['current'])
 def test_caught_stage_error_is_failed_not_a_green_finished_message(self):
  emitted=[]
  @op.tracked('Offline stage regression')
  def run():
   with op.stage('Required materials farming',0,2):op.mark_stage_failed()
   with op.stage('Next independent task',1,2):pass
  with patch.object(op,'_emit',side_effect=lambda message,level='info':emitted.append((message,level))):run()
  self.assertTrue(any(m.startswith('Failed: Required materials farming') and level=='warning' for m,level in emitted))
  self.assertFalse(any(m.startswith('Finished: Required materials farming') for m,_ in emitted))
  self.assertTrue(any(m.startswith('Finished: Next independent task') for m,_ in emitted))
 def test_unhandled_stage_error_uses_failed_label_and_keeps_exception(self):
  messages=[]
  @op.tracked('Offline stage regression')
  def run():
   with op.stage('Broken task',0,1):raise ValueError('offline')
  with patch.object(op,'_emit',side_effect=lambda message,level='info':messages.append(message)):
   with self.assertRaises(ValueError):run()
  self.assertTrue(any(m.startswith('Failed: Broken task') for m in messages));self.assertFalse(any(m.startswith('Finished: Broken task') for m in messages))
 def test_name_error_retains_only_the_safe_undefined_identifier(self):
  self.assertEqual(failures.safe_cause(NameError('private detail',name='emit')),'NameError: undefined emit')
  self.assertEqual(failures.safe_cause(NameError('private detail',name='token=PRIVATE')),'NameError')

if __name__=='__main__':unittest.main()
