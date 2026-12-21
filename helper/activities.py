import credit_policy
"""Account activity helpers. Mutation functions are invoked only by explicit API actions."""
import gzip,json,math
from pathlib import Path
from protocol import decode,first,text,field,RpcError
from inbox import localize
from free_rewards import active,seconds
with gzip.open(Path(__file__).with_name('activity-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
with gzip.open(Path(__file__).with_name('era-catalogue.json.gz'),'rt',encoding='utf8') as f:ERAS=json.load(f)
def mission_key(identifier):
 return ':'.join(str(first(identifier,n,'')) if n==4 else text(identifier,n) for n in range(1,6))
MISSIONS={':'.join(str(m[k]) for k in ('campaign','map','node','difficulty','mission')):m for m in DATA['missions']}
ENERGY_IDS={'PVE':1,'SHIPPVE':3,'SHIP_PVE':3,'CANTINAPVE':5,'CANTINA_PVE':5,'MOD':6}
def daily_tasks(initial,now):
 result=[]
 for raw in initial.get(21,[]):
  p=decode(raw);id=text(p,1);m=DATA['challenges'].get(id,{})
  if m.get('type')!=1 or not active(0,first(p,5),now):continue
  result.append(dict(id=id,name=localize(m.get('nameKey','')),description=localize(m.get('descKey','')).replace('{0}',str(first(p,3))),current=first(p,2),target=first(p,3),claimed=bool(first(p,4))))
 return result
def task(profile,fragment):return next((d for d in profile.get('dailies',[]) if fragment in d['id']),None)
def remaining(profile,fragment):
 d=task(profile,fragment);return max(0,d['target']-d['current']) if d and not d['claimed'] else 0
def sim_options(initial,profile):
 balances={e['type']:e['current'] for e in profile['energy']};out=[]
 for raw in initial.get(62,[]):
  status=decode(raw);identifier=decode(first(status,1,b''));m=MISSIONS.get(mission_key(identifier))
  if not m or first(status,2)<7 or not m['grind'] or (m['difficulty']!=4 and m['campaign']!='C01MB') or m['conditionalCost'] or m['cap'] or m['cooldown']:continue
  costs=m['cost']
  if len(costs)!=1:continue
  cost=costs[0];kind=ENERGY_IDS.get(cost.get('id'));amount=cost.get('minQuantity',0)
  if cost.get('type')!=8 or not kind or amount<=0 or amount!=cost.get('maxQuantity') or balances.get(kind,0)<amount:continue
  out.append(dict(mission=m,identifier=first(status,1),energyType=kind,cost=amount,balance=balances[kind]))
 return sorted(out,key=lambda o:(o['balance'],-o['energyType'],o['mission']['map'],o['mission']['mission']),reverse=True)
def credit_shipments(initial,now):
 out=[]
 for raw in decode(first(initial,18,b'')).get(10,[]):
  shipment=decode(raw)
  if first(shipment,1,2)!=2:continue
  for raw_item in shipment.get(2,[]):
   item=decode(raw_item);cost=decode(first(item,14,b''));price=first(cost,4)
   if first(item,17) or not active(first(item,15),first(item,16),now) or text(item,18):continue
   if first(cost,2,1)!=3 or text(cost,1)!='GRIND' or not 0<price<=10000 or price!=first(cost,5):continue
   out.append(dict(id=text(item,12),price=price,shipmentType=2))
 return sorted(out,key=lambda x:(x['price'],x['id']))
def bronzium_quote(initial,profile):
 item=next((decode(r) for r in decode(first(initial,18,b'')).get(1,[]) if text(decode(r),1)=='premium-pack-silver'),None)
 balance=next((c['quantity'] for c in profile['currencies'] if c['type']==4),0)
 if not item:return dict(available=False,balance=balance,reason='Bronzium offer is unavailable')
 offer=next((decode(r) for r in item.get(2,[]) if first(decode(r),1,1)==4),None)
 if not offer or text(offer,4) or text(offer,7) or text(offer,17) or first(offer,2)!=250:return dict(available=False,balance=balance,reason='The expected 250-ally-point offer could not be verified')
 return dict(available=balance>=250,balance=balance,cost=250,cards=balance//250,remainder=balance%250,batchSize=max(1,min(10,first(item,6,1) or 1)))
def spend_ally_points(session,progress=lambda result:None,cancelled=lambda:False,previous=None):
 from rewards import RewardTotals
 profile=session.account();quote=bronzium_quote(session._initial,profile)
 if not quote['available']:return profile,dict(cards=0,spent=0,error=quote.get('reason','Not enough ally points'))
 previous=previous or {};cards=previous.get('cards',0);spent=previous.get('spent',0);received_cards=cards;budget=min(previous.get('budget',quote['balance']),spent+quote['balance']);error=None;totals=RewardTotals(u['definition'] for u in profile.get('roster',[]));totals.restore(previous)
 since_refresh=0;needs_refresh=False
 for _ in range(2000):
  if cancelled():break
  q=bronzium_quote(session._initial,profile);count=min(q.get('batchSize',1),(budget-spent)//250,q.get('cards',0))
  if not q['available'] or count<=0:break
  try:
   before=q['balance'];response=session.rpc('StoreRpc','BuyItem',field(1,'premium-pack-silver')+field(2,4)+field(5,6)+field(9,count));totals.receive(response);received_cards+=count
   receipt_debits=[]
   for delta in response.get(1,[]):
    for raw_currency in decode(first(decode(delta),2,b'')).get(1,[]):
     currency=decode(raw_currency)
     if first(currency,1,1)==4:receipt_debits.append(first(currency,2))
   receipt_spent=first(response,2,None);expected=count*250
   if (receipt_debits and sum(receipt_debits)==expected and receipt_spent in (None,0,expected)) or (not receipt_debits and receipt_spent==expected):
    debit=expected
    for currency in profile['currencies']:
     if currency['type']==4:currency['quantity']=before-debit
    since_refresh+=count;needs_refresh=True
   else:
    profile=session.account();after=bronzium_quote(session._initial,profile)['balance'];debit=before-after;since_refresh=0;needs_refresh=False
   if debit!=count*250:error='Ally point debit did not match the quoted card cost. Stopped for review.';break
   cards+=count;spent+=debit
   refreshed=None
   if since_refresh>=20:
    expected_balance=bronzium_quote(session._initial,profile)['balance'];profile=session.account();since_refresh=0;needs_refresh=False;refreshed=profile
    if bronzium_quote(session._initial,profile)['balance']!=expected_balance:error='Ally-point balance changed outside the recorded purchases. Stopped for review.'
   progress(dict(cards=cards,spent=spent,budget=budget,balance=bronzium_quote(session._initial,profile)['balance'],unverifiedCards=received_cards-cards,refreshedProfile=refreshed,**totals.snapshot()))
   if error:break
  except RpcError as failure:error=f'Bronzium purchase rejected by the server (code {failure.code}).';break
  except Exception:error='A card purchase could not be confirmed. Stopped without retrying.';break
 if needs_refresh:
  try:
   expected_balance=bronzium_quote(session._initial,profile)['balance'];profile=session.account()
   if bronzium_quote(session._initial,profile)['balance']!=expected_balance:error=error or 'Final ally-point balance did not match the purchase receipts. Refresh before resuming.'
  except Exception:error=error or 'Final balance refresh failed. Rewards are retained; refresh before resuming.'
 return profile,dict(cards=cards,spent=spent,budget=budget,error=error,cancelled=cancelled(),running=False,unverifiedCards=received_cards-cards,**totals.snapshot())
DAILY_ENERGY_TYPES={
 'daily_spend_100_energy_pre_episodes':{1,5},'daily_spend_100_energy':{1,5},
 'daily_spend_200_energy':{1,5},'daily_spend_300_energy':{1,5},
 'daily_spend_400_energy':{1,5,6},'daily_spend_500_energy':{1,3,5,6},
 'daily_spend_600_energy_level_85':{1,3,5,6},
}

def daily_energy_targets(profile):
 # Native daily descriptions specify which energies count at each level.
 return [dict(id=d['id'],remaining=max(0,d['target']-d['current']),types=DAILY_ENERGY_TYPES[d['id']]) for d in profile.get('dailies',[]) if d['id'] in DAILY_ENERGY_TYPES and not d['claimed'] and d['current']<d['target']]

def run_resource_dailies(session,progress=lambda result:None):
 profile=session.account();results=[];credit_budget=30000;sim_verified=False
 while remaining(profile,'purchase_shipments')>0:
  options=credit_shipments(session._initial,profile['serverTime'])
  item=next((x for x in options if x['price']<=credit_policy.remaining(credit_limit,profile,1,credit_spent)),None)
  if not item:results.append(dict(activity='Shipments',status='blocked',reason='No suitable credit shipment available within the configured available-credit limit'));break
  before=remaining(profile,'purchase_shipments');wallet={c['type']:c['quantity'] for c in profile.get('currencies',[])}
  session.rpc('StoreRpc','BuyShipmentItem',field(1,2)+field(2,item['id']));profile=session.account()
  after={c['type']:c['quantity'] for c in profile.get('currencies',[])};debit=wallet.get(1,0)-after.get(1,0);credit_spent+=max(0,debit)
  advanced=remaining(profile,'purchase_shipments')<before and debit==item['price'] and wallet.get(2,0)==after.get(2,0);results.append(dict(activity='Shipments',status='completed' if advanced else 'unverified',credits=max(0,debit)));progress(results)
  if not advanced:break
 for _ in range(150):
  targets=daily_energy_targets(profile)
  if not targets:break
  tickets=next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==15),0)
  if tickets<=0:results.append(dict(activity='Energy daily',status='blocked',reason='No SIM tickets remain'));break
  options=[(o,t) for t in sorted(targets,key=lambda t:t['remaining']) for o in sim_options(session._initial,profile) if o['energyType'] in t['types']]
  if not options:results.append(dict(activity='Energy daily',status='blocked',reason='No affordable cleared mission with a verified energy cost'));break
  o,target=options[0];needed=target['remaining'];count=min(20 if sim_verified else 1,tickets,o['balance']//o['cost'],math.ceil(needed/o['cost']))
  request=field(1,field(1,o['identifier'])+field(2,count))+field(2,1)
  session.rpc('BattleRpc','RedeemGrindTicketsMulti',request);profile=session.account()
  after=next((d for d in profile.get('dailies',[]) if d['id']==target['id']),None)
  advanced=bool(after and after['target']-after['current']<needed)
  results.append(dict(activity='Energy daily',questId=target['id'],status='completed' if advanced else 'unverified',mission=o['mission']['campaign']+':'+o['mission']['map']+':'+o['mission']['mission'],sims=count,energy=count*o['cost']));progress(results)
  if not advanced:break
  sim_verified=True
 return profile,results

def challenge_options(initial,events,now,fleet=False):
 cleared=[]
 for raw in initial.get(62,[]):
  status=decode(raw);identifier=decode(first(status,1,b''));m=MISSIONS.get(mission_key(identifier))
  if first(status,2)!=7 or not m or not m['mission'] or m['cost'] or m['conditionalCost']:continue
  if fleet:
   if (m['campaign'],m['map'])!=('SHIP_EVENTS','SHIP'):continue
  elif (m['campaign'],m['map'])!=('EVENTS','CHALLENGES'):continue
  cleared.append((m,first(status,1)))
 out=[]
 for raw in events.get(1,[]):
  event=decode(raw)
  for raw_instance in event.get(10,[]):
   instance=decode(raw_instance)
   if not active(seconds(first(instance,2)),seconds(first(instance,3)),now):continue
   parent=decode(first(instance,7,b''))
   for m,identifier in cleared:
    if all((str(first(parent,n,'')) if n==4 else text(parent,n))==str(m[k]) for n,k in ((1,'campaign'),(2,'map'),(3,'node'),(4,'difficulty'))):
     out.append(dict(event=text(event,1),instance=text(instance,1),identifier=identifier,mission=m))
 return sorted(out,key=lambda o:o['mission']['mission'],reverse=True)

def run_challenge_dailies(session,progress=lambda result:None):
 profile=session.account();results=[]
 if not any(remaining(profile,fragment) for fragment in ('complete_challenge_battle','complete_ship_challenge')):return profile,results
 events=session.rpc('BattleRpc','GetEvents')
 for fleet,fragment,label in ((False,'complete_challenge_battle','Challenges'),(True,'complete_ship_challenge','Fleet challenges')):
  rejected=set()
  for _ in range(8):
   before=remaining(profile,fragment)
   if not before:break
   tickets=next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==15),0)
   if tickets<=0:
    results.append(dict(activity=label,status='blocked',reason='No SIM tickets remain; challenge simulation skipped'));progress(results);break
   options=challenge_options(session._initial,events,profile['serverTime'],fleet)
   o=next((x for x in options if x['event'] not in rejected),None)
   if not o:results.append(dict(activity=label,status='blocked',reason='No active cleared challenge available for simulation'));progress(results);break
   request=field(1,field(1,o['identifier'])+field(2,1)+field(3,o['event'])+field(4,o['instance']))+field(2,1)
   try:session.rpc('BattleRpc','RedeemGrindTicketsMulti',request)
   except RpcError as error:
    rejected.add(o['event']);results.append(dict(activity=label,status='blocked' if error.code==40 else 'not-claimed',reason='Insufficient challenge resources or attempts (server code 40); no retry attempted' if error.code==40 else f'Server response {error.code}'));progress(results)
    if error.code==40:break
    continue
   profile=session.account();advanced=remaining(profile,fragment)<before
   results.append(dict(activity=label,status='completed' if advanced else 'unverified',mission=o['mission']['mission']));progress(results)
   if not advanced:break
 return profile,results

def run_arena_daily(session):
 profile=session.account()
 if not remaining(profile,'complete_fleet_arena'):return profile,[]
 from battles import enter_and_retreat
 arena=session.rpc('PlayerRpc','GetPlayerArenaProfile',field(1,text(session._initial,1)))
 fleet=next((decode(raw) for raw in arena.get(5,[]) if first(decode(raw),1)==2),None)
 if not fleet or not decode(first(fleet,3,b'')).get(1):return profile,[dict(activity='Fleet Arena',status='blocked',reason='No saved fleet arena squad')]
 matches=session.rpc('MatchMakingRpc','FindPlayer',field(4,2));opponent=next((decode(raw) for raw in matches.get(1,[]) if text(decode(raw),1)),None)
 if not opponent:return profile,[dict(activity='Fleet Arena',status='blocked',reason='No eligible fleet opponent returned')]
 profile=enter_and_retreat(session,field(4,first(fleet,3))+field(7,2)+field(8,text(opponent,1)),2)
 return profile,[dict(activity='Fleet Arena',status='completed' if not remaining(profile,'complete_fleet_arena') else 'unverified')]

def run_galactic_war_daily(session):
 profile=session.account()
 if not remaining(profile,'complete_galactic_war'):return profile,[]
 from war import war_quotes,execute
 from galactic_war_bootstrap import start
 profile,results=start(session,profile)
 wars=war_quotes(session._initial,profile['serverTime']);war=next((w for w in wars if w['known'] and not w['invalid']),None)
 if not war:return profile,[dict(activity='Galactic War daily',status='blocked',reason='No Galactic War is available')]
 if war['complete'] and war['resetAvailable']:
  profile,result=execute(session,{'warId':war['id']},lambda _:None,'restart');results+=result['results']
  if result['error']:return profile,results+[dict(activity='Galactic War daily',status='blocked',reason=result['error'])]
  war=next(w for w in war_quotes(session._initial,profile['serverTime']) if w['id']==war['id'])
 if war['simAvailable']:
  profile,result=execute(session,{'warId':war['id']},lambda _:None,'sim');results+=result['results']
  if result['error']:results.append(dict(activity='Galactic War daily',status='blocked',reason=result['error']))
 elif remaining(profile,'complete_galactic_war'):
  # A lower-level account may legitimately lack server SIM eligibility.
  # Claim existing free chests before selecting its native unlocked opponent.
  if war['claimableChests']:
   profile,result=execute(session,{'warId':war['id']},lambda _:None,'claim');results+=result['results']
   if result['error'] or any(row.get('status')=='unverified' for row in result['results']):
    raise RuntimeError(result['error'] or 'Galactic War chest claim could not be confirmed')
   war=next(w for w in war_quotes(session._initial,profile['serverTime']) if w['id']==war['id'])
   if war['complete'] and war['resetAvailable']:
    profile,result=execute(session,{'warId':war['id']},lambda _:None,'restart');results+=result['results']
    if result['error'] or any(row.get('status')=='unverified' for row in result['results']):
     raise RuntimeError(result['error'] or 'Galactic War restart could not be confirmed')
    war=next(w for w in war_quotes(session._initial,profile['serverTime']) if w['id']==war['id'])
   if war['simAvailable']:
    profile,result=execute(session,{'warId':war['id']},lambda _:None,'sim');results+=result['results']
    if result['error']:results.append(dict(activity='Galactic War daily',status='blocked',reason=result['error']))
    if remaining(profile,'complete_galactic_war'):
     results.append(dict(activity='Galactic War daily',status='incomplete',reason='Galactic War daily credit was not returned'))
    return profile,results
  from galactic_war_daily import attempt,UnsupportedWarDaily
  try:profile,result=attempt(session,profile)
  except UnsupportedWarDaily as error:
   return profile,results+[dict(activity='Galactic War daily',status='incomplete',reason=str(error))]
  results+=result['results']
  if result['error']:raise RuntimeError(result['error'])
  return profile,results
 if remaining(profile,'complete_galactic_war'):results.append(dict(activity='Galactic War daily',status='incomplete',reason='No eligible remaining simulation or free completed-war restart'))
 return profile,results

def coliseum_plan(initial,now):
 from coliseum_roster import plan
 row=plan(initial,now)
 return row['request'] if row else None

def run_coliseum_daily(session):
 from coliseum import daily
 profile,result=daily(session)
 rows=result['results']
 if result.get('error'):
  rows.append(dict(activity='Coliseum daily',status='unverified',reason=result['error']))
 return profile,rows
