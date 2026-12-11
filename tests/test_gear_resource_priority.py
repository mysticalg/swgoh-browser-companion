import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import objective_resources as resources,questgear,farming,modquests

class GearResourcePriorityTests(unittest.TestCase):
 def setUp(self):
  self.initial={21:[b'quest']};self.profile=dict(serverTime=1,currencies=[],energy=[dict(type=1,current=100)])
  self.nodes=[dict(id='useful',name='Useful',cost=6,energyType=1,blocked=None),dict(id='unrelated',name='Unrelated',cost=6,energyType=1,blocked=None),dict(id='locked',name='Locked',cost=6,energyType=3,blocked='Locked')]
  self.lesson=dict(questId='tier-quest',activity='Get 5 Characters to Gear tier III',candidates=[dict(ready=False,missing=[dict(kind='equipment',id='missing',name='Needed gear',path=[])])])
 def test_actual_missing_gear_precedes_unrelated_future_dependencies(self):
  with patch.object(questgear,'input_plan',return_value=[self.lesson]),patch.object(farming,'nodes',return_value=self.nodes),patch.dict(farming.DROPS,{'useful':['Needed gear'],'unrelated':['Future item'],'locked':['Needed gear']}),patch.object(resources,'needs',side_effect=AssertionError('Do not farm a future goal before the active gear quest')):
   rows=resources.farm_targets(self.initial,self.profile,'',include_quests=True)
  self.assertEqual([r['id'] for r in rows],['useful']);self.assertEqual(rows[0]['questId'],'tier-quest');self.assertEqual(rows[0]['economicPriority'],-2)
 def test_ready_owned_upgrade_yields_before_any_more_farming(self):
  self.lesson['candidates'].append(dict(ready=True,missing=[]))
  with patch.object(questgear,'input_plan',return_value=[self.lesson]),patch.object(farming,'nodes') as nodes,patch.object(resources,'needs',side_effect=AssertionError('An owned-ready quest must yield to upgrades')):
   self.assertEqual(resources.farm_targets(self.initial,self.profile,'',include_quests=True),[])
  nodes.assert_not_called()
 def test_later_owned_ready_lesson_prevents_farming_an_earlier_blocked_lesson(self):
  ready=dict(self.lesson,candidates=[dict(ready=True,missing=[])])
  with patch.object(questgear,'input_plan',return_value=[self.lesson,ready]),patch.object(farming,'nodes') as nodes:
   self.assertEqual(resources.gear_farm_priority(self.initial,self.profile),[])
  nodes.assert_not_called()
 def test_ready_investment_obeys_remaining_credit_limit_and_wallet(self):
  lesson=dict(candidates=[dict(credits=None),dict(credits=40)])
  profile=dict(currencies=[dict(type=1,quantity=50)])
  with patch.object(questgear,'input_plan',return_value=[lesson]):
   self.assertFalse(questgear.ready_investment(self.initial,profile,39))
   self.assertTrue(questgear.ready_investment(self.initial,profile,40))
   profile['currencies'][0]['quantity']=39
   self.assertFalse(questgear.ready_investment(self.initial,profile,100))
 def test_explicit_legend_goal_keeps_its_existing_scope(self):
  with patch.object(resources,'gear_farm_priority',side_effect=AssertionError('Do not replace an explicit goal')),patch.object(resources,'needs',return_value={'future':1}),patch.object(resources,'item_name',side_effect=lambda kind,id:'Future item'),patch.object(farming,'nodes',return_value=self.nodes),patch.dict(farming.DROPS,{'useful':['Needed gear'],'unrelated':['Future item']}),patch.object(modquests,'credit_reserve',return_value=0):
   rows=resources.farm_targets(self.initial,self.profile,'selected-goal',include_quests=True)
  self.assertEqual([r['id'] for r in rows],['unrelated'])
 def test_no_eligible_gear_drop_does_not_hide_other_available_quest_resources(self):
  with patch.object(questgear,'input_plan',return_value=[self.lesson]),patch.object(resources,'needs',return_value={'future':1}),patch.object(resources,'item_name',side_effect=lambda kind,id:'Future item'),patch.object(farming,'nodes',return_value=[self.nodes[1]]),patch.dict(farming.DROPS,{'unrelated':['Future item']}),patch.object(modquests,'credit_reserve',return_value=0):
   rows=resources.farm_targets(self.initial,self.profile,'',include_quests=True)
  self.assertEqual([r['id'] for r in rows],['unrelated'])

if __name__=='__main__':unittest.main()
