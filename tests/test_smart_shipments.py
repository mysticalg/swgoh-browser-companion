"""Real shipment purchase owner, exact currency receipts and bounded token plans."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,text
import shop,smart_shipments as routine

def offer(key,token,reward,quantity,price,typ=3):
 return dict(key=key,name=reward,currency=token,price=price,quantity=quantity,id=key,kind='shipment',shipmentType=22,iconType=typ,iconId=reward)

class Account:
 def __init__(self,missing=False):
  self.wallet={1:500_000,19:31_700,51:15_300,11:3911,2:11};self.calls=[];self.missing=missing;self.reads=0;self.shards=0;self._initial={}
  self.rows=[offer('credits',51,'GRIND',1_000_000,600),offer('ships',11,'SHIPGRIND',42_000,200),offer('shard',51,'unitshard_NEEDED',15,600,7),offer('maxed',51,'unitshard_MAXED',15,600,7),offer('premium',2,'GRIND',1_000_000,10)]
 def account(self):
  self.reads+=1;self._initial[5]=[field(5,field(1,'unitshard_NEEDED')+field(2,self.shards))]
  return dict(serverTime=100,roster=[],currencies=[dict(type=k,quantity=v) for k,v in self.wallet.items()])
 def rpc(self,service,method,payload):
  assert (service,method)==('StoreRpc','BuyShipmentItem')
  key=text(decode(payload),2);row=next(r for r in self.rows if r['id']==key);self.calls.append(key)
  self.wallet[row['currency']]-=row['price']
  if row['iconType']==3:
   kind=shop.currency_id(row['iconId']);credit=field(1,field(1,kind)+field(2,row['quantity']))
   if not self.missing:self.wallet[kind]+=row['quantity']
  else:
   credit=field(4,field(1,row['iconId'])+field(2,row['quantity']));self.shards+=row['quantity']
  debit=field(1,field(1,row['currency'])+field(2,row['price']))
  return {1:[field(1,credit)+field(2,debit)]}

class AutomaticShipments(unittest.TestCase):
 def test_episode_balance_buys_needed_shards_without_spending_crystals(self):
  account=Account();account.wallet.update({1:2_000_000,19:200_000,51:0,11:0,48:2000})
  account.rows=[offer('episode',48,'unitshard_NEEDED',15,1500,7)]
  _,result=self.run_account(account)
  self.assertIsNone(result['error']);self.assertEqual(account.calls,['episode'])
  self.assertEqual(account.wallet[48],500);self.assertEqual(account.wallet[2],11)

 def test_native_cantina_shipment_wire_resolves_label_currency_and_resource_plan(self):
  preview=field(1,'SHIP_GRIND')+field(2,3)+field(4,42_000)+field(5,42_000)
  cost=field(1,'FORCE_POINT')+field(2,3)+field(4,200)+field(5,200)
  item=field(12,'native-bundle')+field(13,preview)+field(14,cost)
  initial={18:[field(10,field(1,4)+field(2,item))]}
  profile=Account().account();row=shop.offers(initial,profile)[0]
  self.assertEqual((row['name'],row['currency'],row['quantity']),('Ship building materials',11,42_000))
  selected=routine.plan(initial,profile)
  self.assertEqual(selected,dict(offerKeys=['shipment:4:native-bundle'],needs={'SHIP_GRIND':100_000}))
 def run_account(self,account):
  with patch.object(shop,'offers',side_effect=lambda *_:copy.deepcopy(account.rows)),patch.object(routine.objective_resources,'shipment_shard_needs',return_value={'unitshard_NEEDED':15}):
   return routine.run(account,{},lambda _:None)
 def test_low_balances_receive_bundles_then_needed_shards_with_exact_saved_wallets(self):
  account=Account();profile,result=self.run_account(account)
  self.assertIsNone(result['error']);self.assertEqual(account.calls,['credits','ships','shard'])
  self.assertEqual(result['spent'],{51:1200,11:200});self.assertEqual(account.wallet[1],1_500_000);self.assertEqual(account.wallet[19],73_700)
  self.assertEqual(shop.balance(profile,51),14_100);self.assertEqual(account.wallet[2],11)
  self.assertTrue(all(r['status']=='purchased' for r in result['results']))
 def test_adequate_wallets_preserve_tokens_for_needed_shards_only(self):
  account=Account();account.wallet.update({1:1_000_000,19:100_000});_,result=self.run_account(account)
  self.assertIsNone(result['error']);self.assertEqual(account.calls,['shard'])
 def test_actual_native_ship_grind_spelling_uses_the_same_currency_and_buys_once(self):
  account=Account();account.rows[1]['iconId']='SHIP_GRIND'
  _,result=self.run_account(account)
  self.assertIsNone(result['error']);self.assertIn('ships',account.calls);self.assertEqual(account.wallet[19],73_700)
  account=Account();account.rows=[offer('one',11,'SHIP_GRIND',42_000,200),offer('two',11,'SHIP_GRIND',42_000,200)];account.wallet[19]=90_000
  with patch.object(shop,'offers',side_effect=lambda *_:account.rows):
   _,result=shop.buy(account,{'limits':{'11':1000}},lambda _:None,needs={'SHIP_GRIND':100_000})
  self.assertIsNone(result['error']);self.assertEqual(account.calls,['one'])
 def test_unaffordable_bundles_and_premium_offers_are_never_selected(self):
  account=Account();account.wallet.update({51:599,11:199});account.account()
  with patch.object(shop,'offers',return_value=account.rows):self.assertEqual(routine.plan(account._initial,account.account())['offerKeys'],[])
 def test_missing_currency_delivery_stops_before_shards_without_replaying(self):
  account=Account(missing=True);_,result=self.run_account(account)
  self.assertTrue(result['error']);self.assertEqual(account.calls,['credits','ships']);self.assertEqual(result['crystalsSpent'],0)
 def test_exact_currency_receipt_and_held_balance_needs_prevent_overbuy(self):
  account=Account();account.rows=[offer('one',51,'GRIND',1_000_000,600),offer('two',51,'GRIND',1_000_000,600)]
  with patch.object(shop,'offers',side_effect=lambda *_:account.rows):
   _,result=shop.buy(account,{'limits':{'51':5000}},lambda _:None,needs={'GRIND':1_000_000})
  self.assertIsNone(result['error']);self.assertEqual(account.calls,['one'])
