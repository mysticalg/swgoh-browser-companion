import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode
import traincraft,upgrades

class TrainingXpCapTests(unittest.TestCase):
 def quote(self):
  base='FIRSTORDERSPECIALFORCESPILOT'
  table=traincraft.DATA['xpTables'][traincraft.DATA['unitXpTables'][base]]
  cap=max(table.values())
  raw=decode(field(1,'pilot')+field(2,base+':THREE_STAR')+field(8,3)+field(9,84)+field(10,cap-1))
  row=traincraft.training(raw,base,85,{'xp-mat-five-star':1})
  row.update(unitId='pilot',base=base,name='First Order SF TIE Pilot')
  return raw,row,cap

 def test_whole_droid_cost_is_preserved_when_xp_caps_at_level_85(self):
  _,row,cap=self.quote()
  self.assertEqual(row['expectedXp'],cap)
  self.assertEqual(row['target'],85)
  self.assertEqual(row['materials'],[dict(id='xp-mat-five-star',quantity=1)])
  self.assertGreater(row['credits'],0)

 def test_capped_success_and_real_mismatches_are_distinguished_without_retry(self):
  _,quote,cap=self.quote()
  for level,xp,extra_cost,success in [(85,cap,0,True),(84,cap,0,False),(85,cap-1,0,False),(85,cap,1,False)]:
   with self.subTest(level=level,xp=xp,extra_cost=extra_cost):
    class Session:
     def __init__(self):self.calls=0;self._initial={5:[field(5,field(1,'xp-mat-five-star')+field(2,1))]}
     def account(self):return dict(serverTime=1,currencies=[dict(type=1,quantity=100000-self.calls*(quote['credits']+extra_cost)),dict(type=2,quantity=39)])
     def rpc(self,*args):
      self.calls+=1;self._initial={5:[field(1,field(1,'pilot')+field(9,level)+field(10,xp))]};return {}
    session=Session()
    with patch.object(upgrades,'quotes',side_effect=[[dict(quote)],[]]),patch.object(upgrades,'finish_snapshot',side_effect=lambda s,p:p):
     _,result=upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=100000),lambda _:None)
    self.assertEqual(session.calls,1)
    self.assertEqual(result['results'][0]['status'],'upgraded' if success else 'unverified')
    self.assertEqual(bool(result['error']),not success)
    if not success:self.assertEqual(result['results'][0]['expectedXp'],cap)

if __name__=='__main__':unittest.main()
