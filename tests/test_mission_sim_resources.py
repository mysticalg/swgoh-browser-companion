import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parents[1]/'helper')]
from test_commerce import FarmSession,fake_nodes,KEY
from protocol import field
import farming

class BonusSession(FarmSession):
 def __init__(self,receipt=True,malformed=False,crystal_debit=0):
  super().__init__();self.profile['energy'][0]['current']=6;self.receipt=receipt;self.malformed=malformed;self.crystal_debit=crystal_debit
 def rpc(self,service,method,payload):
  response=super().rpc(service,method,payload)
  if method!='RedeemGrindTicketsMulti':return response
  self.profile['energy'][0]['current']+=50;self.profile['currencies'][0]['quantity']-=self.crystal_debit
  return {2:[field(1,field(15,field(1,1)+field(2,'bad' if self.malformed else 50)))]} if self.receipt else {}

class MissionSimResourceTests(unittest.TestCase):
 def run_sim(self,session,**payload):
  with patch.object(farming,'nodes',fake_nodes),patch.dict(farming.MISSIONS,{KEY:dict(cap='',cooldown='')}):
   return farming.run(session,dict(nodeId=KEY,maxSims=1,**payload),lambda _:None)
 def test_generic_farming_caps_batch_by_sim_ticket_balance(self):
  session=FarmSession();session.profile['energy'][0]['current']=120;session.profile['currencies'][1]['quantity']=2
  with patch.object(farming,'nodes',fake_nodes),patch.dict(farming.MISSIONS,{KEY:dict(cap='',cooldown='')}):
   profile,result=farming.run(session,dict(nodeId=KEY,maxSims=40,crystalLimit=300),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['sims'],2);self.assertEqual(session.calls,['RedeemGrindTicketsMulti']);self.assertEqual(farming.energy(profile,1),108)
  self.assertIn('No SIM tickets',result['reason'])
 def test_no_ticket_never_buys_an_energy_refill(self):
  session=FarmSession();session.profile['currencies'][1]['quantity']=0
  _,result=self.run_sim(session,crystalLimit=300)
  self.assertEqual(session.calls,[]);self.assertEqual(result['spent'],0);self.assertEqual(result['refills'],0)
 def test_receipted_levelup_energy_is_reconciled_for_generic_quest_sims(self):
  session=BonusSession();profile,result=self.run_sim(session)
  self.assertIsNone(result['error'],result);self.assertEqual(result['sims'],1);self.assertEqual(farming.energy(profile,1),50)
  self.assertEqual(result['results'][0]['energyBonus'],50)
 def test_unreceipted_energy_increase_stops_without_retry(self):
  session=BonusSession(receipt=False);_,result=self.run_sim(session)
  self.assertEqual(session.calls,['RedeemGrindTicketsMulti']);self.assertEqual(result['sims'],0);self.assertIn('Energy use could not be confirmed',result['error'])
 def test_malformed_energy_bonus_is_not_treated_as_a_verified_sim(self):
  session=BonusSession(malformed=True);_,result=self.run_sim(session)
  self.assertEqual(len(session.calls),1);self.assertEqual(result['sims'],0);self.assertIsNotNone(result['error'])
 def test_unexpected_crystal_debit_is_reported_and_stops_without_retry(self):
  session=BonusSession(crystal_debit=1);_,result=self.run_sim(session)
  self.assertEqual(len(session.calls),1);self.assertEqual(result['spent'],1);self.assertIn('crystals unexpectedly',result['error'])

if __name__=='__main__':unittest.main()
