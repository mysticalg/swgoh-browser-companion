import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode
import traincraft

class PromotionTests(unittest.TestCase):
 def quote(self,stars,shards,target=7,base='WAMPA'):
  return traincraft.promotion(decode(field(8,stars)),base,target,{'unitshard_'+base:shards})
 def test_instant_promotion_quotes_cumulative_shards(self):
  q=self.quote(2,55);self.assertEqual(q['target'],4);self.assertEqual(q['materials'],[dict(id='unitshard_WAMPA',quantity=55)]);self.assertEqual(q['credits'],0)
  q=self.quote(2,54);self.assertEqual(q['target'],3);self.assertEqual(q['materials'][0]['quantity'],25)
 def test_server_can_exceed_minimum_quest_target(self):
  q=self.quote(2,120,3);self.assertEqual(q['target'],5);self.assertEqual(q['requestedTarget'],3);self.assertEqual(q['materials'][0]['quantity'],120)
 def test_maximum_stars_and_held_inventory(self):
  q=self.quote(1,1000);self.assertEqual(q['target'],7);self.assertEqual(q['materials'][0]['quantity'],320)
  self.assertIsNone(self.quote(7,1000));self.assertIsNone(self.quote(2,24));self.assertIsNone(self.quote(4,1000,4))
 def test_ship_uses_its_native_recipe_chain_too(self):
  base=next(b for b in traincraft.DATA['promotionChains'] if b.startswith('CAPITAL'))
  q=self.quote(4,150,7,base);self.assertEqual(q['target'],6);self.assertEqual(q['materials'],[dict(id='unitshard_'+base,quantity=150)])
 def test_missing_later_cost_prevents_an_unsafe_partial_quote(self):
  with patch.dict(traincraft.DATA,{'promotionChains':{'WAMPA':{'2':dict(materials=[dict(id='unitshard_WAMPA',quantity=25)])}}}):
   self.assertIsNone(self.quote(2,100))
 def test_ordinary_promotion_does_not_need_uncaptured_unit_specific_cost(self):
  with patch.dict(traincraft.DATA,{'promotion':{}}):self.assertEqual(self.quote(2,55)['target'],4)

if __name__=='__main__':unittest.main()
