"""Offline native-shaped snapshots: bounded ready claims and Arena read reuse.

The fake server saves claims separately from Session._initial. Only account()
publishes those flags, so receipts/vanishing ready rows cannot prove a claim.
"""
import sys,unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,field,first,text,RpcError
from rewards import RewardTotals
import arena,conquest,guild

EVENT='CONQUEST_TEST:instance'
ROOT='CONQUEST:CONQUEST_TEST:I_DIFF'


def receipt(amount=7):
 return {1:[field(1,field(1,field(1,1)+field(2,amount)))]}


class ClaimSession:
 def __init__(self,kind,count,*,milestones=(),failure_at=None,failure=None,
              missing_at=None,no_save=(),duplicate=False,unlocks=None):
  self.kind=kind;self.count=count;self.milestones=milestones
  self.failure_at=failure_at;self.failure=failure or RpcError(9)
  self.missing_at=missing_at;self.no_save=set(no_save);self.duplicate=duplicate
  self.unlocks=unlocks or {};self.claimed=set();self.ranks=set();self.calls=[]
  self.account_calls=0;self.log=[];self.after_snapshot=None;self.read_failure=False
  self.score=count;self.profile=dict(serverTime=1700000000,roster=[])
  self._initial=self.snapshot()

 def snapshot(self):
  if self.kind=='conquest':
   c=field(6,EVENT)+field(7,8)+field(8,'CONQUEST_TEST')
   c+=b''.join(field(18,rank) for rank in sorted(self.ranks))
   rows=[]
   for index in range(self.count):
    ready=set(self.unlocks.get(index,())).issubset(self.claimed)
    rows.append(field(1,'feat-'+str(index))+field(2,int(ready))+field(3,1)
                +field(4,int(index in self.claimed))+field(6,EVENT)+field(7,ROOT))
   return {71:[c],21:rows+rows if self.duplicate else rows}
  tiers=b''.join(field(2,field(1,n)+field(3,b'reward')) for n in range(1,self.count+1))
  raid=(field(1,'raid')+field(11,'instance')+field(23,field(1,'self')+field(2,self.score))
        +field(31,tiers)+b''.join(field(30,n+1) for n in sorted(self.claimed)))
  return {1:[b'self'],40:[field(1,field(1,'guild'))+field(4,raid)*(2 if self.duplicate else 1)]}

 def account(self):
  self.account_calls+=1;self.log.append(('account',len(self.calls)))
  if self.calls and self.read_failure:raise OSError('Snapshot response lost')
  value=self.snapshot()
  self._initial=self.after_snapshot(value) if self.calls and self.after_snapshot else value
  return self.profile

 def rpc(self,service,method,payload=b''):
  request=decode(payload)
  self.calls.append((service,method,request));self.log.append(('claim',len(self.calls)))
  if len(self.calls)==self.failure_at:raise self.failure
  if method=='ClaimChallenge':index=int(text(request,1).removeprefix('feat-'))
  else:index=first(request,2)-1
  if self.kind=='conquest' and method=='ClaimImmediateReward':self.ranks.add(first(request,2))
  elif index not in self.no_save:self.claimed.add(index)
  if len(self.calls)==self.missing_at:return None
  return receipt()


class SmartClaimReadTests(unittest.TestCase):
 def setUp(self):
  # Exact metadata shape consumed by the real native-field planners.
  definitions={f'feat-{n}':dict(nameKey=f'Feat {n}',claimType=1,
               reward=[dict(type=22,minQuantity=1,maxQuantity=1)]) for n in range(520)}
  patches=[patch.object(conquest,'emit'),patch.object(conquest,'FEATS',definitions),
   patch.object(conquest,'DATA',{'definitions':{'CONQUEST_TEST':{'difficulties':{'8':{
    'sectors':[],'rewards':[dict(rankStart=n) for n in (2,5)]}}}},'missions':{}}),
   patch('urllib.request.OpenerDirector.open',side_effect=AssertionError('Offline test attempted network'))]
  for mocked in patches:mocked.start();self.addCleanup(mocked.stop)

 def run_claims(self,session):
  if session.kind=='guild':return guild.claim_rewards(session,{},lambda _:None)[1]
  # Pin only this test's milestone catalogue; claims still use native rows.
  conquest.DATA['definitions']['CONQUEST_TEST']['difficulties']['8']['rewards']=[dict(rankStart=n) for n in session.milestones]
  results=[];totals=RewardTotals()
  _,error=conquest.claim_rewards(session,session.profile,results,totals,lambda _:None)
  return dict(results=results,error=error,**totals.snapshot())

 def test_twenty_ready_claims_share_one_verification_snapshot(self):
  for kind in ('conquest','guild'):
   with self.subTest(kind=kind):
    s=ClaimSession(kind,20);r=self.run_claims(s)
    self.assertIsNone(r['error']);self.assertEqual(len(s.calls),20)
    self.assertEqual(s.account_calls,1+(kind=='guild'))
    self.assertTrue(all(row['status']=='claimed' for row in r['results']))
    self.assertEqual(r['rewards'][0]['quantity'],140)
    self.assertEqual(r['rewardReceipts'],20)
    self.assertEqual(s.log[-1],('account',20))

 def test_forty_one_claims_require_three_bounded_verifications(self):
  for kind in ('conquest','guild'):
   with self.subTest(kind=kind):
    s=ClaimSession(kind,41);r=self.run_claims(s)
    self.assertIsNone(r['error']);self.assertEqual(len(s.calls),41)
    self.assertEqual(s.account_calls,3+(kind=='guild'))
    self.assertEqual([n for event,n in s.log if event=='account' and n],[20,40,41])
    self.assertEqual(r['rewards'][0]['quantity'],287)

 def test_duplicate_native_rows_do_not_repeat_claim_or_receipt(self):
  for kind in ('conquest','guild'):
   with self.subTest(kind=kind):
    s=ClaimSession(kind,3,duplicate=True);r=self.run_claims(s)
    self.assertIsNone(r['error']);self.assertEqual(len(s.calls),3)
    self.assertEqual(len(r['results']),3);self.assertEqual(r['rewardReceipts'],3)

 def test_new_conquest_milestones_wait_for_confirmed_feat_snapshot(self):
  s=ClaimSession('conquest',5,milestones=(2,5));r=self.run_claims(s)
  self.assertIsNone(r['error']);self.assertEqual(s.account_calls,2)
  self.assertEqual([m for _,m,_ in s.calls],['ClaimChallenge']*5+['ClaimImmediateReward']*2)
  self.assertEqual(s.log[5],('account',5))
  self.assertEqual(sum(row['bonusKeycardsGained'] for row in r['results']),5)
  self.assertEqual([row['bonusKeycardsGained'] for row in r['results']], [1]*5+[0,0])
  self.assertEqual(r['rewards'][0]['quantity'],49)

 def test_new_ready_constituent_is_replanned_after_the_batch(self):
  s=ClaimSession('conquest',3,unlocks={1:(0,),2:(1,)})
  r=self.run_claims(s)
  self.assertIsNone(r['error']);self.assertEqual(s.account_calls,3)
  self.assertEqual(s.log,[('claim',1),('account',1),('claim',2),('account',2),('claim',3),('account',3)])

 def test_guild_newly_earned_tier_waits_for_next_snapshot(self):
  s=ClaimSession('guild',3);s.score=1;s._initial=s.snapshot()
  original=s.rpc
  def claim(*args):
   result=original(*args);s.score=3;return result
  s.rpc=claim;r=self.run_claims(s)
  self.assertIsNone(r['error']);self.assertEqual(s.account_calls,3)
  self.assertEqual([n for event,n in s.log if event=='account'],[0,1,3])

 def test_one_unsaved_claim_does_not_hide_other_saved_claims(self):
  for kind in ('conquest','guild'):
   with self.subTest(kind=kind):
    s=ClaimSession(kind,4,no_save=(1,));r=self.run_claims(s)
    self.assertTrue(r['error']);self.assertEqual(len(s.calls),4)
    self.assertEqual([x['status'] for x in r['results']],['claimed','unverified','claimed','claimed'])
    self.assertEqual(s.account_calls,1+(kind=='guild'))
    if kind=='conquest':self.assertEqual(sum(x['bonusKeycardsGained'] for x in r['results']),3)

 def test_rejection_stops_unsent_claims_but_reconciles_sent_prefix(self):
  for kind in ('conquest','guild'):
   with self.subTest(kind=kind):
    s=ClaimSession(kind,5,failure_at=2);r=self.run_claims(s)
    self.assertIn('code 9',r['error']);self.assertEqual(len(s.calls),2)
    self.assertEqual([x['status'] for x in r['results']],['claimed','unverified'])
    self.assertEqual(r['rewardReceipts'],1);self.assertEqual(r['rewards'][0]['quantity'],7)
    self.assertEqual(s.log[-1],('account',2))

 def test_transport_failure_is_not_replayed_or_followed_by_more_claims(self):
  for kind in ('conquest','guild'):
   with self.subTest(kind=kind):
    s=ClaimSession(kind,5,failure_at=2,failure=OSError('Response lost'));r=self.run_claims(s)
    self.assertTrue(r['error']);self.assertEqual(len(s.calls),2)
    self.assertEqual(s.log[-1],('account',2));self.assertEqual(r['rewardReceipts'],1)

 def test_missing_response_with_saved_claim_is_not_replayed_or_double_counted(self):
  for kind in ('conquest','guild'):
   with self.subTest(kind=kind):
    s=ClaimSession(kind,5,missing_at=2);r=self.run_claims(s)
    self.assertTrue(r['error']);self.assertEqual(len(s.calls),2)
    self.assertEqual([x['status'] for x in r['results']],['claimed','claimed'])
    self.assertEqual(r['rewardReceipts'],1);self.assertEqual(r['rewards'][0]['quantity'],7)

 def test_snapshot_failure_cannot_confirm_receipt_or_replay(self):
  for kind in ('conquest','guild'):
   with self.subTest(kind=kind):
    s=ClaimSession(kind,4);s.read_failure=True;r=self.run_claims(s)
    self.assertTrue(r['error']);self.assertEqual(len(s.calls),4)
    self.assertTrue(all(x['status']=='unverified' for x in r['results']))
    self.assertEqual(r['rewardReceipts'],4)

 def test_disappeared_ready_rows_are_not_saved_claim_flags(self):
  for kind in ('conquest','guild'):
   with self.subTest(kind=kind):
    s=ClaimSession(kind,3);s.after_snapshot=lambda _:{};r=self.run_claims(s)
    self.assertTrue(r['error']);self.assertEqual(len(s.calls),3)
    self.assertTrue(all(x['status']=='unverified' for x in r['results']))

 def test_conquest_other_event_or_difficulty_cannot_confirm_old_claims(self):
  for old,new in ((field(6,EVENT),field(6,'CONQUEST_TEST:next')),(field(7,8),field(7,9))):
   with self.subTest(new=new):
    s=ClaimSession('conquest',3,milestones=(2,))
    def changed(initial):
     initial[71][0]=initial[71][0].replace(old,new);return initial
    s.after_snapshot=changed;r=self.run_claims(s)
    self.assertTrue(r['error']);self.assertEqual(len(s.calls),3)
    self.assertTrue(all(x['status']=='unverified' for x in r['results']))
    self.assertEqual(sum(x['bonusKeycardsGained'] for x in r['results']),0)

 def test_conquest_milestone_requires_its_own_saved_rank_flag(self):
  s=ClaimSession('conquest',0,milestones=(2,5));s.count=5;s.claimed=set(range(5));s._initial=s.snapshot()
  def missing_one(initial):
   initial[71][0]=initial[71][0].replace(field(18,5),b'');return initial
  s.after_snapshot=missing_one;r=self.run_claims(s)
  self.assertTrue(r['error']);self.assertEqual(len(s.calls),2)
  self.assertEqual([x['status'] for x in r['results']],['claimed','unverified'])
  self.assertEqual([x['bonusKeycardsGained'] for x in r['results']],[0,0])

 def test_raid_instance_rollover_cannot_confirm_old_claims(self):
  s=ClaimSession('guild',3)
  def changed(initial):
   initial[40][0]=initial[40][0].replace(field(11,'instance'),field(11,'next-one'));return initial
  s.after_snapshot=changed;r=self.run_claims(s)
  self.assertTrue(r['error']);self.assertTrue(all(x['status']=='unverified' for x in r['results']))
  self.assertEqual(len(s.calls),3)

 def test_existing_total_claim_safety_limits_are_preserved(self):
  for kind,limit in (('conquest',512),('guild',100)):
   with self.subTest(kind=kind):
    s=ClaimSession(kind,limit+1);r=self.run_claims(s)
    self.assertIn('safety limit',r['error']);self.assertEqual(len(s.calls),limit)
    self.assertEqual(s.account_calls,(limit+19)//20+(kind=='guild'))

 def test_no_ready_claims_do_not_add_verification_reads(self):
  for kind in ('conquest','guild'):
   with self.subTest(kind=kind):
    s=ClaimSession(kind,0);r=self.run_claims(s)
    self.assertIsNone(r['error']);self.assertEqual(s.calls,[])
    self.assertEqual(s.account_calls,int(kind=='guild'))


class ArenaSession:
 def __init__(self,squad=5,fleet=5):
  self._initial={1:[b'self']};self.remaining={1:squad,2:fleet}
  self.finished={1:0,2:0};self.calls=[];self.account_calls=0;self.teams=[]
  self.current=1;self.cooldown_at=None;self.stall_at=None;self.missing_profile_at=None
  self.no_opponent_at=None

 def account(self):
  self.account_calls+=1
  return dict(serverTime=1700000000,energy=[dict(type=kind,current=self.remaining[combat]-self.finished[combat]) for combat,kind in ((1,2),(2,4))])

 def rpc(self,service,method,payload=b''):
  request=decode(payload);self.calls.append((service,method,request))
  if method=='GetPlayerArenaProfile':
   if sum(self.finished.values())==self.missing_profile_at:return {}
   return {5:[field(1,c)+field(2,100-self.finished[c])+field(3,f'team-{c}-{self.finished[c]}') for c in (1,2)]}
  if method=='FindPlayer':
   self.current=first(request,4)
   if self.finished[self.current]+1==self.no_opponent_at:return {}
   return {1:[field(1,'opponent')]}
  if method=='BattleStart':
   if self.finished[self.current]+1==self.cooldown_at:raise RpcError(9)
   self.teams.append(text(request,4))
   return {1:[field(1,1)+field(10,1)]}
  if method=='BattleFinish':
   if self.finished[self.current]+1!=self.stall_at:self.finished[self.current]+=1
   return receipt()
  raise AssertionError((service,method))


class ArenaReadTests(unittest.TestCase):
 def setUp(self):
  mocked=patch.object(arena,'_quest_rows',return_value=[]);mocked.start();self.addCleanup(mocked.stop)
  mocked=patch('urllib.request.OpenerDirector.open',side_effect=AssertionError('Offline test attempted network'));mocked.start();self.addCleanup(mocked.stop)

 def run_arena(self,s,maximum=5):return arena.run(s,dict(maxBattles=maximum),lambda _:None)[1]

 def methods(self,s,name):return [r for _,m,r in s.calls if m==name]

 def test_five_battles_per_type_need_six_profiles_not_ten(self):
  s=ArenaSession();r=self.run_arena(s)
  self.assertIsNone(r['error']);self.assertEqual(s.finished,{1:5,2:5})
  self.assertEqual(len(self.methods(s,'GetPlayerArenaProfile')),12)
  for method in ('FindPlayer','BattleStart','BattleFinish'):self.assertEqual(len(self.methods(s,method)),10)
  self.assertEqual(s.account_calls,3)
  self.assertEqual(r['rewardReceipts'],10);self.assertEqual(r['rewards'][0]['quantity'],70)

 def test_next_attempt_uses_new_saved_team_and_rank(self):
  s=ArenaSession(squad=3,fleet=0);r=self.run_arena(s)
  self.assertIsNone(r['error'])
  self.assertEqual(s.teams,['team-1-0','team-1-1','team-1-2'])
  rows=[x for x in r['results'] if x['status']=='rank improved']
  self.assertEqual([(x['rankBefore'],x['rankAfter']) for x in rows],[(100,99),(99,98),(98,97)])
  self.assertEqual(len(self.methods(s,'GetPlayerArenaProfile')),4)
  self.assertEqual(s.account_calls,2)

 def test_cooldown_stops_next_attempt_and_keeps_end_account_read(self):
  s=ArenaSession(fleet=0);s.cooldown_at=2;r=self.run_arena(s)
  self.assertEqual(s.finished[1],1);self.assertEqual(len(self.methods(s,'BattleStart')),2)
  self.assertEqual(len(self.methods(s,'BattleFinish')),1)
  self.assertEqual(len(self.methods(s,'GetPlayerArenaProfile')),2)
  self.assertEqual(s.account_calls,2)
  self.assertTrue(any('code 9' in x.get('reason','') for x in r['results']))

 def test_unverified_post_battle_rank_stops_without_replay(self):
  s=ArenaSession(fleet=0);s.stall_at=2;r=self.run_arena(s)
  self.assertIn('could not be confirmed',r['error'])
  self.assertEqual(len(self.methods(s,'BattleStart')),2)
  self.assertEqual(len(self.methods(s,'GetPlayerArenaProfile')),3)
  self.assertEqual(s.account_calls,2)

 def test_missing_post_battle_profile_is_not_used_as_next_baseline(self):
  s=ArenaSession(fleet=0);s.missing_profile_at=1;r=self.run_arena(s)
  self.assertTrue(r['error']);self.assertEqual(len(self.methods(s,'BattleStart')),1)
  self.assertEqual(len(self.methods(s,'GetPlayerArenaProfile')),2)
  self.assertEqual(s.account_calls,2)

 def test_no_opponent_does_not_replay_last_battle_or_skip_end_snapshot(self):
  s=ArenaSession(fleet=0);s.no_opponent_at=2;r=self.run_arena(s)
  self.assertEqual(len(self.methods(s,'FindPlayer')),2)
  self.assertEqual(len(self.methods(s,'BattleStart')),1)
  self.assertEqual(len(self.methods(s,'GetPlayerArenaProfile')),2)
  self.assertEqual(s.account_calls,2)
  self.assertTrue(any(x.get('reason')=='No opponent returned' for x in r['results']))

 def test_single_battle_and_empty_stream_do_not_change_read_policy(self):
  s=ArenaSession(squad=1,fleet=0);self.run_arena(s,1)
  self.assertEqual(len(self.methods(s,'GetPlayerArenaProfile')),2)
  self.assertEqual(s.account_calls,2)
  s=ArenaSession(squad=0,fleet=0);self.run_arena(s)
  self.assertEqual(s.calls,[]);self.assertEqual(s.account_calls,1)


if __name__=='__main__':unittest.main()
