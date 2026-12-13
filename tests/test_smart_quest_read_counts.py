"""Offline request counts and safety boundaries for Smart quest constituents."""
import sys,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import grand_arena as ga,grand_arena_quests as gac,gac_quest_journal as ledger
import job_control,questcombat as qc,questshipments,queststores,shop
from protocol import decode,field,first,text
from test_grand_arena_quests import Session as GacSession,rows
from test_quest_shipments import Session as ShipmentSession,offer
from test_quest_stores import Session as GuildSession


class CountedPurchases:
 """Real shop/quest code, native-shaped receipts, no transport or disk store."""
 def __init__(self,*args,receipt='exact',missing_counter=False,change_identity=False,change_profile=False,change_target=False,**kwargs):
  self.reads=0;self.receipt=receipt;self.missing_counter=missing_counter
  self.change_identity=change_identity;self.change_profile=change_profile;self.change_target=change_target
  super().__init__(*args,**kwargs)
 def account(self):
  self.reads+=1;self.update();self._initial[1]=[b'account-A'];self._initial[2]=[field(19,111222333)]
  profile=super().account();profile['allyCode']='111222333'
  if self.calls:
   if self.missing_counter:self._initial[21]=[raw for raw in self._initial[21] if text(decode(raw),1)!=self.task]
   if self.change_identity:self._initial[1]=[b'account-B']
   if self.change_profile:profile['allyCode']='999888777'
   if self.change_target:
    self._initial[21]=[field(1,self.task)+field(2,self.current)+field(3,self.target+1) if text(decode(raw),1)==self.task else raw for raw in self._initial[21]]
  return profile
 def rpc(self,service,method,payload):
  request=decode(payload);selected=next(item for kind,item in self.offers if kind==first(request,1) and text(decode(item),12)==text(request,2))
  cost=decode(first(decode(selected),14));price=first(cost,4)
  super().rpc(service,method,payload)
  if self.receipt=='missing':return {}
  if self.receipt=='timeout':raise TimeoutError('offline unknown write')
  if self.receipt=='missing-items':self.gear-=1
  credit=field(13,field(1,'001')+field(2,1))
  debit=field(1,field(1,self.currency)+field(2,price))
  if self.receipt=='complex':credit+=field(2,field(1,'unexpected'))
  return {1:[field(1,credit)+field(2,debit)]}


class CountedShipments(CountedPurchases,ShipmentSession):currency=1
class CountedGuild(CountedPurchases,GuildSession):currency=17


class SmartPurchaseReadTests(unittest.TestCase):
 def run_quest(self,session,**options):
  module=queststores if session.currency==17 else questshipments
  options.setdefault('tokenLimit' if session.currency==17 else 'creditLimit',10000)
  return module.run(session,options,lambda _:None)[1]
 def shipments(self,count=4,**kwargs):
  return CountedShipments(target=count,offers=[offer(str(i),10) for i in range(count)],**kwargs)
 def guild(self,count=4,price=100,**kwargs):
  session=CountedGuild(**kwargs);session.offers=[offer(str(i),price,'GUILDCURRENCY',7) for i in range(count)];session.update();return session
 def test_exact_shipment_batch_reduces_four_verification_reads_to_one(self):
  session=self.shipments()
  with patch.object(shop,'buy',wraps=shop.buy) as buy:
   result=self.run_quest(session)
  self.assertIsNone(result['error']);self.assertEqual((len(session.calls),session.reads,buy.call_count),(4,2,1))
  self.assertEqual((result['purchases'],result['creditsSpent'],session.current),(4,40,4))
  self.assertEqual(result['results'][0]['current'],4)
  self.assertEqual(len(buy.call_args.args[1]['offerKeys']),4)
 def test_exact_guild_batch_reduces_four_verification_reads_to_one(self):
  session=self.guild()
  with patch.object(shop,'buy',wraps=shop.buy) as buy:
   result=self.run_quest(session)
  self.assertIsNone(result['error']);self.assertEqual((len(session.calls),session.reads,buy.call_count),(4,2,1))
  self.assertEqual((result['spent'],session.current),({17:400},400))
  self.assertEqual(len(buy.call_args.args[1]['offerKeys']),4)
 def test_batches_never_exceed_ten_and_final_partial_batch_is_verified(self):
  for session in (self.shipments(25),self.guild(25,10)):
   with self.subTest(currency=session.currency),patch.object(shop,'buy',wraps=shop.buy) as buy:
    result=self.run_quest(session,maxPurchases=30)
   self.assertIsNone(result['error']);self.assertEqual((len(session.calls),session.reads),(25,4))
   self.assertEqual([len(call.args[1]['offerKeys']) for call in buy.call_args_list],[10,10,5])
 def test_only_remaining_shipment_count_is_admitted(self):
  session=self.shipments(8);session.current=6;session.update()
  result=self.run_quest(session)
  self.assertEqual((len(session.calls),session.current,result['purchases']),(2,8,2))
 def test_guild_batch_never_spends_past_remaining_counter(self):
  session=self.guild();session.current=250;session.update()
  result=self.run_quest(session)
  self.assertEqual((len(session.calls),session.current,result['spent']),(1,350,{17:100}))
  self.assertLess(session.current,400) # Another 100-token quote would overshoot.
 def test_wallet_budget_and_purchase_limits_bound_each_batch(self):
  for factory,options,expected in ((self.shipments,dict(creditLimit=25),2),(self.shipments,dict(maxPurchases=2),2),(self.guild,dict(tokenLimit=250),2),(self.guild,dict(maxPurchases=2),2)):
   with self.subTest(options=options,currency=factory):
    session=factory();result=self.run_quest(session,**options)
    self.assertEqual(len(session.calls),expected);self.assertEqual(result['purchases'],expected)
  session=self.guild();session.tokens=250;self.run_quest(session);self.assertEqual(len(session.calls),2)
 def test_incomplete_receipts_reconcile_each_write_without_claiming_savings(self):
  for factory in (self.shipments,self.guild):
   for receipt in ('missing','complex'):
    with self.subTest(factory=factory,receipt=receipt):
     session=factory(receipt=receipt);result=self.run_quest(session)
     self.assertIsNone(result['error']);self.assertEqual((len(session.calls),session.reads),(4,5))
 def test_incomplete_receipt_with_no_progress_stops_before_second_purchase(self):
  for factory in (self.shipments,self.guild):
   session=factory(receipt='missing',advance=False);result=self.run_quest(session)
   self.assertEqual((len(session.calls),session.reads),(1,3))
   self.assertIn('saved quest counter',result['error'] or result.get('reason',''))
   self.run_quest(session);self.assertEqual(len(session.calls),1)
 def test_exact_receipts_do_not_invent_a_stalled_saved_counter(self):
  for factory in (self.shipments,self.guild):
   session=factory(advance=False);result=self.run_quest(session)
   self.assertEqual(session.reads,2);self.assertEqual(session.current,0)
   self.assertFalse(any(r['status']=='progress verified' for r in result['results']))
   self.assertIn('saved quest counter',result['error'] or result.get('reason',''))
 def test_missing_counter_and_changed_identity_stop_early_reconciled_batches(self):
  for factory in (self.shipments,self.guild):
   for option,message in ((dict(missing_counter=True),'counter is missing'),(dict(change_identity=True),'identity changed'),(dict(change_target=True),'target changed')):
    with self.subTest(factory=factory,option=option):
     session=factory(receipt='missing',**option);result=self.run_quest(session)
     self.assertEqual((len(session.calls),session.reads),(1,3))
     self.assertIn(message,result['error'] or result.get('reason',''))
 def test_final_batch_rejects_missing_counter_and_profile_identity_change(self):
  for factory in (self.shipments,self.guild):
   for option in (dict(missing_counter=True),dict(change_profile=True),dict(change_identity=True),dict(change_target=True)):
    with self.subTest(factory=factory,option=option):
     session=factory(**option);result=self.run_quest(session)
     self.assertEqual(session.reads,2)
     self.assertFalse(any(r['status']=='progress verified' for r in result['results']))
     self.assertTrue(result['error'] or result.get('reason'))
 def test_counter_jump_on_early_reconciliation_cannot_buy_past_completion(self):
  for factory in (self.shipments,self.guild):
   session=factory(receipt='missing');original=session.rpc
   def jump(*args):
    result=original(*args);session.current=session.target;session.update();return result
   with patch.object(session,'rpc',side_effect=jump):result=self.run_quest(session)
   self.assertEqual(len(session.calls),1)
   self.assertIn('beyond the admitted',result['error'])
 def test_raw_player_identity_mismatch_stops_before_any_purchase(self):
  session=self.shipments();original=session.account
  def mismatched():
   profile=original();session._initial[2]=[field(19,999888777)];return profile
  with patch.object(session,'account',side_effect=mismatched):result=self.run_quest(session)
  self.assertEqual(session.calls,[]);self.assertIn('identity does not match',result['error'])
 def test_native_identity_is_required_before_any_purchase(self):
  session=self.shipments();original=session.account
  def unidentified():
   profile=original();session._initial.pop(1);return profile
  with patch.object(session,'account',side_effect=unidentified),patch.object(queststores,'native_session',return_value=True):
   result=self.run_quest(session)
  self.assertEqual(session.calls,[]);self.assertIn('identity is unavailable',result['error'])
 def test_unknown_write_and_missing_inventory_stop_without_retry(self):
  for factory in (self.shipments,self.guild):
   for receipt,expected in (('timeout',1),('missing-items',4)):
    with self.subTest(factory=factory,receipt=receipt):
     session=factory(receipt=receipt);result=self.run_quest(session)
     self.assertEqual(len(session.calls),expected);self.assertTrue(result['error'])
 def test_quotes_are_pinned_and_no_unselected_offer_is_bought(self):
  session=self.shipments(3);session.offers.append(offer('unneeded',100));session.update()
  with patch.object(shop,'buy',wraps=shop.buy) as buy:
   result=self.run_quest(session)
  self.assertIsNone(result['error']);self.assertNotIn('unneeded',session.calls)
  self.assertEqual(buy.call_args.kwargs['price_ceilings'],{f'shipment:2:{i}':10 for i in range(3)})
  self.assertEqual(buy.call_args.args[1]['limits'],{'1':30})
 def test_cancellation_is_not_swallowed_or_followed_by_a_write(self):
  session=self.shipments();original=session.rpc
  def cancelled(*args):
   if session.calls:raise job_control.JobCancelled()
   return original(*args)
  with patch.object(session,'rpc',side_effect=cancelled),self.assertRaises(job_control.JobCancelled):self.run_quest(session)
  self.assertEqual((len(session.calls),session.reads),(1,1))


class SmartGacReadTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(patch.object(gac,'native_session',return_value=True))
  self.stack.enter_context(patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3',zones={'home':0})}}))
  self.stack.enter_context(patch.object(qc,'conditions',side_effect=lambda initial,profile:rows(self.session.counts)))
  self.session=GacSession();self.session._gac_quest_journal=ledger.Journal()
  self.profile=self.session.account();self.reads=self.stack.enter_context(patch.object(self.session,'account',wraps=self.session.account))
 def run_quest(self,**kwargs):return gac.run(self.session,self.profile,**kwargs)[1]
 def test_three_known_no_phase_skips_need_zero_full_reads_or_rpcs(self):
  with job_control.attach(dict(id='same-run')):
   self.session._gac_quest_no_phase_run='same-run'
   for _ in range(3):self.assertEqual(self.run_quest()['battles'],0)
  self.assertEqual(self.reads.call_count,0);self.assertEqual(self.session.calls,[])
 def test_first_no_phase_check_is_fresh_and_repeats_are_free(self):
  self.session.phase=1
  with job_control.attach(dict(id='same-run')):
   for _ in range(3):self.run_quest()
  self.assertEqual(self.reads.call_count,1)
  self.assertEqual([method for _,method,_ in self.session.calls],['GetTerritoryMapStatuses'])
 def test_failed_quest_skips_are_session_and_run_scoped(self):
  with job_control.attach(dict(id='same-run')):
   gac.failed_in_run(self.session).update(r['id'] for r in rows())
   for _ in range(3):self.run_quest()
  self.assertEqual(self.reads.call_count,0);self.assertEqual(self.session.calls,[])
  self.session.phase=1
  with job_control.attach(dict(id='new-run')):self.run_quest()
  self.assertEqual(self.reads.call_count,1)
  other=GacSession(phase=1);other._gac_quest_journal=ledger.Journal()
  with job_control.attach(dict(id='same-run')),patch.object(other,'account',wraps=other.account) as read:
   gac.run(other,other.account());self.assertEqual(read.call_count,2)
 def test_one_failed_quest_cannot_suppress_fresh_admission_of_another(self):
  self.session.phase=1
  with job_control.attach(dict(id='same-run')):
   gac.failed_in_run(self.session).add('han');self.run_quest()
  self.assertEqual(self.reads.call_count,1);self.assertEqual(len(self.session.calls),1)
 def test_real_admission_and_post_battle_verification_remain_fresh(self):
  self.session._account_read_cache=('old','old','old')
  result=self.run_quest(maximum=1)
  self.assertEqual(result['battles'],1);self.assertIsNone(result['error']);self.assertEqual(self.reads.call_count,2)
  self.assertIsNone(self.session._account_read_cache)
  self.assertEqual([m for _,m,_ in self.session.calls],['GetTerritoryMapStatuses','BattleStart','BattleFinish','GetTerritoryMapStatuses'])
  self.assertTrue(any(r['status']=='progress verified' for r in result['results']))
 def test_inspect_only_does_not_reuse_the_terminal_run_skip(self):
  with job_control.attach(dict(id='same-run')):
   self.session._gac_quest_no_phase_run='same-run';gac.failed_in_run(self.session).update(r['id'] for r in rows())
   _,result=ga.run(self.session,dict(inspectOnly=True,questId='han'),lambda _:None)
  self.assertTrue(result['readOnly']);self.assertEqual(self.reads.call_count,1)
  self.assertEqual([m for _,m,_ in self.session.calls],['GetTerritoryMapStatuses'])
 def test_old_no_phase_run_does_not_suppress_new_run_or_direct_call(self):
  self.session._gac_quest_no_phase_run='old-run';self.session.phase=1
  with job_control.attach(dict(id='new-run')):self.run_quest()
  self.assertEqual(self.reads.call_count,1)
  self.run_quest();self.assertEqual(self.reads.call_count,2)


if __name__=='__main__':unittest.main()
