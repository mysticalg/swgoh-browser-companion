import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from telemetry_history import TelemetryHistory

class TelemetryTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.history=TelemetryHistory(Path(self.temp.name)/'history.sqlite3',per_account=5,total=8)
 def tearDown(self):self.history.close();self.temp.cleanup()
 def profile(self,code='111222333',revision='r1',quantity=100):
  return dict(allyCode=code,snapshotRevision=revision,syncedAt=1800000000+int(revision[1:]),level=41,name='Account',currencies=[dict(type=1,quantity=quantity)],inventoryItems=[dict(category='Gear',id='a',quantity=10)],objectives=[dict(id='q',claimed=False,tasks=[dict(id='task',current=1,target=3)])],session='must not persist',nonce='must not persist')
 def test_snapshots_deduplicate_and_report_deltas_and_claim_transitions(self):
  p=self.profile();self.assertTrue(self.history.snapshot(p));self.assertFalse(self.history.snapshot(p));p=self.profile(revision='r2',quantity=130);p['inventoryItems']=[];p['objectives'][0]['claimed']=True;p['objectives'][0]['tasks'][0]['current']=3;self.history.snapshot(p)
  events=self.history.history()['events'];self.assertEqual(len(events),2);self.assertTrue(events[0]['baseline']);self.assertEqual(events[0]['deltas'],[]);self.assertEqual(events[1]['claims'],['q']);self.assertEqual(events[1]['questProgress'][0]['gained'],2);self.assertEqual(events[1]['deltas'][0]['gained'],30);self.assertTrue(any(row['spent']==10 for row in events[1]['deltas']));self.assertNotIn('must not persist',json.dumps(events));self.assertFalse(self.history.snapshot(self.profile()))
 def test_receipts_are_separate_identified_events_and_survive_reopening(self):
  items=[dict(category='Gear',id='a',quantity=5)];self.assertTrue(self.history.grants('111222333','receipt-a',items,1800000000,revision='r1'));self.assertFalse(self.history.grants('111222333','receipt-a',items,1800000001));reopened=TelemetryHistory(self.history.path);self.assertFalse(reopened.grants('111222333','receipt-a',items));event=reopened.history()['events'][0];self.assertEqual(event['verifiedRevision'],'r1');self.assertEqual(event['items'][0]['quantity'],5);reopened.close()
 def test_account_filter_retention_and_malformed_events(self):
  for i in range(10):self.history.append('111222333',f'a{i}','snapshot',{},1800000000+i)
  self.history.append('444555666','other','snapshot',{},1800000011);rows=self.history.history(after=1);self.assertTrue(rows['retentionGap']);self.assertEqual(len(self.history.history(code='111222333')['events']),5);self.assertEqual(len(self.history.history(code='444555666')['events']),1)
  with self.assertRaises(ValueError):self.history.append('no-account','id','snapshot',{})
  with self.assertRaises(ValueError):self.history.grants('111222333','',[])
  with self.assertRaises(ValueError):self.history.battle(dict(source='local-preview',confirmed=False))
  with self.assertRaises(ValueError):self.history.battle(dict(source='confirmed-battle-result',confirmed=True,eventId='b',allyCode='111222333',metrics={'kills':-1}))
 def test_authoritative_combat_schema_is_extensible_without_zero_filling_missing_metrics(self):
  event=dict(source='confirmed-battle-result',confirmed=True,eventId='battle-a',allyCode='111222333',occurredAt=1800000000,metrics=dict(kills=3,damageDealt=500));self.assertTrue(self.history.battle(event));self.assertFalse(self.history.battle(event));metrics=self.history.history()['events'][0]['metrics'];self.assertEqual(metrics['kills'],3);self.assertNotIn('healing',metrics)

if __name__=='__main__':unittest.main()
