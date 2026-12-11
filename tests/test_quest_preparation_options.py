import sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questcomplete as quests
import scavenger
from protocol import field

class Session:
 def __init__(self):self._initial={};self.credits=100;self.crystals=300
 def account(self):return dict(serverTime=1,level=85,roster=[],currencies=[dict(type=1,quantity=self.credits),dict(type=2,quantity=self.crystals)])

class QuestPreparationOptionsTests(unittest.TestCase):
 def mocks(self,session):
  stack=ExitStack();empty=lambda *a,**k:(session.account(),dict(results=[]))
  for module,name in ((quests.objectives,'run'),(quests.questcombat,'run'),(quests.smart,'run'),(quests.fleet,'quest_upgrades')):
   stack.enter_context(patch.object(module,name,side_effect=empty))
  stack.enter_context(patch.object(quests.objectives,'overview',return_value=[]))
  stack.enter_context(patch.object(quests.objectives,'unlock_targets',return_value=set()))
  stack.enter_context(patch.object(quests.unlocks,'unlock_quote',return_value=dict(units=[])))
  stack.enter_context(patch.object(quests.modquests,'credit_reserve',return_value=0))
  return stack
 def test_owned_upgrades_remain_enabled_after_ready_battles_without_resource_preparation(self):
  s=Session();order=[]
  def upgrade(*args):order.append('upgrade');s.credits-=10;return s.account(),dict(results=[],creditsSpent=10)
  def mods(*args):order.append('mods');s.credits-=5;return s.account(),dict(results=[],creditsSpent=5)
  with self.mocks(s) as stack:
   stack.enter_context(patch.object(quests.questcombat,'run',side_effect=lambda *a,**k:(order.append('battle') or (s.account(),dict(results=[])))))
   ups=stack.enter_context(patch.object(quests.upgrades,'run',side_effect=upgrade))
   mod=stack.enter_context(patch.object(quests.modquests,'run',side_effect=mods))
   for module,name in ((quests.objective_resources,'needs'),(quests.objective_resources,'farm'),(quests.shop,'buy'),(quests.scavenger,'run')):
    stack.enter_context(patch.object(module,name,side_effect=AssertionError('Resource preparation disabled')))
   _,result=quests.run(s,dict(prioritizeQuests=True,autoUpgrades=True,autoResources=False,autoFarming=False,creditLimit=20,maxPasses=1),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(result['creditsSpent'],15)
  self.assertEqual(order[:3],['battle','upgrade','mods'])
  self.assertEqual(ups.call_args.args[1]['creditLimit'],20);self.assertEqual(mod.call_args.args[1]['creditLimit'],10)
 def test_ready_gear_investment_runs_before_generic_upgrades_without_farming(self):
  s=Session();order=[]
  def gear(*args):
   order.append('gear');s.credits-=7;return s.account(),dict(results=[],creditsSpent=7)
  def generic(*args):
   order.append('generic');self.assertEqual(args[1]['creditLimit'],13);return s.account(),dict(results=[])
  with self.mocks(s) as stack:
   stack.enter_context(patch.object(quests.questgear,'ready_investment',return_value=True))
   call=stack.enter_context(patch.object(quests.questgear,'run_investments',side_effect=gear))
   stack.enter_context(patch.object(quests.upgrades,'run',side_effect=generic))
   stack.enter_context(patch.object(quests.objective_resources,'farm',side_effect=AssertionError('Farming disabled')))
   _,result=quests.run(s,dict(prioritizeQuests=True,autoUpgrades=True,autoResources=False,autoFarming=False,creditLimit=20,maxPasses=1),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(order,['gear','generic']);self.assertEqual(result['creditsSpent'],7)
  self.assertEqual(call.call_args.args[1]['creditLimit'],20)
 def test_farming_can_run_without_upgrades_and_keeps_crystal_cap(self):
  s=Session()
  def farm(*a,**k):s.crystals-=50;return s.account(),dict(results=[],crystalsSpent=50)
  with self.mocks(s) as stack:
   farm_call=stack.enter_context(patch.object(quests.objective_resources,'farm',side_effect=farm))
   for module,name in ((quests.upgrades,'run'),(quests.modquests,'run'),(quests.scavenger,'run'),(quests.shop,'buy')):
    stack.enter_context(patch.object(module,name,side_effect=AssertionError('Not enabled')))
   _,result=quests.run(s,dict(prioritizeQuests=True,autoUpgrades=False,autoFarming=True,autoResources=False,crystalLimit=100,maxPasses=1),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['crystalsSpent'],50)
  self.assertEqual(farm_call.call_args.args[2],100)
 def test_purchases_and_scavenger_share_explicit_credit_limit_without_upgrades(self):
  s=Session()
  def convert(*a,**k):s.credits-=5;return s.account(),dict(results=[],creditsSpent=5)
  def buy(*a,**k):s.credits-=10;return s.account(),dict(results=[],spent={1:10})
  with self.mocks(s) as stack:
   stack.enter_context(patch.object(quests.objective_resources,'needs',return_value={}))
   convert_call=stack.enter_context(patch.object(quests.scavenger,'run',side_effect=convert))
   buy_call=stack.enter_context(patch.object(quests.shop,'buy',side_effect=buy))
   stack.enter_context(patch.object(quests.upgrades,'run',side_effect=AssertionError('Upgrades disabled')))
   _,result=quests.run(s,dict(prioritizeQuests=True,autoUpgrades=False,autoFarming=False,autoResources=True,creditLimit=20,maxPasses=1),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(result['creditLimit'],20)
  self.assertEqual(convert_call.call_args.kwargs['credit_limit'],20)
  self.assertEqual(buy_call.call_args.args[1]['limits']['1'],15);self.assertEqual(result['creditsSpent'],15)
 def test_scavenger_does_not_craft_an_input_beyond_remaining_credit_allowance(self):
  s=Session();s._initial={5:[b'']}
  craft=dict(item='gear',recipe='recipe',credits=20,equipment=[],materials=[])
  with patch.object(scavenger,'craft_quote',return_value=craft),patch.object(scavenger,'quote',return_value=None):
   _,result=scavenger.run(s,{},lambda _:None,credit_limit=10)
  self.assertIsNone(result['error']);self.assertEqual(result['creditsSpent'],0)

if __name__=='__main__':unittest.main()
