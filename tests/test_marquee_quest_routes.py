"""Free native Marquee party constraints and saved counters through Smart."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,field,first,text
import account_updates,marquee_quest_routes as routes,questcombat,smart_snapshot,events
from snapshot_native_fixture import NativeFixture,NOW

KEY='EVENTS:MARQUEE:GENERALMERRICK_L80:4:TIER02'
IDENT=field(1,'EVENTS')+field(2,'MARQUEE')+field(3,'GENERALMERRICK_L80')+field(4,4)+field(5,'TIER02')
PARENT=field(1,'EVENTS')+field(2,'MARQUEE')+field(3,'GENERALMERRICK_L80')+field(4,4)
SQUAD=field(4,4)+field(1,field(1,'merrick')+field(2,'GENERALMERRICK:ONE_STAR')+field(3,0))
QUEST='fixture-rebel-fighter'

def condition(current=0,base='SERGEANTMELSHI'):
 return dict(id=QUEST,description='Win 2 battles with a Rebel Fighter in your squad',kind='squad-win',
     current=current,target=2,remaining=2-current,available=True,base=base,requiredBases=[base],
     shapeRule='category-minimum',categoryRequirements=[('affiliation_rebelfighter',1)],
     category='affiliation_rebelfighter',shardRequirements=[],characterQuest=False)

class Server(NativeFixture):
 def __init__(self):
  super().__init__();self.saved=0;self.starts=0;self.credit=True;self.lost=False;self.usage=0
  self.stored={1:0,3:0,5:0,6:0};self.kill_mode=False;self.enemy_data=True
 def player(self):
  return field(19,111222333)+field(3,self.level)+field(2,123)+field(7,'Fixture')+b''.join(
      field(4,field(1,kind)+field(2,NOW+36000)+field(3,100)+field(4,360)+field(6,0)) for kind in self.stored)
 def initial(self):
  result=super().initial()
  result[21]=[field(1,QUEST)+field(2,self.saved)+field(3,6 if self.kill_mode else 2)+field(4,0)]
  result[62]=[field(1,IDENT)+field(2,7)]
  result[33]=[field(1,'PVE:EVENTS:MARQUEE:NORMAL_DIFF:GENERALMERRICK_L80:TIER02')+field(2,self.usage)+field(4,(NOW+86400)*1000)+field(5,1)]
  return result
 def rpc(self,service,method,payload=b''):
  if method=='GetEvents':
   self.calls.append(method)
   return {1:[field(1,'EVENT_MARQUEE_GENERALMERRICK')+field(12,2)+field(10,field(1,'current-instance')+field(2,(NOW-10)*1000)+field(3,(NOW+1000)*1000)+field(7,PARENT))]}
  if method=='BattleStart':self.starts+=1;self.usage+=1;self.last_start=decode(payload)
  if method=='BattleFinish':
   self.calls.append(method);self._last_rpc_updates=[]
   request=decode(payload);stats=decode(first(request,10,b''))
   counts={text(decode(raw),1):first(decode(raw),2) for raw in stats.get(6,[])}
   # The server, not the checkpoint implementation, establishes progress.
   kills={text(decode(raw),1):first(decode(raw),2) for raw in stats.get(7,[])}
   if self.credit and counts.get('affiliation_rebelfighter')==1:
    self.saved+=kills.get('affiliation_rebelfighter',0) if self.kill_mode else 1
   if self.lost:raise OSError('lost native finish reply')
   return {1:[field(1,b'')],4:[self.player()]}
  response=super().rpc(service,method,payload)
  if method=='BattleStart' and self.enemy_data:
   opponent=b''.join(field(1,field(1,'enemy'+str(i))+field(2,'native-trooper')) for i in range(3))
   definition=field(1,'native-trooper')+field(26,'STORMTROOPER')+field(34,'alignment_dark')
   response[1]=[field(1,123)+field(10,0)+field(4,field(1,opponent)+field(3,'1'))+field(11,definition)]
  return response

class MarqueeRoutes(unittest.TestCase):
 def setUp(self):
  for name in ('publish','publish_projection'):
   patcher=patch.object(account_updates,name);patcher.start();self.addCleanup(patcher.stop)
  patcher=patch.object(account_updates,'operation_scope',return_value='free-marquee-quests');patcher.start();self.addCleanup(patcher.stop)
  account_updates.install(Server)
 def execute(self,server):
  def rows(initial,profile,**kwargs):
   current=first(decode(initial[21][0]),2)
   target=6 if server.kill_mode else 2
   row=condition(current)
   if server.kill_mode:row.update(kind='kills',description='Defeat 6 enemies with Rebel Fighters',target=6,remaining=6-current)
   return [row] if current<target else []
  @smart_snapshot.tracked(end_only=True)
  def smart(session):return questcombat.run(session,dict(maxBattles=2,crystalLimit=0),lambda _:None,enrich_result=False)
  cap=events.CATALOGUE['dailyCaps']['EVENT_MARQUEE_SPECIAL_CAP']
  with patch.dict(events.CATALOGUE['dailyCaps'],{'EVENT_MARQUEE_SPECIAL_CAP':dict(cap,maxActions=2)}),patch.object(questcombat,'conditions',side_effect=rows),patch.object(events,'event_squad',return_value=SQUAD):
   return smart(server)
 def test_free_party_win_repeats_only_after_fresh_saved_counter_progress(self):
  server=Server();profile,report=self.execute(server)
  self.assertIsNone(report['error'],report);self.assertEqual(server.saved,2);self.assertEqual(server.starts,2)
  self.assertEqual(report['crystalsSpent'],0);self.assertEqual(report['snapshotStats']['questCounterSnapshots'],2)
  self.assertEqual([r['status'] for r in report['results']],['progress verified','progress verified'])
  self.assertEqual(text(server.last_start,5),'EVENT_MARQUEE_GENERALMERRICK');self.assertEqual(text(server.last_start,6),'current-instance')
  self.assertNotIn('RefreshEnergy',server.calls)
 def test_a_saved_counter_with_no_progress_prevents_repeat(self):
  server=Server();server.credit=False;_,report=self.execute(server)
  self.assertEqual(server.starts,1);self.assertEqual(server.saved,0)
  self.assertIn('no quest progress',[row['status'] for row in report['results']])
 def test_free_faction_kills_are_bounded_to_the_native_enemy_lineup(self):
  server=Server();server.kill_mode=True;_,report=self.execute(server)
  self.assertIsNone(report['error'],report);self.assertEqual(server.starts,2);self.assertEqual(server.saved,6)
  self.assertEqual([row['current'] for row in report['results']],[3,6])
 def test_unknown_enemy_lineup_retreats_without_reported_kills(self):
  server=Server();server.kill_mode=True;server.enemy_data=False;_,report=self.execute(server)
  self.assertEqual(server.starts,1);self.assertEqual(server.saved,0)
  self.assertIn('enemy lineup unconfirmed',[row['status'] for row in report['results']])
 def test_unknown_finish_does_not_repeat_on_a_later_smart_run(self):
  server=Server();server.lost=True;server.credit=False
  self.execute(server);self.execute(server)
  self.assertEqual(server.starts,1)
 def test_party_category_can_use_another_eligible_native_member_but_exact_actor_cannot(self):
  party=routes._party(SQUAD)
  self.assertTrue(routes.matches(condition(),party))
  self.assertFalse(routes.matches(dict(condition(),shapeRule=None,categoryRequirements=[]),party))
  self.assertFalse(routes.matches(dict(condition(),categoryRequirements=[('affiliation_rebeltrooper',1)]),party))
 def test_missing_stars_closed_instance_cost_and_exhausted_cap_block_free_route(self):
  for case in ('stars','closed','cost','cap'):
   with self.subTest(case=case):
    server=Server();server._initial=server.initial();profile=server.account()
    native=server.rpc('BattleRpc','GetEvents')
    if case=='stars':server._initial[62]=[field(1,IDENT)+field(2,3)]
    if case=='closed':native[1]=[field(1,'event')+field(12,1)]
    if case=='cap':server._initial[33]=[field(1,'PVE:EVENTS:MARQUEE:NORMAL_DIFF:GENERALMERRICK_L80:TIER02')+field(2,999)+field(4,(NOW+86400)*1000)+field(5,1)]
    changed=dict(events.MISSIONS[KEY])
    if case=='cost':changed['cost']=[dict(type=8,id='PVE',minQuantity=6,maxQuantity=6)]
    with patch.dict(events.MISSIONS,{KEY:changed}),patch.object(events,'event_squad',return_value=SQUAD):
     self.assertIsNone(routes.plan(server,profile,condition(),native_events=native))

if __name__=='__main__':unittest.main()
