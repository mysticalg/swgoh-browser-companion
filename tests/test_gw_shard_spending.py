import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import credit_policy,objective_resources as resources,shop
from protocol import field
class GalacticWarSpendingTests(unittest.TestCase):
 def test_full_token_budget_and_explicit_zero(self):
  p=dict(currencies=[dict(type=14,quantity=800)])
  self.assertEqual(credit_policy.remaining('balance',p,14,400),800)
  self.assertEqual(credit_policy.remaining(600,p,14,400),200)
  self.assertEqual(credit_policy.shop_limits({'14':0},shop.CURRENCIES.values(),defaults=False),{'14':0})
  with self.assertRaises(ValueError):credit_policy.validate('balance',2)
 def test_only_known_nonmaxed_characters_and_ships_are_needed(self):
  catalogue=[dict(base=b,type=t,stars=1,ingredients=[dict(type=7,id='unitshard_'+b,minQuantity=10,maxQuantity=10)]) for b,t in [('CHAR',1),('SHIP',2),('MAX',1)]]
  initial={5:[field(1,field(2,'MAX:SEVEN_STAR')+field(8,7))]}
  offers=[dict(currency=14,iconType=7,iconId='unitshard_'+b) for b in ('CHAR','SHIP','MAX','UNKNOWN')]+[dict(currency=14,iconType=11,iconId='gear'),dict(currency=1,iconType=7,iconId='unitshard_OTHER')]
  with patch.object(shop,'offers',return_value=offers),patch.object(resources.unlocks,'UNITS',catalogue),patch.object(resources.legends,'PROMOTION',{'1':15,'2':25,'3':30,'4':65,'5':85,'6':100}):
   self.assertEqual(resources.galactic_war_needs(initial,{}),{'unitshard_CHAR':330,'unitshard_SHIP':330})
if __name__=='__main__':unittest.main()
