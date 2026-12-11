"""Native Guild Store spend lessons, verified against wallet and quest counters."""
import re
import objectives,shop,job_control
from protocol import account_snapshot
from farming import balance
from operation_log import emit
from rewards import RewardTotals

SPEND=re.compile(r'Spend (\d+) Guild Tokens(?: to purchase a Guild Store item| in the Guild Store)?\.?',re.I)
GUILD_CURRENCY=17
GUILD_SHIPMENT=7 # Protos.ShipmentType.SHIPMENTGUILD, not a UI enum ordinal.

def plans(initial,profile):
 if not initial.get(21):return []
 rows=[]
 for parent in objectives.overview(initial,profile['serverTime']):
  if any(parent.get(k) for k in ('claimed','ready','passGated','claimBlocked','shardRequirements')):continue
  for task in parent.get('tasks') or []:
   if task.get('claimed') or task.get('target',0)<=task.get('current',0) or task.get('link')!='GUILDS' or not SPEND.fullmatch(task.get('description','')):continue
   if task['target']!=int(SPEND.fullmatch(task['description'])[1]):continue
   rows.append(dict(parentId=parent['id'],id=task['id'],activity=task['description'],current=task.get('current',0),target=task['target']))
 return sorted(rows,key=lambda r:(r['target']-r['current'],r['id']))

def purchase_plan(offers,remaining,allowance,maximum):
 """Minimum spend to finish, then minimum calls; otherwise useful partial spend.

 Each current offer occurs at most once. Prune totals above the target plus
 the highest price: no cheapest finishing combination needs that overshoot.
 """
 available=sorted((o for o in offers if o.get('kind')=='shipment' and o.get('shipmentType')==GUILD_SHIPMENT and o.get('currency')==GUILD_CURRENCY and type(o.get('price'))==int and 0<o['price']<=allowance),key=lambda o:o['key'])
 if not available or maximum<=0:return []
 ceiling=min(allowance,remaining+max(o['price'] for o in available)-1);states={0:()}
 for index,offer in enumerate(available):
  for total,path in list(states.items()):
   value=total+offer['price']
   if value>ceiling or len(path)>=maximum:continue
   choice=path+(index,)
   if value not in states or len(choice)<len(states[value]):states[value]=choice
 complete=[v for v in states if v>=remaining]
 total=min(complete,key=lambda v:(v,len(states[v]))) if complete else max(states)
 return [available[i] for i in states[total]]

def run(session,payload,progress):
 if set(payload)-{'tokenLimit','maxPurchases'}:raise ValueError('Unknown Guild Store quest option')
 limit=payload.get('tokenLimit');maximum=payload.get('maxPurchases',20)
 if limit is not None and (type(limit)!=int or not 0<=limit<=10**12) or type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose valid Guild token and purchase limits')
 profile=account_snapshot(session);limit=balance(profile,GUILD_CURRENCY) if limit is None else limit
 spent=purchases=0;observed_spent={};results=[];totals=RewardTotals();error=None;seen=getattr(session,'_quest_store_attempts',set());session._quest_store_attempts=seen
 paused=getattr(session,'_quest_stores_paused',set());session._quest_stores_paused=paused
 for _ in range(maximum):
  job_control.checkpoint();row=next((q for q in plans(session._initial,profile) if (q['id'],q['current']) not in paused),None)
  if not row:break
  candidates=[o for o in shop.offers(session._initial,profile) if (o['key'],o.get('endTime',0)) not in seen]
  chosen=purchase_plan(candidates,row['target']-row['current'],min(limit-spent,balance(profile,GUILD_CURRENCY)),maximum-purchases)
  if not chosen:
   results.append(dict(activity=row['activity'],questId=row['id'],status='blocked',reason='No current Guild-token shipment fits the owned balance and remaining token/purchase allowance'));break
  offer=chosen[0];seen.add((offer['key'],offer.get('endTime',0)));before_wallet=shop.currency_counts(profile);before=balance(profile,GUILD_CURRENCY);crystals=balance(profile,2)
  emit('Guild Store quest: '+row['activity']+' · '+offer['name'])
  profile,receipt=shop.buy(session,dict(limits={str(GUILD_CURRENCY):limit-spent},offerKeys=[offer['key']]),lambda value:None,initial_profile=profile,enrich_result=False)
  for kind,quantity in before_wallet.items():
   delta=max(0,quantity-balance(profile,kind))
   if delta:observed_spent[kind]=observed_spent.get(kind,0)+delta
  debit=max(0,before-balance(profile,GUILD_CURRENCY));spent+=debit
  purchases+=sum(r.get('status')=='purchased' for r in receipt.get('results',[]))
  previous=totals.receipts;totals.restore(receipt);totals.receipts+=previous
  if receipt.get('error') or debit!=offer['price'] or spent>limit or balance(profile,2)!=crystals:
   error=receipt.get('error') or 'Guild Store quest purchase cost did not match; stopped without retrying';break
  parent=next((q for q in objectives.overview(session._initial,profile['serverTime']) if q['id']==row['parentId']),{})
  after=next((t for t in parent.get('tasks',[]) if t['id']==row['id']),{})
  verified=bool(parent.get('claimed')) or after.get('current',0)>=min(row['target'],row['current']+debit)
  results.append(dict(activity=row['activity'],questId=row['id'],status='progress verified' if verified else 'unverified',before=row['current'],current=after.get('current'),target=row['target'],offerKey=offer['key'],tokensSpent=debit))
  if not verified:
   paused.add((row['id'],row['current']));error='Guild Store purchase did not advance the saved quest counter by its spend; stopped without retrying';break
  emit(f"{row['activity']}: {row['current']} → {after.get('current',0)}/{row['target']} · Guild Store spend verified",'success')
  progress(dict(results=list(results),spent=dict(observed_spent),purchases=purchases,running=True,**totals.snapshot()))
 return profile,dict(results=results,spent=dict(observed_spent),purchases=purchases,tokenLimit=limit,creditsSpent=observed_spent.get(1,0),crystalsSpent=observed_spent.get(2,0),error=error,running=False,**totals.snapshot())
