"""Bounded official-client jobs. Never submits BattleStart/Finish or combat counts.

A connected visual driver plays the official client. Only fresh account snapshots
establish objective progress. An unverified or unchanged result stops the job.
"""
import secrets,time,sys,re
from protocol import account_snapshot,finish_snapshot,decode,first,text
from questcombat import conditions,DATA,battle_plan
from activities import MISSIONS,ENERGY_IDS
from farming import balance,energy
from inbox import localize

ACTIVE={'armed','playing','cancelling'}
def active(session):return getattr(session,'_native_job',{}).get('status') in ACTIVE
def counters(initial,profile):return {text(decode(raw),1):dict(current=first(decode(raw),2),target=first(decode(raw),3)) for raw in initial.get(21,[])}
def owned_options(row,profile):
 roster={u['definition']:u for u in profile.get('roster',[])}
 if row['kind']!='squad-win':return [row['base']] if row.get('base') in roster else []
 desc=row['description'].lower();category=row.get('category')
 def match(base):
  if 'rebel trooper' in desc:return any(s in base for s in ('CASSIAN','BISTAN','CINTA','DROGAN','PAO','VEL','HOTHREBEL','SCARIF'))
  if category in ('affiliation_KX_droid','affiliation_rebeladmiral'):return category in DATA['units'].get(base,{}).get('categories',[])
  return base==row.get('base')
 return sorted((b for b in roster if match(b)),key=lambda b:(roster[b]['level'],roster[b]['gear'],roster[b]['stars']),reverse=True)
def plan(session,profile):
 from native_effects import options as effect_options
 rows=conditions(session._initial,profile);targets=[];units=[];abilities=effect_options(session._initial,profile);tactics=[]
 for row in rows:
  if row['kind']!='squad-win' or not row.get('eligible'):continue
  if not any(s in row['description'].lower() for s in ('kx-series','rebel admiral','rebel trooper')):continue
  choices=owned_options(row,profile)
  base=next((b for b in choices if 'alignment_light' in DATA['units'].get(b,{}).get('categories',[])),None)
  if base:
   targets.append(dict(row,base=base))
   if base not in units:units.append(base)
 if not targets:
  for row in rows:
   if re.match(r'^Requires \d+ .* shards',row.get('reason') or ''):continue
   tag='offense_up' if row['kind']=='effect-gain' else row.get('tag')
   choice=next((a for a in abilities if tag and tag in a['effects']),None)
   if choice:targets=[row];units=[choice['base']];tactics=[dict(ability=choice['name'],base=choice['base'],description=choice['description'],note=choice['note'])];break
 if not targets:return dict(ready=False,reason='No remaining supported native combat objective has an owned eligible squad or ability tier.',targets=[],units=[],effectOptions=abilities)
 alignment=next((t for t in DATA['units'].get(units[0],{}).get('categories',[]) if t in ('alignment_light','alignment_dark')),None)
 fighters=sorted((u for u in profile.get('roster',[]) if alignment in DATA['units'].get(u['definition'],{}).get('categories',[]) and ('affiliation_rebelfighter' in DATA['units'].get(u['definition'],{}).get('categories',[]) or tactics)),key=lambda u:(u['level'],u['gear'],u['stars']),reverse=True)
 for u in fighters:
  if len(units)<5 and u['definition'] not in units:units.append(u['definition'])
 chosen=battle_plan(session,profile,dict(base=units[0]),[dict(base=b) for b in units[1:]],allow_energy_shortage=True)
 if not chosen:return dict(ready=False,reason='No affordable cleared campaign supports this squad.',targets=targets,units=units)
 mission=MISSIONS[chosen['id']]
 if mission['campaign'] not in ('C01L','C01D') or ENERGY_IDS.get(mission['cost'][0].get('id'))!=1:return dict(ready=False,reason='This driver requires a regular-energy Light/Dark Side mission.',targets=targets,units=units)
 cells=[decode(r) for r in decode(chosen['squad']).get(1,[])];bases=[text(c,2).split(':')[0] for c in cells]
 return dict(ready=True,mission=chosen['id'],missionName=localize(mission.get('nameKey','')),energyCost=chosen['cost'],energyType=1,targets=[dict(id=r['id'],description=r['description'],current=r['current'],target=r['target']) for r in targets],units=[dict(base=b,name=DATA['units'].get(b,{}).get('name',b)) for b in bases],effectOptions=abilities,tactics=tactics,reason='Official client plays this squad; refreshed counters determine success. No combat result is supplied by the helper.')
def public(session):
 job=getattr(session,'_native_job',None)
 return {k:v for k,v in job.items() if not k.startswith('_')} if job else None
def decorate(session,profile):
 profile=finish_snapshot(session,profile);profile['nativeCombat']=public(session);session._native_last_profile=profile
 return profile
def prepare(session,payload,progress):
 if payload:raise ValueError('Prepare does not accept battle outcomes or counts.')
 if active(session):raise ValueError('Stop the active official-client run first.')
 profile=account_snapshot(session);p=plan(session,profile);token=secrets.token_urlsafe(24)
 session._native_prepared=dict(token=token,expires=time.time()+600,ally=profile['allyCode'],plan=p)
 return decorate(session,profile),dict(plan=p,token=token,expiresAt=int(time.time()+600),running=False)
def heartbeat(session,payload,progress):
 if set(payload)-{'driver','observedAllyCode'} or payload.get('driver')!='codex-sky-v1':raise ValueError('Unknown official-client driver')
 profile=account_snapshot(session)
 observed=str(payload.get('observedAllyCode','')).replace('-','').replace(' ','')
 if observed!=str(profile['allyCode']):
  session._native_driver_seen=0
  session._native_driver_ally=None
  raise ValueError('Read the official client ally code and match the connected account before starting.')
 session._native_driver_ally=observed
 session._native_driver_seen=time.time()
 return decorate(session,profile),dict(connected=True,driver='codex-sky-v1',running=False)
def start(session,payload,progress):
 if set(payload)-{'token','maxBattles','energyLimit','confirm','allow50Refills'}:raise ValueError('Unknown official-client run setting')
 prepared=getattr(session,'_native_prepared',None)
 if active(session):raise ValueError('An official-client job is already active.')
 if not prepared or payload.get('token')!=prepared['token'] or time.time()>prepared['expires']:raise ValueError('Prepare a fresh official-client plan.')
 if payload.get('confirm')!='RUN REAL CLIENT BATTLES':raise ValueError('Confirm the real-client battle/energy limit first.')
 maximum=payload.get('maxBattles',7);limit=payload.get('energyLimit',42)
 allow_refills=payload.get('allow50Refills',True)
 if type(allow_refills)!=bool:raise ValueError('Choose whether daily 50-crystal refills are allowed.')
 if type(maximum)!=int or not 1<=maximum<=50 or type(limit)!=int or not 0<=limit<=300:raise ValueError('Use 1–50 battles and 0–300 existing regular energy.')
 if time.time()-getattr(session,'_native_driver_seen',0)>30:raise ValueError('Connect the official-client visual driver before starting.')
 main=sys.modules.get('__main__')
 if not getattr(getattr(main,'Handler',None),'native_combat_guard',False):raise ValueError('Restart the updated helper before real-client jobs: exclusive account-action guard is required.')
 profile=account_snapshot(session)
 if profile['allyCode']!=prepared['ally']:raise ValueError('Account changed; prepare again.')
 if str(profile['allyCode'])!=getattr(session,'_native_driver_ally',None):raise ValueError('Official-client account identity has not been verified.')
 p=plan(session,profile)
 if not p['ready'] or p['energyType']!=1:raise ValueError(p['reason'])
 session._native_prepared=None
 session._native_job=dict(id=secrets.token_urlsafe(16),token=secrets.token_urlsafe(24),status='armed',plan=p,maxBattles=maximum,energyLimit=limit,reservedEnergy=0,battles=0,results=[],allow50Refills=allow_refills,refillCrystalsSpent=0,_ally=profile['allyCode'],_before=None)
 return decorate(session,profile),dict(job=public(session),running=False)
def job_for(session,payload):
 job=getattr(session,'_native_job',None)
 if not job or not secrets.compare_digest(str(payload.get('token','')),job['token']):raise ValueError('Stale official-client job token')
 return job

def preflight(session,payload,progress):
 """The official client checks energy before showing the squad screen."""
 if set(payload)-{'token','mission','observedRefillPrice'}:raise ValueError('Unknown native energy preflight setting')
 job=job_for(session,payload);p=job['plan']
 if job['status']!='armed' or payload.get('mission')!=p['mission']:raise ValueError('Observe the reviewed mission before energy preflight.')
 if job['battles']>=job['maxBattles'] or job['reservedEnergy']+p['energyCost']>job['energyLimit']:raise ValueError('Battle or energy limit reached; no refill is needed.')
 profile=account_snapshot(session)
 if profile['allyCode']!=job['_ally']:job['status']='stopped';raise ValueError('Account changed; stopped.')
 spent=0
 if energy(profile,1)<p['energyCost']:
  if not job.get('allow50Refills') or type(payload.get('observedRefillPrice'))!=int or payload['observedRefillPrice']!=50:raise ValueError('A reviewed 50-crystal refill must be enabled and observed in the official client.')
  import refill_policy
  try:refill_policy.purchase(session,1)
  except BaseException:
   job['status']='stopped'
   raise
  spent=50;job['refillCrystalsSpent']+=spent;profile=account_snapshot(session)
 return decorate(session,profile),dict(energyReady=energy(profile,1)>=p['energyCost'],crystalsSpent=spent,job=public(session),running=False)
def before(session,payload,progress):
 if set(payload)-{'token','mission','squad'}:raise ValueError('Unknown pre-battle observation')
 job=job_for(session,payload)
 if job['status']!='armed':raise ValueError('No fresh battle is armed; never retry an uncertain battle.')
 p=job['plan']
 if payload.get('mission')!=p['mission'] or payload.get('squad')!=[u['base'] for u in p['units']]:raise ValueError('Observed official mission/squad does not match the reviewed plan.')
 profile=account_snapshot(session)
 if profile['allyCode']!=job['_ally']:job['status']='stopped';raise ValueError('Account changed; stopped.')
 cost=p['energyCost']
 if job['battles']>=job['maxBattles'] or job['reservedEnergy']+cost>job['energyLimit']:
  job['status']='stopped';return decorate(session,profile),dict(job=public(session),permit=False,reason='Battle or existing-energy limit reached.',running=False)
 if energy(profile,1)<cost and job.get('allow50Refills'):
  import refill_policy
  refill_policy.purchase(session,1);profile=account_snapshot(session);job['refillCrystalsSpent']+=50
 if energy(profile,1)<cost:
  job['status']='stopped';return decorate(session,profile),dict(job=public(session),permit=False,reason='Existing regular energy exhausted; no refill was authorised.',running=False)
 job['_before']=dict(counters=counters(session._initial,profile),crystals=balance(profile,2),credits=balance(profile,1),energy=energy(profile,1),at=time.time())
 job['reservedEnergy']+=cost;job['battles']+=1;job['status']='playing';ticket=secrets.token_urlsafe(24);job['_ticket']=ticket
 return decorate(session,profile),dict(permit=True,ticket=ticket,energyCost=cost,job=public(session),running=False)
def verify(session,payload,progress):
 if set(payload)-{'token','ticket','observedOutcome'}:raise ValueError('Combat statistics cannot be supplied by the driver.')
 job=job_for(session,payload)
 if job['status'] not in ('playing','cancelling') or not job.get('_before') or payload.get('ticket')!=job.get('_ticket'):raise ValueError('No unverified real battle matches this ticket.')
 profile=account_snapshot(session);before_state=job['_before'];after=counters(session._initial,profile);deltas=[]
 if profile['allyCode']!=job['_ally']:job['status']='stopped';raise ValueError('Account changed during battle.')
 for id,before_counter in before_state['counters'].items():
  if id in after and after[id]['current']>before_counter['current']:deltas.append(dict(id=id,before=before_counter['current'],current=after[id]['current'],target=after[id]['target']))
 outcome=payload.get('observedOutcome')
 if outcome not in ('victory','defeat','unknown'):raise ValueError('Record only an actually observed result screen.')
 safe=balance(profile,2)==before_state['crystals'] and balance(profile,1)>=before_state['credits'] and before_state['energy']-energy(profile,1)<=job['plan']['energyCost']
 selected_ids={r['id'] for r in job['plan']['targets']}
 verified=any(d['id'] in selected_ids for d in deltas) and outcome=='victory' and safe
 job['results'].append(dict(battle=job['battles'],status='server-progress-verified' if verified else 'unverified',observedOutcome=outcome,deltas=deltas))
 job['_before']=None;job['_ticket']=None
 done=all(r['id'] in after and after[r['id']]['current']>=r['target'] for r in job['plan']['targets'])
 job['status']='completed' if verified and done else 'armed' if verified and safe and job['status']!='cancelling' and job['battles']<job['maxBattles'] and job['reservedEnergy']+job['plan']['energyCost']<=job['energyLimit'] else 'stopped'
 if not verified:job['reason']='No verified quest advancement or unexpected resource change; stopped without retrying.'
 return decorate(session,profile),dict(job=public(session),running=False)
def cancel(session,payload,progress):
 if set(payload)!={'token'}:raise ValueError('Choose the official-client job to stop.')
 job=job_for(session,payload);job['status']='cancelling' if job['status']=='playing' else 'stopped'
 # Stopping must still work when the official client has renewed its session.
 # No refresh is needed to prevent the next action; keep the last verified data.
 profile=getattr(session,'_native_last_profile',None)
 if profile is None:profile=account_snapshot(session)
 profile=dict(profile,nativeCombat=public(session))
 return profile,dict(job=public(session),running=False,reason='Stopped using the last verified account snapshot; completed actions were not undone.')
