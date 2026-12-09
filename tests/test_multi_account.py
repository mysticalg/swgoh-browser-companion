import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import multi_account as multi

class MultiAccountTests(unittest.TestCase):
 def test_crystal_budget_is_split_across_all_accounts(self):
  accounts=[dict(allyCode=f'{i:09d}',name=f'Alt {i}') for i in range(1,6)];seen=[]
  class Session:
   def __init__(self,record):self.record=record
   def account(self,compact=True):return dict(allyCode=self.record['allyCode'])
  def activity(path,payload,session,progress):
   seen.append(payload['crystalLimit']);return {},dict(crystalsSpent=payload['crystalLimit'])
  def load(ally_code):return {'endpoint':'https://example.invalid','authid':'x','token':'x','allyCode':ally_code}
  with patch.object(multi.session_store,'load',side_effect=load),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',side_effect=activity):
   result=multi.run('/api/action/smart.run',{'crystalLimit':300},accounts,lambda *_:None)
  self.assertEqual(sorted(seen),[60]*5);self.assertEqual(sum(seen),300)
  self.assertEqual(result['crystalLimit'],300);self.assertEqual(len(result['accounts']),5)

 def test_no_saved_accounts_and_unsupported_routes_are_rejected(self):
  with self.assertRaises(ValueError):multi.run('/api/action/smart.run',{},[],lambda *_:None)
  with self.assertRaises(ValueError):multi.run('/api/accounts/switch',{},[dict(allyCode='123456789')],lambda *_:None)

 def test_nested_crystal_limits_are_divided_but_other_shop_currencies_are_preserved(self):
  payload={'shopLimits':{'1':500,'2':101,'17':300}}
  one=multi._per_account_payload('/api/action/smart.run',payload,101,2,0)
  two=multi._per_account_payload('/api/action/smart.run',payload,101,2,1)
  self.assertEqual([one['shopLimits']['2'],two['shopLimits']['2']],[51,50])
  self.assertEqual(one['shopLimits']['1'],500);self.assertEqual(two['shopLimits']['17'],300)

if __name__=='__main__':unittest.main()
