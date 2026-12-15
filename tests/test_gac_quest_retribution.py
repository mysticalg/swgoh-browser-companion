import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import grand_arena as ga,grand_arena_quests as quests
from protocol import decode,first,text

class RetributionTests(unittest.TestCase):
 def row(self):
  description='Gain Retribution 10 times in Grand Arena'
  return dict(id='Achievement_TacticalGenius_6',description=description,current=0,target=10,remaining=10,gacRequirement=quests.requirement(description,{'GENERALKENOBI'}))
 def match(self):
  return dict(mapId='map',defenses=[{}],usedUnitIds=[],frozenRoster=[dict(id='kenobi',definition='GENERALKENOBI:SEVEN_STAR',level=85,gear=13,skills={'specialskill_GENERALKENOBI01':6}),dict(id='other',definition='HANSOLO:SEVEN_STAR',level=85,gear=13,skills={})])
 def test_exact_native_effect_tag_and_locked_skill_are_used(self):
  row=self.row();self.assertEqual(row['gacRequirement']['effect'],'featcounter_retribution')
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3')}}):
   plan,reason=quests.select_squad(self.match(),[row])
  self.assertIsNone(reason);self.assertEqual(plan['units'][0]['base'],'GENERALKENOBI')
  self.assertIn('retribution',plan['targets'][0]['gacRequirement']['effectTags']);self.assertIn('conditional',plan['targets'][0]['gacProvider']['qualification'])
  stats=decode(quests.criteria([row],plan['squad'],plan['maxSize']))
  self.assertEqual([(text(decode(r),1),first(decode(r),2)) for r in stats[3]],[('featcounter_retribution',10)])
  self.assertEqual(first(stats,10),3)
 def test_used_or_missing_locked_provider_skill_never_gets_a_plan(self):
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='5v5')}}):
   match=self.match();match['usedUnitIds']=['kenobi'];self.assertIsNone(quests.select_squad(match,[self.row()])[0])
   match=self.match();match['frozenRoster'][0]['skills']={'specialskill_GENERALKENOBI01':True};self.assertIsNone(quests.select_squad(match,[self.row()])[0])
 def test_other_effect_families_do_not_borrow_retribution(self):
  unique=quests.requirement('Gain Unique buffs 20 times in Grand Arena',set())
  self.assertTrue(unique['uniqueBuffs']);self.assertNotIn('effect',unique)
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3')}}):self.assertIsNone(quests.select_squad(self.match(),[dict(id='unique',gacRequirement=unique)])[0])
  self.assertIsNone(quests.requirement('Gain Retribution 10 times in Squad Arena',set()))

if __name__=='__main__':unittest.main()
