import copy,json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from status_transport import status_response,install,benchmark,OMITTED_MARKER


def snapshot():
 result=dict(running=False,error='Server-declined',results=[dict(activity='Battle',status='unverified',reason='No authoritative result',failureDiagnostic={'code':3,'phase':'start'})],rewards=[{'id':'credits','quantity':20}],details={'Quest pass':dict(running=False,error='Unconfirmed',remaining=[{'id':'quest','current':4,'target':5}],conditions=[{'available':False}],details={'Claims':dict(objectives=[{'id':'old','tasks':[{'current':4,'target':5}]}],results=[{'activity':'claim','status':'claimed','questId':'q','rewards':[{'id':'shard','quantity':2}]}],rewardReceipts=[{'eventId':'receipt-a','rewards':[{'id':'shard','quantity':2}]}],remaining=3)})})
 profile=dict(allyCode='111111111',snapshotRevision='revision-a',objectives=[{'id':'live','current':5,'target':5}],roster=[{'instanceId':'unit-a','definition':'VADER'}],questToasts={'revision':'toast-a','complete':True},currencies=[{'type':1,'quantity':20}],energy=[{'current':100}])
 return dict(profile=profile,accountBalances={'accounts':[copy.deepcopy(profile)]},multiRun={'running':True,'accounts':[dict(allyCode='111111111',ok=False,error='Server-declined',current='Needs attention',progress={'current':'Quest pass','remaining':[1,2]},result=result)]},accountRuns={},savedAccounts=[{'allyCode':'111111111'}],operationLog=[{'id':1,'receiptId':'receipt-a','rewardItems':[{'id':'shard','quantity':2}]}],operationProgress={'stage':{'completed':1,'total':3}},nonce='test-nonce-not-real',jobControl={'id':'job-a','cancelRequested':False},liveControls={'commands':[{'id':'queued-a','status':'queued'}]})

class StatusTransportTests(unittest.TestCase):
 def test_full_keeps_every_legacy_value_and_never_mutates_original(self):
  data=snapshot();before=copy.deepcopy(data);out=status_response(data);self.assertEqual(data,before);self.assertEqual({k:v for k,v in out.items() if k!='statusTransport'},before);self.assertEqual(out['statusTransport']['view'],'full');self.assertTrue(out['statusTransport']['capabilities']['compactV1'])
 def test_only_terminal_historical_arrays_omitted_live_profiles_rewards_errors_and_queue_intact(self):
  data=snapshot();before=copy.deepcopy(data);out=status_response(data,compact=True);self.assertEqual(data,before)
  for key in ['profile','accountBalances','operationLog','operationProgress','nonce','jobControl','liveControls','savedAccounts']:self.assertEqual(out[key],before[key])
  account=out['multiRun']['accounts'][0];self.assertEqual(account['progress'],before['multiRun']['accounts'][0]['progress']);r=account['result'];stage=r['details']['Quest pass'];self.assertNotIn('remaining',stage);self.assertNotIn('conditions',stage);self.assertTrue(stage[OMITTED_MARKER]['fullRequired']);self.assertEqual(stage['error'],'Unconfirmed');claims=stage['details']['Claims'];self.assertNotIn('objectives',claims);self.assertEqual(claims['remaining'],3);self.assertEqual(claims['results'],before['multiRun']['accounts'][0]['result']['details']['Quest pass']['details']['Claims']['results']);self.assertEqual(claims['rewardReceipts'],before['multiRun']['accounts'][0]['result']['details']['Quest pass']['details']['Claims']['rewardReceipts']);self.assertEqual(r['results'],before['multiRun']['accounts'][0]['result']['results']);self.assertEqual(r['rewards'],before['multiRun']['accounts'][0]['result']['rewards']);self.assertEqual(out['statusTransport']['detailCoverage'],'historical-detail-snapshots-omitted')
 def test_missing_null_numeric_false_like_and_running_results_unchanged(self):
  for running in ['missing',None,True,0,'false']:
   data=snapshot();r=data['multiRun']['accounts'][0]['result'];r.pop('running') if running=='missing' else r.update(running=running);out=status_response(data,compact=True);self.assertEqual(out['multiRun'],data['multiRun']);self.assertEqual(out['statusTransport']['omittedHistoricalSnapshots'],{})
  self.assertIsNone(status_response(None,compact=True));self.assertEqual(status_response({'profile':None},compact=True)['profile'],None)
 def test_accounts_isolated_inflight_children_and_diagnostics_never_projected(self):
  data=snapshot();a=data['multiRun']['accounts'][0];data['accountRuns']={'222222222':{'running':False,'accounts':[dict(a,allyCode='222222222',result=copy.deepcopy(a['result']))]}};r=a['result'];r['failureDiagnostic']={'details':{'remaining':[1,2],'conditions':[3]}};r['details']['running-child']={'running':True,'objectives':[1],'remaining':[2]};out=status_response(data,compact=True);self.assertEqual(out['multiRun']['accounts'][0]['allyCode'],'111111111');self.assertEqual(out['accountRuns']['222222222']['accounts'][0]['allyCode'],'222222222');self.assertEqual(out['multiRun']['accounts'][0]['result']['failureDiagnostic'],r['failureDiagnostic']);self.assertEqual(out['multiRun']['accounts'][0]['result']['details']['running-child'],r['details']['running-child'])
 def test_future_receipts_or_failure_diagnostics_inside_archived_arrays_are_kept_whole(self):
  for entry in [{'rewardReceipts':[{'eventId':'verified-a','quantity':2}]},{'failureDiagnostic':{'code':3,'phase':'finish'}},{'eventId':'battle-a','damage':50}]:
   data=snapshot();value=[entry];data['multiRun']['accounts'][0]['result']['details']['Quest pass']['remaining']=value;out=status_response(data,compact=True);self.assertEqual(out['multiRun']['accounts'][0]['result']['details']['Quest pass']['remaining'],value)
 def test_replay_is_deterministic_and_unknown_reserved_metadata_fail_safe(self):
  data=snapshot();self.assertEqual(status_response(data,compact=True),status_response(data,compact=True));data['statusTransport']={'future':'unknown'};self.assertIs(status_response(data,compact=True),data)
 def test_outer_get_wrapper_sees_final_enrichment_and_preserves_auth_path_and_reply(self):
  class Handler:
   def __init__(self,path,allowed=True):self.path=path;self.allowed=allowed;self.out=None
   def reply(self,data,code=200):self.out=(data,code)
   def do_GET(self):
    if not self.allowed:return self.reply({'error':'Invalid host'},403)
    if self.path!='/api/status':return self.reply({'error':'unknown'},404)
    # Represents existing account/live/maintenance enrichment BEFORE outer reply.
    data=snapshot();data['maintenance']={'requested':False};return self.reply(data)
  self.assertTrue(install(Handler));self.assertFalse(install(Handler))
  for path,view in [('/api/status','full'),('/api/status?view=compact-v1','compact-v1')]:
   h=Handler(path);reply=h.reply.__func__;h.do_GET();self.assertEqual(h.path,path);self.assertIs(h.reply.__func__,reply);self.assertEqual(h.out[1],200);self.assertEqual(h.out[0]['statusTransport']['view'],view);self.assertEqual(h.out[0]['maintenance'],{'requested':False})
  for path in ['/api/status?view=compact-v2','/api/status?view=compact-v1&view=compact-v1','/other']:
   h=Handler(path);h.do_GET();self.assertEqual(h.out[1],404)
  h=Handler('/api/status?view=compact-v1',False);h.do_GET();self.assertEqual(h.out,({'error':'Invalid host'},403))
 def test_exception_restores_instance_request_and_reply(self):
  class Broken:
   def __init__(self):self.path='/api/status?view=compact-v1'
   def reply(self,*args):pass
   def do_GET(self):raise RuntimeError('fixture error')
  install(Broken);h=Broken();reply=h.reply.__func__
  with self.assertRaises(RuntimeError):h.do_GET()
  self.assertEqual(h.path,'/api/status?view=compact-v1');self.assertIs(h.reply.__func__,reply)
 def test_size_benchmark_contains_only_counts_and_top_level_shapes(self):
  data=snapshot();data['multiRun']['accounts'][0]['result']['details']['Quest pass']['remaining']=[{'description':'x'*1000} for _ in range(1000)];out=benchmark(data);self.assertGreater(out['reductionPercent'],90);text=json.dumps(out);self.assertNotIn('111111111',text);self.assertNotIn('test-nonce-not-real',text);self.assertNotIn('Server-declined',text)
if __name__=='__main__':unittest.main()
