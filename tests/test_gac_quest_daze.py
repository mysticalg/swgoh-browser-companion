import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import grand_arena as ga,grand_arena_quests as quests
from protocol import decode,first,text

class DazeTests(unittest.TestCase):
 def row(self):
  description='Daze enemies 20 times in Grand Arena'
  return dict(id='Achievement_TacticalGenius_8',description=description,current=0,target=20,remaining=20,gacRequirement=quests.requirement(description,{'AMILYNHOLDO'}))
 def match(self):
  return dict(mapId='map',defenses=[{}],usedUnitIds=[],frozenRoster=[dict(id='holdo',definition='AMILYNHOLDO:SEVEN_STAR',level=85,gear=13,skills={'specialskill_AMILYNHOLDO01':7})])
 def test_daze_selects_its_frozen_native_skill_and_reports_only_its_own_tag(self):
  row=self.row();self.assertEqual(row['gacRequirement']['effect'],'featcounter_daze_debuff')
  self.assertEqual(row['gacRequirement']['effectKind'],'effect-attempt')
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='5v5')}}):plan,reason=quests.select_squad(self.match(),[row])
  self.assertIsNone(reason);self.assertEqual(plan['units'][0]['base'],'AMILYNHOLDO')
  stats=decode(quests.criteria([row],plan['squad'],plan['maxSize']))
  self.assertEqual([(text(decode(r),1),first(decode(r),2)) for r in stats[3]],[('featcounter_daze_debuff',10)])
  self.assertEqual(first(stats,10),5)
 def test_missing_skill_or_round_consumption_blocks_daze_plan(self):
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='5v5')}}):
   match=self.match();match['usedUnitIds']=['holdo'];self.assertIsNone(quests.select_squad(match,[self.row()])[0])
   match=self.match();match['frozenRoster'][0]['skills']={};self.assertIsNone(quests.select_squad(match,[self.row()])[0])
 def test_daze_does_not_map_stun_or_other_modes(self):
  self.assertNotEqual(quests.requirement('Stun enemies 20 times in Grand Arena',set())['effect'],'featcounter_daze_debuff')
  self.assertIsNone(quests.requirement('Daze enemies 20 times in Squad Arena',set()))

if __name__=='__main__':unittest.main()
