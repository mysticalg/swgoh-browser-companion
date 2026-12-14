"""Free mod storage, claim native mod mail and fill empty character slots.

Never replaces an equipped mod or sells an unknown, locked or five-dot+ mod.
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
 inv=decode(first(initial,5,b''));rows={}
 for raw in inv.get(13,[]):
  m=decode(raw);rows[text(m,1)]=(m,None)
 for raw in inv.get(1,[]):
  unit=decode(raw)
  for r in unit.get(21,[]):
   m=decode(r);rows[text(m,1)]=(m,text(unit,1))
 return rows

def sell_quote(initial,maximum=100):
 rows=[]
 for id,(mod,owner) in inventory(initial).items():
  definition=modfarm.DATA['definitions'].get(text(mod,2),{});rarity=definition.get('rarity',0);value=decode(first(mod,9,b''))
  if not id or owner or first(mod,11) or not 1<=rarity<5 or first(value,1,1)!=1 or first(value,2)<=0:continue
  rows.append(dict(id=id,name=modfarm.mod_name(mod),credits=first(value,2),rarity=rarity))
 return sorted(rows,key=lambda r:(r['rarity'],r['id']))[:maximum]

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
  if only_mods and mods and all(mods):rows.append(dict(id=id,type=eligible[id]['type'],mods=mods,subject=eligible[id]['subject']))
 return rows

def equip_quote(initial,profile):
 """Fill empty slots of useful owned units; existing builds are preserved."""
 if profile.get('level',0)<50:return None
 inv=decode(first(initial,5,b''));held=inventory(initial);targets=objectives.upgrade_targets(initial,profile,include_journeys=False);priority={r['base'] for r in targets}
 pools={slot:[] for slot in range(2,8)}
 for id,(mod,owner) in held.items():
  meta=modfarm.DATA['definitions'].get(text(mod,2),{})
  if owner or first(mod,11) or meta.get('slot') not in pools or meta.get('rarity') not in (5,6):continue
  values=stats(mod)
  if values is None or values.get(5,Decimal(0))<=0:continue
  pools[meta['slot']].append((values[5],meta['rarity'],first(mod,4),first(mod,5,1),id))
 units=[decode(u) for u in inv.get(1,[]) if first(decode(u),9)>=50 and UNITS.get(text(decode(u),2).split(':')[0],{}).get('type')==1]
 units.sort(key=lambda u:(text(u,2).split(':')[0] not in priority,-first(decode(first(u,22,b'')),1,1),-first(u,19,1),-first(u,9),text(u,2)))
 for unit in units:
  used_slots={modfarm.DATA['definitions'].get(text(decode(m),2),{}).get('slot') for m in unit.get(21,[])}
  if None in used_slots:continue # unknown equipped metadata: do not guess a slot
  chosen=[]
  for slot in range(2,8):
   if slot in used_slots:continue
   candidates=[r for r in pools[slot] if r[1]!=6 or first(unit,19,1)>=12]
   if candidates:chosen.append(max(candidates)[-1])
  if chosen:return dict(unitId=text(unit,1),base=text(unit,2).split(':')[0],mods=chosen)
 return None

def run(session,payload,progress):
 if set(payload)-{'maxSold','maxClaims','maxUnits','sell','claim','equip'}:raise ValueError('Unknown mod management option')
 maximum=payload.get('maxSold',500);claims=payload.get('maxClaims',100);units=payload.get('maxUnits',50)
 if any(type(v)!=int or not 0<=v<=1000 for v in (maximum,claims,units)):raise ValueError('Choose mod management limits from 0 to 1000')
 if any(type(payload[k])!=bool for k in ('sell','claim','equip') if k in payload):raise ValueError('Choose valid mod management switches')
 profile=account_snapshot(session);initial_crystals=balance(profile,2);results=[];sold=0;claimed=0;equipped=0;earned=0;unit_actions=0;error=None
 def report():progress(dict(results=list(results),sold=sold,mailClaimed=claimed,modsEquipped=equipped,creditsGained=earned,running=True))
 def fill_slots():
  nonlocal profile,error,equipped,unit_actions
  for _ in range(units-unit_actions):
   job_control.checkpoint();row=equip_quote(session._initial,profile)
   if not row:break
   before=inventory(session._initial);currency={c['type']:c['quantity'] for c in profile['currencies']}
   session.rpc('StatModRpc','UpdateMods',field(1,row['unitId'])+b''.join(field(2,id) for id in row['mods']));profile=account_snapshot(session);after=inventory(session._initial)
   valid=set(before)==set(after) and all(text(after[id][0],2)==text(m,2) and first(after[id][0],4)==first(m,4) and first(after[id][0],5,1)==first(m,5,1) for id,(m,_) in before.items()) and all(after[id][1]==row['unitId'] if id in row['mods'] else after[id][1]==owner for id,(_,owner) in before.items()) and all(balance(profile,k)==v for k,v in currency.items())
   if not valid:error='Equipped mods or currency balances did not match the empty-slot preview; stopped without retrying';break
   unit_actions+=1;equipped+=len(row['mods']);results.append(dict(activity=row['base']+' empty mod slots',status='equipped',count=len(row['mods'])));emit(f"{row['base']} · equipped {len(row['mods'])} mods into empty slots · existing build preserved",'success');report()
 try:
  if payload.get('sell',True) and profile.get('level',0)>=50:
   while sold<maximum:
    job_control.checkpoint();rows=sell_quote(session._initial,min(100,maximum-sold))
    if not rows:break
    ids={r['id'] for r in rows};before=inventory(session._initial);currency={c['type']:c['quantity'] for c in profile['currencies']};expected=sum(r['credits'] for r in rows)
    emit(f'Sell {len(rows)} unlocked, unequipped low-dot mods · {expected:,} credits')
    session.rpc('StatModRpc','SellMod',b''.join(field(1,r['id']) for r in rows));profile=account_snapshot(session);after=inventory(session._initial)
    valid=set(before)-set(after)==ids and not set(after)-set(before) and all(balance(profile,k)-v==(expected if k==1 else 0) for k,v in currency.items())
    if not valid:error='Mod sale inventory or credit total did not match the preview; stopped without retrying';break
    sold+=len(rows);earned+=expected;results.append(dict(activity='Low-dot mod sale',status='sold',count=len(rows),credits=expected));emit(f'Mod sale verified · {len(rows)} mods · +{expected:,} credits','success',[dict(category='Currencies',id='GRIND',name='Credits',quantity=expected)],'Rewards');report()
  if not error and payload.get('equip',True):fill_slots()
  if not error and payload.get('claim',True):
   while claimed<claims:
    job_control.checkpoint();available=STORAGE-len(decode(first(session._initial,5,b'')).get(13,[]));batch=[];expected_ids=set()
    for row in mail_mods(session._initial,profile):
     if len(row['mods'])>available or expected_ids.intersection(row['mods']):continue
     batch.append(row);available-=len(row['mods']);expected_ids.update(row['mods'])
     if len(batch)>=min(50,claims-claimed):break
    if not batch:break
    before=inventory(session._initial);currency={c['type']:c['quantity'] for c in profile['currencies']}
    for index,row in enumerate(batch):
     job_control.checkpoint();emit(f"Claiming mod mail {claimed+index+1} · {len(row['mods'])} mods · verifying delivery at batch end")
     session.rpc('PlayerRpc','UpdateInbox',field(1,row['id'])+field(2,0)+field(4,row['type']))
    profile=account_snapshot(session);after=inventory(session._initial);remaining={m['id'] for m in inbox.messages(session._initial,profile['serverTime'])}
    valid=set(before)<=set(after) and all(row['id'] not in remaining and all(id not in before and id in after and text(after[id][0],2)==text(mod,2) for id,mod in row['mods'].items()) for row in batch) and all(balance(profile,k)>=v for k,v in currency.items())
    if not valid:error='Mailbox mod delivery could not be confirmed; stopped without retrying';break
    for row in batch:
     claimed+=1;results.append(dict(activity=row['subject'],status='claimed',mods=len(row['mods'])));emit(f"Mailbox · claimed {len(row['mods'])} mods · stored delivery verified",'success',[dict(category='Mods',id=text(m,2),name=modfarm.mod_name(m),quantity=1) for m in row['mods'].values()],'Rewards')
    report()
  if not error and claimed and payload.get('equip',True):fill_slots()
 except Exception:
  error='Mod management request could not be confirmed; stopped without retrying'
 remaining_mail=len(mail_mods(session._initial,profile));remaining=len(decode(first(session._initial,5,b'')).get(13,[]))
 emit(f'Mod management · {sold} sold · {equipped} equipped · {claimed} messages claimed · {remaining}/{STORAGE} stored · {remaining_mail} mod messages remain','warning' if error else 'success')
 return profile,dict(results=results,sold=sold,mailClaimed=claimed,modsEquipped=equipped,creditsGained=earned,stored=remaining,remainingModMail=remaining_mail,crystalsSpent=max(0,initial_crystals-balance(profile,2)),error=error,running=False)
