import refill_policy
"""Explicit node farming with a per-run crystal budget and fresh refill quotes."""
from protocol import decode,first,text,field,RpcError,ALLOWED_METHODS,account_snapshot,finish_snapshot
from activities import MISSIONS,mission_key,ENERGY_IDS
from free_rewards import CATALOGUE,seconds
from inbox import localize
from rewards import RewardTotals
from operation_log import emit
import gzip,json
from pathlib import Path
import copy,receipt_state,energy_refills,inbox
with gzip.open(Path(__file__).with_name('farming-targets.json.gz'),'rt',encoding='utf8') as f:DROPS=json.load(f)
ALLOWED_METHODS.add(('StoreRpc','RefreshEnergy'))
REFILL_CAPS={1:'PVE_ENERGY_REFRESH_DAILY_CAP',3:'SHIP_PVE_ENERGY_REFRESH_DAILY_CAP',5:'CANTINA_PVE_ENERGY_REFRESH_DAILY_CAP',6:'MOD_PVE_ENERGY_REFRESH_DAILY_CAP',7:'CONQUEST_ENERGY_REFRESH_DAILY_CAP'}

def refill_quote(initial,kind,now,apply_policy=True):
 key=REFILL_CAPS.get(kind);definition=CATALOGUE['dailyCaps'].get(key,{})
 status=next((decode(r) for r in initial.get(33,[]) if text(decode(r),1)==key),{})
 active=not first(status,5,1) or seconds(first(status,4))>now;count=first(status,3) if active else 0
 costs=definition.get('purchaseCost',[])
 if count>=len(costs):return None
 cost=costs[count];price=cost.get('minQuantity',0)
 if cost.get('id')!='PREMIUM' or cost.get('type')!=3 or price<=0 or price!=cost.get('maxQuantity'):return None
 quote=dict(price=price,purchases=count)
 # Manual purchases use the full native price table. Local price/daily limits
 # belong only to automatic spending; the user confirms every manual price.
 return energy_refills.filter_quote(quote,kind) if apply_policy else quote

def nodes(initial,profile):
 from campaigns import locked_scopes,scope_lock
 from events import entry_limit,decode as decode_limit
 rows=[];decoded_limits={};refills={};scopes=locked_scopes(initial);mod_capacity=None
 def limit_row(raw):
  # Keep the original scan order and decode only rows actually visited.
  # Native bytes are immutable; mutable offline adapters are not cached.
  if type(raw) is not bytes:return decode_limit(raw)
  if raw not in decoded_limits:decoded_limits[raw]=decode_limit(raw)
  return decoded_limits[raw]
 def node_refill(kind):
  if kind not in refills:refills[kind]=refill_quote(initial,kind,profile['serverTime'])
  return copy.deepcopy(refills[kind])
 for raw in initial.get(62,[]):
  status=decode(raw);identifier=first(status,1,b'');key=mission_key(decode(identifier));m=MISSIONS.get(key)
  if not m or first(status,2)!=7 or not m['grind'] or m['conditionalCost'] or m['campaign'] in ('EVENTS','SHIP_EVENTS') or len(m['cost'])!=1:continue
  c=m['cost'][0];kind=ENERGY_IDS.get(c.get('id'));cost=c.get('minQuantity',0)
  if c.get('type')!=8 or not kind or cost<=0 or cost!=c.get('maxQuantity'):continue
  limit=entry_limit(initial,m,profile['serverTime'],_decode_row=limit_row)
  storage_block=None
  if inbox.mod_drop_node(key,kind):
   if mod_capacity is None:mod_capacity=inbox.farm_capacity(initial,profile.get('serverTime',0))
   storage_block=mod_capacity[1]
  drops=DROPS.get(key,[])
  rows.append(dict(id=key,name=f"{m['campaign']} · {m['map']} · {m['node']} · {m['mission']} · {localize(m['nameKey'])}"+(' · '+', '.join(drops) if drops else ''),energyType=kind,cost=cost,blocked=scope_lock(m,scopes) or storage_block or (limit['reason'] if limit else None),refill=None if storage_block else node_refill(kind)))
 return rows

def balance(profile,currency):return next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==currency),0)
def energy(profile,kind):return next((e['current'] for e in profile.get('energy',[]) if e['type']==kind),0)

def mission_energy_bonus(response,kind):
 """Native RedeemGrindTicketsResponse field 2 -> credit -> EnergyBonus 15."""
 total=0
 for raw in response.get(2,[]):
  credit=decode(first(decode(raw),1,b''))
  for item in credit.get(15,[]):
   bonus=decode(item);amount=first(bonus,2)
   if type(amount)!=int or not 0<=amount<=100000:raise ValueError('Unsupported mission energy bonus')
   if first(bonus,1,1)==kind:total+=amount
 return total

def run(session,payload,progress,enrich_result=True,expected_account=None):
 if set(payload)-{'nodeId','crystalLimit','maxSims','batchSize'}:raise ValueError('Unknown farming option')
 node_id=payload.get('nodeId');budget=payload.get('crystalLimit',0);maximum=payload.get('maxSims',100);batch_size=payload.get('batchSize',20)
 if type(budget)!=int or not 0<=budget<=100000 or type(maximum)!=int or not 1<=maximum<=1000:raise ValueError('Enter a valid crystal limit and 1–1000 simulations')
 if type(batch_size)!=int or not 1<=batch_size<=20:raise ValueError('Choose 1–20 simulations per request')
 batch=getattr(session,'_resource_receipt_batch',None)
 local_only=getattr(getattr(session,'_smart_snapshot',None),'end_only',False)
 profile=copy.deepcopy(batch.profile if batch else account_snapshot(session));spent=0;sims=0;refills=0;results=[];totals=RewardTotals();error=None;reason='Simulation limit reached';pending=batch.pending if batch else 0;refreshes=0;expected_items=dict(batch.items) if batch else {}
 if expected_account is not None and str(profile.get('allyCode') or '')!=expected_account:raise ValueError('Account changed before mission simulation; no SIM request sent')
 def reconcile():
  nonlocal profile,pending,refreshes,error,spent,expected_items
  expected=profile;profile=account_snapshot(session);refreshes+=1
  spent+=max(0,balance(expected,2)-balance(profile,2))
  valid=all(receipt_state.verify_resources(expected,profile,expected_items,session._initial,k) for k in ((batch.kinds|{kind}) if batch else {kind}))
  pending=0;expected_items={}
  if batch:batch.take(profile,0,{},kind)
  if not valid:error='Farming resources did not match the batch receipts. Stopped without retrying.'
  return valid
 for _ in range(1100):
  row=next((r for r in nodes(session._initial,profile) if r['id']==node_id),None)
  if not row:raise ValueError('Choose a currently cleared farming node')
  if row['blocked']:reason=row['blocked'];break
  if sims>=maximum:break
  tickets=balance(profile,15)
  if tickets<=0:reason='No SIM tickets remain; no energy refill purchased';break
  kind=row['energyType'];available=energy(profile,kind)
  mod_drop=inbox.mod_drop_node(node_id,kind)
  room=maximum-sims
  if mod_drop:
   room,reason=inbox.farm_capacity(session._initial,profile.get('serverTime',0),session)
   if not room:break
  if available<row['cost']:
   if pending:
    if not reconcile():break
    continue
   quote=row['refill']
   if not quote or quote['price']>budget-spent or quote['price']>balance(profile,2):reason='Energy exhausted; next refill exceeds the remaining crystal limit or balance' if quote else energy_refills.reason(kind,'No verified refill price is available');break
   before=balance(profile,2);account=profile.get('allyCode')
   try:
    profile,source=energy_refills.confirmed_purchase(session,profile,kind,quote);refreshes+=int(source!='response');debit=before-balance(profile,2)
    spent+=max(0,debit);refills+=1
    if account and str(profile.get('allyCode'))!=str(account):error='Account identity changed after the farming refill. Stopped without retrying.';break
    if debit!=quote['price'] or energy(profile,kind)<=available:error='Refill cost or energy did not match the quote. Stopped without retrying.';break
    results.append(dict(activity='Energy refill',status='purchased',crystals=debit,confirmationSource=source))
   except Exception:error='The refill could not be confirmed. Stopped without retrying.';break
  else:
   m=MISSIONS[node_id];count=min(room,maximum-sims,available//row['cost'],1 if m['cap'] or m['cooldown'] else batch_size,tickets);before_crystals=balance(profile,2)
   identifier=next(first(decode(r),1) for r in session._initial[62] if mission_key(decode(first(decode(r),1)))==node_id)
   try:
    response=session.rpc('BattleRpc','RedeemGrindTicketsMulti',field(1,field(1,identifier)+field(2,count))+field(2,1));totals.receive({1:response.get(2,[])})
    projected=receipt_state.sim_resources(profile,response,kind,row['cost'],count) if not mod_drop and not local_only and not m['cap'] and not m['cooldown'] else None
    if projected:
     if not pending:
      from shop import inventory_counts
      expected_items=inventory_counts(session._initial)
     profile,drops=projected
     for key,quantity in drops.items():expected_items[key]=expected_items.get(key,0)+quantity
     pending+=1
    else:
     if not local_only and not m['cap'] and not m['cooldown']:
      description=receipt_state.shape(response);seen_shapes=getattr(session,'_farming_receipt_fallbacks',set())
      if description not in seen_shapes and len(seen_shapes)<20:
       emit('Farming receipt requires a snapshot · '+description);seen_shapes.add(description);session._farming_receipt_fallbacks=seen_shapes
     was_pending=pending;profile=account_snapshot(session);refreshes+=int(not local_only);pending=0;expected_items={}
     if was_pending:
      spent+=max(0,before_crystals-balance(profile,2))
      error='Farming receipt format changed during the batch; resources refreshed, stopped without retrying.';break
    unexpected_debit=max(0,before_crystals-balance(profile,2));spent+=unexpected_debit
    if unexpected_debit:error='Mission SIM spent crystals unexpectedly. Stopped without retrying.';break
    bonus=mission_energy_bonus(response,kind)
    if not row['cost']*count-1<=available+bonus-energy(profile,kind)<=row['cost']*count:error='Energy use could not be confirmed. Stopped without retrying.';break
    sims+=count;results.append(dict(activity='Farming',status='completed',nodeId=node_id,node=row.get('name',node_id),energyType=kind,sims=count,energy=count*row['cost'],energyBonus=bonus))
    emit(f"Farming {'receipt confirmed' if pending else 'verified'}: {row.get('name',node_id)} · {count} sims · {count*row['cost']} energy type {kind}"+(' · account check at batch end' if pending else ''),'success')
    if pending>=10 and not reconcile():break
   except RpcError as failure:error=f'Farming rejected by the server (code {failure.code}).';break
   except Exception:error='Farming could not be confirmed. Stopped without retrying.';break
  progress(dict(results=list(results),sims=sims,spent=spent,crystalLimit=budget,refills=refills,running=True,**totals.snapshot()))
 if pending and not batch:
  try:reconcile()
  except Exception:error=error or 'The final farming batch could not be confirmed. Stopped without retrying.'
 if batch:batch.take(profile,pending,expected_items,kind if sims else 0)
 return (finish_snapshot(session,profile) if enrich_result else profile),dict(results=results,sims=sims,spent=spent,crystalLimit=budget,refills=refills,verificationRefreshes=refreshes,pendingVerification=bool(pending),running=False,error=error,reason=reason,**totals.snapshot())
