import copy,sys,threading,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import account_updates as updates

class AccountUpdateTests(unittest.TestCase):
 def setUp(self):
  self.balance_patch=patch.object(updates,'_last_resource_balances',{});self.balance_patch.start()
  class Session:
   def __init__(self):self.reads=0;self.balance=100;self.fail=False;self.enrichments=0
   def rpc(self,service,method):
    if self.fail:raise RuntimeError('Uncertain response')
   def account(self,compact=False):
    self.rpc('PlayerRpc','GetInitialData');self.reads+=1
    p=dict(allyCode='123',currencies=[dict(type=2,quantity=self.balance)],energy=[dict(type=1,current=50)],syncedAt=100,serverTime=100,roster=[])
    return p if compact else self.enrich_profile(p)
   def enrich_profile(self,p):
    self.enrichments+=1
    self.observed=copy.deepcopy(state['profile']);p['quests']=['enriched'];return p
  self.session=Session();self.state=state=dict(connected=True,session=self.session,profile=dict(allyCode='123',quests=['keep'],snapshotRevision='old'))
  updates.install(Session);updates.bind(state,threading.Lock())
  self.scope='run1';self.now=10
  self.scope_patch=patch.object(updates,'operation_scope',lambda:self.scope);self.scope_patch.start()
  self.clock_patch=patch.object(updates.time,'monotonic',lambda:self.now);self.clock_patch.start()
 def tearDown(self):
  self.scope_patch.stop();self.clock_patch.stop();self.balance_patch.stop();updates.bind(None,None)
 def test_fresh_snapshot_clears_balance_error_without_erasing_run_failure(self):
  self.state['accountBalances']=dict(accounts=[dict(allyCode='123',error='Earlier balance refresh failed')])
  self.state['multiRun']=dict(accounts=[dict(allyCode='123',error='Activity stopped',ok=False)])
  self.session.account(compact=True)
  row=self.state['accountBalances']['accounts'][0]
  self.assertNotIn('error',row)
  self.assertEqual(row['currencies'][0]['quantity'],100)
  self.assertEqual(self.state['multiRun']['accounts'][0]['error'],'Activity stopped')
  self.assertFalse(self.state['multiRun']['accounts'][0]['ok'])
 def test_resources_are_published_before_enrichment_without_replacing_quest_state(self):
  self.session.balance=87;profile=self.session.account()
  self.assertEqual(self.session.observed['currencies'][0]['quantity'],87)
  self.assertEqual(self.session.observed['quests'],['keep'])
  self.assertEqual(self.session.observed['snapshotRevision'],'old')
  self.assertEqual(profile['balanceRevision'],profile['snapshotRevision'])
  self.assertEqual(self.session.reads,1)
 def test_cantina_history_uses_existing_read_and_reaches_profile_balance_and_cached_returns(self):
  evidence=dict(source='confirmed-owned-additions',baselineEstablished=True,events=[])
  with patch('cantina_unlock_history.record_snapshot',return_value=evidence) as observe:
   first=self.session.account(compact=True);cached=self.session.account(compact=True)
  self.assertEqual(observe.call_count,1);self.assertEqual(self.session.reads,1)
  for profile in [first,cached,self.state['profile'],self.state['accountBalances']['accounts'][0]]:
   self.assertEqual(profile['cantinaUnlockHistory'],evidence)
  import account_balances
  row=account_balances.summary({**first,'roster':[dict(definition='VADER')],'rosterCount':1})
  self.assertEqual(row['cantinaUnlockHistory'],evidence);self.assertEqual(row['roster'],[dict(definition='VADER')]);self.assertEqual(row['snapshotRevision'],first['snapshotRevision'])
 def test_unchanged_compact_reads_reuse_a_copy_across_planning_but_expire(self):
  a=self.session.account(compact=True);a['currencies'][0]['quantity']=999
  self.assertEqual(self.session.account(compact=True)['currencies'][0]['quantity'],100)
  self.assertEqual(self.session.reads,1)
  self.now+=120;self.session.account(compact=True);self.assertEqual(self.session.reads,1)
  self.now+=180;self.session.account(compact=True);self.assertEqual(self.session.reads,2)
  self.scope='run2';self.session.account(compact=True);self.assertEqual(self.session.reads,3)
 def test_confirmed_toast_feed_survives_public_resource_merge_and_cached_return(self):
  evidence=dict(source='confirmed-objectives',allyCode='123',revision='test',complete=True,quests=[])
  def attach(session,profile):profile['questToasts']=copy.deepcopy(evidence)
  with patch('quest_toast_feed.attach',side_effect=attach) as observe:
   first=self.session.account(compact=True);cached=self.session.account(compact=True)
  self.assertEqual(observe.call_count,1);self.assertEqual(self.session.reads,1)
  for profile in (first,cached,self.state['profile'],self.state['accountBalances']['accounts'][0]):self.assertEqual(profile['questToasts'],evidence)
  import account_balances
  self.assertEqual(account_balances.summary(first)['questToasts'],evidence)
 def test_replaced_protocol_methods_are_rewrapped_despite_retained_class_version(self):
  cls=type(self.session);base=cls._account_updates_base_account
  def new_account(session,compact=False):
   result=base(session,compact=compact);result['newProtocolMethod']=True;return result
  def new_rpc(session,*args,**kwargs):return None
  cls.account=new_account;cls.rpc=new_rpc
  updates.install(cls)
  result=self.session.account(compact=True)
  self.assertTrue(result['newProtocolMethod']);self.assertEqual(self.session.reads,1)
  self.assertEqual(cls.account._account_updates_wrapper_version,updates._INSTALL_VERSION)
  self.assertEqual(cls.rpc._account_updates_wrapper_version,updates._INSTALL_VERSION)
  wrapped=cls.account;updates.install(cls);self.assertIs(cls.account,wrapped)
 def test_no_cache_outside_run_and_full_refresh_reuses_only_within_operation(self):
  self.scope=None
  self.session.account(compact=True);self.session.account(compact=True)
  self.assertEqual(self.session.reads,2)
  self.scope='run';self.session.account();self.session.account()
  self.assertEqual(self.session.reads,3)
 def test_successful_and_uncertain_writes_force_fresh_verification(self):
  self.session.account(compact=True)
  self.session.rpc('StoreRpc','BuyItem');self.session.balance=70
  self.assertEqual(self.session.account(compact=True)['currencies'][0]['quantity'],70)
  self.session.fail=True
  with self.assertRaises(RuntimeError):self.session.rpc('StoreRpc','BuyItem')
  self.session.fail=False;self.session.account(compact=True)
  self.assertEqual(self.session.reads,3)
 def test_expensive_previews_are_built_once_per_unchanged_snapshot(self):
  first=self.session.account();first['quests'].append('caller edit')
  self.now+=60
  self.assertEqual(self.session.account()['quests'],['enriched'])
  self.assertEqual((self.session.reads,self.session.enrichments),(1,1))
  self.session.rpc('StoreRpc','BuyItem');self.session.account()
  self.assertEqual((self.session.reads,self.session.enrichments),(2,2))
  self.session._quest_paused={'quest':'stalled'};self.session.account()
  self.assertEqual((self.session.reads,self.session.enrichments),(2,3))
 def test_read_only_game_lookups_keep_the_same_snapshot(self):
  self.session.account(compact=True)
  self.session.rpc('BattleRpc','GetEvents')
  self.session.rpc('TerritoryRpc','GetTerritoryMapStatuses')
  self.session.rpc('ContentRpc','GetMetadata')
  self.session.rpc('GameRpc','GetGameData')
  self.session.rpc('PlayerRpc','GetPlayerProfile')
  self.session.account(compact=True)
  self.assertEqual(self.session.reads,1)
  self.session.rpc('StoreRpc','BuyItem')
  self.session.account(compact=True)
  self.assertEqual(self.session.reads,2)
 def test_alt_worker_for_same_account_updates_wallet_but_other_account_does_not(self):
  self.state['session']=object();self.session.account(compact=True)
  self.assertEqual(self.state['profile']['currencies'][0]['quantity'],100)
  self.assertIs(self.state['session'],self.session)
  self.state['profile']=dict(allyCode='other',currencies=[dict(type=2,quantity=999)])
  other_session=object();self.state['session']=other_session
  self.session.balance=80
  self.scope='other';self.session.account(compact=True)
  self.assertEqual(self.state['profile']['currencies'][0]['quantity'],999)
  self.assertEqual(self.state['accountBalances']['accounts'][0]['currencies'][0]['quantity'],80)
  self.assertIs(self.state['session'],other_session)
 def test_second_refresh_preserves_wallet_shape_and_logs_exact_gains_and_spending(self):
  self.state['multiRun']=dict(accounts=[dict(allyCode='123',current='Quest battle')])
  self.session.account(compact=True)
  self.scope='run2';self.session.balance=87
  with patch('operation_log.emit') as emit:
   self.session.account(compact=True)
  self.assertEqual(self.state['profile']['currencies'],[dict(type=2,quantity=87)])
  self.assertEqual(self.state['profile']['energy'],[dict(type=1,current=50)])
  self.assertNotIn('1',self.state['profile'])
  self.assertEqual(self.state['multiRun']['accounts'][0]['current'],'Quest battle')
  self.assertEqual(self.state['multiRun']['accounts'][0]['currencies'],[dict(type=2,quantity=87)])
  self.assertEqual(self.state['accountBalances']['syncedAt'],100)
  item=emit.call_args.args[2][0]
  self.assertEqual((item['name'],item['quantity'],item['balance'],item['direction']),('Crystals',13,87,'spent'))
  self.scope='run3';self.session.balance=97
  with patch('operation_log.emit') as emit:
   self.session.account(compact=True)
  item=emit.call_args.args[2][0]
  self.assertEqual((item['quantity'],item['balance'],item['direction']),(10,97,'gained'))
 def test_install_is_idempotent_for_existing_class_and_instance(self):
  method=self.session.__class__.account;updates.install(self.session.__class__)
  self.assertIs(self.session.__class__.account,method)
  self.session.account(compact=True);self.assertEqual(self.session.reads,1)
 def test_idle_reload_upgrades_the_existing_linked_class_without_old_account_wrapper(self):
  cls=type(self.session);base=cls._account_updates_base_account;old_calls=[]
  import functools
  @functools.wraps(base)
  def old_account(*args,**kwargs):old_calls.append(True);return base(*args,**kwargs)
  cls.account=old_account
  del cls._account_updates_version
  del cls._account_updates_base_account
  updates.bind(self.state,threading.Lock())
  self.session.account();self.now+=60;self.session.account()
  self.assertEqual(old_calls,[]);self.assertEqual((self.session.reads,self.session.enrichments),(1,1))
  self.assertEqual(cls._account_updates_version,updates._INSTALL_VERSION)
 def test_alt_snapshots_are_available_without_a_connected_foreground_account(self):
  self.state.update(connected=False,profile=None,session=None)
  self.session.account(compact=True)
  self.assertEqual(self.state['accountBalances']['accounts'][0]['allyCode'],'123')
  self.assertIsNone(self.state['profile']);self.assertFalse(self.state['connected'])

if __name__=='__main__':unittest.main()
