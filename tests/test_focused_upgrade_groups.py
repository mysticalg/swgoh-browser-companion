"""Focused replanning keeps current targets without rebuilding earlier groups."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import objectives,journeys

def quest(id,category,description):
 return dict(id=id,category=category,description=description,claimed=False,ready=False,tasks=[])

class FocusedUpgradeGroupTests(unittest.TestCase):
 def setUp(self):
  self.profile=dict(serverTime=1797200000,level=85,roster=[dict(definition='VADER',level=1),dict(definition='MAUL',level=5)])
  self.pending=[quest('daily-lesson','daily','Train Vader to Level 7'),quest('daily-other','daily','Get Vader to Gear III'),
                quest('journey-lesson','journey','Train Maul to Level 10'),quest('journey-other','journey','Get Maul to Gear IV'),
                quest('episode','episode','Upgrade a unit'),quest('other','feats','Upgrade a unit'),
                quest('achievement','achievements','Upgrade a unit'),quest('guide','journey-guide','Upgrade a unit'),
                quest('unclassified','unknown','Upgrade a unit')]
  self.targets={'daily-lesson':dict(base='VADER',kind='level',target=7),
                'journey-lesson':dict(base='MAUL',kind='level',target=10)}
  self.calls=[];self.initial={'revision':1}
  for context in (patch.object(objectives,'overview',side_effect=lambda *_a,**_k:copy.deepcopy(self.pending)),
                  patch.object(objectives,'upgrade_targets',side_effect=self.upgrade_targets),
                  patch.object(journeys,'prerequisite_targets',side_effect=lambda initial,profile:[dict(base='VADER',kind='gear',target=initial['revision'])])):
   context.start();self.addCleanup(context.stop)
 def upgrade_targets(self,initial,profile,quest_ids,include_journeys=False):
  self.calls.append(set(quest_ids))
  return [copy.deepcopy(self.targets[id]) if id in self.targets else dict(base=id,kind='gear',target=initial['revision']) for id in sorted(quest_ids)]
 def test_every_full_iterator_label_has_identical_focused_targets(self):
  groups=list(objectives.upgrade_groups(self.initial,self.profile))
  self.assertEqual(len(groups),10)
  for label,targets in groups:
   with self.subTest(label=label):self.assertEqual(objectives.upgrade_group(self.initial,self.profile,label),targets)
 def test_late_group_does_not_compute_targets_for_prior_categories(self):
  targets=objectives.upgrade_group(self.initial,self.profile,'Achievements')
  self.assertEqual(targets,[dict(base='achievement',kind='gear',target=1)])
  self.assertEqual(self.calls,[{'achievement'}])
 def test_category_focus_keeps_short_training_lesson_out_of_merged_targets(self):
  targets=objectives.upgrade_group(self.initial,self.profile,'Journey quests')
  self.assertEqual(targets,[dict(base='journey-other',kind='gear',target=1)])
  self.assertEqual(self.calls,[{'journey-lesson'},{'journey-other'}])
 def test_exact_lesson_focus_does_not_plan_other_lessons(self):
  self.pending.append(quest('later-lesson','daily','Train Maul to Level 50'))
  self.targets['later-lesson']=dict(base='MAUL',kind='level',target=50)
  label='Daily quests · Train Vader to Level 7 [daily-lesson]'
  self.assertEqual(objectives.upgrade_group(self.initial,self.profile,label),[dict(base='VADER',kind='level',target=7)])
  self.assertEqual(self.calls,[{'daily-lesson'}])
 def test_each_focus_recomputation_observes_updated_state_and_finished_lesson(self):
  self.assertEqual(objectives.upgrade_group(self.initial,self.profile,'Achievements')[0]['target'],1)
  self.initial['revision']=2
  self.assertEqual(objectives.upgrade_group(self.initial,self.profile,'Achievements')[0]['target'],2)
  label='Daily quests · Train Vader to Level 7 [daily-lesson]'
  self.profile['roster'][0]['level']=7
  self.assertEqual(objectives.upgrade_group(self.initial,self.profile,label),[])
  for row in self.pending:
   if row['id']=='achievement':row['ready']=True
  self.assertEqual(objectives.upgrade_group(self.initial,self.profile,'Achievements'),[])
 def test_current_journey_focus_uses_current_prerequisites_without_building_quest_groups(self):
  with patch.object(objectives,'overview',side_effect=AssertionError('Unrelated quest overview')):
   self.assertEqual(objectives.upgrade_group(self.initial,self.profile,'Current Journey tier prerequisites'),[dict(base='VADER',kind='gear',target=1)])
  self.assertEqual(self.calls,[])

if __name__=='__main__':unittest.main()
