"""Daily scheduling, restart receipts and actual account call counts."""
import sys,json,threading,tempfile,unittest,subprocess,os
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import shipment_watcher_runtime as w
import shop
from protocol import field

class Session:
 def __init__(self,ally='123456789'):
  self._initial={2:[field(19,int(ally))]};self.profile=dict(allyCode=ally,serverTime=1000000,currencies=[dict(type=1,quantity=1000),dict(type=2,quantity=100)]);self.refreshes=0;self.fail=False
 def account(self):
  self.refreshes+=1
  if self.fail:raise RuntimeError('private transport detail')
  return self.profile

class ShipmentWatcherTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close);directory=self.stack.enter_context(tempfile.TemporaryDirectory())
  for name,value in dict(_path=Path(directory)/'watcher.json',enabled=True,seen=set(),attempts={},checks={},errors={}).items():self.stack.enter_context(patch.object(w,name,value))
  self.session=Session();self.state=dict(busy=False,connected=True,session=self.session,profile=self.session.profile,actionResults={});self.lock=threading.Lock()
  self.stack.enter_context(patch.object(w,'_state',self.state));self.deals=self.stack.enter_context(patch.object(w.relic_deals,'deals',return_value=[]))
  self.stack.enter_context(patch('maintenance_gate.public',return_value={'requested':False}))
 def test_requested_handoff_does_not_launch_a_background_account_request(self):
  with patch('maintenance_gate.public',return_value={'requested':True}):
   self.assertFalse(w.tick(self.state,self.lock,1000000))
  self.assertEqual(self.session.refreshes,0);self.assertFalse(self.state['busy']);self.assertEqual(w.attempts,{})
 def test_handoff_arriving_between_outer_check_and_busy_lock_blocks_background_work(self):
  with patch('maintenance_gate.public',side_effect=[{'requested':False},{'requested':True}]):
   self.assertFalse(w.tick(self.state,self.lock,1000000))
  self.assertEqual(self.session.refreshes,0);self.assertFalse(self.state['busy']);self.assertEqual(w.attempts,{})
 def test_1440_local_wakeups_make_one_account_request_then_next_day_is_due(self):
  start=1000000
  for minute in range(1440):self.assertEqual(w.tick(self.state,self.lock,start+minute*60),minute==0)
  self.assertEqual(self.session.refreshes,1)
  self.assertEqual(w.public()['nextCheck'],start+86400)
  self.assertTrue(w.tick(self.state,self.lock,start+86400));self.assertEqual(self.session.refreshes,2)
 def test_restart_preserves_per_account_daily_deadline(self):
  w.tick(self.state,self.lock,1000000);saved=w.load()
  with patch.object(w,'attempts',w.timestamps(saved['attempts'])),patch.object(w,'checks',w.timestamps(saved['checks'])):
   self.assertFalse(w.tick(self.state,self.lock,1000060));self.assertEqual(w.public()['lastCheck'],1000000)
  self.assertEqual(self.session.refreshes,1)
 def test_disconnected_busy_disabled_or_unknown_account_never_refreshes(self):
  for changes in (dict(connected=False),dict(busy=True),dict(profile=None)):
   with patch.dict(self.state,changes):self.assertFalse(w.tick(self.state,self.lock,1000000))
  with patch.object(w,'enabled',False):self.assertFalse(w.tick(self.state,self.lock,1000000))
  self.assertEqual(self.session.refreshes,0)
 def test_failure_is_persisted_and_cannot_retry_every_minute_or_after_restart(self):
  self.session.fail=True;self.assertTrue(w.tick(self.state,self.lock,1000000));self.assertFalse(self.state['busy'])
  self.assertFalse(w.tick(self.state,self.lock,1000060));self.assertEqual(self.session.refreshes,1)
  self.assertNotIn('private',w.public()['error'])
  with patch.object(w,'attempts',w.timestamps(w.load()['attempts'])):self.assertFalse(w.tick(self.state,self.lock,1000120))
 def test_explicit_check_now_can_retry_and_resets_next_daily_deadline(self):
  w.tick(self.state,self.lock,1000000)
  with patch.object(w,'enabled',False),patch.object(w.time,'time',return_value=1000060):_,result=w.check_now(self.session,{},lambda _:None)
  self.assertEqual(self.session.refreshes,2);self.assertEqual(result['nextCheck'],1086460)
  self.assertFalse(w.tick(self.state,self.lock,1086400));self.assertTrue(w.tick(self.state,self.lock,1086460))
 def test_account_switch_uses_its_own_deadline_without_requesting_identity(self):
  w.tick(self.state,self.lock,1000000);other=Session('987654321');self.state.update(session=other,profile=other.profile)
  self.assertTrue(w.tick(self.state,self.lock,1000060));self.assertEqual(other.refreshes,1)
  self.state.update(session=self.session,profile=self.session.profile);self.assertFalse(w.tick(self.state,self.lock,1000120))
 def test_buyer_reuses_checked_snapshot_and_receipts_only_record_attempted_offers(self):
  rows=[dict(key=id,endTime=1001000,price=10,currency=1) for id in ('bought','not-attempted')];self.deals.return_value=rows
  result=dict(results=[dict(offerKey='bought',status='purchased')],error=None,running=False)
  with patch.object(w.shop,'buy',return_value=(self.session.profile,result)) as buy:
   w.tick(self.state,self.lock,1000000)
   self.assertIs(buy.call_args.kwargs['initial_profile'],self.session.profile);self.assertEqual(self.session.refreshes,1)
   self.assertEqual(buy.call_args.args[1]['limits']['2'],0)
   with patch.object(w.time,'time',return_value=1000060):w.check_now(self.session,{},lambda _:None)
   self.assertEqual(buy.call_args.args[1]['offerKeys'],['not-attempted'])
 def test_crystal_offer_is_never_purchased_even_if_passed_as_a_deal(self):
  self.deals.return_value=[dict(key='crystal',endTime=0,price=1,currency=2)]
  with patch.object(w.shop,'buy') as buy:w.tick(self.state,self.lock,1000000)
  buy.assert_not_called()
 def test_preloaded_shop_snapshot_still_refreshes_after_purchase(self):
  s=self.session;s._initial={};calls=[]
  def rpc(service,method,payload):calls.append(method);s.profile['currencies'][0]['quantity']-=100;return {}
  s.rpc=rpc
  row=dict(key='offer',name='Gear',price=100,currency=1,quantity=1,kind='shipment',shipmentType=2,id='item',iconType=2)
  with patch.object(shop,'offers',return_value=[row]):_,result=shop.buy(s,dict(limits={'1':100}),lambda _:None,initial_profile=s.profile)
  self.assertEqual(calls,['BuyShipmentItem']);self.assertEqual(s.refreshes,1)
  self.assertEqual(result['results'][0]['status'],'purchased');self.assertEqual(result['results'][0]['offerKey'],'offer')
 def test_repeated_start_has_one_worker_and_stop_wakes_it_without_game_calls(self):
  with patch.object(w,'_thread',None),patch.object(w,'_stop',threading.Event()):
   try:
    w.start(self.state,self.lock);worker=w._thread;w.start(self.state,self.lock)
    self.assertIs(w._thread,worker);self.assertTrue(w.stop());self.assertFalse(worker.is_alive())
   finally:w.stop()
  self.assertEqual(self.session.refreshes,0)
 def test_changed_account_identity_blocks_purchase(self):
  self.session.profile=Session('987654321').profile
  with patch.object(w.shop,'buy') as buy:self.assertTrue(w.tick(self.state,self.lock,1000000))
  buy.assert_not_called();self.assertFalse(self.state['busy']);self.assertEqual(w.public()['lastCheck'],0)
 def test_legacy_feature_upgrade_quiets_old_worker_and_keeps_one_daily_worker(self):
  script='''
import sys,types,importlib,importlib.util,threading,json
from pathlib import Path
helper=Path.cwd()/'helper';sys.path.insert(0,str(helper))
old=types.ModuleType('shipment_watcher');old.__spec__=importlib.util.spec_from_file_location('shipment_watcher',helper/'shipment_watcher.py')
exec("enabled=True\\ncalls=[]\\ndef legacy_tick():\\n if enabled:calls.append('account')",old.__dict__)
legacy_tick=old.legacy_tick;legacy_tick();sys.modules['shipment_watcher']=old
main=sys.modules['__main__'];main.PORT=5185;main.lock=threading.Lock();main.state=dict(profile={'allyCode':'123456789'},connected=False,busy=False,session=None,actionResults={})
import actions
for _ in range(3):importlib.reload(actions)
for _ in range(1440):legacy_tick()
import shipment_watcher,shipment_watcher_runtime as daily
assert shipment_watcher.enabled is False
assert daily.enabled is True
assert len(old.calls)==1
assert daily._thread.is_alive()
assert len([t for t in threading.enumerate() if t is not threading.main_thread()])==1
assert shipment_watcher.public()['intervalSeconds']==86400
assert daily.stop()
print(json.dumps({'legacyCalls':len(old.calls),'dailyInterval':86400}))
'''
  env=dict(os.environ,LOCALAPPDATA=str(w._path.parent))
  result=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1],env=env,capture_output=True,text=True,timeout=30)
  self.assertEqual(result.returncode,0,result.stderr);self.assertEqual(json.loads(result.stdout),dict(legacyCalls=1,dailyInterval=86400))

if __name__=='__main__':unittest.main()
