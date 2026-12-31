"""Needed Arena shards and low-balance bundles, using current unpaid shop stock."""
import shop,objective_resources,era_progression
from farming import balance
from protocol import account_snapshot,decode,first,text

LOW_CREDITS=1_000_000
LOW_SHIP_MATERIALS=100_000
ARENA=51
CANTINA=11
EPISODE=48
ERA=49
SHARD_CURRENCIES=frozenset((ARENA,CANTINA,EPISODE,ERA))


def resource_stock(initial,profile):
 rows=[]
 for raw in decode(first(initial,18,b'')).get(10,[]):
  shipment=decode(raw)
  for raw_item in shipment.get(2,[]):
   item=decode(raw_item);preview=shop.reward(first(item,13,b''));cost=decode(first(item,14,b''))
   if preview['type']!=3 or shop.currency_id(preview['id']) not in (1,19):continue
   rows.append(dict(shipmentType=first(shipment,1,2),id=text(item,12),reward=preview['id'],quantity=preview['minimum'],
    currency=shop.currency_id(text(cost,1)),costId=text(cost,1),price=first(cost,4),maximumPrice=first(cost,5),
    purchased=bool(first(item,17)),requirementId=text(item,18),active=shop.active(first(item,15),first(item,16),profile['serverTime'])))
 return rows


def plan(initial,profile):
 offers=shop.offers(initial,profile);targets=[];needs={}
 # A resource bundle takes priority only while the corresponding held balance
 # is low. At most one current bundle per type, with no shop rotation/reset.
 for token,reward,target in ((ARENA,'GRIND',LOW_CREDITS),(CANTINA,'SHIPGRIND',LOW_SHIP_MATERIALS)):
  held=balance(profile,shop.currency_id(reward))
  if held>=target:continue
  candidates=[r for r in offers if r.get('kind')=='shipment' and r.get('currency')==token and r.get('iconType')==3 and shop.currency_id(r.get('iconId',''))==shop.currency_id(reward) and type(r.get('quantity')) is int and r['quantity']>0 and 0<r['price']<=balance(profile,token)]
  if candidates:
   row=min(candidates,key=lambda r:(r['price']/r['quantity'],r['price'],r['key']));targets.append(row['key']);needs[row['iconId']]=target
 return dict(offerKeys=targets,needs=needs)


def run(session,payload,progress):
 if payload:raise ValueError('Unknown automatic shipment option')
 profile=account_snapshot(session);results=[];details={};spent={};error=None;stock=resource_stock(session._initial,profile)
 selected=plan(session._initial,profile)
 if selected['offerKeys']:
  profile,receipt=shop.buy(session,dict(offerKeys=selected['offerKeys'],limits={str(k):balance(profile,k) for k in (ARENA,CANTINA)}),progress,needs=selected['needs'])
  details['Low-balance resource bundles']=receipt;results.extend(receipt['results']);error=receipt.get('error')
  for kind,quantity in receipt.get('spent',{}).items():spent[int(kind)]=spent.get(int(kind),0)+quantity
 if not error:
  needed=era_progression.module_needs(session._initial,profile)
  keys=[row['key'] for row in shop.offers(session._initial,profile) if row['currency'] in (EPISODE,ERA) and row.get('iconType')==7 and row.get('iconId') in needed]
  if keys:
   profile,receipt=shop.buy(session,dict(offerKeys=keys,limits={str(k):balance(profile,k) for k in (EPISODE,ERA)}),progress,needs=needed)
   details['Needed Era upgrade modules']=receipt;results.extend(receipt['results']);error=receipt.get('error')
   for kind,quantity in receipt.get('spent',{}).items():spent[int(kind)]=spent.get(int(kind),0)+quantity
 if not error:
  needed=objective_resources.shipment_shard_needs(session._initial,profile,SHARD_CURRENCIES)
  limits={str(k):balance(profile,k) for k in SHARD_CURRENCIES if balance(profile,k)>0}
  if needed and limits:
   profile,receipt=shop.buy(session,dict(limits=limits),progress,needs=needed)
   details['Needed shipment shards and blueprints']=receipt;results.extend(receipt['results']);error=receipt.get('error')
   for kind,quantity in receipt.get('spent',{}).items():spent[int(kind)]=spent.get(int(kind),0)+quantity
 return profile,dict(results=results,details=details,spent=spent,error=error,running=False,crystalsSpent=spent.get(2,0),
  lowBalanceTargets={'credits':LOW_CREDITS,'shipMaterials':LOW_SHIP_MATERIALS},resourceStock=stock)
