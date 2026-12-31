"""Mod-energy eligibility and explicit inherited refill ceilings stay bounded."""
import copy
import unittest
from unittest.mock import patch
from test_bounty_contracts import Server, QUEST, combat, contracts, squad, decode, field
import energy_refills
import grand_arena_quests
import inbox

MOD_KEY='C01MB:M01:N01:5:Mi01'
MOD_IDENTIFIER=b''.join(field(tag,value)for tag,value in enumerate(('C01MB','M01','N01',5,'Mi01'),1))


class ModContractRoutes(unittest.TestCase):
 def fixture(self):
  server=Server(saved=99)
  server._initial[62].append(field(1,MOD_IDENTIFIER)+field(2,7))
  server.profile['energy']=[dict(type=1,current=0),dict(type=5,current=0),dict(type=6,current=10)]
  server.party=squad(*decode(server.party)[1],kind=31)
  row,=combat.conditions(server._initial,server.account())
  return server,row

 def test_mod_plan_uses_native_squad_type_and_exact_cost_when_other_energy_empty(self):
  server,row=self.fixture()
  with patch.object(combat,'event_squad',return_value=server.party)as select,patch.object(inbox,'farm_capacity',return_value=(True,None)):
   planned=combat.battle_plan(server,server.profile,row)
  self.assertEqual((planned['id'],planned['cost'],planned['energyType'],planned['squadType']),(MOD_KEY,10,6,31))
  self.assertEqual(select.call_args.args[2],31)
  self.assertTrue(planned['contractProof']['squadVerified'])
  self.assertEqual(set(contracts.effect_stats(planned['contractProof'],planned['squad'])),contracts.REQUIRED_TAGS)

 def test_mod_plan_preserves_three_star_and_storage_capacity_guards(self):
  server,row=self.fixture()
  with patch.object(combat,'event_squad',return_value=server.party),patch.object(inbox,'mod_drop_node',return_value=True),patch.object(inbox,'farm_capacity',return_value=(False,'Full')):
   self.assertIsNone(combat.battle_plan(server,server.profile,row))
  server._initial[62][-1]=field(1,MOD_IDENTIFIER)+field(2,3)
  with patch.object(combat,'event_squad',return_value=server.party),patch.object(inbox,'farm_capacity',return_value=(True,None)):
   self.assertIsNone(combat.battle_plan(server,server.profile,row))

 def test_mod_energy_must_cover_actual_ten_energy_price(self):
  server,row=self.fixture()
  server.profile['energy'][-1]['current']=9
  with patch.object(combat,'event_squad',return_value=server.party),patch.object(inbox,'farm_capacity',return_value=(True,None)):
   self.assertIsNone(combat.battle_plan(server,server.profile,row))

 def test_mod_win_still_uses_one_report_and_the_exact_saved_checkpoint(self):
  server,row=self.fixture()
  with patch.object(combat,'event_squad',return_value=server.party),patch.object(inbox,'farm_capacity',return_value=(True,None)),patch.object(combat,'emit'),patch.object(grand_arena_quests,'pending',return_value=False),patch.object(combat.campaign_enemies,'capture',return_value={'units':[]}):
   _,result=combat.run(server,dict(questId=QUEST,maxBattles=100,crystalLimit=0),lambda _:None,enrich_result=False)
  self.assertEqual(server.saved,100)
  self.assertEqual((server.count('BattleStart'),server.count('BattleFinish')),(1,1))
  self.assertEqual([(r['before'],r['current'])for r in result['results']],[(99,100)])
  self.assertEqual(result['crystalsSpent'],0)

 def test_direct_quest_options_install_explicit_fifty_caps_and_restore_outer_policy(self):
  server,row=self.fixture()
  seen=[]
  def no_plan(*args,**kwargs):
   seen.append(copy.deepcopy(energy_refills.current()))
   return None
  self.assertIsNone(energy_refills.current())
  with patch.object(combat,'battle_plan',side_effect=no_plan),patch.object(grand_arena_quests,'pending',return_value=False),patch.object(combat,'emit'):
   _,result=combat.run(server,dict(questId=QUEST,maxBattles=1,crystalLimit=150,autoEnergyRefills=True,energyRefillMax=50,cantinaRefillMax=50),lambda _:None,enrich_result=False)
  self.assertTrue(seen)
  self.assertTrue(all(p['enabled']and p['normal']==50 and p['cantina']==50 for p in seen))
  self.assertIsNone(energy_refills.current())
  self.assertEqual(server.calls,[])
  self.assertEqual(result['crystalsSpent'],0)

 def test_disabled_direct_refills_do_not_reach_funding(self):
  server,row=self.fixture()
  with patch.object(combat,'battle_plan',return_value=None),patch.object(energy_refills,'refill')as funding,patch.object(grand_arena_quests,'pending',return_value=False),patch.object(combat,'emit'):
   combat.run(server,dict(questId=QUEST,maxBattles=1,crystalLimit=150,autoEnergyRefills=False,energyRefillMax=50,cantinaRefillMax=50),lambda _:None,enrich_result=False)
  funding.assert_not_called()
  self.assertEqual(server.calls,[])


if __name__=='__main__':unittest.main()
