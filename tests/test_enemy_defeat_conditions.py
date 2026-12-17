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
 def test_named_boss_with_faction_needs_no_number_in_the_description(self):
  q=dict(id='Combat_Ewok_Quest_3',description='Defeat Darth Vader with Ewoks',link='HOMEBASE',current=0,target=1,claimed=False,ready=False)
  profile=dict(serverTime=1,roster=[dict(definition='CHIEFCHIRPA')])
  with patch.object(quests,'overview',return_value=[q]):row=quests.conditions({},profile)[0]
  self.assertEqual(row['kind'],'enemy-and-squad');self.assertEqual(row['enemyCategory'],'selftag_vader')
  self.assertEqual(row['categoryRequirements'],[('species_ewok',1)])
  self.assertTrue(row['available'],row['reason']);self.assertTrue(row['enemyMissionCandidates'])
  self.assertTrue(row['enemyCompositionUnverified'])
  self.assertIn('C01H:M01:N01:4:Mi07',row['enemyMissionCandidates'])
  self.assertFalse(any(key.startswith('C01D:') for key in row['enemyMissionCandidates']))
  self.assertFalse(row['enemyMission'].startswith('C01D:'))
 def test_unknown_named_boss_does_not_fall_back_to_any_empire_enemy(self):
  row=self.condition('Defeat Unmapped Boss with Ewoks',('CHIEFCHIRPA',))
  self.assertFalse(row['available']);self.assertIsNone(row['enemyCategory'])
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

 def test_parent_character_quest_keeps_its_native_go_link(self):
  import objectives
  key='questline_character_moroff_1792521352727_1792521355082_challenge'
  rows=objectives.overview({21:[field(1,key)+field(2,2)+field(3,10)]},1)
  self.assertEqual(rows[0]['link'],'CAMPAIGN?element_id=C01L:M05:NORMAL_DIFF:N01:Mi08')
  with patch.object(quests,'overview',return_value=rows):
   condition=quests.conditions({},dict(serverTime=1,roster=[]))[0]
  linked='C01L:M05:N01:4:Mi08'
  self.assertIn(linked,condition['enemyMissionCandidates'])
  def option(key):return dict(id=key,cost=6,missionPriority=0)
  self.assertLess(quests.enemy_route_rank(option(linked),condition,{}),quests.enemy_route_rank(option('C01L:M06:N01:4:Mi02'),condition,{}))

 def test_named_boss_quests_keep_exact_native_routes_and_victim_tags(self):
  import objectives,re
  from inbox import localize
  native=[]
  for key,meta in objectives.DATA.items():
   if meta.get('type') not in (6,8):continue
   desc=localize(meta.get('descKey',''))
   if re.fullmatch(r'Defeat .+ in battle',desc):native.append((key,meta,desc))
  self.assertEqual(len(native),5)
  initial={21:[field(1,key)+field(2,0)+field(3,1) for key,_,_ in native]}
  rows=quests.conditions(initial,dict(serverTime=1,roster=[]))
  self.assertEqual(len(rows),5)
  by_id={r['id']:r for r in rows}
  for key,meta,desc in native:
   row=by_id[key]
   linked=quests.linked_enemy_mission(meta['actionLinkDef']['link'])
   self.assertTrue(row['available'],row)
   self.assertEqual(row['kind'],'enemy-defeat')
   self.assertTrue(row['enemyCategory'].startswith('selftag_'))
   self.assertEqual(row['requiredBases'],[])
   if linked:self.assertIn(linked,row['enemyMissionCandidates'])
   else:
    fallback='C01H:M03:N01:4:Mi03'
    self.assertIn(fallback,row['enemyMissionCandidates'])
    self.assertIn('PVE_FIFTHBROTHER:ELITE',quests.ENEMY_PREVIEWS['missionPreviews'][fallback])
    self.assertTrue(row['enemyCompositionUnverified'])

 def test_any_version_enemy_uses_exact_route_and_individual_victim_counts(self):
  import objectives
  from protocol import decode,text,first
  key='questline_character_b1mercdroid_1782995502778_1782995503334_challenge'
  rows=quests.conditions({21:[field(1,key)+field(2,0)+field(3,5)]},dict(serverTime=1,roster=[]))
  row=next(r for r in rows if r['id']==key)
  self.assertTrue(row['available'],row)
  self.assertIn('C01H:M07:N01:4:Mi07',row['enemyMissionCandidates'])
  self.assertGreaterEqual(len(row['enemyCategories']),2)
  tag_a,tag_b=row['enemyCategories'][:2]
  composition=dict(units=[dict(categories=[tag_a,tag_b]),dict(categories=[tag_b]),dict(categories=['species_droid'])])
  actual=quests.with_enemy_composition(row,composition)
  self.assertEqual(actual['nativeEnemyCount'],2) # overlapping tags count once
  self.assertEqual(quests.matching_enemy_count(composition,tuple(row['enemyCategories'])),2)
  encoded=decode(quests.stats(actual))
  counters={text(decode(r),1):first(decode(r),2) for r in encoded.get(8,[])}
  self.assertEqual(counters,{tag_a:1,tag_b:1})
  actual['remaining']=1
  self.assertEqual(sum(first(decode(r),2) for r in decode(quests.stats(actual)).get(8,[])),1)
 def test_any_version_does_not_guess_defeats_without_enemy_composition(self):
  from protocol import decode
  row=dict(kind='enemy-defeat',enemyCategory='selftag_a',enemyCategories=['selftag_a','selftag_b'],remaining=10)
  self.assertFalse(decode(quests.stats(row)).get(8))

 def test_ewok_stormtrooper_quest_and_droid_kill_quest_have_distinct_actor_victim_rules(self):
  source=[dict(id='ewoks',description='Defeat 10 Stormtroopers with Ewoks',claimed=False,ready=False,current=0,target=10),dict(id='droids',description='Defeat 100 enemies with Droids',claimed=False,ready=False,current=0,target=100)]
  with patch.object(quests,'overview',return_value=source):
   rows=quests.conditions({},dict(serverTime=1,roster=[dict(definition='EWOKSCOUT'),dict(definition='IG88')]))
  self.assertEqual(rows[0]['enemyCategory'],'selftag_stormtrooper')
  self.assertEqual(rows[0]['category'],'species_ewok')
  self.assertEqual(rows[1]['kind'],'kills')
  self.assertEqual(rows[1]['category'],'species_droid')
  self.assertTrue(all(r['available'] for r in rows))

 def test_exact_anniversary_hundred_droid_kills_task_is_supported(self):
  parent='ANNIVERSARY_QUEST_6H';task=parent+'_1'
  initial={21:[field(1,parent)+field(2,0)+field(3,1),field(1,task)+field(2,0)+field(3,100)]}
  row=next(r for r in quests.conditions(initial,dict(serverTime=1,roster=[dict(definition='IG88')])) if r['id']==task)
  self.assertEqual(row['description'],'Defeat 100 enemies with Droids')
  self.assertEqual((row['kind'],row['category'],row['remaining']),('kills','species_droid',100))
  self.assertTrue(row['available'],row)

 def test_stormtrooper_category_does_not_include_every_imperial_trooper(self):
  for base,expected in [('STORMTROOPER',True),('SNOWTROOPER',False),('DEATHTROOPER',False),('MAGMATROOPER',False)]:
   with self.subTest(base=base):
    self.assertEqual(quests.enemy_category_matches(quests.DATA['units'][base]['categories'],'quest_stormtrooper'),expected)

 def test_faction_enemy_suffixes_and_galactic_republic_use_native_tags(self):
  for label,tag in [('Empire enemies','affiliation_empire'),('Imperial Remnant enemies','affiliation_imperialremnant'),('New Republic enemies','affiliation_newrepublic'),('Hutt Cartel enemies','affiliation_huttcartel'),('Galactic Republic characters','affiliation_republic'),('Galactic Republic enemies','affiliation_republic')]:
   with self.subTest(label=label):
    row=self.condition('Defeat 10 '+label,('BADBATCHECHO',))
    self.assertEqual(row['enemyCategory'],tag)
    self.assertTrue(row['available'],row['reason'])
    self.assertTrue(row['enemyMissionCandidates'])

 def test_plural_named_victims_resolve_exact_character_tags(self):
  for label,tag in [('Hoth Rebel Soldiers','selftag_hothrebelsoldier'),('Hoth Rebel Scouts','selftag_hothrebelscout')]:
   row=self.condition('Defeat 5 '+label)
   self.assertEqual(row['enemyCategory'],tag)
   self.assertTrue(row['available'],row['reason'])
   self.assertTrue(row['enemyMissionCandidates'])

 def test_player_role_kill_objectives_require_matching_native_actors(self):
  for label,base,tag in [('Healers','EWOKELDER','role_healer'),('Tanks','OLDBENKENOBI','role_tank'),('Attackers','LUKESKYWALKER','role_attacker')]:
   row=self.condition('Defeat 15 enemies with '+label,(base,))
   self.assertEqual(row['kind'],'kills')
   self.assertEqual(row['base'],base)
   self.assertEqual(row['category'],tag)
   self.assertTrue(row['available'],row['reason'])
   missing=self.condition('Defeat 15 enemies with '+label)
   self.assertFalse(missing['available'])
   self.assertIn(base,missing['unlockCandidates'])


 def test_any_version_actor_uses_native_character_family(self):
  for label,base,tag in [('Luke Skywalker','LUKESKYWALKER','affiliation_lukes'),('Obi-Wan Kenobi','OLDBENKENOBI','affiliation_kenobis'),('Zeb','ZEBS3','teamup_zebs')]:
   row=self.condition('Defeat 5 enemies with any version of '+label,(base,))
   self.assertEqual(row['kind'],'kills')
   self.assertEqual(row['base'],base)
   self.assertEqual(row['category'],tag)
   self.assertTrue(row['available'],row['reason'])
   missing=self.condition('Defeat 5 enemies with any version of '+label)
   self.assertFalse(missing['available'])
   self.assertIn(base,missing['unlockCandidates'])
   self.assertNotIn('HOTHREBELSOLDIER',missing['unlockCandidates'])

 def test_plural_possessive_ability_owner_keeps_native_any_ability_tag(self):
  for label,base in [('Grogu & Anzellans abilities','GOPHERANTS'),("Moroff's abilities",'MOROFF')]:
   row=self.condition('Use '+label+' 30 times',(base,))
   self.assertEqual(row['kind'],'ability-use')
   self.assertEqual(row['base'],base)
   self.assertEqual(row['tag'],'any_active_ability_'+base.lower())
   self.assertTrue(row['available'],row['reason'])

if __name__=='__main__':unittest.main()
