"""Fund an exact owned Conquest ability quote with free resources only."""
import gzip,json,math
from pathlib import Path
import farming,shop,free_rewards,activities,credit_policy,job_control
from protocol import account_snapshot
from rewards import RewardTotals
from operation_log import emit
with gzip.open(Path(__file__).with_name('smart-credit-raid-catalogue.json.gz'),'rt',encoding='utf8') as f:REWARDS=json.load(f)['creditRewards']

def problem(result):
 return result.get('error') or ('Credit recovery needs reconciliation' if any(result.get(k) for k in ('spendingUncertain','reconciliationNeeded','accountUnavailable')) else None)

def farms(initial,profile,needed):
 tickets=farming.balance(profile,15);out=[]
 for row in farming.nodes(initial,profile):
  credits=REWARDS.get(row['id'],0);mission=activities.MISSIONS[row['id']]
  if (row['blocked'] or credits<=0 or type(row.get('cost')) is not int or row['cost']<=0 or row['energyType'] not in (1,3,5) or mission.get('cap') or mission.get('cooldown')):continue
  sims=math.ceil(needed/credits);available=min(tickets,farming.energy(profile,row['energyType'])//row['cost'])
  out.append(dict(row,credits=credits,sims=sims,availableSims=available,energyNeeded=sims*row['cost']))
 return sorted(out,key=lambda r:(0 if r['availableSims']>=r['sims'] else 1,r['energyNeeded'],r['cost']/r['credits'],r['id']))

def ensure(session,profile,target,progress):
 if type(target) is not int or not 0<target<=100000:raise ValueError('A bounded native ability credit target is required')
 before=farming.balance(profile,1);before_crystals=farming.balance(profile,2);results=[];totals=RewardTotals();error=None
 if before<target:
  # Free claims can supply the missing amount without selling inventory.
  profile,claimed=free_rewards.claim_all_free(session);results.extend(claimed.get('results',[]));totals.restore(claimed)
  error=problem(claimed)
 if not error and farming.balance(profile,1)<target:
  candidates=[r for r in shop.offers(session._initial,profile) if r.get('kind')=='shipment' and r.get('currency')==51 and r.get('iconType')==3 and shop.currency_id(r.get('iconId',''))==1 and r['price']<=farming.balance(profile,51)]
  if candidates:
   row=min(candidates,key=lambda r:(r['price'],r['key']))
   profile,receipt=shop.buy(session,dict(offerKeys=[row['key']],limits={'51':row['price']}),progress,needs={'GRIND':target},initial_profile=profile,enrich_result=False)
   results.extend(receipt['results']);totals.restore(receipt);error=problem(receipt)
 if not error and farming.balance(profile,1)<target:
  choices=farms(session._initial,profile,target-farming.balance(profile,1));row=next((r for r in choices if r['availableSims']>0),None)
  if row:
   count=min(row['sims'],row['availableSims'],20);credits=farming.balance(profile,1)
   emit(f"Conquest ability credits: farming {count} cleared mission SIMs for the missing {target-credits:,} credits")
   profile,receipt=farming.run(session,dict(nodeId=row['id'],maxSims=count,batchSize=count,crystalLimit=0),progress,enrich_result=False)
   results.extend(receipt['results']);totals.restore(receipt);error=problem(receipt)
   if not error and receipt.get('sims') and farming.balance(profile,1)-credits<receipt['sims']*row['credits']:error='The saved credit gain did not meet the native mission reward; stopped without retrying'
 current=farming.balance(profile,1)
 return profile,dict(results=results,creditsGained=max(0,current-before),creditTarget=target,creditShortfall=max(0,target-current),
  crystalsSpent=max(0,before_crystals-farming.balance(profile,2)),error=error,running=False,**totals.snapshot())

def credit_wait(initial,profile,shortfall):
 """A wake estimate cannot authorize a purchase or SIM; every wake replans."""
 if shortfall<=0:return 0
 choices=farms(initial,profile,shortfall);energy={e['type']:e for e in profile.get('energy',[])};delays=[]
 for row in choices:
  e=energy.get(row['energyType'],{});rate=e.get('regenSeconds',0);maximum=e.get('maximum',0);current=e.get('current',0)
  if type(rate) not in (int,float) or not math.isfinite(rate) or rate<=0 or row['energyNeeded']>maximum or row['sims']>farming.balance(profile,15):continue
  delays.append(max(0,row['energyNeeded']-current)*rate)
 return min(delays,default=None)
