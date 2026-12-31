"""Offline guild queue ownership, sent-once journal and real Smart wrapper tests."""
import copy,io,json,os,sys,tempfile,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import guild_live_commands as guild,live_controls as controls,job_control,account_updates,smart
from protocol import field,decode,first,account_snapshot
from test_guild_management import Session,member,native_guild
from snapshot_native_fixture import NativeFixture

CODE='123456789'
def intent(action='promote',**options):return dict(action=action,guildId='guild',actorCode=CODE,**(options or {'playerId':'member'}))

class GuildLiveTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(patch.dict(os.environ,{'LOCALAPPDATA':self.temp.name}))
  self.stack.enter_context(patch('urllib.request.OpenerDirector.open',side_effect=AssertionError('No live transport')))
  self.stack.enter_context(patch('private_run_log.append'))
  self.stack.enter_context(patch('telemetry_history.record_snapshot'))
  self.stack.enter_context(patch('telemetry_history.record_grants'))
  self.stack.enter_context(patch('cantina_dashboard.note_guild'))
  controls._rows.clear();controls._processing.clear();controls._reconciliation.clear();controls._session_pool.clear()
  self.addCleanup(controls._rows.clear);self.addCleanup(controls._reconciliation.clear)
 def command(self,payload=None,request='click'):return controls.enqueue(CODE,'guild.manage',payload or intent(),request)
 def test_validate_identity_options_and_exact_payload_dedup(self):
  first_command=self.command();self.assertEqual(self.command(request='other')['id'],first_command['id'])
  different=self.command(intent('demote',playerId='officer'),'second');self.assertNotEqual(different['id'],first_command['id'])
  for payload in [dict(intent(),actorCode='987654321'),dict(intent(),extra=True),dict(intent(),action='unknown')]:
   with self.assertRaises(ValueError):self.command(payload,'bad')
  with self.assertRaises(ValueError):controls.enqueue(CODE,'guild.view',{'spend':True})
  with self.assertRaises(ValueError):controls.enqueue(CODE,'guild.view',{},'click')
 def test_queued_cancel_is_account_bound_and_cannot_cancel_a_running_write(self):
  row=self.command()
  with self.assertRaises(ValueError):controls.cancel('987654321',row['id'])
  self.assertEqual(controls.cancel(CODE,row['id'])['status'],'cancelled');self.assertFalse(controls.pending(CODE))
  row=self.command(request='another');controls._rows[-1]['status']='running'
  with self.assertRaisesRegex(ValueError,'already running'):controls.cancel(CODE,row['id'])
 def test_write_is_deferred_during_snapshot_and_read_does_not_replace_profile(self):
  s=Session();s._smart_snapshot=SimpleNamespace(valid=True)
  command=self.command();read=controls.enqueue(CODE,'guild.view',{},'read');profile=dict(allyCode=CODE,name='Owner',currencies=[{'type':2,'quantity':99}])
  returned=controls.planning_boundary(s,profile)
  self.assertIs(returned,profile);self.assertEqual(s.snapshots,0)
  self.assertEqual([m for _,m,_ in s.calls],['GetGuild'])
  self.assertEqual(controls._rows[0]['status'],'queued');self.assertEqual(controls._rows[1]['status'],'finished')
  self.assertFalse(guild.journal(CODE));self.assertEqual(controls._rows[1]['result']['management']['memberRole'],'Leader')
 def test_pending_receipts_quarantine_or_invalid_snapshot_do_not_read_or_mutate(self):
  for attributes in [dict(_resource_receipt_batch=SimpleNamespace(pending=1)),dict(_smart_snapshot=SimpleNamespace(valid=False)),dict(_smart_task_failure_run=SimpleNamespace(quarantined=True))]:
   with self.subTest(attributes=attributes):
    controls._rows.clear();controls.enqueue(CODE,'guild.view');s=Session()
    for key,value in attributes.items():setattr(s,key,value)
    controls.planning_boundary(s,dict(allyCode=CODE));self.assertFalse(s.calls);self.assertTrue(controls.pending(CODE))
 def test_confirmed_write_is_journalled_before_dispatch_and_returns_typed_result(self):
  after=native_guild().replace(field(2,member('member')),field(2,member('member',3)))
  class Observed(Session):
   def rpc(self,service,method,payload):
    if method=='PromoteMember':self.proof=guild.journal(CODE)
    return super().rpc(service,method,payload)
  s=Observed(after=after);self.command();controls.boundary(s,dict(allyCode=CODE))
  self.assertEqual(s.proof['status'],'dispatching');self.assertEqual(s.proof['intent'],intent())
  self.assertEqual(guild.journal(CODE)['status'],'confirmed');self.assertFalse(guild.uncertain(CODE))
  self.assertEqual([m for _,m,_ in s.calls],['GetGuild','PromoteMember','GetGuild']);self.assertEqual(s.snapshots,1)
  self.assertEqual(controls._rows[0]['status'],'finished');self.assertNotIn('initial',json.dumps(controls.public()))
 def test_lost_finish_never_replays_and_only_exact_fresh_postcondition_settles(self):
  s=Session();self.command()
  with self.assertRaises(controls.LiveCommandError):controls.boundary(s,dict(allyCode=CODE))
  self.assertTrue(guild.uncertain(CODE));self.assertEqual([m for _,m,_ in s.calls].count('PromoteMember'),1)
  for kind,payload in [('guild.manage',intent()),('energy.refill',dict(energyType=1,expectedPrice=50))]:
   with self.assertRaises(ValueError):controls.enqueue(CODE,kind,payload,'new')
  _,result=guild.view(s,CODE);self.assertTrue(result['management']['commandReconciliationRequired']);self.assertTrue(guild.uncertain(CODE))
  s.after=native_guild().replace(field(2,member('member')),field(2,member('member',3)))
  _,result=guild.view(s,CODE);self.assertFalse(result['management']['commandReconciliationRequired']);self.assertFalse(guild.uncertain(CODE))
  self.assertEqual([m for _,m,_ in s.calls].count('PromoteMember'),1)
 def test_cancellation_before_dispatch_and_after_dispatch_have_distinct_guards(self):
  class Cancelled(Session):
   def rpc(self,service,method,payload):
    if method==self.fail:raise job_control.JobCancelled()
    return super().rpc(service,method,payload)
  for method,uncertain in [('GetGuild',False),('PromoteMember',True)]:
   with self.subTest(method=method):
    path=guild._path(CODE)
    if path.exists():path.unlink()
    controls._rows.clear();self.command();s=Cancelled();s.fail=method
    with self.assertRaises(job_control.JobCancelled):controls.boundary(s,dict(allyCode=CODE))
    self.assertEqual(guild.uncertain(CODE),uncertain);self.assertEqual(controls._rows[0]['reconciliationRequired'],uncertain)
 def test_stale_actor_and_nonleader_fail_before_dispatch_and_do_not_journal(self):
  for s in [Session(native_guild(role=2)),Session()]:
   if s.before==native_guild():s._initial[2]=[field(19,987654321)]
   with self.assertRaises((ValueError,RuntimeError)):guild.change(s,CODE,dict(id='offline',payload=intent()))
   self.assertTrue(all(m=='GetGuild' for _,m,_ in s.calls));self.assertIsNone(guild.journal(CODE))
 def test_journal_write_failure_prevents_native_mutation_and_unknown_journal_blocks(self):
  s=Session()
  with patch.object(guild,'_save',side_effect=OSError('fixture disk error')):
   with self.assertRaises(OSError):guild.change(s,CODE,dict(id='offline',payload=intent()))
  self.assertEqual([m for _,m,_ in s.calls],['GetGuild'])
  path=guild._path(CODE);path.parent.mkdir(parents=True,exist_ok=True);path.write_text('{broken',encoding='utf8')
  self.assertTrue(guild.uncertain(CODE))
  with self.assertRaises(ValueError):self.command()
 def test_success_request_replay_after_process_queue_loss_only_reads(self):
  after=native_guild().replace(field(2,member('member')),field(2,member('member',3)))
  s=Session(after=after);self.command();controls.boundary(s,dict(allyCode=CODE));controls._rows.clear()
  self.command();controls.boundary(s,dict(allyCode=CODE));self.assertEqual([m for _,m,_ in s.calls].count('PromoteMember'),1)
 def test_cached_display_has_exact_owner_no_rpc_and_cannot_grant_leader_controls(self):
  s=Session();state={'_accountInspection':{CODE:dict(profile=dict(allyCode=CODE,serverTime=100),initial=s._initial)}}
  with patch('cantina_dashboard.load',return_value=dict(guilds={})):
   result=guild.cached(state,threading.Lock(),CODE)
   self.assertTrue(result['management']['readOnlyCached']);self.assertFalse(result['management']['canEdit']);self.assertFalse(s.calls)
   state['_accountInspection'][CODE]['initial'][2]=[field(19,987654321)]
   self.assertIsNone(guild.cached(state,threading.Lock(),CODE))
 def test_manual_read_failure_isolated_without_overwriting_active_smart_progress(self):
  controls.enqueue(CODE,'guild.view');s=Session();s.rpc=lambda *args:(_ for _ in ()).throw(TimeoutError('token=private'))
  returned=controls.planning_boundary(s,dict(allyCode=CODE,name='Owner'))
  self.assertEqual(returned['allyCode'],CODE);self.assertEqual(controls._rows[0]['status'],'failed')
  self.assertNotIn('private',json.dumps(controls.public()))
 def test_http_one_actor_validation_is_atomic_and_upgrade_does_not_wrap_worker_twice(self):
  class Handler:
   def allowed(self):return True
   def reply(self,data,code=200):return code,data
   def do_GET(self):return self.reply({'busy':True})
   def do_POST(self):return 'original'
  launch=lambda *args:(_ for _ in ()).throw(AssertionError('No concurrent worker'))
  server=SimpleNamespace(PORT=5185,Handler=Handler,NONCE='nonce',lock=threading.Lock(),state={'busy':True},saved_accounts=lambda:[{'allyCode':CODE},{'allyCode':'987654321'}],launch_worker=launch)
  with patch.dict(sys.modules,{'__main__':server}):controls.install()
  installed=server.launch_worker;Handler._live_controls_installed=True
  with patch.dict(sys.modules,{'__main__':server}):controls.install()
  self.assertIs(server.launch_worker,installed)
  handler=Handler();handler.path='/api/live-controls';raw=json.dumps(dict(allyCodes=[CODE,'987654321'],kind='guild.manage',payload=intent())).encode()
  handler.headers={'Origin':'http://127.0.0.1:5185','X-Companion-Nonce':'nonce','Content-Length':str(len(raw))};handler.rfile=io.BytesIO(raw)
  self.assertEqual(handler.do_POST()[0],400);self.assertFalse(controls._rows)

class GuildSmartSession(NativeFixture):
 def initial(self):
  value=super().initial();value[40]=[field(1,field(1,'guild')+field(2,'Offline guild'))+field(2,field(1,'fixture-id')+field(4,2)+field(21,'nucleus'))];return value
 def rpc(self,service,method,payload=b''):
  if method in ('GetGuild','GetBatchNucleusPlayerPreview'):
   self.calls.append(method);self._last_rpc_updates=[]
   if method=='GetGuild':return {1:list(self.initial()[40])}
   return {1:[field(1,'Fixture guild member')+field(2,85)+field(5,'fixture-id')+field(6,'nucleus')]}
  return super().rpc(service,method,payload)

class RealSmartBoundaryTests(unittest.TestCase):
 setUp=GuildLiveTests.setUp
 def test_real_smart_scope_executes_guild_read_after_stage_and_never_admin_or_refill(self):
  s=GuildSmartSession();code='111222333';read=controls.enqueue(code,'guild.view',{},'read')
  controls.enqueue(code,'guild.manage',dict(intent(),actorCode=code),'change');controls.enqueue(code,'energy.refill',dict(energyType=1,expectedPrice=50),'refill')
  calls=[]
  def stage(*args,**kwargs):
   calls.append('inside');self.assertNotIn('GetGuild',s.calls)
   self.assertIsNotNone(s._smart_snapshot);self.assertTrue(s._smart_snapshot.valid)
   calls.append('done');return account_snapshot(s),dict(results=[],claimed=0)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='offline-guild-smart'),patch.object(smart.free_rewards,'claim_all_free',side_effect=stage):
   profile,result=smart.run(s,dict(steps=['free'],autoResources=False,galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,eventsRoutine=False,raidRoutine=False,shipmentRoutine=False),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(calls,['inside','done'])
  self.assertEqual(s.calls.count('GetInitialData'),2);self.assertEqual(s.calls.count('GetGuild'),1);self.assertEqual(s.calls.count('GetBatchNucleusPlayerPreview'),1)
  self.assertNotIn('PromoteMember',s.calls);self.assertNotIn('RefreshEnergy',s.calls)
  self.assertEqual([row['status'] for row in controls._rows],['finished','queued','queued']);self.assertEqual(profile['allyCode'],code)
  self.assertEqual(result['snapshotStats']['fallbacks'],0);self.assertIsNone(s._smart_snapshot)

if __name__=='__main__':unittest.main()
