import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import objectives,questcombat,free_rewards
from quest_requirements import claim_block
class TaskProgressTests(unittest.TestCase):
 def test_quest_battle_batches_respect_remaining_progress_energy_and_cap(self):
  plan=dict(cost=10)
  self.assertEqual(questcombat.battle_batch_size(dict(kind='ability-use',remaining=35),plan,30,20),3)
  self.assertEqual(questcombat.battle_batch_size(dict(kind='effect-attempt',remaining=35),plan,100,20),4)
  self.assertEqual(questcombat.battle_batch_size(dict(kind='damage',remaining=250000),plan,100,20),3)
  self.assertEqual(questcombat.battle_batch_size(dict(kind='squad-win',remaining=12),plan,100,20),5)
  self.assertEqual(questcombat.battle_batch_size(dict(kind='enemy-defeat',remaining=20,enemyCompositionUnverified=True),plan,100,20),1)
 def test_armor_shred_reports_single_native_feat_counter(self):
  row=dict(kind='effect-attempt',tag='armorshred_effect',category='selftag_moffgideons1',remaining=50)
  stats=decode(questcombat.stats(row));effects=[decode(r) for r in stats[3]]
  self.assertEqual([(text(r,1),first(r,2)) for r in effects],[('featcounter_armorshred_effect',10)])
 def test_alignment_enemy_defeat_reports_the_native_victim_counter(self):
  row=dict(kind='enemy-defeat',enemyCategory='alignment_dark',remaining=25,category=None)
  encoded=decode(questcombat.stats(row,field(1,field(2,'BADBATCHECHO:SEVEN_STAR'))));deaths=decode(first(encoded,8))
  self.assertEqual((text(deaths,1),first(deaths,2)),('alignment_dark',10))
 def test_enemy_criteria_without_route_count_preserve_working_nonzero_default(self):
  row=dict(kind='enemy-defeat',enemyCategory='affiliation_imperialtrooper',remaining=20,category=None)
  encoded=decode(questcombat.stats(row))
  victim=decode(first(encoded,8))
  self.assertEqual((text(victim,1),first(victim,2)),('affiliation_imperialtrooper',10))
  row['nativeEnemyCount']=6
  self.assertEqual(first(decode(first(decode(questcombat.stats(row)),8)),2),6)
 def test_enemy_counter_fix_covers_plain_and_required_squad_objectives(self):
  tags=('affiliation_empire','affiliation_imperialtrooper','affiliation_imperialremnant','species_droid','profession_jedi','species_jawa','profession_smuggler','gac_impstormtroopers')
  for kind in ('enemy-defeat','enemy-and-squad'):
   for tag in tags:
    with self.subTest(kind=kind,tag=tag):
     row=dict(kind=kind,enemyCategory=tag,remaining=50,category=None)
     counter=decode(first(decode(questcombat.stats(row)),8))
     self.assertEqual((text(counter,1),first(counter,2)),(tag,10))
 def test_old_executor_pause_does_not_block_corrected_counter_path(self):
  row=dict(base=None,current=0,target=20,tag=None,category=None)
  previous=(0,20,None,None,())
  self.assertNotEqual(questcombat.failure_stamp(dict(roster=[]),row),previous)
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
  self.assertTrue(rows[3]['available'],rows[3])
  self.assertEqual(rows[3]['shapeRule'],'no-loss')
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
  self.assertTrue(rows[1]['available'],rows[1])
  self.assertEqual(rows[1]['battleCampaign'],'C01H')
  self.assertEqual(len(rows[1]['requiredBases']),2)
  self.assertTrue(rows[2]['available'],rows[2])
  self.assertTrue(rows[3]['available'],rows[3])
  self.assertEqual(rows[0]['kind'],'squad-shape');self.assertEqual(len(rows[0]['requiredBases']),5);self.assertEqual(rows[0]['maximumSquadSize'],5)
  self.assertEqual(rows[1]['categoryRequirements'],[('alignment_light',1),('alignment_dark',1)])
  self.assertEqual(rows[2]['categoryRequirements'],[('affiliation_imperialtrooper',3)])
  self.assertEqual(set(rows[3]['excludeCategories']),{'profession_jedi','profession_sith','unaligned_force_user'})
 def test_named_ability_in_battle_suffix_maps_to_native_ability(self):
  quests=[dict(id=str(i),claimed=False,ready=False,target=5,current=0,description='Use '+name+' 5 times in battle',shardRequirements=[]) for i,name in enumerate(('Devastating Sweep','Suppressive Barrage','Tactical Reversal','[c]A180 Blaster Pistol[/c]'))]
  with patch.object(questcombat,'overview',return_value=quests):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=b) for b in ('RANGERZEB','BISHOP')]))
  self.assertEqual(len(rows),4)
  self.assertTrue(all(r['available'] and r['kind']=='ability-use' for r in rows),rows)
  self.assertEqual(rows[0]['tag'],'specialability_rangerzeb01')
 def test_counted_presence_and_surviving_actor_require_the_right_member(self):
  descriptions=['Win 3 battles with Zeb Orrelios (New Republic Pilot)','Win 5 battles with Mon Mothma surviving','Win 5 battles with STAP surviving','Win 5 battles with any version of Embo surviving']
  quests=[dict(id=str(i),claimed=False,ready=False,target=5,current=0,description=d,shardRequirements=[]) for i,d in enumerate(descriptions)]
  with patch.object(questcombat,'overview',return_value=quests):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=b) for b in ('RANGERZEB','MONMOTHMA','STAP','EMBOANDKEIBU')]))
  self.assertEqual(len(rows),4)
  self.assertEqual([r['base'] for r in rows],['RANGERZEB','MONMOTHMA','STAP','EMBOANDKEIBU'])
  self.assertTrue(all(r['available'] for r in rows),rows)
  self.assertTrue(all(r['shapeRule']=='unit-survive' for r in rows[1:]))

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
  ]
  with patch.object(questcombat,'overview',return_value=quests):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='MACEWINDU'),dict(definition='ANAKINKNIGHT')]))
  self.assertEqual([row['kind'] for row in rows],['squad-win','squad-win'])
  self.assertEqual([row['base'] for row in rows],['MACEWINDU','ANAKINKNIGHT'])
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
 def test_unqualified_battle_completion_has_no_named_squad_requirement_for_native_sim(self):
  quest=dict(id='complete',claimed=False,ready=False,target=1,current=0,description='Complete the battle',shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[quest]):
   row=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='ANAKINKNIGHT')]))[0]
  self.assertEqual((row['kind'],row['base'],row['requiredBases'],row['available']),('battle-win',None,[],True))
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
  initial={21:[field(1,parent)+field(2,0)+field(3,1),field(1,task)+field(2,7)+field(3,10)]}
  rows=objectives.overview(initial,1)
  self.assertEqual(len(rows),1);self.assertFalse(rows[0]['ready']);self.assertEqual(rows[0]['tasks'][0]['current'],7)
  base=next(b for b,m in questcombat.DATA['units'].items() if 'affiliation_rogue_one' in m['categories'])
  plan=questcombat.conditions(initial,dict(serverTime=1,roster=[dict(definition=base)]))
  self.assertEqual(plan[0]['id'],task);self.assertEqual(plan[0]['remaining'],3);self.assertTrue(plan[0]['available'])
 def test_premium_completion_is_not_ready_to_claim(self):
  id=next(k for k,m in objectives.DATA.items() if any(i['type']==119 for i in (m.get('claimRequirement')or{}).get('requirementItem',[])))
  row=objectives.overview({21:[field(1,id)+field(2,10)+field(3,10)]},1)[0]
  self.assertFalse(row['ready']);self.assertTrue(row['progressComplete']);self.assertIn('Episode Pass',row['claimBlocked'])
 def test_owned_episode_pass_makes_completed_reward_claimable(self):
  key=next(k for k,m in objectives.DATA.items() if any(i['type']==119 for i in (m.get('claimRequirement') or {}).get('requirementItem',[])))
  initial={21:[field(1,key)+field(2,10)+field(3,10)],83:[field(1,'current-episode')+field(4,1)]}
  row=objectives.overview(initial,1)[0]
  self.assertTrue(row['ready'])
  self.assertFalse(row['passGated'])
  self.assertIsNone(row['claimBlocked'])
  self.assertIn('objective:'+key,[a['key'] for a in free_rewards.plan(initial,1)])
 def test_episode_entitlements_are_distinct_and_unknown_state_stays_gated(self):
  for kind,tag in ((119,4),(120,5)):
   meta=dict(claimRequirement=dict(evalType=1,requirementItem=[dict(type=kind,id='',value=1)]))
   owned={83:[field(1,'current-episode')+field(tag,1)]}
   self.assertIsNone(claim_block(owned,meta))
   self.assertIn('Episode Pass',claim_block({},meta))
   self.assertIn('Episode Pass',claim_block({83:[field(1,'current-episode')+field(9-tag,1)]},meta))
   meta['claimRequirement']['requirementItem'][0]['id']='unknown-target'
   self.assertIn('Episode Pass',claim_block(owned,meta))
 def test_owned_pass_does_not_override_unmet_shard_requirements(self):
  meta=dict(claimRequirement=dict(evalType=1,requirementItem=[dict(type=119,id='',value=1),dict(type=115,id='MOROFF',value=180)]))
  initial={83:[field(1,'current-episode')+field(4,1)]}
  self.assertIn('Requires 180',claim_block(initial,meta))

 def test_earned_shards_allow_free_claim_but_unmet_requirement_does_not(self):
  meta=dict(claimRequirement=dict(evalType=1,requirementItem=[dict(type=115,id='MOROFF',value=75)]))
  inventory=field(1,field(2,'MOROFF:THREE_STAR')+field(8,3))+field(5,field(1,'unitshard_MOROFF')+field(2,25))
  self.assertIsNone(claim_block({5:[inventory]},meta));self.assertIn('Requires 75',claim_block({5:[b'']},meta))
 def test_rebel_fighter_kills_and_armor_shred_have_real_conditions(self):
  base=next(b for b,m in questcombat.DATA['units'].items() if 'affiliation_rebelfighter' in m['categories'])
  q=dict(id='q',claimed=False,ready=False,target=10,current=0,description='Defeat 10 enemies with Rebel Fighters',shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[q]):row=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=base)]))[0]
  self.assertEqual(row['category'],'affiliation_rebelfighter');self.assertTrue(row['available'])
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
   self.assertFalse(objectives.unlock_targets({},dict(serverTime=1,roster=[dict(definition=base) for base in bases[:4]]))) # No owned shards: keep the squad requirement visible without selecting an activation.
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
  self.assertEqual([(r['base'],r['enemyCategory']) for r in rows],[('THEMANDALORIAN','affiliation_imperialremnant'),('GLLEIA','quest_stormtrooper'),('MONMOTHMA','affiliation_imperialtrooper'),('BOBAFETTSCION','profession_smuggler')])
  self.assertTrue(all(r['kind']=='enemy-and-squad' and r['available'] and r['enemyCompositionUnverified'] for r in rows),rows)
  squad=field(1,field(2,'THEMANDALORIAN:SEVEN_STAR'))
  encoded=decode(questcombat.stats(rows[0],squad));deaths=decode(first(encoded,8));categories=[decode(raw) for raw in encoded[6]]
  self.assertEqual((text(deaths,1),first(deaths,2)),('affiliation_imperialremnant',10))
  self.assertIn('affiliation_mandalorian',[text(category,1) for category in categories])
 def test_enemy_defeats_can_probe_native_nodes_without_a_cached_composition(self):
  quests=[dict(id='troopers',claimed=False,ready=False,target=20,current=0,description='Defeat 20 Imperial Troopers',shardRequirements=[])]
  with patch.object(questcombat,'overview',return_value=quests):rows=questcombat.conditions({},dict(serverTime=1,roster=[]))
  row=rows[0]
  self.assertEqual(row['enemyCategory'],'affiliation_imperialtrooper')
  self.assertTrue(row['available'],row)
  self.assertTrue(row['enemyCompositionUnverified'])
  self.assertNotIn(8,decode(questcombat.stats(dict(row,skipEnemyCounter=True))).keys())
 def test_quest_go_link_precedes_online_enemy_node_hints(self):
  q=dict(id='mothma',claimed=False,ready=False,target=50,current=0,description='Defeat 50 Imperial Troopers with Mon Mothma present',link='CAMPAIGN?element_id=C01L:M05:NORMAL_DIFF:N01:Mi06',shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[q]):row=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='MONMOTHMA')]))[0]
  self.assertEqual(row['enemyMissionCandidates'][:2],['C01L:M05:N01:4:Mi06','C01L:M06:N01:4:Mi02'])
  self.assertEqual(row['enemyMission'],'C01L:M05:N01:4:Mi06')
  self.assertTrue(row['enemyCompositionUnverified'])
 def test_online_enemy_node_hints_resolve_to_mission_catalogue(self):
  for category,missions in questcombat.ENEMY_GUIDE_ROUTES.items():
   self.assertTrue(missions,(category,missions))
   for key in missions:self.assertIn(key,questcombat.MISSIONS,(category,key))
  self.assertEqual(questcombat.linked_enemy_mission('CAMPAIGN?element_id=C01L:M05:NORMAL_DIFF:N01:Mi12'),'C01L:M05:N01:4:Mi12')
 def test_stormtrooper_labels_resolve_to_native_campaign_category(self):
  self.assertEqual(questcombat.campaign_enemy_group('Stormtroopers'),'selftag_stormtrooper')
  quests=[dict(id='storm',claimed=False,ready=False,target=10,current=0,description='Defeat 10 Stormtroopers',shardRequirements=[])]
  with patch.object(questcombat,'overview',return_value=quests):row=questcombat.conditions({},dict(serverTime=1,roster=[]))[0]
  self.assertEqual((row['enemyCategory'],row['enemyCampaignCategory']),('selftag_stormtrooper','selftag_stormtrooper'))
  self.assertTrue(row['available'],row)
 def test_uses_any_character_ability_objectives_map_to_native_counter(self):
  quest=dict(id='moroff-abilities',claimed=False,ready=False,target=30,current=0,description="Use Moroff's abilities 30 times",shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[quest]):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='MOROFF')]))
  row=rows[0]
  self.assertEqual((row['kind'],row['base'],row['tag']),('ability-use','MOROFF','any_active_ability_moroff'))
  self.assertTrue(row['available'],row)
  encoded=decode(questcombat.stats(row,field(1,field(2,'MOROFF:SEVEN_STAR'))))
  self.assertEqual(text(decode(first(encoded,5)),1),'any_active_ability_moroff')
 def test_shard_claim_gate_does_not_block_character_battle_progress(self):
  gate='Requires 170 Moroff shards; 72 collected'
  quest=dict(id='moroff-abilities',claimed=False,ready=False,target=30,current=15,description="Use Moroff's abilities 30 times",shardRequirements=[dict(base='MOROFF',quantity=170)],claimBlocked=gate)
  with patch.object(questcombat,'overview',return_value=[quest]):
   row=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='MOROFF')]))[0]
  self.assertEqual((row['kind'],row['base'],row['available'],row['reason']),('ability-use','MOROFF',True,None))
  self.assertEqual(row['claimBlocked'],gate)
 def test_enemy_squad_prerequisite_is_added_to_automatic_unlock_targets(self):
  quest=dict(id='mothma',claimed=False,ready=False,target=50,current=0,description='Defeat 50 Imperial Troopers with Mon Mothma present',shardRequirements=[])
  profile=dict(serverTime=1,roster=[])
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch('journeys.prerequisite_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[quest]):
   self.assertIn('MONMOTHMA',objectives.unlock_targets({},profile))
if __name__=='__main__':unittest.main()
