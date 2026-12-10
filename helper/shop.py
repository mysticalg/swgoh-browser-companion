"""One purchase per current offer, restricted by explicit per-currency budgets."""
import json
from pathlib import Path
from protocol import decode,first,text,field,RpcError,account_snapshot,finish_snapshot
from free_rewards import active,seconds,CATALOGUE
from inbox import localize,reward
from rewards import RewardTotals,item_name
from farming import balance
from operation_log import emit
with open(Path(__file__).with_name('currency-ids.json'),encoding='utf8') as f:CURRENCIES=json.load(f)
def currency_id(value):return CURRENCIES.get(value.replace('_',''))

def offers(initial,profile):
 store=decode(first(initial,18,b''));now=profile['serverTime'];rows=[]
 cooldowns={text(decode(r),1):seconds(first(decode(r),2)) for r in initial.get(31,[])}
 caps={text(decode(r),1):decode(r) for r in initial.get(33,[])}
 purchased={text(decode(r),1):first(decode(r),2) for r in decode(first(initial,19,b'')).get(1,[])}
 for raw in store.get(10,[]):
  shipment=decode(raw);shipment_type=first(shipment,1,2)
  for raw_item in shipment.get(2,[]):
   item=decode(raw_item);cost=decode(first(item,14,b''));currency=currency_id(text(cost,1));price=first(cost,4)
   if first(item,17) or text(item,18) or not active(first(item,15),first(item,16),now):continue
   if first(cost,2,1)!=3 or not currency or currency in (3,13) or price<=0 or price!=first(cost,5):continue
   preview=reward(first(item,13,b''));name=item_name('equipment' if preview['type']==11 else 'material',preview['id']) if preview['type'] in (11,7) else preview['name']
   rows.append(dict(key=f"shipment:{shipment_type}:{text(item,12)}",name=name,quantity=preview['minimum'],currency=currency,price=price,id=text(item,12),shipmentType=shipment_type,kind='shipment',endTime=seconds(first(item,16)),iconType=preview['type'],iconId=preview['id']))
 for raw in store.get(1,[]):
  item=decode(raw);id=text(item,1);limit=first(item,7)
  if not id or not active(first(item,11),first(item,12),now) or any(first(item,n,b'') for n in (31,33,47)):continue
  if limit and purchased.get(text(item,63) or id,0)>=limit:continue
  for raw_offer in item.get(2,[]):
   offer=decode(raw_offer);currency=first(offer,1,1);price=first(offer,2);scope=f'STORE:{id}:'+next((k for k,v in CURRENCIES.items() if v==currency),'')
   if currency in (3,13) or price<=0 or any(text(offer,n) for n in (4,7,9,17)) or any(first(offer,n,0) not in (0,b'\0'*8) for n in (10,12)):continue
   if seconds(first(offer,8))>now or cooldowns.get(scope,cooldowns.get(text(offer,5),0))>now:continue
   cap=caps.get(scope,caps.get(text(offer,6),{}));definition=CATALOGUE['dailyCaps'].get(text(offer,6),{})
   if (not first(cap,5,1) or seconds(first(cap,4))>now) and first(cap,2)>=definition.get('maxActions',0) and first(cap,2):continue
   rows.append(dict(key=f'store:{id}:{currency}',name=localize(text(item,15)) or id,quantity=1,currency=currency,price=price,id=id,kind='store',icon=text(item,8).removeprefix('tex.')))
 return sorted(rows,key=lambda r:(r['currency'],r['price'],r['name']))

def buy(session,payload,progress,needs=None,price_ceilings=None,*,initial_profile=None,enrich_result=True):
 if set(payload)-{'limits','offerKeys'} or 'limits' not in payload or not isinstance(payload['limits'],dict):raise ValueError('Set per-currency spending limits')
 allowed=payload.get('offerKeys')
 if allowed is not None and (not isinstance(allowed,list) or len(allowed)>1000 or any(not isinstance(k,str) for k in allowed)):raise ValueError('Invalid shipment selection')
 limits={}
 for key,value in payload['limits'].items():
  if not str(key).isdigit() or int(key) not in CURRENCIES.values() or int(key) in (3,13) or type(value)!=int or not 0<=value<=10**12:raise ValueError('Invalid currency spending limit')
  limits[int(key)]=value
 # A serialized watcher may pass the snapshot it just fetched. Purchases
 # still require a fresh post-receipt snapshot for cost/inventory verification.
 profile=initial_profile if initial_profile is not None else account_snapshot(session);targets={r['key'] for r in offers(session._initial,profile) if allowed is None or r['key'] in allowed};seen=set();spent={};results=[];totals=RewardTotals();error=None
 for _ in range(500):
  inventory=decode(first(session._initial,5,b''));owned={}
  for tag in (5,10):owned.update({text(decode(r),1):first(decode(r),2) for r in inventory.get(tag,[])})
  row=next((r for r in offers(session._initial,profile) if (price_ceilings is None or r['price']<=price_ceilings.get(r['key'],-1)) and (needs is None or needs.get(r.get('iconId'),0)>owned.get(r.get('iconId'),0)) and r['key'] in targets-seen and r['price']<=min(limits.get(r['currency'],0)-spent.get(r['currency'],0),balance(profile,r['currency']))),None)
  if not row:break
  seen.add(row['key']);currency=row['currency'];before=balance(profile,currency)
  try:
   if row['kind']=='shipment':response=session.rpc('StoreRpc','BuyShipmentItem',field(1,row['shipmentType'])+field(2,row['id']))
   else:response=session.rpc('StoreRpc','BuyItem',field(1,row['id'])+field(2,currency)+field(5,6)+field(9,1))
   totals.receive(response);profile=account_snapshot(session);debit=before-balance(profile,currency);spent[currency]=spent.get(currency,0)+max(0,debit)
   verified=debit==row['price']
   if row.get('iconType') in (7,11):
    after_inv=decode(first(session._initial,5,b''));tag=5 if row['iconType']==7 else 10
    after_count=sum(first(decode(r),2) for r in after_inv.get(tag,[]) if text(decode(r),1)==row['iconId'])
    verified=verified and after_count-owned.get(row['iconId'],0)>=row['quantity']
   results.append(dict(activity=row['name'],offerKey=row['key'],status='purchased' if verified else 'unverified',currency=currency,spent=max(0,debit)))
   emit(f"Shipment {row['name']}: {'purchase verified' if verified else 'unverified'} · {max(0,debit)} currency {currency}",'success' if verified else 'warning')
   if not verified:error='Purchase cost did not match the preview. Stopped without retrying.';break
  except RpcError as failure:error=f'Shop purchase rejected by the server (code {failure.code}).';break
  except Exception:error='A shop purchase could not be confirmed. Stopped without retrying.';break
  progress(dict(results=list(results),spent=dict(spent),running=True,**totals.snapshot()))
 return (finish_snapshot(session,profile) if enrich_result else profile),dict(results=results,spent=spent,running=False,error=error,**totals.snapshot())
