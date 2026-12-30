"""Standard Smart covers whole GW and token spending despite old optional settings."""
import unittest
from contextlib import ExitStack
from unittest.mock import patch
import test_smart_daily_first as fixture
import smart

class StandardGalacticWar(unittest.TestCase):
 def run_account(self,steps,code,*,routine=None,pending=False):
  session=fixture.Session();session.profile['allyCode']=code
  session.profile['currencies'].append(dict(type=14,quantity=800))
  order=[];completed=[];purchases=[]
  def whole_board(s,progress,**options):
   order.append('whole board');completed.append(options)
   return s.account(),dict(results=[],error='Earlier battle needs confirmation' if pending else None,reconciliationNeeded=pending)
  def buy(s,payload,progress,needs=None):
   self.assertIn('whole board',order);self.assertEqual(payload['limits'],{'14':'balance'})
   self.assertEqual(needs,{'unitshard_NEEDED':100})
   purchases.append(payload);s.profile['currencies'][-1]['quantity']=0
   return s.account(),dict(results=[],spent={14:800},error=None)
  payload=dict(coliseumRoutine=False,merrickRoutine=False,steps=steps,autoResources=False,autoUpgrades=False,prioritizeQuests=True,crystalLimit=0,shopLimits={'14':0,'2':0})
  if routine is not None:payload['galacticWarRoutine']=routine
  with ExitStack() as stack:
   fixture.DailyFirstTests().patches(stack,session,order)
   stack.enter_context(patch.object(smart.war,'automatic',side_effect=whole_board))
   stack.enter_context(patch.object(smart.objective_resources,'galactic_war_needs',return_value={'unitshard_NEEDED':100}))
   stack.enter_context(patch.object(smart.shop,'buy',side_effect=buy))
   _,result=smart.run(session,payload,lambda _:None)
  return result,completed,purchases,session
 def test_all_alt_runs_include_full_board_and_tokens_without_shop_selection(self):
  for index in range(10):
   with self.subTest(alt=index):
    result,boards,buys,session=self.run_account(['free'],str(100000000+index))
    self.assertIsNone(result['error'],result);self.assertTrue(result['galacticWarRoutine'])
    self.assertEqual(boards,[{'include_daily':True}]);self.assertEqual(len(buys),1)
    self.assertEqual(session.profile['currencies'][-1]['quantity'],0)
 def test_daily_scope_still_runs_whole_board_with_claimed_daily_and_priority(self):
  result,boards,buys,_=self.run_account(['dailies'],'123456789')
  self.assertIsNone(result['error'],result);self.assertEqual(boards,[{'include_daily':True}]);self.assertEqual(len(buys),1)
 def test_explicit_internal_maintenance_scope_preserves_zero_and_no_gw(self):
  result,boards,buys,session=self.run_account(['free'],'123456789',routine=False)
  self.assertIsNone(result['error']);self.assertFalse(result['galacticWarRoutine'])
  self.assertEqual(boards,[]);self.assertEqual(buys,[]);self.assertEqual(session.profile['currencies'][-1]['quantity'],800)
 def test_unconfirmed_war_does_not_allow_following_token_mutations(self):
  result,boards,buys,_=self.run_account(['free'],'123456789',pending=True)
  self.assertTrue(result['error']);self.assertEqual(buys,[])
 def test_invalid_routine_flag_is_rejected(self):
  with self.assertRaises(ValueError):smart.run(fixture.Session(),dict(steps=[],galacticWarRoutine='yes'),lambda _:None)
if __name__=='__main__':unittest.main()
