import copy,sys,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text,RpcError
import smart,smart_preflight as preflight,energy_refills as refills,farming,free_rewards,activities,questcomplete,galactic_war_unlock

NOW=1796400000

class NativeSession:
 def __init__(self,*,wallet=1000,level=85,kinds=(1,3,6,5),counts=None,code='111222333'):
  self.profile=dict(allyCode=code,name='Preflight fixture',level=level,serverTime=NOW,roster=[],dailies=[],currencies=[dict(type=2,quantity=wallet)],energy=[dict(type=k,current=500,maximum=144) for k in kinds])
  self.counts={k:0 for k in kinds};self.counts.update(counts or {});self.expiry=NOW+3600;self.reads=0;self.calls=[];self.failure=None;self.wrong_debit=False;self.stale_count=False;self.after=None;self.claims={};self._initial={};self.sync()
 def sync(self):
  player=field(3,self.profile['level'])+field(19,int(self.profile['allyCode']))
  player+=b''.join(field(4,field(1,e['type'])+field(3,e['maximum'])+field(6,max(0,e['current']-e['maximum']))) for e in self.profile['energy'])
  self._initial.update({1:[('native-'+self.profile['allyCode']).encode()],2:[player],5:[field(9,field(1,2)+field(2,self.profile['currencies'][0]['quantity']))],33:[field(1,farming.REFILL_CAPS[k])+field(3,n)+field(4,self.expiry) for k,n in self.counts.items()]})
  if self.claims:
   self._initial[21]=[field(1,id)+field(2,r['current'])+field(3,r['target'])+field(4,int(r['claimed']))+field(5,NOW+10000) for id,r in self.claims.items()]
   self.profile['dailies']=[dict(id=id,description=id,**r) for id,r in self.claims.items() if free_rewards.CATALOGUE['challenges'].get(id,{}).get('type')==1]
 def account(self):self.reads+=1;return copy.deepcopy(self.profile)
 def rpc(self,service,method,payload=b''):
  if method=='ClaimChallenge':
   id=text(decode(payload),1);self.calls.append((method,id));self.claims[id]['claimed']=True
   if id=='DAILY_ONE' and 'DAILY_ALL' in self.claims:self.claims['DAILY_ALL']['current']=1
   self.sync();return {}
  assert (service,method)==('StoreRpc','RefreshEnergy'),(service,method)
  kind=first(decode(payload),1);quote=farming.refill_quote(self._initial,kind,NOW);assert quote is not None
  self.calls.append((method,kind,quote['price']))
  if self.failure:raise self.failure
  self.profile['currencies'][0]['quantity']-=quote['price']+int(self.wrong_debit)
  next(e for e in self.profile['energy'] if e['type']==kind)['current']+=120
  if not self.stale_count:self.counts[kind]=quote['purchases']+1
  self.expiry=NOW+3600;self.sync()
  if self.after:self.after(self)
  return {}

class EnergyQuotaTests(unittest.TestCase):
 def quota(self,s,budget=750,conquest_budget=None,**settings):
  with refills.policy(dict(autoEnergyRefills=True,**settings)):return preflight.energy_quota(s,s.account(),budget,conquest_budget=conquest_budget)
 def test_all_four_types_buy_three_at_native_prices_for750_even_above_capacity(self):
  s=NativeSession();profile,result=self.quota(s)
  self.assertIsNone(result['error']);self.assertEqual((result['refills'],result['crystalsSpent']),(12,750));self.assertEqual(s.reads,13)
  self.assertEqual([r[1] for r in s.calls],[1]*3+[3]*3+[6]*3+[5]*3)
  self.assertEqual([r[2] for r in s.calls],[50]*9+[100]*3);self.assertTrue(all(e['current']==860 for e in profile['energy']))
  self.assertTrue(all(s.counts[k]==3 for k in (1,3,6,5)))
 def test_each_confirmed_purchase_emits_one_native_refill_success_with_actual_items(self):
  s=NativeSession(kinds=(1,))
  with patch.object(preflight,'emit') as log:_,result=self.quota(s)
  successes=[call for call in log.call_args_list if len(call.args)>1 and call.args[1]=='success']
  self.assertEqual(len(successes),3);self.assertEqual(result['refills'],3)
  for call in successes:
   self.assertIn('refill verified',call.args[0]);self.assertEqual([r['quantity'] for r in call.args[2]],[120,50]);self.assertEqual(call.args[3],'Resources')
 def test_daily_limit_uses_server_count_across_runs_and_higher_price_settings(self):
  s=NativeSession(counts={1:2,3:3,6:3,5:3});_,result=self.quota(s,energyRefillMax=200,cantinaRefillMax=200)
  self.assertEqual(s.calls,[('RefreshEnergy',1,50)]);self.assertEqual(result['crystalsSpent'],50)
  _,again=self.quota(s,energyRefillMax=200,cantinaRefillMax=200);self.assertEqual(again['refills'],0);self.assertEqual(len(s.calls),1)
 def test_expired_server_window_allows_fresh_count_not_local_policy_restart(self):
  s=NativeSession(kinds=(1,),counts={1:3});s.expiry=NOW-1;s.sync();_,result=self.quota(s)
  self.assertEqual(result['refills'],3);self.assertEqual(result['crystalsSpent'],150)
 def test_total_budget_is_not_per_refill_ceiling_and_each_account_is_independent(self):
  a=NativeSession();b=NativeSession(code='999888777')
  for s in (a,b):
   _,result=self.quota(s,100);self.assertEqual((result['refills'],result['crystalsSpent']),(2,100));self.assertEqual(s.counts[1],2)
  self.assertEqual(a.profile['currencies'][0]['quantity'],900);self.assertEqual(b.profile['currencies'][0]['quantity'],900)
 def test_wallet_exhaustion_and_disabled_refills_have_explicit_zero_purchase_results(self):
  s=NativeSession(wallet=49);_,result=self.quota(s);self.assertEqual(s.calls,[]);self.assertTrue(any('balance is 49' in r.get('reason','') for r in result['results']))
  with refills.policy(dict(autoEnergyRefills=False)):_,disabled=preflight.energy_quota(s,s.profile,750)
  self.assertEqual(s.calls,[]);self.assertIn('disabled',disabled['results'][0]['reason'])
 def test_legacy_no_policy_does_not_silently_enable_new_upfront_spending(self):
  s=NativeSession();_,result=preflight.energy_quota(s,s.profile,750);self.assertEqual(s.calls,[]);self.assertIn('no refill policy',result['results'][0]['reason'])
 def test_locked_fleet_mod_cantina_and_missing_energy_types_are_not_invented(self):
  s=NativeSession(level=7);_,result=self.quota(s)
  self.assertEqual([r[1] for r in s.calls],[1]*3);self.assertEqual(result['crystalsSpent'],150)
  s=NativeSession(kinds=(1,));_,result=self.quota(s);self.assertEqual(result['refills'],3);self.assertTrue(any('not present' in r.get('reason','') for r in result['results']))
 def test_conquest_needs_held_matching_active_native_event_without_lookup(self):
  import conquest
  s=NativeSession(kinds=(7,));_,missing=self.quota(s);self.assertEqual(s.calls,[]);self.assertTrue(any('Conquest entry' in r.get('reason','') for r in missing['results']))
  s._initial[71]=[field(6,'event-fixture')+field(7,8)+field(8,'definition-fixture')]
  s._initial[6]=[field(1,'event-fixture')+field(10,field(2,NOW-60)+field(3,NOW+3600))]
  with patch.dict(conquest.DATA['definitions'],{'definition-fixture':{'difficulties':{'8':{}}}}):_,result=self.quota(s)
  self.assertEqual(result['refills'],3);self.assertEqual(result['crystalsSpent'],150);self.assertTrue(all(c[0]=='RefreshEnergy' for c in s.calls))
 def test_zero_or_partial_conquest_share_bounds_preflight_purchases(self):
  import conquest
  for cap,count in ((0,0),(49,0),(50,1),(100,2)):
   s=NativeSession(kinds=(7,));s._initial[71]=[field(6,'event-fixture')+field(7,8)+field(8,'definition-fixture')];s._initial[6]=[field(1,'event-fixture')+field(10,field(2,NOW-60)+field(3,NOW+3600))]
   with self.subTest(cap=cap),patch.dict(conquest.DATA['definitions'],{'definition-fixture':{'difficulties':{'8':{}}}}):_,result=self.quota(s,750,conquest_budget=cap)
   self.assertEqual(len(s.calls),count);self.assertEqual(result['conquestCrystalsSpent'],count*50)
 def test_malformed_and_duplicate_caps_never_purchase(self):
  for caps in ([field(1,farming.REFILL_CAPS[1])+field(3,'bad')],[field(1,farming.REFILL_CAPS[1])]*2):
   s=NativeSession(kinds=(1,));s._initial[33]=caps;_,result=self.quota(s);self.assertEqual(s.calls,[]);self.assertIsNone(result['error'])
 def test_unknown_transport_is_not_replayed_in_another_preflight(self):
  s=NativeSession();s.failure=URLError(TimeoutError('private endpoint'))
  _,result=self.quota(s);s.failure=None;_,again=self.quota(s)
  self.assertEqual(len(s.calls),1);self.assertTrue(result['error']);self.assertEqual(again['error'],result['error']);self.assertNotIn('private',result['error']);self.assertEqual(result['results'][0]['transportKind'],'timeout')
 def test_cancellation_after_sending_keeps_the_unknown_guard(self):
  import job_control
  s=NativeSession();token=job_control.begin()
  def stop(*args):s.calls.append(('cancelled-send',));job_control.cancel(token['id']);job_control.checkpoint()
  with job_control.scope(token),patch.object(s,'rpc',side_effect=stop):
   with self.assertRaises(job_control.JobCancelled):self.quota(s)
  _,result=self.quota(s);self.assertTrue(result['error']);self.assertEqual(len(s.calls),1)
 def test_confirmed_native_session_rejection_stops_and_definite_unavailable_can_skip(self):
  s=NativeSession();s.failure=RpcError(4);_,result=self.quota(s)
  self.assertEqual(len(s.calls),1);self.assertIn('session',result['error']);self.assertEqual(result['results'][0]['responseCode'],4)
  s=NativeSession(kinds=(1,));s.failure=RpcError(9);_,result=self.quota(s);self.assertEqual(len(s.calls),1);self.assertIsNone(result['error']);self.assertEqual(result['results'][0]['status'],'blocked')
 def test_debit_mismatch_or_stale_server_count_stops_without_more_buys(self):
  for mode in ('wrong_debit','stale_count'):
   s=NativeSession();setattr(s,mode,True);_,result=self.quota(s);self.assertEqual(len(s.calls),1);self.assertTrue(result['error']);self.assertIn('did not match',result['error'])
   self.quota(s);self.assertEqual(len(s.calls),1)
 def test_foreign_account_confirmation_is_not_used_or_followed_by_more_buys(self):
  s=NativeSession()
  def foreign(source):source.profile['allyCode']='999888777';source.sync()
  s.after=foreign;profile,result=self.quota(s)
  self.assertEqual(profile['allyCode'],'111222333');self.assertTrue(result['error']);self.assertEqual(len(s.calls),1)
 def test_missing_native_identity_skips_without_manufacturing_a_snapshot(self):
  s=NativeSession();s._initial.pop(1);_,result=self.quota(s);self.assertEqual(s.calls,[]);self.assertIn('identity',result['results'][0]['reason'])

class DailyClaimTests(unittest.TestCase):
 def setUp(self):
  # Exercise the real claim/receipt verifier, while preventing fixture claims
  # from entering the user's durable history in a separate test process.
  import quest_history
  self.history=patch.object(quest_history,'record_claims',return_value=0);self.history.start();self.addCleanup(self.history.stop)
 def test_daily_challenge_view_excludes_optional_quest_tiers_without_mutating_source(self):
  s=NativeSession();s.claims={'DAILY_ONE':dict(current=0,target=3,claimed=False),'QUEST_READY':dict(current=1,target=2,claimed=False)}
  observed=[]
  def challenges(view):observed.extend(text(decode(raw),1) for raw in view._initial[21]);return view.account(),[]
  with patch.dict(free_rewards.CATALOGUE['challenges'],{'DAILY_ONE':{'type':1},'QUEST_READY':{'type':6}}),patch.object(activities,'run_challenge_dailies',side_effect=challenges):
   s.sync();preflight.challenge_dailies(s,s.profile)
  self.assertEqual(observed,['DAILY_ONE']);self.assertEqual(len(s._initial[21]),2);self.assertEqual(s.calls,[])
 def test_daily_challenge_session_rejection_cannot_trigger_alternate_event_attempts(self):
  s=NativeSession();view=preflight._DailyChallengeSession(s,preflight.identity(s,s.profile))
  with patch.object(s,'rpc',side_effect=RpcError(4)) as rpc:
   with self.assertRaises(RuntimeError) as caught:view.rpc('BattleRpc','GetEvents')
  self.assertNotIsInstance(caught.exception,RpcError);self.assertEqual(caught.exception.code,4);self.assertIn('session needs attention',str(caught.exception));rpc.assert_called_once()
 def test_daily_only_native_claim_path_preserves_unrelated_ready_quest_and_source_snapshot(self):
  s=NativeSession();s.claims={'DAILY_ONE':dict(current=1,target=1,claimed=False),'DAILY_ALL':dict(current=0,target=1,claimed=False),'QUEST_READY':dict(current=1,target=1,claimed=False)}
  metadata={'DAILY_ONE':{'type':1},'DAILY_ALL':{'type':1},'QUEST_READY':{'type':6}}
  with patch.dict(free_rewards.CATALOGUE['challenges'],metadata):
   s.sync();profile,result=preflight.claim_dailies(s,s.profile)
  self.assertIsNone(result['error'],result);self.assertEqual(result['claimed'],2);self.assertEqual(s.calls,[('ClaimChallenge','DAILY_ONE'),('ClaimChallenge','DAILY_ALL')]);self.assertFalse(s.claims['QUEST_READY']['claimed']);self.assertEqual(len(s._initial[21]),3)
  self.assertTrue(all(d['claimed'] for d in profile['dailies']));self.assertEqual(len([r for r in result['results'] if r['status']=='claimed']),2)
 def test_no_ready_daily_does_not_invoke_broader_free_claims_or_an_account_read(self):
  s=NativeSession()
  with patch.object(free_rewards,'claim_all_free') as claims:_,result=preflight.claim_dailies(s,s.profile)
  claims.assert_not_called();self.assertEqual((s.reads,s.calls),(0,[]));self.assertEqual(result['claimed'],0)
 def test_count_complete_but_native_claim_disabled_reports_the_actual_gate(self):
  s=NativeSession();s.claims={'DAILY_ONE':dict(current=1,target=1,claimed=False)}
  with patch.dict(free_rewards.CATALOGUE['challenges'],{'DAILY_ONE':{'type':1,'claimDisabled':True}}):
   s.sync();_,result=preflight.claim_dailies(s,s.profile)
  self.assertIsNone(result['error']);self.assertEqual(s.calls,[]);self.assertEqual(result['results'][0]['reason'],'Reward claim disabled by the game');self.assertEqual(result['dailyRemaining'],1)
 def test_view_rejects_non_daily_rpc_even_if_a_planner_regresses(self):
  s=NativeSession();view=preflight._DailyClaimSession(s,preflight.identity(s,s.profile))
  with self.assertRaises(ValueError):view.rpc('SagaRpc','ClaimQuestsAndHeadlines',field(1,'not-daily'))
  self.assertEqual(s.calls,[])
 def test_unknown_daily_claim_uses_existing_failure_verification_and_never_replays(self):
  s=NativeSession();s.claims={'DAILY_ONE':dict(current=1,target=1,claimed=False)}
  def unknown(*args):s.calls.append(('unknown-claim',));raise URLError(TimeoutError())
  with patch.dict(free_rewards.CATALOGUE['challenges'],{'DAILY_ONE':{'type':1}}),patch.object(s,'rpc',side_effect=unknown):
   s.sync();_,result=preflight.claim_dailies(s,s.profile);_,again=preflight.claim_dailies(s,s.profile)
  self.assertTrue(result['error']);self.assertTrue(again['error']);self.assertEqual(len(s.calls),1);self.assertFalse(s.claims['DAILY_ONE']['claimed'])

class SmartOrderTests(unittest.TestCase):
 def patches(self,stack,s,order):
  value=lambda label:(lambda *a,**k:(order.append(label) or (s.account(),dict(results=[]))))
  for name in ('run_resource_dailies','run_challenge_dailies','run_arena_daily','run_coliseum_daily','run_galactic_war_daily'):
   stack.enter_context(patch.object(activities,name,side_effect=lambda *a,_label=name,**k:(order.append(_label) or (s.account(),[]))))
  for module,name,label in ((preflight,'claim_dailies','daily-claims'),(smart.modmanage,'run','manage-mods'),(free_rewards,'claim_all_free','free'),(smart.questcombat,'run','quest-combat'),(questcomplete,'run','quests'),(smart.campaigns,'priority_run','campaigns')):stack.enter_context(patch.object(module,name,side_effect=value(label)))
  stack.enter_context(patch.object(galactic_war_unlock,'availability',return_value={'state':'available'}));stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]));stack.enter_context(patch.object(smart.challenge_quests,'targets',return_value=[]));stack.enter_context(patch.object(smart.arena,'quest_run_needed',return_value=False));stack.enter_context(patch.object(smart.questdonations,'plans',return_value=[]))
 def test_energy_first_then_all_selected_dailies_and_claims_before_other_work(self):
  s=NativeSession();order=[];original=s.rpc
  def rpc(*args):order.append('energy');return original(*args)
  with ExitStack() as stack:
   self.patches(stack,s,order);stack.enter_context(patch.object(s,'rpc',side_effect=rpc))
   _,result=smart.run(s,dict(steps=['free','dailies','quests','manageMods','campaigns'],autoEnergyRefills=True,crystalLimit=750,autoResources=False,autoUpgrades=False,autoFarming=False,prioritizeQuests=True),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(result['crystalsSpent'],750);self.assertEqual(order[:12],['energy']*12)
  end=order.index('daily-claims');self.assertEqual(order[12:end],['run_resource_dailies','run_challenge_dailies','run_arena_daily','run_coliseum_daily','run_galactic_war_daily']);self.assertTrue(all(order.index(x)>end for x in ('manage-mods','free','campaigns','quests','quest-combat')))
  self.assertEqual(order.count('run_resource_dailies'),1);self.assertEqual(order.count('run_challenge_dailies'),1);self.assertEqual(smart.ORDER_VERSION,1)
 def test_explicitly_disabled_dailies_are_not_run_while_configured_quota_still_is_first(self):
  s=NativeSession(kinds=(1,));order=[]
  with ExitStack() as stack:
   self.patches(stack,s,order)
   _,result=smart.run(s,dict(steps=['free'],autoEnergyRefills=True,crystalLimit=150,autoResources=False),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['crystalsSpent'],150);self.assertEqual(order,['free']);self.assertEqual(len(s.calls),3)
 def test_unconfirmed_quota_prevents_all_later_selected_actions_and_live_boundary(self):
  import live_controls
  s=NativeSession();s.failure=URLError(TimeoutError());order=[]
  with ExitStack() as stack:
   self.patches(stack,s,order);boundary=stack.enter_context(patch.object(live_controls,'boundary',side_effect=AssertionError('Must not process queued actions before quota')))
   _,result=smart.run(s,dict(steps=['dailies','free','quests','manageMods'],autoEnergyRefills=True,crystalLimit=750,autoResources=False),lambda _:None)
  self.assertTrue(result['error']);self.assertEqual(order,[]);boundary.assert_not_called();self.assertEqual(len(s.calls),1)
 def test_known_unavailable_daily_reports_reason_and_other_work_continues(self):
  s=NativeSession();order=[]
  with ExitStack() as stack:
   self.patches(stack,s,order);stack.enter_context(patch.object(activities,'run_resource_dailies',side_effect=lambda *a:(order.append('blocked-daily') or (s.account(),[dict(activity='Energy daily',status='blocked',reason='No SIM tickets remain')]))))
   _,result=smart.run(s,dict(steps=['dailies','free'],autoEnergyRefills=False,crystalLimit=0,autoResources=False),lambda _:None)
  self.assertIsNone(result['error']);self.assertLess(order.index('blocked-daily'),order.index('free'));self.assertEqual(result['details']['Daily resource objectives']['results'][0]['reason'],'No SIM tickets remain')
 def test_manual_refills_defer_until_quota_and_are_excluded_from_automatic_budget(self):
  import live_controls
  s=NativeSession(kinds=(1,));order=[];manual={'done':False};allowances=[]
  def boundary(session,profile):
   self.assertEqual(len(s.calls),3)
   if not manual['done']:
    s.profile['currencies'][0]['quantity']-=50;s._manual_crystals_spent=50;s.sync();manual['done']=True
   return s.account()
  def quests(session,payload,*args):allowances.append(payload['crystalLimit']);return s.account(),dict(results=[])
  with ExitStack() as stack:
   self.patches(stack,s,order);stack.enter_context(patch.object(live_controls,'boundary',side_effect=boundary));stack.enter_context(patch.object(questcomplete,'run',side_effect=quests))
   _,result=smart.run(s,dict(steps=['quests'],autoEnergyRefills=True,crystalLimit=300,autoResources=False,autoUpgrades=False,autoFarming=False,prioritizeQuests=True),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['crystalsSpent'],150);self.assertEqual(allowances,[150]);self.assertEqual(s.profile['currencies'][0]['quantity'],800)
 def test_late_claim_only_rechecks_changed_confirmed_daily_state_not_all_battles(self):
  for changed in (False,True):
   s=NativeSession();s.profile['dailies']=[dict(id='daily',current=0,target=1,claimed=False)];order=[]
   def quests(*args):
    if changed:s.profile['dailies'][0]['current']=1
    return s.account(),dict(results=[])
   with self.subTest(changed=changed),ExitStack() as stack:
    self.patches(stack,s,order);stack.enter_context(patch.object(questcomplete,'run',side_effect=quests))
    _,result=smart.run(s,dict(steps=['dailies','quests'],autoEnergyRefills=False,autoResources=False,autoUpgrades=False,autoFarming=False,prioritizeQuests=True),lambda _:None)
   self.assertIsNone(result['error']);self.assertEqual(order.count('daily-claims'),2 if changed else 1);self.assertEqual(order.count('run_resource_dailies'),1);self.assertEqual(order.count('run_challenge_dailies'),1)
 def test_conquest_share_is_shared_by_preflight_and_later_conquest_work(self):
  import conquest
  for share,refills in ((0,0),(50,3)):
   s=NativeSession(kinds=(7,));s._initial[71]=[field(6,'event-fixture')+field(7,8)+field(8,'definition-fixture')];s._initial[6]=[field(1,'event-fixture')+field(10,field(2,NOW-60)+field(3,NOW+3600))]
   with self.subTest(share=share),patch.dict(conquest.DATA['definitions'],{'definition-fixture':{'difficulties':{'8':{}}}}),patch.object(conquest,'smart_availability',return_value=dict(available=True)),patch.object(conquest,'execute',return_value=(s.profile,dict(results=[]))) as execute:
    _,result=smart.run(s,dict(steps=['conquest'],autoEnergyRefills=True,crystalLimit=300,conquestShare=share,autoResources=False),lambda _:None)
   self.assertIsNone(result['error']);self.assertEqual(len(s.calls),refills);self.assertEqual(result['crystalsSpent'],refills*50);self.assertEqual(execute.call_args.args[1]['crystalLimit'],0)

if __name__=='__main__':unittest.main()
