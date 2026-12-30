import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import modfarm as mods
from protocol import field,decode,first

NODE='C01MB:M01:N01:5:Mi08'
DEFINITION=next(id for id,row in mods.DATA['definitions'].items() if row['setId']=='4' and row['rarity']==5)
class Session:
 def __init__(self,energy=144,tickets=100,wrong=False,drops=1):self.energy=energy;self.tickets=tickets;self.crystals=200;self.owned=[];self.calls=[];self.wrong=wrong;self.drops=drops;self.update()
 def update(self):
  identifier=field(1,'C01MB')+field(2,'M01')+field(3,'N01')+field(4,5)+field(5,'Mi08')
  self._initial={62:[field(1,identifier)+field(2,7)],5:[b''.join(field(13,m) for m in self.owned)]}
 def account(self):return dict(serverTime=1,roster=[],energy=[dict(type=6,current=self.energy,maximum=144)],currencies=[dict(type=15,quantity=self.tickets),dict(type=2,quantity=self.crystals)])
 def rpc(self,service,method,payload):
  p=decode(payload);self.calls.append(method)
  if method=='RefreshEnergy':assert first(p,1)==6;self.crystals-=50;self.energy+=120;self.update();return {}
  assert (service,method)==('BattleRpc','RedeemGrindTicketsMulti')
  count=first(decode(first(p,1)),2);self.energy-=count*10;self.tickets-=count;new=[]
  for _ in range(count*self.drops):
   m=field(1,'mod'+str(len(self.owned)))+field(2,'unknown' if self.wrong else DEFINITION)+field(4,1)+field(5,1);self.owned.append(m);new.append(m)
  self.update();return {2:[field(1,b''.join(field(16,m) for m in new))]}

class ModFarmingTests(unittest.TestCase):
 def test_available_mod_energy_is_used_and_received_five_dot_mods_are_counted(self):
  s=Session();_,r=mods.run(s,dict(crystalLimit=0),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual((r['sims'],s.energy,r['crystalsSpent']),(14,4,0));self.assertEqual(sum(x['quantity'] for x in r['rewards'] if x['category']=='Mods'),14);self.assertNotIn('RefreshEnergy',s.calls)
 def test_refill_uses_only_remaining_mod_crystal_allowance(self):
  for budget,expected in [(0,0),(49,0),(50,5)]:
   s=Session(energy=4);_,r=mods.run(s,dict(crystalLimit=budget,maxSims=5),lambda _:None)
   self.assertEqual(r['sims'],expected);self.assertLessEqual(r['crystalsSpent'],budget);self.assertIsNone(r['error'])
 def test_no_tickets_does_not_spend_energy_or_buy_refills(self):
  s=Session(energy=4,tickets=0);_,r=mods.run(s,dict(crystalLimit=100),lambda _:None)
  self.assertEqual(s.calls,[]);self.assertEqual(r['sims'],0);self.assertIn('No SIM tickets',r['reason'])
 def test_first_sim_drop_mismatch_stops_before_larger_batches(self):
  s=Session(wrong=True);_,r=mods.run(s,dict(crystalLimit=100),lambda _:None)
  self.assertEqual(r['sims'],1);self.assertEqual(len(s.owned),1);self.assertIn('did not match',r['error'])
 def test_double_drop_receipt_and_held_instances_are_verified_exactly(self):
  s=Session(drops=2);_,r=mods.run(s,dict(crystalLimit=0,maxSims=3),lambda _:None)
  self.assertIsNone(r['error'],r);self.assertEqual(r['sims'],3);self.assertEqual(len(s.owned),6)
  self.assertEqual(sum(x['quantity'] for x in r['rewards'] if x['category']=='Mods'),6)
 def test_extra_mod_without_matching_receipt_is_rejected(self):
  class IncompleteReceipt(Session):
   def rpc(self,service,method,payload):
    result=super().rpc(service,method,payload)
    credit=decode(first(decode(result[2][0]),1,b''));credit[16]=credit[16][:-1]
    from smart_snapshot import encode
    result[2]=[field(1,encode(credit))];return result
  s=IncompleteReceipt(drops=2);_,r=mods.run(s,dict(crystalLimit=0,maxSims=3),lambda _:None)
  self.assertIn('did not match',r['error']);self.assertEqual(r['sims'],1)
 def test_next_batch_accounts_for_verified_bonus_drop_rate_in_storage_reserve(self):
  s=Session(drops=2)
  with patch.object(mods.inbox,'farm_capacity',side_effect=lambda *a:(max(0,6-len(s.owned)),None if len(s.owned)<6 else 'Storage reserve')):
   _,r=mods.run(s,dict(crystalLimit=0,maxSims=10),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(r['sims'],3);self.assertEqual(len(s.owned),6)
 def test_no_cleared_verified_mod_node_is_explained_without_calls(self):
  s=Session();s._initial[62]=[];_,r=mods.run(s,{},lambda _:None)
  self.assertEqual(s.calls,[]);self.assertIn('No verified cleared',r['reason'])
 def test_invalid_payloads_are_rejected(self):
  for p in [dict(crystalLimit=True),dict(maxSims=0),dict(nodeId=NODE)]:
   with self.assertRaises(ValueError):mods.run(None,p,lambda _:None)
 def test_mod_step_runs_with_general_farming_disabled_and_uses_shared_allowance(self):
  import smart
  s=Session();value=(s.account(),dict(results=[],sims=0,crystalsSpent=0))
  with patch.object(smart.modfarm,'run',return_value=value) as farm:
   _,r=smart.run(s,dict(steps=['mods'],galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,eventsRoutine=False,autoFarming=False,crystalLimit=50),lambda _:None)
  self.assertIsNone(r['error']);farm.assert_called_once();self.assertEqual(farm.call_args.args[1]['crystalLimit'],50)
 def test_datacron_work_is_separate_from_mod_reward_definitions(self):
  self.assertEqual(len(mods.DATA['nodes']),8);self.assertTrue(all(r['rarity']==5 for r in mods.DATA['nodes'].values()));self.assertEqual(mods.DATA['nodes'][NODE]['setId'],'4')

if __name__=='__main__':unittest.main()
