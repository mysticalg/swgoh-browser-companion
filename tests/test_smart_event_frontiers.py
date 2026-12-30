"""Event first clears after roster progress keep Smart's final proof intact."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import account_snapshot,field,decode,first
from snapshot_native_fixture import NativeFixture,NOW
import account_updates,events,event_first_clears as clears,smart_snapshot

IDENT=field(1,'EVENTS')+field(2,'CHALLENGES')+field(3,'CREDIT')+field(4,4)+field(5,'DIFF02')
PARENT=field(1,'EVENTS')+field(2,'CHALLENGES')+field(3,'CREDIT')+field(4,4)
SQUAD=field(4,4)+field(1,field(1,'owned-unit'))
UNIT=field(1,'new-unit')+field(2,'JEDIKNIGHTCONSULAR:TWO_STAR')+field(8,2)+field(9,1)+field(19,1)

class Server(NativeFixture):
 def __init__(self):super().__init__();self.rating=3;self.usage=0;self.units=[];self.save=True
 def initial(self):
  result=super().initial();result[62]=[field(1,IDENT)+field(2,self.rating)]
  result[5]=[result[5][0]+b''.join(field(1,unit) for unit in self.units)]
  result[33]=[field(1,'PVE:EVENTS:CHALLENGES:NORMAL_DIFF:CREDIT')+field(2,self.usage)+field(4,(NOW+86400)*1000)+field(5,1)]
  return result
 def rpc(self,service,method,payload=b''):
  if method=='GetEvents':
   self.calls.append(method);return {1:[field(1,'event')+field(12,2)+field(10,field(1,'instance')+field(2,(NOW-1)*1000)+field(3,(NOW+1000)*1000)+field(7,PARENT))]}
  if method=='BattleStart':self.usage+=1
  if method=='BattleFinish' and self.save:self.rating=7
  return super().rpc(service,method,payload)

class EventFrontiers(unittest.TestCase):
 def setUp(self):
  for name in ('publish','publish_projection'):
   patcher=patch.object(account_updates,name);patcher.start();self.addCleanup(patcher.stop)
  patcher=patch.object(account_updates,'operation_scope',return_value='smart-event-frontiers');patcher.start();self.addCleanup(patcher.stop)
  account_updates.install(Server)
 def run_event(self,server,*,new_roster=False):
  @smart_snapshot.tracked(end_only=True)
  def run(session):
   account_snapshot(session);local=session._smart_snapshot;local.event_clear_selected=True
   if new_roster:
    # An accepted owned-unit change is visible locally before the server's
    # newly unlocked mission frontier has been downloaded.
    server.units=[UNIT];server.rating=3
    session._initial[5]=[session._initial[5][0]+field(1,UNIT)]
   self.assertTrue(clears.pending(session))
   return clears.run(session,lambda _:None)
  with patch.object(events,'event_squad',return_value=SQUAD):return run(server)
 def test_inside_smart_first_clear_uses_actual_saved_stars(self):
  server=Server();_,report=self.run_event(server)
  self.assertIsNone(report['error'],report);self.assertEqual(server.rating,7)
  self.assertEqual(report['snapshotStats']['eventFrontierSnapshots'],1)
  self.assertEqual(report['snapshotStats']['remoteSnapshots'],3)
 def test_additional_solo_routes_use_the_owned_smart_checkpoint(self):
  from test_event_first_clears import identifier
  for key in ('EVENTS:SCHEDULED:NODE_EVENT_TRAINING_DROID_SMUGGLING:4:DIFF01','SHIP_EVENTS:FLEET:FC01ACKBAR_SHP:4:DIFF01','EVENTS:LEGENDARY:PIECES_AND_PLANS:4:TIER02'):
   ident=identifier(key);parent=ident[:-len(field(5,key.split(':')[-1]))]
   with self.subTest(key=key),patch.dict(globals(),IDENT=ident,PARENT=parent):
    server=Server();_,report=self.run_event(server)
    self.assertIsNone(report['error'],report);self.assertEqual(server.rating,7)
    self.assertEqual(report['results'][0]['mission'],key)
    self.assertEqual(report['snapshotStats']['eventFrontierSnapshots'],1)
 def test_roster_change_refreshes_a_previously_locked_tier_before_selection(self):
  server=Server();server.rating=2;profile,report=self.run_event(server,new_roster=True)
  self.assertIsNone(report['error'],report);self.assertEqual(server.rating,7)
  self.assertEqual(report['snapshotStats']['eventFrontierSnapshots'],2)
  self.assertEqual(report['snapshotStats']['remoteSnapshots'],4)
  self.assertTrue(any(unit['definition']=='JEDIKNIGHTCONSULAR' for unit in profile['roster']))
 def test_claimed_prerequisite_refreshes_a_newly_unlocked_tier_without_unit_changes(self):
  server=Server();server.rating=2
  @smart_snapshot.tracked(end_only=True)
  def run(session):
   account_snapshot(session);session._smart_snapshot.event_clear_selected=True
   server.rating=3;server.claimed=True
   session._initial[21]=[field(1,'fixture-quest')+field(2,10)+field(3,10)+field(4,1)]
   self.assertTrue(clears.pending(session))
   return clears.run(session,lambda _:None)
  with patch.object(events,'event_squad',return_value=SQUAD):_,report=run(server)
  self.assertIsNone(report['error'],report);self.assertEqual(server.rating,7)
  self.assertEqual(report['snapshotStats']['eventFrontierSnapshots'],2)
 def test_event_checkpoint_rejects_another_account_and_unchanged_roster(self):
  server=Server();local=smart_snapshot.LocalSnapshot(server,end_only=True);local.observe(server.account());server._smart_snapshot=local
  local.event_clear_selected=True;local.battle_type=1;local.battle_identifier=IDENT
  marker=('wrong-account','battle',IDENT);server._event_frontier_check=marker
  with self.assertRaises(ValueError):local.reconcile(event_frontier=marker)
  marker=('111222333','roster',clears._roster_signature(server._initial));server._event_frontier_check=marker
  with self.assertRaises(ValueError):local.reconcile(event_frontier=marker)
  server._smart_snapshot=None

if __name__=='__main__':unittest.main()
