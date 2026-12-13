import sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import questdonations as quests

PARENT='Guild_Social_1';TASK='Guild_Social_1_1'

class Session:
 def __init__(self,advance=True,exact=True):
  self.current=0;self.owned=25;self.crystals=100;self.advance=advance;self.exact=exact;self.calls=[];self.given=0;self.snapshot()
 def snapshot(self):
  self._initial={1:[b'self'],40:[field(1,field(1,'guild'))],5:[field(10,field(1,'001')+field(2,self.owned))],21:[field(1,PARENT)+field(2,int(self.current>=10))+field(3,1),field(1,TASK)+field(2,self.current)+field(3,10)]}
 def account(self):return dict(serverTime=1,level=85,roster=[],currencies=[dict(type=1,quantity=100),dict(type=2,quantity=self.crystals)])
 def status(self):
  row=field(1,'request')+field(2,'other')+field(3,1000)+field(4,field(1,'001')+field(2,11))+field(5,self.given)+field(6,10)+field(7,self.given)+field(8,10)+field(9,self.owned)
  return {1:[field(1,row)]}
 def rpc(self,service,method,payload):
  self.calls.append((service,method,payload))
  if method=='GetExchangeDonationRequests':return self.status()
  if (service,method)!=('GuildRpc','DonateToExchangeDonationRequest'):raise AssertionError('Unexpected method')
  request=decode(payload);quantity=first(request,2)
  if text(request,1)!='request' or not 0<quantity<=10-self.given:raise AssertionError('Invalid request or donation cap')
  self.owned-=quantity if self.exact else quantity+1;self.given+=quantity
  if self.advance:self.current+=quantity
  self.snapshot();return self.status()

class DonationQuestTests(unittest.TestCase):
 def setUp(self):
  self.reserve=patch.object(quests.objective_resources,'needs',return_value={});self.reserve.start();self.addCleanup(self.reserve.stop)
 def test_native_request_quantity_inventory_and_child_counter_are_verified(self):
  s=Session();_,r=quests.run(s,{},lambda _:None)
  self.assertIsNone(r['error'],r);self.assertEqual((r['donated'],r['requests'],s.current),(10,1,10))
  self.assertEqual(r['results'][0]['status'],'progress verified');self.assertEqual(r['spent'],{})
  self.assertEqual([(c[0],c[1]) for c in s.calls],[('GuildRpc','GetExchangeDonationRequests'),('GuildRpc','DonateToExchangeDonationRequest')])
 def test_owned_quest_reservations_and_native_available_quantity_are_preserved(self):
  s=Session()
  with patch.object(quests.objective_resources,'needs',return_value={'001':23}):_,r=quests.run(s,dict(maxDonations=1),lambda _:None)
  self.assertEqual(r['donated'],2);self.assertEqual(s.owned,23);self.assertEqual(s.current,2)
 def test_read_only_inspection_performs_no_donation(self):
  s=Session();_,r=quests.run(s,dict(inspectOnly=True),lambda _:None)
  self.assertTrue(r['readOnly']);self.assertEqual(s.current,0);self.assertEqual(len(s.calls),1)
  self.assertEqual(r['results'][0]['eligible'][0]['quantity'],10)
 def test_own_expired_wrong_item_and_filled_requests_are_ineligible(self):
  s=Session();raw=decode(first(decode(first(s.status(),1)),1))
  cases=({2:[b'self']},{3:[1]},{4:[field(1,'001')+field(2,7)]},{5:[10]},{7:[10]},{9:[0]})
  for update in cases:
   data={**raw,**update};encoded=b''.join(field(k,v) for k,values in data.items() for v in values)
   with self.subTest(update=update):self.assertEqual(quests.options(s._initial,s.account(),{1:[encoded]},10,{}),[])
 def test_fully_reserved_inventory_never_sends_a_donation(self):
  s=Session()
  with patch.object(quests.objective_resources,'needs',return_value={'001':25}):_,r=quests.run(s,{},lambda _:None)
  self.assertEqual(len(s.calls),1);self.assertEqual(r['donated'],0);self.assertEqual(r['results'][0]['status'],'blocked')
 def test_inactive_session_is_an_error_but_unavailable_exchange_is_a_blocker(self):
  for code in (5,9):
   s=Session()
   with patch.object(s,'rpc',side_effect=quests.RpcError(code)) as rpc:_,r=quests.run(s,{},lambda _:None)
   self.assertEqual(rpc.call_count,1);self.assertEqual(bool(r['error']),code==5)
 def test_no_membership_does_not_create_a_guild_or_request(self):
  s=Session();s._initial.pop(40);_,r=quests.run(s,{},lambda _:None)
  self.assertEqual(s.calls,[]);self.assertEqual(r['results'][0]['status'],'blocked')
 def test_ready_objective_does_not_read_requests(self):
  s=Session();s.current=10;s.snapshot();_,r=quests.run(s,{},lambda _:None)
  self.assertEqual(s.calls,[]);self.assertEqual(r['donated'],0)
 def test_inventory_or_counter_mismatch_stops_after_one_write(self):
  for args in (dict(advance=False),dict(exact=False)):
   s=Session(**args);_,r=quests.run(s,{},lambda _:None)
   self.assertIn('did not match',r['error']);self.assertEqual(len(s.calls),2)
 def test_saved_stalled_counter_prevents_a_later_donation_even_when_request_status_changed(self):
  s=Session(advance=False);_,r=quests.run(s,{},lambda _:None);s.given=0
  quests.run(s,{},lambda _:None);self.assertEqual(len(s.calls),2)
 def test_unexpected_crystal_debit_is_reported(self):
  s=Session();native=s.rpc
  def bad(*args):
   result=native(*args)
   if args[1]=='DonateToExchangeDonationRequest':s.crystals-=1
   return result
  with patch.object(s,'rpc',side_effect=bad):_,r=quests.run(s,{},lambda _:None)
  self.assertEqual(r['crystalsSpent'],1);self.assertIn('did not match',r['error'])
 def test_uncertain_write_is_not_replayed_on_a_later_pass(self):
  s=Session();native=s.rpc
  def uncertain(*args):
   if args[1]=='DonateToExchangeDonationRequest':raise TimeoutError()
   return native(*args)
  with patch.object(s,'rpc',side_effect=uncertain) as rpc:
   _,r=quests.run(s,{},lambda _:None);quests.run(s,{},lambda _:None)
  self.assertIn('could not be confirmed',r['error']);self.assertEqual(sum(c.args[1]=='DonateToExchangeDonationRequest' for c in rpc.call_args_list),1)
 def test_planning_refresh_failure_is_not_reported_as_a_donation_submission(self):
  import live_controls
  s=Session();failure=live_controls.LiveCommandError(dict(commandId='cmd',commandKind='refresh',allyCode='123',requestPhase='account-refresh',exceptionType='RpcError',responseCode=3,mutationMayHaveOccurred=False))
  with patch.object(s,'account',side_effect=failure):
   with self.assertRaises(quests.DonationQuestError) as caught:quests.run(s,{},lambda _:None)
  self.assertEqual(s.calls,[]);diagnostic=caught.exception.diagnostic
  self.assertEqual(diagnostic['requestPhase'],'planning-account-refresh');self.assertFalse(diagnostic['donationRequestSubmitted'])
  self.assertEqual(diagnostic['liveCommand']['commandId'],'cmd');self.assertEqual(diagnostic['liveCommand']['responseCode'],3)
  self.assertIn('no Guild donation request sent',str(caught.exception))
 def test_queued_refill_uncertainty_before_donation_remains_distinct(self):
  import live_controls
  s=Session();failure=live_controls.LiveCommandError(dict(commandId='cmd',commandKind='energy.refill',allyCode='123',requestPhase='refill-reconciliation',exceptionType='RuntimeError',mutationMayHaveOccurred=True,reconciliationRequired=True))
  with patch.object(s,'account',side_effect=failure):
   with self.assertRaises(quests.DonationQuestError) as caught:quests.run(s,{},lambda _:None)
  diagnostic=caught.exception.diagnostic
  self.assertFalse(diagnostic['donationRequestSubmitted']);self.assertTrue(diagnostic['mutationMayHaveOccurred'])
  self.assertEqual(diagnostic['liveCommand']['commandKind'],'energy.refill');self.assertEqual(s.calls,[])
 def test_read_transport_failure_retains_endpoint_without_claiming_a_donation(self):
  s=Session();failure=TimeoutError('token=secret');failure.rpc_service='GuildRpc';failure.rpc_method='GetExchangeDonationRequests';failure.rpc_transport_phase='response-read'
  with patch.object(s,'rpc',side_effect=failure):_,result=quests.run(s,{},lambda _:None)
  diagnostic=result['results'][0]['diagnostic']
  self.assertEqual(diagnostic['request'],'GuildRpc.GetExchangeDonationRequests');self.assertFalse(diagnostic['donationRequestSubmitted'])
  self.assertEqual(diagnostic['transportKind'],'timeout');self.assertNotIn('secret',str(result))
 def test_post_donation_refresh_failure_preserves_reconciliation_baseline_and_never_replays(self):
  s=Session();original=s.account;reads=0
  def account():
   nonlocal reads
   reads+=1
   if reads==2:
    failure=TimeoutError('auth=secret');failure.rpc_service='PlayerRpc';failure.rpc_method='GetInitialData';raise failure
   return original()
  with patch.object(s,'account',side_effect=account):
   _,result=quests.run(s,{},lambda _:None)
  diagnostic=result['results'][0]['diagnostic']
  self.assertEqual(diagnostic['requestPhase'],'donation-verification-refresh');self.assertTrue(diagnostic['donationReceiptConfirmed'])
  self.assertEqual(diagnostic['beforeGear'],25);self.assertEqual(diagnostic['beforeCounter'],0);self.assertEqual(diagnostic['beforeWallet'][2],100)
  self.assertEqual(diagnostic['request'],'PlayerRpc.GetInitialData');self.assertNotIn('secret',str(result))
  # Current snapshot may have advanced: the request identity still prevents a replay.
  s.current=0;s.snapshot();quests.run(s,{},lambda _:None)
  self.assertEqual(sum(c[1]=='DonateToExchangeDonationRequest' for c in s.calls),1)
 def test_complete_all_donates_owned_surplus_without_farming_or_upgrades(self):
  import questcomplete as complete
  s=Session();empty=lambda *a,**k:(s.account(),dict(results=[]))
  with ExitStack() as stack:
   for module,name in ((complete.objectives,'run'),(complete.questlevels,'run'),(complete.questmissions,'run'),(complete.questcombat,'run'),(complete.smart,'run')):stack.enter_context(patch.object(module,name,side_effect=empty))
   stack.enter_context(patch.object(complete.objective_resources,'farm',side_effect=AssertionError('Farming disabled')))
   stack.enter_context(patch.object(complete.upgrades,'run',side_effect=AssertionError('Upgrades disabled')))
   _,r=complete.run(s,dict(maxPasses=1,autoResources=False,autoFarming=False,autoUpgrades=False,crystalLimit=0,creditLimit=0),lambda _:None)
  self.assertIsNone(r['error'],r);self.assertEqual(s.current,10);self.assertEqual(r['creditsSpent'],0);self.assertEqual(r['crystalsSpent'],0)
 def test_smart_complete_runs_active_donation_lesson_without_resource_preparation(self):
  import smart,questcomplete
  s=Session();empty=lambda *a,**k:(s.account(),dict(results=[]))
  with ExitStack() as stack:
   for module,name in ((smart.questcombat,'run'),(smart.free_rewards,'claim_all_free'),(questcomplete,'run')):stack.enter_context(patch.object(module,name,side_effect=empty))
   stack.enter_context(patch.object(smart.objective_resources,'farm',side_effect=AssertionError('Farming disabled')))
   _,r=smart.run(s,dict(steps=['quests'],autoResources=False,autoFarming=False,autoUpgrades=False,crystalLimit=0),lambda _:None)
  self.assertIsNone(r['error'],r);self.assertEqual(s.current,10)
 def test_invalid_options_are_rejected(self):
  for payload in (dict(maxDonations=0),dict(maxDonations=True),dict(inspectOnly=1),dict(crystalLimit=1)):
   with self.assertRaises(ValueError):quests.run(None,payload,lambda _:None)

if __name__=='__main__':unittest.main()
