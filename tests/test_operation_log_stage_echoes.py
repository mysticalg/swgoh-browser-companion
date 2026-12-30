import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import operation_progress as op,operation_log as log
class StageEchoTests(unittest.TestCase):
 def setUp(self):
  log._rows.clear();op._local.run=None;op._local.frames=[];op._local.account_name=None
 def messages(self):return [r['message'] for r in log.snapshot()]
 def test_start_finish_remain_while_bare_relay_and_working_labels_are_removed(self):
  @op.tracked('Smart')
  def run():
   with op.account('Flingy'),op.stage('Data-card quests',0,1):
    log.emit('Data-card quests');log.emit('[Flingy] Data-card quests');log.emit('Working: Data-card quests')
    log.emit('Card reward received','success');log.emit('StoreRpc.BuyItem: requesting');log.emit('StoreRpc.BuyItem: response received')
  run();m=self.messages();self.assertEqual(sum(s.startswith('Starting: Data-card') for s in m),1);self.assertEqual(sum(s.startswith('Finished: Data-card') for s in m),1)
  self.assertNotIn('Data-card quests',m);self.assertNotIn('[Flingy] Data-card quests',m);self.assertNotIn('Working: Data-card quests',m)
  self.assertIn('Card reward received',m);self.assertEqual(sum('StoreRpc.BuyItem' in s for s in m),2)
 def test_meaningful_subprogress_is_logged_once_without_echo(self):
  @op.tracked('Smart')
  def run():
   with op.account('A'),op.stage('Farming',0,1):
    op.observe(dict(current='SIM 3 of 10'));log.emit('[A] SIM 3 of 10');op.observe(dict(current='SIM 4 of 10'));log.emit('[A] SIM 4 of 10')
  run();m=self.messages();self.assertIn('Working: SIM 3 of 10',m);self.assertIn('Working: SIM 4 of 10',m);self.assertNotIn('[A] SIM 3 of 10',m)
 def test_warnings_rewards_and_other_accounts_are_never_suppressed(self):
  @op.tracked('Smart')
  def run():
   with op.account('A'),op.stage('Quests',0,1):
    log.emit('Quests','warning');log.emit('Quests',reward_items=[dict(name='Shard',quantity=1)]);log.emit('[B] Quests')
  run();rows=log.snapshot();self.assertTrue(any(r['message']=='Quests' and r['level']=='warning' for r in rows));self.assertTrue(any(r.get('rewardItems') for r in rows));self.assertIn('[B] Quests',self.messages())
 def test_identical_stages_on_different_passes_keep_each_start_finish(self):
  @op.tracked('Smart')
  def run():
   for i in range(2):
    with op.stage('Quest pass',i,2):log.emit('Quest pass')
  run();self.assertEqual(sum(s.startswith('Starting: Quest pass') for s in self.messages()),2);self.assertEqual(sum(s.startswith('Finished: Quest pass') for s in self.messages()),2)
 def test_old_cached_stage_echoes_are_hidden_without_modifying_audit_rows(self):
  rows=[dict(id=i,time=1,level='info',message=m,accountName='A',progress=dict(path=['Quests'])) for i,m in enumerate(('Starting: Quests','Quests','[A] Quests','Finished: Quests (1s)'),1)]
  log._rows.extend(rows)
  self.assertEqual(self.messages(),['Starting: Quests','Finished: Quests (1s)'])
  self.assertEqual(len(log._rows),4)
 def test_unscoped_events_keep_their_messages(self):
  log.emit('Quests');log.emit('Quests');self.assertEqual(self.messages(),['Quests','Quests'])
if __name__=='__main__':unittest.main()
