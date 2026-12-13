"""Durable record of verified objective claims and their native receipts."""
import gzip,json,os,threading,time,uuid
from pathlib import Path
from protocol import decode,first,text
from inbox import localize
from rewards import item_name

with gzip.open(Path(__file__).with_name('objective-catalogue.json.gz'),'rt',encoding='utf8') as f:OBJECTIVES=json.load(f)
with gzip.open(Path(__file__).with_name('quest-categories.json.gz'),'rt',encoding='utf8') as f:CATEGORIES=json.load(f)
_path=__import__('runtime_config').data_directory()/'quest-history.json'
_lock=threading.RLock();_limit=0 if __import__('runtime_config').server_mode() else 5000

def _load():
 try:value=json.loads(_path.read_text(encoding='utf8'))
 except (OSError,ValueError):return []
 if not isinstance(value,list):return []
 return [row for row in value if isinstance(row,dict) and isinstance(row.get('questId'),str)][-_limit:]

_records=_load()

def _save():
 _path.parent.mkdir(parents=True,exist_ok=True)
 temporary=_path.with_suffix('.tmp')
 temporary.write_text(json.dumps(_records,ensure_ascii=False,separators=(',',':')),encoding='utf8')
 temporary.replace(_path)

def _progress(initial):
 return {text(decode(raw),1):decode(raw) for raw in initial.get(21,[])}

def _objective_details(quest_id,initial):
 states=_progress(initial);meta=OBJECTIVES.get(quest_id);resolved_id=quest_id
 if meta is None:
  for parent,candidate in OBJECTIVES.items():
   task=next((row for row in candidate.get('task',[]) if row.get('id')==quest_id),None)
   if task:meta=candidate;resolved_id=parent;break
 if not meta:return dict(parentId=quest_id,name=quest_id,category='quests',description=quest_id,requirements=[])
 state=states.get(resolved_id,{})
 name=localize(meta.get('nameKey','')) or resolved_id
 description=localize(meta.get('descKey','')).replace('{0}',str(first(state,3)))
 if description in ('','NULL') and len(meta.get('task',[]))==1:
  description=localize(meta['task'][0].get('descKey',''))
 category=CATEGORIES.get(resolved_id,{}).get('category','quests')
 requirements=[]
 if description and description!='NULL':requirements.append(description)
 for task in meta.get('task',[]):
  task_state=states.get(task.get('id',''),{})
  detail=localize(task.get('descKey',''))
  target=first(task_state,3);current=first(task_state,2)
  if detail and detail!='NULL':requirements.append(dict(description=detail,current=current,target=target))
 claim=meta.get('claimRequirement') or {}
 for requirement in claim.get('requirementItem',[]):
  if requirement.get('type')!=115:continue
  base=requirement.get('id','');quantity=requirement.get('value',0)
  try:label=item_name('character',base)
  except Exception:label=base
  requirements.append(f'Collect {quantity} shards for {label}')
 return dict(parentId=resolved_id,name=name,category=category,description=description or name,requirements=requirements)

def note_battle(session,objective,plan):
 """Remember the verified objective's mission and selected squad until claim."""
 try:
  from questcombat import DATA
  cells=decode(plan.get('squad') or b'').get(1,[]);characters=[]
  for raw in cells:
   base=text(decode(raw),2).split(':')[0]
   if base:characters.append(dict(id=base,name=DATA.get('units',{}).get(base,{}).get('name',base)))
  pending=getattr(session,'_quest_history_context',{})
  context=dict(missionId=plan.get('id'),characters=characters,observedAt=time.time())
  pending[objective.get('id')]=context
  if objective.get('parentId'):pending[objective['parentId']]=context
  session._quest_history_context=pending
 except Exception:
  return

def record_claims(session,profile,claim_results,initial):
 """Persist only server-verified objective claims; never affect the claim run."""
 try:
  ally_code=str(profile.get('allyCode') or '')
  account_name=str(profile.get('name') or 'Unknown account')
  contexts=getattr(session,'_quest_history_context',{})
  now=time.time();new=[]
  for claim in claim_results:
   quest_id=claim.get('questId')
   if claim.get('status')!='claimed' or not quest_id:continue
   details=_objective_details(quest_id,initial)
   context=contexts.get(quest_id) or contexts.get(details['parentId']) or {}
   new.append(dict(
    eventId=uuid.uuid4().hex,claimedAt=now,allyCode=ally_code,accountName=account_name,
    questId=quest_id,parentId=details['parentId'],category=details['category'],
    name=claim.get('title') or details['name'],description=details['description'],
    requirements=details['requirements'],missionId=context.get('missionId'),
    characters=context.get('characters',[]),rewards=claim.get('rewards') or [],
    rewardSource=claim.get('rewardSource') or (f"Combined receipt across {claim.get('claimBatchCount')} claims; per-quest reward attribution is unavailable" if claim.get('claimBatchCount',1)>1 else None),claimBatchId=claim.get('claimBatchId'),
    claimBatchCount=claim.get('claimBatchCount',1)))
  if not new:return 0
  with _lock:
   _records.extend(new)
   del _records[:-_limit]
   try:_save()
   except OSError:
    del _records[-len(new):]
    return 0
  return len(new)
 except Exception:
  return 0

def history(limit=200,ally_code=None):
 with _lock:
  rows=list(_records)
 if ally_code:
  key=str(ally_code)
  rows=[row for row in rows if row.get('allyCode')==key]
 return dict(records=list(reversed(rows[-max(1,min(1000,int(limit))):])),total=len(rows),retained=len(_records))
