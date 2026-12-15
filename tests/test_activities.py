import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
from activities import bronzium_quote,credit_shipments,ENERGY_IDS,challenge_options,coliseum_plan,spend_ally_points
from battles import retreat_payload
class ActivityTest(unittest.TestCase):
 def test_completed_challenge_dailies_do_not_fetch_events(self):
  from activities import run_challenge_dailies
  class Session:
   def account(self):return dict(dailies=[])
   def rpc(self,*args):raise AssertionError('No challenge work needs an event request')
  self.assertEqual(run_challenge_dailies(Session())[1],[])
 def test_server_energy_names_include_fleet_and_cantina(self):
  self.assertEqual(ENERGY_IDS['SHIP_PVE'],3)
  self.assertEqual(ENERGY_IDS['CANTINA_PVE'],5)
 def test_retreat_preserves_server_battle_data_and_reports_no_victory(self):
  battle=field(1,123)+field(10,2);request=decode(retreat_payload(battle,2))
  self.assertEqual(first(request,3),3)
  self.assertEqual(first(request,7),2)
  self.assertEqual(first(decode(first(request,2)),4),battle)
 def test_coliseum_uses_current_boss_and_loaned_identifiers(self):
  initial={84:[field(1,'ERA11_ROGUEONE')],5:[field(1,field(1,'owned-moroff')+field(2,'MOROFF:THREE_STAR')+field(8,3)+field(9,1))]};plan=decode(coliseum_plan(initial,1796324500))
  self.assertEqual(first(plan,7),11)
  squad=decode(first(plan,4));self.assertEqual(len(squad[1]),5)
  for raw in squad[1]:
   cell=decode(raw)
   if first(cell,1)!=b'owned-moroff':self.assertEqual(first(cell,1),first(cell,2));self.assertTrue(first(cell,1).endswith(b':LOANED'))
  self.assertIsNone(coliseum_plan(initial,1796410550))
  self.assertIsNone(coliseum_plan(initial,1))
 def test_stopping_bronzium_does_not_submit_another_purchase(self):
  class Session:
   _initial={18:[field(1,field(1,'premium-pack-silver')+field(2,field(1,4)+field(2,250)))]}
   def account(self):return {'currencies':[dict(type=4,quantity=1000)]}
   def rpc(self,*args):raise AssertionError('A stopped batch must not make a purchase')
  _,result=spend_ally_points(Session(),cancelled=lambda:True)
  self.assertEqual(result['spent'],0);self.assertTrue(result['cancelled'])
 def test_challenges_use_only_active_events_with_three_star_progress(self):
  parent=field(1,'EVENTS')+field(2,'CHALLENGES')+field(3,'CREDIT')+field(4,4)
  identifier=parent+field(5,'DIFF02')
  def event(start,end):return {1:[field(1,'challenge_CREDIT')+field(10,field(1,'instance')+field(2,start*1000)+field(3,end*1000)+field(7,parent))]}
  initial={62:[field(1,identifier)+field(2,7)]}
  self.assertEqual(len(challenge_options(initial,event(1700000010,1700000200),1700000100)),1)
  self.assertEqual(challenge_options(initial,event(1700000110,1700000200),1700000100),[])
  self.assertEqual(challenge_options({62:[field(1,identifier)+field(2,6)]},event(1700000010,1700000200),1700000100),[])
  self.assertEqual(challenge_options(initial,event(1700000010,1700000200),1700000100,True),[])
 def test_bronzium_quote_is_ally_points_only_with_fixed_cost(self):
  def initial(price):return {18:[field(1,field(1,'premium-pack-silver')+field(2,field(1,4)+field(2,price))+field(6,10))]}
  p={'currencies':[dict(type=4,quantity=1234)]};q=bronzium_quote(initial(250),p)
  self.assertEqual((q['cards'],q['remainder'],q['batchSize']),(4,234,10));self.assertFalse(bronzium_quote(initial(300),p)['available'])
 def test_daily_shipments_exclude_crystal_prices_and_purchased_items(self):
  def item(id,currency='GRIND',price=2000,purchased=0):return field(12,id)+field(14,field(1,currency)+field(2,3)+field(4,price)+field(5,price))+field(17,purchased)
  initial={18:[field(10,field(1,2)+field(2,item('credit'))+field(2,item('crystals','PREMIUM'))+field(2,item('bought',purchased=1))+field(2,item('expensive',price=10001)))]}
  self.assertEqual([i['id'] for i in credit_shipments(initial,100)],['credit'])
if __name__=='__main__':unittest.main()
