import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import protocol,account_updates,smart_snapshot as local,smart,farming
from protocol import field,decode,first,account_snapshot,confirmed_account_snapshot

NOW=1797200000
IDENTIFIER=field(1,'C01L')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'mission')

class NativeFixture(protocol.Session):
 """Independent tiny server: raw protobuf replies, never a real account."""
 def __init__(self):
  self.server_time=NOW;self.wallet=2000;self.stored={1:100,3:100,5:100,6:100}
  self.counts={};self.calls=[];self.quest=0;self.claimed=False;self.level=85;self.options={}
 def player(self):
  return field(19,111222333)+field(3,self.level)+field(2,123)+field(7,'Fixture')+b''.join(field(4,field(1,k)+field(2,NOW)+field(3,100)+field(4,360)+field(6,n-100)) for k,n in self.stored.items())
 def initial(self):
  return {1:[b'fixture-id'],2:[self.player()],5:[field(9,field(1,2)+field(2,self.wallet))],21:[field(1,'fixture-quest')+field(2,self.quest)+field(3,10)+field(4,int(self.claimed))],33:[field(1,farming.REFILL_CAPS[k])+field(3,n)+field(5,0) for k,n in self.counts.items()],62:[field(1,IDENTIFIER)+field(2,7)]}
 def rpc(self,service,method,payload=b''):
  self.calls.append(method);self._last_rpc_updates=[]
  if method=='GetInitialData':return copy.deepcopy(self.initial())
  if method=='GetEvents':return {}
  if method=='RefreshEnergy':
   kind=first(decode(payload),1,1);price=100 if kind==5 else 50
   self.wallet-=price;self.stored[kind]+=120;self.counts[kind]=self.counts.get(kind,0)+1
   if self.options.get('timeout'):raise TimeoutError('Fixture response lost')
   if self.options.get('unknown'):return {99:[b'unsupported']}
   delta=field(2,field(1,field(1,2)+field(2,price)))
   if self.options.get('mismatch'):self.wallet-=1
   # The response lacks the cap update: local purchase-count prediction is
   # required for the next quota/price check, independently of server state.
   return {2:[self.player()],3:[delta]}
  if method=='ClaimChallenge':
   self.claimed=True;return {1:[field(1,b'')]}
  if method=='BattleStart':return {1:[field(1,1)+field(10,1)],5:[self.player()]}
  if method=='BattleFinish':
   self.quest+=1
   update=field(1,field(1,'fixture-quest')+field(2,self.quest)+field(3,10))
   self._last_rpc_updates=[field(2,7)+field(3,update)]
   if self.options.get('noQuestPush'):self._last_rpc_updates=[]
   if self.options.get('levelup'):self.level+=1
   return {1:[field(1,b'')],4:[self.player()]}
  raise RuntimeError('Unexpected fixture action '+method)
 def enrich_profile(self,profile):return profile

class LocalSnapshotTests(unittest.TestCase):
 def setUp(self):
  self.publish=patch.object(account_updates,'publish');self.publish.start();self.addCleanup(self.publish.stop)
  self.scope=patch.object(account_updates,'operation_scope',return_value='fixture-run');self.scope.start();self.addCleanup(self.scope.stop)
 def test_real_smart_energy_quota_uses_two_full_snapshots_for_twelve_purchases(self):
  session=NativeFixture()
  profile,result=smart.run(session,dict(steps=[],crystalLimit=1000,autoResources=False,autoEnergyRefills=True),lambda _:None)
  self.assertIsNone(result['error'],result)
  self.assertEqual((session.calls.count('RefreshEnergy'),session.calls.count('GetInitialData')),(12,2))
  self.assertEqual(result['crystalsSpent'],750)
  self.assertEqual(farming.balance(profile,2),1250)
  self.assertEqual(result['snapshotStats'],dict(remoteSnapshots=2,localUpdates=12,localReads=12,fallbacks=0))
  self.assertEqual(session.counts,{1:3,3:3,6:3,5:3})
  self.assertNotIn('pendingReconciliation',profile)
  self.assertIsNone(session._smart_snapshot)
 def test_native_quest_updates_and_claimed_flag_do_not_need_intermediate_snapshots(self):
  session=NativeFixture();observed=[]
  @local.tracked
  def run(session):
   profile=account_snapshot(session)
   session.rpc('BattleRpc','BattleStart',field(1,IDENTIFIER))
   session.rpc('BattleRpc','BattleFinish')
   profile=account_snapshot(session);observed.append(decode(session._initial[21][0])[2][0])
   session.rpc('ChallengeRpc','ClaimChallenge',field(1,'fixture-quest'))
   profile=account_snapshot(session);observed.append(decode(session._initial[21][0])[4][0])
   self.assertTrue(profile['pendingReconciliation'])
   return profile,dict(error=None)
  _,result=run(session)
  self.assertEqual(observed,[1,1]);self.assertIsNone(result['error'])
  self.assertEqual(session.calls.count('GetInitialData'),2)
 def test_unknown_response_and_levelup_force_fresh_state(self):
  for option,method in (('unknown','RefreshEnergy'),('levelup','BattleFinish')):
   session=NativeFixture();session.options[option]=True
   @local.tracked
   def run(session):
    account_snapshot(session);session.rpc('StoreRpc' if method=='RefreshEnergy' else 'BattleRpc',method,field(1,1))
    profile=account_snapshot(session)
    self.assertNotIn('pendingReconciliation',profile)
    return profile,dict(error=None)
   profile,result=run(session)
   self.assertIsNone(result['error']);self.assertEqual(session.calls.count('GetInitialData'),2)
   self.assertEqual(result['snapshotStats']['fallbacks'],1)
   if option=='levelup':self.assertEqual(profile['level'],86)
 def test_lost_response_never_reuses_local_state_or_replays_purchase(self):
  session=NativeFixture()
  @local.tracked
  def run(session):
   profile=account_snapshot(session)
   session.rpc('StoreRpc','RefreshEnergy',field(1,1));profile=account_snapshot(session)
   session.options['timeout']=True
   with self.assertRaises(TimeoutError):session.rpc('StoreRpc','RefreshEnergy',field(1,1))
   return profile,dict(error='Unconfirmed purchase')
  profile,result=run(session)
  self.assertEqual(result['error'],'Unconfirmed purchase')
  self.assertEqual((session.calls.count('GetInitialData'),session.calls.count('RefreshEnergy')),(2,2))
  self.assertEqual(farming.balance(profile,2),1900)
 def test_final_resource_mismatch_returns_fresh_profile_and_error(self):
  session=NativeFixture();session.options['mismatch']=True
  @local.tracked
  def run(session):
   profile=account_snapshot(session);session.rpc('StoreRpc','RefreshEnergy',field(1,1))
   return account_snapshot(session),dict(error=None,crystalsSpent=50)
  profile,result=run(session)
  self.assertIn('did not match',result['error'])
  self.assertEqual(farming.balance(profile,2),1949)
  self.assertEqual(session.calls.count('RefreshEnergy'),1)
  self.assertEqual(result['crystalsSpent'],51)
 def test_repeated_quest_battles_predict_only_after_first_server_confirmation(self):
  import questcombat as q
  session=NativeFixture();session.options['noQuestPush']=True
  plan=dict(id='mission',identifier=IDENTIFIER,squad=b'team',cost=2,energyType=1)
  def conditions(initial,profile):
   value=first(decode(initial[21][0]),2)
   return [] if value>=6 else [dict(id='fixture-quest',description='Win with Echo',kind='squad-win',available=True,base='BADBATCHECHO',category='selftag_badbatchecho',current=value,target=6,remaining=6-value)]
  @local.tracked
  def run(session):return q.run(session,dict(maxBattles=6),lambda _:None,enrich_result=False)
  with patch.object(q,'conditions',side_effect=conditions),patch.object(q,'battle_plan',return_value=plan),patch.object(q,'combined_stats',return_value=b''):
   _,result=run(session)
  self.assertIsNone(result['error']);self.assertEqual(result['battles'],6)
  self.assertEqual(session.calls.count('GetInitialData'),3) # start, first route proof, final
  self.assertEqual([r['current'] for r in result['results']],[1,6])
  self.assertEqual(result['results'][-1]['status'],'progress projected')
 def test_unknown_write_without_any_projection_still_gets_final_reconciliation(self):
  session=NativeFixture();session.options['unknown']=True
  @local.tracked
  def run(session):
   profile=account_snapshot(session);session.rpc('StoreRpc','RefreshEnergy',field(1,1))
   return profile,dict(error=None,crystalsSpent=0)
  profile,result=run(session)
  self.assertIsNone(result['error']);self.assertEqual(farming.balance(profile,2),1950)
  self.assertEqual(session.calls.count('GetInitialData'),2)
 def test_inventory_receipts_update_owned_units_and_both_material_credit_and_debit(self):
  old=field(1,'unit')+field(2,'VADER:SEVEN_STAR')+field(8,7)+field(9,80)+field(19,12)
  upgraded=field(1,'unit')+field(2,'VADER:SEVEN_STAR')+field(8,7)+field(9,85)+field(19,12)
  initial={5:[field(1,old)+field(5,field(1,'droid')+field(2,10))]}
  delta=field(2,field(2,old)+field(4,field(1,'droid')+field(2,3)))+field(1,field(2,upgraded)+field(13,field(1,'gear')+field(2,2)))
  self.assertEqual(local.inventory_delta(initial,delta),{})
  inventory=decode(initial[5][0])
  self.assertEqual(first(decode(inventory[1][0]),9),85)
  self.assertEqual(first(decode(inventory[5][0]),2),7)
  self.assertEqual(first(decode(inventory[10][0]),2),2)
  with self.assertRaises(ValueError):local.inventory_delta({5:[b'']},field(1,field(2,upgraded)))
 def test_dynamic_updates_override_predictions_and_preserve_other_quests(self):
  initial={21:[field(1,'one')+field(2,1)+field(3,10),field(1,'two')+field(2,4)+field(3,10)]}
  message=field(2,7)+field(3,field(1,field(1,'one')+field(2,7)+field(3,10)))
  local.dynamic_updates(initial,[message])
  self.assertEqual({protocol.text(decode(r),1):first(decode(r),2) for r in initial[21]},{'one':7,'two':4})
 def test_transport_retains_native_updates_and_clears_them_before_failure(self):
  from io import BytesIO
  session=protocol.Session(dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='fixture',token='fixture'))
  dynamic=field(2,7)+field(3,b'')
  envelope=field(5,1)+field(2,NOW)+field(4,b'')+field(9,dynamic)
  with patch.object(protocol.urllib.request,'build_opener') as opener:
   opener.return_value.open.return_value=BytesIO(envelope)
   session.rpc('BattleRpc','GetEvents')
   self.assertEqual(session._last_rpc_updates,[dynamic])
   opener.return_value.open.side_effect=TimeoutError('Fixture timeout')
   with self.assertRaises(TimeoutError):session.rpc('BattleRpc','GetEvents')
   self.assertEqual(session._last_rpc_updates,[])
 def test_explicit_confirmation_bypasses_local_read_for_durable_runners(self):
  session=NativeFixture()
  @local.tracked
  def run(session):
   account_snapshot(session);session.rpc('StoreRpc','RefreshEnergy',field(1,1));account_snapshot(session)
   profile=confirmed_account_snapshot(session)
   self.assertNotIn('pendingReconciliation',profile)
   return profile,dict(error=None)
  _,result=run(session)
  self.assertIsNone(result['error']);self.assertEqual(session.calls.count('GetInitialData'),2)
 def test_overestimated_quest_progress_is_rejected_at_final_reconciliation(self):
  session=NativeFixture();session.options['noQuestPush']=True
  @local.tracked
  def run(session):
   account_snapshot(session)
   session._smart_snapshot.quest_expectation={'fixture-quest':2}
   session.rpc('BattleRpc','BattleFinish') # server advances by one, prediction by two
   return account_snapshot(session),dict(error=None)
  profile,result=run(session)
  self.assertIn('did not match',result['error'])
  self.assertEqual(first(decode(session._initial[21][0]),2),1)
  self.assertNotIn('pendingReconciliation',profile)
 def test_cancellation_clears_projection_and_next_run_reads_server(self):
  session=NativeFixture()
  @local.tracked
  def run(session):
   account_snapshot(session);session.rpc('StoreRpc','RefreshEnergy',field(1,1));account_snapshot(session)
   raise KeyboardInterrupt()
  with self.assertRaises(KeyboardInterrupt):run(session)
  self.assertIsNone(session._smart_snapshot)
  wallet=decode(decode(session._initial[5][0])[9][0])
  self.assertEqual(first(wallet,2),2000)
  profile=account_snapshot(session)
  self.assertEqual(farming.balance(profile,2),1950)

if __name__=='__main__':unittest.main()
