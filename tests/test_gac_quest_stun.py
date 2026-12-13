import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import grand_arena as ga,grand_arena_quests as quests
from protocol import decode,first,text

class StunTests(unittest.TestCase):
 def row(self):
  description='Stun enemies 20 times in Grand Arena'
  return dict(id='Achievement_TacticalGenius_4',description=description,current=0,target=20,remaining=20,gacRequirement=quests.requirement(description,{'CADBANE'}))
 def match(self):
  return dict(mapId='map',defenses=[{}],usedUnitIds=[],frozenRoster=[dict(id='cad',definition='CADBANE:SEVEN_STAR',level=85,gear=13,skills={'specialskill_CADBANE01':7})])
 def test_native_stun_uses_paralysis_tag_and_its_locked_provider(self):
  row=self.row();self.assertEqual(row['gacRequirement']['effect'],'featcounter_paralysis_debuff')
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3')}}):plan,reason=quests.select_squad(self.match(),[row])
  self.assertIsNone(reason);self.assertEqual(plan['units'][0]['base'],'CADBANE')
  stats=decode(quests.criteria([row],plan['squad'],plan['maxSize']))
  self.assertEqual([(text(decode(r),1),first(decode(r),2)) for r in stats[3]],[('featcounter_paralysis_debuff',10)])
 def test_missing_or_used_locked_skill_does_not_start_a_stun_plan(self):
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3')}}):
   match=self.match();match['usedUnitIds']=['cad'];self.assertIsNone(quests.select_squad(match,[self.row()])[0])
   match=self.match();match['frozenRoster'][0]['skills']={};self.assertIsNone(quests.select_squad(match,[self.row()])[0])
 def test_other_modes_and_remove_turn_meter_are_not_aliased_to_stun(self):
  self.assertIsNone(quests.requirement('Stun enemies 20 times in Squad Arena',set()))
  self.assertIsNone(quests.requirement('Remove Turn Meter 15 times in Grand Arena',set()))

if __name__=='__main__':unittest.main()
