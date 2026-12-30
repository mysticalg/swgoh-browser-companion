import sys,unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from gac_quest_requirements import offense_win_requirement,blocked_reason,native_effect_requirement

class GacQuestRequirementTests(unittest.TestCase):
 def row(self,owned=()):return offense_win_requirement('Win 10 battles on offense in Grand Arena with Darth Traya in your squad',set(owned),lambda name:'DARTHTRAYA' if name=='Darth Traya' else None)
 def test_missing_traya_is_distinct_from_a_missing_battle_executor(self):
  row=self.row();self.assertFalse(row['owned']);self.assertEqual(row['unitDefinition'],'DARTHTRAYA');self.assertEqual(row['wins'],10);self.assertEqual(row['side'],'offense')
  reason=blocked_reason(row);self.assertIn('Requires an unlocked Darth Traya',reason);self.assertIn('Retreats and campaign battles cannot advance',reason)
 def test_owned_character_does_not_turn_a_retreat_into_a_win(self):
  row=self.row(['DARTHTRAYA']);self.assertTrue(row['owned']);self.assertTrue(row['supported']);self.assertNotIn('unlocked',blocked_reason(row));self.assertIn('eligible tournament attack',blocked_reason(row))
 def test_real_quest_classifier_resolves_traya_without_creating_a_campaign_plan(self):
  import questcombat
  quest=dict(id='traya-gac',description='Win 10 battles on offense in Grand Arena with Darth Traya in your squad',current=0,target=10,claimed=False,ready=False,shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[quest]):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[]))
  self.assertEqual(len(rows),1);row=rows[0];self.assertEqual(row['kind'],'manual-gac');self.assertFalse(row['available']);self.assertIsNone(row['base']);self.assertEqual(row['requiredBases'],[])
  self.assertEqual(row['gacRequirement']['unitDefinition'],'DARTHTRAYA');self.assertFalse(row['gacRequirement']['owned']);self.assertIn('Requires an unlocked Darth Traya',row['reason'])
 def test_non_gac_missions_are_not_reclassified_and_unknown_units_not_guessed(self):
  self.assertIsNone(offense_win_requirement('Win 10 battles with Darth Traya in your squad',set(),lambda name:None))
  row=offense_win_requirement('Win 10 battles on offense in the Grand Arena with Unknown in your squad.',set(),lambda name:None)
  self.assertIsNone(row['unitDefinition']);self.assertIn('could not be resolved',blocked_reason(row))
 def test_native_scalar_gac_quests_use_only_admitted_battle_counters(self):
  cases={
   'Remove Turn Meter 15 times in Grand Arena':'delay',
   'Complete the battle after scoring at least 12 critical hits in Grand Arena':'critical_hits',
   'Win after scoring 4 critical hits in a row during ally turns in Grand Arena':'critical_streak',
   'Complete the battle after attacking out of turn 3 or more times in Grand Arena':'out_of_turn',
   'Win after evading 5 attacks in Grand Arena':'evasion',
   'Win after defeating 3 enemies in the same turn in Grand Arena':'multi_kill_turn',
  }
  for description,effect in cases.items():
   row=native_effect_requirement(description)
   self.assertEqual(row['nativeEffect'],effect,description);self.assertTrue(row['supported'])
 def test_revive_maps_to_native_effect_counter(self):
  row=native_effect_requirement('Revive an ally 1 time in Grand Arena')
  self.assertEqual(row['nativeEffect'],'revive');self.assertEqual(row['count'],1)

if __name__=='__main__':unittest.main()
