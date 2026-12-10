import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import modquests,objective_resources
class ModQuestTests(unittest.TestCase):
 def test_completed_slicing_task_waits_for_claim_instead_of_slicing_again(self):
  q=dict(id='q',claimed=False,ready=False,description='Slice a Rarity 5 Tier D mod to Tier C',tasks=[dict(id='task',current=1,target=1,claimed=False)])
  with patch.object(modquests.objectives,'overview',return_value=[q]):self.assertEqual(modquests.plans({5:[b'']},dict(serverTime=1)),[])
 def test_mod_credit_farming_only_exists_for_a_real_slice_credit_shortfall(self):
  p=dict(serverTime=1,currencies=[dict(type=1,quantity=7000)])
  node=dict(id='modcredit',energyType=6,cost=16,blocked=None)
  with patch.object(objective_resources,'needs',return_value={}),patch.object(objective_resources.farming,'nodes',return_value=[node]),patch.dict(objective_resources.MOD_CREDITS,{'modcredit':7500}),patch.object(modquests,'credit_reserve',return_value=36000):
   rows=objective_resources.farm_targets({5:[b'']},p,None)
   self.assertEqual(rows[0]['creditShortfall'],29000);self.assertEqual(rows[0]['creditPerSim'],7500)
   p['currencies'][0]['quantity']=36000
   self.assertEqual(objective_resources.farm_targets({5:[b'']},p,None),[])
 def test_mod_material_names_match_mod_energy_drops(self):
  id='MOD_SLICING_SALVAGE_TIER05_02';node='C01MB:M02:N01:5:Mi01'
  initial={5:[b'']};p=dict(serverTime=1)
  with patch.object(objective_resources,'needs',return_value={id:20}),patch.object(objective_resources.farming,'nodes',return_value=[dict(id=node,energyType=6,cost=10,blocked=None)]):
   rows=objective_resources.farm_targets(initial,p,None)
  self.assertEqual(len(rows),1);self.assertEqual(rows[0]['energyType'],6)
 def test_slicing_prerequisite_materials_are_derived_from_native_recipe(self):
  definition=next(k for k,v in modquests.DATA.items() if v['rarity']==5 and '2' in v['tiers'])
  speed=field(12,field(2,field(3,5)+field(6,5*10**8)))
  initial={5:[field(13,field(1,'mod')+field(2,definition)+field(4,15)+field(5,2)+speed)]}
  q=dict(id='q',claimed=False,ready=False,description='Slice a Rarity 5 Tier D mod to Tier C')
  with patch.object(modquests.objectives,'overview',return_value=[q]):
   plans=modquests.plans(initial,dict(serverTime=1));self.assertEqual(plans[0]['target'],3);self.assertTrue(modquests.needs(initial,dict(serverTime=1)))
  initial[5]=[field(13,field(1,'mod')+field(2,definition)+field(4,15)+field(5,2)+field(11,1)+speed)]
  with patch.object(modquests.objectives,'overview',return_value=[q]):self.assertTrue(modquests.plans(initial,dict(serverTime=1))[0]['blocked'])
 def test_fleet_rejection_does_not_prevent_mod_farming_and_drops_survive(self):
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1,energy=[dict(type=3,current=100),dict(type=6,current=100)],currencies=[])
  s=Session();rows=[dict(id='fleet',energyType=3,cost=10,name='fleet',economicPriority=0,dependencyDropCoverage=1),dict(id='mod',energyType=6,cost=10,name='mod',economicPriority=1,dependencyDropCoverage=1)];calls=[]
  def farm(session,payload,*a,**kw):
   calls.append(payload['nodeId']);return s.account(),dict(results=[],sims=0,spent=0,error='Farming rejected by the server (code 40).' if payload['nodeId']=='fleet' else None,rewards=[dict(category='Materials',id='mat',name='mat',quantity=2)] if payload['nodeId']=='mod' else [])
  with patch.object(objective_resources,'farm_targets',return_value=rows),patch.object(objective_resources.farming,'run',side_effect=farm),patch.object(objective_resources,'energy_plan',return_value=[]):_,r=objective_resources.farm(s,None,0,lambda _:None)
  self.assertEqual(calls,['fleet','mod']);self.assertIsNone(r['error']);self.assertEqual(r['rewards'][0]['quantity'],2)
if __name__=='__main__':unittest.main()
