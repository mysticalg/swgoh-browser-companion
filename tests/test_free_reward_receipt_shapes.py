"""Native claim response envelopes, including the live bonus-energy failure."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from snapshot_native_fixture import NativeFixture,NOW
from protocol import field,first,decode
from rewards import RewardTotals
import free_rewards,smart,account_updates

def delta(quantity):return field(1,field(1,field(1,1)+field(2,quantity)))

class EnergyFixture(NativeFixture):
 def __init__(self):super().__init__();self.claimed_energy=False;self.level=46
 def player(self):
  return field(1,1)+super().player()+(field(34,field(1,1)+field(2,NOW)) if self.claimed_energy else b'')
 def rpc(self,service,method,payload=b''):
  if (service,method)!=('PlayerRpc','ClaimEnergyReward'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  if self.claimed_energy:raise AssertionError('Bonus energy must not be claimed twice')
  self.claimed_energy=True;self.stored[1]+=45
  return {1:[self.player()]}

class ClaimReplyShapeTests(unittest.TestCase):
 def test_energy_reply_player_scalar_is_not_interpreted_as_inventory(self):
  reply={1:[field(1,1)+field(3,46)+field(4,field(1,1)+field(3,100))]}
  with self.assertRaises(TypeError):RewardTotals().receive(reply)
  totals=RewardTotals();totals.receive(free_rewards.reward_inventory_reply('PlayerRpc','ClaimEnergyReward',reply))
  self.assertEqual(totals.snapshot()['rewards'],[]);self.assertEqual(totals.receipts,1)
 def test_calendar_levelup_and_war_chest_use_their_native_delta_tags(self):
  totals=RewardTotals();totals.receive(free_rewards.reward_inventory_reply('PlayerRpc','ClaimDailyReward',{1:[delta(10)],2:[field(1,1)+field(3,46)],3:[delta(20)]}))
  self.assertEqual(totals.snapshot()['rewards'][0]['quantity'],30)
  totals=RewardTotals();totals.receive(free_rewards.reward_inventory_reply('BattleRpc','ClaimWarChest',{2:[delta(40)],3:[field(1,1)+field(3,46)],4:[field(1,'war')]}))
  self.assertEqual(totals.snapshot()['rewards'][0]['quantity'],40)
 def test_smart_daily_first_claims_bonus_energy_and_continues_with_exactly_two_snapshots(self):
  session=EnergyFixture();definition=dict(energyType=1,instance=[dict(type=1,start=0,duration=24,amount=45)])
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='energy-native-reply-fixture'),patch.dict(free_rewards.CATALOGUE,{'energy':[definition]}),patch.object(smart.activities,'run_resource_dailies',wraps=smart.activities.run_resource_dailies) as continued:
   profile,result=smart.run(session,dict(steps=['dailies'],crystalLimit=0,autoUpgrades=False,autoResources=False,autoFarming=False),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls.count('ClaimEnergyReward'),1);self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertEqual(result['snapshotStats']['fallbacks'],0);self.assertEqual(session.stored[1],145)
  claims=result['details']['Daily objectives first']['results'];self.assertTrue(any(row.get('category')=='Bonus energy' and row['status']=='claimed' for row in claims));continued.assert_called_once()
 def test_unreadable_inventory_reply_retains_safe_request_phase_without_replaying(self):
  class Fixture:
   def __init__(self):self._initial={20:[field(9,'calendar')+field(7,b'')]};self.calls=0
   def account(self):return dict(serverTime=100,freeClaims=free_rewards.public_plan(self._initial,100))
   def rpc(self,*args):self.calls+=1;self._initial={};return {1:[field(1,1)]}
  session=Fixture();_,result=free_rewards.claim_all_free(session)
  self.assertEqual(session.calls,1);self.assertTrue(result['error']);self.assertEqual(result['results'][0]['status'],'unverified')
  self.assertEqual({key:result['results'][0][key] for key in ('request','requestPhase','errorType')},dict(request='PlayerRpc.ClaimDailyReward',requestPhase='reply-processing',errorType='TypeError'))

if __name__=='__main__':unittest.main()
