"""Native-shaped automatic refill receipts. Entirely offline, with IO blocked."""
import copy,importlib,sys,unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import protocol,energy_refills as refills,farming,campaigns,manual_energy_receipt as receipt,receipt_state
from protocol import field,decode,first,energy_snapshot

CODE='123456789'
IDENT=field(1,'C01L')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi01')
KEY='C01L:M01:N01:4:Mi01'
DEFAULT=object()


def raw_energy(kind,current):
 return field(1,kind)+field(2,100+max(0,144-current)*360)+field(3,144)+field(4,360)+field(6,max(0,current-144))


class NativeSession(protocol.Session):
 def __init__(self,kind=1,current=0,purchases=0):
  self.kind=kind;self.current=current;self.purchases=purchases;self.crystals=1000;self.tickets=1000;self.level=20;self.xp=100
  self.server_time=100;self.calls=[];self.reads=[];self.enrichments=0;self.response=DEFAULT;self.failure=None;self.read_failure=None
  self.gain=120;self.extra_debit=0;self.progress=3;self.after_sim_purchases=None;self.read_code=CODE
  self._initial=self.initial();self.profile=self.snapshot()
 def initial(self):
  player=field(19,int(CODE))+field(3,self.level)+field(2,self.xp)+field(4,raw_energy(self.kind,self.current))
  wallet=b''.join(field(9,field(1,k)+field(2,q)) for k,q in ((2,self.crystals),(15,self.tickets)))
  cap=field(1,farming.REFILL_CAPS[self.kind])+field(3,self.purchases)+field(4,1000000)
  return {2:[player],5:[wallet],33:[cap],62:[field(1,IDENT)+field(2,self.progress)],21:[b'untouched-quest']}
 def snapshot(self):
  return dict(allyCode=self.read_code,name='Offline refill fixture',serverTime=100,level=self.level,xp=self.xp,
   currencies=[dict(type=2,quantity=self.crystals,bonus=0),dict(type=15,quantity=self.tickets,bonus=0)],
   energy=[energy_snapshot(raw_energy(self.kind,self.current),100)],roster=[],snapshotRevision='baseline')
 def account(self,compact=False):
  self.reads.append(compact);self.calls.append('read')
  if self.read_failure:raise self.read_failure
  self._initial=self.initial();return self.snapshot()
 def enrich_profile(self,profile):
  self.enrichments+=1;raise AssertionError('Refill confirmation must not enrich an account')
 def rpc(self,service,method,payload=b''):
  self.calls.append(method)
  if self.failure:raise self.failure
  if method=='RefreshEnergy':
   assert service=='StoreRpc' and first(decode(payload),1)==self.kind
   quote=farming.refill_quote(self.initial(),self.kind,100,apply_policy=False)
   self.crystals-=quote['price']+self.extra_debit;self.current+=self.gain;self.purchases+=1
   self._account_read_cache=None;self._account_enriched_cache=None
   if self.response is not DEFAULT:return self.response
   return {2:[field(4,raw_energy(self.kind,self.current))],
    3:[field(2,field(1,field(1,2)+field(2,quote['price']+self.extra_debit)))+field(6,1)]}
  if method=='RedeemGrindTicketsMulti':
   assert service=='BattleRpc'
   count=first(decode(first(decode(payload),1)),2)
   self.current-=6*count;self.tickets-=count;self.xp+=6*count
   if self.after_sim_purchases is not None:self.purchases=self.after_sim_purchases
   return {2:[field(2,field(1,field(1,15)+field(2,count)))],3:[field(3,self.level)+field(2,self.xp)]}
  raise AssertionError('Unexpected RPC: '+service+'.'+method)


class SmartRefillReceiptTests(unittest.TestCase):
 def setUp(self):
  stack=ExitStack();self.addCleanup(stack.close)
  self.publisher=stack.enter_context(patch('account_updates.publish'))
  stack.enter_context(patch('account_updates.operation_scope',return_value='offline-refill-scope'))
  stack.enter_context(patch('operation_log.emit'))
  stack.enter_context(patch('farming.emit'))
  stack.enter_context(patch('campaigns.emit'))
  stack.enter_context(patch('job_control.checkpoint'))
  stack.enter_context(patch('urllib.request.build_opener',side_effect=AssertionError('Network forbidden')))
 def quote(self,s):return farming.refill_quote(s._initial,s.kind,100)
 def buy(self,s,profile=None,quote=None):
  return refills.confirmed_purchase(s,profile or s.profile,s.kind,quote or self.quote(s))
 def farm(self,s,maximum=1,budget=50):
  def nodes(initial,profile):
   return [dict(id=KEY,energyType=s.kind,cost=6,blocked=None,refill=farming.refill_quote(initial,s.kind,profile['serverTime']))]
  with patch.object(farming,'nodes',side_effect=nodes),patch.dict(farming.MISSIONS,{KEY:dict(cap='',cooldown='')}):
   return farming.run(s,dict(nodeId=KEY,crystalLimit=budget,maxSims=maximum),lambda _:None,enrich_result=False)
 def level(self,s,maximum=1,budget=50):
  row=dict(id=KEY,identifier=IDENT,mission=dict(difficulty=4),energyType=s.kind,cost=6)
  def options(initial,profile,require_energy=True):
   return [row] if not require_energy or farming.energy(profile,s.kind)>=6 else []
  with patch.object(campaigns,'level_mission_options',side_effect=options):
   return campaigns.level_player(s,s.profile,dict(maxSims=maximum,targetLevel=21,crystalLimit=budget),lambda _:None,enrich_result=False)
 def campaign(self,s,maximum=1,budget=50):
  row=dict(id=KEY,identifier=IDENT,squad=b'fixture',energyType=s.kind,cost=6,reason=None)
  def battle(*args,**kwargs):
   s.calls.append('battle');s.current-=6;s.progress=7
   if s.after_sim_purchases is not None:s.purchases=s.after_sim_purchases
   return b'',{}
  with patch.object(campaigns,'options',side_effect=lambda session,profile:[row] if campaigns.stored_progress(session,IDENT)<7 else []),patch.object(campaigns,'enter_and_report_win',side_effect=battle),patch.object(campaigns,'_capture_enemy_composition',return_value=None):
   return campaigns.run(s,dict(maxBattles=maximum,crystalLimit=budget),lambda _:None)
 def test_complete_sparse_native_response_all_kinds_has_zero_reads_or_enrichment(self):
  for kind in (1,3,5,6,7):
   with self.subTest(kind=kind):
    s=NativeSession(kind,current=20);old=copy.deepcopy(s._initial)
    fresh,source=self.buy(s)
    self.assertEqual((source,s.calls,s.reads,s.enrichments),('response',['RefreshEnergy'],[],0))
    self.assertEqual((farming.energy(fresh,kind),farming.balance(fresh,2)),(140,900 if kind==5 else 950))
    self.assertTrue(receipt.matches_initial(s,fresh,kind))
    self.assertEqual(self.quote(s)['purchases'],1)
    self.assertEqual(s._initial[21],old[21]);self.assertEqual(fresh['snapshotRevision'],'baseline')
    self.assertEqual(s._account_read_cache[2],fresh)
    self.assertEqual(self.publisher.call_args.kwargs,dict(confirmation='response'))
 def test_missing_unknown_malformed_receipts_get_exactly_one_compact_read(self):
  for response in ({},None,{2:[b'\x80'],3:[b'']},{99:[1]},{2:[field(4,field(6,120))],3:[b'']}):
   with self.subTest(response=response):
    s=NativeSession();s.response=response
    fresh,source=self.buy(s)
    self.assertEqual((source,s.calls,s.reads,s.enrichments),('account snapshot',['RefreshEnergy','read'],[True],0))
    self.assertEqual((farming.energy(fresh,1),farming.balance(fresh,2)),(120,950))
 def test_manual_receipt_energy_bonus_is_not_double_added(self):
  s=NativeSession();s.response={2:[field(4,raw_energy(1,173))],3:[field(1,field(15,field(1,1)+field(2,173)))+field(2,field(1,field(1,2)+field(2,50)))]}
  fresh,source=self.buy(s)
  self.assertEqual((source,farming.energy(fresh,1),s.reads),('response',173,[]))
 def test_response_profile_remains_resource_only_with_old_quest_flags(self):
  s=NativeSession();s.profile['objectives']=[dict(id='native-quest',current=0,target=10,ready=False)]
  fresh,source=self.buy(s)
  self.assertEqual(source,'response');self.assertEqual(fresh['objectives'],s.profile['objectives'])
  self.assertEqual(fresh['snapshotRevision'],'baseline');self.assertNotEqual(fresh['balanceRevision'],fresh['snapshotRevision'])
  self.assertEqual(s._initial[21],[b'untouched-quest']);self.assertEqual(s.reads,[])
 def test_dependency_check_is_before_any_purchase(self):
  for name in ('matches_initial','shape','project','publish'):
   s=NativeSession()
   with self.subTest(name=name),patch.object(receipt,name,None),self.assertRaisesRegex(RuntimeError,'not fully loaded'):self.buy(s)
   self.assertEqual(s.calls,[])
 def test_reload_upgrades_old_receipt_dependency_and_keeps_thread_policy(self):
  original=receipt.shape;del receipt.shape
  try:
   with refills.policy(dict(autoEnergyRefills=True)) as policy:
    importlib.reload(refills)
    self.assertIs(refills.current(),policy);self.assertTrue(callable(receipt.shape));self.assertIsNot(receipt.shape,original)
    s=NativeSession();self.assertEqual(self.buy(s)[1],'response');self.assertEqual(s.reads,[])
  finally:importlib.reload(receipt)
 def test_mismatched_native_resources_and_account_are_blocked_before_rpc(self):
  for change in ('energy','currencies','account'):
   s=NativeSession();p=copy.deepcopy(s.profile)
   if change=='account':p['allyCode']='987654321'
   elif change=='energy':p['energy'][0]['current']+=1
   else:p['currencies'][0]['quantity']-=1
   with self.subTest(change=change),self.assertRaisesRegex(ValueError,'Reconcile native resources'):self.buy(s,p)
   self.assertEqual(s.calls,[])
 def test_held_native_changes_block_stale_profile_before_rpc(self):
  s=NativeSession();s.crystals-=1;s._initial=s.initial()
  with self.assertRaisesRegex(ValueError,'Reconcile native resources'):self.buy(s)
  self.assertEqual(s.calls,[])
 def test_pending_shared_batch_cannot_purchase_even_if_raw_resources_match(self):
  s=NativeSession();s._resource_receipt_batch=SimpleNamespace(pending=1)
  with self.assertRaisesRegex(ValueError,'pending resource batch'):self.buy(s)
  self.assertEqual(s.calls,[])
 def test_stale_quote_price_or_purchase_count_is_never_silently_repriced(self):
  for quote in (dict(price=100,purchases=0),dict(price=50,purchases=1)):
   s=NativeSession()
   with self.subTest(quote=quote),self.assertRaisesRegex(ValueError,'quote changed'):self.buy(s,quote=quote)
   self.assertEqual(s.calls,[])
 def test_current_policy_is_rechecked_before_rpc(self):
  for settings in (dict(autoEnergyRefills=False),dict(autoEnergyRefills=True,energyRefillMax=50)):
   s=NativeSession();quote=self.quote(s)
   costs=[dict(id='PREMIUM',type=3,minQuantity=100,maxQuantity=100)]*4
   definition=dict(purchaseCost=costs)
   with self.subTest(settings=settings),patch.dict(farming.CATALOGUE['dailyCaps'],{farming.REFILL_CAPS[1]:definition}),refills.policy(settings),self.assertRaises(ValueError):self.buy(s,quote=quote)
   self.assertEqual(s.calls,[])
 def test_low_balance_or_exhausted_daily_three_cannot_purchase(self):
  for kind in (1,3,5,6,7):
   s=NativeSession(kind,purchases=3)
   with self.subTest(kind=kind),self.assertRaises(ValueError):self.buy(s,quote=dict(price=100 if kind==5 else 50,purchases=3))
   self.assertEqual(s.calls,[])
  s=NativeSession();s.crystals=49;s._initial=s.initial();s.profile=s.snapshot()
  with self.assertRaisesRegex(ValueError,'Insufficient'):self.buy(s)
  self.assertEqual(s.calls,[])
 def test_submission_exception_is_not_followed_by_read_or_replay(self):
  s=NativeSession();s.failure=TimeoutError('offline timeout')
  _,result=refills.refill(s,s.profile,1,6,50)
  self.assertIn('without retrying',result['error']);self.assertEqual(s.calls,['RefreshEnergy'])
 def test_missing_receipt_failed_confirmation_reads_once_and_never_replays(self):
  s=NativeSession();s.response=None;s.read_failure=TimeoutError('offline timeout')
  _,result=refills.refill(s,s.profile,1,6,50)
  self.assertIn('without retrying',result['error']);self.assertEqual(s.calls,['RefreshEnergy','read']);self.assertEqual(s.reads,[True])
 def test_mismatched_cost_or_gain_stops_with_actual_debit(self):
  for option in ('extra_debit','gain'):
   s=NativeSession();setattr(s,option,1 if option=='extra_debit' else 0)
   _,result=refills.refill(s,s.profile,1,6,50)
   self.assertEqual((result['spent'],result['refills']),(51 if option=='extra_debit' else 50,1))
   self.assertIn('did not match',result['error']);self.assertEqual(s.calls,['RefreshEnergy'])
 def test_wrong_account_confirmation_stops_without_replay(self):
  s=NativeSession();s.response=None;s.read_code='987654321'
  _,result=refills.refill(s,s.profile,1,6,50)
  self.assertIn('did not match',result['error']);self.assertEqual(s.calls,['RefreshEnergy','read'])
 def test_quest_refill_preserves_total_budget_sufficient_energy_and_disabled_guards(self):
  for budget,enough,enabled in ((49,False,True),(0,False,True),(50,True,True),(50,False,False)):
   s=NativeSession(current=6 if enough else 0)
   with self.subTest(budget=budget,enough=enough,enabled=enabled),refills.policy(dict(autoEnergyRefills=enabled)):
    _,result=refills.refill(s,s.profile,1,6,budget)
   self.assertEqual(s.calls,[]);self.assertEqual(result['spent'],0)
 def test_quest_refill_reports_response_source_without_read(self):
  s=NativeSession();_,result=refills.refill(s,s.profile,1,6,50)
  self.assertIsNone(result['error']);self.assertEqual(result['confirmationSource'],'response');self.assertEqual(s.reads,[])
 def test_farming_uses_receipt_and_only_initial_and_sim_reconciliation_reads(self):
  s=NativeSession();_,result=self.farm(s)
  self.assertIsNone(result['error']);self.assertEqual((result['refills'],result['spent'],result['sims']),(1,50,1))
  self.assertEqual(s.calls,['read','RefreshEnergy','RedeemGrindTicketsMulti','read'])
  self.assertEqual(result['results'][0]['confirmationSource'],'response');self.assertEqual(s.enrichments,0)
 def test_player_loop_uses_receipt_with_only_final_sim_read(self):
  s=NativeSession();_,result=self.level(s)
  self.assertIsNone(result['error']);self.assertEqual((result['refills'],result['crystalsSpent']),(1,50))
  self.assertEqual(s.calls,['RefreshEnergy','RedeemGrindTicketsMulti','read']);self.assertEqual(s.reads,[True])
 def test_campaign_refill_uses_receipt_then_one_batch_star_read(self):
  s=NativeSession();_,result=self.campaign(s)
  self.assertIsNone(result['error']);self.assertEqual((result['crystalsSpent'],result['battlesStarted']),(50,1))
  self.assertEqual(s.calls,['read','RefreshEnergy','battle','read']);self.assertEqual(s.reads,[True,True])
 def test_farming_and_player_pending_sim_reconcile_before_purchase(self):
  for route in (self.farm,self.level):
   s=NativeSession(current=6)
   _,result=route(s,maximum=2)
   self.assertIsNone(result['error'])
   index=s.calls.index('RefreshEnergy');self.assertEqual(s.calls[index-1],'read')
   self.assertEqual(s.calls.count('RefreshEnergy'),1);self.assertTrue(all(s.reads))
 def test_reconciled_quote_must_fit_remaining_budget_and_price_ceiling(self):
  costs=[dict(id='PREMIUM',type=3,minQuantity=p,maxQuantity=p) for p in (50,100,150,200)]
  for route in (self.farm,self.level):
   for cap,budget in ((200,75),(50,200)):
    s=NativeSession(current=6);s.after_sim_purchases=1
    with self.subTest(route=route.__name__,cap=cap,budget=budget),patch.dict(farming.CATALOGUE['dailyCaps'],{farming.REFILL_CAPS[1]:dict(purchaseCost=costs)}),refills.policy(dict(autoEnergyRefills=True,energyRefillMax=cap)):
     _,result=route(s,maximum=2,budget=budget)
    self.assertIsNone(result['error']);self.assertNotIn('RefreshEnergy',s.calls)
    self.assertIn('read',s.calls);self.assertEqual(result.get('spent',result.get('crystalsSpent')),0)
 def test_reconciled_new_daily_cap_blocks_purchase(self):
  for route in (self.farm,self.level):
   s=NativeSession(current=6);s.after_sim_purchases=3
   _,result=route(s,maximum=2,budget=1000)
   self.assertIsNone(result['error']);self.assertNotIn('RefreshEnergy',s.calls)
 def test_all_routes_missing_receipt_add_only_one_compact_confirmation(self):
  for route in (self.farm,self.level,self.campaign):
   s=NativeSession();s.response=None
   _,result=route(s)
   self.assertIsNone(result['error']);index=s.calls.index('RefreshEnergy')
   self.assertEqual(s.calls[index+1],'read');self.assertEqual(s.calls.count('RefreshEnergy'),1)
   self.assertEqual(len(s.reads),3 if route!=self.level else 2);self.assertTrue(all(s.reads));self.assertEqual(s.enrichments,0)
 def test_all_routes_refill_failure_stops_without_followup_sim_or_battle(self):
  for route in (self.farm,self.level,self.campaign):
   s=NativeSession();s.extra_debit=1
   _,result=route(s)
   self.assertIn('did not match',result['error']);self.assertEqual(s.calls.count('RefreshEnergy'),1)
   self.assertNotIn('RedeemGrindTicketsMulti',s.calls);self.assertNotIn('battle',s.calls)
 def test_two_confirmed_refills_respect_one_budget_and_native_cap_increment(self):
  s=NativeSession();s.gain=6
  _,result=self.level(s,maximum=3,budget=100)
  self.assertIsNone(result['error']);self.assertEqual((result['refills'],result['crystalsSpent'],result['sims']),(2,100,2))
  self.assertEqual(s.calls.count('RefreshEnergy'),2);self.assertEqual(s.purchases,2)
 def test_native_session_identity_guard_survives_reloaded_protocol_class(self):
  # protocol.native_session must recognize the old named class held by a
  # linked account, rather than weakening pre-purchase guards after reload.
  old_class=protocol.Session
  try:
   protocol.Session=type('Session',(),{})
   s=NativeSession();p=copy.deepcopy(s.profile);p['currencies'][0]['quantity']-=1
   self.assertTrue(protocol.native_session(s))
   with self.assertRaisesRegex(ValueError,'Reconcile native resources'):self.buy(s,p)
   self.assertEqual(s.calls,[])
  finally:protocol.Session=old_class


if __name__=='__main__':unittest.main()
