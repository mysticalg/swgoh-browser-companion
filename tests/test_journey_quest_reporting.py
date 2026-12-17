import sys,unittest
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questcombat,modquests,objective_resources
import objectives
from protocol import field,decode

DESCRIPTIONS=['Gain Offense Up 100 times','Attempt to inflict Defense Down 100 times','Attempt to inflict Thermal Detonators 100 times','Attempt to inflict Target Lock 100 times','Attempt to Expose enemies 100 times','Defeat 50 Imperial Remnant with any version of The Mandalorian present']
def quests():return [dict(id=str(i),description=d,current=0,target=100,claimed=False,ready=False,shardRequirements=[],claimBlocked=None) for i,d in enumerate(DESCRIPTIONS)]

class JourneyQuestReportingTests(unittest.TestCase):
 def test_multi_character_squad_quest_resolves_each_required_unit(self):
  quest=dict(id='pair',claimed=False,ready=False,target=1,current=0,description='Win a battle with Poe Dameron and Kylo Ren on your squad',shardRequirements=[])
  owned=['POE','KYLOREN']
  with patch.object(questcombat,'overview',return_value=[quest]):
   row=questcombat.conditions({},dict(roster=[dict(definition=base) for base in owned],serverTime=1))[0]
  self.assertTrue(row['available'],row);self.assertEqual(row['requiredBases'],owned)
  with patch.object(questcombat,'overview',return_value=[quest]):
   locked=questcombat.conditions({},dict(roster=[dict(definition='POE')],serverTime=1))[0]
  self.assertFalse(locked['available']);self.assertIn('Kylo Ren',locked['reason'])
 def test_multi_character_squad_plan_keeps_both_mandatory_units(self):
  q=dict(id='pair',claimed=False,ready=False,target=1,current=0,description='Win a battle with Poe Dameron and Kylo Ren on your squad',shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[q]):row=questcombat.conditions({},dict(roster=[dict(definition='POE'),dict(definition='KYLOREN')],serverTime=1))[0]
  identifier=field(1,'C01L')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi01')
  session=type('Session',(),{'_initial':{62:[field(1,identifier)+field(2,7)]}})()
  profile=dict(energy=[dict(type=1,current=100)])
  with patch.object(questcombat,'event_squad',return_value=b'squad') as build:
   plan=questcombat.battle_plan(session,profile,row)
  self.assertIsNotNone(plan);requirements=build.call_args.args[1]['requirements']
  mandatory=next(rule['mandatoryRosterUnit'] for rule in requirements if rule.get('mandatoryRosterUnit'))
  self.assertEqual([unit['id'] for unit in mandatory],['POE','KYLOREN'])
 def test_alignment_enemy_defeat_plan_uses_the_opposing_campaign_and_owned_side(self):
  q=dict(id='dark-enemies',claimed=False,ready=False,target=25,current=0,description='Defeat 25 Dark Side enemies',shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[q]):row=questcombat.conditions({},dict(roster=[dict(definition='BADBATCHECHO')],serverTime=1))[0]
  identifier=field(1,'C01L')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi01')
  session=type('Session',(),{'_initial':{62:[field(1,identifier)+field(2,7)]}})()
  profile=dict(energy=[dict(type=1,current=100)])
  with patch.object(questcombat,'event_squad',return_value=b'squad') as build:
   plan=questcombat.battle_plan(session,profile,row)
  self.assertIsNotNone(plan);self.assertEqual(plan['id'],'C01L:M01:N01:4:Mi01')
  requirements=build.call_args.args[1]['requirements'];self.assertIn({'categoryId':['alignment_light'],'matchType':2},requirements)
 def test_faction_kill_and_damage_plans_keep_the_native_category_rule(self):
  cases=(
   ('kill','Defeat 10 enemies with Baze Malbus','BAZEMALBUS','selftag_bazemalbus'),
   ('damage','Deal 10 damage with Baze Malbus','BAZEMALBUS','selftag_bazemalbus'),
  )
  identifier=field(1,'C01L')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi01')
  session=type('Session',(),{'_initial':{62:[field(1,identifier)+field(2,7)]}})()
  profile=dict(energy=[dict(type=1,current=100)])
  for _,description,owner,category in cases:
   with self.subTest(description=description):
    q=dict(id=description,claimed=False,ready=False,target=10,current=0,description=description,shardRequirements=[])
    with patch.object(questcombat,'overview',return_value=[q]):row=questcombat.conditions({},dict(roster=[dict(definition=owner)],serverTime=1))[0]
    self.assertTrue(row['available'],row);self.assertEqual(row['category'],category)
    with patch.object(questcombat,'event_squad',return_value=b'squad') as build:
     plan=questcombat.battle_plan(session,profile,row)
    self.assertIsNotNone(plan)
    requirements=build.call_args.args[1]['requirements']
    self.assertIn({'categoryId':[category],'matchType':2},requirements)
 def test_combined_enemy_and_category_objectives_use_native_enemy_and_squad_rules(self):
  q=dict(id='ewok-stormtrooper',claimed=False,ready=False,target=10,current=0,description='Defeat 10 Stormtroopers with Ewoks',shardRequirements=[])
  enemy_mission='C01H:M01:N01:4:Mi02'
  catalogue={enemy_mission:dict(categories=['selftag_stormtrooper'],campaign='C01H',units=[dict(base='STORMTROOPER',categories=['selftag_stormtrooper'])])}
  profile=dict(roster=[dict(definition='CHIEFCHIRPA')],serverTime=1,_campaignEnemyCatalogue=catalogue)
  with patch.object(questcombat,'overview',return_value=[q]):row=questcombat.conditions({},profile)[0]
  self.assertTrue(row['available'],row)
  self.assertEqual(row['kind'],'enemy-and-squad')
  self.assertEqual(row['enemyCategory'],'selftag_stormtrooper')
  self.assertEqual(row['enemyMission'],enemy_mission)
  self.assertEqual(row['category'],'species_ewok')
  self.assertEqual(row['categoryRequirements'],[('species_ewok',1)])
  self.assertEqual(row['requiredBases'],['CHIEFCHIRPA'])
  identifier=field(1,'C01H')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi02')
  session=type('Session',(),{'_initial':{62:[field(1,identifier)+field(2,7)]}})()
  with patch.object(questcombat,'event_squad',return_value=b'squad') as build:
   plan=questcombat.battle_plan(session,dict(energy=[dict(type=5,current=100)],serverTime=1),row)
  self.assertIsNotNone(plan)
  requirements=build.call_args.args[1]['requirements']
  self.assertIn({'categoryId':['species_ewok'],'matchType':2,'minimumRequiredUnitQuantity':1},requirements)
 def test_quest_prerequisite_unlock_scan_includes_both_squad_characters(self):
  q=dict(id='pair',claimed=False,ready=False,target=1,current=0,description='Win a battle with Poe Dameron and Kylo Ren on your squad',shardRequirements=[])
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[q]):
   targets=objectives.unlock_targets({},dict(roster=[],serverTime=1))
  self.assertTrue({'POE','KYLOREN'}.issubset(targets))
 def test_screenshot_combat_objectives_are_explicitly_blocked_not_silently_omitted(self):
  with patch.object(questcombat,'overview',return_value=quests()):rows=questcombat.conditions({},dict(serverTime=1,roster=[]))
  self.assertEqual(len(rows),6);self.assertTrue(all(not r['available'] and r['reason'] for r in rows))
  self.assertEqual(rows[0]['kind'],'buff-gain');self.assertEqual(rows[-1]['kind'],'enemy-and-squad')
 def test_native_thermal_word_order_and_full_squad_objectives_are_also_reported(self):
  rows=quests()[:2];rows[0]['description']='Attempt to inflict 100 Thermal Detonators';rows[1]['description']='Win with a full squad of Imperial Remnants'
  with patch.object(questcombat,'overview',return_value=rows):result=questcombat.conditions({},dict(serverTime=1,roster=[]))
  self.assertEqual([r['kind'] for r in result],['effect-attempt','full-squad']);self.assertTrue(all(not r['available'] for r in result))
 def test_thermal_objective_uses_native_counter_when_owner_is_unlocked(self):
  for description,available in (('Attempt to inflict Thermal Detonators 100 times',True),('Attempt to inflict 100 Thermal Detonators',True)):
   row=dict(quests()[2],description=description)
   with patch.object(questcombat,'overview',return_value=[row]):result=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='ZAMWESELL')]))
   self.assertEqual(len(result),1);self.assertEqual(result[0]['available'],available)
   if available:self.assertEqual((result[0]['kind'],result[0]['tag']),('effect-attempt','featcounter_bomb_debuff'))
 def test_nested_mod_receipt_uses_the_specific_task_counter_not_other_progress(self):
  for count in (0,1):
   with self.subTest(slice_count=count):
    s=Mock();s._initial={5:[b'']}
    before=dict(serverTime=1,currencies=[dict(type=1,quantity=100)])
    after=dict(serverTime=2,currencies=[dict(type=1,quantity=90)])
    row=dict(id='parent',taskId='slice',activity='Slice mod',modId='mod',definition='151',blocked=None,credits=10,materials=[],target=4)
    q1=dict(id='parent',current=0,tasks=[dict(id='other',current=0),dict(id='slice',current=0)])
    q2=dict(id='parent',current=1,tasks=[dict(id='other',current=1),dict(id='slice',current=count)])
    with patch.object(modquests,'account_snapshot',side_effect=[before,after]),patch.object(modquests,'finish_snapshot',side_effect=lambda s,p:p),patch.object(modquests,'plans',side_effect=[[row],[]]),patch.object(modquests,'mods',return_value=[{1:[b'mod'],2:[b'151'],5:[4]}]),patch.object(modquests.objectives,'overview',side_effect=[[q1],[q2]]):
     _,result=modquests.run(s,{},lambda _:None)
    s.rpc.assert_called_once_with('StatModRpc','TierMod',field(1,'mod'))
    self.assertEqual(result['results'][0]['status'],'progress verified' if count else 'unverified')
    self.assertEqual(result['results'][0]['current'],count)
    self.assertEqual(bool(result['error']),not bool(count))
 def test_blocked_objectives_never_enter_battles_or_submit_invented_progress(self):
  profile=dict(serverTime=1,roster=[])
  class Session:
   _initial={}
   rpc=Mock(side_effect=AssertionError('Unexpected account mutation'))
   def account(self,**kwargs):return profile
  s=Session()
  with patch.object(questcombat,'overview',return_value=quests()):_,result=questcombat.run(s,dict(maxBattles=1),lambda _:None,enrich_result=False)
  s.rpc.assert_not_called();self.assertEqual(len(result['results']),6)
  self.assertTrue(all(r['status']=='blocked' and r['current']==0 for r in result['results']))
  guided=[dict(q,id=id,parentId=parent,current=progress) for q,id,parent,progress in zip(quests(),('ANNIVERSARY_QUEST_4B_1','ANNIVERSARY_QUEST_4F_1','ANNIVERSARY_QUEST_5B_1'),('ANNIVERSARY_QUEST_4B','ANNIVERSARY_QUEST_4F','ANNIVERSARY_QUEST_5B'),(29,2,9))]
  profile['roster']=[dict(definition=base) for base in ('ANAKINKNIGHT','LOBOT','ZAMWESELL')]
  with patch.object(questcombat,'overview',return_value=guided):_,result=questcombat.run(s,dict(maxBattles=1),lambda _:None,enrich_result=False)
  s.rpc.assert_not_called()
  self.assertEqual([(r['activity'],r['status']) for r in result['results']],[('Gain Offense Up 100 times','blocked'),('Attempt to inflict Thermal Detonators 100 times','blocked'),('Attempt to inflict Defense Down 100 times','blocked')])
 def test_nested_active_mod_slicing_task_is_planned_using_native_recipe(self):
  definition=next(k for k,v in modquests.DATA.items() if v['rarity']==5 and '3' in v['tiers'])
  initial={5:[field(13,field(1,'mod')+field(2,definition)+field(4,15)+field(5,3))]}
  q=dict(id='parent',claimed=False,ready=False,description='Journey Quest: Mods',current=0,target=1,tasks=[dict(id='slice',description='Slice a Rarity 5 Tier C mod to Tier B',current=0,target=1,claimed=False)])
  with patch.object(modquests.objectives,'overview',return_value=[q]):rows=modquests.plans(initial,dict(serverTime=1))
  self.assertEqual(len(rows),1);self.assertEqual((rows[0]['id'],rows[0]['taskId'],rows[0]['target']),('parent','slice',4))
  q['description']=q['tasks'][0]['description']
  with patch.object(modquests.objectives,'overview',return_value=[q]):rows=modquests.plans(initial,dict(serverTime=1))
  self.assertEqual(len(rows),1);self.assertEqual(rows[0]['taskId'],'slice')
  q['tasks'][0]['target']=0
  with patch.object(modquests.objectives,'overview',return_value=[q]):self.assertEqual(modquests.plans(initial,dict(serverTime=1)),[])
 def test_legend_only_resource_plans_stay_scoped_but_quest_runs_include_mod_materials(self):
  with patch.object(objective_resources,'requirements',return_value=[]),patch.object(modquests,'needs',return_value={'MOD_SLICING_TEST':20}):
   self.assertNotIn('MOD_SLICING_TEST',objective_resources.needs({5:[b'']},{},'GL'))
   self.assertEqual(objective_resources.needs({5:[b'']},{},'GL',include_quests=True)['MOD_SLICING_TEST'],20)

if __name__=='__main__':unittest.main()
