"""Count real GetInitialData dispatches through native Session wrappers."""
import copy,unittest
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture,NOW,IDENTIFIER
import protocol,smart,smart_snapshot as local,account_updates,farming,activities,free_rewards
from protocol import field,decode,first,account_snapshot,confirmed_account_snapshot,text
# The production registry eagerly loads/reloads helper features before jobs.
# Load it before setUp patches; a first lazy import inside an alt worker would
# otherwise replace the mocked operation scope during this isolated test file.
import actions

KEY=activities.mission_key(decode(IDENTIFIER))
UNIT=field(1,'new-unit')+field(2,'VADER:ONE_STAR')+field(8,1)+field(9,1)+field(19,1)

class MixedFixture(NativeFixture):
 def __init__(self):
  super().__init__();self.stored={1:700};self.tickets=200;self.gear=0;self.credits=0;self.units=[];self.quest=10;self.claimed_energy=set()
 def player(self):
  return field(19,111222333)+field(3,self.level)+field(2,123)+field(7,'Fixture')+b''.join(field(4,field(1,k)+field(2,NOW+max(0,100-n)*360)+field(3,100)+field(4,360)+field(6,max(0,n-100))) for k,n in self.stored.items())+b''.join(field(34,field(1,k)+field(2,NOW)) for k in self.claimed_energy)
 def initial(self):
  initial=super().initial()
  initial[5]=[field(9,field(1,2)+field(2,self.wallet))+field(9,field(1,15)+field(2,self.tickets))+field(9,field(1,1)+field(2,self.credits))+field(10,field(1,'gear')+field(2,self.gear))+b''.join(field(1,u) for u in self.units)]
  return initial
 def rpc(self,service,method,payload=b''):
  if method not in ('RedeemGrindTicketsMulti','Craft','ClaimQuestsAndHeadlines','ClaimEnergyReward'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  if method=='ClaimEnergyReward':
   kind=first(decode(payload),1,1);self.claimed_energy.add(kind);self.stored[kind]+=45;return {1:[self.player()]}
  if method=='ClaimQuestsAndHeadlines':
   self.claimed=True
   return {99:[b'unknown']} if self.options.get('unknownClaim') else {1:[field(1,b'')]}
  if method=='Craft':
   self.units.append(UNIT);return {1:[field(1,field(2,UNIT))]}
  entry=decode(first(decode(payload),1,b''));count=first(entry,2,1)
  self.tickets-=count;self.stored[1]-=6*count;self.gear+=count;self.credits+=10*count
  delta=field(2,field(1,field(1,15)+field(2,count)))+field(1,field(1,field(1,1)+field(2,10*count))+field(13,field(1,'gear')+field(2,count)))
  if self.options.get('levelup'):self.level=86
  return {2:[delta],3:[self.player()]}

def nodes(initial,profile):return [dict(id=KEY,name='Fixture farm',energyType=1,cost=6,blocked=None,refill=None)]

class TwoSnapshotTests(unittest.TestCase):
 def setUp(self):
  for context in (patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='strict-fixture')):
   context.start();self.addCleanup(context.stop)
 def test_real_smart_free_claim_and_hundred_sims_use_exactly_two_reads(self):
  session=MixedFixture();session.tickets=100
  with patch.object(farming,'nodes',nodes),patch.dict(farming.MISSIONS,{KEY:dict(cap='',cooldown='',cost=[dict(type=8,id='PVE',minQuantity=6,maxQuantity=6)])}),patch.dict(free_rewards.CATALOGUE['challenges'],{'fixture-quest':dict(type=6,nameKey='Fixture reward')}),patch('quest_history.record_claims',return_value=0):
   profile,result=smart.run(session,dict(steps=['free','farming'],farmNode=KEY,autoFarming=True,autoResources=False,crystalLimit=0),lambda _:None)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(session.calls.count('ClaimQuestsAndHeadlines'),1)
  self.assertEqual(session.gear,100)
  self.assertEqual(farming.balance(profile,15),0)
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
  self.assertEqual(result['accountCalls']['fullAccountReads'],2)
  self.assertEqual(result['accountCalls']['previewBuilds'],1)
 def test_multiple_farms_levelup_and_new_unit_are_planned_locally(self):
  session=MixedFixture();session.options['levelup']=True;observed=[]
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   for _ in range(2):
    profile,value=farming.run(session,dict(nodeId=KEY,maxSims=20,crystalLimit=0),lambda _:None,enrich_result=False)
    self.assertIsNone(value['error']);observed.append(profile['level'])
   session.rpc('CraftingRpc','Craft',field(1,'activate-vader'));profile=account_snapshot(session)
   self.assertEqual(profile['roster'][0]['instanceId'],'new-unit')
   return profile,dict(error=None)
  with patch.object(farming,'nodes',nodes),patch.dict(farming.MISSIONS,{KEY:dict(cap='',cooldown='',cost=[dict(type=8,id='PVE',minQuantity=6,maxQuantity=6)])}):
   profile,result=run(session)
  self.assertIsNone(result['error'],result);self.assertEqual(observed,[86,86])
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual((session.gear,farming.balance(profile,1),farming.balance(profile,15)),(40,400,160))
 def test_quest_routes_checkpoint_saved_counters_before_repeating(self):
  import questcombat as q
  session=NativeFixture();session.options['noQuestPush']=True
  plan=dict(id='mission',identifier=IDENTIFIER,squad=b'team',cost=2,energyType=1)
  def conditions(initial,profile):
   value=first(decode(initial[21][0]),2)
   return [] if value>=6 else [dict(id='fixture-quest',description='Win with Echo',kind='squad-win',available=True,base='BADBATCHECHO',category='selftag_badbatchecho',current=value,target=10,remaining=10-value)]
  @local.tracked(end_only=True)
  def run(session):return q.run(session,dict(maxBattles=6),lambda _:None,enrich_result=False)
  with patch.object(q,'conditions',side_effect=conditions),patch.object(q,'battle_plan',return_value=plan),patch.object(q,'stats',return_value=b''):
   _,result=run(session)
  self.assertIsNone(result['error']);self.assertEqual(session.calls.count('BattleFinish'),6)
  self.assertEqual(session.calls.count('GetInitialData'),8)
  self.assertEqual(result['snapshotStats']['questCounterSnapshots'],6)
 def test_unknown_action_ends_run_and_blocks_later_spending_before_final_read(self):
  session=NativeFixture();session.options['unknown']=True
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session);session.rpc('StoreRpc','RefreshEnergy',field(1,1))
   with self.assertRaises(local.LocalStateUnavailable):session.rpc('StoreRpc','RefreshEnergy',field(1,1))
   return account_snapshot(session),dict(error=None)
  profile,result=run(session)
  self.assertIn('ending Smart Complete',result['error'])
  self.assertEqual(session.calls,['GetInitialData','RefreshEnergy','GetInitialData'])
  self.assertEqual(farming.balance(profile,2),1950)
 def test_direct_initial_data_and_forced_confirmation_cannot_add_a_third_read(self):
  for forced in (False,True):
   session=NativeFixture()
   @local.tracked(end_only=True)
   def run(session):
    account_snapshot(session)
    if forced:confirmed_account_snapshot(session)
    else:session.rpc('PlayerRpc','GetInitialData')
    self.fail('Intermediate confirmation must end the run')
   _,result=run(session)
   self.assertIsNotNone(result['error']);self.assertEqual(session.calls,['GetInitialData','GetInitialData'])
 def test_long_planning_and_duplicate_reads_do_not_expire_into_extra_downloads(self):
  session=NativeFixture()
  @local.tracked(end_only=True)
  def run(session):
   profile=account_snapshot(session);session._smart_snapshot.started-=3600
   for _ in range(30):profile=account_snapshot(session)
   return profile,dict(error=None)
  _,result=run(session)
  self.assertIsNone(result['error']);self.assertEqual(session.calls.count('GetInitialData'),2)
 def test_unconfirmed_response_is_not_replayed_and_final_state_is_returned(self):
  session=NativeFixture();session.options['timeout']=True
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session);session.rpc('StoreRpc','RefreshEnergy',field(1,1))
  profile,result=run(session)
  self.assertIn('TimeoutError',result['error']);self.assertEqual(farming.balance(profile,2),1950)
  self.assertEqual(session.calls,['GetInitialData','RefreshEnergy','GetInitialData'])
 def test_real_smart_unknown_claim_cannot_refresh_then_continue_farming(self):
  session=MixedFixture();session.options['unknownClaim']=True
  with patch.object(farming,'nodes',nodes),patch.dict(free_rewards.CATALOGUE['challenges'],{'fixture-quest':dict(type=6,nameKey='Fixture reward')}):
   _,result=smart.run(session,dict(steps=['free','farming'],farmNode=KEY,autoFarming=True,autoResources=False,crystalLimit=0),lambda _:None)
  self.assertIsNotNone(result['error']);self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(session.calls.count('RedeemGrindTicketsMulti'),0)
 def test_smart_uses_single_upgrade_path_without_claiming_local_state_is_a_confirmed_group(self):
  import upgrades,upgrade_receipt_runner
  session=MixedFixture()
  @local.tracked(end_only=True)
  def run(session):return upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=0),lambda _:None,requirements=[])
  with patch.object(upgrade_receipt_runner,'DeferredGearRunner',side_effect=AssertionError('Must not enter a full-snapshot grouped runner')):
   _,result=run(session)
  self.assertIsNone(result['error']);self.assertEqual(session.calls.count('GetInitialData'),2)
 def test_progress_receipts_and_native_episode_update_apply_in_order(self):
  initial={5:[b''],83:[field(1,'episode')+field(2,5)]}
  local.inventory_delta(initial,field(1,field(33,20)))
  self.assertEqual(first(decode(initial[83][0]),2),25)
  local.dynamic_updates(initial,[field(2,17)+field(3,field(1,'episode')+field(2,26))])
  self.assertEqual(first(decode(initial[83][0]),2),26)

 def test_multi_account_pipeline_includes_loading_and_reuses_selected_final(self):
  import multi_account as multi
  sessions=[]
  class Alt(MixedFixture):
   def __init__(self,record):
    super().__init__();self.code=record['allyCode'];sessions.append(self)
   def player(self):
    row=decode(super().player());row[19]=[int(self.code)];return local.encode(row)
   def active(self):return True
  accounts=[dict(allyCode=str(111000000+i),name=f'Fixture {i}') for i in range(1,9)]
  with patch.object(multi,'Session',Alt),patch.object(multi.session_store,'load',side_effect=lambda code:dict(allyCode=code)):
   result=multi.run('/api/action/smart.run',dict(steps=[],coliseumRoutine=False,merrickRoutine=False,crystalLimit=0,autoResources=False,autoUpgrades=False,autoFarming=False,autoEnergyRefills=False),accounts,lambda *_:None)
  self.assertIsNone(result['error'],result)
  self.assertEqual(sum(s.calls.count('GetInitialData') for s in sessions),16)
  for entry in result['accounts']:
   self.assertEqual(entry['result']['snapshotStats']['remoteSnapshots'],2)
   self.assertEqual(entry['result']['accountCalls']['fullAccountReads'],2)
  selected=sessions[0]
  # The parent repaints the selected account in the same operation scope.
  cache=selected._account_read_cache;selected._account_read_cache=(cache[0],cache[1]-600,cache[2])
  selected.account()
  self.assertEqual(sum(s.calls.count('GetInitialData') for s in sessions),16)
  with patch.object(account_updates,'operation_scope',return_value='new-manual-refresh'):
   account_snapshot(selected)
  self.assertEqual(selected.calls.count('GetInitialData'),3)

 def test_local_table_update_preserves_unrelated_duplicate_and_blank_records(self):
  blank=field(2,7);history_a=field(1,'history')+field(2,2);history_b=field(1,'history')+field(2,3)
  old=field(1,'offer')+field(2,0);new=field(1,'offer')+field(2,1)
  rows=[blank,history_a,old,history_b,old]
  self.assertEqual(local.upsert(rows,[new]),[blank,history_a,new,history_b])
  self.assertEqual(local.upsert(rows,[],removed=['offer']),[blank,history_a,history_b])
  self.assertEqual(local.upsert(rows,[new,new]),[blank,history_a,new,history_b])
  with self.assertRaises(ValueError):local.upsert(rows,[new,old])
  with self.assertRaises(ValueError):local.upsert(rows,[blank])

 def test_two_explicit_smart_calls_in_one_operation_each_own_their_two_reads(self):
  session=MixedFixture()
  @local.tracked(end_only=True)
  def run(session):return account_snapshot(session),dict(error=None)
  for _ in range(2):
   _,result=run(session);self.assertIsNone(result['error'])
  self.assertEqual(session.calls.count('GetInitialData'),4)

 def test_failed_final_download_cannot_trigger_a_parent_retry(self):
  class FinalFailure(MixedFixture):
   def rpc(self,service,method,payload=b''):
    if method=='GetInitialData' and 'GetInitialData' in self.calls:
     self.calls.append(method);raise TimeoutError('Final snapshot fixture timeout')
    return super().rpc(service,method,payload)
  session=FinalFailure()
  @local.tracked(end_only=True)
  def run(session):return account_snapshot(session),dict(error=None)
  _,result=run(session)
  self.assertIsNotNone(result['error'])
  with self.assertRaisesRegex(RuntimeError,'no additional account request'):
   session.account()
  self.assertEqual(session.calls.count('GetInitialData'),2)

 def test_free_store_claim_handles_native_purchase_history_with_blank_and_duplicate_ids(self):
  class FreeStore(MixedFixture):
   bought=False
   def initial(self):
    initial=super().initial()
    item=field(1,'fixture-free')+field(2,field(1,13)+field(2,0))+field(7,1)+field(15,'Fixture free offer')
    initial[18]=[field(1,item)]
    history=[b'',field(1,'historical')+field(2,1),field(1,'historical')+field(2,2)]
    if self.bought:history.append(field(1,'fixture-free')+field(2,1))
    initial[19]=[b''.join(field(1,row) for row in history)]
    return initial
   def rpc(self,service,method,payload=b''):
    if method!='BuyItem':return super().rpc(service,method,payload)
    self.calls.append(method);self._last_rpc_updates=[];self.bought=True;self.credits+=1
    return {1:[field(1,field(1,field(1,1)+field(2,1)))]}
  session=FreeStore()
  _,result=smart.run(session,dict(steps=['free'],crystalLimit=0,autoResources=False,autoUpgrades=False,autoFarming=False,autoEnergyRefills=False),lambda _:None)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.calls.count('BuyItem'),1)
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertGreaterEqual(result['details']['Free rewards and inbox']['claimed'],1)

if __name__=='__main__':unittest.main()
