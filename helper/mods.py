"""Conservative mod review and one-use, fresh-inventory checked sales.

Wire fields verified against installed SWGoH 0.41.1 ProtoOutput signatures.
No sale occurs in scan/preview. Credentials and mod snapshots stay in memory.
"""
import hashlib,json,secrets,time,threading
# A scoped browser action gets a fresh session. Retain only short-lived
# candidate fingerprints and a one-use token, one review per account.
_previews={}
_preview_lock=threading.RLock()
from protocol import decode,first,text,field,account_snapshot,finish_snapshot,RpcError

DEFAULTS={'minSpeed':10,'offensePercent':3,'survivalPercent':3,'protectSpecialists':True}
SETS={1:'Health',2:'Offense',3:'Defense',4:'Speed',5:'Critical chance',6:'Critical damage',7:'Potency',8:'Tenacity'}
SLOTS={2:'Square',3:'Arrow',4:'Diamond',5:'Triangle',6:'Circle',7:'Cross'}
NAMES={1:'Health',5:'Speed',16:'Critical damage',17:'Potency',18:'Tenacity',28:'Protection',41:'Offense',42:'Defense',48:'Offense %',49:'Defense %',53:'Critical chance',54:'Critical avoidance',55:'Health %',56:'Protection %'}
PERCENT={16,17,18,48,49,53,54,55,56}

def rules(payload):
 out={}
 for key,default in DEFAULTS.items():
  v=payload.get(key,default)
  if isinstance(default,bool):
   if not isinstance(v,bool):raise ValueError('Specialist protection must be true or false.')
  elif isinstance(v,bool) or not isinstance(v,(int,float)) or not 0<=v<=100:raise ValueError('Quality thresholds must be between 0 and 100.')
  out[key]=v
 return out

def stat(raw):
 d=decode(raw);s=decode(first(d,2,b''));kind=first(s,3,1)
 value=first(s,6)/100000000 if 6 in s else first(s,5)/10000
 if kind in PERCENT:value*=100
 return dict(type=kind,name=NAMES.get(kind,f'Unknown stat {kind}'),value=round(value,4),rolls=first(d,4),known=kind in NAMES)

def parse(raw,equipped=''):
 d=decode(raw);definition=text(d,2)
 # Catalogue statMod ids are set/rarity/slot-index (111 through 866).
 valid=len(definition)==3 and definition.isdigit() and int(definition[0]) in SETS and 1<=int(definition[1])<=6 and 1<=int(definition[2])<=6
 primary=stat(first(d,12,b''));secondary=[stat(s) for s in d.get(13,[])]
 sale=decode(first(d,9,b''))
 return dict(id=text(d,1),definition=definition,dots=int(definition[1]) if valid else 0,set=SETS.get(int(definition[0])) if valid else 'Unknown',slot=SLOTS[int(definition[2])+1] if valid else 'Unknown',level=first(d,4),tier=first(d,5,1),locked=bool(first(d,11)),equipped=equipped,primary=primary,secondary=secondary,sellCredits=first(sale,2) if first(sale,1,1)==1 else 0,known=valid and 12 in d and primary['known'] and all(s['known'] for s in secondary) and not set(d)-set(range(1,19)))

def inventory(initial):
 inv=decode(first(initial,5,b''));out=[parse(m) for m in inv.get(13,[])]
 for raw in inv.get(1,[]):
  u=decode(raw)
  out.extend(parse(m,text(u,2)) for m in u.get(21,[]))
 ids=[m['id'] for m in out]
 if any(not i for i in ids) or len(ids)!=len(set(ids)):raise RuntimeError('Mod inventory has missing or duplicate IDs; selling is disabled.')
 return out

def assess(mod,r,*,minimum_level=15):
 reasons=[];status='keep';p=mod['primary'];stats={s['type']:s['value'] for s in mod['secondary']};speed=stats.get(5,0)
 if mod['equipped']:reasons.append('Equipped on '+mod['equipped'])
 if mod['locked']:reasons.append('Locked in the official game')
 if mod['dots']>=6:reasons.append('Six-dot investment protected')
 if not mod['known']:reasons.append('Unknown definition or stat; manual review required')
 if not minimum_level<=mod['level']<=15 or len(mod['secondary'])!=4:reasons.append('Unfinished: levels or secondary stats still have potential')
 if not 1<=mod['tier']<=5:reasons.append('Unknown tier; manual review required')
 if reasons:return dict(mod,status='protected',reasons=reasons,speed=speed)
 reasons=quality_reasons(mod,r)
 if not reasons:status='candidate';reasons=[f'Fully revealed level {mod["level"]}; speed {speed:g} below {r["minSpeed"]:g}; no protected role or strong percentage secondary']
 return dict(mod,status=status,reasons=reasons,speed=speed)

def quality_reasons(mod,r):
 """Keep verdicts that can already be made from the visible stats."""
 p=mod['primary'];stats={s['type']:s['value'] for s in mod['secondary']};speed=stats.get(5,0);reasons=[]
 if p['type']==5:reasons.append('Speed primary')
 if speed>=r['minSpeed'] and speed>0:reasons.append(f'Speed secondary {speed:g} meets the {r["minSpeed"]:g} threshold')
 if speed>0 and mod['tier']<5 and mod['dots']==5:reasons.append('Speed can improve through slicing')
 if stats.get(48,0)>=r['offensePercent']:reasons.append('Strong offense percentage secondary')
 if any(stats.get(k,0)>=r['survivalPercent'] for k in (49,55,56)):reasons.append('Strong survival percentage secondary')
 damage={41,48,53};tank={1,28,42,49,55,56}
 if mod['set'] in ('Offense','Critical chance','Critical damage') and len(damage & stats.keys())>=2:reasons.append('Coherent damage set and secondaries')
 if mod['set'] in ('Health','Defense','Tenacity') and len(tank & stats.keys())>=2:reasons.append('Coherent tank/survival secondaries')
 if mod['set']=='Potency' and 17 in stats:reasons.append('Potency set with potency secondary')
 if mod['set']=='Tenacity' and 18 in stats:reasons.append('Tenacity set with tenacity secondary')
 if r['protectSpecialists']:
  if mod['slot']=='Arrow':reasons.append('Specialist arrow primary protected')
  if mod['slot']=='Triangle' and p['type'] in (16,53,54):reasons.append('Valuable specialist triangle primary')
  if mod['slot']=='Cross' and p['type'] in (17,18,48):reasons.append('Valuable specialist cross primary')
  if p['type'] in tank and len(tank & stats.keys())>=2:reasons.append('Coherent low-speed survival build')
  if p['type'] in damage and len(damage & stats.keys())>=2:reasons.append('Coherent low-speed damage build')
 return reasons

def fingerprint(mod):return hashlib.sha256(json.dumps(mod,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def preview(session,payload,progress):
 r=rules(payload);profile=account_snapshot(session);mods=[assess(m,r,minimum_level=12) for m in inventory(session._initial)]
 token=secrets.token_urlsafe(24);expires=time.time()+300
 session._mod_preview=dict(token=token,expires=expires,ally=profile['allyCode'],rules=r,mods={m['id']:fingerprint(m) for m in mods if m['status']=='candidate'})
 with _preview_lock:
  for key,plan in list(_previews.items()):
   if plan['expires']<time.time():_previews.pop(key,None)
  _previews[str(profile['allyCode'])]=session._mod_preview
 return finish_snapshot(session,profile),dict(running=False,mods=mods,rules=r,token=token,expiresAt=int(expires),candidateCount=sum(m['status']=='candidate' for m in mods),results=[],note='No mods sold. Select up to 50 reviewed candidates, then confirm. Preview expires in five minutes.')

def sell(session,payload,progress):
 ids=payload.get('ids');token=payload.get('token')
 if payload.get('confirm')!='SELL REVIEWED MODS':raise ValueError('Explicit sale confirmation required.')
 profile=account_snapshot(session);key=str(profile['allyCode'])
 with _preview_lock:
  plan=_previews.get(key)
  if not plan or not isinstance(token,str) or not token.isascii() or not secrets.compare_digest(token,plan['token']) or time.time()>plan['expires']:raise ValueError('Preview expired or missing. Review mods again.')
  if not isinstance(ids,list) or not 1<=len(ids)<=50 or any(not isinstance(i,str) for i in ids) or len(set(ids))!=len(ids) or any(i not in plan['mods'] for i in ids):raise ValueError('Choose 1–50 candidates from this preview.')
  del _previews[key]
  session._mod_preview=None # Consume atomically before any sale, even on a timeout.
 current={m['id']:assess(m,plan['rules'],minimum_level=12) for m in inventory(session._initial)}
 if any(i not in current or current[i]['status']!='candidate' or fingerprint(current[i])!=plan['mods'][i] for i in ids):raise ValueError('A selected mod changed, was equipped/locked, or disappeared. Review mods again.')
 results=[];error=None
 for id in ids:
  # Recheck every item immediately before its single sale request.
  current={m['id']:assess(m,plan['rules'],minimum_level=12) for m in inventory(session._initial)}
  if id not in current or fingerprint(current[id])!=plan['mods'][id]:error='Inventory changed; stopped before the next sale.';break
  try:session.rpc('StatModRpc','SellMod',field(1,id))
  except Exception:
   results.append(dict(id=id,status='unverified',reason='Sale rejected or uncertain; no retry was sent. Refresh in the official game before retrying.'));error='Stopped after an unconfirmed sale request.';break
  try:
   profile=account_snapshot(session);remaining={m['id'] for m in inventory(session._initial)}
  except Exception:
   results.append(dict(id=id,status='unverified',reason='Server replied, but inventory refresh failed.'));error='Stopped: sale could not be verified.';break
  if id in remaining:
   results.append(dict(id=id,status='unverified',reason='Mod remains in refreshed inventory.'));error='Stopped: sale was not verified.';break
  results.append(dict(id=id,status='sold',reason='Server accepted sale and refreshed inventory confirms removal.',credits=current[id]['sellCredits']))
  progress(dict(running=True,results=list(results)))
 return finish_snapshot(session,profile),dict(running=False,results=results,error=error,soldCount=sum(r['status']=='sold' for r in results))
