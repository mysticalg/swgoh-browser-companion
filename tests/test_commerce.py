import sys,unittest,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import farming,shop,refill_policy
KEY='C01L:MAP:NODE:4:M1'
IDENT=field(1,'C01L')+field(2,'MAP')+field(3,'NODE')+field(4,4)+field(5,'M1')

class FarmSession:
 def __init__(self):
  self._initial={62:[field(1,IDENT)+field(2,7)],33:[field(1,farming.REFILL_CAPS[1])+field(3,0)+field(4,1700001000000)]};self.profile=dict(serverTime=1700000000,currencies=[dict(type=2,quantity=500)],energy=[dict(type=1,current=0)]);self.calls=[];self.refills=0
 def account(self):return self.profile
 def rpc(self,service,method,payload):
  self.calls.append(method)
  if method=='RefreshEnergy':
   self.profile['currencies'][0]['quantity']-=50;self.profile['energy'][0]['current']+=120;self.refills+=1
   self._initial[33]=[field(1,farming.REFILL_CAPS[1])+field(3,self.refills)+field(4,1700001000000)]
   return {}
  request=decode(first(decode(payload),1));self.profile['energy'][0]['current']-=first(request,2)*6
  return {}

def fake_nodes(initial,profile):return [dict(id=KEY,energyType=1,cost=6,blocked=None,refill=farming.refill_quote(initial,1,profile['serverTime']))]

class CommerceTests(unittest.TestCase):
 def setUp(self):
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);p=patch.object(refill_policy,'SETTINGS',Path(temp.name)/'policy.json');p.start();self.addCleanup(p.stop)
 def test_wire_currency_names_with_underscores_are_recognized(self):
  for name,expected in (('GUILD_CURRENCY',17),('RAID_REWARD_CURRENCY_03',45),('FORCE_POINT',11),('TERRITORY_BATTLE_CURRENCY_03',42),('SHIP_GRIND',19)):
   self.assertEqual(shop.currency_id(name),expected)
 def test_farming_budget_stops_before_next_refill_and_zero_never_purchases(self):
  for limit,refills,sims in ((0,0,0),(95,1,20),(100,2,40)):
   session=FarmSession()
   with patch.object(farming,'nodes',fake_nodes),patch.dict(farming.MISSIONS,{KEY:dict(cap='',cooldown='')}):
    _,result=farming.run(session,dict(nodeId=KEY,crystalLimit=limit,maxSims=40),lambda _:None)
   self.assertEqual(result['refills'],refills);self.assertEqual(result['sims'],sims);self.assertLessEqual(result['spent'],limit)
 def test_refill_quote_changes_after_three_purchases_and_expired_counter_resets(self):
  initial={33:[field(1,farming.REFILL_CAPS[1])+field(3,3)+field(4,1700001000000)]}
  self.assertEqual(farming.refill_quote(initial,1,1700000000)['price'],100)
  self.assertEqual(farming.refill_quote(initial,1,1700002000)['price'],50)
 def test_invalid_farming_budget_never_calls_session(self):
  for budget in (-1,1.5,True,100001):
   with self.assertRaises(ValueError):farming.run(None,dict(crystalLimit=budget),lambda _:None)
 def test_shop_limits_are_separate_and_current_offer_is_bought_once(self):
  class Session:
   def __init__(self):
    self.profile=dict(serverTime=1700000000,currencies=[dict(type=1,quantity=1000),dict(type=17,quantity=500)]);self.calls=[]
    items=[]
    for id,currency,price in (('credit','GRIND',100),('guild','GUILDCURRENCY',20),('money','REALMONEY',1)):
     items.append(field(2,field(12,id)+field(13,field(1,'001')+field(2,1)+field(4,2))+field(14,field(1,currency)+field(2,3)+field(4,price)+field(5,price))))
    self._initial={18:[field(10,field(1,2)+b''.join(items))]}
   def account(self):return self.profile
   def rpc(self,service,method,payload):
    id=first(decode(payload),2).decode();self.calls.append(id);kind,price=(1,100) if id=='credit' else (17,20)
    next(c for c in self.profile['currencies'] if c['type']==kind)['quantity']-=price
    return {}
  session=Session();self.assertEqual(len(shop.offers(session._initial,session.profile)),2)
  _,result=shop.buy(session,dict(limits={'1':100,'17':19}),lambda _:None)
  self.assertEqual(session.calls,['credit']);self.assertEqual(result['spent'],{1:100});self.assertIsNone(result['error'])
 def test_shop_rejects_real_money_unknown_currencies_and_negative_limits(self):
  for limits in ({'3':1},{'999':1},{'1':-1},{'1':True}):
   with self.assertRaises(ValueError):shop.buy(None,dict(limits=limits),lambda _:None)

if __name__=='__main__':unittest.main()
