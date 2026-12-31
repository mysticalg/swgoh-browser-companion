"""Independent native-shaped server fixtures, never real game accounts.

These check admission, transport and saved XP/debits. They do not establish
authentic turn simulation; the campaign runner uses client-reported outcomes.
"""
import copy,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import campaigns,protocol,smart_snapshot,account_updates
from protocol import field,decode,first,account_snapshot

NOW=1797200000
KEY='C01L:M01:N01:4:Mi01'
IDENTIFIER=field(1,'C01L')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi01')
UNIT=field(1,'owned-anakin')+field(2,'ANAKINKNIGHT:ONE_STAR')+field(8,1)+field(9,2)+field(19,1)


class NativeReplayFixture(protocol.Session):
 def __init__(self,*,energy=100,tickets=0,advance=True,bonus=0):
  self.server_time=NOW;self.level=3;self.xp=65;self.stored=energy;self.tickets=tickets;self.crystals=75
  self.advance=advance;self.bonus=bonus;self.calls=[];self.ally=111222333;self.wins=1;self.options={};self.reads=0
 def player(self):
  energy=field(1,1)+field(2,NOW+max(0,100-self.stored)*360)+field(3,100)+field(4,360)+field(6,max(0,self.stored-100))
  return field(19,self.ally)+field(1,1)+field(3,self.level)+field(2,self.xp)+field(7,'Fixture')+field(4,energy)
 def initial(self):
  return {1:[b'starter-fixture'],2:[self.player()],5:[field(1,UNIT)+field(9,field(1,2)+field(2,self.crystals))+field(9,field(1,15)+field(2,self.tickets))],62:[field(1,IDENTIFIER)+field(2,7)+field(5,self.wins)]}
 def enrich_profile(self,profile):return profile
 def rpc(self,service,method,payload=b''):
  self.calls.append(method);self._last_rpc_updates=[]
  if method=='GetInitialData':
   self.reads+=1
   if self.options.get('snapshotFailure') and 'BattleFinish' in self.calls:raise TimeoutError('fixture checkpoint lost')
   return copy.deepcopy(self.initial())
  if method=='RedeemGrindTicketsMulti' and self.options.get('allowSim'):
   entry=decode(first(decode(payload),1,b''));count=first(entry,2)
   if count>self.tickets:raise AssertionError('SIM request exceeded owned tickets')
   self.tickets-=count;self.stored-=6*count;self.xp+=6*count
   self.level=6 if self.xp>=160 else 5 if self.xp>=115 else 4 if self.xp>=75 else 3
   delta=field(2,field(1,field(1,15)+field(2,count)))
   return {2:[delta],3:[self.player()]}
  if method=='BattleStart':
   request=decode(payload)
   if first(request,1)!=IDENTIFIER or first(request,7)!=1:raise AssertionError('Only the owned cleared ordinary mission is admitted')
   if self.options.get('entryCode') is not None:raise protocol.RpcError(self.options['entryCode'])
   self.stored-=6
   if self.options.get('entryFailure'):raise TimeoutError('fixture entry reply lost')
   return {1:[field(1,123)+field(10,1)],5:[self.player()]}
  if method=='BattleFinish':
   if self.options.get('finishFailure'):raise TimeoutError('fixture finish reply lost')
   before=self.level
   if self.advance:self.xp+=6
   self.level=6 if self.xp>=160 else 5 if self.xp>=115 else 4 if self.xp>=75 else 3
   gain=self.bonus if self.level>before else 0
   self.stored+=gain+self.options.get('unreceiptedEnergy',0)
   self.crystals-=self.options.get('crystalDebit',0)
   if self.options.get('wrongAccount'):self.ally=999888777
   self.wins+=1
   delta=field(1,field(15,field(1,1)+field(2,gain))) if gain else field(1,b'')
   return {1:[delta],4:[self.player()]}
  raise AssertionError('No SIM, refill or other mutation is permitted: '+method)


class StarterReplayTests(unittest.TestCase):
 def setUp(self):
  for context in (patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='starter-fixture')):
   context.start();self.addCleanup(context.stop)
 def run_replay(self,session,maximum=2):
  return campaigns.run(session,dict(replayForXp=True,maxBattles=maximum,crystalLimit=0),lambda _:None)
 def test_two_owned_energy_battles_verify_xp_then_stop_at_the_next_level(self):
  session=NativeReplayFixture();profile,result=self.run_replay(session)
  self.assertIsNone(result['error'],result);self.assertEqual((profile['level'],profile['xp']),(4,77))
  self.assertEqual(session.calls.count('BattleStart'),2);self.assertEqual(session.stored,88)
  self.assertEqual((result['sims'],result['battlesStarted'],result['crystalsSpent']),(0,2,0))
  self.assertEqual((result['level'],result['xp']),(4,77));self.assertEqual(result['verificationRefreshes'],2)
  self.assertTrue(all(r.get('confirmation')=='fresh saved account state' for r in result['results'] if r.get('battleCount')))
 def test_receipted_level_bonus_is_counted_once(self):
  session=NativeReplayFixture(bonus=50);profile,result=self.run_replay(session)
  self.assertIsNone(result['error'],result);self.assertEqual(session.stored,138)
  self.assertEqual(sum(r.get('energyBonus',0) for r in result['results']),50)
 def test_same_saved_stars_with_unchanged_xp_stop_after_one_battle_and_pause_unchanged_replay(self):
  session=NativeReplayFixture(advance=False);_,result=self.run_replay(session)
  self.assertIn('XP did not advance',result['error']);self.assertEqual(session.calls.count('BattleStart'),1)
  before=list(session.calls);_,again=self.run_replay(session)
  self.assertIn('no repeat',again['error']);self.assertEqual(session.calls.count('BattleStart'),1)
  self.assertEqual(session._campaign_xp_history['pending'],None);self.assertIsNotNone(session._campaign_xp_history['paused'])
 def test_missing_energy_bonus_unexpected_loss_or_crystal_debit_stop_without_repeating(self):
  for option,value in [('unreceiptedEnergy',50),('unreceiptedEnergy',-1),('crystalDebit',1),('wrongAccount',True)]:
   session=NativeReplayFixture();session.options[option]=value
   with self.subTest(option=option,value=value):
    _,result=self.run_replay(session)
    self.assertIsNotNone(result['error']);self.assertTrue(result['reconciliationNeeded'])
    self.assertEqual(session.calls.count('BattleStart'),1);self.assertEqual(session._campaign_xp_history['pending']['state'],'uncertain')
    if option=='crystalDebit':self.assertEqual(result['crystalsSpent'],1)
 def test_no_owned_energy_does_not_buy_a_refill(self):
  session=NativeReplayFixture(energy=5);_,result=self.run_replay(session)
  self.assertIsNone(result['error']);self.assertEqual(result['battlesStarted'],0);self.assertNotIn('BattleStart',session.calls)
  self.assertIn('no refill',result['reason'])
 def test_available_sim_tickets_and_level_six_never_enter_replay(self):
  for values in [dict(tickets=1),dict()]:
   session=NativeReplayFixture(**values)
   if not values:session.level=6;session.xp=160
   with self.subTest(values=values):
    _,result=self.run_replay(session)
    self.assertNotIn('BattleStart',session.calls);self.assertEqual(result['battlesStarted'],0)
 def test_explicit_replay_rejects_paid_budget_or_unbounded_battles(self):
  for payload in [dict(replayForXp=True,crystalLimit=1,maxBattles=2),dict(replayForXp=True,crystalLimit=0,maxBattles=21),dict(replayForXp=True,maxBattles=2,nodeId=KEY)]:
   with self.subTest(payload=payload),self.assertRaises(ValueError):campaigns.run(NativeReplayFixture(),payload,lambda _:None)
 def test_uncleared_locked_intro_and_unowned_squads_are_not_admitted(self):
  session=NativeReplayFixture();profile=account_snapshot(session)
  for initial in [{62:[field(1,IDENTIFIER)+field(2,6)]},{62:[field(1,IDENTIFIER)+field(2,7),field(1,field(1,'C01L'))+field(2,2)]}]:
   original=session._initial;session._initial={**original,**initial}
   self.assertEqual(campaigns.starter_replay_options(session,profile),[]);session._initial=original
  party=field(1,field(1,'not-owned')+field(2,'ANAKINKNIGHT:ONE_STAR')+field(3,0)+field(12,2))+field(4,2)
  with patch.object(campaigns,'event_squad',return_value=party):self.assertEqual(campaigns.starter_replay_options(session,profile),[])
  self.assertTrue(all(row['mission']['campaign']=='C01L' for row in campaigns.starter_replay_options(session,profile)))
 def test_uncertain_entry_finish_and_checkpoint_survive_another_session(self):
  for option in ['entryFailure','finishFailure','snapshotFailure']:
   with self.subTest(option=option),tempfile.TemporaryDirectory() as directory:
    path=Path(directory)/'guard.json';session=NativeReplayFixture();session.options[option]=True
    with patch.object(campaigns,'_replay_path',return_value=path):
     _,result=self.run_replay(session);self.assertIsNotNone(result['error'])
     other=NativeReplayFixture();_,blocked=self.run_replay(other)
    self.assertIn('unconfirmed',blocked['error']);self.assertNotIn('BattleStart',other.calls)
    saved=json.loads(path.read_text());self.assertIsNotNone(saved['pending'])
    self.assertNotIn('owned-anakin',path.read_text());self.assertNotIn('starter-fixture',path.read_text())
 def test_definite_entry_refusal_stops_this_call_but_does_not_pause_a_relinked_session(self):
  for code in [5,40]:
   with self.subTest(code=code),tempfile.TemporaryDirectory() as directory:
    path=Path(directory)/'guard.json';session=NativeReplayFixture();session.options['entryCode']=code
    with patch.object(campaigns,'_replay_path',return_value=path):
     _,rejected=self.run_replay(session)
     self.assertIsNotNone(rejected['error']);self.assertEqual(session.calls.count('BattleStart'),1)
     self.assertFalse(rejected['reconciliationNeeded']);self.assertEqual(rejected['results'][0]['status'],'server-declined')
     self.assertEqual(rejected['results'][0]['responseCode'],code)
     self.assertNotIn('BattleFinish',session.calls)
     self.assertEqual(json.loads(path.read_text()),dict(schema=1,pending=None,paused=None))
     linked=NativeReplayFixture();profile,result=self.run_replay(linked)
    self.assertIsNone(result['error'],result);self.assertEqual((profile['level'],profile['xp']),(4,77))
    self.assertEqual(linked.calls.count('BattleStart'),2)
 def test_priority_run_bootstraps_when_quests_reserved_all_sim_allowance(self):
  session=NativeReplayFixture();_,result=campaigns.priority_run(session,dict(maxBattles=2,maxSims=0,crystalLimit=0),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(result['battlesStarted'],2);self.assertEqual(session.level,4)
  self.assertEqual(session.calls.count('BattleStart'),2);self.assertEqual(result['crystalsSpent'],0)
 def test_real_sim_path_keeps_priority_and_ticket_depletion_can_continue_with_one_replay(self):
  for tickets in [1,5]:
   session=NativeReplayFixture(tickets=tickets);session.options['allowSim']=True;profile=account_snapshot(session)
   with self.subTest(tickets=tickets):
    _,result=campaigns.level_player(session,profile,dict(maxSims=1,maxBattles=2,targetLevel=4,crystalLimit=0),lambda _:None,enrich_result=False)
    self.assertIsNone(result['error'],result);self.assertEqual(result['sims'],1)
    self.assertEqual(result['battlesStarted'],1 if tickets==1 else 0)
    mutations=[method for method in session.calls if method!='GetInitialData']
    self.assertEqual(mutations,['RedeemGrindTicketsMulti','BattleStart','BattleFinish'] if tickets==1 else ['RedeemGrindTicketsMulti'])
    self.assertEqual(result['crystalsSpent'],0)
 def test_priority_budget_survives_ticket_depletion_without_using_reserved_sims(self):
  for sim_limit in [1,0]:
   session=NativeReplayFixture(tickets=1);session.options['allowSim']=True
   with self.subTest(sim_limit=sim_limit):
    _,result=campaigns.priority_run(session,dict(maxSims=sim_limit,maxBattles=1,crystalLimit=0),lambda _:None)
    self.assertIsNone(result['error'],result)
    self.assertEqual(result['sims'],sim_limit);self.assertEqual(result['battlesStarted'],sim_limit)
    self.assertEqual(session.calls.count('BattleStart'),sim_limit)
    self.assertEqual(session.xp,77 if sim_limit else 65)
 def test_smart_end_only_uses_real_saved_xp_checkpoints_before_repeating(self):
  for advance in [True,False]:
   session=NativeReplayFixture(advance=advance,bonus=50)
   @smart_snapshot.tracked(end_only=True)
   def owned_run(session):
    profile=account_snapshot(session)
    return campaigns.level_player(session,profile,dict(maxSims=0,maxBattles=2,targetLevel=4,crystalLimit=0),lambda _:None,enrich_result=False)
   with self.subTest(advance=advance):
    profile,result=owned_run(session)
    self.assertEqual(session.calls.count('BattleStart'),2 if advance else 1)
    self.assertEqual(result['snapshotStats']['campaignFrontierSnapshots'],2 if advance else 1)
    self.assertEqual(session.calls.count('GetInitialData'),4 if advance else 3)
    if advance:self.assertIsNone(result['error'],result);self.assertEqual((profile['level'],profile['xp']),(4,77))
    else:self.assertIn('XP did not advance',result['error'])


if __name__=='__main__':unittest.main()
