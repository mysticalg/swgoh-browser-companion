"""Shared, persistent, exactly-50-crystal refill safety gate.

Daily usage/reset are read from server DailyActionCapStatus, never local dates.
Only preferences and unresolved-operation locks persist; no game credentials.
"""
import json,os,threading,hashlib,time
from pathlib import Path
from protocol import decode,first,text,account_snapshot,field
from free_rewards import seconds
LOCK=threading.RLock();KINDS=(1,3,5,6,7);AUTO='daily50'
SETTINGS=Path(os.environ.get('LOCALAPPDATA',str(Path.cwd()/'work')))/'SWGoHBrowserCompanion'/'refill-policy.json'
def load():
 try:data=json.loads(SETTINGS.read_text(encoding='utf-8'))
 except FileNotFoundError:data={}
 except (OSError,ValueError):data={'enabled':False,'maxPerEnergy':0}
 if not isinstance(data,dict) or type(data.get('maxPerEnergy',3))!=int or not isinstance(data.get('energyEnabled',{}),dict) or not isinstance(data.get('uncertain',{}),dict):data={'enabled':False,'maxPerEnergy':0}
 return dict(enabled=data.get('enabled',True) is True,maxPerEnergy=min(3,max(0,int(data.get('maxPerEnergy',3)))),energyEnabled={str(k):data.get('energyEnabled',{}).get(str(k),True) is True for k in KINDS},uncertain=data.get('uncertain',{}))
def save(data):
 SETTINGS.parent.mkdir(parents=True,exist_ok=True);temp=SETTINGS.with_suffix('.tmp');temp.write_text(json.dumps(data,sort_keys=True),encoding='utf-8');temp.replace(SETTINGS)
def limit(value):
 if value==AUTO:return value
 if type(value)!=int or not 0<=value<=100000:raise ValueError('Choose verified daily 50-crystal refills or a nonnegative custom crystal cap.')
 return value
def within(value,spent,price):return price==50 and (value==AUTO or price<=max(0,value-spent))
def account_key(profile,kind):return hashlib.sha256((str(profile.get('allyCode','unknown'))+':'+str(kind)).encode()).hexdigest()[:24]
def quote(initial,profile,kind,policy=None):
 from farming import REFILL_CAPS,refill_quote,balance
 policy=policy or load();key=REFILL_CAPS.get(kind);raw=next((r for r in initial.get(33,[]) if text(decode(r),1)==key),None)
 reason=None;count=None;reset=None;price=None
 if raw is None:reason='No verified server refill-count/reset record'
 else:
  state=decode(raw);expires=bool(first(state,5,1));reset=seconds(first(state,4));now=profile['serverTime']
  if expires and reset<=0:reason='Server refill reset is not known'
  else:
   count=0 if expires and reset<=now else first(state,3)
   q=refill_quote(initial,kind,now);price=q['price'] if q else None
 if not policy['enabled'] or not policy['energyEnabled'].get(str(kind),False):reason='50-crystal refills disabled'
 if account_key(profile,kind) in policy['uncertain']:reason='Previous refill uncertain; manual account review required before enabling this energy again'
 if count is not None and count>=policy['maxPerEnergy']:reason='Shared per-energy game-day refill cap reached'
 if price is not None and price!=50:reason=f'Current verified price is {price}; only exactly 50 is allowed'
 if price is None and not reason:reason='No fixed verified refill price'
 if balance(profile,2)<50:reason='Insufficient crystals'
 return dict(energyType=kind,allowed=reason is None,reason=reason,price=price,purchases=count,resetAt=reset,remaining=max(0,policy['maxPerEnergy']-(count or 0)) if count is not None else 0,maxProjectedCrystals=50*max(0,policy['maxPerEnergy']-(count or 0)) if count is not None and price==50 else 0)
def gate(session,payload,transport):
 from farming import energy,balance
 kind=first(decode(payload),1)
 if kind not in KINDS:raise ValueError('Unknown refill energy type')
 with LOCK:
  policy=load();profile=account_snapshot(session);q=quote(session._initial,profile,kind,policy)
  if not q['allowed']:raise RuntimeError('Refill blocked: '+q['reason'])
  control=getattr(session,'_run_control',None)
  if control:control.checkpoint()
  before_crystals=balance(profile,2);before_energy=energy(profile,kind);key=account_key(profile,kind)
  # Persist before submission so a helper crash cannot cause a duplicate retry.
  policy['uncertain'][key]=dict(energyType=kind,purchases=q['purchases'],resetAt=q['resetAt'],startedAt=int(time.time()));save(policy)
  response=transport('StoreRpc','RefreshEnergy',payload)
  after=account_snapshot(session);new=quote(session._initial,after,kind,dict(policy,uncertain={}))
  advanced=new['purchases']==q['purchases']+1
  if before_crystals-balance(after,2)!=50 or energy(after,kind)<=before_energy or not advanced:raise RuntimeError('Refill cost, energy or server purchase count could not be verified; stopped without retrying.')
  policy['uncertain'].pop(key,None);save(policy)
  return response
def purchase(session,kind):
 # All fixed feature callers enter this gate, including an idle-reloaded helper
 # whose protocol transport predates this module. No arbitrary RPC is exposed.
 return gate(session,field(1,kind),session.rpc)
def overview(initial,profile):
 p=load();return dict(enabled=p['enabled'],maxPerEnergy=p['maxPerEnergy'],energyEnabled=p['energyEnabled'],energies=[quote(initial,profile,k,p) for k in KINDS],price=50)
def configure(session,payload,progress):
 if set(payload)-{'enabled','maxPerEnergy','energyEnabled'}:raise ValueError('Unknown refill policy setting')
 p=load()
 if 'enabled' in payload:
  if type(payload['enabled'])!=bool:raise ValueError('Choose whether 50-crystal refills are enabled')
  p['enabled']=payload['enabled']
 if 'maxPerEnergy' in payload:
  if type(payload['maxPerEnergy'])!=int or not 0<=payload['maxPerEnergy']<=3:raise ValueError('Choose 0–3 refills per energy per game day')
  p['maxPerEnergy']=payload['maxPerEnergy']
 if 'energyEnabled' in payload:
  values=payload['energyEnabled']
  if not isinstance(values,dict) or any(str(k) not in p['energyEnabled'] or type(v)!=bool for k,v in values.items()):raise ValueError('Invalid per-energy refill selection')
  p['energyEnabled'].update(values)
 with LOCK:
  p['uncertain']=load()['uncertain'];save(p)
 profile=account_snapshot(session)
 from protocol import finish_snapshot
 return finish_snapshot(session,profile),dict(policy=overview(session._initial,profile),running=False)
