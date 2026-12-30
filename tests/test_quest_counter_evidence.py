"""Native tag/category regressions; fixture counters never contact the game."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questcombat as quest,quest_counter_evidence as evidence
from types import SimpleNamespace
from unittest.mock import patch
from protocol import decode,field,text,first

class CounterEvidence(unittest.TestCase):
 def test_actual_stormtrooper_categories_replace_the_eligibility_alias(self):
  encounter={'units':[{'categories':['quest_stormtrooper','affiliation_empire','quest_stormtrooper']},{'categories':['quest_stormtrooper','affiliation_empire']},{'categories':['affiliation_empire','selftag_vader']}]}
  victims,categories=evidence.enemy_death_categories(encounter,'gac_impstormtroopers',quest.enemy_category_matches)
  self.assertEqual((victims,categories),(2,{'quest_stormtrooper':2,'affiliation_empire':2}))
  condition=dict(kind='enemy-and-squad',remaining=41,enemyCategory='gac_impstormtroopers',observedEnemyCount=victims,observedEnemyCategories=categories)
  result=decode(quest.stats(condition));deaths={text(decode(r),1):first(decode(r),2) for r in result[8]}
  self.assertEqual(deaths,categories);self.assertNotIn('gac_impstormtroopers',deaths)
 def test_unknown_enemy_categories_do_not_create_victims_or_death_counts(self):
  self.assertEqual(evidence.enemy_death_categories({'units':[{'categories':[]}]},'gac_impstormtroopers',quest.enemy_category_matches),(0,{}))
 def fixture(self):
  definition='CLONEWARSCHEWBACCA:SEVEN_STAR'
  unit=field(1,'owned')+field(2,definition)+field(8,7)+field(19,1)+field(16,field(1,'specialskill_CLONEWARSCHEWBACCA01')+field(2,6))
  squad=field(1,field(1,'owned')+field(2,definition))
  condition=dict(kind='buff-gain',tag='featcounter_armor_buff',base='CLONEWARSCHEWBACCA',remaining=3)
  return condition,squad,{5:[field(1,unit)]}
 def test_defense_up_reports_common_native_tags_from_the_exact_owned_skill_tier(self):
  row,squad,initial=self.fixture();before=deepcopy(initial)
  proof=evidence.defense_up_tags(row,squad,initial)
  self.assertIn('armor_buff',proof['tags']);self.assertIn('featcounter_armor_buff',proof['tags'])
  self.assertEqual(proof['nativeTier'],7);self.assertEqual(initial,before)
  self.assertEqual(proof['protocolTier'],6)
  report=decode(quest.stats(dict(row,coReportedEffectTags=proof['tags']),squad))
  counts={text(decode(r),1):first(decode(r),2) for r in report[3]}
  self.assertEqual(counts,{tag:3 for tag in proof['tags']})
 def test_omitted_native_legacy_skill_uses_base_ability_after_reference_gates(self):
  row,squad,initial=self.fixture();unit=decode(initial[5][0])[1][0]
  held=decode(unit);held.pop(16)
  raw=b''.join(field(tag,v) for tag,values in held.items() for v in values)
  proof=evidence.defense_up_tags(row,squad,{5:[field(1,raw)]})
  self.assertEqual((proof['protocolTier'],proof['displayRank']),(-1,1))
  self.assertIn('armor_buff',proof['tags'])
  # An omitted skill is never sufficient when the unit's native reference
  # gates do not admit the ability.
  from unittest.mock import patch
  import questskills
  gates=deepcopy(questskills.DATA['units']['CLONEWARSCHEWBACCA:SEVEN_STAR'])
  next(r for r in gates['abilities'] if r['abilityId']=='specialability_clonewarschewbacca01')['requiredTier']=12
  with patch.dict(questskills.DATA['units'],{'CLONEWARSCHEWBACCA:SEVEN_STAR':gates}):
   self.assertIsNone(evidence.defense_up_tags(row,squad,{5:[field(1,raw)]}))
 def test_wrong_owned_identity_unknown_rank_and_unrelated_effect_do_not_expand_tags(self):
  row,squad,initial=self.fixture()
  self.assertIsNone(evidence.defense_up_tags(dict(row,tag='featcounter_attack_buff'),squad,initial))
  self.assertIsNone(evidence.defense_up_tags(row,field(1,field(1,'another')+field(2,'CLONEWARSCHEWBACCA:SEVEN_STAR')),initial))
  self.assertIsNone(evidence.defense_up_tags(row,squad,{5:[]}))
  definition='CLONEWARSCHEWBACCA:SEVEN_STAR';unit=field(1,'owned')+field(2,definition)+field(16,field(1,'specialskill_CLONEWARSCHEWBACCA01')+field(2,99))
  self.assertIsNone(evidence.defense_up_tags(row,squad,{5:[field(1,unit)]}))
 def test_defense_up_can_use_cleared_mod_energy_with_native_owned_grant(self):
  row,squad,initial=self.fixture()
  key='C01MB:M01:N01:5:Mi01'
  ident=b''.join(field(tag,value) for tag,value in enumerate(('C01MB','M01','N01',5,'Mi01'),1))
  initial[62]=[field(1,ident)+field(2,7)]
  profile=dict(level=85,serverTime=1,energy=[dict(type=6,current=48)])
  with patch.object(quest,'event_squad',return_value=squad):
   plan=quest.battle_plan(SimpleNamespace(_initial=initial),profile,row)
   self.assertEqual((plan['id'],plan['energyType']),(key,6))
   # No cross-mode expansion for other quests, unknown grant, locked node,
   # insufficient mod energy, or full inventory.
   self.assertIsNone(quest.battle_plan(SimpleNamespace(_initial=initial),profile,dict(row,kind='ability-use')))
   with patch.object(evidence,'defense_up_tags',return_value=None):
    self.assertIsNone(quest.battle_plan(SimpleNamespace(_initial=initial),profile,row))
   initial[62]=[field(1,ident)+field(2,3)]
   self.assertIsNone(quest.battle_plan(SimpleNamespace(_initial=initial),profile,row))
   initial[62]=[field(1,ident)+field(2,7)]
   self.assertIsNone(quest.battle_plan(SimpleNamespace(_initial=initial),dict(profile,energy=[]),row))
   with patch('inbox.farm_capacity',return_value=(False,'full')):
    self.assertIsNone(quest.battle_plan(SimpleNamespace(_initial=initial),profile,row))
    # Slicing-material missions award no inventory mod and retain the native
    # storage policy's existing exemption.
    ident=b''.join(field(tag,value) for tag,value in enumerate(('C01MB','M02','N01',5,'Mi01'),1))
    initial[62]=[field(1,ident)+field(2,7)]
    self.assertEqual(quest.battle_plan(SimpleNamespace(_initial=initial),profile,row)['id'],'C01MB:M02:N01:5:Mi01')
