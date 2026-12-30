"""The outer server worker must release stale busy state on all exits."""
import ast
from contextlib import contextmanager
from pathlib import Path
import sys
import threading
from types import SimpleNamespace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import job_control
from run_control import Cancelled


class InlineThread:
 def __init__(self,target,daemon):self.target=target
 def start(self):self.target()


class WorkerCleanupTests(unittest.TestCase):
 def run_worker(self,failure,uncertain=False):
  tree=ast.parse((Path(__file__).resolve().parents[1]/'helper/server.py').read_text(encoding='utf-8'))
  node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='launch_worker')
  state=dict(busy=True,error=None,actionResults={'activity':dict(running=True)},multiRun=dict(running=True),
             accountBalances=dict(running=True),runControl=SimpleNamespace(uncertain=uncertain))
  logs=[];namespace=dict(job_control=job_control,Cancelled=Cancelled,state=state,lock=threading.RLock(),
                       threading=SimpleNamespace(Thread=InlineThread),operation_log=SimpleNamespace(emit=lambda *a:logs.append(a)))
  exec(compile(ast.Module(body=[node],type_ignores=[]),'server-worker-test','exec'),namespace)
  def target():raise failure
  namespace['launch_worker'](target)
  self.assertFalse(state['busy']);self.assertFalse(state['multiRun']['running'])
  self.assertIsNone(job_control.public()['id']);self.assertTrue(logs)
  return state
 def test_legacy_cancellation_releases_the_batch(self):
  state=self.run_worker(Cancelled())
  self.assertTrue(state['multiRun']['cancelled']);self.assertTrue(state['actionResults']['activity']['cancelled'])
 def test_uncertain_control_stays_visible_as_unconfirmed(self):
  state=self.run_worker(Cancelled(),uncertain=True)
  self.assertTrue(state['multiRun']['reconciliationNeeded']);self.assertFalse(state['multiRun']['cancelled'])
 def test_unexpected_base_exception_cannot_strand_busy_or_expose_exception_data(self):
  state=self.run_worker(SystemExit('private request data'))
  self.assertIn('SystemExit',state['error']);self.assertNotIn('private request',state['error'])


if __name__=='__main__':unittest.main()
