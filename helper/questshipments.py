"""Advance native Featured Shipment purchase quests with cheap credit offers."""
import re
import activities,objectives,shop,job_control,queststores
from protocol import account_snapshot
from farming import balance
from operation_log import emit
from rewards import RewardTotals

PURCHASE=re.compile(r'(?:Purchase|Buy) \d+ (?:items? from Featured Shipment|(?:store )?Shipments?)\.?',re.I)

def plans(initial,profile):
 if not initial.get(21):return []
 rows=[]
 for parent in objectives.overview(initial,profile['serverTime'],include_daily=True):
  if parent.get('claimed') or parent.get('ready') or parent.get('passGated') or parent.get('claimBlocked') or parent.get('shardRequirements'):continue
  for task in parent.get('tasks') or [dict(parent,link=(objectives.DATA.get(parent['id'],{}).get('actionLinkDef') or {}).get('link',''))]:
   if task.get('claimed') or task.get('target',0)<=task.get('current',0) or not PURCHASE.fullmatch(task.get('description','')) or task.get('link')!='STORE_SHIPMENTS_PVE':continue
   rows.append(dict(parentId=parent['id'],id=task['id'],activity=task['description'],current=task.get('current',0),target=task['target']))
 return sorted(rows,key=lambda row:(row['target']-row['current'],row['id']))

def run(session,payload,progress):
 if set(payload)-{'creditLimit','maxPurchases'}:raise ValueError('Unknown shipment quest option')
 limit=payload.get('creditLimit',0);maximum=payload.get('maxPurchases',20)
 if type(limit)!=int or not 0<=limit<=10**12 or type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose a valid credit limit and 1–100 shipment purchases')
 profile=account_snapshot(session);spent=purchases=crystals=0;results=[];error=None;reason=None;seen=set();totals=RewardTotals()
 paused=getattr(session,'_quest_shipment_paused',set());session._quest_shipment_paused=paused
 for _ in range(maximum):
  if purchases>=maximum:break
  job_control.checkpoint();pending=plans(session._initial,profile)
  row=next((r for r in pending if (r['id'],r['current']) not in paused),None)
  if not row:
   if pending:reason='A previous shipment purchase did not advance the quest; no further purchase attempted'
   break
  # This is the shipped PVE shipment table used by the native purchase lesson.
  # Optimize the purchase-count objective by credit cost. Premium currencies,
  # other stores and offers above the existing 10k-credit daily threshold are
  # never substituted when cheap current offers have run out.
  safe={item['id'] for item in activities.credit_shipments(session._initial,profile['serverTime'])}
  available=[offer for offer in shop.offers(session._initial,profile) if offer['kind']=='shipment' and offer.get('shipmentType')==2 and offer['currency']==1 and offer['id'] in safe and offer['key'] not in seen and offer['price']<=min(limit-spent,balance(profile,1))]
  chosen=[];allowance=min(limit-spent,balance(profile,1))
  for offer in sorted(available,key=lambda item:(item['price'],item['key'])):
   if len(chosen)>=min(10,maximum-purchases,row['target']-row['current']):break
   if offer['key'] in {o['key'] for o in chosen} or offer['price']>allowance:continue
   chosen.append(offer);allowance-=offer['price']
  if not chosen:
   reason='No current cheap credit shipment fits the remaining credit limit; waiting for new offers'
   break
  try:guard=queststores.QuestPurchaseGuard(session,profile,row,chosen,1,count=True)
  except ValueError as failure:error=str(failure);break
  seen.update(o['key'] for o in chosen);before_crystals=balance(profile,2)
  emit('Shipment quest: '+row['activity']+' · '+', '.join(o['name'] for o in chosen))
  profile,receipt=guard.buy(profile)
  costs=receipt.get('spent',{});spent+=max(0,costs.get(1,costs.get('1',0)));purchases+=sum(r.get('status')=='purchased' for r in receipt.get('results',[]))
  previous=totals.receipts;totals.restore(receipt);totals.receipts+=previous
  crystals+=max(0,before_crystals-balance(profile,2))
  if receipt.get('error') or spent>limit or balance(profile,2)!=before_crystals:
   error=guard.error or receipt.get('error') or 'Shipment quest cost did not match its credit-only allowance; stopped without retrying'
   paused.add((row['id'],row['current']))
   results.append(dict(activity=row['activity'],questId=row['id'],status='unverified',reason=error));break
  try:
   after=guard(receipt,profile)
   if after is None:guard.fail('No shipment purchase was confirmed')
  except ValueError as failure:
   paused.add((row['id'],row['current']));reason=str(failure)
   results.append(dict(activity=row['activity'],questId=row['id'],status='blocked',reason=reason));emit(reason,'warning');break
  results.append(dict(activity=row['activity'],questId=row['id'],status='progress verified',before=row['current'],current=after['current'],target=row['target'],offerKey=chosen[0]['key'],offerKeys=[o['key'] for o in chosen]))
  emit(f"{row['activity']}: {row['current']} → {after.get('current',0)}/{row['target']} · shipment quest progress verified",'success')
  progress(dict(results=list(results),purchases=purchases,creditsSpent=spent,spent={1:spent},crystalsSpent=crystals,running=True,**totals.snapshot()))
 return profile,dict(results=results,purchases=purchases,creditsSpent=spent,spent={1:spent},crystalsSpent=crystals,creditLimit=limit,error=error,reason=reason,running=False,**totals.snapshot())
