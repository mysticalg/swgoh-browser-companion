"""One purchase per current offer, restricted by explicit per-currency budgets."""
import copy,json,credit_policy
from receipt_state import has_unknown
from pathlib import Path
from protocol import decode,first,text,field,RpcError,account_snapshot,finish_snapshot
from free_rewards import active,seconds,CATALOGUE
from inbox import localize,reward
from rewards import RewardTotals,item_name
from farming import balance
from operation_log import emit
with open(Path(__file__).with_name('currency-ids.json'),encoding='utf8') as f:CURRENCIES=json.load(f)
def currency_id(value):return CURRENCIES.get(value.replace('_',''))

def receipt_matches_shipment(response,row):
 """Only batch exact native currency, gear or material credits and quoted debits.

 InventoryDelta credit/debit are amounts, not replacement account snapshots.
 Complex rewards/conversions and omitted receipts use immediate reconciliation.
 """
 if row.get('kind')!='shipment' or row.get('iconType') not in (3,7,11):return False
 credited_currency=currency_id(row.get('iconId','')) if row['iconType']==3 else None
 if row['iconType']==3 and credited_currency is None:return False
 debit={};items={};tag={3:1,7:4,11:13}[row['iconType']]
 try:
  if not response.get(1):return False
  for raw in response[1]:
   delta=decode(raw)
   if has_unknown(delta,{1,2,4,6}):return False
   for part in delta.get(2,[]):
    segment=decode(part)
    if has_unknown(segment,{1,18}):return False
    for item in segment.get(1,[]):
     item=decode(item);kind=first(item,1,1);quantity=first(item,2)
     if type(quantity)!=int or quantity<0 or first(item,3):return False
     debit[kind]=debit.get(kind,0)+quantity
   for part in delta.get(1,[]):
    segment=decode(part)
    if has_unknown(segment,{tag,18}):return False
    for item in segment.get(tag,[]):
     item=decode(item);id=first(item,1,1) if tag==1 else text(item,1);quantity=first(item,2)
     if type(quantity)!=int or quantity<0 or first(item,3):return False
     items[id]=items.get(id,0)+quantity
  return debit=={row['currency']:row['price']} and items=={credited_currency if tag==1 else row['iconId']:row['quantity']}
 except (ValueError,TypeError,KeyError):return False

def inventory_counts(initial):
 inventory=decode(first(initial,5,b''));result={}
 for tag in (5,10):
  for raw in inventory.get(tag,[]):
   item=decode(raw);key=(tag,text(item,1));result[key]=result.get(key,0)+first(item,2)
 return result

def currency_counts(profile):return {c['type']:c['quantity'] for c in profile.get('currencies',[])}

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
 if set(payload)-{'limits','offerKeys'}:raise ValueError('Set per-currency spending limits')
 allowed=payload.get('offerKeys')
 if allowed is not None and (not isinstance(allowed,list) or len(allowed)>1000 or any(not isinstance(k,str) for k in allowed)):raise ValueError('Invalid shipment selection')
 # Explicit lists (including an empty list of currencies) must never expand
 # a targeted purchase into permission to use a second currency.
 limits={int(k):v for k,v in credit_policy.shop_limits(payload.get('limits',{}),CURRENCIES.values(),defaults='limits' not in payload).items()}
 # Reconcile up to ten exact, simple receipts together. No speculative balance
 # is published as a confirmed account snapshot. Missing/complex receipts still
 # force an immediate read, and the final batch always gets a full check.
 profile=copy.deepcopy(initial_profile if initial_profile is not None else account_snapshot(session));targets={r['key'] for r in offers(session._initial,profile) if allowed is None or r['key'] in allowed};seen=set();spent={};results=[];totals=RewardTotals();error=None
 pending=[];expected_wallet=currency_counts(profile);expected_items=inventory_counts(session._initial);refreshes=0;batch_wallet=dict(expected_wallet);batch_spent={}
 def reconcile():
  nonlocal profile,error,refreshes,expected_wallet,expected_items,batch_wallet,batch_spent
  if not pending:return True
  fresh=account_snapshot(session);refreshes+=1;actual_wallet=currency_counts(fresh);actual_items=inventory_counts(session._initial)
  valid=all(actual_wallet.get(k,0)==expected_wallet.get(k,0) for k in set(actual_wallet)|set(expected_wallet))
  valid=valid and all(actual_items.get(k,0)>=v for k,v in expected_items.items())
  profile=fresh
  # On a mismatch report the observed debit, including unexpected crystals,
  # rather than concealing it behind the original quoted price.
  for k in set(actual_wallet)|set(batch_wallet):
   debit=max(0,batch_wallet.get(k,0)-actual_wallet.get(k,0))
   if debit or k in spent:spent[k]=batch_spent.get(k,0)+debit
  for result in pending:
   result['status']='purchased' if valid else 'unverified'
   emit(f"Shipment {result['activity']}: {'purchase verified' if valid else 'unverified'} · {result['spent']} currency {result['currency']}",'success' if valid else 'warning')
  pending.clear();expected_wallet=currency_counts(profile);expected_items=inventory_counts(session._initial);batch_wallet=dict(expected_wallet);batch_spent=dict(spent)
  if not valid:error='Purchase result or cost did not match the batch receipts. Stopped without retrying.'
  return valid
 for _ in range(500):
  owned={id:count for (tag,id),count in expected_items.items()}
  owned.update({identity:expected_wallet.get(kind,0) for identity,kind in CURRENCIES.items()})
  if needs is not None:owned.update({identity:expected_wallet.get(currency_id(identity),0) for identity in needs if currency_id(identity) is not None})
  row=next((r for r in offers(session._initial,profile) if (price_ceilings is None or r['price']<=price_ceilings.get(r['key'],-1)) and (needs is None or needs.get(r.get('iconId'),0)>owned.get(r.get('iconId'),0)) and r['key'] in targets-seen and r['price']<=credit_policy.remaining(limits.get(r['currency'],0),profile,r['currency'],spent.get(r['currency'],0))),None)
  if not row:
   if pending:
    if not reconcile():break
    continue
   break
  # End times are rechecked using the most recent RPC server clock, even while
  # the unchanged shop snapshot is reused. Never refresh a paid shop rotation.
  if row.get('endTime') and row['endTime']<=getattr(session,'server_time',profile['serverTime']):seen.add(row['key']);continue
  seen.add(row['key']);currency=row['currency'];before=balance(profile,currency)
  try:
   if row['kind']=='shipment':response=session.rpc('StoreRpc','BuyShipmentItem',field(1,row['shipmentType'])+field(2,row['id']))
   else:response=session.rpc('StoreRpc','BuyItem',field(1,row['id'])+field(2,currency)+field(5,6)+field(9,1))
   totals.receive(response);exact=receipt_matches_shipment(response,row)
   expected_wallet[currency]=expected_wallet.get(currency,0)-row['price'];spent[currency]=spent.get(currency,0)+row['price']
   if row.get('iconType') in (7,11):
    key=(5 if row['iconType']==7 else 10,row['iconId']);expected_items[key]=expected_items.get(key,0)+row['quantity']
   elif row.get('iconType')==3:
    received=currency_id(row.get('iconId',''))
    if received is not None:expected_wallet[received]=expected_wallet.get(received,0)+row['quantity']
   result=dict(activity=row['name'],offerKey=row['key'],status='receipt confirmed' if exact else 'awaiting verification',currency=currency,spent=row['price']);results.append(result);pending.append(result)
   # A private working copy bounds the next purchase; retained account state
   # and UI balances change only after reconciliation with the server.
   for c in profile.get('currencies',[]):c['quantity']=expected_wallet.get(c['type'],c['quantity'])
   if not exact or len(pending)>=10:
    if not reconcile():break
   else:emit(f"Shipment {row['name']}: receipt confirmed · {row['price']} currency {currency} · account check at batch end")
  except RpcError as failure:error=f'Shop purchase rejected by the server (code {failure.code}).';break
  except Exception:error='A shop purchase could not be confirmed. Stopped without retrying.';break
  progress(dict(results=list(results),spent=dict(spent),running=True,**totals.snapshot()))
 if pending:
  try:reconcile()
  except Exception:error=error or 'The final shipment batch could not be confirmed. Stopped without retrying.'
 return (finish_snapshot(session,profile) if enrich_result else profile),dict(results=results,spent=spent,running=False,error=error,verificationRefreshes=refreshes,**totals.snapshot())
