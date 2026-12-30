"""Credit-only evaluation of leftover five-dot mods, one real stat roll at a time.

Every step quotes a native LevelMod increment count from the current XP table.
Only the game can reveal a stat. An ambiguous reply ends the entire cleanup.
"""
import uuid
import job_control,mods,modmanage,modfarm,questmodlevels,smart_snapshot,traincraft
from protocol import decode,first,text,field,account_snapshot
from farming import balance
from operation_log import emit

MILESTONES=(3,6,9,12)


def inspect(raw):
 """Ignore partially understood items rather than paying to investigate them."""
 try:
  mod=decode(raw);level=first(mod,4);tier=first(mod,5,1)
  definition=text(mod,2);meta=modfarm.DATA['definitions'].get(definition,{})
  if meta.get('rarity')!=5 or not 1<=level<=15 or first(mod,11) or not 1<=tier<=5:return None
  if len(mod.get(13,[]))!=min(4,tier-1+min(level//3,4)):return None
  if not text(mod,1) or not modmanage.stats(mod):return None
  smart_snapshot._mod_signature(raw)
  item=mods.parse(raw)
  if (not item['known'] or item['dots']!=5 or item['slot']!=mods.SLOTS.get(meta.get('slot'))
      or definition[0]!=str(meta.get('setId')) or item['primary']['value']<=0
      or len({s['type'] for s in item['secondary']})!=len(item['secondary'])
      or any(s['value']<=0 for s in item['secondary'])):return None
  return item
 except (ArithmeticError,TypeError,ValueError,IndexError,KeyError):
  return None


def quote(raw,config,rules):
 item=inspect(raw)
 if item is None or item['level']>=12 or mods.quality_reasons(item,rules):return None
 # Use the mod instance's own price in ordinary credits. No estimates, no
 # partial levels, no skipping two stat milestones in one request.
 mod=decode(raw);price=decode(first(mod,15,b''));amount=first(price,2)
 if first(price,1,1)!=1 or type(amount)!=int or amount<=0:return None
 if first(decode(first(mod,9,b'')),1,1)!=1 or item['sellCredits']<=0:return None
 definition=questmodlevels.DATA['definitions'].get(item['definition'],{})
 if definition.get('rarity')!=5 or definition.get('slot')!=modfarm.DATA['definitions'][item['definition']]['slot']:return None
 table={int(k)+1:v for k,v in questmodlevels.DATA['tables'].get(definition.get('xpTable'),{}).items()}
 level=item['level'];xp=first(mod,14);gain=config.get(5)
 if (type(gain)!=int or gain<=0 or set(table)!=set(range(1,16))
     or any(type(table[i])!=int or table[i]<0 or (i>1 and table[i]<=table[i-1]) for i in range(1,16))
     or not table[level]<=xp<table[level+1]):return None
 target=next(n for n in MILESTONES if n>level)
 count=(table[target]-xp+gain-1)//gain
 expected=xp+count*gain
 if not table[target]<=expected<table[target+1]:return None
 return dict(item=item,level=target,count=count,cost=count*amount,xp=expected,
             remainingCost=((table[12]-xp+gain-1)//gain)*amount)


def candidates(initial,rules):
 """Finish partially evaluated pieces first, favoring inexpensive reveals."""
 for raw in decode(first(initial,5,b'')).get(13,[]):
  item=inspect(raw)
  if item and item['level']<12 and not mods.quality_reasons(item,rules):
   yield raw,item


def _verified_change(old,new):
 if (not new or new['tier']!=old['tier'] or new['id']!=old['id'] or new['definition']!=old['definition']
     or new['primary']['type']!=old['primary']['type'] or new['primary']['value']<old['primary']['value']):return False
 previous={s['type']:s['value'] for s in old['secondary']}
 actual={s['type']:s['value'] for s in new['secondary']}
 if any(k not in actual or actual[k]<value for k,value in previous.items()):return False
 if len(previous)<4:return len(actual)==len(previous)+1 and all(actual[k]==v for k,v in previous.items())
 return actual.keys()==previous.keys() and sum(actual[k]>value for k,value in previous.items())==1


def materials(initial):
 return traincraft.counts(decode(first(initial,5,b'')),5)


def apply(session,profile,row,rules,telemetry,config):
 """Submit once, then require both the exact debit and a confirmed stat change."""
 old=row['item'];identity=old['id'];before=modmanage.inventory(session._initial)
 wallet=modmanage._wallet(profile);stock=materials(session._initial)
 initial_mod,owner=before[identity]
 if owner or balance(profile,1)<row['cost'] or row!=quote(smart_snapshot.encode(initial_mod),config,rules):
  raise ValueError('Mod ownership, lock or balance changed before enhancement')
 job_control.checkpoint()
 emit(f"Review spare {old['set']} {old['slot']} · level {old['level']} to {row['level']} · {row['cost']:,} credits")
 session.rpc('StatModRpc','LevelMod',field(1,identity)+field(3,telemetry)+field(4,row['count']))
 updated=account_snapshot(session)
 after=modmanage.inventory(session._initial);mod,new_owner=after.get(identity,({},None))
 debit=balance(profile,1)-balance(updated,1)
 raw=next((m for m in decode(first(session._initial,5,b'')).get(13,[]) if text(decode(m),1)==identity),None)
 new=inspect(raw) if raw is not None else None
 wallet[1]=wallet.get(1,0)-row['cost']
 valid=(profile.get('allyCode')==updated.get('allyCode') and not new_owner and first(mod,4)==row['level']
        and first(mod,14)==row['xp'] and _verified_change(old,new) and before.keys()==after.keys()
        and modmanage._retained(before,after,removed={identity}) and stock==materials(session._initial)
        and wallet==modmanage._wallet(updated) and debit==row['cost'])
 result=dict(activity=f"{old['set']} {old['slot']} stat review",levelBefore=old['level'],level=row['level'],
             credits=max(0,debit),status='unverified')
 if not valid:return updated,result
 smart_snapshot.track_mods(session,[identity])
 prior={s['type']:s['value'] for s in old['secondary']}
 change=next(s for s in new['secondary'] if prior.get(s['type'])!=s['value'])
 reasons=mods.quality_reasons(new,rules)
 decision='keep' if reasons else 'reviewed' if row['level']==12 else 'continue'
 result.update(status='revealed' if change['type'] not in prior else 'rolled',stat=change['name'],value=change['value'],
               visible=len(new['secondary']),decision=decision,reason=reasons[0] if reasons else None)
 emit(f"{result['activity']} · {change['name']} {change['value']:g} · {len(new['secondary'])}/4 visible · {reasons[0] if reasons else decision}",'success')
 return updated,result

def review(session,profile,rules,limit,maximum,report,space_needed):
 """Review only while there is storage pressure. Yield to equipment and mail
 as soon as enough verified sale candidates exist to make the space needed.
 """
 if limit<=0 or maximum<=0 or space_needed<=0:return profile,None
 items=list(candidates(session._initial,rules))
 if not items:return profile,'No eligible spare five-dot mods need further rolls'
 try:config=questmodlevels.runtime_config(session)
 except questmodlevels.ModDataUnavailable as exc:return profile,f'{exc}. No reveal credits spent.'
 except job_control.JobCancelled:raise
 except Exception:return profile,'Could not read the current mod XP configuration. No reveal credits spent.'
 telemetry=str(uuid.uuid4());spent=steps=ready=0
 rows=[row for raw,_ in items if (row:=quote(raw,config,rules))]
 if not rows:return profile,'No spare mod has a verified XP milestone and price'
 rows.sort(key=lambda r:(r['remainingCost'],-len(r['item']['secondary']),r['cost'],r['item']['id']))
 for row in rows:
  while row is not None:
   if ready>=space_needed:return profile,None
   if steps>=maximum:return profile,'Mod stat review step limit reached'
   if row['cost']>min(limit-spent,balance(profile,1)):break
   identity=row['item']['id']
   profile,result=apply(session,profile,row,rules,telemetry,config)
   steps+=1;spent+=result['credits'];report(result)
   if result['status']=='unverified':return profile,'Mod stat change, inventory or credit debit could not be verified'
   if result['decision']=='keep':break
   raw=next(m for m in decode(first(session._initial,5,b'')).get(13,[]) if text(decode(m),1)==identity)
   if result['decision']=='reviewed':
    ready+=int(bool(modmanage._sale_item(raw,rules)))
    break
   row=quote(raw,config,rules)
 if ready:return profile,None
 return profile,('Remaining reveal budget is below the next verified stat milestone' if steps<maximum
                 else 'Mod stat review step limit reached')
