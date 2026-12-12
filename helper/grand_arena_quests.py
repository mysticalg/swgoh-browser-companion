"""Bounded Grand Arena quest attacks using the existing client-result path.

This is not a turn simulator. Only refreshed server quest counters establish
progress; neither a requested outcome nor an accepted receipt is completion.
"""
import re
from protocol import decode,first,text,field,account_snapshot,RpcError
from operation_log import emit
from events import UNITS as ROSTER_UNITS

def requirement(description,owned):
 import questcombat as qc
 from gac_quest_requirements import offense_win_requirement
 row=offense_win_requirement(description,owned,qc.resolve_unit)
 if row:
  row['supported']=bool(row['unitDefinition']);return row
 if re.fullmatch(r'Gain Protection Up [\d,]+ times in (?:the )?Grand Arena\.?',description,re.I):
  return dict(mode='grand-arena',outcome='win',effect='featcounter_shield_buff',supported=True)
 return None

def pending(session,profile,quest_id=None):
 import questcombat as qc
 owned={u['definition'] for u in profile.get('roster',[])}
 return [dict(row,gacRequirement=req) for row in qc.conditions(session._initial,profile)
         if (quest_id is None or row['id']==quest_id) and (req:=requirement(row['description'],owned)) and req['supported']]

def eligible_roster(match,excluded=()):
 import questcombat as qc
 used=set(match.get('usedUnitIds',[]))|set(excluded);result=[]
 for row in match.get('frozenRoster',[]):
  base=row['definition'].split(':')[0]
  if row['id'] in used or ROSTER_UNITS.get(base,{}).get('type')!=1:continue
  result.append(dict(row,base=base))
 return sorted(result,key=lambda row:(-row.get('level',0),-row.get('gear',0),row['id']))

def select_squad(match,rows,excluded=()):
 import grand_arena as ga,questcombat as qc
 config=ga.DATA['maps'].get(match['mapId'],{}).get('configId')
 size={'3v3':3,'5v5':5}.get(config)
 if size is None:return None,'Native tournament squad-size configuration is unavailable'
 pool=eligible_roster(match,excluded);by_base={row['base']:row for row in pool};selected=[];targets=[];providers=qc.EFFECT_ABILITIES.get('featcounter_shield_buff',[])
 for row in rows:
  req=row['gacRequirement'];base=req.get('unitDefinition')
  if req.get('effect'):
   owner=next((p for p in providers if p['unit'] in by_base and p.get('kind') in ('basic','special')),None)
   if not owner:continue
   base=owner['unit']
  unit=by_base.get(base)
  if not unit:continue
  if unit not in selected:
   if len(selected)>=size:continue
   selected.append(unit)
  targets.append(row)
 if not targets:return None,'Required quest characters or a Protection Up ability owner are not available in the locked, unused tournament roster'
 selected+= [unit for unit in pool if unit not in selected][:size-len(selected)]
 squad=b''.join(field(1,field(1,u['id'])+field(2,u['definition'])+field(3,i)+field(12,2 if i==0 else 1)) for i,u in enumerate(selected))+field(4,55)
 return dict(squad=squad,units=selected,targets=targets),None

def character_target(target):
 import questcombat as qc
 cells=decode(target.get('squad') or b'').get(1,[])
 return bool(cells) and all(ROSTER_UNITS.get(text(decode(cell),2).split(':')[0],{}).get('type')==1 for cell in cells)

def criteria(targets,squad):
 import questcombat as qc
 ordinary=[]
 for row in targets:
  req=row['gacRequirement']
  ordinary.append(dict(row,kind='buff-gain' if req.get('effect') else 'squad-win',tag=req.get('effect'),category=None))
 counters={};scalars={}
 for row in ordinary:
  for number,values in decode(qc.stats(row,squad)).items():
   for value in values:
    if isinstance(value,int):scalars[number]=max(scalars.get(number,0),value)
    else:
     item=decode(value);key=(number,text(item,1));counters[key]=max(counters.get(key,0),first(item,2))
 return b''.join(field(n,field(1,tag)+field(2,count)) for (n,tag),count in sorted(counters.items()))+b''.join(field(n,count) for n,count in sorted(scalars.items()))

def saved_progress(session,row):
 state=next((decode(raw) for raw in session._initial.get(21,[]) if text(decode(raw),1)==row['id']),None)
 if state is None:return None
 return dict(current=first(state,2),target=first(state,3),claimed=bool(first(state,4)))

def failed_in_run(session):
 import job_control
 token=job_control.current();key=token.get('id') if token else 'direct'
 if getattr(session,'_gac_failed_run_key',None)!=key:session._gac_failed_run_key=key;session._gac_failed_quests=set()
 return session._gac_failed_quests

def run(session,profile,maximum=20,quest_id=None,progress=lambda value:None):
 import grand_arena as ga,questcombat as qc,job_control
 from battles import win_payload
 from rewards import RewardTotals
 rows=pending(session,profile,quest_id);results=[];totals=RewardTotals();battles=0;error=None
 if not rows:return profile,dict(results=[],battles=0,error=None)
 failed=failed_in_run(session);rows=[row for row in rows if row['id'] not in failed]
 unavailable=[row for row in rows if row['gacRequirement'].get('unitDefinition') and not row['gacRequirement'].get('owned')]
 for row in unavailable:
  failed.add(row['id']);results.append(dict(activity=row['description'],questId=row['id'],status='waiting',reason=f"Requires an unlocked {row['gacRequirement']['unitName']}; no Grand Arena request sent"))
 rows=[row for row in rows if row not in unavailable]
 if not rows:return profile,dict(results=results,battles=0,error=None)
 token=job_control.current();key=token.get('id') if token else None
 if key and getattr(session,'_gac_quest_no_phase_run',None)==key:return profile,dict(results=results,battles=0,error=None)
 try:response=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,10))
 except RpcError as failure:
  if failure.code!=9:raise
  response={}
 match,_=ga._find_match(response,session,profile)
 if not match:
  if key:session._gac_quest_no_phase_run=key
  return profile,dict(results=results+[dict(activity=r['description'],questId=r['id'],status='waiting',reason='No joined Grand Arena attack phase is open') for r in rows],battles=0,error=None)
 attempted=set();used=set();limit=min(maximum,100)
 while battles<limit and rows:
  job_control.checkpoint()
  plan,reason=select_squad(match,rows,used)
  if not plan:
   failed.update(row['id'] for row in rows);results.extend(dict(activity=row['description'],questId=row['id'],status='waiting',reason=reason) for row in rows);break
  choices=[(zone,target) for zone in match['targets'] if zone['state'] in (2,3) for target in zone.get('remainingSquadRows',[]) if target['id'] not in attempted and character_target(target)]
  if not choices:failed.update(row['id'] for row in rows);results.extend(dict(activity=row['description'],questId=row['id'],status='waiting',reason='No available character defense target remains in this match') for row in rows);break
  zone,target=min(choices,key=lambda pair:pair[1].get('power',0));attempted.add(target['id'])
  emit('Grand Arena quest attack · '+', '.join(u['base'] for u in plan['units'])+' · client-reported result; quest counters will be checked')
  started=False
  try:
   entry=session.rpc('BattleRpc','BattleStart',ga._attack_payload(match,zone,target,plan['squad']));data=first(entry,1,b'')
   if not data:raise RuntimeError('Grand Arena entry returned no battle data; no outcome submitted')
   started=True;battles+=1
   # Reuse the user-requested client outcome path, with GAC type and no PvE stars.
   finish=decode(win_payload(data,battle_type=9,stars=1));finish.pop(11,None)
   request=b''.join(field(number,value) for number,values in finish.items() for value in values)+field(10,criteria(plan['targets'],plan['squad']))
   receipt=session.rpc('BattleRpc','BattleFinish',request);totals.receive(receipt)
   used.update(u['id'] for u in plan['units']);profile=account_snapshot(session)
   advanced=False
   for row in plan['targets']:
    after=saved_progress(session,row);verified=bool(after and (after['current']>row['current'] or after['claimed']))
    advanced|=verified
    results.append(dict(activity=row['description'],questId=row['id'],status='progress verified' if verified else 'no quest progress',before=row['current'],current=after['current'] if after else row['current'],method='client-reported Grand Arena result',matchId=match['matchId'],targetId=target['id']))
    emit(row['description']+f": {row['current']} → {after['current'] if after else row['current']}"+(' verified by saved quest state' if verified else ' (no progress); paused for this run'),'success' if verified else 'warning')
    if not verified:failed.add(row['id'])
   progress(dict(results=list(results),battles=battles,running=True))
   if not advanced:break
   rows=[row for row in pending(session,profile,quest_id) if row['id'] not in failed]
   if not rows:break
   response=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,10));updated,_=ga._find_match(response,session,profile)
   if not updated or (updated['eventId'],updated['matchId'])!=(match['eventId'],match['matchId']):break
   match=updated
  except Exception as failure:
   failed.update(row['id'] for row in plan['targets'])
   if not started and isinstance(failure,RpcError) and failure.code==9:
    results.append(dict(activity='Grand Arena quest attack',status='server-declined',reason='Battle entry rejected (code 9); no finish submitted and no repeat this run'))
    break
   if started:
    try:profile=account_snapshot(session)
    except Exception:pass
   error=f'Grand Arena quest attack could not be confirmed: {type(failure).__name__}: {str(failure)[:180]}; stopped without retrying'
   results.append(dict(activity='Grand Arena quest attack',status='unverified',reason=error));break
 # The caller's ordinary claim stage collects rewards after authoritative progress.
 return profile,dict(results=results,battles=battles,error=error,**totals.snapshot())
