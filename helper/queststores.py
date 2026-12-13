"""Native Guild Store spend lessons, verified against wallet and quest counters."""
import re
import objectives,shop,job_control
from protocol import account_snapshot,decode,first,text,native_session
from farming import balance
from operation_log import emit
from rewards import RewardTotals

SPEND=re.compile(r'Spend (\d+) Guild Tokens(?: to purchase a Guild Store item| in the Guild Store)?\.?',re.I)
GUILD_CURRENCY=17
GUILD_SHIPMENT=7 # Protos.ShipmentType.SHIPMENTGUILD, not a UI enum ordinal.

class QuestPurchaseStopped(ValueError):pass

class QuestPurchaseGuard:
 """Check only reconciled purchases; exact pending receipts are not counters.

 shop.buy calls progress after an incomplete receipt forces reconciliation.
 A failed check there stops its next purchase as well as the outer quest loop.
 Successful checks use the same returned native state, without another read.
 """
 def __init__(self,session,profile,row,chosen,currency,*,count=False):
  self.session=session;self.row=row;self.currency=currency;self.count=count
  self.quotes={o['key']:o['price'] for o in chosen};self.checked=0;self.after=None;self.error=None;self.receipt={}
  self.identity=text(session._initial,1);self.ally=str(profile.get('allyCode') or '')
  if native_session(session) and (not self.identity or not self.ally):self.fail('Quest purchase account identity is unavailable')
  self.check_identity(profile)
  state=self.saved_counter()
  if state['current']!=row['current']:self.fail('Saved quest counter changed before purchase; replan required')
 def fail(self,message):
  self.error=message+'; stopped without retrying';raise QuestPurchaseStopped(self.error)
 def check_identity(self,profile=None):
  if text(self.session._initial,1)!=self.identity:self.fail('Quest purchase account identity changed')
  player=decode(first(self.session._initial,2,b''))
  if 19 in player and str(first(player,19))!=self.ally:self.fail('Quest purchase account identity does not match its profile')
  if profile is not None and str(profile.get('allyCode') or '')!=self.ally:self.fail('Quest purchase account identity changed')
 def saved_counter(self):
  states={text(decode(raw),1):decode(raw) for raw in self.session._initial.get(21,[])}
  state=states.get(self.row['id']);parent=states.get(self.row['parentId'])
  if state is None or parent is None:self.fail('Saved quest counter is missing')
  current=first(state,2);target=first(state,3)
  if type(current)!=int or current<0 or type(target)!=int or target!=self.row['target']:self.fail('Saved quest counter target changed or is invalid')
  return dict(current=current,target=target)
 def __call__(self,receipt,profile=None):
  self.receipt=receipt
  self.check_identity(profile)
  confirmed=[r for r in receipt.get('results',[]) if r.get('status')=='purchased']
  if len(confirmed)==self.checked:return self.after
  keys=[r.get('offerKey') for r in confirmed]
  if len(keys)!=len(set(keys)) or any(r.get('currency')!=self.currency or r.get('spent')!=self.quotes.get(r.get('offerKey')) for r in confirmed):self.fail('Quest purchase did not match the admitted quotes')
  after=self.saved_counter();amount=len(confirmed) if self.count else sum(r['spent'] for r in confirmed)
  if after['current']<self.row['current']+amount:self.fail('Purchase did not advance the saved quest counter by its '+('purchase count' if self.count else 'spend'))
  if after['current']>self.row['current']+amount:self.fail('Saved quest counter advanced beyond the admitted purchase amount; replan required')
  self.checked=len(confirmed);self.after=after;return after
 def buy(self,profile):
  try:
   return shop.buy(self.session,dict(limits={str(self.currency):sum(self.quotes.values())},offerKeys=list(self.quotes)),self,price_ceilings=self.quotes,initial_profile=profile,enrich_result=False)
  except QuestPurchaseStopped:
   # shop's progress callback is outside its purchase try/except. Unwind it
   # before another write, then recover an authoritative return profile. This
   # extra read is failure-only; never resume or replay the interrupted batch.
   fresh=account_snapshot(self.session);receipt=dict(self.receipt,error=self.error)
   receipt['spent']={kind:max(0,quantity-balance(fresh,kind)) for kind,quantity in shop.currency_counts(profile).items() if quantity>balance(fresh,kind)}
   return fresh,receipt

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
  if purchases>=maximum:break
  job_control.checkpoint();row=next((q for q in plans(session._initial,profile) if (q['id'],q['current']) not in paused),None)
  if not row:break
  candidates=[o for o in shop.offers(session._initial,profile) if (o['key'],o.get('endTime',0)) not in seen]
  remaining=row['target']-row['current']
  chosen=purchase_plan(candidates,remaining,min(remaining,limit-spent,balance(profile,GUILD_CURRENCY)),min(10,maximum-purchases))
  if not chosen:
   results.append(dict(activity=row['activity'],questId=row['id'],status='blocked',reason='No current Guild-token shipment fits the owned balance and remaining token/purchase allowance'));break
  try:guard=QuestPurchaseGuard(session,profile,row,chosen,GUILD_CURRENCY)
  except ValueError as failure:error=str(failure);break
  for offer in chosen:seen.add((offer['key'],offer.get('endTime',0)))
  quoted=sum(o['price'] for o in chosen);before_wallet=shop.currency_counts(profile);before=balance(profile,GUILD_CURRENCY);crystals=balance(profile,2)
  emit('Guild Store quest: '+row['activity']+' · '+', '.join(o['name'] for o in chosen))
  profile,receipt=guard.buy(profile)
  for kind,quantity in before_wallet.items():
   delta=max(0,quantity-balance(profile,kind))
   if delta:observed_spent[kind]=observed_spent.get(kind,0)+delta
  debit=max(0,before-balance(profile,GUILD_CURRENCY));spent+=debit
  purchases+=sum(r.get('status')=='purchased' for r in receipt.get('results',[]))
  previous=totals.receipts;totals.restore(receipt);totals.receipts+=previous
  if receipt.get('error') or debit!=quoted or spent>limit or balance(profile,2)!=crystals:
   error=guard.error or receipt.get('error') or 'Guild Store quest purchase cost did not match; stopped without retrying'
   paused.add((row['id'],row['current']));break
  try:
   after=guard(receipt,profile)
   if after is None:guard.fail('No Guild Store purchase was confirmed')
  except ValueError as failure:
   paused.add((row['id'],row['current']));error=str(failure);break
  results.append(dict(activity=row['activity'],questId=row['id'],status='progress verified',before=row['current'],current=after['current'],target=row['target'],offerKey=chosen[0]['key'],offerKeys=[o['key'] for o in chosen],tokensSpent=debit))
  emit(f"{row['activity']}: {row['current']} → {after.get('current',0)}/{row['target']} · Guild Store spend verified",'success')
  progress(dict(results=list(results),spent=dict(observed_spent),purchases=purchases,running=True,**totals.snapshot()))
 return profile,dict(results=results,spent=dict(observed_spent),purchases=purchases,tokenLimit=limit,creditsSpent=observed_spent.get(1,0),crystalsSpent=observed_spent.get(2,0),error=error,running=False,**totals.snapshot())
