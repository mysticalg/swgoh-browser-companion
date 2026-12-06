"""All current quest/achievement progress, with unsupported actions kept visibly incomplete."""
import gzip,json,re
from pathlib import Path
from protocol import decode,first,text
from inbox import localize
from free_rewards import active,claim_all_free
from rewards import item_name
from quest_requirements import claim_block
with gzip.open(Path(__file__).with_name('objective-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
with gzip.open(Path(__file__).with_name('quest-categories.json.gz'),'rt',encoding='utf8') as f:CATEGORIES=json.load(f)
TYPE_CATEGORIES={1:'daily',2:'achievements',3:'quests',4:'journey',5:'feats',6:'episode',8:'character',9:'returning'}
def overview(initial,now,include_daily=False):
 rows=[]
 progress={text(decode(raw),1):decode(raw) for raw in initial.get(21,[])}
 for raw in initial.get(21,[]):
  p=decode(raw);id=text(p,1);meta=DATA.get(id,{})
  if not meta or (meta.get('type')==1 and not include_daily) or not active(0,first(p,5),now):continue
  current=first(p,2);target=first(p,3);claimed=bool(first(p,4))
  locks=[dict(base=i['id'],quantity=i['value'],type=i['type']) for i in (meta.get('claimRequirement') or {}).get('requirementItem',[]) if i['type']==115]
  blocked=claim_block(initial,meta)
  tasks=[]
  for t in meta.get('task',[]):
   state=progress.get(t.get('id',''),{})
   tasks.append(dict(id=t.get('id'),name=localize(t['nameKey']),description=localize(t['descKey']),link=(t.get('actionLinkDef') or {}).get('link',''),current=first(state,2),target=first(state,3),claimed=bool(first(state,4))))
  description=localize(meta.get('descKey','')).replace('{0}',str(target))
  if description in ('','NULL') and len(tasks)==1:description=tasks[0]['description']
  rows.append(dict(category=CATEGORIES.get(id,{}).get('category',TYPE_CATEGORIES.get(meta.get('type'),'quests')),id=id,name=localize(meta.get('nameKey','')) or id,description=description,current=current,target=target,claimed=claimed,ready=target>0 and current>=target and not claimed and not blocked,claimBlocked=blocked,progressComplete=target>0 and current>=target,type=meta.get('type'),shardRequirements=locks,tasks=tasks))
 return rows

def upgrade_targets(initial,profile):
 targets={}
 for raw in initial.get(21,[]):
  p=decode(raw);meta=DATA.get(text(p,1),{})
  if first(p,4) or first(p,3)<=0 or not active(0,first(p,5),profile['serverTime']):continue
  for task in meta.get('task',[]):
   link=(task.get('actionLinkDef') or {}).get('link','');unit=re.search(r'base_id=([^&]+)',link,re.I);threshold=re.fullmatch(r'GLEVENT_PREREQ_(RELIC|STAR)_(\d+)',task['descKey'])
   if not unit or not threshold:continue
   base=unit[1];kind=threshold[1].lower();target=int(threshold[2]);key=(base,kind)
   if key not in targets or target>targets[key]['target']:targets[key]=dict(base=base,name=item_name('character',base),kind=kind,target=target)
 return list(targets.values())

def unlock_targets(initial,profile):
 targets={r['base'] for r in upgrade_targets(initial,profile)}
 for raw in initial.get(21,[]):
  p=decode(raw);meta=DATA.get(text(p,1),{})
  if first(p,4) or first(p,3)<=0 or not active(0,first(p,5),profile['serverTime']):continue
  for task in meta.get('task',[]):
   match=re.search(r'base_id=([^&]+)',(task.get('actionLinkDef') or {}).get('link',''),re.I)
   if match:targets.add(match[1])
  targets.update(i['id'] for i in (meta.get('claimRequirement') or {}).get('requirementItem',[]) if i['type']==115)
 return targets
def run(session,payload,progress,enrich_result=True):
 if payload:raise ValueError('Quest pickup does not accept options')
 profile,result=claim_all_free(session,categories={'Completed objectives','Quest headline rewards'},enrich_result=enrich_result);rows=overview(session._initial,profile['serverTime']);result['objectives']=rows;result['pending']=sum(not r['claimed'] for r in rows)
 return profile,result
