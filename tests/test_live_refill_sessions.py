"""Offline idle-owner integration with real native account/cache/receipt wrappers."""
import copy,importlib,json,sys,threading,unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import account_updates as updates,connection,job_control,live_controls as controls
import operation_progress as progress,protocol
from protocol import field

C3='123456789'
BRILL='987654321'

def energy(current):
 return field(1,1)+field(2,100)+field(3,144)+field(4,360)+field(6,current-144)

class NativeQueueSession(protocol.Session):
 """Use Session.account itself, substituting only the network transport."""
 def __init__(self,record):
  super().__init__(record)
  self.code=record['testCode'];self.calls=[];self.enrichments=0
  self.crystals=1000;self.energy=144;self.server_time=100
  self.purchases=0;self.failure=None;self.auth_active=True
 def rpc(self,service,method,payload=b''):
  self.calls.append((service,method))
  if self.failure:raise self.failure
  if method=='IsSessionActive':return {1:[int(self.auth_active)]}
  if method=='GetInitialData':
   player=field(19,int(self.code))+field(7,'C3pee0' if self.code==C3 else 'Brill')+field(3,85)+field(2,20)+field(4,energy(self.energy))
   from farming import REFILL_CAPS
   return {2:[player],5:[field(9,field(1,2)+field(2,self.crystals))],33:[field(1,REFILL_CAPS[1])+field(3,self.purchases)+field(4,1000000)]}
  if method=='RefreshEnergy':
   self.crystals-=50;self.energy+=120;self.purchases+=1
   player=field(19,int(self.code))+field(4,energy(self.energy))
   return {2:[player],3:[field(2,field(1,field(1,2)+field(2,50)))+field(6,1)]}
  raise AssertionError('Unexpected fake RPC')
 def enrich_profile(self,profile):
  self.enrichments+=1
  raise AssertionError('Manual queue must use compact snapshots')

class FakeStore:
 def load(self,code=None):
  return dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='offline-auth',token='offline-secret',testCode=code or C3)

class LiveRefillSessionTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  for name in ('_rows','_processing','_reconciliation','_session_pool'):
   self.stack.enter_context(patch.object(controls,name,type(getattr(controls,name))()))
  self.now=1000.0;self.sessions=[]
  self.stack.enter_context(patch.object(controls.time,'monotonic',lambda:self.now))
  self.stack.enter_context(patch.object(progress,'_run',None))
  self.stack.enter_context(progress.attach(None))
  self.stack.enter_context(patch.object(job_control,'_active',None))
  self.stack.enter_context(job_control.attach(None))
  self.stack.enter_context(patch('operation_log.emit'))
  self.stack.enter_context(patch('operation_progress._emit'))
  self.stack.enter_context(patch('quest_toast_feed.attach'))
  self.stack.enter_context(patch('cantina_unlock_history.record_snapshot',return_value=None))
  self.stack.enter_context(patch('telemetry_history.record_snapshot'))
  self.stack.enter_context(patch.object(updates,'_state',None))
  self.stack.enter_context(patch.object(updates,'_lock',None))
  self.stack.enter_context(patch.object(updates,'_last_resource_balances',{}))
  self.server=SimpleNamespace(state=dict(session=None,profile=dict(allyCode=BRILL)),lock=threading.Lock())
  self.stack.enter_context(patch.dict(sys.modules,{'__main__':self.server}))
  updates.install(NativeQueueSession)
  self.real_connect=connection.connect_account
  self.connect=self.stack.enter_context(patch('connection.connect_account',side_effect=self.cold_connect))
 def factory(self,record):
  session=NativeQueueSession(record);self.sessions.append(session)
  self.assertIsNone(getattr(session,'_account_read_cache',None))
  return session
 def cold_connect(self,**kwargs):
  return self.real_connect(store=FakeStore(),session_factory=self.factory,reader_factory=lambda: self.fail('No native reader'),**kwargs)
 def command(self,code=C3,kind='energy.refill'):
  return controls.enqueue(code,kind,dict(energyType=1,expectedPrice=50) if kind=='energy.refill' else {})
 def drain(self):
  # Exact idle-worker condition: job token, no operation_progress run.
  self.assertIsNone(getattr(progress._local,'run',None))
  with job_control.scope(job_control.begin()):controls.finish_pending()
  self.assertIsNone(getattr(progress._local,'run',None))
 def first(self):
  self.command();self.drain();return self.sessions[-1]
 def test_c3_repeat_eleven_seconds_later_uses_one_connection_and_real_minted_cache(self):
  session=self.first()
  self.assertIsNotNone(session._account_read_cache)
  self.assertEqual(session._account_read_cache[2]['currencies'][0]['quantity'],950)
  self.now+=11;self.command();self.drain()
  self.assertEqual(self.connect.call_count,1)
  self.assertEqual(session.calls,[('AuthRpc','IsSessionActive'),('PlayerRpc','GetInitialData'),('StoreRpc','RefreshEnergy'),('StoreRpc','RefreshEnergy')])
  self.assertEqual(session.enrichments,0)
  self.assertEqual([row['status'] for row in controls._rows],['finished','finished'])
  self.assertEqual(session._account_read_cache[2]['currencies'][0]['quantity'],900)
  self.assertEqual(self.server.state['profile']['allyCode'],BRILL)
 def test_one_session_per_account_retains_latest_even_when_never_foreground(self):
  self.first();self.now+=11;self.command(BRILL);self.drain()
  self.now+=11;self.command(C3);self.drain()
  self.assertEqual(self.connect.call_count,2)
  self.assertEqual(set(controls._session_pool),{C3,BRILL})
  self.assertEqual([s.code for s in self.sessions],[C3,BRILL])
  self.assertEqual([s.calls.count(('StoreRpc','RefreshEnergy')) for s in self.sessions],[2,1])
 def test_cold_connection_explicitly_requests_compact(self):
  self.first();self.connect.assert_called_once_with(saved_only=True,account_id=C3,compact=True)
 def test_cold_explicit_refresh_reads_once_and_does_not_build_previews(self):
  self.command(kind='refresh');self.drain();session=self.sessions[-1]
  self.assertEqual(session.calls,[('AuthRpc','IsSessionActive'),('PlayerRpc','GetInitialData')])
  self.assertEqual(session.enrichments,0)
  self.assertEqual(controls._rows[-1]['status'],'finished')
 def test_stale_invalidated_revision_raw_and_account_mismatches_use_cold_fallback(self):
  for scenario in ('stale','future','invalidated','scope','revision','resources','raw','account','nonnative'):
   with self.subTest(scenario=scenario):
    controls._rows.clear();controls._session_pool.clear();self.connect.reset_mock()
    session=self.first();cache=session._account_read_cache
    if scenario=='stale':self.now+=301
    if scenario=='future':session._account_read_cache=(cache[0],self.now+1,cache[2])
    if scenario=='invalidated':session._account_read_cache=None
    if scenario=='scope':session._account_read_cache=(None,cache[1],cache[2])
    if scenario=='revision':cache[2]['snapshotRevision']='mismatch'
    if scenario=='resources':cache[2]['currencies'][0]['quantity']-=1
    if scenario=='raw':session._initial[5]=[field(9,field(1,2)+field(2,1))]
    if scenario=='account':cache[2]['allyCode']=BRILL
    if scenario=='nonnative':controls._session_pool[C3]=(SimpleNamespace(_initial=session._initial,_account_read_cache=cache),cache[2])
    self.command();self.drain();self.assertEqual(self.connect.call_count,2)
    self.assertIsNot(self.sessions[-1],session)
 def test_exact_300_second_marker_is_reusable_but_reuse_does_not_renew_age(self):
  session=self.first();self.now+=300
  self.assertIs(controls._pooled_account(C3)[0],session)
  self.now+=.001;self.assertIsNone(controls._pooled_account(C3))
 def test_rpc_auth_and_transport_failure_invalidate_even_read_only_cache(self):
  for failure in (protocol.RpcError(5),TimeoutError('offline-secret')):
   with self.subTest(failure=type(failure).__name__):
    controls._rows.clear();controls._session_pool.clear()
    session=self.first();session.failure=failure
    with self.assertRaises(type(failure)):session.rpc('AuthRpc','IsSessionActive')
    self.assertIsNone(session._account_read_cache);self.assertIsNone(session._account_enriched_cache)
    self.assertNotIn(C3,controls._session_pool)
 def test_false_auth_reply_invalidates_the_retained_session(self):
  session=self.first();session.auth_active=False
  self.assertEqual(session.rpc('AuthRpc','IsSessionActive'),{1:[0]})
  self.assertIsNone(session._account_read_cache);self.assertNotIn(C3,controls._session_pool)
 def test_failed_command_never_retains_a_session_or_replays(self):
  session=self.first();self.command()
  with patch('energy_refills.manual_refill',side_effect=protocol.RpcError(5)) as refill:
   self.drain();self.drain();self.assertEqual(refill.call_count,1)
  self.assertIsNone(session._account_read_cache);self.assertNotIn(C3,controls._session_pool)
  self.assertEqual(controls._rows[-1]['status'],'failed')
  self.assertNotIn('offline-secret',json.dumps(controls.public()))
 def test_returned_non_mutating_failure_also_drops_cache(self):
  session=self.first();self.command()
  with patch('energy_refills.manual_refill',return_value=(session._account_read_cache[2],dict(error='Price changed',crystalsSpent=0))):self.drain()
  self.assertIsNone(session._account_read_cache);self.assertNotIn(C3,controls._session_pool)
 def test_idle_reload_preserves_exact_session_and_private_pool_only(self):
  session=self.first();pool=controls._session_pool
  importlib.reload(controls)
  self.assertIs(controls._session_pool,pool)
  self.now+=11;self.command();self.drain();self.assertEqual(self.connect.call_count,1)
  self.assertIs(controls._session_pool[C3][0],session)
  self.assertEqual(set(controls.public()),{'supported','commands'})
  self.assertNotIn('_session_pool',self.server.state)
 def test_parent_run_is_reused_and_not_replaced(self):
  @progress.tracked('Parent fixture')
  def parent():
   run=progress._local.run;self.command();controls.finish_pending()
   self.assertIs(progress._local.run,run)
   self.assertEqual(self.sessions[-1]._account_read_cache[0],run['id'])
  parent()
 def test_pool_caps_at_64_and_newest_same_account_replaces_older_reference(self):
  @progress.tracked('Offline publication fixture')
  def publish_many():
   for number in range(65):
    code=str(100000000+number);record=FakeStore().load(code);session=self.factory(record)
    profile=session.account(compact=True);self.assertTrue(controls.remember_session(session,profile))
   replacement=self.factory(FakeStore().load('100000001'));self.now+=1
   controls.remember_session(replacement,replacement.account(compact=True))
   self.assertIs(controls._session_pool['100000001'][0],replacement)
  publish_many()
  self.assertEqual(len(controls._session_pool),64);self.assertNotIn('100000000',controls._session_pool)
 def test_resource_publish_hook_seeds_nonforeground_session_without_connect_or_rpc(self):
  state=dict(profile=dict(allyCode=BRILL),session=None,accountBalances=dict(accounts=[]))
  @progress.tracked('Native publication fixture')
  def published():
   session=self.factory(FakeStore().load(C3));session.account(compact=True)
   self.assertIs(controls._session_pool[C3][0],session)
   return session
  with patch.object(updates,'_state',state),patch.object(updates,'_lock',threading.Lock()):session=published()
  before=list(session.calls);self.assertIs(controls._pooled_account(C3)[0],session)
  self.assertEqual(session.calls,before);self.connect.assert_not_called()
  self.assertEqual(state['profile']['allyCode'],BRILL)
 def test_two_drain_callers_cannot_use_the_session_in_parallel(self):
  self.first();self.command();entered=threading.Event();release=threading.Event();finished=threading.Event()
  from energy_refills import manual_refill
  def held(*args,**kwargs):
   entered.set();self.assertTrue(release.wait(3));return manual_refill(*args,**kwargs)
  with patch('energy_refills.manual_refill',side_effect=held) as refill:
   first=threading.Thread(target=controls.finish_pending);first.start()
   try:
    self.assertTrue(entered.wait(3))
    second=threading.Thread(target=lambda:(controls.finish_pending(),finished.set()));second.start()
    self.assertFalse(finished.wait(.05))
   finally:release.set();first.join(3)
   second.join(3);self.assertFalse(first.is_alive());self.assertFalse(second.is_alive())
   self.assertEqual(refill.call_count,1)

class CompactConnectionTests(unittest.TestCase):
 def test_default_preserves_no_argument_account_call_and_compact_is_opt_in(self):
  class Session:
   def __init__(self,record):self.options=[]
   def active(self):return True
   def account(self,**kwargs):self.options.append(kwargs);return dict(name='Offline',allyCode=C3)
  for compact,expected in ((False,{}),(True,dict(compact=True))):
   session,_=connection.connect_account(store=FakeStore(),session_factory=Session,compact=compact)
   self.assertEqual(session.options,[expected])
 def test_native_link_honours_compact_and_default(self):
  class Store(FakeStore):
   def save(self,*args):pass
  class Reader:
   def sessions(self):return [FakeStore().load(C3)],0
   def close(self):pass
  class Session:
   def __init__(self,record):self.options=[]
   def active(self):return True
   def account(self,**kwargs):self.options.append(kwargs);return dict(name='Offline',allyCode=C3)
  for compact,expected in ((False,{}),(True,dict(compact=True))):
   session,_=connection.connect_account(force_native=True,store=Store(),reader_factory=Reader,session_factory=Session,compact=compact)
   self.assertEqual(session.options,[expected])

if __name__=='__main__':unittest.main()
