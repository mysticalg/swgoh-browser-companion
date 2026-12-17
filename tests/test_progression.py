import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import upgrades,campaigns,arena,objectives,battles

class ProgressionTests(unittest.TestCase):
 def test_reported_survival_includes_submitted_units_in_both_native_state_lists(self):
  squad=field(1,field(1,'owned-mon-mothma')+field(2,'MONMOTHMA:SEVEN_STAR'))+field(1,field(1,'owned-luke')+field(2,'LUKESKYWALKER:SEVEN_STAR'))
  state=decode(first(decode(battles.win_payload(field(1,123),stars=3,surviving_squad=squad)),2))
  for tag in (6,7):
   units=[decode(raw) for raw in state[tag]]
   self.assertEqual([first(u,1) for u in units],[b'owned-mon-mothma',b'owned-luke'])
   self.assertTrue(all(first(u,5)==b'100' and first(u,12)==0 for u in units))
  self.assertNotIn(6,decode(first(decode(battles.win_payload(field(1,123))),2)))
  with self.assertRaises(ValueError):battles.win_payload(field(1,123),surviving_squad=field(1,field(2,'MONMOTHMA')))

 def test_three_star_payload_and_persisted_campaign_verification(self):
  self.assertEqual(first(decode(battles.win_payload(field(1,1),stars=3)),11),7)
  ident=field(1,'C01L')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi01')
  class Session:
   _initial={62:[field(1,ident)+field(2,3)]}
   def account(self):return dict(energy=[dict(type=1,current=100)],currencies=[])
  s=Session();row=dict(id='node',identifier=ident,squad=b'team',energyType=1,cost=6,progress=3,reason=None)
  def options(session,profile):return [] if first(decode(session._initial[62][0]),2)==7 else [row]
  def win(session,start,battle_type,stars,**kwargs):
   self.assertEqual(stars,3);self.assertEqual(battle_type,1);session._initial[62]=[field(1,ident)+field(2,7)];return session.account(),{}
  with patch.object(campaigns,'options',side_effect=options),patch.object(campaigns,'enter_and_report_win',side_effect=win):_,r=campaigns.run(s,{},lambda _:None)
  self.assertEqual(r['results'][0]['status'],'three stars');self.assertIsNone(r['error'])
 def test_campaign_rejects_unconfirmed_star_clear(self):
  class Session:
   _initial={62:[]}
   def account(self):return dict(energy=[dict(type=1,current=100)],currencies=[])
  s=Session();row=dict(id='node',identifier=b'id',squad=b'team',energyType=1,cost=6,progress=3,reason=None)
  with patch.object(campaigns,'options',return_value=[row]),patch.object(campaigns,'enter_and_report_win',return_value=(s.account(),{})) as win:_,r=campaigns.run(s,{},lambda _:None)
  self.assertEqual(win.call_count,1);self.assertTrue(r['error']);self.assertEqual(r['results'][0]['status'],'unverified')
 def test_arena_uses_saved_team_and_only_confirms_rank_improvement(self):
  class Session:
   _initial={1:[b'self']}
   def __init__(self):self.rank=100;self.profile=dict(serverTime=1,energy=[dict(type=2,current=1)],currencies=[]);self.account_calls=0
   def account(self):self.account_calls+=1;return self.profile
   def rpc(self,service,method,payload=b''):
    if method=='GetPlayerArenaProfile':return {5:[field(1,1)+field(2,self.rank)+field(3,b'team')]}
    if method=='FindPlayer':return {1:[field(1,'opponent')]}
    raise AssertionError(method)
  s=Session()
  def win(session,start,battle_type,**kwargs):self.assertEqual(battle_type,2);self.assertFalse(kwargs.get('refresh',True));session.rank=90;return None,{}
  with patch.object(arena,'enter_and_report_win',side_effect=win):_,r=arena.run(s,dict(maxBattles=1),lambda _:None)
  self.assertEqual(r['results'][0]['status'],'rank improved');self.assertIsNone(r['error'])
  self.assertEqual(s.account_calls,2,'one initial and one end-of-batch snapshot, not one per battle')

 def test_arena_reconciles_native_win_quest_counters_after_batch(self):
  class Session:
   _initial={1:[b'self']}
   def __init__(self):self.rank=100;self.profile=dict(serverTime=1,energy=[dict(type=2,current=1)],currencies=[])
   def account(self):return self.profile
   def rpc(self,service,method,payload=b''):
    if method=='GetPlayerArenaProfile':return {5:[field(1,1)+field(2,self.rank)+field(3,b'team')]}
    if method=='FindPlayer':return {1:[field(1,'opponent')]}
    raise AssertionError(method)
  s=Session();before=[dict(id='arena-quest',description='Win 1 Arena battle',current=0,target=1,claimed=False)];after=[dict(id='arena-quest',description='Win 1 Arena battle',current=1,target=1,claimed=False)]
  with patch.object(arena,'_quest_rows',side_effect=[before,after]),patch.object(arena,'enter_and_report_win',return_value=(None,{})) as win:
   def lower(*args,**kwargs):s.rank=90;return None,{}
   win.side_effect=lower
   _,r=arena.run(s,dict(maxBattles=1),lambda _:None)
  row=next(item for item in r['results'] if item['activity']=='Squad Arena quest counters')
  self.assertEqual(row['status'],'progress verified');self.assertEqual(row['progress'][0]['delta'],1)
 def test_relic_upgrade_cost_and_target_are_verified_and_budgeted(self):
  class Session:
   def __init__(self):
    self.raw=field(1,'unit')+field(2,'OLDBENKENOBI:SEVEN_STAR')+field(8,7)+field(9,85)+field(19,13)+field(22,field(1,6))
    materials=b''.join(field(5,field(1,c['id'])+field(2,c['minQuantity'])) for c in upgrades.DATA['relicRecipes']['5'] if c['type']==7)
    self._initial={5:[field(1,self.raw)+materials]};self.profile=dict(roster=[dict(definition='OLDBENKENOBI',relic=4,stars=7)],currencies=[dict(type=1,quantity=1000000),dict(type=2,quantity=100)])
   def account(self):return self.profile
   def rpc(self,service,method,payload):
    self.asserted=decode(payload);self.method=method;self.profile['currencies'][0]['quantity']-=100000;self.profile['roster'][0]['relic']=5
    unit=decode(self.raw);unit[22]=[field(1,7)];self._initial[5]=[field(1,b''.join(field(k,v) for k,values in unit.items() for v in values))];return {}
  s=Session();_,r=upgrades.run(s,dict(legendGoal='GRANDMASTERLUKE',creditLimit=99999),lambda _:None);self.assertEqual(r['creditsSpent'],0)
  s=Session();_,r=upgrades.run(s,dict(legendGoal='GRANDMASTERLUKE',creditLimit=100000),lambda _:None)
  self.assertEqual(s.method,'PromoteRelic');self.assertEqual(first(s.asserted,2),7);self.assertEqual(r['creditsSpent'],100000);self.assertIsNone(r['error'])
 def test_locked_gear_thirteen_relic_is_activated_before_relic_one(self):
  class Session:
   def __init__(self):self.tier=1;self.credits=20000;self.materials=40;self.targets=[];self.update()
   def update(self):
    raw=field(1,'unit')+field(2,'THEMANDALORIAN:SEVEN_STAR')+field(8,7)+field(9,85)+field(19,13)+field(22,field(1,self.tier))
    self._initial={5:[field(1,raw)+field(5,field(1,'SCV_001')+field(2,self.materials))]}
   def account(self):return dict(level=85,roster=[dict(definition='THEMANDALORIAN',stars=7,relic=max(0,self.tier-2))],currencies=[dict(type=1,quantity=self.credits),dict(type=2,quantity=100)])
   def rpc(self,service,method,payload):
    self.assert_method=method;target=first(decode(payload),2);self.targets.append(target);self.tier=target
    if target==3:self.credits-=10000;self.materials-=40
    self.update();return {}
  session=Session()
  _,result=upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=10000),lambda _:None,requirements=[dict(base='THEMANDALORIAN',name='The Mandalorian',kind='relic',target=1)])
  self.assertEqual(session.targets,[2,3])
  self.assertEqual(result['creditsSpent'],10000)
  self.assertIsNone(result['error'],result)
  self.assertEqual([r['target'] for r in result['results']],[0,1])
 def test_unconfirmed_relic_activation_does_not_attempt_paid_relic_upgrade(self):
  raw=field(1,'unit')+field(2,'THEMANDALORIAN:SEVEN_STAR')+field(8,7)+field(9,85)+field(19,13)+field(22,field(1,1))
  class Session:
   _initial={5:[field(1,raw)]};targets=[]
   def account(self):return dict(level=85,roster=[dict(definition='THEMANDALORIAN',stars=7,relic=0)],currencies=[dict(type=1,quantity=10000),dict(type=2,quantity=100)])
   def rpc(self,service,method,payload):self.targets.append(first(decode(payload),2));return {}
  session=Session()
  _,result=upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=10000),lambda _:None,requirements=[dict(base='THEMANDALORIAN',name='The Mandalorian',kind='relic',target=1)])
  self.assertEqual(session.targets,[2])
  self.assertTrue(result['error'])
  self.assertEqual(result['creditsSpent'],0)

 def test_quest_checklist_includes_non_daily_achievements(self):
  data={21:[field(1,'quest')+field(2,2)+field(3,5)]}
  with patch.dict(objectives.DATA,{'quest':dict(type=3,nameKey='Quest name',descKey='Collect {0}',task=[])}):rows=objectives.overview(data,1)
  self.assertEqual(len(rows),1);self.assertEqual(rows[0]['current'],2);self.assertFalse(rows[0]['ready'])

if __name__=='__main__':unittest.main()
