import sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import objectives,questcombat,unlocks
from protocol import field

def recipe(base,cost=100):
 return dict(base=base,name=base,type=1,stars=2,recipe='create_'+base,unlockLevel=1,craftRequirement=None,requiredEraLevel=0,ingredients=[dict(id='unitshard_'+base,type=7,minQuantity=25,maxQuantity=25),dict(id='GRIND',type=3,minQuantity=cost,maxQuantity=cost)])
def state(*bases):return {5:[b''.join(field(5,field(1,'unitshard_'+base)+field(2,25)) for base in bases)]}
def quest(id='q',description='Attempt to inflict Thermal Detonators 100 times',**extra):return dict(id=id,claimed=False,ready=False,target=100,current=0,description=description,**extra)
def profile(*owned):return dict(serverTime=1,level=85,currencies=[dict(type=1,quantity=500)],roster=[dict(definition=base) for base in owned])

class QuestPrerequisiteUnlockTests(unittest.TestCase):
 def test_missing_effect_owner_selects_only_one_affordable_native_alternative(self):
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[quest()]),patch.dict(questcombat.EFFECT_ABILITIES,{'featcounter_bomb_debuff':[dict(unit='GREEDO'),dict(unit='DENGAR')]}),patch.object(unlocks,'UNITS',[recipe('GREEDO',200),recipe('DENGAR',100)]):
   rows=questcombat.conditions(state('GREEDO','DENGAR'),profile())
   self.assertEqual(set(rows[0]['unlockCandidates']),{'GREEDO','DENGAR'})
   self.assertFalse(rows[0]['available'])
   self.assertEqual(objectives.unlock_targets(state('GREEDO','DENGAR'),profile()),{'DENGAR'})
 def test_reuses_one_selected_owner_across_quests_and_requires_owned_shards(self):
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[quest('a'),quest('b')]),patch.dict(questcombat.EFFECT_ABILITIES,{'featcounter_bomb_debuff':[dict(unit='GREEDO'),dict(unit='DENGAR')]}),patch.object(unlocks,'UNITS',[recipe('GREEDO'),recipe('DENGAR')]):
   self.assertEqual(objectives.unlock_targets(state('GREEDO'),profile()),{'GREEDO'})
   self.assertEqual(objectives.unlock_targets(state(),profile()),set())
 def test_owned_effect_owner_does_not_activate_another(self):
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[quest()]),patch.dict(questcombat.EFFECT_ABILITIES,{'featcounter_bomb_debuff':[dict(unit='GREEDO'),dict(unit='DENGAR')]}):
   rows=questcombat.conditions(state('DENGAR'),profile('GREEDO'))
   self.assertTrue(rows[0]['available']);self.assertEqual(rows[0]['unlockCandidates'],[])
   self.assertEqual(objectives.unlock_targets(state('DENGAR'),profile('GREEDO')),set())
 def test_named_ability_owner_is_recovered_from_native_ability_metadata(self):
  q=quest(description='Use Sweeping Barrage 5 times')
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[q]),patch.dict(questcombat.DATA['abilities'],{'sweeping barrage':[dict(unit='MOROFF',tags=['specialskill_MOROFF01'],ability='specialskill_MOROFF01')]}),patch.object(unlocks,'UNITS',[recipe('MOROFF')]):
   self.assertEqual(objectives.unlock_targets(state('MOROFF'),profile()),{'MOROFF'})
 def test_healing_immunity_uses_owned_campaign_actor_before_active_era_owner(self):
  initial={84:[field(1,'era')]};q=quest(description='Attempt to inflict Healing Immunity 10 times')
  with patch.object(questcombat,'overview',return_value=[q]),patch.dict(questcombat.ERAS,{'era':dict(units=['EDRIOTWOTUBES'])}),patch.dict(questcombat.DATA,{'effectAbilities':[dict(unit='EDRIOTWOTUBES',effect='health_recovery_immunity'),dict(unit='ANAKINKNIGHT',effect='health_recovery_immunity')]}):
   row=questcombat.conditions(initial,profile('EDRIOTWOTUBES','ANAKINKNIGHT'))[0]
   self.assertEqual(row['base'],'ANAKINKNIGHT');self.assertTrue(row['available'],row['reason'])
   era_only=questcombat.conditions(initial,profile('EDRIOTWOTUBES'))[0]
   self.assertFalse(era_only['available']);self.assertIn('active-Era',era_only['reason'])
 def test_preferred_effect_owner_never_overrides_campaign_eligibility(self):
  choices=[dict(unit='ZAMWESELL'),dict(unit='GREEDO')]
  self.assertEqual(questcombat.owned_ability_owner(choices,{'ZAMWESELL','GREEDO'},{'ZAMWESELL'},('ZAMWESELL',))['unit'],'GREEDO')
 def test_full_squad_selects_affordable_missing_members_instead_of_first_catalogue_entries(self):
  bases=['IG86SENTINELDROID','IG88','R2D2_LEGENDARY','C3POLEGENDARY','CHOPPERS3','HK47']
  q=quest(description='Win with a full squad of Droids')
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[q]),patch.object(questcombat,'group_units',side_effect=lambda group,owned=None:(bases if owned is None else [b for b in bases if b in owned],'species_droid')),patch.object(unlocks,'UNITS',[recipe(b) for b in bases]):
   targets=objectives.unlock_targets(state('CHOPPERS3','HK47'),profile(*bases[:3]))
   self.assertEqual(targets,{'CHOPPERS3','HK47'})
 def test_owned_era_only_effect_owner_does_not_hide_affordable_campaign_alternative(self):
  initial=state('ANAKINKNIGHT');initial[84]=[field(1,'era')]
  q=quest(description='Attempt to inflict Healing Immunity 10 times')
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[q]),patch.dict(questcombat.ERAS,{'era':dict(units=['EDRIOTWOTUBES'])}),patch.dict(questcombat.DATA,{'effectAbilities':[dict(unit='EDRIOTWOTUBES',effect='health_recovery_immunity'),dict(unit='ANAKINKNIGHT',effect='health_recovery_immunity')]}),patch.object(unlocks,'UNITS',[recipe('ANAKINKNIGHT')]):
   self.assertEqual(objectives.unlock_targets(initial,profile('EDRIOTWOTUBES')),{'ANAKINKNIGHT'})
 def test_any_kx_droid_selects_affordable_k2so_instead_of_remaining_blocked(self):
  q=quest(description='Win 10 battles with any KX-series Droid in your squad')
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[q]),patch.object(unlocks,'UNITS',[recipe('K2SO')]):
   row=questcombat.conditions(state('K2SO'),profile())[0]
   self.assertIn('K2SO',row['unlockCandidates'])
   self.assertEqual(objectives.unlock_targets(state('K2SO'),profile()),{'K2SO'})
 def test_enemy_faction_quest_can_unlock_an_affordable_ewok_instead_of_locked_wicket(self):
  q=quest(description='Defeat 10 Stormtroopers with Ewoks')
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[q]),patch.object(unlocks,'UNITS',[recipe('CHIEFCHIRPA')]):
   self.assertEqual(objectives.unlock_targets(state('CHIEFCHIRPA'),profile()),{'CHIEFCHIRPA'})
 def test_faction_kill_and_damage_quests_select_only_one_missing_member(self):
  for desc in ('Defeat 100 enemies with Scoundrels','Deal 1000 damage with Scoundrels'):
   with self.subTest(desc=desc),patch.object(objectives,'upgrade_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[quest(description=desc)]),patch.object(unlocks,'UNITS',[recipe('ADMINISTRATORLANDO'),recipe('BOBAFETT')]):
    targets=objectives.unlock_targets(state('BOBAFETT'),profile())
    self.assertEqual(targets,{'BOBAFETT'})
 def test_any_version_survival_quest_can_unlock_the_affordable_version(self):
  q=quest(description='Win 5 battles with any version of The Mandalorian surviving')
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[q]),patch.object(unlocks,'UNITS',[recipe('THEMANDALORIANBESKARARMOR')]):
   self.assertEqual(objectives.unlock_targets(state('THEMANDALORIANBESKARARMOR'),profile()),{'THEMANDALORIANBESKARARMOR'})
 def test_ship_ability_owners_are_not_selected_for_character_campaign_quests(self):
  choices=[dict(unit='SITHFIGHTER'),dict(unit='ANAKINKNIGHT')]
  self.assertEqual(questcombat.owned_ability_owner(choices,{'SITHFIGHTER','ANAKINKNIGHT'})['unit'],'ANAKINKNIGHT')
  self.assertIsNone(questcombat.owned_ability_owner(choices,{'SITHFIGHTER'}))
 def test_pass_gated_and_active_era_alternatives_are_not_activated(self):
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[quest(passGated=True)]):
   self.assertEqual(objectives.unlock_targets(state('GREEDO'),profile()),set())
  initial=state('GREEDO');initial[84]=[field(1,'era')]
  with patch.object(objectives,'upgrade_targets',return_value=[]),patch.object(questcombat,'overview',return_value=[quest()]),patch.dict(questcombat.EFFECT_ABILITIES,{'featcounter_bomb_debuff':[dict(unit='GREEDO')]}),patch.dict(questcombat.ERAS,{'era':dict(units=['GREEDO'])}),patch.object(unlocks,'UNITS',[recipe('GREEDO')]):
   self.assertEqual(objectives.unlock_targets(initial,profile()),set())
if __name__=='__main__':unittest.main()
