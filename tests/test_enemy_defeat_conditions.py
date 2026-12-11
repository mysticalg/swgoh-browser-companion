import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questcombat as quests
import campaigns
from protocol import field

class EnemyDefeatConditionsTests(unittest.TestCase):
 def condition(self,description,owned=()):
  parent=dict(id='parent',description=description,current=0,target=1,claimed=False,ready=False,shardRequirements=[],tasks=[dict(id='task',description=description,link='CAMPAIGN?element_id=C01D',current=2,target=25,claimed=False)])
  profile=dict(serverTime=1,roster=[dict(definition=base) for base in owned])
  with patch.object(quests,'overview',return_value=[parent]):return quests.conditions({},profile)[0]
 def test_native_alignment_enemy_tasks_need_no_specific_owned_attacker(self):
  for label,category in (('Dark Side enemies','alignment_dark'),('Light Side enemies','alignment_light')):
   row=self.condition('Defeat 25 '+label)
   self.assertEqual(row['kind'],'enemy-defeat');self.assertEqual(row['enemyCategory'],category)
   self.assertEqual(row['requiredBases'],[]);self.assertEqual(row['link'],'CAMPAIGN?element_id=C01D')
   self.assertFalse(row['available']);self.assertIn('Requires an unlocked',row['reason'])
  dark=self.condition('Defeat 25 Dark Side enemies',('BADBATCHECHO',))
  self.assertTrue(dark['available'],dark);self.assertEqual((dark['playerCategory'],dark['battleCampaign']),('alignment_light','C01L'))
  light=self.condition('Defeat 25 Light Side enemies',('GREEDO',))
  self.assertTrue(light['available'],light);self.assertEqual((light['playerCategory'],light['battleCampaign']),('alignment_dark','C01D'))
 def test_native_faction_and_species_are_victim_categories(self):
  for label,category in (('Jedi','profession_jedi'),('Droids','species_droid')):
   row=self.condition('Defeat 35 '+label)
   self.assertEqual(row['enemyCategory'],category);self.assertIsNone(row['category'])
 def test_unknown_victims_are_not_guessed_from_campaign_alignment(self):
  row=self.condition('Defeat 25 Unmapped aliens')
  self.assertIsNone(row['enemyCategory']);self.assertFalse(row['available']);self.assertIn('metadata is unavailable',row['reason'])
 def test_killer_and_combined_conditions_keep_their_existing_meaning(self):
  row=self.condition('Defeat 10 enemies with Baze Malbus',('BAZEMALBUS',))
  self.assertEqual(row['kind'],'kills');self.assertEqual(row['base'],'BAZEMALBUS')
  row=self.condition('Defeat 50 Imperial Remnant with any version of The Mandalorian present',('THEMANDALORIAN',))
  self.assertEqual(row['kind'],'enemy-and-squad');self.assertEqual(row['base'],'THEMANDALORIAN')
 def test_campaign_entry_caches_native_enemy_categories(self):
  session=type('Session',(),{})()
  session._last_battle_start_data=field(1,'STORMTROOPER:SEVEN_STAR')+field(2,'JEDIKNIGHTGUARDIAN:SEVEN_STAR')
  composition=campaigns._capture_enemy_composition(session,'C01D:M01:N01:4:Mi01','C01D',field(1,field(2,'BADBATCHECHO:SEVEN_STAR')))
  self.assertIsNotNone(composition)
  self.assertIn('quest_stormtrooper',composition['categories'])
  self.assertIn('profession_jedi',composition['categories'])
  self.assertEqual([unit['name'] for unit in composition['units']],['Stormtrooper','Jedi Knight Guardian'])
 def test_cached_campaign_composition_opens_enemy_category_quests(self):
  parent=dict(id='parent',description='Defeat 10 Jedi',current=0,target=1,claimed=False,ready=False,shardRequirements=[],tasks=[dict(id='task',description='Defeat 10 Jedi',link='CAMPAIGN?element_id=C01D',current=0,target=10,claimed=False)])
  profile=dict(serverTime=1,roster=[dict(definition='BADBATCHECHO')],_campaignEnemyCatalogue={'C01D:M01:N01:4:Mi01':dict(campaign='C01D',categories=['profession_jedi'],units=[])})
  with patch.object(quests,'overview',return_value=[parent]):row=quests.conditions({},profile)[0]
  self.assertTrue(row['available'],row)
  self.assertEqual((row['enemyMission'],row['battleCampaign'],row['enemyCategory']),('C01D:M01:N01:4:Mi01','C01D','profession_jedi'))

if __name__=='__main__':unittest.main()
