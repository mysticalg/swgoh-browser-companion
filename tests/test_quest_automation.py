import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import traincraft,questcombat,questcomplete

class QuestAutomationTests(unittest.TestCase):
 def test_manual_refill_inside_quest_stage_does_not_consume_automatic_budget(self):
  class Session:
   _initial={};_manual_crystals_spent=0
   def __init__(self):self.crystals=1000
   def account(self):return dict(serverTime=1,currencies=[dict(type=2,quantity=self.crystals)],roster=[])
  session=Session()
  def claim(*args,**kwargs):
   if not session._manual_crystals_spent:session._manual_crystals_spent=50;session.crystals-=50
   return session.account(),dict(results=[])
  def empty(*args,**kwargs):return session.account(),dict(results=[])
  with patch.object(questcomplete.objectives,'overview',return_value=[]),patch.object(questcomplete.objectives,'run',side_effect=claim),patch.object(questcomplete.questcombat,'run',side_effect=empty),patch.object(questcomplete.smart,'run',side_effect=empty):
   _,result=questcomplete.run(session,dict(prioritizeQuests=True,crystalLimit=0,maxPasses=1),lambda _:None)
  self.assertEqual(session.crystals,950);self.assertEqual(result['crystalsSpent'],0);self.assertIsNone(result['error'])
 def test_automatic_retry_pause_expires_and_manual_retry_overrides_it(self):
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1,roster=[])
  row=dict(id='paused',base='MOROFF',kind='damage',current=0,target=10,remaining=10,available=True,description='Test')
  s=Session();s._quest_paused={'paused':(questcombat.failure_stamp(s.account(),row),0)}
  with patch.object(questcombat,'conditions',return_value=[row]),patch.object(questcombat,'battle_plan',return_value=None) as plan:
   questcombat.run(s,dict(maxBattles=1),lambda _:None);plan.assert_not_called()
   questcombat.run(s,dict(maxBattles=1,questId='paused'),lambda _:None);self.assertEqual(plan.call_count,1)
   s._quest_paused['paused']=(questcombat.failure_stamp(s.account(),row),-1)
   questcombat.run(s,dict(maxBattles=1),lambda _:None);self.assertEqual(plan.call_count,2)
 def test_unit_upgrade_changes_failed_condition_stamp(self):
  row=dict(base='MOROFF',current=0,target=10)
  self.assertNotEqual(questcombat.failure_stamp(dict(roster=[dict(definition='MOROFF',level=1)]),row),questcombat.failure_stamp(dict(roster=[dict(definition='MOROFF',level=2)]),row))
 def test_individual_complete_never_runs_a_different_quest(self):
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1,roster=[])
  row=dict(id='other',available=True)
  with patch.object(questcombat,'conditions',return_value=[row]),patch.object(questcombat,'battle_plan') as plan:
   _,result=questcombat.run(Session(),dict(questId='selected',maxBattles=1),lambda _:None)
  plan.assert_not_called();self.assertEqual(result['results'],[])
 def test_healing_immunity_uses_verified_effect_tag_and_shard_gate(self):
  owner=questcombat.DATA['effectAbilities'][0]['unit']
  q=dict(id='effect',claimed=False,ready=False,target=10,current=2,description='Attempt to inflict Healing Immunity 10 times',shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[q]):
   row=questcombat.conditions({5:[b'']},dict(roster=[dict(definition=owner)],serverTime=1))[0]
  self.assertTrue(row['available']);self.assertEqual(row['base'],owner)
  encoded=decode(first(decode(questcombat.stats(row)),3));self.assertEqual(first(encoded,2),8)
  self.assertEqual(encoded[1],[b'featcounter_health_recovery_immunity'])
  self.assertIn('featcounter_health_recovery_immunity',questcombat.EFFECT_ABILITIES)
 def test_special_buff_and_debuff_objectives_use_native_effect_counters(self):
  cases=(
   ('thermal','Attempt to inflict Thermal Detonators 100 times','featcounter_bomb_debuff','ZAMWESELL'),
   ('offense','Gain Offense Up 100 times','featcounter_attack_buff','ANAKINKNIGHT'),
   ('protection','Gain Protection Up 10 times','featcounter_shield_buff',questcombat.EFFECT_ABILITIES['featcounter_shield_buff'][0]['unit']),
   ('defense','Attempt to inflict Defense Down 100 times','featcounter_armor_debuff',questcombat.EFFECT_ABILITIES['featcounter_armor_debuff'][0]['unit']),
  )
  for quest_id,description,tag,owner in cases:
   with self.subTest(description=description):
    q=dict(id=quest_id,claimed=False,ready=False,target=100,current=0,description=description,shardRequirements=[])
    with patch.object(questcombat,'overview',return_value=[q]):
     row=questcombat.conditions({},dict(roster=[dict(definition=owner)],serverTime=1))[0]
    self.assertTrue(row['available'],row)
    self.assertEqual(row['kind'],'buff-gain' if description.startswith('Gain ') else 'effect-attempt')
    self.assertEqual(row['tag'],tag)
    counter=decode(first(decode(questcombat.stats(row)),3))
    self.assertEqual(counter[1],[tag.encode()]);self.assertEqual(first(counter,2),10)
    self.assertTrue(any(a['unit']==owner for a in questcombat.EFFECT_ABILITIES[tag]))
 def test_generic_native_combat_effects_resolve_from_game_data(self):
  labels=(
   ('Blind','featcounter_blind_debuff'),('Tenacity Down','featcounter_tenacity_debuff'),
   ('Daze','featcounter_daze_debuff'),('Target Lock','featcounter_target_lock'),
   ('Expose','featcounter_expose'),
  )
  for label,tag in labels:
   with self.subTest(label=label):
    owners=questcombat.EFFECT_ABILITIES[tag];owner=owners[0]['unit']
    description=f'Attempt to inflict {label} 10 times'
    q=dict(id=label,claimed=False,ready=False,target=10,current=0,description=description,shardRequirements=[])
    with patch.object(questcombat,'overview',return_value=[q]):
     row=questcombat.conditions({},dict(roster=[dict(definition=owner)],serverTime=1))[0]
    self.assertTrue(row['available'],row);self.assertEqual(row['tag'],tag)
    counter=decode(first(decode(questcombat.stats(row)),3))
    self.assertEqual(counter[1],[tag.encode()])
 def test_additional_native_effects_keep_eligible_owners_and_exact_counter_tags(self):
  cases=[('Gain Outmaneuver 10 times','HONDO','featcounter_outmaneuver_buff',{'featcounter_outmaneuver_buff'}),('Attempt to inflict Demoralized 5 times','MOFFGIDEONS1','demoralized_debuff',{'demoralized_debuff','demoralized'}),('Gain Resilient Defense 10 times','MACEWINDU','resilient_defense_buff_part1',{'resilient_defense_buff_part1','resilient_defense'})]
  for description,owner,tag,aliases in cases:
   with self.subTest(description=description):
    native=dict(id='native-effect',claimed=False,ready=False,target=10,current=0,description=description,shardRequirements=[])
    with patch.object(questcombat,'overview',return_value=[native]):
     row=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition=owner)]))[0]
     missing=questcombat.conditions({},dict(serverTime=1,roster=[]))[0]
    self.assertTrue(row['available'],row)
    self.assertEqual(row['base'],owner);self.assertEqual(row['tag'],tag)
    counters={text(decode(raw),1):first(decode(raw),2) for raw in decode(questcombat.stats(row)).get(3,[])}
    self.assertEqual(counters,{alias:10 for alias in aliases})
    self.assertFalse(missing['available']);self.assertIn(owner,missing['unlockCandidates'])
    self.assertNotIn('MILLENNIUMFALCON',missing['unlockCandidates'])

 def test_native_ability_localization_punctuation_does_not_hide_jaxxon_objective(self):
  native=dict(id='hop',claimed=False,ready=False,target=5,current=0,description="Use Hop Til' You Drop 5 times in battle",shardRequirements=[])
  with patch.object(questcombat,'overview',return_value=[native]):
   row=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='JAXXON')]))[0]
  self.assertTrue(row['available'],row)
  self.assertEqual(row['base'],'JAXXON');self.assertEqual(row['tag'],'specialability_jaxxon01')
  self.assertEqual(questcombat.named_abilities("Hop Til You Drop"),questcombat.named_abilities("Hop 'Til You Drop"))
  self.assertEqual(questcombat.named_abilities('Hop Completely Different Ability'),[])

 def test_ability_block_alias_uses_stifle_counter_and_preserves_moroff_shard_gate(self):
  owner=questcombat.EFFECT_ABILITIES['featcounter_stifle_debuff'][0]['unit']
  q=dict(id='ability-block',claimed=False,ready=False,target=15,current=0,description='Attempt to inflict Ability Block 15 times',shardRequirements=[dict(base='MOROFF',quantity=280)],claimBlocked='Requires 280 Moroff shards')
  with patch.object(questcombat,'overview',return_value=[q]):
   locked=questcombat.conditions({},dict(roster=[dict(definition=owner)],serverTime=1))[0]
  self.assertTrue(locked['available']);self.assertIn('Requires 280 Moroff shards',locked['claimBlocked'])
  with patch.object(questcombat,'overview',return_value=[q]),patch.object(questcombat,'collected',return_value=280):
   row=questcombat.conditions({},dict(roster=[dict(definition=owner)],serverTime=1))[0]
  self.assertTrue(row['available'],row);self.assertEqual(row['tag'],'featcounter_stifle_debuff')
  counter=decode(first(decode(questcombat.stats(row)),3));self.assertEqual(counter[1],[b'featcounter_stifle_debuff'])
 def test_training_uses_cumulative_xp_owned_droids_and_native_float_cost(self):
  u=decode(field(9,1)+field(10,0));r=traincraft.training(u,'OLDBENKENOBI',85,{'xp-mat-one-star':1})
  self.assertEqual(r['materials'],[dict(id='xp-mat-one-star',quantity=1)]);self.assertEqual(r['expectedXp'],30);self.assertEqual(r['credits'],107)
 def test_promotions_only_use_verified_shard_costs_and_available_inventory(self):
  base=next(iter(traincraft.DATA['promotion']));star=next(iter(traincraft.DATA['promotion'][base]));stars=next(k for k,v in traincraft.STARS.items() if v==star);costs=traincraft.DATA['promotion'][base][star]
  inventory={c['id']:c['quantity'] for c in costs};r=traincraft.promotion(decode(field(8,stars)),base,7,inventory)
  self.assertEqual(r['credits'],0);self.assertEqual(r['target'],stars+1);self.assertIsNone(traincraft.promotion(decode(field(8,stars)),base,7,{}))
 def test_recursive_crafting_selects_owned_component_recipe_and_rejects_cycles(self):
  recipes={'rA':dict(id='rA',result=dict(minQuantity=1,maxQuantity=1),ingredients=[dict(id='B',type=11,minQuantity=1,maxQuantity=1)]),'rB':dict(id='rB',result=dict(minQuantity=1,maxQuantity=1),ingredients=[dict(id='salvage',type=11,minQuantity=2,maxQuantity=2),dict(id='GRIND',type=3,minQuantity=50,maxQuantity=50)])}
  with patch.dict(traincraft.DATA,{'recipes':recipes,'gearRecipes':{'A':'rA','B':'rB'}}):
   r=traincraft.craft_step('A',{'salvage':2},{},85);self.assertEqual(r['recipe'],'rB');self.assertEqual(r['credits'],50)
   self.assertIsNone(traincraft.craft_step('A',{}, {},85))
 def test_special_ability_conditions_use_real_ability_tag_independently_of_shard_claim_lock(self):
  quest=dict(id='q',claimed=False,ready=False,target=5,current=0,description='Use [c]Blastmill Burst[/c] 5 times',shardRequirements=[dict(base='MOROFF',quantity=75)])
  initial={5:[field(1,field(2,'MOROFF:THREE_STAR')+field(8,3))+field(5,field(1,'unitshard_MOROFF')+field(2,25))]};profile=dict(roster=[dict(definition='MOROFF')],serverTime=1)
  with patch.object(questcombat,'overview',return_value=[quest]):row=questcombat.conditions(initial,profile)[0]
  self.assertTrue(row['available']);self.assertEqual(row['tag'],'basicability_moroff');stats=decode(questcombat.stats(row));self.assertEqual(first(decode(first(stats,5)),2),5)
  initial[5]=[b'']
  with patch.object(questcombat,'overview',return_value=[quest]):self.assertTrue(questcombat.conditions(initial,profile)[0]['available'])

 def test_grand_arena_achievement_conditions_never_use_campaign_battles(self):
  descriptions=(
   'Inflict 100 debuffs in Grand Arena',
   'Gain 20 bonus moves or assists in Grand Arena',
   'Remove Turn Meter 15 times in Grand Arena',
   'Gain Protection Up 10 times in Grand Arena',
   'Win 10 battles on offense in Grand Arena with Han Solo in your squad',
   'Attack 3 times in the Grand Arena',
  )
  quests=[dict(id=str(i),claimed=False,ready=False,target=1,current=0,description=description,shardRequirements=[]) for i,description in enumerate(descriptions)]
  with patch.object(questcombat,'overview',return_value=quests):
   rows=questcombat.conditions({},dict(serverTime=1,roster=[dict(definition='ANAKINKNIGHT')]))
  self.assertEqual([row['kind'] for row in rows],['manual-gac']*len(descriptions))
  self.assertTrue(all(not row['available'] for row in rows),rows)
  self.assertTrue(all('Grand Arena battle execution' in row['reason'] for row in rows),rows)
 def test_quest_pass_stops_when_no_progress_and_never_recurses_into_quest_steps(self):
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1,currencies=[],roster=[])
  s=Session();empty=(s.account(),dict(results=[]));calls=[]
  def smart_run(session,payload,progress):calls.append(payload);return empty
  with patch.object(questcomplete.objectives,'overview',return_value=[]),patch.object(questcomplete.objectives,'run',return_value=empty),patch.object(questcomplete.questcombat,'run',return_value=empty),patch.object(questcomplete.smart,'run',side_effect=smart_run):_,r=questcomplete.run(s,{},lambda _:None)
  self.assertEqual(len(calls),1);self.assertNotIn('quests',calls[0]['steps']);self.assertTrue(r['reason']);self.assertEqual(r['crystalsSpent'],0)
 def test_prioritize_quests_skips_resource_preparation(self):
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1,currencies=[],roster=[])
  s=Session();empty=(s.account(),dict(results=[]))
  with patch.object(questcomplete.objectives,'overview',return_value=[]),patch.object(questcomplete.objectives,'run',return_value=empty),patch.object(questcomplete.questcombat,'run',return_value=empty),patch.object(questcomplete.smart,'run',return_value=empty),patch.object(questcomplete.scavenger,'run',side_effect=AssertionError('scavenging must be skipped')),patch.object(questcomplete.objective_resources,'needs',side_effect=AssertionError('material planning must be skipped')),patch.object(questcomplete.upgrades,'run',side_effect=AssertionError('upgrades must be skipped')),patch.object(questcomplete.modquests,'run',side_effect=AssertionError('mod upgrades must be skipped')):
   _,result=questcomplete.run(s,dict(prioritizeQuests=True,crystalLimit=300),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['crystalLimit'],300);self.assertEqual(result['creditsSpent'],0)
 def test_repeat_combat_option_controls_quest_battle_limit(self):
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1,currencies=[],roster=[])
  for repeat,expected in ((True,100),(False,1)):
   with self.subTest(repeat=repeat):
    s=Session();empty=(s.account(),dict(results=[]));calls=[]
    def combat(session,payload,progress,**kwargs):calls.append(payload);return empty
    with patch.object(questcomplete.objectives,'overview',return_value=[]),patch.object(questcomplete.objectives,'run',return_value=empty),patch.object(questcomplete.questcombat,'run',side_effect=combat),patch.object(questcomplete.smart,'run',return_value=empty):
     _,result=questcomplete.run(s,dict(prioritizeQuests=True,repeatCombat=repeat,maxPasses=1),lambda _:None)
    self.assertEqual([c['maxBattles'] for c in calls],[expected,expected]);self.assertIsNone(result['error'])
 def test_unconfirmed_battle_transport_failure_is_reported_without_retry(self):
  class Session:
   _initial={}
   calls=0
   def account(self):return dict(serverTime=1,roster=[],energy=[])
   def rpc(self,*args):self.calls+=1;raise TimeoutError()
  row=dict(id='q',parentId='q',description='Attempt to inflict Thermal Detonators 100 times',kind='effect-attempt',base='ZAMWESELL',requiredBases=['ZAMWESELL'],tag='featcounter_bomb_debuff',category='selftag_zamwe',remaining=10,current=0,target=10,available=True)
  s=Session()
  with patch.object(questcombat,'conditions',return_value=[row]),patch.object(questcombat,'battle_plan',return_value=dict(identifier=b'node',squad=b'squad',id='1-A')):
   _,result=questcombat.run(s,dict(maxBattles=10),lambda _:None)
  self.assertEqual(s.calls,1)
  self.assertIn('TimeoutError',result['error'])
  self.assertEqual(result['results'][0]['status'],'battle-unconfirmed')

if __name__=='__main__':unittest.main()
