import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import objectives,questcombat,free_rewards
from quest_requirements import claim_block
class TaskProgressTests(unittest.TestCase):
 def test_armor_shred_reports_single_native_feat_counter(self):
  row=dict(kind='effect-attempt',tag='armorshred_effect',category='selftag_moffgideons1',remaining=50)
  stats=decode(questcombat.stats(row));effects=[decode(r) for r in stats[3]]
  self.assertEqual([(text(r,1),first(r,2)) for r in effects],[('featcounter_armorshred_effect',10)])
 def test_alignment_enemy_defeat_reports_the_native_victim_counter(self):
  row=dict(kind='enemy-defeat',enemyCategory='alignment_dark',remaining=25,category=None)
  encoded=decode(questcombat.stats(row,field(1,field(2,'BADBATCHECHO:SEVEN_STAR'))));deaths=decode(first(encoded,8))
  self.assertEqual((text(deaths,1),first(deaths,2)),('alignment_dark',10))
 def test_battle_completion_effect_wording_uses_the_native_effect_counter(self):
  quests=[
   dict(id='dot',claimed=False,ready=False,target=30,current=0,description='Complete the battle after attempting to inflict Damage Over Time 30 times.',shardRequirements=[]),
   dict(id='bomb',claimed=False,ready=False,target=40,current=0,description='Complete the battle after attempting to apply Thermal Detonators 40 times.',shardRequirements=[]),
   dict(id='offense',claimed=False,ready=False,target=20,current=0,description='Complete the battle after gaining Offense Up 20 times.',shardRequirements=[]),
  ]
  owners=['BOBAFETT','GREEDO','ANAKINKNIGHT']
  with patch.object(questcombat,'overview',return_value=quests):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=base) for base in owners]))
  self.assertEqual([r['kind'] for r in rows],['effect-attempt','effect-attempt','buff-gain'])
  self.assertTrue(all(r['available'] for r in rows),rows)
  self.assertEqual([r['tag'] for r in rows],['featcounter_dot_debuff','featcounter_bomb_debuff','featcounter_attack_buff'])
 def test_effect_quest_suffixes_normalize_to_the_same_native_counter(self):
  quests=[
   dict(id='dot-long',claimed=False,ready=False,target=30,current=0,description='Attempt to inflict 30 Damage Over Time effects on enemies with an ability',shardRequirements=[]),
   dict(id='dot-stack',claimed=False,ready=False,target=30,current=0,description='Attempt to inflict 30 stacks of Damage Over Time',shardRequirements=[]),
   dict(id='blight-either',claimed=False,ready=False,target=20,current=0,description='Attempt to inflict or gain Blight 20 times',shardRequirements=[]),
  ]
  with patch.object(questcombat,'overview',return_value=quests):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=base) for base in questcombat.DATA['units']]))
  self.assertEqual([r['kind'] for r in rows],['effect-attempt','effect-attempt','effect-attempt'])
  self.assertEqual([r['tag'] for r in rows],['featcounter_dot_debuff','featcounter_dot_debuff','featcounter_blight_debuff'])
  self.assertTrue(all(r['available'] for r in rows),rows)
 def test_native_squad_shape_conditions_are_resolved_without_fabricated_combat(self):
  quests=[
   dict(id='small',claimed=False,ready=False,target=1,current=0,description='Complete the battle with an undersized squad.',shardRequirements=[]),
   dict(id='no-tank',claimed=False,ready=False,target=1,current=0,description='Win the battle with no Tanks in your squad.',shardRequirements=[]),
   dict(id='light',claimed=False,ready=False,target=1,current=0,description='Win with only Light Side characters.',shardRequirements=[]),
   dict(id='safe',claimed=False,ready=False,target=1,current=0,description='Complete the battle without losing a unit.',shardRequirements=[]),
  ]
  owned=['ANAKINKNIGHT','BOBAFETT','AHSOKATANO']
  with patch.object(questcombat,'overview',return_value=quests):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=base) for base in owned]))
  self.assertEqual([r['kind'] for r in rows],['squad-shape']*4)
  self.assertTrue(rows[0]['available'],rows[0])
  self.assertTrue(rows[1]['available'],rows[1])
  self.assertTrue(rows[2]['available'],rows[2])
  self.assertFalse(rows[3]['available'],rows[3])
  self.assertIn('survival',rows[3]['reason'].lower())
  self.assertEqual(rows[0]['maximumSquadSize'],4)
  self.assertEqual(rows[1]['excludeCategory'],'role_tank')
  self.assertEqual((rows[2]['shapeRule'],rows[2]['category'],rows[2]['battleCampaign']),('only-alignment','alignment_light','C01L'))
 def test_repeated_native_shape_rules_keep_their_entry_constraints(self):
  quests=[
   dict(id='many-no-attackers',claimed=False,ready=False,target=15,current=0,description='Win 15 battles with no Attackers in your squad',shardRequirements=[]),
   dict(id='many-light',claimed=False,ready=False,target=10,current=0,description='Win 10 battles with only Light Side characters',shardRequirements=[]),
  ]
  with patch.object(questcombat,'overview',return_value=quests):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=base) for base in questcombat.DATA['units']]))
  self.assertEqual([row['kind'] for row in rows],['squad-shape','squad-shape'])
  self.assertEqual(rows[0]['excludeCategory'],'role_attacker')
  self.assertEqual((rows[1]['shapeRule'],rows[1]['category'],rows[1]['battleCampaign']),('only-alignment','alignment_light','C01L'))
  self.assertTrue(all(row['available'] for row in rows),rows)
 def test_native_scalar_battle_conditions_encode_explicit_stats(self):
  quests=[
   dict(id='crit',claimed=False,ready=False,target=12,current=0,description='Complete the battle after scoring at least 12 critical hits.',shardRequirements=[]),
   dict(id='streak',claimed=False,ready=False,target=4,current=0,description='Win after scoring 4 critical hits in a row during ally turns.',shardRequirements=[]),
   dict(id='oot',claimed=False,ready=False,target=6,current=0,description='Complete the battle after attacking out of turn 6 or more times.',shardRequirements=[]),
   dict(id='evade',claimed=False,ready=False,target=3,current=0,description='Win after evading 3 attacks.',shardRequirements=[]),
   dict(id='tm',claimed=False,ready=False,target=25,current=0,description='Win after removing 25% Turn Meter from enemies.',shardRequirements=[]),
   dict(id='multi',claimed=False,ready=False,target=3,current=0,description='Win after defeating 3 enemies in the same turn.',shardRequirements=[]),
  ]
  with patch.object(questcombat,'overview',return_value=quests):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='ANAKINKNIGHT')]))
  self.assertEqual([r['kind'] for r in rows],['critical-hits','critical-streak','out-of-turn','evasion','turn-meter-removal','multi-kill-turn'])
  self.assertTrue(all(r['available'] for r in rows),rows)
  encoded=[decode(questcombat.stats(row,field(1,field(2,'ANAKINKNIGHT:SEVEN_STAR')))) for row in rows]
  crit=decode(first(encoded[0],17))
  self.assertEqual((text(crit,1),first(crit,2)),('all',10))
  self.assertEqual(first(encoded[1],20),4)
  self.assertEqual(first(encoded[2],21),6)
  self.assertEqual(first(encoded[3],19),3)
  self.assertEqual(first(encoded[4],22),10)
  self.assertEqual(first(encoded[5],23),3)
 def test_special_ability_limit_uses_native_zero_count(self):
  quest=dict(id='basic-only',claimed=False,ready=False,target=1,current=0,description='Complete the battle without using more than 6 special abilities.',shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[quest]):
   row=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='ANAKINKNIGHT')]))[0]
  self.assertEqual((row['kind'],row['available']),('special-ability-limit',True))
  encoded=decode(questcombat.stats(row,field(1,field(2,'ANAKINKNIGHT:SEVEN_STAR'))))
  self.assertEqual(first(encoded,18),0)
 def test_common_debuff_names_resolve_to_shipped_native_counters(self):
  aliases={
   'Blind':'featcounter_blind_debuff','Breach':'featcounter_breach_debuff',
   'Burning':'featcounter_burning_debuff','Daze':'featcounter_daze_debuff',
   'Deathmark':'featcounter_deathmark_debuff','Disarm':'featcounter_disarm_debuff',
   'Fracture':'featcounter_fracture_debuff','Marked':'featcounter_marked_debuff',
   'Off Balance':'featcounter_off_balance','On the Run':'featcounter_ontherun_debuff',
   'Potency Down':'featcounter_potency_debuff','Purge':'featcounter_purge',
   'Shock':'featcounter_shock_debuff','Speed Down':'featcounter_speed_debuff',
   'Stagger':'featcounter_stagger','Stun':'featcounter_paralysis_debuff',
   'Target Lock':'featcounter_target_lock','Tenacity Down':'featcounter_tenacity_debuff',
   'Torture':'featcounter_torture_debuff','Undermine':'featcounter_undermine_debuff',
   'Vulnerable':'featcounter_vulnerable_debuff',
  }
  for label,tag in aliases.items():
   self.assertEqual(questcombat.effect_counter(label)[0],tag,label)
 def test_common_buff_names_resolve_to_shipped_native_counters(self):
  aliases={
   'Heal Over Time':'featcounter_heal_over_time',
   'Potency Up':'featcounter_potency_buff',
   'Retribution':'featcounter_retribution',
   'Taunt':'featcounter_taunt_buff',
  }
  for label,tag in aliases.items():
   self.assertEqual(questcombat.effect_counter(label)[0],tag,label)
 def test_direct_effect_and_repeated_full_squad_wording_use_native_rules(self):
  quests=[
   dict(id='stun',claimed=False,ready=False,target=15,current=0,description='Attempt to Stun enemies 15 times',shardRequirements=[]),
   dict(id='squad',claimed=False,ready=False,target=5,current=0,description='Win 5 battles with a full squad of Hutt Cartel units',shardRequirements=[]),
   dict(id='taunt',claimed=False,ready=False,target=5,current=0,description='Gain Taunt 5 times in battle',shardRequirements=[]),
  ]
  with patch.object(questcombat,'overview',return_value=quests):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=base) for base in questcombat.DATA['units']]))
  self.assertEqual([row['kind'] for row in rows],['effect-attempt','full-squad','buff-gain'])
  self.assertEqual(rows[0]['tag'],'featcounter_paralysis_debuff')
  self.assertEqual(rows[1]['category'],'affiliation_huttcartel')
  self.assertEqual(rows[2]['tag'],'featcounter_taunt_buff')
  self.assertTrue(all(row['available'] for row in rows),rows)
 def test_native_category_shape_conditions_cover_exact_presence_and_exclusion_forms(self):
  quests=[
   dict(id='exact',claimed=False,ready=False,target=1,current=0,description='Win using Darth Vader, Wampa, Grand Admiral Thrawn, BB-8, and Commander Luke Skywalker',shardRequirements=[]),
   dict(id='mixed',claimed=False,ready=False,target=1,current=0,description='Win with at least 1 Light Side and 1 Dark Side character surviving',shardRequirements=[]),
   dict(id='presence',claimed=False,ready=False,target=1,current=0,description='Win with at least 3 Imperial Troopers',shardRequirements=[]),
   dict(id='exclude',claimed=False,ready=False,target=1,current=0,description='Win without using any Jedi, Sith, or Unaligned Force Users in your squad',shardRequirements=[]),
  ]
  with patch.object(questcombat,'overview',return_value=quests):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=base) for base in questcombat.DATA['units']]))
  self.assertTrue(rows[0]['available'],rows[0])
  self.assertFalse(rows[1]['available'],rows[1])
  self.assertIn('survival',rows[1]['reason'].lower())
  self.assertTrue(rows[2]['available'],rows[2])
  self.assertTrue(rows[3]['available'],rows[3])
  self.assertEqual(rows[0]['kind'],'squad-shape');self.assertEqual(len(rows[0]['requiredBases']),5);self.assertEqual(rows[0]['maximumSquadSize'],5)
  self.assertEqual(rows[1]['categoryRequirements'],[('alignment_light',1),('alignment_dark',1)])
  self.assertEqual(rows[2]['categoryRequirements'],[('affiliation_imperialtrooper',3)])
  self.assertEqual(set(rows[3]['excludeCategories']),{'profession_jedi','profession_sith','unaligned_force_user'})
 def test_effect_count_first_personalizes_at_least_wording(self):
  quest=dict(id='dots',claimed=False,ready=False,target=100,current=0,description='Inflict at least 100 Damage Over Time effects on enemies with an ability',shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[quest]):
   row=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='BOBAFETT')]))[0]
  self.assertEqual((row['kind'],row['tag']),('effect-attempt','featcounter_dot_debuff'))
  self.assertTrue(row['available'],row)
 def test_simple_character_presence_quests_use_mandatory_native_roster_units(self):
  quests=[
   dict(id='present',claimed=False,ready=False,target=1,current=0,description='Win with Mace Windu in your squad',shardRequirements=[]),
   dict(id='battle-present',claimed=False,ready=False,target=1,current=0,description='Win a battle with Jedi Knight Anakin on your squad',shardRequirements=[]),
   dict(id='complete-present',claimed=False,ready=False,target=1,current=0,description='Complete the battle with Darth Vader in your squad',shardRequirements=[]),
  ]
  with patch.object(questcombat,'overview',return_value=quests):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='MACEWINDU'),dict(definition='ANAKINKNIGHT'),dict(definition='VADER')]))
  self.assertEqual([row['kind'] for row in rows],['squad-win','squad-win','squad-win'])
  self.assertEqual([row['base'] for row in rows],['MACEWINDU','ANAKINKNIGHT','VADER'])
  self.assertTrue(all(row['available'] for row in rows),rows)

 def test_category_presence_quests_use_a_native_category_rule(self):
  """Category wording must remain runnable when no single base ID is named."""
  rows_to_check=[
   dict(id='kx',claimed=False,ready=False,target=1,current=0,description='Win with any KX-series Droid in your squad',shardRequirements=[]),
   dict(id='admiral',claimed=False,ready=False,target=1,current=0,description='Win with any Rebel Admiral in your squad',shardRequirements=[]),
  ]
  kx=next(base for base,meta in questcombat.DATA['units'].items() if 'selftag_kxsecuritydroid' in meta.get('categories',[]))
  admiral=next(base for base,meta in questcombat.DATA['units'].items() if 'affiliation_rebeladmiral' in meta.get('categories',[]))
  with patch.object(questcombat,'overview',return_value=rows_to_check):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=kx),dict(definition=admiral)]))
  self.assertEqual([row['shapeRule'] for row in rows],['category-minimum','category-minimum'])
  self.assertEqual([row['categoryRequirements'] for row in rows],[[ (('selftag_k2so','selftag_kxsecuritydroid'),1) ],[('affiliation_rebeladmiral',1)]])
  self.assertTrue(all(row['available'] for row in rows),rows)

 def test_category_presence_without_an_owned_member_is_explained(self):
  quest=dict(id='kx',claimed=False,ready=False,target=1,current=0,description='Win with any KX-series Droid in your squad',shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[quest]):
   row=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='ANAKINKNIGHT')]))[0]
  self.assertFalse(row['available'],row)
  self.assertIn('Requires an unlocked',row['reason'])
  def test_using_only_and_using_category_wording_uses_native_category_rules(self):
   rebel=next(base for base,meta in questcombat.DATA['units'].items() if 'affiliation_rebelfighter' in meta.get('categories',[]))
   quests=[
    dict(id='only-category',claimed=False,ready=False,target=1,current=0,description='Win using only Rebel Fighters',shardRequirements=[]),
    dict(id='category',claimed=False,ready=False,target=1,current=0,description='Win using Rebel Fighters',shardRequirements=[]),
   ]
   with patch.object(questcombat,'overview',return_value=quests):
    rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=rebel)]))
   self.assertEqual([row['shapeRule'] for row in rows],['category-minimum','category-minimum'])
   self.assertEqual([row['categoryRequirements'] for row in rows],[[('affiliation_rebelfighter',1)],[('affiliation_rebelfighter',1)]])
   self.assertEqual(rows[0]['maximumSquadSize'],1);self.assertIsNone(rows[1]['maximumSquadSize'])
   self.assertTrue(all(row['available'] for row in rows),rows)
 def test_multi_character_presence_uses_every_named_roster_rule(self):
  quest=dict(id='three',claimed=False,ready=False,target=1,current=0,description='Win 3 battles with Embo, Carson Teva, and The Mandalorian in your squad',shardRequirements=[])
  owned=['EMBO','CARSONTEVA','THEMANDALORIAN']
  with patch.object(questcombat,'overview',return_value=[quest]):
   row=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=base) for base in owned]))[0]
  self.assertEqual(row['kind'],'squad-win')
  self.assertEqual(row['requiredBases'],owned)
  self.assertTrue(row['available'],row)
 def test_unqualified_battle_completion_uses_an_owned_native_squad(self):
  quest=dict(id='complete',claimed=False,ready=False,target=1,current=0,description='Complete the battle',shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[quest]):
   row=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='ANAKINKNIGHT')]))[0]
  self.assertEqual((row['kind'],row['base'],row['requiredBases'],row['available']),('battle-win','ANAKINKNIGHT',['ANAKINKNIGHT'],True))
 def test_only_character_quests_use_a_single_mandatory_native_unit(self):
  quest=dict(id='only',claimed=False,ready=False,target=1,current=0,description='Win with only Commander Luke Skywalker',shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[quest]):
   row=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='COMMANDERLUKESKYWALKER')]))[0]
  self.assertEqual((row['kind'],row['base'],row['maximumSquadSize'],row['available']),('squad-shape','COMMANDERLUKESKYWALKER',1,True))
 def test_star_qualified_and_short_presence_quests_use_native_roster_rules(self):
  quests=[
   dict(id='star',claimed=False,ready=False,target=1,current=0,description='Win the battle with a 3-star Mace Windu on your squad',shardRequirements=[]),
   dict(id='short',claimed=False,ready=False,target=1,current=0,description='Win with Cal Kestis',shardRequirements=[]),
  ]
  with patch.object(questcombat,'overview',return_value=quests):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='MACEWINDU'),dict(definition='CALKESTIS')]))
  self.assertEqual((rows[0]['kind'],rows[0]['base'],rows[0]['minimumUnitRarity']),('squad-shape','MACEWINDU',3))
  self.assertEqual((rows[1]['kind'],rows[1]['base']),('squad-win','CALKESTIS'))
  self.assertTrue(all(row['available'] for row in rows),rows)
 def test_tasks_are_attached_to_parent_and_never_counted_as_claimable_rewards(self):
  parent='ANNIVERSARY_QUEST_4A';task=parent+'_1'
  initial={62:[],21:[field(1,parent)+field(2,0)+field(3,1),field(1,task)+field(2,7)+field(3,10)]}
  rows=objectives.overview(initial,1)
  self.assertEqual(len(rows),1);self.assertFalse(rows[0]['ready']);self.assertEqual(rows[0]['tasks'][0]['current'],7)
  base=next(b for b,m in questcombat.DATA['units'].items() if 'affiliation_rogue_one' in m['categories'])
  plan=questcombat.conditions(initial,dict(serverTime=1,roster=[dict(definition=base)]))
  self.assertEqual(plan[0]['id'],task);self.assertEqual(plan[0]['remaining'],3);self.assertTrue(plan[0]['eligible']);self.assertFalse(plan[0]['available'])
 def test_premium_completion_is_not_ready_to_claim(self):
  id=next(k for k,m in objectives.DATA.items() if any(i['type']==119 for i in (m.get('claimRequirement')or{}).get('requirementItem',[])))
  row=objectives.overview({21:[field(1,id)+field(2,10)+field(3,10)]},1)[0]
  self.assertFalse(row['ready']);self.assertTrue(row['progressComplete']);self.assertIn('Episode Pass',row['claimBlocked'])
 def test_earned_shards_allow_free_claim_but_unmet_requirement_does_not(self):
  meta=dict(claimRequirement=dict(evalType=1,requirementItem=[dict(type=115,id='MOROFF',value=75)]))
  inventory=field(1,field(2,'MOROFF:THREE_STAR')+field(8,3))+field(5,field(1,'unitshard_MOROFF')+field(2,25))
  self.assertIsNone(claim_block({5:[inventory]},meta));self.assertIn('Requires 75',claim_block({5:[b'']},meta))
 def test_rebel_fighter_kills_and_armor_shred_have_real_conditions(self):
  base=next(b for b,m in questcombat.DATA['units'].items() if 'affiliation_rebelfighter' in m['categories'])
  q=dict(id='q',claimed=False,ready=False,target=10,current=0,description='Defeat 10 enemies with Rebel Fighters',shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[q]):row=questcombat.conditions({62:[]},dict(serverTime=1,roster=[dict(definition=base)]))[0]
  self.assertEqual(row['category'],'affiliation_rebelfighter');self.assertTrue(row['eligible']);self.assertFalse(row['available'])
  self.assertTrue(any(a['effect']=='armorshred_effect' for a in questcombat.DATA['effectAbilities']))
 def test_unlisted_faction_names_resolve_from_native_category_metadata(self):
  self.assertEqual(questcombat.catalogue_group('Imperial Remnant'),'affiliation_imperialremnant')
  self.assertEqual(questcombat.catalogue_group('Imperial officer'),'quest_imperialofficer')
  self.assertEqual(questcombat.catalogue_group('Jedi'),'profession_jedi')
  row=dict(id='officers',claimed=False,ready=False,target=10,current=0,description='Win 10 battles with any Imperial officer in your squad (any Krennic, Starck, Thrawn, Gideon, Veers, Piett, or Tarkin)',shardRequirements=[])
  owned=['DIRECTORKRENNIC']
  with patch.object(questcombat,'overview',return_value=[row]):condition=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=base) for base in owned]))[0]
  self.assertEqual(condition['base'],'DIRECTORKRENNIC');self.assertEqual(condition['category'],'quest_imperialofficer');self.assertTrue(condition['available'],condition)
 def test_full_faction_squad_requires_five_owned_matching_units(self):
  bases=sorted(base for base,data in questcombat.DATA['units'].items() if 'affiliation_rebelfighter' in data['categories'])[:5]
  q=dict(id='full-rebels',claimed=False,ready=False,target=1,current=0,description='Win with a full squad of Rebel Fighters',shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[q]):
   row=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=base) for base in bases]))[0]
   short=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=base) for base in bases[:4]]))[0]
  self.assertTrue(row['available'],row);self.assertEqual(row['kind'],'full-squad')
  self.assertEqual(row['requiredBases'],bases);self.assertEqual(row['category'],'affiliation_rebelfighter')
  self.assertFalse(short['available']);self.assertIn('Requires five unlocked Rebel Fighters units; 4 owned and 1 eligible to unlock',short['reason'])
  self.assertEqual(len(short['requiredBases']),5)
  with patch.object(objectives,'overview',return_value=[]),patch('journeys.prerequisite_targets',return_value=[]),patch('questcombat.conditions',return_value=[short]):
   self.assertIn(short['requiredBases'][-1],objectives.unlock_targets({},dict(serverTime=1,roster=[dict(definition=base) for base in bases[:4]])))
  squad=b''.join(field(1,field(2,base+':SEVEN_STAR')) for base in bases)
  encoded=decode(questcombat.stats(row,squad));categories=[decode(raw) for raw in encoded[6]]
  self.assertEqual(first(encoded,9),5);self.assertEqual(first(encoded,10),5)
  self.assertIn(('affiliation_rebelfighter',5),[(text(item,1),first(item,2)) for item in categories])
 def test_faction_kills_with_required_member_resolve_enemy_and_ally_categories(self):
  quests=[
   dict(id='mando',claimed=False,ready=False,target=50,current=0,description='Defeat 50 Imperial Remnant with any version of The Mandalorian present',shardRequirements=[]),
   dict(id='leia',claimed=False,ready=False,target=50,current=0,description='Defeat 50 Imperial Stormtroopers with any version of Leia Organa present',shardRequirements=[]),
   dict(id='mothma',claimed=False,ready=False,target=50,current=0,description='Defeat 50 Imperial Troopers with Mon Mothma present',shardRequirements=[]),
   dict(id='boba',claimed=False,ready=False,target=50,current=0,description='Defeat 50 Smugglers with any version of Boba Fett present',shardRequirements=[]),
  ]
  owned=['THEMANDALORIAN','GLLEIA','MONMOTHMA','BOBAFETTSCION']
  with patch.object(questcombat,'overview',return_value=quests):rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=base) for base in owned]))
  self.assertEqual([(r['base'],r['enemyCategory']) for r in rows],[('THEMANDALORIAN','affiliation_imperialremnant'),('GLLEIA','gac_impstormtroopers'),('MONMOTHMA','affiliation_imperialtrooper'),('BOBAFETTSCION','profession_smuggler')])
  self.assertTrue(all(r['kind']=='enemy-and-squad' and not r['available'] and 'composition' in r['reason'] for r in rows))
  squad=field(1,field(2,'THEMANDALORIAN:SEVEN_STAR'))
  encoded=decode(questcombat.stats(rows[0],squad));deaths=decode(first(encoded,8));categories=[decode(raw) for raw in encoded[6]]
  self.assertEqual((text(deaths,1),first(deaths,2)),('affiliation_imperialremnant',10))
  self.assertIn('affiliation_mandalorian',[text(category,1) for category in categories])
 def test_uses_any_character_ability_objectives_map_to_native_counter(self):
  quest=dict(id='moroff-abilities',claimed=False,ready=False,target=30,current=0,description="Use Moroff's abilities 30 times",shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[quest]):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='MOROFF')]))
  row=rows[0]
  self.assertEqual((row['kind'],row['base'],row['tag']),('ability-use','MOROFF','any_active_ability_moroff'))
  self.assertTrue(row['available'],row)
  encoded=decode(questcombat.stats(row,field(1,field(2,'MOROFF:SEVEN_STAR'))))
  self.assertEqual(text(decode(first(encoded,5)),1),'any_active_ability_moroff')
 def test_enemy_squad_prerequisite_is_added_to_automatic_unlock_targets(self):
  quest=dict(id='mothma',claimed=False,ready=False,target=50,current=0,description='Defeat 50 Imperial Troopers with Mon Mothma present',shardRequirements=[])
  profile=dict(serverTime=1,roster=[])
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch('journeys.prerequisite_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[quest]):
   self.assertIn('MONMOTHMA',objectives.unlock_targets({},profile))
if __name__=='__main__':unittest.main()
