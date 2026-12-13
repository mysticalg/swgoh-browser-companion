"""Offline native wire receipts and owner-queue request counts; no game IO."""
import copy,importlib,sys,threading,time,unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import protocol,manual_energy_receipt as receipt,energy_refills as refills
import live_controls as controls,account_updates as updates,job_control
from protocol import field,decode,first,energy_snapshot
from farming import REFILL_CAPS,refill_quote

CODE='123456789'
RESOURCE_PUBLISH=updates.publish


def raw_energy(kind,current):
 return field(1,kind)+field(2,100)+field(3,144)+field(4,360)+field(6,max(0,current-144)) if current>=144 else field(1,kind)+field(2,100+(144-current)*360)+field(3,144)+field(4,360)


def wire_response(kind=1,current=157,debit=50,bonus=0,code=CODE):
 player=field(19,int(code))+field(3,85)+field(2,20)+field(4,raw_energy(kind,current))
 segment=field(1,field(1,2)+field(2,debit))
 delta=field(2,segment)+field(6,1)
 if bonus:delta+=field(1,field(15,field(1,kind)+field(2,bonus)))
 return {2:[player],3:[delta]}


class ReceiptSession(protocol.Session):
 def __init__(self,kind=1,purchases=0):
  self.kind=kind;self.calls=[];self.reads=0;self.enrichments=0;self.server_time=100
  self.connection_source='saved-game-session';self.saved_session=True
  player=field(19,int(CODE))+field(3,85)+field(2,20)+field(4,raw_energy(kind,20))
  inventory=field(9,field(1,2)+field(2,1000))+field(1,b'untouched-unit')
  cap=field(1,REFILL_CAPS[kind])+field(3,purchases)+field(4,1000000)
  self._initial={2:[player],5:[inventory],33:[cap],21:[b'untouched-quest']}
  self.profile=dict(allyCode=CODE,name='Offline fixture',serverTime=100,syncedAt=100,level=85,xp=20,
   currencies=[dict(type=2,quantity=1000,bonus=0)],energy=[energy_snapshot(raw_energy(kind,20),100)],
   snapshotRevision='baseline:1',balanceRevision='baseline:1',roster=[],rosterCount=0)
  self.response=wire_response(kind);self.failure=None;self.read_failure=None
  self.confirmation=copy.deepcopy(self.profile)
  self.confirmation['currencies'][0]['quantity']=950
  self.confirmation['energy']=[energy_snapshot(raw_energy(kind,157),100)]
  self._account_read_cache=('old-run',time.monotonic(),copy.deepcopy(self.profile))
 def rpc(self,service,method,payload=b''):
  self.calls.append((service,method));self._account_read_cache=None;self._account_enriched_cache=None
  if self.failure:raise self.failure
  return self.response
 def account(self,compact=False):
  self.reads+=1
  if self.read_failure:raise self.read_failure
  return copy.deepcopy(self.confirmation if self.calls else self.profile)
 def enrich_profile(self,profile):
  self.enrichments+=1;return profile


class ManualEnergyReceiptTests(unittest.TestCase):
 def setUp(self):
  controls._rows.clear();controls._processing.clear();controls._reconciliation.clear()
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(patch('operation_log.emit'))
  self.stack.enter_context(patch('account_updates.publish'))
  self.stack.enter_context(patch('account_updates.operation_scope',return_value='refill-run'))
  self.stack.enter_context(patch('job_control.checkpoint'))
  self.stack.enter_context(patch('job_control.current',return_value=None))
 def run_refill(self,s,**payload):
  return refills.manual_refill(s,dict(energyType=s.kind,expectedPrice=100 if s.kind==5 else 50,**payload),None,confirmed_profile=s.profile)
 def test_idle_reload_upgrades_preloaded_old_receipt_module_before_spend(self):
  old=receipt.shape
  del receipt.shape
  try:
   importlib.reload(refills)
   self.assertTrue(callable(receipt.shape));self.assertIsNot(receipt.shape,old)
   s=ReceiptSession();_,result=self.run_refill(s)
   self.assertEqual(result['status'],'refilled');self.assertEqual(result['verificationSource'],'response')
   self.assertEqual((len(s.calls),s.reads,s.enrichments),(1,0,0))
  finally:
   importlib.reload(receipt)
 def test_incomplete_dependency_is_rejected_before_purchase(self):
  s=ReceiptSession()
  with patch.object(receipt,'shape',None):
   with self.assertRaisesRegex(RuntimeError,'not fully loaded'):self.run_refill(s)
  self.assertEqual(s.calls,[])
 def test_all_energy_types_use_returned_absolute_overflow_and_actual_debit_without_reads_or_enrichment(self):
  for kind in (1,3,5,6,7):
   with self.subTest(kind=kind):
    s=ReceiptSession(kind);price=100 if kind==5 else 50;s.response=wire_response(kind,current=173,debit=price,bonus=153)
    old=copy.deepcopy(s._initial);profile,result=self.run_refill(s)
    self.assertEqual((s.calls,s.reads,s.enrichments),([('StoreRpc','RefreshEnergy')],0,0))
    self.assertEqual((result['status'],result['energyGained'],result['crystalsSpent']),('refilled',153,price))
    self.assertEqual(profile['energy'][0]['current'],173) # no duplicate EnergyBonus
    self.assertEqual(profile['currencies'][0]['quantity'],1000-price)
    self.assertEqual(s._initial[21],old[21]);self.assertEqual(decode(s._initial[5][0])[1],decode(old[5][0])[1])
    self.assertEqual(s._account_read_cache[2]['currencies'],profile['currencies'])
    self.assertEqual(profile['snapshotRevision'],'baseline:1');self.assertNotEqual(profile['balanceRevision'],'baseline:1')
    self.assertEqual(refill_quote(s._initial,kind,100,apply_policy=False)['purchases'],1)
 def test_missing_malformed_unknown_and_wrong_account_receipts_fall_back_to_one_read(self):
  responses=[{},None,{2:[b'\x80'],3:[b'']},wire_response(code='987654321'),{3:wire_response()[2],2:wire_response()[3]}]
  unknown=wire_response();unknown[3][0]+=field(1,field(4,b'unhandled-item'));responses.append(unknown)
  no_crystals=wire_response();no_crystals[3]=[field(2,field(1,field(1,1)+field(2,50)))];responses.append(no_crystals)
  no_energy=wire_response();no_energy[2]=[field(19,int(CODE))];responses.append(no_energy)
  for response in responses:
   with self.subTest(response=response):
    s=ReceiptSession();s.response=response;profile,result=self.run_refill(s)
    self.assertEqual((len(s.calls),s.reads,s.enrichments),(1,1,0));self.assertEqual(result['status'],'refilled')
 def test_sparse_native_player_updates_need_no_repeated_identity_or_full_snapshot(self):
  for kind in (1,3,5,6,7):
   s=ReceiptSession(kind);price=100 if kind==5 else 50
   s.response=wire_response(kind,debit=price)
   s.response[2]=[field(4,raw_energy(kind,157))]
   _,result=self.run_refill(s)
   self.assertEqual((result['status'],result['verificationSource'],result['confirmationReads']),('refilled','response',0))
   self.assertEqual((len(s.calls),s.reads,s.enrichments),(1,0,0))
 def test_fallback_explains_missing_energy_without_exposing_native_player_data(self):
  s=ReceiptSession();s.response[2]=[field(19,int(CODE))+field(7,'PRIVATE NAME')]
  _,result=self.run_refill(s)
  self.assertEqual(result['receiptDiagnostic']['reason'],'absolute-energy-missing')
  self.assertEqual(result['receiptDiagnostic']['playerFields'],[7,19])
  self.assertNotIn(CODE,str(result['receiptDiagnostic']));self.assertNotIn('PRIVATE NAME',str(result['receiptDiagnostic']))
  self.assertEqual((result['confirmationReads'],s.reads,s.enrichments),(1,1,0))
 def test_energy_fragment_is_not_misreported_as_an_absolute_balance(self):
  s=ReceiptSession();s.response[2]=[field(4,field(6,120))]
  profile,result=self.run_refill(s)
  self.assertEqual(result['receiptDiagnostic']['reason'],'incomplete-absolute-energy')
  self.assertEqual((s.reads,s.enrichments),(1,0));self.assertEqual(profile['energy'][0]['current'],157)
 def test_observed_native_sparse_player_and_zero_default_receipt_markers(self):
  # Field shape from the live authorized 50-crystal test; identities/values
  # here are synthetic and no live account payload is stored in this test.
  s=ReceiptSession();p=decode(s._initial[2][0]);p[4]=[raw_energy(1,25)];s._initial[2]=[receipt.encode(p)];s.profile['energy']=[energy_snapshot(raw_energy(1,25),100)]
  markers=b''.join(field(tag,0) for tag in (25,27,28,29))+field(18,1)
  credit=field(1,field(1,15)+field(2,20))+markers
  debit=field(1,field(1,2)+field(2,50))+markers
  player=field(4,raw_energy(1,145))+field(2,20)+field(3,85)+field(7,'Fixture')+b''.join(field(tag,0) for tag in (1,8,9,10,11,12,34,44,49))
  s.response={2:[player],3:[field(1,credit)+field(2,debit)+field(4,'energy refill')+field(6,1)]}
  profile,result=self.run_refill(s)
  self.assertEqual((result['energyGained'],result['crystalsSpent'],result['verificationSource']),(120,50,'response'))
  self.assertEqual(next(c['quantity'] for c in profile['currencies'] if c['type']==15),20)
  self.assertEqual((len(s.calls),s.reads,s.enrichments),(1,0,0))
 def test_receipt_cost_mismatch_uses_actual_debit_and_never_retries(self):
  s=ReceiptSession();s.response=wire_response(debit=51);_,result=self.run_refill(s)
  self.assertEqual((result['status'],result['crystalsSpent']),('needs attention',51));self.assertEqual((len(s.calls),s.reads),(1,0))
 def test_expected_price_insufficient_balance_and_daily_allowance_stop_before_rpc(self):
  for scenario in ('price','balance','cap'):
   from free_rewards import CATALOGUE
   s=ReceiptSession(purchases=len(CATALOGUE['dailyCaps'][REFILL_CAPS[1]]['purchaseCost']) if scenario=='cap' else 0)
   payload=dict(energyType=1,expectedPrice=100 if scenario=='price' else 50)
   if scenario=='balance':
    s.profile['currencies'][0]['quantity']=40;inventory=decode(s._initial[5][0]);inventory[9]=[field(1,2)+field(2,40)];s._initial[5]=[receipt.encode(inventory)]
   _,result=refills.manual_refill(s,payload,None,confirmed_profile=s.profile)
   self.assertEqual((s.calls,s.reads),([],0));self.assertEqual(result['crystalsSpent'],0)
 def test_missing_response_lost_confirmation_never_retries_or_estimates_amount(self):
  s=ReceiptSession();s.response={};s.read_failure=TimeoutError('private URL')
  _,result=self.run_refill(s)
  self.assertEqual((len(s.calls),s.reads),(1,1));self.assertTrue(result['costUnconfirmed']);self.assertIsNone(result['crystalsSpent'])
  self.assertEqual(result['diagnostic']['requestPhase'],'energy-refill-confirmation')
 def test_manual_refill_ignores_auto_disabled_budget_and_three_purchase_ceiling(self):
  for kind in (1,3,5,6,7):
   with self.subTest(kind=kind):
    s=ReceiptSession(kind,purchases=3)
    quote=refill_quote(s._initial,kind,100,apply_policy=False)
    self.assertIsNotNone(quote);self.assertGreater(quote['price'],50)
    s.response=wire_response(kind,current=173,debit=quote['price'])
    with refills.policy(dict(autoEnergyRefills=False,energyRefillMax=50,cantinaRefillMax=100)):
     self.assertIsNone(refill_quote(s._initial,kind,100))
     profile,result=refills.manual_refill(s,dict(energyType=kind,expectedPrice=quote['price']),None,confirmed_profile=s.profile)
    self.assertEqual(result['status'],'refilled');self.assertEqual(result['crystalsSpent'],quote['price'])
    self.assertEqual(profile['currencies'][0]['quantity'],1000-quote['price'])
    self.assertEqual((len(s.calls),s.reads,s.enrichments),(1,0,0))
 def test_feature_reload_updates_manual_offers_from_held_inventory_without_rpc(self):
  s=ReceiptSession(purchases=3);profile=copy.deepcopy(s.profile)
  state=dict(session=s,profile=profile,_accountInspection={CODE:dict(initial=s._initial,profile=copy.deepcopy(profile))},accountBalances=dict(accounts=[copy.deepcopy(profile)]))
  with patch.object(updates,'_state',None),patch.object(updates,'_lock',None),patch('account_inspection.bind'),patch('account_updates.install'):
   updates.bind(state,threading.Lock())
  self.assertEqual(state['profile']['energyRefillQuotes'][1]['price'],100)
  self.assertEqual(state['accountBalances']['accounts'][0]['energyRefillQuotes'][1]['price'],100)
  self.assertEqual((s.calls,s.reads),([],0))
 def test_submission_failure_never_reads_or_retries(self):
  s=ReceiptSession();s.failure=protocol.RpcError(3);_,result=self.run_refill(s)
  self.assertEqual((len(s.calls),s.reads),(1,0));self.assertIsNone(result['crystalsSpent'])
  self.assertEqual(result['diagnostic']['requestPhase'],'energy-refill-submission')
 def test_wrong_owner_baseline_is_rejected_before_spend(self):
  s=ReceiptSession();wrong=dict(s.profile,allyCode='987654321')
  with self.assertRaises(ValueError):refills.manual_refill(s,dict(energyType=1,expectedPrice=50),None,confirmed_profile=wrong)
  self.assertEqual((s.calls,s.reads),([],0))
 def test_wrong_confirmation_account_is_not_verified(self):
  s=ReceiptSession();s.response={};s.confirmation['allyCode']='987654321'
  _,result=self.run_refill(s);self.assertEqual(result['status'],'needs attention');self.assertEqual(len(s.calls),1)
 def test_raw_projection_is_atomic_on_unsupported_delta(self):
  s=ReceiptSession();before=copy.deepcopy((s._initial,s.profile));response=wire_response();response[3][0]+=field(1,field(16,b'unsupported-mod'))
  self.assertIsNone(receipt.project(s._initial,s.profile,response,1,100,0));self.assertEqual((s._initial,s.profile),before)
 def test_cap_expired_or_absent_never_reuses_zero_purchase_count(self):
  for absent in (False,True):
   s=ReceiptSession()
   if absent:s._initial.pop(33)
   else:s._initial[33]=[field(1,REFILL_CAPS[1])+field(3,2)+field(4,90)]
   _,result=self.run_refill(s)
   self.assertEqual(result['purchases'],1);self.assertEqual(refill_quote(s._initial,1,100,apply_policy=False)['purchases'],1)
 def test_same_run_cache_is_reusable_but_old_scope_or_invalidated_cache_reads_once(self):
  for valid in (False,True):
   s=ReceiptSession();s._account_read_cache=('refill-run' if valid else 'other-run',time.monotonic(),copy.deepcopy(s.profile))
   refills.manual_refill(s,dict(energyType=1,expectedPrice=50),None)
   self.assertEqual(s.reads,0 if valid else 1)
 def test_queue_reuses_only_exact_recent_foreground_session_and_never_reconnects(self):
  s=ReceiptSession();server=SimpleNamespace(state=dict(session=s,profile=s.profile),lock=threading.Lock())
  controls.enqueue(CODE,'energy.refill',dict(energyType=1,expectedPrice=50),'once')
  with patch.dict(sys.modules,{'__main__':server}),patch('connection.connect_account') as connect:
   controls.finish_pending();controls.finish_pending();connect.assert_not_called()
  self.assertEqual((len(s.calls),s.reads,s.enrichments),(1,0,0));self.assertEqual(controls.public()['commands'][0]['status'],'finished')
 def test_queue_does_not_reuse_wrong_account_expired_or_invalidated_state(self):
  for scenario in ('account','expired','invalidated','revision','resources','nonnative'):
   s=ReceiptSession();profile=copy.deepcopy(s.profile)
   if scenario=='account':profile['allyCode']='987654321'
   if scenario=='expired':s._account_read_cache=('old',time.monotonic()-301,s.profile)
   if scenario=='invalidated':s._account_read_cache=None
   if scenario=='revision':profile['balanceRevision']='different'
   if scenario=='resources':profile['currencies'][0]['quantity']=40
   if scenario=='nonnative':s=SimpleNamespace(_initial=s._initial,_account_read_cache=s._account_read_cache)
   server=SimpleNamespace(state=dict(session=s,profile=profile),lock=threading.Lock())
   with self.subTest(scenario=scenario),patch.dict(sys.modules,{'__main__':server}):self.assertIsNone(controls._foreground_account(CODE))
 def test_explicit_refresh_still_invalidates_cache_and_reads(self):
  s=ReceiptSession();controls.enqueue(CODE,'refresh')
  controls.boundary(s,s.profile);self.assertEqual(s.reads,1);self.assertIsNone(s._account_read_cache)
 def test_real_resource_publisher_updates_only_matching_balances_without_rpc(self):
  s=ReceiptSession();state=dict(profile=copy.deepcopy(s.profile),session=s,accountBalances=dict(accounts=[]))
  projected=receipt.project(s._initial,s.profile,s.response,1,100,0)
  # Isolate durable/history observers while exercising the actual state merge.
  with patch('account_updates.publish',side_effect=RESOURCE_PUBLISH),patch.object(updates,'_state',state),patch.object(updates,'_lock',threading.Lock()),patch.object(updates,'_last_resource_balances',{}),patch('quest_toast_feed.attach'),patch('cantina_unlock_history.record_snapshot',return_value=None),patch('telemetry_history.record_snapshot'),patch('galactic_power.attach'):
   receipt.publish(s,*projected)
  self.assertEqual(state['profile']['currencies'][0]['quantity'],950)
  self.assertEqual(state['accountBalances']['accounts'][0]['energy'][0]['current'],157)
  self.assertEqual((s.reads,s.calls),(0,[]))


if __name__=='__main__':unittest.main()
