import copy,sys,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text,RpcError
import activities,campaigns,energy_refills,galactic_war_unlock as unlock,job_control,questcomplete,smart,war

WAR='ship.NORMAL_DIFF';NOW=1796400000
IDENT=field(1,'C01L')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi01')
def native_war(complete=False,sim=False,level=40):
 return field(1,WAR)+field(5,level)+field(6,int(sim))+b''.join(field(2,field(1,f'{WAR}:{i}')+field(3,5 if complete else 3 if i==0 else 2)) for i in range(24))
class Session:
 def __init__(self,level=39,energy=6,materialize=True):
  self.profile=dict(allyCode='111222333',name='Fixture',level=level,xp=1,serverTime=NOW,roster=[],dailies=[],currencies=[dict(type=2,quantity=100),dict(type=15,quantity=10)],energy=[dict(type=1,current=energy)])
  self._initial={62:[field(1,IDENT)+field(2,7)]};self.calls=[];self.reads=0;self.materialize=materialize
 def account(self):self.reads+=1;return copy.deepcopy(self.profile)
 def rpc(self,service,method,payload=b''):
  self.calls.append((service,method,payload))
  if method=='RedeemGrindTicketsMulti':
   request=decode(first(decode(payload),1));count=first(request,2)
   assert first(request,1)==IDENT and count==1
   self.profile['energy'][0]['current']-=6;self.profile['currencies'][1]['quantity']-=1;self.profile['level']=40;self.profile['xp']=2
   if self.materialize:self._initial[35]=[native_war()]
   return {2:[]}
  if method=='ResetWar':
   assert text(decode(payload),1)==WAR;self._initial[35]=[native_war()];return {}
  raise AssertionError('Unexpected mock request: '+service+'.'+method)

class UnlockTests(unittest.TestCase):
 def test_below_native_level_gate_never_sends_war_requests_even_with_stale_war_state(self):
  s=Session(level=39);s._initial[35]=[native_war()];profile=s.account();before=s.reads
  with patch.object(war,'run') as battles,patch.object(war,'execute') as action:
   _,rows=activities.run_galactic_war_daily(s,profile=profile)
  self.assertEqual(rows[0]['unlockState'],'level-required');self.assertEqual(rows[0]['requiredLevel'],40);self.assertEqual(s.reads,before);self.assertEqual(s.calls,[]);battles.assert_not_called();action.assert_not_called()
 def test_sparse_legacy_fixture_is_not_complete_native_first_start_evidence(self):
  s=Session(level=40);profile=s.account();reads=s.reads
  for _ in range(2):
   _,result=unlock.prepare(s,profile,allow_progress=True,crystal_limit=100)
   self.assertEqual(result['unlockState'],'missing-native-war');self.assertIn('identity, player or inventory is missing',result['results'][-1]['reason']);self.assertIsNone(result['error'])
  self.assertEqual(s.calls,[]);self.assertEqual(s.reads,reads);self.assertNotIn(35,s._initial)
 def test_39_to_40_reuses_one_confirmed_xp_sim_then_only_real_native_war_enables_the_existing_battle_route(self):
  s=Session();profile,result=unlock.prepare(s,s.account(),allow_progress=True,crystal_limit=0,max_sims=5)
  self.assertIsNone(result['error'],result);self.assertEqual((profile['level'],result['sims'],result['unlockState']),(40,1,'available'));self.assertEqual([m for _,m,_ in s.calls],['RedeemGrindTicketsMulti'])
  reads=s.reads;unlock.prepare(s,profile,allow_progress=True,crystal_limit=0);self.assertEqual(s.reads,reads);self.assertEqual(len(s.calls),1)
  with patch.object(war,'run',return_value=(profile,dict(results=[],error=None))) as run,patch.object(war,'execute') as execute:
   activities.run_galactic_war_daily(s,profile=profile)
  run.assert_called_once();self.assertEqual(run.call_args.args[1],{'warId':WAR,'maxBattles':12});execute.assert_not_called()
 def test_confirmed_level_without_native_war_does_not_fabricate_unlock_or_attempt_a_battle(self):
  s=Session(materialize=False);profile,result=unlock.prepare(s,s.account(),allow_progress=True,max_sims=5)
  self.assertEqual(profile['level'],40);self.assertEqual(result['unlockState'],'missing-native-war');self.assertNotIn(35,s._initial);self.assertEqual(len(s.calls),1)
  with patch.object(war,'run') as run,patch.object(war,'execute') as execute:activities.run_galactic_war_daily(s,profile=profile)
  run.assert_not_called();execute.assert_not_called()
 def test_energy_exhaustion_remaining_budget_and_disabled_progress_stop_without_new_resource_actions(self):
  s=Session(energy=0)
  with patch.object(campaigns,'refill_quote',return_value={'price':50}):
   _,result=unlock.prepare(s,s.account(),allow_progress=True,crystal_limit=0)
  self.assertEqual(result['sims'],0);self.assertIsNone(result['error']);self.assertIn('remaining crystal limit',result['reason']);self.assertEqual(s.calls,[])
  with patch.object(campaigns,'level_player') as level:
   unlock.prepare(s,s.account(),allow_progress=False,crystal_limit=100)
   unlock.prepare(s,s.account(),allow_progress=True,crystal_limit=100,max_sims=0)
  level.assert_not_called();self.assertEqual(s.calls,[])
 def test_refill_policy_is_inherited_without_enabling_disabled_refills_or_other_settings(self):
  s=Session(energy=0);observed=[]
  def level(session,profile,payload,progress,**kwargs):
   observed.append((energy_refills.current()['enabled'],payload,kwargs));return profile,dict(results=[],sims=0,crystalsSpent=0,reason='Automatic energy refills are disabled')
  with energy_refills.policy(dict(autoEnergyRefills=False)),patch.object(campaigns,'level_player',side_effect=level):unlock.prepare(s,s.account(),allow_progress=True,crystal_limit=37,max_sims=12)
  self.assertEqual(observed,[(False,dict(targetLevel=40,maxSims=12,batchSize=1,crystalLimit=37),dict(enrich_result=False))]);self.assertEqual(s.calls,[])
 def test_completed_or_claimed_daily_never_resets_a_complete_war_and_expired_free_cap_resets_once(self):
  s=Session(level=40);s._initial[35]=[native_war(complete=True)];s._initial[33]=[field(1,'WAR:'+WAR)+field(2,1)+field(4,(NOW-1)*1000)]
  s.profile['dailies']=[dict(id='complete_galactic_war',current=1,target=1,claimed=True)]
  _,rows=activities.run_galactic_war_daily(s,profile=s.account());self.assertEqual(rows,[]);self.assertEqual(s.calls,[])
  s.profile['dailies'][0].update(current=0,claimed=False)
  with patch.object(war,'run',side_effect=lambda session,*args:(session.account(),dict(results=[],error=None))) as run:
   activities.run_galactic_war_daily(s,profile=s.account());activities.run_galactic_war_daily(s,profile=s.account())
  self.assertEqual([m for _,m,_ in s.calls],['ResetWar']);self.assertEqual(run.call_count,2)
 def test_native_sim_eligibility_is_never_inferred_from_level_or_unlock(self):
  s=Session(level=40);s._initial[35]=[native_war(sim=False)]
  with patch.object(war,'run',return_value=(s.profile,dict(results=[],error=None))) as run,patch.object(war,'execute') as execute:activities.run_galactic_war_daily(s,profile=s.account())
  run.assert_called_once();execute.assert_not_called()
 def test_cancellation_propagates_before_prerequisite_spending_or_war_actions(self):
  s=Session();token=job_control.begin()
  with job_control.scope(token):
   job_control.cancel(token['id'])
   with self.assertRaises(job_control.JobCancelled):unlock.prepare(s,s.account(),allow_progress=True,crystal_limit=100)
  self.assertEqual(s.calls,[])

class SmartUnlockTests(unittest.TestCase):
 def patches(self,stack,s):
  value=lambda:(s.account(),dict(results=[]))
  for module,name in ((smart.questcombat,'run'),(smart.free_rewards,'claim_all_free')):stack.enter_context(patch.object(module,name,side_effect=lambda *a,**k:value()))
  for name in ('run_challenge_dailies','run_arena_daily','run_coliseum_daily','run_resource_dailies'):stack.enter_context(patch.object(activities,name,side_effect=lambda *a,**k:(s.account(),[])))
  stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]));stack.enter_context(patch.object(smart.challenge_quests,'targets',return_value=[]));stack.enter_context(patch.object(smart.arena,'quest_run_needed',return_value=False));stack.enter_context(patch.object(smart.questdonations,'plans',return_value=[]))
 def test_daily_gw_prerequisite_precedes_quests_and_uses_remaining_account_budget(self):
  s=Session();order=[];budgets=[];original=campaigns.level_player
  def quests(*a,**k):order.append('quests');s.profile['currencies'][0]['quantity']-=20;return s.account(),dict(results=[],crystalsSpent=20)
  def level(*args,**kwargs):order.append('xp');budgets.append(args[2]['crystalLimit']);return original(*args,**kwargs)
  def battles(*a,**k):order.append('war');return s.account(),dict(results=[],error=None)
  with ExitStack() as stack:
   self.patches(stack,s);stack.enter_context(patch.object(questcomplete,'run',side_effect=quests));stack.enter_context(patch.object(campaigns,'level_player',side_effect=level));stack.enter_context(patch.object(war,'run',side_effect=battles))
   _,result=smart.run(s,dict(steps=['quests','dailies'],prioritizeQuests=True,autoResources=False,autoFarming=False,autoUpgrades=False,crystalLimit=50),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(order,['xp','war','quests']);self.assertEqual(budgets,[50]);self.assertEqual(result['crystalsSpent'],20);self.assertEqual(result['details']['Galactic War unlock prerequisites']['unlockState'],'available')
 def test_late_quest_level_change_rechecks_gw_in_the_same_smart_job_without_replaying_other_dailies(self):
  s=Session(energy=0);order=[]
  def quests(*a,**k):order.append('quests');s.profile['level']=40;s._initial[35]=[native_war()];return s.account(),dict(results=[])
  def battles(*a,**k):order.append('war');return s.account(),dict(results=[],error=None)
  with ExitStack() as stack:
   self.patches(stack,s);stack.enter_context(patch.object(questcomplete,'run',side_effect=quests));stack.enter_context(patch.object(war,'run',side_effect=battles));stack.enter_context(patch.object(campaigns,'refill_quote',return_value=None))
   challenges=stack.enter_context(patch.object(activities,'run_challenge_dailies',side_effect=lambda session:(session.account(),[])))
   _,result=smart.run(s,dict(steps=['quests','dailies'],prioritizeQuests=False,autoResources=False,autoFarming=False,autoUpgrades=False,crystalLimit=0),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(order,['quests','war']);challenges.assert_called_once();self.assertIn('Newly unlocked Galactic War',result['details']);self.assertEqual(s.calls,[])
 def test_dailies_only_never_enables_unselected_campaign_progression(self):
  s=Session()
  with ExitStack() as stack:
   self.patches(stack,s);level=stack.enter_context(patch.object(campaigns,'level_player'))
   _,result=smart.run(s,dict(steps=['dailies'],autoResources=False,autoFarming=False,autoUpgrades=False,crystalLimit=100),lambda _:None)
  level.assert_not_called();self.assertIsNone(result['error']);self.assertEqual(result['details']['Galactic War unlock prerequisites']['unlockState'],'level-required');self.assertEqual(s.calls,[])
 def test_disabled_quest_repeats_cap_quest_only_unlock_progress_to_one_sim(self):
  s=Session()
  with ExitStack() as stack:
   self.patches(stack,s);stack.enter_context(patch.object(questcomplete,'run',side_effect=lambda *a,**k:(s.account(),dict(results=[]))))
   level=stack.enter_context(patch.object(campaigns,'level_player',return_value=(s.account(),dict(results=[],sims=0,crystalsSpent=0,reason='No eligible energy'))))
   _,result=smart.run(s,dict(steps=['quests','dailies'],prioritizeQuests=True,repeatQuestCombat=False,autoResources=False,autoFarming=False,autoUpgrades=False,crystalLimit=0),lambda _:None)
  self.assertIsNone(result['error']);level.assert_called_once();self.assertEqual(level.call_args.args[2]['maxSims'],1);self.assertEqual(s.calls,[])

class NativeStartupSession:
 """Explicit full native-shaped identity fixture; sparse fixtures stay sparse."""
 def __init__(self,level=40,*,response=None,confirmed=True,failure=None):
  self.profile=dict(allyCode='111222333',name='Native fixture',level=level,serverTime=NOW,currencies=[dict(type=2,quantity=100)],dailies=[])
  self.calls=[];self.reads=0;self.response=response;self.confirmed=confirmed;self.failure=failure;self.pending=False;self.after=None
  self._initial={1:[b'native-player-fixture'],2:[field(3,level)+field(19,111222333)],5:[field(9,field(1,2)+field(2,100))]}
 def account(self):
  self.reads+=1
  if self.pending:
   self.pending=False
   if self.after:self.after(self)
   elif self.confirmed:self._initial[35]=[native_war(level=self.profile['level'])]
  return copy.deepcopy(self.profile)
 def rpc(self,service,method,payload=b''):
  self.calls.append((service,method,payload))
  if (service,method)!=('BattleRpc','ResetWar'):raise AssertionError('Unexpected live-shaped mock RPC')
  if self.failure:raise self.failure
  self.pending=True
  return {2:[native_war(level=self.profile['level'])]} if self.response is None else self.response

class FirstStartTests(unittest.TestCase):
 def prepare(self,session,profile=None):return unlock.prepare(session,session.profile if profile is None else profile)
 def assert_no_start(self,session):
  _,result=self.prepare(session);self.assertFalse(session.calls,result);self.assertEqual(session.reads,0);self.assertNotEqual(result['unlockState'],'available');return result
 def test_below_level_40_has_zero_requests_even_with_complete_empty_native_snapshot(self):
  s=NativeStartupSession(level=39);result=self.assert_no_start(s);self.assertEqual(result['unlockState'],'level-required')
 def test_complete_empty_level40_starts_once_with_exact_native_payload_and_one_confirmation(self):
  s=NativeStartupSession();profile,result=self.prepare(s)
  self.assertIsNone(result['error'],result);self.assertEqual(result['unlockState'],'available');self.assertEqual(result['crystalsSpent'],0)
  self.assertEqual(s.calls,[('BattleRpc','ResetWar',bytes.fromhex('0a10736869702e4e4f524d414c5f44494646'))]);self.assertEqual(s.reads,1)
  self.assertFalse(unlock.availability(s,profile)['war']['simAvailable'])
  self.prepare(s,profile);self.assertEqual((len(s.calls),s.reads),(1,1))
 def test_empty_list_explicit_and_absent_protobuf_repeated_field_both_mean_empty(self):
  for explicit in (False,True):
   with self.subTest(explicit=explicit):
    s=NativeStartupSession(response={});s._initial.update({35:[]} if explicit else {})
    _,result=self.prepare(s);self.assertEqual(result['unlockState'],'available');self.assertEqual((len(s.calls),s.reads),(1,1))
 def test_verified_level43_uses_its_actual_native_war_level_without_inferred_sim(self):
  s=NativeStartupSession(level=43);profile,result=self.prepare(s)
  self.assertEqual((profile['level'],result['unlockState'],len(s.calls),s.reads),(43,'available',1,1));self.assertFalse(unlock.availability(s,profile)['war']['simAvailable'])
 def test_nonempty_unknown_invalid_or_incomplete_war_is_never_treated_as_first_start(self):
  for raw in (field(1,'unrecognized'),field(1,WAR)+field(4,1),b'\x0a\xff'):
   with self.subTest(raw=raw):
    s=NativeStartupSession();s._initial[35]=[raw];self.assert_no_start(s)
 def test_missing_malformed_or_mismatched_snapshot_identity_fails_closed(self):
  changes=[lambda s:s._initial.pop(1),lambda s:s._initial.pop(2),lambda s:s._initial.pop(5),lambda s:s._initial.update({1:[b'']}),lambda s:s._initial.update({35:None}),lambda s:s._initial.update({35:[0]}),lambda s:s._initial.update({2:[b'\x0a\xff']}),lambda s:s._initial.update({2:[field(3,40)+field(19,999888777)]}),lambda s:s.profile.update(allyCode=''),lambda s:s.profile.update(level=True),lambda s:s.profile.update(level=41),lambda s:s.profile.update(serverTime=float('nan')),lambda s:s.profile.update(playerId='foreign-id'),lambda s:s.profile['currencies'][0].update(quantity=101)]
  for index,change in enumerate(changes):
   with self.subTest(index=index):
    s=NativeStartupSession();change(s);self.assert_no_start(s)
 def test_missing_profile_does_not_request_or_crash(self):
  s=NativeStartupSession();_,result=unlock.prepare(s,None);self.assertEqual(result['unlockState'],'unknown-level');self.assertEqual(s.calls,[])
 def test_missing_crystal_balance_and_nonfree_or_ambiguous_catalogue_fail_closed(self):
  s=NativeStartupSession();s.profile['currencies']=[];self.assert_no_start(s)
  s=NativeStartupSession()
  with patch.dict(war.WARS,{'foreign':{}},clear=False):self.assert_no_start(s)
  s=NativeStartupSession();cap=war.WARS[WAR]['cap']
  with patch.dict(war.CAPS,{cap:dict(maxActions=1,purchaseCost=[{'price':1}])}):self.assert_no_start(s)
 def test_active_consumed_reset_cap_is_rejected_but_expired_cap_is_allowed(self):
  s=NativeStartupSession();s._initial[33]=[field(1,'WAR:'+WAR)+field(2,1)+field(4,(NOW+60)*1000)]
  self.assertIn('allowance is exhausted',self.assert_no_start(s)['results'][-1]['reason'])
  s._initial[33]=[field(1,'WAR:'+WAR)+field(2,1)+field(4,(NOW-1)*1000)]
  _,result=self.prepare(s);self.assertEqual(result['unlockState'],'available')
 def test_duplicate_or_malformed_reset_cap_is_not_assumed_free(self):
  for caps in ([field(1,'WAR:'+WAR)+field(2,0)+field(2,1)],[field(1,'WAR:'+WAR)+field(2,'invalid')],[field(1,'WAR:'+WAR),field(1,'WAR:'+WAR)]):
   with self.subTest(caps=caps):
    s=NativeStartupSession();s._initial[33]=caps;self.assert_no_start(s)
 def test_unknown_transport_never_retries_at_later_boundary_or_new_job(self):
  from urllib.error import URLError
  s=NativeStartupSession(failure=URLError(TimeoutError('redacted secret endpoint')))
  with job_control.scope(job_control.begin()):_,first_result=self.prepare(s)
  with job_control.scope(job_control.begin()):_,second_result=self.prepare(s)
  self.assertEqual(len(s.calls),1);self.assertEqual(s.reads,0);self.assertEqual(first_result['unlockState'],'startup-unconfirmed');self.assertEqual(second_result['error'],first_result['error']);self.assertFalse(second_result['firstStart']['requestSent']);self.assertNotIn('secret',first_result['error']);self.assertEqual(first_result['firstStart']['transportKind'],'timeout')
 def test_native_code4_is_sessionexpired_rejection_not_an_unknown_transport_result(self):
  s=NativeStartupSession(failure=RpcError(4));_,result=self.prepare(s);self.prepare(s)
  self.assertEqual((len(s.calls),s.reads),(1,0));self.assertEqual(result['unlockState'],'startup-rejected');self.assertIn('SESSIONEXPIRED',result['error']);self.assertEqual(result['firstStart']['responseCode'],4);self.assertEqual(result['results'][-1]['status'],'blocked')
 def test_other_native_rejection_does_not_refresh_or_repeat(self):
  s=NativeStartupSession(failure=RpcError(9));_,result=self.prepare(s);self.prepare(s)
  self.assertEqual((len(s.calls),s.reads),(1,0));self.assertEqual(result['firstStart']['responseCode'],9);self.assertNotIn('unknown result',result['error'])
 def test_no_war_after_success_response_remains_unconfirmed_without_second_reset(self):
  s=NativeStartupSession(response={},confirmed=False);_,result=self.prepare(s);self.prepare(s)
  self.assertEqual((len(s.calls),s.reads),(1,1));self.assertEqual(result['unlockState'],'startup-unconfirmed');self.assertIn('no unique native Galactic War',result['error']);self.assertNotEqual(unlock.availability(s,s.profile)['state'],'available')
 def test_bad_or_incomplete_receipt_is_unconfirmed_without_confirmation_reads_or_replay(self):
  partial=field(1,WAR)+field(5,40)+field(2,field(1,WAR+':0')+field(3,3))
  for response in ({2:[field(1,'foreign')+field(5,40)]},{2:[partial]},{2:[native_war(complete=True)]},{2:[native_war(),native_war()]},{1:[b'\xff']},{3:[b'unknown']}):
   with self.subTest(response=response):
    s=NativeStartupSession(response=response);_,result=self.prepare(s);self.prepare(s)
    self.assertEqual((len(s.calls),s.reads),(1,0));self.assertEqual(result['unlockState'],'startup-unconfirmed');self.assertTrue(result['error'])
 def test_confirmation_identity_change_does_not_unlock_or_use_foreign_profile(self):
  s=NativeStartupSession()
  def foreign(session):
   session.profile['allyCode']='999888777';session._initial[2]=[field(3,40)+field(19,999888777)];session._initial[35]=[native_war()]
  s.after=foreign;profile,result=self.prepare(s);self.assertEqual(profile['allyCode'],'111222333');self.assertIn('identity changed',result['error'])
  self.prepare(s,profile);self.assertEqual((len(s.calls),s.reads),(1,1))
 def test_changed_native_player_id_and_malformed_confirmation_do_not_replay(self):
  for change in (lambda s:s._initial.update({1:[b'foreign-native-id']}),lambda s:s._initial.update({2:[b'\xff']}),lambda s:s._initial.update({35:[field(1,WAR)+field(5,40)]})):
   with self.subTest(change=change):
    s=NativeStartupSession();s.after=change;profile,result=self.prepare(s);self.assertTrue(result['error']);self.prepare(s,profile);self.assertEqual((len(s.calls),s.reads),(1,1))
 def test_confirmation_read_failure_is_not_followed_by_another_read_or_start(self):
  s=NativeStartupSession()
  def fail(session):raise TimeoutError('private transport details')
  s.after=fail;_,result=self.prepare(s);self.prepare(s);self.assertEqual((len(s.calls),s.reads),(1,1));self.assertIn('TimeoutError',result['error']);self.assertNotIn('private',result['error'])
 def test_unexpected_crystal_debit_is_retained_and_stops_continuation(self):
  s=NativeStartupSession()
  def debit(session):
   session.profile['currencies'][0]['quantity']=99;session._initial[5]=[field(9,field(1,2)+field(2,99))];session._initial[35]=[native_war()]
  s.after=debit;profile,result=self.prepare(s);self.assertEqual(profile['currencies'][0]['quantity'],99);self.assertEqual(result['crystalsSpent'],1);self.assertIn('Crystals decreased',result['error']);self.assertNotEqual(unlock.availability(s,profile)['state'],'available')
  _,again=self.prepare(s,profile);self.assertEqual(again['crystalsSpent'],0);self.assertEqual((len(s.calls),s.reads),(1,1))
 def test_confirmed_success_is_not_replayed_if_a_later_native_snapshot_is_empty(self):
  s=NativeStartupSession();profile,result=self.prepare(s);s._initial.pop(35)
  _,again=self.prepare(s,profile);self.assertNotEqual(again['unlockState'],'available');self.assertEqual((len(s.calls),s.reads),(1,1))
 def test_separate_account_session_has_its_own_start_guard(self):
  a=NativeStartupSession(failure=RpcError(9));b=NativeStartupSession();self.prepare(a);_,result=self.prepare(b)
  self.assertEqual(result['unlockState'],'available');self.assertEqual(len(a.calls),1);self.assertEqual(len(b.calls),1)
 def test_cancellation_after_send_retains_unknown_guard_and_no_second_send(self):
  s=NativeStartupSession();token=job_control.begin()
  def cancelled(*args):s.calls.append(args);job_control.cancel(token['id']);job_control.checkpoint()
  with job_control.scope(token),patch.object(s,'rpc',side_effect=cancelled):
   with self.assertRaises(job_control.JobCancelled):self.prepare(s)
  self.prepare(s);self.assertEqual((len(s.calls),s.reads),(1,0));self.assertEqual(unlock.availability(s,s.profile)['state'],'startup-unconfirmed')

if __name__=='__main__':unittest.main()
