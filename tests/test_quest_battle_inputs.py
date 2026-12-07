import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import quest_battle_inputs as capture
from protocol import field,decode,first

IDENTIFIER=field(1,'C01D')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi01')

class Session:
 def __init__(self):
  unit=field(1,'test-zam')+field(2,'ZAMWESELL:FOUR_STAR')+field(8,4)+field(9,85)+field(19,1)
  self._initial={62:[field(1,IDENTIFIER)+field(2,7)],5:[field(1,unit)]};self.calls=[];self.energy=100
 def account(self):return dict(serverTime=1,energy=[dict(type=1,current=self.energy)],currencies=[dict(type=2,quantity=64)],roster=[])
 def rpc(self,service,method,payload=b''):
  self.calls.append((method,decode(payload)))
  if method=='BattleStart':self.energy-=6;return {1:[field(1,123)+field(10,0)]}
  if method=='BattleFinish':return {}
  raise AssertionError(method)

class QuestBattleInputsTests(unittest.TestCase):
 def run_capture(self,s,limit=6):
  with patch.object(capture.journey_stats,'resolve',return_value=dict(playerStatsReady=True,enemyPoolsReady=True)):
   return capture.capture(s,dict(questId='ANNIVERSARY_QUEST_5B_1',energyLimit=limit),lambda value:None)
 def test_one_entry_uses_exact_quote_and_reports_retreat_not_a_win(self):
  s=Session();_,result=self.run_capture(s)
  self.assertEqual([m for m,_ in s.calls],['BattleStart','BattleFinish'])
  squad=decode(first(s.calls[0][1],4));self.assertEqual(len(squad[1]),1)
  self.assertEqual(first(s.calls[1][1],3),3)
  self.assertEqual(result['crystalsSpent'],0);self.assertEqual(result['energyUsed'],6)
  self.assertTrue(result['results'][0]['retreatConfirmed']);self.assertFalse(result['results'][0]['questProgressVerified'])
  self.assertIn('ANNIVERSARY_QUEST_5B_1',s._quest_battle_packets)
 def test_no_implicit_energy_authorization_or_refill(self):
  s=Session();_,result=self.run_capture(s,limit=0)
  self.assertEqual(s.calls,[]);self.assertEqual(result['results'][0]['status'],'blocked')
 def test_adapter_failure_still_retreats_and_retains_original_input(self):
  s=Session()
  with patch.object(capture.journey_state,'adapt',side_effect=ValueError('unsupported input')):
   _,result=self.run_capture(s)
  self.assertEqual([m for m,_ in s.calls],['BattleStart','BattleFinish'])
  self.assertIn('could not decode',result['error']);self.assertTrue(result['results'][0]['retreatConfirmed'])
 def test_internal_capture_does_not_appear_in_the_product_action_menu(self):
  import actions
  self.assertIn('quests.captureBattleInputs',actions.ACTIONS)
  self.assertNotIn('quests.captureBattleInputs',{row['id'] for row in actions.descriptors()})
 def test_unsupported_stats_do_not_erase_confirmed_retreat_or_energy_receipt(self):
  s=Session()
  with patch.object(capture.journey_stats,'resolve',side_effect=ValueError('new native stat layout')):
   _,result=capture.capture(s,dict(questId='ANNIVERSARY_QUEST_5B_1',energyLimit=6),lambda value:None)
  self.assertIn('stat derivation',result['error']);self.assertEqual(result['energyUsed'],6)
  self.assertTrue(result['results'][0]['retreatConfirmed']);self.assertFalse(result['results'][0]['playerStatsReady'])

if __name__=='__main__':unittest.main()
