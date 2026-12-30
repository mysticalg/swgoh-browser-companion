"""Five-dot mod farming using native cleared nodes and verified received mods."""
import gzip,json,math
from collections import Counter
from pathlib import Path
import farming,modquests,job_control,inbox
from protocol import account_snapshot,text
from inbox import localize
from rewards import RewardTotals
from operation_log import emit
with gzip.open(Path(__file__).with_name('mod-farming-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
WEIGHTS={'4':4,'2':2,'1':2} # Speed, Offense, Health; balance current holdings.

def mod_name(mod):
 definition=DATA['definitions'].get(text(mod,2),{});meta=DATA['sets'].get(definition.get('setId'),{})
 return f"{definition.get('rarity','?')}-dot {localize(meta.get('nameKey','')) or 'unknown set'} mod"

def choose(initial,profile):
 held={}
 for mod in modquests.mods(initial):
  meta=DATA['definitions'].get(text(mod,2),{})
  if meta.get('rarity',0)>=5:held[meta['setId']]=held.get(meta['setId'],0)+1
 eligible=[dict(node,**DATA['nodes'][node['id']]) for node in farming.nodes(initial,profile) if node['energyType']==6 and not node['blocked'] and node['id'] in DATA['nodes'] and node['cost']==DATA['nodes'][node['id']]['cost']]
 return min(eligible,key=lambda n:(n['setId'] not in WEIGHTS,held.get(n['setId'],0)/WEIGHTS.get(n['setId'],1),n['cost'],n['id']),default=None)

def run(session,payload,progress):
 if set(payload)-{'crystalLimit','maxSims'}:raise ValueError('Unknown mod farming option')
 budget=payload.get('crystalLimit',0);maximum=payload.get('maxSims',120)
 if type(budget)!=int or not 0<=budget<=100000 or type(maximum)!=int or not 1<=maximum<=1000:raise ValueError('Choose valid mod farming limits')
 profile=account_snapshot(session);results=[];totals=RewardTotals();spent=0;sims=0;error=None;reason=None;drops_per_sim=1
 for _ in range(1000):
  job_control.checkpoint()
  if sims>=maximum:reason='Mod simulation limit reached';break
  local=getattr(session,'_smart_snapshot',None)
  pending=local.overflow_mods() if local is not None and callable(getattr(local,'overflow_mods',None)) else []
  if pending:reason='Mod drops overflowed into the inbox; manage mod storage before further farming or refills';break
  slots,reason=inbox.farm_capacity(session._initial,profile.get('serverTime',0),session)
  if not slots:break
  if slots<drops_per_sim:reason='Keeping the mod storage reserve for the verified bonus drop rate';break
  row=choose(session._initial,profile)
  if not row:reason='No verified cleared five-dot mod reward node is available';break
  if farming.balance(profile,15)<=0:reason='No SIM tickets remain; mod energy was not spent and no refill was bought';break
  if farming.energy(profile,6)<row['cost'] and spent>=budget:reason='Mod energy exhausted; remaining crystal allowance is zero';break
  before={text(m,1) for m in modquests.mods(session._initial)}|{text(m,1) for m in pending};before_crystals=farming.balance(profile,2)
  set_name=localize(DATA['sets'].get(row['setId'],{}).get('nameKey','')) or row['setId'];emit('Farm five-dot '+set_name+' mods · '+str(farming.energy(profile,6))+' mod energy available')
  profile,value=farming.run(session,dict(nodeId=row['id'],maxSims=min(1 if sims==0 else 10,maximum-sims,slots//drops_per_sim),crystalLimit=max(0,budget-spent)),progress,enrich_result=False)
  spent+=max(value.get('spent',0),max(0,before_crystals-farming.balance(profile,2)));sims+=value.get('sims',0);results+=value.get('results',[])
  previous=totals.receipts;totals.restore(value);totals.receipts+=previous
  if value.get('error'):error=value['error'];break
  if not value.get('sims'):reason=value.get('reason');break
  pending=local.overflow_mods() if local is not None and callable(getattr(local,'overflow_mods',None)) else []
  received_by_id={text(m,1):m for m in modquests.mods(session._initial)+pending if text(m,1) not in before}
  received=list(received_by_id.values())
  expected=Counter()
  for reward in value.get('rewards',[]):
   if reward.get('category')=='Mods':
    count=reward.get('quantity')
    if type(count) is not int or count<=0:error='Mod reward count could not be verified; stopped without retrying';break
    expected[str(reward['id'])]+=count
  if error:break
  observed=Counter(text(m,2) for m in received)
  # Double-drop events can grant several mods per SIM. Require an exact
  # definition/count match between the receipt and newly held instances.
  count_matches=bool(received) and (observed==expected if expected else len(received)==value['sims'])
  if not count_matches or any(DATA['definitions'].get(text(m,2),{}).get('rarity')!=5 or DATA['definitions'].get(text(m,2),{}).get('setId')!=row['setId'] for m in received):
   error='Mod drops did not match the five-dot set preview; stopped without retrying';break
  drops_per_sim=max(drops_per_sim,math.ceil(len(received)/value['sims']))
  if not any(r.get('category')=='Mods' for r in value.get('rewards',[])):
   for mod in received:totals.add('Mods',text(mod,2),mod_name(mod),1)
  emit(f"Mod farming verified · {len(received)} five-dot {set_name} mods · {value['sims']*row['cost']} mod energy",'success')
  if spent>budget:error='Mod crystal spending exceeded the remaining run allowance';break
  progress(dict(results=list(results),sims=sims,crystalsSpent=spent,running=True,**totals.snapshot()))
  if pending:reason='Mod drops overflowed into the inbox; manage mod storage before further farming or refills';break
 return profile,dict(results=results,sims=sims,crystalsSpent=spent,crystalLimit=budget,reason=reason,error=error,running=False,**totals.snapshot())
