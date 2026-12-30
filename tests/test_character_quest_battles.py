"""Native-shaped quest receipts; never accesses a real game account."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'helper')]
import character_quests as cq,character_quest_battles as routes,questcombat as qc
import account_updates,smart_snapshot,events,free_rewards,gac_effect_criteria as effects,grand_arena_quests as gac
from protocol import field,decode,first,text
import snapshot_native_fixture as fixture
from test_fleet_campaign_clears import ident

NOW=1797744000
KEYS={m['claimRequirement']['requirementItem'][0]['value']:k for k,m in cq.CHALLENGES.items() if cq.INDEX[k]['base']=='GENERALMERRICK'}
MARQUEE='EVENTS:MARQUEE:GENERALMERRICK_L80:4:TIER02'
CAMPAIGN='C01L:M05:N01:4:Mi06'

def owned(base):return field(1,field(1,'owned-'+base)+field(2,base+':THREE_STAR')+field(8,3)+field(9,85)+field(19,13))

class QuestServer(fixture.NativeFixture):
 def __init__(self,gate=75):
  super().__init__();self.server_time=NOW;self.gate=gate;self.saved=0;self.advance=True
  self.closed=False;self.rating=7;self.enemy='STORMTROOPER';self.starts=[];self.finishes=[]
 def player(self):
  return field(19,111222333)+field(3,self.level)+field(2,123)+field(7,'Quest Fixture')+b''.join(
   field(4,field(1,k)+field(2,NOW+max(0,100-n)*360)+field(3,100)+field(4,360)+field(6,max(0,n-100))) for k,n in self.stored.items())
 def initial(self):
  state=super().initial()
  state[5][0]+=owned('GENERALMERRICK')+owned('ANAKINKNIGHT')+owned('PRINCESSLEIA')
  state[5][0]+=field(5,field(1,'unitshard_GENERALMERRICK')+field(2,15))
  state[83]=[field(1,cq.DATA['episode'])]
  state[84]=[field(1,'ERA11_ROGUEONE')+field(3,field(1,'GENERALMERRICK')+field(2,35))]
  state[21]=[field(1,KEYS[self.gate])+field(2,self.saved)+field(3,5)]
  state[62]=[field(1,ident(MARQUEE))+field(2,self.rating),field(1,ident(CAMPAIGN))+field(2,7)]
  return state
 def rpc(self,service,method,payload=b''):
  if method=='GetEvents':
   self.calls.append(method)
   parent=field(1,'EVENTS')+field(2,'MARQUEE')+field(3,'GENERALMERRICK_L80')+field(4,4)
   instance=field(1,'live-instance')+field(2,NOW-60)+field(3,NOW+3600)+field(7,parent)
   return {1:[field(1,'live-marquee')+field(12,1 if self.closed else 2)+field(14,1)+field(10,instance)]}
  if method=='BattleStart':
   self.calls.append(method);self._last_rpc_updates=[];request=decode(payload);self.starts.append(request)
   key=events.mission_key(decode(first(request,1)))
   if key==CAMPAIGN:self.stored[1]-=6
   data=field(1,123)+field(10,1)+field(4,field(1,field(1,field(1,'victim')+field(2,self.enemy+':SEVEN_STAR')))+field(3,'1'))
   return {1:[data],5:[self.player()]}
  if method=='BattleFinish':
   self.calls.append(method);self._last_rpc_updates=[];request=decode(payload);self.finishes.append(request)
   if self.advance and first(request,3)==1:self.saved+=1
   return {1:[field(1,b'')],4:[self.player()]}
  return super().rpc(service,method,payload)

class CharacterQuestBattles(unittest.TestCase):
 def setUp(self):
  self.patches=[patch.object(fixture,'NOW',NOW),patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='character-quest-fixture')]
  for p in self.patches:p.start();self.addCleanup(p.stop)
  account_updates.install(QuestServer)
 def run_quests(self,session,maximum=2):
  @smart_snapshot.tracked(end_only=True)
  def run(s):return qc.run(s,dict(maxBattles=maximum,questId=KEYS[s.gate]),lambda _:None,enrich_result=False)
  return run(session)
 def test_reward_locked_ability_uses_owned_era_actor_and_fresh_saved_counters(self):
  session=QuestServer();profile,result=self.run_quests(session)
  self.assertIsNone(result['error'],result);self.assertEqual(session.saved,2)
  self.assertEqual(result['snapshotStats']['questCounterSnapshots'],2)
  self.assertEqual(session.calls.count('GetInitialData'),4)
  self.assertEqual([r['status'] for r in result['results']],['progress verified']*2)
  for start in session.starts:
   self.assertEqual(text(start,5),'live-marquee');self.assertEqual(text(start,6),'live-instance')
   cells=decode(first(start,4))[1];self.assertEqual(text(decode(cells[0]),1),'owned-GENERALMERRICK')
  self.assertFalse(free_rewards.plan(session._initial,NOW))
 def test_closed_or_uncleared_marquee_cannot_supply_an_era_route(self):
  for option in ('closed','rating'):
   session=QuestServer();setattr(session,option,True if option=='closed' else 3)
   profile=session.account();row=qc.conditions(session._initial,profile)[0]
   self.assertIsNone(routes.marquee_plan(session,profile,row))
   self.assertEqual(session.starts,[]);self.assertEqual(session.finishes,[])
 def test_no_progress_and_unknown_finish_never_replay(self):
  session=QuestServer();session.advance=False;_,result=self.run_quests(session,maximum=10)
  self.assertEqual(len(session.starts),1);self.assertIn('no quest progress',[r['status'] for r in result['results']])
  session=QuestServer();original=session.rpc
  def rpc(service,method,payload=b''):
   if method=='BattleFinish':raise TimeoutError('lost receipt')
   return original(service,method,payload)
  with patch.object(session,'rpc',side_effect=rpc):
   _,result=self.run_quests(session,maximum=10);_,again=self.run_quests(session,maximum=10)
  self.assertEqual(len(session.starts),1);self.assertTrue(result['error'])
 def test_any_version_of_leia_keeps_the_native_group_and_owned_variant(self):
  session=QuestServer(210);profile=session.account();row=qc.conditions(session._initial,profile)[0]
  self.assertTrue(row['available'],row);self.assertEqual((row['base'],row['category']),('PRINCESSLEIA','affiliation_leias'))
  plan=qc.battle_plan(session,profile,row);self.assertIsNotNone(plan)
  self.assertTrue(all('affiliation_leias' in qc.DATA['units'][text(decode(c),2).split(':')[0]]['categories'] for c in decode(plan['squad'])[1]))
 def test_native_enemy_hint_is_checked_and_death_count_is_bounded(self):
  session=QuestServer(180);_,result=self.run_quests(session,maximum=1)
  self.assertIsNone(result['error'],result);self.assertEqual(session.saved,1)
  stats=decode(first(session.finishes[0],10));death=decode(stats[8][0])
  self.assertEqual(first(death,2),1);self.assertEqual(first(session.finishes[0],3),1)
 def test_wrong_enemy_lineup_retreats_without_any_defeat_criteria(self):
  session=QuestServer(180);session.enemy='VADER';_,result=self.run_quests(session,maximum=10)
  self.assertIsNone(result['error'],result);self.assertEqual(len(session.starts),1)
  self.assertEqual(first(session.finishes[0],3),3);self.assertNotIn(10,session.finishes[0]);self.assertEqual(session.saved,0)
 def test_counter_checkpoint_requires_the_exact_pending_battle_and_account(self):
  session=QuestServer();local=smart_snapshot.LocalSnapshot(session,end_only=True)
  local.observe(session.account());marker=('111222333',ident(MARQUEE),(KEYS[75],))
  session._character_quest_counter_check=marker
  with self.assertRaises(ValueError):local.reconcile(quest_counter=marker)
  local.battle_identifier=ident(MARQUEE);local.battle_type=1
  with self.assertRaises(ValueError):local.reconcile(quest_counter=('444555666',marker[1],marker[2]))

class AllyRevive(unittest.TestCase):
 def test_frozen_ally_reviver_reports_native_tag_and_excludes_self_unique(self):
  import grand_arena as ga
  party=dict(mapId='map',defenses=[{}],usedUnitIds=[],frozenRoster=[
   dict(id='daka',definition='DAKA:SEVEN_STAR',skills={'specialskill_DAKA01':1},level=85,gear=13),
   dict(id='friend',definition='ANAKINKNIGHT:SEVEN_STAR',skills={},level=85,gear=13)])
  row=dict(id='revive',description='Revive an ally 1 time in Grand Arena',current=0,target=1,remaining=1,gacRequirement=gac.requirement('Revive an ally 1 time in Grand Arena',set()))
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3')}}):plan,reason=gac.select_squad(party,[row])
  self.assertIsNone(reason);proof=plan['targets'][0]['gacProvider']
  self.assertEqual(proof['ability'],'specialability_daka01')
  self.assertTrue(all(e['type']==13 and all(t['healthState']==3 and t['battleSide']==2 for t in e['targets']) for e in proof['effectEvidence']))
  effect=decode(decode(gac.criteria(plan['targets'],plan['squad'],3))[3][0])
  self.assertEqual(text(effect,1),'revive');self.assertEqual(first(effect,2),1)
  self.assertEqual(proof['reviveTargetUnit'],'ANAKINKNIGHT')
  lone=copy.deepcopy(party);lone['frozenRoster']=lone['frozenRoster'][:1]
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3')}}):self.assertIsNone(gac.select_squad(lone,[row])[0])
  used=copy.deepcopy(party);used['usedUnitIds']=['friend']
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3')}}):self.assertIsNone(gac.select_squad(used,[row])[0])
  party['frozenRoster'][0]=dict(id='boba',definition='BOBAFETT:SEVEN_STAR',skills={'uniqueskill_BOBAFETT01':8},level=85,gear=13)
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3')}}):self.assertIsNone(gac.select_squad(party,[row])[0])

if __name__=='__main__':unittest.main()
