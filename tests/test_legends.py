import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import legends,smart
from protocol import field
class LegendTests(unittest.TestCase):
 def test_journey_guide_goals_have_named_units_and_real_thresholds(self):
  self.assertEqual(len(legends.GOALS),11)
  luke=next(g for g in legends.GOALS if g['id']=='GRANDMASTERLUKE');ben=next(r for r in luke['requirements'] if r['base']=='OLDBENKENOBI')
  self.assertEqual(ben['kind'],'relic');self.assertEqual(ben['target'],5)
 def test_requirement_progress_and_shard_farming_priority(self):
  profile=dict(roster=[dict(definition='OLDBENKENOBI',stars=7,relic=5)],serverTime=1)
  node=dict(id='node',cost=12,energyType=1,name='test',blocked=None)
  with patch.object(legends.farming,'nodes',return_value=[node]),patch.dict(legends.farming.DROPS,{'node':['Rey (Jedi Training)']}):
   goals=legends.plans({},profile);goal=next(g for g in goals if g['id']=='GRANDMASTERLUKE');self.assertTrue(next(r for r in goal['requirements'] if r['base']=='OLDBENKENOBI')['met'])
   _,priorities=legends.priorities({},profile,'GRANDMASTERLUKE');self.assertTrue(any(n['base']=='REYJEDITRAINING' for n in priorities))
 def test_owned_legend_is_not_farmed_again(self):
  with patch.object(legends.farming,'nodes',return_value=[]):
   goal,priorities=legends.priorities({},dict(roster=[dict(definition='GRANDMASTERLUKE')]),'GRANDMASTERLUKE')
  self.assertTrue(goal['unlocked']);self.assertEqual(priorities,[])
 def test_unknown_goal_rejected_before_mutations(self):
  with self.assertRaises(ValueError):smart.run(None,dict(legendGoal='unknown'),lambda _:None)

if __name__=='__main__':unittest.main()
