import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import fleet,traincraft,objectives

BASE='SITHINFILTRATOR';OTHER='TIEFIGHTERIMPERIAL'
REQ=dict(base=BASE,name='Scimitar',kind='level',target=3)
class ShipSession:
 def __init__(self,wrong_cost=False):self.calls=[];self.quantity=0;self.wrong_cost=wrong_cost;self.reads=-1;self.account()
 def account(self):
  self.reads+=1
  def unit(base,id,level,xp):return field(1,id)+field(2,base+':THREE_STAR')+field(8,3)+field(9,level)+field(10,xp)
  self._initial={5:[field(1,unit(OTHER,'other',1,0))+field(1,unit(BASE,'target',1+self.quantity,self.quantity*10))+field(5,field(1,'shipdroid')+field(2,10-self.quantity))]}
  return dict(level=85,serverTime=1,roster=[dict(definition=BASE,level=1+self.quantity,stars=3),dict(definition=OTHER,level=1,stars=3)],currencies=[dict(type=1,quantity=500000),dict(type=2,quantity=39),dict(type=19,quantity=100-self.quantity-int(self.wrong_cost and bool(self.calls)))])
 def rpc(self,service,method,payload):
  self.calls.append((service,method,payload));request=decode(payload)
  if method!='TrainUnit' or text(request,1)!='target':raise AssertionError('Unrelated action')
  self.quantity+=sum(first(decode(raw),2) for raw in request.get(3,[]));return {}

class ShipQuestTrainingTests(unittest.TestCase):
 def setUp(self):
  self.data=patch.dict(traincraft.DATA,dict(unitXpTables={BASE:'standard-ship-xp-table'},xpTables={'standard-ship-xp-table':{'0':0,'1':10,'2':20}},trainingMaterials={'shipdroid':dict(xp=10,type=7)},trainingMultipliers={'ship':.1,'character':1}))
  self.data.start();self.addCleanup(self.data.stop)
 def run_ship(self,session,budget):
  with patch.object(fleet.unlocks,'unlock_quote',return_value=dict(units=[])),patch.object(fleet,'blueprints',side_effect=AssertionError('No shipment buys for quest training')),patch.object(fleet,'finish_snapshot',side_effect=lambda s,p:p):
   return fleet.run(session,dict(shipCreditLimit=budget),lambda _:None,requirements=[REQ])
 def test_only_required_ship_trains_using_ship_currency_and_owned_droids(self):
  for bad in (False,True):
   with self.subTest(wrong_cost=bad):
    session=ShipSession(bad);_,result=self.run_ship(session,100)
    self.assertEqual(len(session.calls),1);self.assertEqual(session.quantity,2)
    self.assertEqual(result['results'][0]['status'],'unverified' if bad else 'upgraded')
    self.assertEqual(bool(result['error']),bad)
 def test_zero_budget_stops_and_partial_budget_trains_only_affordable_levels(self):
  session=ShipSession();_,result=self.run_ship(session,0)
  self.assertEqual(session.calls,[]);self.assertEqual(result['shipCreditsSpent'],0)
  session=ShipSession();_,result=self.run_ship(session,1)
  self.assertEqual(len(session.calls),1);self.assertEqual(session.quantity,1)
  self.assertEqual(result['shipCreditsSpent'],1);self.assertEqual(result['results'][0]['currentLevel'],2)
 def test_wrapper_reports_actual_quest_counter_changes(self):
  session=ShipSession()
  def overview(*args):return [dict(id='shipquest',current=int(session.quantity>=2),tasks=[])]
  with patch.object(objectives,'upgrade_targets',return_value=[REQ]),patch.object(objectives,'overview',side_effect=overview),patch.object(fleet.unlocks,'unlock_quote',return_value=dict(units=[])),patch.object(fleet,'blueprints',side_effect=AssertionError('Unexpected shipments')),patch.object(fleet,'finish_snapshot',side_effect=lambda s,p:p):
   _,result=fleet.quest_upgrades(session,dict(shipCreditLimit=2),lambda _:None)
  self.assertEqual(result['questProgress'],[dict(questId='shipquest',before=0,current=1)])
  self.assertEqual(result['crystalsSpent'],0);self.assertEqual(result['results'][0]['status'],'upgraded')
  self.assertEqual(session.reads,2) # initial read and authoritative post-write check

if __name__=='__main__':unittest.main()
