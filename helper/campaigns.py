import refill_policy
"""Three-star campaign progression, using current server unlocks and an explicit refill budget."""
import gzip,json
from pathlib import Path
from protocol import decode,first,text,field,RpcError
from activities import MISSIONS,mission_key,ENERGY_IDS
from events import event_squad,entry_limit
from farming import refill_quote,balance,energy
from rewards import RewardTotals
from battles import enter_and_report_win
with gzip.open(Path(__file__).with_name('campaign-entry.json.gz'),'rt',encoding='utf8') as f:ENTRY=json.load(f)

def options(session,profile):
 rows=[]
 for raw in session._initial.get(62,[]):
  status=decode(raw);identifier=first(status,1,b'');key=mission_key(decode(identifier));progress=first(status,2)
  if key not in ENTRY or not 3<=progress<7:continue
  m=MISSIONS.get(key)
  if not m or m['conditionalCost'] or len(m['cost'])!=1:continue
  c=m['cost'][0];kind=ENERGY_IDS.get(c.get('id'));cost=c.get('minQuantity',0)
  if c.get('type')!=8 or not kind or cost<=0 or cost!=c.get('maxQuantity'):continue
  entry=dict(ENTRY[key]);entry['requirements']=list(entry['requirements'])
  if m['campaign'] in ('C01L','C01D'):entry['requirements'].append(dict(categoryId=['alignment_light' if m['campaign']=='C01L' else 'alignment_dark'],matchType=2))
  limit=entry_limit(session._initial,m,profile['serverTime']);squad=event_squad(session._initial,entry,7 if entry['supplied'] else 31 if m['campaign']=='C01MB' else 2 if m['campaign']=='C01L' else 3 if m['campaign']=='C01D' else 1)
  rows.append(dict(id=key,identifier=identifier,squad=squad,energyType=kind,cost=cost,progress=progress,reason=limit['reason'] if limit else 'No eligible squad' if squad is None else None))
 return sorted(rows,key=lambda r:(r['progress']!=3,r['id']))

def run(session,payload,progress):
 if set(payload)-{'crystalLimit','maxBattles'}:raise ValueError('Unknown campaign option')
 budget=refill_policy.limit(payload.get('crystalLimit',refill_policy.AUTO));maximum=payload.get('maxBattles',100)
 if type(maximum)!=int or not 1<=maximum<=1000:raise ValueError('Set a valid crystal budget and battle limit')
 profile=session.account();seen=set();results=[];spent=0;totals=RewardTotals();error=None
 for _ in range(maximum):
  row=next((r for r in options(session,profile) if not r['reason'] and r['id'] not in seen),None)
  if not row:break
  seen.add(row['id']);kind=row['energyType'];available=energy(profile,kind)
  if available<row['cost']:
   quote=refill_quote(session._initial,kind,profile['serverTime'])
   if not quote or not refill_policy.within(budget,spent,quote['price']) or quote['price']>balance(profile,2):results.append(dict(activity=row['id'],status='blocked',reason='Energy exhausted or next refill exceeds remaining crystal limit'));continue
   before=balance(profile,2)
   try:
    refill_policy.purchase(session,kind);profile=session.account();debit=before-balance(profile,2);spent+=max(0,debit)
    if debit!=quote['price'] or energy(profile,kind)<=available:error='Campaign refill cost or energy did not match the preview; stopped without retrying';break
   except Exception:error='Campaign refill could not be confirmed; stopped without retrying';break
  try:
   start=field(1,row['identifier'])+field(7,1)
   if row['squad']:start+=field(4,row['squad'])
   profile,response=enter_and_report_win(session,start,1,3);totals.receive(response)
   after=next((first(decode(r),2) for r in session._initial.get(62,[]) if first(decode(r),1)==row['identifier']),0);verified=after==7
   results.append(dict(activity=row['id'],status='three stars' if verified else 'unverified',stars=3 if verified else None))
   if not verified:error='Three-star completion was not confirmed by the server; stopped without retrying';break
  except RpcError as failure:
   results.append(dict(activity=row['id'],status='server-declined',reason=f'Server code {failure.code}'))
   if failure.code in (4,5):error='The game session needs attention';break
  progress(dict(results=list(results),crystalsSpent=spent,crystalLimit=budget,running=True,**totals.snapshot()))
 remaining=[dict(id=r['id'],reason=r['reason'] or 'Awaiting energy or another run') for r in options(session,profile)]
 return profile,dict(results=results,remaining=remaining,crystalsSpent=spent,crystalLimit=budget,running=False,error=error,**totals.snapshot())
