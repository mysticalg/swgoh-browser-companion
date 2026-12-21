"""Independent native-shaped servers; no live account or official game process."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'helper')]
from protocol import field,decode,first,text
import account_updates,smart_snapshot,questcombat,campaigns
from snapshot_native_fixture import NativeFixture,NOW

QUEST='fixture-effect'
KEYS=[f'C01L:M01:N01:4:Mi0{i}' for i in range(1,4)]
def ident(key):
 c,m,n,d,i=key.split(':');return field(1,c)+field(2,m)+field(3,n)+field(4,int(d))+field(5,i)
SQUAD=field(1,field(1,'owned-anakin')+field(2,'ANAKINKNIGHT:SEVEN_STAR')+field(6,1))

class CombatServer(NativeFixture):
 def __init__(self):
  super().__init__();self.saved=0;self.ratings=[7,2,2];self.advance=True;self.starts=[]
 def player(self):
  return field(19,111222333)+field(3,self.level)+field(2,123)+field(7,'Checkpoint Fixture')+b''.join(field(4,field(1,k)+field(2,NOW+max(0,100-n)*360)+field(3,100)+field(4,360)+field(6,max(0,n-100))) for k,n in self.stored.items())
 def initial(self):
  data=super().initial();data[21]=[field(1,QUEST)+field(2,self.saved)+field(3,20)]
  data[62]=[field(1,ident(k))+field(2,r) for k,r in zip(KEYS,self.ratings)]
  data[5][0]+=field(1,field(1,'owned-anakin')+field(2,'ANAKINKNIGHT:SEVEN_STAR')+field(8,7)+field(9,85)+field(19,13))
  return data
 def rpc(self,service,method,payload=b''):
  if method not in ('BattleStart','BattleFinish'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  if method=='BattleStart':
   request=decode(payload);self.active=first(request,1);self.starts.append(self.active);self.stored[1]-=6
   return {1:[field(1,123)+field(10,1)],5:[self.player()]}
  if self.advance:
   self.saved+=10;index=next(i for i,k in enumerate(KEYS) if ident(k)==self.active);self.ratings[index]=7
   if index+1<len(KEYS):self.ratings[index+1]=3
  # Deliberately no challenge/campaign push: only a fresh full account read
  # can establish the saved result or reveal the newly unlocked frontier.
  return {1:[field(1,b'')],4:[self.player()]}

class SmartCombatCheckpoints(unittest.TestCase):
 def setUp(self):
  for name in ('publish','publish_projection'):
   p=patch.object(account_updates,name);p.start();self.addCleanup(p.stop)
  p=patch.object(account_updates,'operation_scope',return_value='smart-combat-checkpoints');p.start();self.addCleanup(p.stop)
  account_updates.install(CombatServer)
 def effect_rows(self,initial,profile,**kw):
  state=decode(initial[21][0]);current=first(state,2)
  if current>=20:return []
  return [dict(id=QUEST,description='Gain Offense Up 20 times',kind='buff-gain',tag='featcounter_attack_buff',base='ANAKINKNIGHT',category='selftag_anakinknight',requiredBases=['ANAKINKNIGHT'],available=True,current=current,target=20,remaining=20-current,characterQuest=False,enemyCategory=None,shardRequirements=[])]
 def run_effects(self,s):
  @smart_snapshot.tracked(end_only=True)
  def run(session):return questcombat.run(session,dict(questId=QUEST,maxBattles=2,crystalLimit=0),lambda _:None,enrich_result=False)
  plan=dict(id=KEYS[0],identifier=ident(KEYS[0]),squad=SQUAD,cost=6,energyType=1)
  with patch.object(questcombat,'conditions',side_effect=self.effect_rows),patch.object(questcombat,'battle_plan',return_value=plan):return run(s)
 def test_plain_effect_quest_uses_saved_counter_before_repeating_in_smart(self):
  s=CombatServer();p,r=self.run_effects(s)
  self.assertIsNone(r['error'],r);self.assertEqual(s.saved,20)
  self.assertEqual([row['status'] for row in r['results']],['progress verified']*2)
  self.assertEqual(r['snapshotStats']['questCounterSnapshots'],2)
 def test_no_saved_effect_progress_stops_after_one_battle(self):
  s=CombatServer();s.advance=False;p,r=self.run_effects(s)
  self.assertEqual(len(s.starts),1);self.assertIn('no quest progress',[row['status'] for row in r['results']])
 def options(self,session,profile):
  return [dict(id=k,identifier=ident(k),squad=SQUAD,energyType=1,cost=6,progress=first(decode(raw),2),reason=None)
   for k,raw in zip(KEYS,session._initial[62]) if 3<=first(decode(raw),2)<7]
 def run_campaign(self,s,maximum=2):
  @smart_snapshot.tracked(end_only=True)
  def run(session):return campaigns.run(session,dict(maxBattles=maximum,crystalLimit=0),lambda _:None)
  with patch.object(campaigns,'options',side_effect=self.options):return run(s)
 def test_story_first_clear_uses_saved_stars_and_follows_new_frontier(self):
  s=CombatServer();s.ratings=[3,2,2];p,r=self.run_campaign(s)
  self.assertIsNone(r['error'],r);self.assertEqual(len(s.starts),2);self.assertEqual(s.ratings,[7,7,3])
  self.assertTrue(all(row['serverProgressAfter']==7 for row in r['results'] if row['status']=='three stars'))
  self.assertEqual(r['snapshotStats']['campaignFrontierSnapshots'],2)
 def test_local_star_projection_cannot_confirm_unsaved_first_clear(self):
  s=CombatServer();s.ratings=[3,2,2];s.advance=False;p,r=self.run_campaign(s)
  self.assertEqual(len(s.starts),1);self.assertTrue(r['error'])
  self.assertFalse(any(row['status']=='three stars' for row in r.get('results',[])))
 def test_zero_optional_sims_preserves_energy_after_first_clears_for_quests(self):
  s=CombatServer();s.level=38;s.ratings=[3,2,2]
  with patch.object(campaigns,'options',side_effect=self.options):
   p,r=campaigns.priority_run(s,dict(maxBattles=10,maxSims=0,crystalLimit=0),lambda _:None)
  self.assertIsNone(r['error'],r);self.assertEqual(r['battlesStarted'],3);self.assertEqual(r['sims'],0)
  self.assertNotIn('RedeemGrindTicketsMulti',s.calls);self.assertEqual(s.stored[1],82)
 def test_story_checkpoint_cannot_refresh_an_unrelated_battle_or_account(self):
  s=CombatServer();local=smart_snapshot.LocalSnapshot(s,end_only=True);local.observe(s.account())
  marker=('111222333',(ident(KEYS[0]),));s._campaign_star_check=marker
  with self.assertRaises(ValueError):local.reconcile(campaign_stars=marker)
  local.battle_identifier=ident(KEYS[0]);local.battle_type=1
  with self.assertRaises(ValueError):local.reconcile(campaign_stars=('999888777',marker[1]))
  s._campaign_star_check=None
  with self.assertRaises(ValueError):local.reconcile(campaign_stars=marker)

if __name__=='__main__':unittest.main()
