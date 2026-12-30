"""Fleet first-clear wiring and native-shaped receipts, with no game requests."""
import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text,RpcError
import campaigns,fleet,smart,events,account_updates
from snapshot_native_fixture import NativeFixture,NOW

KEYS=[f'C01SP:M01:SHP01:4:Mi0{i}' for i in range(1,4)]
CAPITAL='CAPITALMONCALAMARICRUISER'
FIGHTERS=['YWINGREBEL','TIEBOMBERIMPERIAL','VULTUREDROID','HYENABOMBER']

def ident(key):
 c,m,n,d,i=key.split(':')
 return field(1,c)+field(2,m)+field(3,n)+field(4,int(d))+field(5,i)

def unit(base):
 return field(1,'owned-'+base)+field(2,base+':ONE_STAR')+field(8,1)+field(9,64)

class FleetClearServer(NativeFixture):
 def __init__(self):
  super().__init__();self.level=64;self.stored[3]=24;self.ratings=[3,2,2]
  self.units=[CAPITAL,*events.UNITS[CAPITAL]['crew'],*FIGHTERS]
  self.starts=[];self.finishes=0;self.fail=None;self.push=True;self.parent=3
 def player(self):
  return field(19,111222333)+field(3,self.level)+field(2,123)+field(7,'Fleet Fixture')+b''.join(
   field(4,field(1,k)+field(2,NOW+max(0,100-n)*360)+field(3,100)+field(4,360)+field(6,max(0,n-100)))
   for k,n in self.stored.items())
 def initial(self):
  initial=super().initial()
  initial[5]=[initial[5][0]+b''.join(field(1,unit(b)) for b in self.units)]
  initial[62]=[field(1,ident(k))+field(2,s) for k,s in zip(KEYS,self.ratings)]
  initial[62].append(field(1,field(1,'C01SP'))+field(2,self.parent))
  return initial
 def rpc(self,service,method,payload=b''):
  if method not in ('BattleStart','BattleFinish'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  if method=='BattleStart':
   if self.fail=='entry':raise RpcError(9)
   request=decode(payload);key=events.mission_key(decode(first(request,1)))
   self.active=KEYS.index(key)
   assert self.ratings[self.active] in (3,5,6) and self.parent==3
   squad=decode(first(request,4));cells=[decode(c) for c in squad[1]]
   assert first(squad,4)==1 and first(request,7)==1
   assert text(cells[0],2).split(':')[0]==CAPITAL and first(cells[0],12)==3
   assert [first(c,12) for c in cells]==[3,1,1,1,5]
   assert self.stored[3]>=8
   self.stored[3]-=8;self.starts.append(key)
   return {1:[field(1,123)+field(10,1)],5:[self.player()]}
  self.finishes+=1
  if self.fail=='finish':raise RpcError(9)
  assert first(decode(payload),11)==7
  if self.fail!='stars':
   self.ratings[self.active]=7
   if self.active+1<len(KEYS):self.ratings[self.active+1]=3
  if self.push:
   statuses=b''.join(field(1,field(1,ident(k))+field(2,s)) for k,s in zip(KEYS,self.ratings))
   self._last_rpc_updates=[field(2,2)+field(3,statuses)]
  return {1:[field(1,b'')],4:[self.player()]}

class FleetCampaignClearTests(unittest.TestCase):
 def setUp(self):
  for target in ('publish','publish_projection'):
   ctx=patch.object(account_updates,target);ctx.start();self.addCleanup(ctx.stop)
  ctx=patch.object(account_updates,'operation_scope',return_value='fleet-clear-fixture')
  ctx.start();self.addCleanup(ctx.stop)
  account_updates.install(FleetClearServer)
 def test_three_star_runner_follows_each_new_fleet_frontier(self):
  s=FleetClearServer();p,r=fleet.clear_missions(s,dict(crystalLimit=0,maxBattles=10),lambda _:None)
  self.assertIsNone(r['error'],r);self.assertEqual(s.starts,KEYS)
  self.assertEqual(s.ratings,[7,7,7]);self.assertEqual(r['battlesStarted'],3)
  self.assertEqual(r['verificationRefreshes'],3);self.assertEqual(fleet.farming.energy(p,3),0)
  self.assertTrue(all(row['stars']==3 for row in r['results']))
  self.assertEqual(r['crystalsSpent'],0);self.assertNotIn('RefreshEnergy',s.calls)
 def test_smart_ships_step_clears_before_farming_without_campaign_step(self):
  s=FleetClearServer()
  with patch.object(fleet,'blueprints',return_value=[]):
   _,r=smart.run(s,dict(steps=['ships'],shipCreditLimit=0,crystalLimit=0,autoEnergyRefills=False,autoFarming=False),lambda _:None)
  self.assertIsNone(r['error'],r);self.assertEqual(s.starts,KEYS)
  self.assertEqual(r['details']['Fleet three-star clears']['battlesStarted'],3)
  self.assertTrue(all(row['stars']==3 for row in r['details']['Fleet three-star clears']['results']))
  self.assertEqual(r['snapshotStats']['remoteSnapshots'],5)
  self.assertEqual(r['snapshotStats']['fleetFrontierSnapshots'],3)
 def test_smart_uses_saved_stars_and_unlocks_even_without_campaign_pushes(self):
  s=FleetClearServer();s.push=False
  with patch.object(fleet,'blueprints',return_value=[]):
   _,r=smart.run(s,dict(steps=['ships'],shipCreditLimit=0,crystalLimit=0,autoEnergyRefills=False),lambda _:None)
  self.assertIsNone(r['error'],r);self.assertEqual(s.starts,KEYS)
  self.assertEqual(s.calls.count('GetInitialData'),5)
 def test_smart_cannot_accept_projected_stars_when_the_server_saved_no_clear(self):
  s=FleetClearServer();s.push=False;s.fail='stars'
  with patch.object(fleet,'blueprints',return_value=[]):
   _,r=smart.run(s,dict(steps=['ships'],shipCreditLimit=0,crystalLimit=0,autoEnergyRefills=False),lambda _:None)
  self.assertTrue(r['reconciliationNeeded'],r);self.assertEqual(len(s.starts),1)
  self.assertTrue(r['details']['Fleet three-star clears']['error'])
  self.assertNotIn('Fleet energy and blueprints',r['details'])
  result=r['details']['Fleet three-star clears']['results'][0]
  self.assertEqual(result['status'],'unverified');self.assertIsNone(result['stars'])
 def test_native_parent_lock_missing_pilot_level_and_energy_are_respected(self):
  for failure in ('parent','pilot','level','energy'):
   with self.subTest(failure=failure):
    s=FleetClearServer()
    if failure=='parent':s.parent=2
    if failure=='pilot':s.units.remove(events.UNITS[CAPITAL]['crew'][0])
    if failure=='level':s.level=59
    if failure=='energy':s.stored[3]=0
    _,r=fleet.clear_missions(s,dict(crystalLimit=0),lambda _:None)
    self.assertEqual(s.starts,[]);self.assertNotIn('RefreshEnergy',s.calls)
 def test_finish_rejection_and_unsaved_stars_stop_and_cannot_replay(self):
  for failure in ('finish','stars'):
   with self.subTest(failure=failure):
    s=FleetClearServer();s.fail=failure
    _,r=fleet.clear_missions(s,{},lambda _:None)
    self.assertTrue(r['error']);self.assertEqual(len(s.starts),1)
    _,again=fleet.clear_missions(s,{},lambda _:None)
    self.assertTrue(again['error']);self.assertEqual(len(s.starts),1)
 def test_saved_three_star_result_resolves_previous_uncertain_attempt(self):
  s=FleetClearServer();s.fail='finish'
  fleet.clear_missions(s,{},lambda _:None)
  s.ratings=[7,3,2];s.fail=None
  _,r=fleet.clear_missions(s,{},lambda _:None)
  self.assertIsNone(r['error'],r);self.assertEqual(s.starts,KEYS)
  self.assertEqual(s._fleet_clear_pending,{})
 def test_explicit_battle_limit_and_already_cleared_nodes_are_respected(self):
  s=FleetClearServer()
  _,r=fleet.clear_missions(s,dict(maxBattles=1),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(s.starts,KEYS[:1])
  _,r=fleet.clear_missions(s,dict(maxBattles=1),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(s.starts,KEYS[:2])

if __name__=='__main__':unittest.main()
