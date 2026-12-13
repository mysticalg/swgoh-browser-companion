import sys,unittest,threading
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import operation_progress as op
import operation_log as log

class OperationProgressTests(unittest.TestCase):
 def setUp(self):
  op._run=None;op._local.run=None;op._local.frames=[];op._local.scopes=[];op._requests.clear();op._previous.clear();log._rows.clear()
  self.clock=100.;self.wall=1000.
  self.m=patch.object(op.time,'monotonic',lambda:self.clock);self.t=patch.object(op.time,'time',lambda:self.wall);self.m.start();self.t.start()
 def tearDown(self):self.m.stop();self.t.stop()
 def test_nested_stages_elapsed_and_estimate_without_poll_based_progress(self):
  @op.tracked('Smart complete')
  def run():
   with op.stage('Free rewards',0,2):self.clock+=10
   with op.stage('Quests',1,2):
    s=op.snapshot();self.assertEqual(s['percent'],50);self.assertEqual(s['elapsedSeconds'],10);self.assertEqual(s['etaSeconds'],10)
    with op.stage('Pass 1: combat',1,4):
     self.assertEqual(op.snapshot()['percent'],62.5)
     for _ in range(5):log.emit('PlayerRpc.GetInitialData: requesting');self.clock+=1;log.emit('PlayerRpc.GetInitialData: response received')
     self.assertEqual(op.snapshot()['percent'],62.5);self.assertEqual(op.snapshot()['requests'],5)
  run();s=op.snapshot();self.assertFalse(s['running']);self.assertEqual(s['percent'],100);self.assertEqual(s['elapsedSeconds'],15)
 def test_readable_snapshot_reason_latency_and_compatibility_log_metadata(self):
  @op.tracked('Quests')
  def run():
   log.emit('BattleRpc.BattleFinish: requesting');log.emit('BattleRpc.BattleFinish: response received')
   with op.stage('Verify quest counters',0,1):
    log.emit('PlayerRpc.GetInitialData: requesting');self.clock+=1.25;log.emit('PlayerRpc.GetInitialData: response received')
    self.assertEqual(op.snapshot()['lastRequest']['durationSeconds'],1.25)
  run();rows=log.snapshot();request=next(r for r in rows if 'GetInitialData: requesting' in r['message'])
  self.assertIn('complete account snapshot',request['message']);self.assertIn('checking state after BattleRpc.BattleFinish',request['message'])
  self.assertIn('progress',request);self.assertEqual(request['progress']['path'],['Verify quest counters'])
  self.assertTrue(any('response received (1.25s)' in r['message'] for r in rows))
 def test_failed_result_preserves_partial_progress_and_stops_timer(self):
  @op.tracked('Quests',result_error=lambda value:value['error'])
  def run():
   with op.stage('Claim',0,3):self.clock+=9
   return dict(error='Receipt did not match')
  run();s=op.snapshot();self.clock+=100
  self.assertEqual(op.snapshot()['elapsedSeconds'],9);self.assertAlmostEqual(s['percent'],33.3);self.assertEqual(s['error'],'Receipt did not match');self.assertIsNone(s['etaSeconds'])
 def test_exception_marks_failure_and_cleans_thread_context(self):
  @op.tracked('Quests')
  def run():raise RuntimeError('test')
  with self.assertRaises(RuntimeError):run()
  self.assertIsNone(op._local.run);self.assertFalse(op.snapshot()['running']);self.assertIsNotNone(op.snapshot()['error']);self.assertNotEqual(op.snapshot()['percent'],100)
 def test_background_requests_do_not_advance_foreground_run(self):
  @op.tracked('Smart')
  def run():
   thread=threading.Thread(target=lambda:log.emit('PlayerRpc.GetInitialData: requesting'));thread.start();thread.join()
   self.assertEqual(op.snapshot()['requests'],0);self.assertNotIn('progress',log.snapshot()[-1])
  run()
 def test_missing_work_total_is_unknown_instead_of_a_fabricated_percent(self):
  @op.tracked('Read account')
  def run():
   self.clock+=20;self.assertIsNone(op.snapshot()['percent']);self.assertIsNone(op.snapshot()['etaSeconds'])
  run()
 def test_failed_transport_closes_request_timing_without_claiming_response(self):
  @op.tracked('Quests')
  def run():
   log.emit('BattleRpc.BattleFinish: requesting');self.clock+=25;log.emit('BattleRpc.BattleFinish: transport failed','warning')
   self.assertFalse(op.snapshot()['lastRequest']['inFlight']);self.assertEqual(op.snapshot()['lastRequest']['durationSeconds'],25)
  run();self.assertTrue(any('transport failed (25.00s)' in row['message'] for row in log.snapshot()))

if __name__=='__main__':unittest.main()
