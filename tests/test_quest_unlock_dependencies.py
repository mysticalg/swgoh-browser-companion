import sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import quest_unlock_dependencies as deps,questcombat,objective_resources,objectives,unlocks
from protocol import field

def recipe(base,**extra):
 return dict(dict(base=base,name=base,type=1,stars=2,recipe='create_'+base,unlockLevel=1,craftRequirement=None,requiredEraLevel=0,ingredients=[dict(id='unitshard_'+base,type=7,minQuantity=25,maxQuantity=25),dict(id='GRIND',type=3,minQuantity=100,maxQuantity=100)]),**extra)
def initial(held=None):return {21:[field(1,'test')+field(3,1)],5:[b''.join(field(5,field(1,'unitshard_'+base)+field(2,quantity)) for base,quantity in (held or {}).items())]}
def profile(*owned):return dict(serverTime=1,level=85,currencies=[dict(type=1,quantity=500)],energy=[],roster=[dict(definition=base) for base in owned])
def row(base='GREEDO',**extra):return dict(dict(kind='squad-win',requiredBases=[base]),**extra)

class QuestUnlockDependencyTests(unittest.TestCase):
 def test_exact_missing_actor_uses_native_activation_rarity_and_absolute_shard_threshold(self):
  state=initial({'GREEDO':10})
  with patch.object(questcombat,'conditions',return_value=[row()]),patch.object(unlocks,'UNITS',[recipe('GREEDO')]),patch.object(objective_resources,'requirements',return_value=[]),patch.object(objectives,'overview',return_value=[]):
   plans=deps.plans(state,profile());needed=objective_resources.needs(state,profile(),'',include_quests=True)
  self.assertEqual([(r['base'],r['kind'],r['target']) for r in plans],[('GREEDO','star',2)])
  self.assertEqual(needed,{'unitshard_GREEDO':25}) # 15 missing; not 25 additional or 7-star investment.
 def test_owned_characters_and_disabled_quest_dependency_scope_add_no_shards(self):
  with patch.object(questcombat,'conditions',return_value=[row()]),patch.object(unlocks,'UNITS',[recipe('GREEDO')]):
   self.assertFalse(deps.plans(initial(),profile('GREEDO')))
  with patch.object(deps,'plans',side_effect=AssertionError('Quest scope disabled')),patch.object(objective_resources,'requirements',return_value=[]),patch.object(objectives,'overview',return_value=[]):
   self.assertEqual(objective_resources.needs(initial(),profile(),'',include_quests=False),{})
   self.assertEqual(objective_resources.needs(initial(),profile(),'selected',include_quests=True),{})
 def test_group_prefers_cleared_route_over_nearly_collected_but_locked_alternative(self):
  state=initial({'WICKET':24});node=dict(id='cleared',blocked=None,cost=8)
  name=deps.item_name('material','unitshard_CHIEFCHIRPA')
  q=row('WICKET',kind='enemy-and-squad',unlockCandidates=['WICKET','CHIEFCHIRPA'],unlockCount=1)
  with patch.object(questcombat,'conditions',return_value=[q]),patch.object(unlocks,'UNITS',[recipe('WICKET'),recipe('CHIEFCHIRPA')]),patch.object(farming:=deps.farming,'nodes',return_value=[node]) as scan,patch.dict(farming.DROPS,{'cleared':[name]}):
   plans=deps.plans(state,profile())
  self.assertEqual([r['base'] for r in plans],['CHIEFCHIRPA']);self.assertEqual(scan.call_count,1)
 def test_reuses_member_across_quests_and_never_prepares_every_alternative(self):
  q=row('GREEDO',unlockCandidates=['GREEDO','BOBAFETT'],unlockCount=1)
  with patch.object(questcombat,'conditions',return_value=[row(),q]),patch.object(unlocks,'UNITS',[recipe('GREEDO'),recipe('BOBAFETT')]),patch.object(deps.farming,'nodes',return_value=[]):
   self.assertEqual([r['base'] for r in deps.plans(initial(),profile())],['GREEDO'])
 def test_full_faction_prepares_only_the_missing_count_and_scans_routes_once(self):
  bases=['GREEDO','BOBAFETT','DENGAR'];q=row(kind='full-squad',unlockCandidates=bases,unlockCount=2)
  with patch.object(questcombat,'conditions',return_value=[q]),patch.object(unlocks,'UNITS',[recipe(b) for b in bases]),patch.object(deps.farming,'nodes',return_value=[]) as scan:
   plans=deps.plans(initial(),profile())
  self.assertEqual(len(plans),2);self.assertEqual(scan.call_count,1)
 def test_future_level_era_event_recipe_ship_and_premium_activation_are_not_planned(self):
  premium=recipe('GREEDO');premium['ingredients'][1]['id']='PREMIUM'
  cases=[recipe('GREEDO',stars=0),recipe('GREEDO',stars=True),recipe('GREEDO',unlockLevel=86),recipe('GREEDO',requiredEraLevel=1),recipe('GREEDO',craftRequirement={'id':'event'}),recipe('GREEDO',type=2),premium]
  for unit in cases:
   with self.subTest(unit=unit),patch.object(questcombat,'conditions',return_value=[row()]),patch.object(unlocks,'UNITS',[unit]):
    self.assertFalse(deps.plans(initial(),profile()))
 def test_pass_gated_and_mode_specific_rows_do_not_prepare_characters(self):
  with patch.object(questcombat,'conditions',return_value=[row(passGated=True),row(kind='manual-gac')]),patch.object(unlocks,'UNITS',[recipe('GREEDO')]):
   self.assertFalse(deps.plans(initial(),profile()))
 def test_current_era_actor_is_excluded_even_if_recipe_has_no_era_marker(self):
  state=initial();state[84]=[field(1,'era')]
  with patch.object(questcombat,'conditions',return_value=[row()]),patch.object(unlocks,'UNITS',[recipe('GREEDO')]),patch.dict(__import__('activities').ERAS,{'era':dict(units=['GREEDO'])}):
   self.assertFalse(deps.plans(state,profile()))
if __name__=='__main__':unittest.main()
