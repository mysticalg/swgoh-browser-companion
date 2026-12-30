"""Free mod storage, claim native mod mail and fill empty character slots.

Fill compatible empty slots first. Never replace builds or sell locked mods.
Unrevealed secondaries are potential, not evidence that a mod is worthless.
"""
from decimal import Decimal
import modfarm,modquests,objectives,job_control,inbox
from protocol import decode,first,text,field,account_snapshot,ALLOWED_METHODS
from farming import balance
from journey_state import stat_rows
from operation_log import emit
from events import UNITS
ALLOWED_METHODS.update({('StatModRpc','SellMod'),('StatModRpc','UpdateMods')})
STORAGE=inbox.MOD_STORAGE # native GameConstants.StatModMaxStorage, constructor 0x125E849

def stats(mod):
 out={}
 for raw in mod.get(12,[])+mod.get(13,[]):
  rows=stat_rows(field(19,first(decode(raw),2,b'')))
  if not rows or rows[0]['value'] is None:return None
  for row in rows:out[row['id']]=out.get(row['id'],Decimal(0))+Decimal(row['value'])
 return out if mod.get(12) else None

def inventory(initial):
 """Reject ambiguous identities before any ownership or sale decision."""
 inv=decode(first(initial,5,b''));rows={};units=set()
 def add(raw,owner):
  mod=decode(raw);identity=text(mod,1)
  if not identity or '\ufffd' in identity or identity in rows or len(mod.get(1,()))!=1:
   raise ValueError('Missing or duplicate mod identity. Refresh before managing mods.')
  rows[identity]=(mod,owner)
 for raw in inv.get(13,[]):add(raw,None)
 for raw in inv.get(1,[]):
  unit=decode(raw);identity=text(unit,1)
  if not identity and not unit.get(21):continue
  if not identity or identity in units or '\ufffd' in identity or len(unit.get(1,()))!=1:
   raise ValueError('Unclear mod ownership. Refresh before managing mods.')
  units.add(identity)
  for raw_mod in unit.get(21,[]):add(raw_mod,identity)
 return rows


def state_key(initial):
 """Only repeat cleanup if a slot, its eligibility, storage or mod mail changed."""
 inv=decode(first(initial,5,b''))
 units=tuple((text(u,1),text(u,2),first(u,9)>=50,_six_dot(u),tuple(u.get(21,()))) for u in map(decode,inv.get(1,())))
 mail=tuple(raw for raw in decode(first(initial,16,b'')).get(1,[]) if 20 in decode(raw) or any(first(decode(r),2)==15 for r in decode(raw).get(7,())))
 return tuple(inv.get(13,())),units,mail,tuple(initial.get(84,()))


def storage_summary(initial,profile):
 """Count compatible matches by shape and gear without requests or writes."""
 from collections import Counter
 import mods,smart_snapshot,mod_reveal
 result=smart_snapshot.mod_storage(initial)
 result.update(capacity=STORAGE,free=max(0,STORAGE-result['stored']),policyVersion=3,storageTarget=inbox.MOD_TARGET)
 try:
  inv=decode(first(initial,5,b''))
  owned=inventory(initial)
  eligible=Counter();best=Counter();empty=Counter();high_gear=Counter()
  dots=Counter();levels=Counter();tiers=Counter();counters=Counter();costs=Counter()
  if profile.get('level',0)>=50:
   for unit,_,used,_ in _eligible_units(inv,initial):
    counters['eligibleUnits']+=1
    for slot in range(2,8):
     if slot not in used:
      empty[slot]+=1
      if _six_dot(unit):high_gear[slot]+=1
  for raw in inv.get(13,[]):
   mod=decode(raw)
   meta=modfarm.DATA['definitions'].get(text(mod,2),{})
   rarity=meta.get('rarity',0);slot=meta.get('slot')
   dots[str(rarity)]+=1;levels[str(first(mod,4))]+=1;tiers[str(first(mod,5,1))]+=1
   if first(mod,11):counters['locked']+=1;continue
   if not meta or slot not in range(2,8):counters['unknown']+=1;continue
   if rarity<5 and _sale_item(raw):counters['lowDotForSale']+=1
   item=_equipment_candidate(raw,True,mods.DEFAULTS)
   if not item:counters['unreadableStats']+=1;continue
   best[slot,rarity==6]+=1
   if item['speed']>0:
    counters['positiveSpeed']+=1
    if rarity>=5:eligible[slot,rarity==6]+=1
   elif len(mod.get(13,[]))==4:counters['revealedNoSpeed']+=1
   if rarity==5:
    if len(mod.get(13,[]))<4:
     counters['unrevealed']+=1
     price=decode(first(mod,15,b''))
     if first(price,1,1)==1 and first(price,2)>0:costs[str(first(price,2))]+=1
    if _sale_item(raw,mods.DEFAULTS):counters['reviewCandidates']+=1
    elif item['level']<12:
     parsed=mod_reveal.inspect(raw)
     if parsed and parsed['sellCredits']>0 and not mods.quality_reasons(parsed,mods.DEFAULTS):
      counters['potentialReviews']+=1
  def usable(pool):
   return sum(min(count,pool[slot,False]+min(pool[slot,True],high_gear[slot])) for slot,count in empty.items())
  result.update(dots=dict(dots),levels=dict(levels),tiers=dict(tiers),incrementCosts=dict(costs),
                equipped=sum(1 for _,owner in owned.values() if owner),emptySlots=sum(empty.values()),
                canEquip=usable(eligible),canEquipBest=usable(best),potentialReviews=counters['potentialReviews'],
                afterEquipSpaceNeeded=max(0,result['stored']+result['mailbox']-usable(best)-inbox.MOD_TARGET),
                **{key:counters[key] for key in ('eligibleUnits','locked','unknown','unreadableStats','positiveSpeed','unrevealed','revealedNoSpeed','reviewCandidates','lowDotForSale')})
 except (ValueError,KeyError,TypeError,ArithmeticError,IndexError,RuntimeError):
  result['reviewUnavailable']=True
 return result


def _sale_item(raw,quality_rules=None):
 """Auto-sales need a native quote. Five-dot sales also require the reviewer's verdict."""
 mod=decode(raw)
 identity=text(mod,1);definition=text(mod,2)
 meta=modfarm.DATA['definitions'].get(definition,{})
 rarity=meta.get('rarity',0);value=decode(first(mod,9,b''))
 if not identity or first(mod,11) or not 1<=rarity<=5 or first(value,1,1)!=1 or first(value,2)<=0:return None
 if (any(len(mod.get(tag,()))>1 for tag in (1,2,4,5,9,11,12))
     or len(value.get(2,()))!=1 or len(value.get(1,()))>1 or set(value)-{1,2,3}
     or first(value,3) or first(value,2)>=2**53):return None
 if rarity==5:
  if quality_rules is None or not 12<=first(mod,4)<=15 or len(mod.get(13,[]))!=4:return None
  if not _known_five_dot(raw,meta,quality_rules):return None
 return dict(id=identity,name=modfarm.mod_name(mod),credits=first(value,2),rarity=rarity)


def _known_five_dot(raw,meta,quality_rules):
 import mods,smart_snapshot
 try:
  smart_snapshot._mod_signature(raw)
  parsed=mods.parse(raw)
  if (not parsed['known'] or parsed['dots']!=5 or parsed['locked'] or not 12<=parsed['level']<=15
      or parsed['slot']!=mods.SLOTS.get(meta.get('slot')) or str(meta.get('setId'))!=parsed['definition'][0]
      or len({s['type'] for s in parsed['secondary']})!=4):return False
  # The quality review uses the displayed stats. Require the same values
  # to be readable from the native record before permitting automatic sale.
  values=stats(decode(raw))
  if not values or any(value<=0 for value in values.values()):return False
  if any(s['value']<=0 for s in [parsed['primary'],*parsed['secondary']]):return False
  return mods.assess(parsed,quality_rules,minimum_level=12)['status']=='candidate'
 except (ValueError,KeyError,TypeError,ArithmeticError,IndexError):return False


def sell_quote(initial,maximum=100,*,quality_rules=None):
 # Validate ownership across both containers before interpreting stored IDs.
 inventory(initial)
 rows=[]
 for raw in decode(first(initial,5,b'')).get(13,[]):
  item=_sale_item(raw,quality_rules)
  if item:rows.append(item)
 return sorted(rows,key=lambda row:(row['rarity'],row['id']))[:maximum]


def _equipment_candidate(raw,allow_non_speed=False,quality_rules=None):
 import mods
 mod=decode(raw);identity=text(mod,1)
 meta=modfarm.DATA['definitions'].get(text(mod,2),{})
 if (not identity or first(mod,11) or meta.get('slot') not in range(2,8)
     or meta.get('rarity') not in (range(1,7) if allow_non_speed else (5,6)) or not 1<=first(mod,4)<=15 or not 1<=first(mod,5,1)<=5):return None
 values=stats(mod)
 if values is None:return None
 speed=values.get(5,Decimal(0))
 if speed<=0 and not allow_non_speed:return None
 keep=True
 if allow_non_speed:
  item=mods.parse(raw)
  if (not item['known'] or item['primary']['value']<=0 or any(v<=0 for v in values.values())
      or len(item['secondary'])>4 or len(mod.get(12,()))!=1
      or len({s['type'] for s in item['secondary']})!=len(item['secondary'])):return None
  keep=mods.assess(item,quality_rules or mods.DEFAULTS,minimum_level=12)['status']!='candidate'
 return dict(id=identity,keep=keep,slot=meta['slot'],rarity=meta['rarity'],speed=speed,
             level=first(mod,4),tier=first(mod,5,1),setId=str(meta.get('setId','')),
             primary=first(decode(first(decode(first(mod,12,b'')),2,b'')),3,1),
             secondary={first(decode(first(decode(r),2,b'')),3,1) for r in mod.get(13,[])})


def _ranking(item,roles,sets):
 # Speed stays first. For empty slots without a speed option, prefer
 # role-appropriate primaries, revealed quality and compatible set pieces.
 if 'role_tank' in roles:
  preferred={49,54,55,56,18};useful={1,28,42,49,55,56,18};preferred_sets={'1','3','8'}
 elif 'role_attacker' in roles:
  preferred={16,48,53};useful={41,48,53,17};preferred_sets={'2','4','5','6'}
 else:
  preferred={17,18,55,56};useful={1,28,55,56,17,18};preferred_sets={'1','4','7','8'}
 return (item['rarity']>=5,item['speed'],item['keep'],item['rarity'],item['primary'] in preferred,item['tier'],
         len(item['secondary']&useful),item['level'],item['setId'] in preferred_sets,
         sets.get(item['setId'],0),item['id'])


def _eligible_units(inv,initial=None):
 # Ordinary mod equipment is planned against the legacy roster. Active Era
 # recipients can pass the level check while their UpdateMods is rejected.
 # Use the same account-specific release categories as standard event squads;
 # once the Era has graduated these characters become eligible normally.
 from events import legacy_entry
 excluded={tag for rule in legacy_entry(initial or {},{}).get('requirements',[]) for tag in rule.get('excludeCategoryId',[])}
 for raw in inv.get(1,[]):
  unit=decode(raw);base=text(unit,2).split(':')[0]
  if not text(unit,1) or first(unit,9)<50 or UNITS.get(base,{}).get('type')!=1:continue
  if excluded.intersection(UNITS[base].get('categories',[])):continue
  equipped=[modfarm.DATA['definitions'].get(text(decode(m),2),{}) for m in unit.get(21,[])]
  used={item.get('slot') for item in equipped}
  if None in used or len(used)!=len(equipped):continue
  yield unit,base,used,equipped


def _six_dot(unit):
 return first(unit,19,1)>=12 and first(unit,8)>=7


def equip_quote(initial,profile,*,allow_non_speed=False,quality_rules=None,cache=None,priority=None):
 """Assign only empty slots. Never unequip or substitute an existing mod."""
 from collections import Counter
 if profile.get('level',0)<50:return None
 inv=decode(first(initial,5,b''));inventory(initial)
 if priority is None:priority={r['base'] for r in objectives.upgrade_targets(initial,profile,include_journeys=False)}
 pools={slot:[] for slot in range(2,8)}
 if cache is None:cache={}
 for raw in inv.get(13,[]):
  if raw not in cache:cache[raw]=_equipment_candidate(raw,allow_non_speed,quality_rules)
  item=cache[raw]
  if item:pools[item['slot']].append(item)
 units=list(_eligible_units(inv,initial))
 units.sort(key=lambda row:(row[1] not in priority,-first(decode(first(row[0],22,b'')),1,1),-first(row[0],19,1),-first(row[0],9),row[1]))
 # Reserve five-dot and lower pieces for characters that cannot use six-dot
 # pieces. Do this only when necessary to maximize the number of filled slots.
 restricted=Counter(slot for unit,_,used,_ in units if not _six_dot(unit) for slot in range(2,8) if slot not in used)
 for unit,base,used,equipped in units:
  roles=set(UNITS[base].get('categories',[]))
  sets=Counter(str(item.get('setId','')) for item in equipped)
  chosen=[];speed_count=0
  for slot in range(2,8):
   if slot in used:continue
   flexible=[item for item in pools[slot] if item['rarity']!=6]
   sixes=[item for item in pools[slot] if item['rarity']==6] if _six_dot(unit) else []
   options=sixes if sixes and len(flexible)<=restricted[slot] else flexible+sixes
   if not options:continue
   best=max(options,key=lambda item:_ranking(item,roles,sets))
   chosen.append(best['id']);sets[best['setId']]+=1
   speed_count+=int(best['speed']>0)
  if chosen:return dict(unitId=text(unit,1),base=base,mods=chosen,withSpeed=speed_count)
 return None


def _retained(before,after,removed=(),moved=(),unit=None):
 for identity,(old,owner) in before.items():
  if identity in removed:continue
  if identity not in after:return False
  new,new_owner=after[identity]
  if new_owner!=(unit if identity in moved else owner):return False
  if old!=new:
   # Ignore protobuf ordering and explicit native defaults, but never ignore
   # a changed stat, quote, XP level or lock on an unrelated mod.
   from smart_snapshot import _mod_signature,encode
   try:
    if _mod_signature(encode(old))!=_mod_signature(encode(new)):return False
   except (TypeError,ValueError,KeyError,IndexError):return False
 return True


def _wallet(profile):return {c['type']:c['quantity'] for c in profile.get('currencies',[])}


def options(payload):
 """Validate up front, before any other Smart step can change an account."""
 import mods
 allowed={'maxSold','maxClaims','maxUnits','sell','claim','equip','equipBest','sellFiveDot','qualityRules','revealCreditLimit','maxReveals','diagnose'}
 if not isinstance(payload,dict) or set(payload)-allowed:raise ValueError('Unknown mod management option')
 for name in ('maxSold','maxClaims','maxUnits','maxReveals'):
  if name in payload and (type(payload[name])!=int or not 0<=payload[name]<=1000):raise ValueError('Choose mod management limits from 0 to 1000')
 for name in ('sell','claim','equip','equipBest','sellFiveDot','diagnose'):
  if name in payload and type(payload[name])!=bool:raise ValueError('Choose valid mod management switches')
 limit=payload.get('revealCreditLimit',0)
 if type(limit)!=int or not 0<=limit<=1_000_000:raise ValueError('Choose a mod reveal budget between 0 and 1,000,000 credits')
 settings=payload.get('qualityRules',{})
 if not isinstance(settings,dict) or set(settings)-set(mods.DEFAULTS):raise ValueError('Choose valid mod quality rules')
 return dict(payload,qualityRules=mods.rules(settings))


def mail_mods(initial,profile):
 eligible={m['id']:m for m in inbox.messages(initial,profile['serverTime']) if m['claimable'] or m.get('storageBlocked')};rows=[]
 for raw in decode(first(initial,16,b'')).get(1,[]):
  message=decode(raw);id=text(message,1)
  if id not in eligible:continue
  mods={text(decode(m),1):decode(m) for m in message.get(20,[])};only_mods=True
  for r in message.get(7,[]):
   item=decode(r)
   if first(item,2)!=15 or not first(item,7,b''):only_mods=False;break
   mod=decode(first(item,7,b''));mods[text(mod,1)]=mod
  if only_mods and mods and all(mods) and len(mods)==eligible[id]['mods']:rows.append(dict(id=id,type=eligible[id]['type'],mods=mods,subject=eligible[id]['subject'],expiresAt=eligible[id].get('expiresAt')))
 return rows

def _batch(initial,profile,available,maximum,before):
 if available<=0 or maximum<=0:return []
 seen=set();ids=set();batch=[]
 for row in sorted(mail_mods(initial,profile),key=lambda m:m.get('expiresAt') or 2**63):
  if row['id'] in seen or ids.intersection(row['mods']) or before.keys() & row['mods'].keys():
   raise ValueError('Duplicate mail or mod identity')
  seen.add(row['id']);ids.update(row['mods'])
  if len(row['mods'])>available:continue
  batch.append(row);available-=len(row['mods'])
  if len(batch)>=maximum or not available:break
 return batch


def _owned_count(initial):
 return len(decode(first(initial,5,b'')).get(13,[]))


def _pending(initial,profile):
 return sum(row['mods'] for row in inbox.messages(initial,profile.get('serverTime',0)))


def _same_account(before,after):
 return before.get('allyCode')==after.get('allyCode')


def audit(initial,profile):
 """Read-only native record/ownership inspection; archive contains no sign-in data."""
 import base64,hashlib,json,os,traceback,uuid
 from runtime_config import data_directory
 from smart_snapshot import _mod_signature,encode
 inv=decode(first(initial,5,b''));units=[];records=[];owners={};errors=[]
 for raw in inv.get(13,[]):records.append((raw,None))
 for raw in inv.get(1,[]):
  unit=decode(raw);units.append(encode({tag:values for tag,values in unit.items() if tag in (1,2,8,9,19,21,22)}))
  records.extend((mod,text(unit,1)) for mod in unit.get(21,[]))
 for raw,owner in records:
  mod=decode(raw);identity=text(mod,1);owners.setdefault(identity,[]).append(owner)
  try:_mod_signature(raw)
  except (ValueError,TypeError,KeyError,IndexError) as failure:errors.append(dict(mod=hashlib.sha256(identity.encode()).hexdigest()[:12],reason=str(failure)[:240]))
 diagnostics=dict(stored=len(inv.get(13,[])),equipped=len(records)-len(inv.get(13,[])),duplicateIdentities=sum(len(v)>1 for v in owners.values()),recordErrors=errors)
 try:
  inventory(initial)
  quote=equip_quote(initial,profile,allow_non_speed=True)
  diagnostics.update(inventoryReadable=True,equipQuote=quote)
 except Exception as failure:
  diagnostics.update(inventoryReadable=False,exception=type(failure).__name__,reason=str(failure)[:240],locations=[dict(file=__import__('pathlib').Path(frame.filename).name,line=frame.lineno,function=frame.name) for frame in traceback.extract_tb(failure.__traceback__)[-5:]])
 snapshot=dict(schema=1,kind='native-mod-audit',profile={key:profile.get(key) for key in ('allyCode','name','level','serverTime','currencies')},inventory=base64.b64encode(encode({1:units,13:inv.get(13,[])})).decode(),diagnostics=diagnostics)
 raw=json.dumps(snapshot,separators=(',',':')).encode();folder=data_directory()/'mod-audits';folder.mkdir(parents=True,exist_ok=True)
 path=folder/(hashlib.sha256(raw).hexdigest()+'.json');temp=path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
 try:
  with temp.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
  os.replace(temp,path)
 finally:temp.unlink(missing_ok=True)
 return dict(diagnostics,captureFile=str(path))


def run(session,payload,progress):
 import mod_reveal,smart_snapshot
 opts=options(payload)
 if opts.get('diagnose'):
  profile=account_snapshot(session)
  return profile,dict(results=[],running=False,error=None,crystalsSpent=0,modAudit=audit(session._initial,profile))
 rules=opts['qualityRules'];auto_five=opts.get('sellFiveDot',False)
 maximum=opts.get('maxSold',500);claims=opts.get('maxClaims',100);units=opts.get('maxUnits',50)
 limit=opts.get('revealCreditLimit',0);roll_limit=opts.get('maxReveals',100)
 fill=opts.get('equip',True);best=opts.get('equipBest',False)
 sell=opts.get('sell',True);claim=opts.get('claim',True)
 profile=account_snapshot(session);initial_crystals=balance(profile,2)
 results=[];sold=five=claimed=equipped=earned=unit_actions=spent=steps=kept=revealed=0
 error=reason=None;cache={};priority=None;review_done=False;writing=False
 target=min(inbox.MOD_TARGET,STORAGE) if best or auto_five or limit else STORAGE
 def summary():
  return dict(results=list(results),sold=sold,fiveDotSold=five,mailClaimed=claimed,modsEquipped=equipped,
              equipActions=unit_actions,creditsGained=earned,creditsSpent=spent,revealCreditLimit=limit,
              revealSteps=steps,statsRevealed=revealed,keptAfterReview=kept,storageTarget=target)
 def report():progress(dict(**summary(),running=True))
 def reviewed(result):
  nonlocal steps,spent,kept,revealed,error
  steps+=1;spent+=result['credits'];results.append(result)
  kept+=int(result.get('decision')=='keep');revealed+=int(result['status']=='revealed')
  if result['status']=='unverified':error='Stat change or debit did not match the quote. Stopped without retrying.'
  report()
 try:
  while True:
   job_control.checkpoint()
   initial=session._initial;before=inventory(initial);wallet=_wallet(profile)
   # The same slot is checked again after each claim. A mod that would fail
   # the sale review can still be useful to a character with an empty slot.
   if fill and profile.get('level',0)>=50:
    if priority is None:priority={r['base'] for r in objectives.upgrade_targets(initial,profile,include_journeys=False)}
    row=equip_quote(initial,profile,allow_non_speed=best,quality_rules=rules,cache=cache,priority=priority)
    if row:
     if unit_actions>=units:
      reason='Empty slots still have matches. Equipment limit reached, so remaining mods were held back from sale.'
      break
     # UpdateMods receives additions only. No removals and no reshuffle costs.
     writing=True
     session.rpc('StatModRpc','UpdateMods',field(1,row['unitId'])+b''.join(field(2,identity) for identity in row['mods']))
     updated=account_snapshot(session);after=inventory(session._initial)
     valid=(_same_account(profile,updated) and before.keys()==after.keys() and wallet==_wallet(updated)
            and _retained(before,after,moved=set(row['mods']),unit=row['unitId']))
     profile=updated
     if not valid:error='Equipped mods or currency balances did not match the empty-slot preview. Stopped without retrying.';break
     smart_snapshot.track_mods(session,row['mods'])
     writing=False;unit_actions+=1;equipped+=len(row['mods'])
     results.append(dict(activity=row['base']+' empty mod slots',status='equipped',count=len(row['mods']),withSpeed=row['withSpeed']))
     emit(f"{row['base']} · filled {len(row['mods'])} empty slots · existing build preserved",'success')
     report();continue
   if sell and sold<maximum and profile.get('level',0)>=50:
    rows=sell_quote(initial,min(100,maximum-sold),quality_rules=rules if auto_five else None)
    if rows:
     ids={r['id'] for r in rows};expected=sum(r['credits'] for r in rows);count_five=sum(r['rarity']==5 for r in rows)
     wallet[1]=wallet.get(1,0)+expected
     emit(f'Sell {len(rows)} unused mods · {count_five} fully rolled five-dot · {expected:,} credits')
     writing=True
     session.rpc('StatModRpc','SellMod',b''.join(field(1,r['id']) for r in rows))
     updated=account_snapshot(session);after=inventory(session._initial)
     valid=(_same_account(profile,updated) and before.keys()-ids==after.keys()
            and _retained(before,after,removed=ids) and wallet==_wallet(updated))
     profile=updated
     if not valid:error='Mod sale inventory or credit total did not match the preview. Stopped without retrying.';break
     smart_snapshot.track_mods(session,ids)
     writing=False;sold+=len(rows);five+=count_five;earned+=expected
     results.append(dict(activity='Reviewed mod sale' if count_five else 'Low-dot mod sale',status='sold',count=len(rows),fiveDot=count_five,credits=expected))
     emit(f'Mod sale verified · {len(rows)} mods · +{expected:,} credits','success',[dict(category='Currencies',id='GRIND',name='Credits',quantity=expected)],'Rewards')
     report();continue
   # Fill newly released space and check for new matches before another sale.
   available=target-_owned_count(initial)
   batch=_batch(initial,profile,available,min(50,claims-claimed),before) if claim else []
   if batch:
    writing=True
    for index,row in enumerate(batch):
     job_control.checkpoint()
     emit(f"Collecting mod mail {claimed+index+1} · {len(row['mods'])} mods")
     session.rpc('PlayerRpc','UpdateInbox',field(1,row['id'])+field(2,0)+field(4,row['type']))
    updated=account_snapshot(session);after=inventory(session._initial)
    remaining={text(decode(m),1) for m in decode(first(session._initial,16,b'')).get(1,[])}
    expected={identity:mod for row in batch for identity,mod in row['mods'].items()}
    valid=(_same_account(profile,updated) and after.keys()-before.keys()==expected.keys()
           and _retained(before,after) and wallet==_wallet(updated)
           and not remaining.intersection(row['id'] for row in batch)
           and all(after[i][1] is None and text(after[i][0],2)==text(m,2) for i,m in expected.items()))
    profile=updated
    if not valid:error='Mailbox mod delivery could not be confirmed. Stopped without retrying.';break
    smart_snapshot.track_mods(session,expected)
    writing=False
    for row in batch:
     claimed+=1;results.append(dict(activity=row['subject'],status='claimed',mods=len(row['mods'])))
     emit(f"Mailbox · {len(row['mods'])} mods received and verified",'success',
          [dict(category='Mods',id=text(m,2),name=modfarm.mod_name(m),quantity=1) for m in row['mods'].values()],'Rewards')
    report();continue
   # Only buy spare stat rolls when space is actually needed. Neither new
   # earnings nor multiple cleanup passes can enlarge the user's allowance.
   needed=max(0,_pending(initial,profile)-available)
   if (not review_done and needed and limit>spent and steps<roll_limit and profile.get('level',0)>=50
       and (not auto_five or not sell or sold<maximum)):
    reserve=modquests.credit_reserve(initial,profile)
    allowance=max(0,min(limit-spent,balance(profile,1)-reserve))
    if not allowance:reason='Reveal credits are reserved for mod quests or unavailable';break
    writing=True
    profile,reason=mod_reveal.review(session,profile,rules,allowance,roll_limit-steps,reviewed,
                                    min(needed,maximum-sold) if sell and auto_five else needed)
    if error:break
    writing=False;review_done=True
    if steps:continue
   break
 except job_control.JobCancelled:raise
 except Exception:
  error=('Mod management request could not be confirmed. Stopped without retrying.' if writing
         else 'Mod eligibility could not be confirmed. Remaining mods were left alone.')
 remaining=_owned_count(session._initial);remaining_mail=len(mail_mods(session._initial,profile))
 waiting=_pending(session._initial,profile)
 shortage=max(0,remaining+waiting-target)
 if shortage and not error and (best or auto_five or limit):
  reason=reason or ('No more safely sellable mods within the current limits' if sell else 'Mod sales are disabled')
  results.append(dict(activity='Mod storage',status='blocked',reason=f'{reason}. {remaining}/{STORAGE} stored, {waiting} waiting, {shortage} more slots needed to reach {target}.'))
 emit(f'Mods · {equipped} equipped · {sold} sold · {revealed} stats revealed · {claimed} messages claimed · {remaining}/{STORAGE} stored · {waiting} waiting',
      'warning' if error or shortage else 'success')
 return profile,dict(**summary(),stored=remaining,remainingModMail=remaining_mail,waitingMods=waiting,spaceNeeded=shortage,
                     crystalsSpent=max(0,initial_crystals-balance(profile,2)),error=error,reason=reason,accountUnavailable=bool(error and writing),
                     spendingUncertain=bool(error and writing),running=False)
