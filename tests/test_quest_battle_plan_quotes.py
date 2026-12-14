"""Route planning reuses quotes only within one immutable native-state call."""
import unittest
from contextlib import ExitStack
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture,NOW
import actions,questcombat as combat,farming,energy_refills
from protocol import field
from events import owned_character_cell

BASE='ANAKINKNIGHT'
UNIT=field(1,'fixture-jedi')+field(2,BASE+':SEVEN_STAR')+field(8,7)+field(9,85)+field(19,13)

class BattlePlanQuoteTests(unittest.TestCase):
 def setUp(self):
  self.session=NativeFixture();self.session._initial=self.session.initial()
  self.session._initial[5][0]+=field(1,UNIT)
  self.profile=dict(serverTime=NOW,level=85,roster=[],energy=[dict(type=1,current=0),dict(type=5,current=0)],currencies=[dict(type=2,quantity=1000)])
  self.condition=dict(kind='squad-win',base=BASE,requiredBases=[BASE],enemyMission=None)
  self.missions={};self.entries={};self.identifiers={};statuses=[]
  for campaign,mission,cost,energy_id in (('C01L','Mi01',6,'PVE'),('C01L','Mi02',8,'PVE'),('C01H','Mi01',8,'CANTINAPVE')):
   identifier=field(1,campaign)+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,mission)
   key=combat.mission_key(combat.decode(identifier));self.identifiers[key]=identifier
   self.missions[key]=dict(campaign=campaign,conditionalCost=False,cap='',cooldown='',cost=[dict(type=8,id=energy_id,minQuantity=cost,maxQuantity=cost)])
   self.entries[key]=dict(supplied=False,combat=1,requirements=[])
   statuses.append(field(1,identifier)+field(2,7))
  self.session._initial[62]=statuses
  stack=ExitStack();self.addCleanup(stack.close)
  stack.enter_context(patch.object(combat,'MISSIONS',self.missions))
  stack.enter_context(patch.object(combat,'ENTRY',self.entries))
  self.legacy=stack.enter_context(patch.object(combat,'legacy_entry',wraps=combat.legacy_entry))

 def plan(self,**kwargs):return combat.battle_plan(self.session,self.profile,self.condition,**kwargs)

 def test_funded_plan_keeps_exact_selected_route_rules_and_native_squad(self):
  with patch.object(farming,'refill_quote',side_effect=lambda initial,kind,now:dict(price=50 if kind==1 else 100)) as quotes:
   plan=self.plan(require_energy=False,refill_budget=50)
  key='C01L:M01:N01:4:Mi01'
  self.assertEqual(plan,dict(identifier=self.identifiers[key],rules=[dict(mandatoryRosterUnit=[dict(id=BASE,slot=0)]),dict(categoryId=['alignment_light'],matchType=2)],cost=6,energyType=1,id=key,squadType=2,squad=field(1,owned_character_cell(combat.decode(UNIT),0))+field(4,2)))
  self.assertEqual(quotes.call_count,2);self.assertEqual(self.legacy.call_count,2)

 def test_no_energy_skips_legacy_entry_and_does_not_quote_without_funding_mode(self):
  with patch.object(farming,'refill_quote',side_effect=AssertionError('No refill quote expected')):
   self.assertIsNone(self.plan())
  self.legacy.assert_not_called()

 def test_unavailable_quote_none_is_cached_once_per_kind_within_call(self):
  with patch.object(farming,'refill_quote',return_value=None) as quotes:
   self.assertIsNone(self.plan(require_energy=False,refill_budget=650))
  self.assertEqual(quotes.call_count,2);self.legacy.assert_not_called()

 def test_unaffordable_refills_are_rejected_before_legacy_rules(self):
  with patch.object(farming,'refill_quote',return_value=dict(price=100)) as quotes:
   self.assertIsNone(self.plan(require_energy=False,refill_budget=50))
  self.assertEqual(quotes.call_count,2);self.legacy.assert_not_called()

 def test_each_new_call_reprices_current_caps(self):
  key=farming.REFILL_CAPS[1]
  self.condition['battleCampaign']='C01L'
  self.session._initial[33]=[field(1,key)+field(3,3)+field(5,0)]
  self.profile['energy']=self.profile['energy'][:1]
  with energy_refills.policy(dict(autoEnergyRefills=True,energyRefillMax=50,cantinaRefillMax=100)):
   self.assertIsNone(self.plan(require_energy=False,refill_budget=650))
   self.session._initial[33]=[]
   self.assertIsNotNone(self.plan(require_energy=False,refill_budget=650))

 def test_policy_and_clock_changes_take_effect_on_the_next_call(self):
  key=farming.REFILL_CAPS[1]
  self.condition['battleCampaign']='C01L'
  self.session._initial[33]=[]
  with energy_refills.policy(dict(autoEnergyRefills=False)):
   self.assertIsNone(self.plan(require_energy=False,refill_budget=650))
  with energy_refills.policy(dict(autoEnergyRefills=True,energyRefillMax=50,cantinaRefillMax=100)):
   self.assertIsNotNone(self.plan(require_energy=False,refill_budget=650))
   self.session._initial[33]=[field(1,key)+field(3,3)+field(4,NOW+10)+field(5,1)]
   self.assertIsNone(self.plan(require_energy=False,refill_budget=650))
   self.profile['serverTime']=NOW+11
   self.assertIsNotNone(self.plan(require_energy=False,refill_budget=650))

if __name__=='__main__':unittest.main()
