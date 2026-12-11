import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import objectives,upgrades,traincraft
from protocol import field,decode,first,text

META={
 'early':dict(type=3,nameKey='Journey lesson',descKey='Train Luke Skywalker (Farmboy) to level 4',task=[]),
 'late':dict(type=3,nameKey='Later investment',descKey='Train Luke Skywalker (Farmboy) to level 85',task=[]),
}
QUESTS=[field(1,'early')+field(3,1),field(1,'late')+field(3,1)]
def native_unit(level=1,xp=0):return field(1,'luke')+field(2,'LUKESKYWALKER:THREE_STAR')+field(8,3)+field(9,level)+field(10,xp)

class QuestUpgradePriorityTests(unittest.TestCase):
 def test_same_category_training_lessons_keep_their_own_targets(self):
  initial={21:QUESTS};profile=dict(serverTime=1,level=85,roster=[dict(definition='LUKESKYWALKER',level=1)])
  with self.contexts(),patch.dict(objectives.CATEGORIES,{'late':dict(category='journey')}):
   groups=[(label,rows) for label,rows in objectives.upgrade_groups(initial,profile) if rows]
  self.assertEqual([rows[0]['target'] for _,rows in groups],[4,85])
  self.assertIn('[early]',groups[0][0]);self.assertIn('[late]',groups[1][0])
 def test_native_early_training_targets_use_exact_unit_links(self):
  ids=['Combat_Jedi_Healing','Combat_Supressive_Fire'];raw=[]
  for id in ids:
   raw.append(field(1,id)+field(3,1))
   raw.extend(field(1,t['id'])+field(3,1) for t in objectives.DATA[id]['task'])
  profile=dict(serverTime=1,level=29,roster=[dict(definition='AHSOKATANO',level=2),dict(definition='ANAKINKNIGHT',level=5)])
  groups=[(label,rows) for label,rows in objectives.upgrade_groups({21:raw},profile) if rows]
  self.assertEqual([(rows[0]['base'],rows[0]['target']) for _,rows in groups],[('ANAKINKNIGHT',9),('AHSOKATANO',7)])
 def contexts(self):
  from contextlib import ExitStack
  stack=ExitStack()
  stack.enter_context(patch.dict(objectives.DATA,META))
  stack.enter_context(patch.dict(objectives.CATEGORIES,{'early':dict(category='journey'),'late':dict(category='journey-guide')}))
  stack.enter_context(patch.object(objectives,'localize',side_effect=lambda key:key))
  stack.enter_context(patch('journeys.prerequisite_targets',return_value=[]))
  return stack
 def test_full_dependency_plan_is_retained_but_groups_do_not_merge_early_and_late_targets(self):
  initial={21:QUESTS};profile=dict(serverTime=1,roster=[])
  with self.contexts():
   all_targets=objectives.upgrade_targets(initial,profile)
   groups=list(objectives.upgrade_groups(initial,profile))
  self.assertEqual(all_targets[0]['target'],85)
  self.assertEqual([(label,rows[0]['target']) for label,rows in groups if rows],[('Journey quests',4),('Journey Guide prerequisites',85)])
 def test_one_upgrade_wave_completes_small_lesson_then_returns_without_late_training(self):
  class Session:
   def __init__(self):
    self.level=1;self.xp=0;self.credits=50000;self.droids=1000;self.calls=[];self.snapshot()
   def snapshot(self):self._initial={21:QUESTS,5:[field(1,native_unit(self.level,self.xp))+field(5,field(1,'xp-mat-one-star')+field(2,self.droids))]}
   def account(self):return dict(level=85,serverTime=1,roster=[dict(definition='LUKESKYWALKER',level=self.level)],currencies=[dict(type=1,quantity=self.credits),dict(type=2,quantity=39)])
   def rpc(self,service,method,payload):
    self.calls.append((service,method))
    self.assert_method=(service,method)==('UnitRpc','TrainUnit')
    consumed=[decode(raw) for raw in decode(payload).get(3,[])]
    for item in consumed:
     material=traincraft.DATA['trainingMaterials'][text(item,1)];count=first(item,2)
     self.xp+=material['xp']*count;self.droids-=count
     self.credits-=int(__import__('math').ceil(traincraft.f32(traincraft.f32(material['xp'])*traincraft.DATA['trainingMultipliers']['character'])))*count
    table=traincraft.DATA['xpTables'][traincraft.DATA['unitXpTables']['LUKESKYWALKER']]
    self.level=max(int(index)+1 for index,xp in table.items() if xp<=self.xp);self.snapshot();return {}
  session=Session()
  with self.contexts(),patch.object(upgrades,'finish_snapshot',side_effect=lambda s,p:p):
   _,result=upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=10000),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertTrue(result['focus'].startswith('Journey quests · Train'))
  self.assertEqual(session.calls,[('UnitRpc','TrainUnit')]);self.assertEqual(session.level,4)
  self.assertEqual(result['creditsSpent'],428);self.assertEqual(session.droids,996)
 def test_satisfied_quests_do_not_hold_up_later_groups(self):
  initial={21:[field(1,'early')+field(2,1)+field(3,1),QUESTS[1]]};profile=dict(serverTime=1,roster=[])
  with self.contexts():
   groups=list(objectives.upgrade_groups(initial,profile))
  self.assertFalse(any(label=='Journey quests' for label,_ in groups))
  self.assertEqual(next(rows for label,rows in groups if label=='Journey Guide prerequisites')[0]['target'],85)

if __name__=='__main__':unittest.main()
