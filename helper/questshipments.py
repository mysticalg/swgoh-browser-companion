"""Advance native Featured Shipment purchase quests with cheap credit offers."""
import re
import activities,objectives,shop,job_control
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
  offer=min(available,key=lambda item:(item['price'],item['key']),default=None)
  if not offer:
   reason='No current cheap credit shipment fits the remaining credit limit; waiting for new offers'
   break
  seen.add(offer['key']);before_crystals=balance(profile,2)
  emit('Shipment quest: '+row['activity']+' · '+offer['name'])
  profile,receipt=shop.buy(session,dict(limits={'1':limit-spent},offerKeys=[offer['key']]),lambda value:None,initial_profile=profile,enrich_result=False)
  costs=receipt.get('spent',{});spent+=max(0,costs.get(1,costs.get('1',0)));purchases+=sum(r.get('status')=='purchased' for r in receipt.get('results',[]))
  previous=totals.receipts;totals.restore(receipt);totals.receipts+=previous
  crystals+=max(0,before_crystals-balance(profile,2))
  if receipt.get('error') or spent>limit or balance(profile,2)!=before_crystals:
   error=receipt.get('error') or 'Shipment quest cost did not match its credit-only allowance; stopped without retrying'
   results.append(dict(activity=row['activity'],questId=row['id'],status='unverified',reason=error));break
  # Read the native counter even if completion removed the pending plan row.
  parent=next((q for q in objectives.overview(session._initial,profile['serverTime'],include_daily=True) if q['id']==row['parentId']),{})
  after=next((task for task in parent.get('tasks',[]) if task['id']==row['id']),{}) if parent.get('tasks') else parent
  advanced=after.get('current',0)>row['current'] or parent.get('claimed',False)
  if not advanced:
   paused.add((row['id'],row['current']));reason='Shipment purchase did not advance the saved quest counter; stopped without retrying'
   results.append(dict(activity=row['activity'],questId=row['id'],status='blocked',reason=reason));emit(reason,'warning');break
  results.append(dict(activity=row['activity'],questId=row['id'],status='progress verified',before=row['current'],current=after.get('current'),target=row['target'],offerKey=offer['key']))
  emit(f"{row['activity']}: {row['current']} → {after.get('current',0)}/{row['target']} · shipment quest progress verified",'success')
  progress(dict(results=list(results),purchases=purchases,creditsSpent=spent,crystalsSpent=crystals,running=True,**totals.snapshot()))
 return profile,dict(results=results,purchases=purchases,creditsSpent=spent,crystalsSpent=crystals,creditLimit=limit,error=error,reason=reason,running=False,**totals.snapshot())
