"""Private saved activity history, filtered reads and existing API access guards."""
import json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import cantina_event_records as records
from telemetry_history import TelemetryHistory


class CantinaRecordsTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.owner=TelemetryHistory(Path(self.temp.name)/'history.sqlite3');self.addCleanup(self.owner.close)
  self.mock=patch('telemetry_history.instance',return_value=self.owner);self.mock.start();self.addCleanup(self.mock.stop)
 def result(self):return dict(error=None,running=False,details={'Coliseum free battles':dict(results=[dict(status='score entry verified',dailyScore=12345,rank=12)],battles=2)},token='private-token',roster=[dict(id='unneeded')])
 def test_history_keeps_owned_saved_outcomes_and_filters_other_telemetry(self):
  profile=dict(allyCode='111222333',name='Player')
  self.assertTrue(records.record_result(profile,self.result(),'one',100))
  self.assertFalse(records.record_result(profile,self.result(),'one',100))
  self.owner.append('111222333','snapshot-other','snapshot',dict(source='confirmed-snapshot'),101)
  page=records.history();self.assertEqual(len(page['events']),1)
  row=page['events'][0];self.assertEqual(row['allyCode'],'111222333');self.assertEqual(row['occurredAt'],100)
  self.assertEqual(row['activity']['result']['details']['Coliseum free battles']['results'][0]['dailyScore'],12345)
  self.assertNotIn('private-token',json.dumps(page));self.assertNotIn('roster',json.dumps(page))
  self.assertEqual(records.history(page['cursor'])['events'],[])
 def test_failed_results_remain_attention_and_invalid_numeric_values_are_not_saved(self):
  result=self.result();result.update(error='Unconfirmed battle',spendingUncertain=True);result['details']['Coliseum free battles']['score']=float('nan')
  records.record_result(dict(allyCode='111222333',name='Player'),result,'failure',100)
  row=records.history()['events'][0]['activity'];self.assertFalse(row['ok'])
  self.assertIsNone(row['result']['details']['Coliseum free battles']['score'])
  self.assertFalse(records.record_result(dict(allyCode='bad'),result,'invalid',100))
 def test_cursor_bounds_and_endpoint_host_origin_checks(self):
  class Handler:
   path='/api/cantina-activity?after=0&limit=10';headers={}
   def allowed(self):return self.host_ok
   def reply(self,value,status=200):self.reply_value=value;self.reply_status=status
  server=SimpleNamespace(trusted=lambda origin:origin=='http://127.0.0.1:5185')
  handler=Handler();handler.host_ok=False;records.handle(handler,server);self.assertEqual(handler.reply_status,403)
  handler.host_ok=True;handler.headers={'Origin':'https://untrusted.test'};records.handle(handler,server);self.assertEqual(handler.reply_status,403)
  handler.headers={'Origin':'http://127.0.0.1:5185'};records.handle(handler,server);self.assertEqual(handler.reply_status,200)
  handler.path='/api/cantina-activity?after=-1';records.handle(handler,server);self.assertEqual(handler.reply_status,400)
  for after,limit in [(-1,10),(0,201),(True,10)]:
   with self.assertRaises(ValueError):records.history(after,limit)
 def test_idle_adapter_preserves_all_other_get_routes_and_does_not_stack(self):
  class Handler:
   def do_GET(self):return 'original'
  server=SimpleNamespace(Handler=Handler)
  with patch.dict(sys.modules,{'__main__':server}),patch.object(records,'handle',return_value='activity'):
   records.install();records.install();handler=Handler();handler.path='/api/other';self.assertEqual(handler.do_GET(),'original')
   handler.path='/api/cantina-activity';self.assertEqual(handler.do_GET(),'activity')
 def test_non_connected_test_sessions_cannot_pollute_the_real_activity_store(self):
  self.assertFalse(records.record(SimpleNamespace(),dict(allyCode='111222333'),self.result()))
  self.assertEqual(records.history()['events'],[])


if __name__=='__main__':unittest.main()
