"""Native WarNodeStatusUpdate is distinct from the stored WarNode layout."""
import unittest
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture,NOW
from test_war import snapshot,ID
from protocol import field,decode,first,account_snapshot
import actions,account_updates,smart_snapshot as local,smart,free_rewards,war

DAILY='daily_complete_galactic_war_battle_level_85'

class WarSession(NativeFixture):
 def __init__(self):
  super().__init__();self.complete=True;self.used=0;self.daily=0;self.credits=0;self.wins=68
 def daily_row(self):return field(1,DAILY)+field(2,self.daily)+field(3,1)+field(4,int(self.claimed))
 def initial(self):
  initial=super().initial();state=snapshot(complete=self.complete,cap_used=self.used,expiry=NOW+3600)
  row=decode(state[35][0]);row[7]=[self.wins];state[35]=[local.encode(row)]
  initial[35]=state[35];initial[33]+=state[33];initial[21]=[self.daily_row()]
  inventory=decode(initial[5][0]);inventory[9].append(field(1,1)+field(2,self.credits));initial[5]=[local.encode(inventory)]
  return initial
 def rpc(self,service,method,payload=b''):
  if method not in ('ResetWar','RedeemGrindTicketsMulti','ClaimQuestsAndHeadlines'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  if method=='ResetWar':
   self.complete=False;self.used=1
   cap=self.initial()[33][-1]
   self._last_rpc_updates=[field(2,'DAILYACTIONCAPSTATUSUPDATE')+field(3,field(1,cap))]
   return {1:[b''],2:self.initial()[35]}
  if method=='ClaimQuestsAndHeadlines':self.claimed=True;return {1:[b'']}
  self.complete=True;self.daily=12;self.credits+=100;self.wins+=1
  native_nodes=decode(self.initial()[35][0])[2]
  update=field(1,ID)+b''.join(field(3,field(1,first(decode(node),1,b''))+field(2,5)) for node in native_nodes)+field(4,self.wins)
  self._last_rpc_updates=[field(2,'CHALLENGEUPDATE')+field(3,field(1,self.daily_row()))]
  return {2:[field(1,field(1,field(1,1)+field(2,100)))],4:[update]}

class SmartWarReceiptTests(unittest.TestCase):
 def test_status_and_opponent_updates_map_to_full_node_fields(self):
  opponent=field(1,'new-opponent');old=field(1,'node')+field(3,3)+field(6,field(1,'old-opponent'))
  initial={35:[field(1,'war')+field(2,old)]}
  local.merge_war_status(initial,[field(1,'war')+field(3,field(1,'node')+field(2,5)+field(3,opponent))])
  node=decode(first(decode(initial[35][0]),2,b''))
  self.assertEqual(first(node,3),5);self.assertEqual(first(node,6),opponent)
  self.assertNotIn(2,node)
 def test_real_daily_war_reset_sim_and_reward_claim_use_two_snapshots(self):
  session=WarSession()
  with patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='native-war-fixture'),patch.dict(free_rewards.CATALOGUE,{'energy':[]}),patch('quest_history.record_claims',return_value=0):
   _,result=smart.run(session,dict(steps=['dailies'],crystalLimit=0,autoEnergyRefills=False,autoResources=False),lambda _:None)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.calls,['GetInitialData','ResetWar','RedeemGrindTicketsMulti','ClaimChallenge','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertTrue(session.claimed)
  rows=result['details']['Daily objectives first']['results']
  self.assertTrue(any(r.get('activity')=='Sim Galactic War' and r.get('status')=='completed' for r in rows),rows)
  quote=war.war_quotes(session._initial,NOW)[0]
  self.assertEqual((quote['battlesCompleted'],quote['chestsClaimed']),(12,12))

if __name__=='__main__':unittest.main()
