import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,text,first
import questcombat as q

MOD='C01MB:M01:N01:5:Mi01';LIGHT='C01L:M01:N01:4:Mi01'
def identifier(key):
 c,m,n,d,i=key.split(':');return field(1,c)+field(2,m)+field(3,n)+field(4,int(d))+field(5,i)
def session(keys=(MOD,),progress=7,base='GREEDO'):
 unit=field(1,'ownedGreedo')+field(2,base+':SEVEN_STAR')+field(8,7)+field(9,85)+field(19,1)
 return type('Session',(),{'_initial':{5:[field(1,unit)],62:[field(1,identifier(key))+field(2,progress) for key in keys]}})()
def profile(mod=10,regular=0):return dict(serverTime=1,currencies=[dict(type=2,quantity=1000)],energy=[dict(type=6,current=mod),dict(type=1,current=regular)])
def row(**changes):return dict(kind='squad-win',base='GREEDO',requiredBases=['GREEDO'],remaining=1,**changes)
class ModQuestRouteTests(unittest.TestCase):
 def setUp(self):
  self.entries=patch.object(q,'ENTRY',{key:dict(combat=1,requirements=[],supplied=False) for key in (MOD,LIGHT)});self.entries.start()
 def tearDown(self):self.entries.stop()
 def test_cleared_mod_battle_uses_mod_energy_and_real_owned_character(self):
  plan=q.battle_plan(session(),profile(),row(link='CAMPAIGN?element_id=C01L:M01:NORMAL_DIFF:N01'))
  self.assertEqual((plan['id'],plan['energyType'],plan['cost']),(MOD,6,10))
  self.assertEqual(text(decode(first(decode(plan['squad']),1)),1),'ownedGreedo')
  self.assertEqual(first(decode(plan['squad']),4),31) # Native SQUADSTATMODBATTLES.
 def test_explicit_campaign_requirement_is_never_replaced_with_mod_battle(self):
  self.assertIsNone(q.battle_plan(session(),profile(),row(battleCampaign='C01L')))
 def test_enemy_specific_quest_keeps_native_enemy_routes(self):
  target=dict(kind='enemy-defeat',remaining=20,enemyCategory='species_droid',enemyMissionCandidates=[MOD])
  self.assertIsNone(q.battle_plan(session(),profile(),target))
 def test_locked_or_incomplete_mod_nodes_are_not_used(self):
  for progress in (1,2,3,4,5,6):self.assertIsNone(q.battle_plan(session(progress=progress),profile(),row()))
 def test_stored_mod_energy_and_refill_budget_are_respected(self):
  self.assertIsNone(q.battle_plan(session(),profile(mod=9),row()))
  with patch('farming.refill_quote',return_value=dict(price=50)):
   self.assertIsNone(q.battle_plan(session(),profile(mod=9),row(),require_energy=False,refill_budget=0))
 def test_supplied_or_non_character_mod_entries_are_excluded(self):
  for entry in (dict(combat=1,requirements=[],supplied=True),dict(combat=2,requirements=[],supplied=False)):
   with patch.object(q,'ENTRY',{MOD:entry}):self.assertIsNone(q.battle_plan(session(),profile(),row()))
 def test_ordinary_cheaper_route_keeps_priority_when_its_squad_is_eligible(self):
  with patch.object(q,'event_squad',return_value=b'squad'):
   condition=row();condition.update(base='BADBATCHECHO',requiredBases=['BADBATCHECHO'])
   plan=q.battle_plan(session((MOD,LIGHT),base='BADBATCHECHO'),profile(regular=10),condition)
  self.assertEqual(plan['id'],LIGHT)
if __name__=='__main__':unittest.main()
