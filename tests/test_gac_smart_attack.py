"""Guarded in-memory native transport fixtures; no live sessions or vault."""
import copy,sys,unittest
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text,RpcError
from snapshot_native_fixture import NativeFixture,NOW
from test_grand_arena_quests import tournament,rows
import smart,grand_arena as ga,grand_arena_quests as quests,questcombat as qc
import account_updates,gac_quest_journal as ledger,smart_territory_updates as updates
import smart_snapshot as snapshots,smart_reset_periods,gac_auto_setup

def pack(value):return b''.join(field(k,v) for k,values in value.items() for v in values)
def current_tournament(phase=2):
 response=tournament(phase);event=decode(response[4][0]);match=decode(event[2][0]);match[6]=[NOW+1000];match[15]=[NOW-100]
 event[2]=[pack(match)];event[4]=[NOW+2000];return {4:[pack(event)]}

class GacFixture(NativeFixture):
 quest_id='shield';gac_claimed=False
 def initial(self):
  value=super().initial();value[1]=[b'other' if self.options.get('wrongAccount') and self.quest else b'me'];value[21].append(field(1,self.quest_id)+field(2,self.quest)+field(3,10)+field(4,int(self.gac_claimed)));value[56]=current_tournament()[4]
  if self.quest_id!='shield':value[21].extend(field(1,'Achievement_TacticalGenius_'+str(i))+field(2,1)+field(3,1)+field(4,1) for i in range(1,10))
  if self.options.get('wrongRound') and self.quest:
   event=decode(value[56][0]);match=decode(event[2][0]);match[8]=[8];event[2]=[pack(match)];event[3]=[8];value[56]=[pack(event)]
  return value
 def rpc(self,service,method,payload=b''):
  if method=='ClaimChallenge' and self.quest_id!='shield':
   self.calls.append(method);self._last_rpc_updates=[];self.gac_claimed=True;self.wallet+=1
   if self.options.get('emptyClaim'):return {1:[field(1,b'')]}
   return {1:[field(1,field(1,field(1,2)+field(2,1)))]}
  if method not in ('GetTerritoryMapStatuses','BattleStart','BattleFinish'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  match=decode(current_tournament()[4][0])[2][0]
  if method=='GetTerritoryMapStatuses':return current_tournament()
  if method=='BattleStart':
   if self.options.get('reject'):raise RpcError(9)
   self.start=decode(payload)
   return {1:[field(1,123)+field(10,1)+field(4,field(1,field(1,field(1,'enemy-unit')+field(2,'VADER:SEVEN_STAR')))+field(3,'1'))],7:[match]}
  if not self.options.get('noProgress'):self.quest+=1
  return {22:[match],23:[b'event']}

class SmartAttackTests(unittest.TestCase):
 def run_case(self,**options):
  session=GacFixture();session.options.update(options);journal=ledger.Journal()
  if options.get('realQuest'):session.quest_id='Achievement_TacticalGenius_10';session.quest=9
  def conditions(initial,profile):
   value=rows({'shield':session.quest})
   for row in value:
    if row['id']=='shield':row['id']=session.quest_id
   return value
  with ExitStack() as stack:
   for name in ('publish','publish_projection'):stack.enter_context(patch.object(account_updates,name))
   stack.enter_context(patch.object(account_updates,'operation_scope',return_value='gac-smart-fixture'))
   stack.enter_context(patch.object(ledger,'for_session',return_value=journal))
   stack.enter_context(patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3',zones={'home':0})}}))
   stack.enter_context(patch.object(qc,'conditions',side_effect=conditions))
   if options.get('defenseMismatch'):stack.enter_context(patch.object(gac_auto_setup,'reconcile_smart_saves',return_value=False))
   if options.get('knownReset'):
    original_observe=snapshots.LocalSnapshot.observe
    def observe(local,profile):
     result=original_observe(local,profile)
     if local.stats['remoteSnapshots']>=2:local.daily_reset_reached=True
     return result
    stack.enter_context(patch.object(snapshots.LocalSnapshot,'observe',observe))
   if options.get('resetRace'):
    original_check=snapshots.LocalSnapshot.check_daily_boundary
    def check(local):
     if local.stats['remoteSnapshots']>=2:
      local.fixture_final_checks=getattr(local,'fixture_final_checks',0)+1
      if local.fixture_final_checks>=2:raise smart_reset_periods.DailyResetReached('offline final-dispatch boundary')
     return original_check(local)
    stack.enter_context(patch.object(snapshots.LocalSnapshot,'check_daily_boundary',check))
   profile,result=smart.run(session,dict(steps=['gac'],autoResources=False,autoUpgrades=False,crystalLimit=0),lambda _:None)
   if options.get('realQuest') and not result.get('error'):session.account(compact=True)
  return session,result,journal
 def test_smart_gac_enters_bounded_locked_quest_and_verifies_on_second_snapshot(self):
  session,result,journal=self.run_case()
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(result['snapshotStats']['fallbacks'],0);self.assertEqual(session.calls.count('BattleStart'),1);self.assertEqual(session.calls.count('BattleFinish'),1)
  self.assertEqual(first(decode(first(session.start,4)),4),55)
  detail=result['details']['Grand Arena setup and attack quests'];self.assertEqual(detail['battleLimit'],1)
  shield=next(r for r in detail['results'] if r.get('questId')=='shield')
  self.assertEqual(shield['status'],'progress verified');self.assertEqual(shield['savedAfter']['current'],1);self.assertFalse(shield['pendingFinalSnapshot'])
  self.assertEqual(next(iter(journal.memory.values()))['attempts'][0]['state'],'verified')
 def test_rejection_does_not_finish_or_bypass_two_snapshot_limit(self):
  session,result,journal=self.run_case(reject=True)
  self.assertEqual(session.calls.count('GetInitialData'),2);self.assertEqual(session.calls.count('BattleStart'),1);self.assertNotIn('BattleFinish',session.calls)
  self.assertFalse(any(r.get('status')=='progress verified' for r in result['details']['Grand Arena setup and attack quests']['results']))
 def test_feature_locked_smart_does_not_read_map_or_start_battle(self):
  session=GacFixture();session.level=44
  with patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='gac-low-level'):
   _,result=smart.run(session,dict(steps=['gac'],autoResources=False,autoUpgrades=False,crystalLimit=0),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(session.calls,['GetInitialData','GetInitialData'])
 def test_no_counter_gain_is_not_completion_even_with_native_finish_match(self):
  session,result,journal=self.run_case(noProgress=True)
  shield=next(r for r in result['details']['Grand Arena setup and attack quests']['results'] if r.get('questId')=='shield')
  self.assertEqual(shield['status'],'no quest progress');self.assertEqual(shield['savedAfter']['current'],0)
  self.assertEqual(next(iter(journal.memory.values()))['attempts'][0]['state'],'no-progress')
 def test_no_push_nine_to_ten_is_claimed_from_final_read_and_grant_without_third_snapshot(self):
  session,result,journal=self.run_case(realQuest=True)
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(session.calls.count('ClaimChallenge'),1);self.assertTrue(session.gac_claimed)
  self.assertEqual(result['grandArenaRewardPickup']['claimed'],1)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)
 def test_final_wrong_player_or_round_does_not_clear_durable_uncertainty(self):
  for option in ('wrongAccount','wrongRound'):
   session,result,journal=self.run_case(**{option:True})
   self.assertIn('identity changed',result['error'])
   self.assertEqual(next(iter(journal.memory.values()))['attempts'][0]['state'],'finished')
   self.assertFalse(any(r.get('status')=='progress verified' for r in result['details']['Grand Arena setup and attack quests']['results']))
 def test_empty_reward_receipt_never_becomes_confirmed_pickup_or_retry(self):
  session,result,journal=self.run_case(realQuest=True,emptyClaim=True)
  self.assertTrue(result['error']);self.assertEqual(result['grandArenaRewardPickup']['claimed'],0)
  self.assertEqual(session.calls.count('ClaimChallenge'),1);self.assertEqual(session.calls.count('GetInitialData'),2)
 def test_failed_defense_reconciliation_blocks_post_final_reward_mutation(self):
  session,result,journal=self.run_case(realQuest=True,defenseMismatch=True)
  self.assertIn('defense did not match',result['error']);self.assertNotIn('ClaimChallenge',session.calls)
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(next(iter(journal.memory.values()))['attempts'][0]['state'],'finished')
 def test_known_reset_and_dispatch_boundary_race_defer_claim_with_controlled_two_read_finish(self):
  for option in ('knownReset','resetRace'):
   session,result,journal=self.run_case(realQuest=True,**{option:True})
   self.assertIsNone(result['error'],result);self.assertNotIn('ClaimChallenge',session.calls)
   self.assertEqual(session.calls.count('GetInitialData'),2)
   self.assertEqual(result['grandArenaRewardPickup']['results'][0]['status'],'deferred')
   self.assertTrue(result['dailyReset']['reachedDuringRun'])
 def test_match_projection_rejects_other_account_event_match_and_participants(self):
  initial={56:current_tournament()[4]};raw=decode(initial[56][0])[2][0]
  updates.tournament_battle(copy.deepcopy(initial),raw,event_id='event',match_id=7)
  for event_id,match_id in (('other',7),('event',8)):
   with self.assertRaises(ValueError):updates.tournament_battle(copy.deepcopy(initial),raw,event_id=event_id,match_id=match_id)
  match=decode(raw);match[2]=[field(1,'other-account')]
  with self.assertRaises(ValueError):updates.tournament_battle(copy.deepcopy(initial),pack(match),event_id='event',match_id=7)

class ScopedClaimTests(unittest.TestCase):
 def test_only_selected_ready_quest_key_is_claimed(self):
  import free_rewards
  class Session:
   _initial={};claimed=False;calls=[]
   def account(self):return dict(serverTime=1000,roster=[])
   def rpc(self,service,method,payload):self.calls.append(text(decode(payload),1));self.claimed=True;return {1:[field(1,b'')]}
  session=Session();session.calls=[]
  def action(key):return dict(key='objective:'+key,category='Completed objectives',title=key,service='ChallengeRpc',method='ClaimChallenge',payload=field(1,key))
  def plan(initial,now):return [action('unrelated')]+([] if session.claimed else [action('wanted')])
  with patch.object(free_rewards,'plan',side_effect=plan):
   _,result=free_rewards.claim_all_free(session,enrich_result=False,keys={'objective:wanted'})
  self.assertEqual(session.calls,['wanted']);self.assertEqual(result['claimed'],1)

if __name__=='__main__':unittest.main()
