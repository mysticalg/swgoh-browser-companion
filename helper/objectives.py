"""All current quest/achievement progress, with unsupported actions kept visibly incomplete."""
import gzip,json,re
import character_quests
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from protocol import decode,first,text
from inbox import localize
from free_rewards import active,claim_all_free
from rewards import item_name
from quest_requirements import claim_block,collection_totals
with gzip.open(Path(__file__).with_name('objective-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
DATA.update(character_quests.CHALLENGES)
with gzip.open(Path(__file__).with_name('quest-categories.json.gz'),'rt',encoding='utf8') as f:CATEGORIES=json.load(f)
TYPE_CATEGORIES={1:'daily',2:'achievements',3:'quests',4:'journey',5:'feats',6:'episode',8:'character',9:'returning'}

def native_unit_target(link):
 """Resolve only a native base-ID unit link; never guess an instance or URL."""
 parsed=urlsplit(link or '');query=parse_qs(parsed.query)
 if parsed.scheme or parsed.netloc or parsed.fragment or parsed.path!='UNIT_DETAILS' or set(query)-{'unit_meta','base_id'}:return None
 bases=query.get('base_id',[])
 if len(bases)!=1 or query.get('unit_meta',['BASE_ID'])!=['BASE_ID']:return None
 base=bases[0]
 return base if re.fullmatch(r'[A-Z0-9_]+',base) and base in __import__('rewards').CATALOGUE['units'] else None
def overview(initial,now,include_daily=False):
 rows=[]
 progress={text(decode(raw),1):decode(raw) for raw in initial.get(21,[])}
 inventory=decode(first(initial,5,b''))
 collected=collection_totals(inventory)
 episode=character_quests.episode_id(initial)
 for raw in initial.get(21,[]):
  p=decode(raw);id=text(p,1);meta=DATA.get(id,{})
  if not meta or (meta.get('type')==1 and not include_daily) or not active(0,first(p,5),now):continue
  info=character_quests.INDEX.get(id)
  if info and not character_quests.applies(info,episode,now):continue
  current=first(p,2);target=first(p,3);claimed=bool(first(p,4))
  locks=[dict(base=i['id'],quantity=i['value'],type=i['type']) for i in (meta.get('claimRequirement') or {}).get('requirementItem',[]) if i['type']==115]
  blocked=claim_block(initial,meta,inventory,collected)
  pass_gated=any(i.get('type') in (119,120) and not i.get('negate') for i in (meta.get('claimRequirement') or {}).get('requirementItem',[]))
  tasks=[]
  for t in meta.get('task',[]):
   state=progress.get(t.get('id',''),{})
   tasks.append(dict(id=t.get('id'),name=localize(t['nameKey']),description=localize(t['descKey']),link=(t.get('actionLinkDef') or {}).get('link',''),current=first(state,2),target=first(state,3),claimed=bool(first(state,4))))
  description=localize(meta.get('descKey','')).replace('{0}',str(target))
  if description in ('','NULL') and len(tasks)==1:description=tasks[0]['description']
  rows.append(dict(category=CATEGORIES.get(id,{}).get('category',TYPE_CATEGORIES.get(meta.get('type'),'quests')),id=id,name=localize(meta.get('nameKey','')) or id,description=description,link=(meta.get('actionLinkDef') or {}).get('link',''),current=current,target=target,claimed=claimed,ready=target>0 and current>=target and not claimed and not blocked and not pass_gated,claimBlocked=blocked,passGated=pass_gated,progressComplete=target>0 and current>=target,type=meta.get('type'),shardRequirements=locks,tasks=tasks))
  if info:character_quests.decorate(rows[-1],info,collected)
 return rows

def unreleased_era_units(initial,now):
 from activities import ERAS
 from free_rewards import seconds
 era=ERAS.get(text(decode(first(initial,84,b'')),1),{})
 if not era or not int(era['start'])<=now*1000<int(era['end']):return set()
 return {base for base in era.get('units',[]) if not 0<seconds(era.get('unitRelease',{}).get(base,0))<=now}

def promotion_actions(initial,profile,count,rarity,counter,characters_only=False,ships_only=False):
 """Quote new promotions only; existing seven-star units cannot count as actions."""
 import traincraft
 from events import UNITS as ENTRY_UNITS
 inventory=decode(first(initial,5,b''));materials=traincraft.counts(inventory,5);candidates=[];unreleased=unreleased_era_units(initial,profile.get('serverTime',0))
 if initial.get(84) and not profile.get('serverTime'):return []
 for raw in inventory.get(1,[]):
  unit=decode(raw);base=text(unit,2).split(':')[0];stars=first(unit,8)
  if base in unreleased or not 1<=stars<7 or characters_only and ENTRY_UNITS.get(base,{}).get('type')!=1 or ships_only and ENTRY_UNITS.get(base,{}).get('type')!=2:continue
  desired=rarity or stars+1
  if stars>=desired:continue
  quote=traincraft.promotion(unit,base,desired,materials)
  if not quote or quote['target']<desired:continue
  candidates.append((sum(c['quantity'] for c in quote['materials']),-stars,-first(unit,9),base,desired))
 return [dict(base=base,name=item_name('character',base),kind='star',target=desired,questCounter=counter) for _,_,_,base,desired in sorted(candidates)[:count]]

def upgrade_targets(initial,profile,quest_ids=None,include_journeys=True,exclude_training_bases=()):
 import job_control
 targets={};unreleased=unreleased_era_units(initial,profile['serverTime'])
 states={text(decode(raw),1):decode(raw) for raw in initial.get(21,[])}
 name_groups={}
 for base,name in __import__('rewards').CATALOGUE['units'].items():name_groups.setdefault(name.lower(),[]).append(base)
 names={name:bases[0] for name,bases in name_groups.items() if len(bases)==1}
 if 'ahsoka tano (fulcrum)' in names:names['ahsoka (fulcrum)']=names['ahsoka tano (fulcrum)']
 romans={'I':1,'II':2,'III':3,'IV':4,'V':5,'VI':6,'VII':7,'VIII':8,'IX':9,'X':10,'XI':11,'XII':12,'XIII':13}

 for index,raw in enumerate(initial.get(21,[])):
  if index%16==0:job_control.checkpoint()
  p=decode(raw);meta=DATA.get(text(p,1),{})
  if quest_ids is not None and text(p,1) not in quest_ids:continue
  if first(p,4) or first(p,3)<=0 or not active(0,first(p,5),profile['serverTime']):continue
  if first(p,2)>=first(p,3):continue
  if meta.get('claimDisabled') or any(i.get('type') in (119,120) and not i.get('negate') for i in (meta.get('claimRequirement') or {}).get('requirementItem',[])):continue
  for task in meta.get('task',[]):
   state=states.get(task.get('id'),{})
   if first(state,4) or first(state,3)>0 and first(state,2)>=first(state,3):continue
   link=(task.get('actionLinkDef') or {}).get('link','');unit=re.search(r'base_id=([^&]+)',link,re.I);threshold=re.fullmatch(r'GLEVENT_PREREQ_(RELIC|STAR)_(\d+)',task['descKey'])
   if not unit or not threshold:continue
   base=unit[1];kind=threshold[1].lower();target=int(threshold[2]);key=(base,kind)
   if key not in targets or target>targets[key]['target']:targets[key]=dict(base=base,name=item_name('character',base),kind=kind,target=target)
  # Native Journey/achievement gear tasks can have no UNIT_DETAILS link.
  descriptions=[localize(meta.get('descKey',''))]+[localize(t.get('descKey','')) for t in meta.get('task',[]) if not first(states.get(t.get('id'),{}),4) and not (first(states.get(t.get('id'),{}),3)>0 and first(states.get(t.get('id'),{}),2)>=first(states.get(t.get('id'),{}),3))]
  for description in descriptions:
   contexts=[row for row in [meta,*meta.get('task',[])] if localize(row.get('descKey',''))==description]
   links=[(row.get('actionLinkDef') or {}).get('link','') for row in contexts]
   unit_links=[link for link in links if 'base_id' in parse_qs(urlsplit(link).query) or urlsplit(link).path.rstrip('/').rsplit('/',1)[-1]=='UNIT_DETAILS']
   linked_bases={native_unit_target(link) for link in unit_links}
   def unit_base(label):
    if unit_links:return next(iter(linked_bases)) if len(linked_bases)==1 and None not in linked_bases else None
    label=label.lower().strip()
    return names.get(label) or names.get(re.sub(r'^the\s+','',label))
   source=next((states.get(t.get('id'),{}) for t in meta.get('task',[]) if localize(t.get('descKey',''))==description),p)
   action_description=description.replace('{0}',str(first(source,3)))
   fixed_promotion=re.fullmatch(r'Promote (?:a Unit|\d+ Units) to (\d)\*\.?',action_description,re.I)
   any_promotion=re.fullmatch(r'Promote (?:a|\d+) Characters?(?:\(s\))?\.?',action_description,re.I)
   ship_promotion=re.fullmatch(r'Perform \d+ ship rarity upgrades\.?',action_description,re.I)
   if (fixed_promotion or any_promotion or ship_promotion) and text(source,1) and first(source,3)>first(source,2) and not first(source,4):
    counter=dict(id=text(source,1),current=first(source,2),target=first(source,3))
    rarity=int(fixed_promotion[1]) if fixed_promotion else None
    for row in promotion_actions(initial,profile,first(source,3)-first(source,2),rarity,counter,characters_only=bool(any_promotion),ships_only=bool(ship_promotion)):
     key=(row['base'],row['kind'])
     if row['target']>=targets.get(key,{}).get('target',0):targets[key]=row
   star=re.fullmatch(r'(?:Promote|Get) (.+?) to (\d)(?:[- ]Stars?|\*)(?: or more)?(?: to use in .+? Journey)?\.?',description,re.I)
   own_star=re.fullmatch(r'Own (\d)[- ]Star (.+?)(?: Capital Ship)?\.?',description,re.I)
   level=re.fullmatch(r'(?:Train|Get|Upgrade) (.+?) to level (\d+)\.?',description,re.I)
   if star or own_star or level:
    label=own_star[2] if own_star else (star or level)[1]
    amount=int(own_star[1] if own_star else (star or level)[2]);kind='level' if level else 'star'
    base=unit_base(label)
    if base and 1<=amount<=(85 if kind=='level' else 7):
     key=(base,kind)
     if amount>targets.get(key,{}).get('target',0):targets[key]=dict(base=base,name=item_name('character',base),kind=kind,target=amount)
   # Early Journey lessons ask for a full five-member faction at a rarity.
   # Already qualified members count toward the five, avoiding extra upgrades.
   # Generic promotion-action counters are deliberately handled separately.
   group_star=re.fullmatch(r'Promote (\d+) (.+?) to (\d)[- ]Stars?(?: to use in .+? Journey)?\.?',description,re.I)
   if group_star and 1<=int(group_star[3])<=7:
    from questcombat import group_units
    from events import UNITS as ENTRY_UNITS
    count=int(group_star[1]);rarity=int(group_star[3]);all_members,_=group_units(group_star[2])
    candidates=[u for u in profile.get('roster',[]) if u['definition'] in all_members and u['definition'] not in unreleased and ENTRY_UNITS.get(u['definition'],{}).get('type')==1]
    candidates.sort(key=lambda u:(-u.get('stars',0),-u.get('level',1),-u.get('gear',1),u['definition']))
    selected=[u['definition'] for u in candidates[:count]]
    if len(selected)<count and all_members:
     from unlocks import unlock_quote
     available=unlock_quote(initial,profile,bases=set(all_members))['units']
     for u in available:
      if len(selected)>=count:break
      if u['base'] not in unreleased:selected.append(u['base'])
    for member in selected:
     unit=next((u for u in candidates if u['definition']==member),None)
     if unit and unit.get('stars',0)>=rarity:continue
     key=(member,'star')
     if rarity>targets.get(key,{}).get('target',0):targets[key]=dict(base=member,name=item_name('character',member),kind='star',target=rarity)
   group_level=re.fullmatch(r'(?:Train|Level|Upgrade) (a|\d+) (?:(light side|dark side) )?(characters?|ships?) to level (\d+)(?: to qualify them for Mods)?\.?',description,re.I)
   if group_level and 1<=int(group_level[4])<=85:
    from events import UNITS as ENTRY_UNITS
    count=1 if group_level[1].lower()=='a' else int(group_level[1]);target=int(group_level[4]);combat=2 if group_level[3].lower().startswith('ship') else 1
    alignment='alignment_'+group_level[2].split()[0].lower() if group_level[2] else None
    candidates=[u for u in profile.get('roster',[]) if ENTRY_UNITS.get(u['definition'],{}).get('type')==combat and (not alignment or alignment in ENTRY_UNITS[u['definition']].get('categories',[])) and (u.get('level',1)>=target or u['definition'] not in exclude_training_bases)]
    candidates.sort(key=lambda u:(-u.get('level',1),-u.get('gear',1),-u.get('stars',0),u['definition']))
    for u in candidates[:count]:
     if u.get('level',1)>=target:continue
     key=(u['definition'],'level')
     if target>targets.get(key,{}).get('target',0):targets[key]=dict(base=u['definition'],name=item_name('character',u['definition']),kind='level',target=target)
   investment=re.fullmatch(r'(?:(?:Power up|Get) (\d+) Characters? to Gear (?:tier )?([IVX]+|\d+)|Reach Gear ([IVX]+|\d+) with (\d+) Characters?)\.?',description,re.I)
   if investment:
    from events import UNITS as ENTRY_UNITS
    count=int(investment[1] or investment[4]);value=(investment[2] or investment[3]).upper();tier=int(value) if value.isdigit() else romans.get(value,0)
    if 1<=count<=100 and 1<=tier<=13:
     candidates=[u for u in profile.get('roster',[]) if ENTRY_UNITS.get(u['definition'],{}).get('type')==1]
     remaining=max(0,count-sum(u.get('gear',1)>=tier for u in candidates))
     candidates=[u for u in candidates if u.get('gear',1)<tier]
     candidates.sort(key=lambda u:(-u.get('gear',1),-u.get('level',1),-u.get('stars',0),u['definition']))
     for u in candidates[:remaining]:
      key=(u['definition'],'gear')
      if tier>targets.get(key,{}).get('target',0):targets[key]=dict(base=u['definition'],name=item_name('character',u['definition']),kind='gear',target=tier)
    continue
   match=re.fullmatch(r'Get (.+?) to Gear (?:tier )?([IVX]+|\d+)\.?',description,re.I)
   if not match:continue
   base=unit_base(match[1]);value=match[2].upper();tier=int(value) if value.isdigit() else romans.get(value,0)
   group=re.fullmatch(r'(\d+) (.+?)(?: characters?| units?)?',match[1],re.I)
   if not base and group and 1<=tier<=13:
    from questcombat import group_units
    from events import UNITS as ENTRY_UNITS
    eligible,_=group_units(group[2],{u['definition'] for u in profile.get('roster',[])})
    candidates=[u for u in profile.get('roster',[]) if u['definition'] in eligible and ENTRY_UNITS.get(u['definition'],{}).get('type')==1]
    candidates.sort(key=lambda u:(-u.get('gear',1),-u.get('level',1),-u.get('stars',0),u['definition']))
    for u in candidates[:int(group[1])]:
     key=(u['definition'],'gear')
     if tier>targets.get(key,{}).get('target',0):targets[key]=dict(base=u['definition'],name=item_name('character',u['definition']),kind='gear',target=tier)
   if not base or not 1<=tier<=13:continue
   key=(base,'gear')
   if key not in targets or tier>targets[key]['target']:targets[key]=dict(base=base,name=item_name('character',base),kind='gear',target=tier)
 if include_journeys:
  from journeys import prerequisite_targets
  for r in prerequisite_targets(initial,profile):
   key=(r['base'],r['kind'])
   if r['target']>targets.get(key,{}).get('target',0):targets[key]=r
 return [r for (base,kind),r in targets.items() if kind!='gear' or (base,'relic') not in targets]

def upgrade_groups(initial,profile):
 """Keep short progression lessons separate from later guide investments."""
 yield from _upgrade_groups(initial,profile)

def upgrade_group(initial,profile,label):
 """Recompute one focus from current state without constructing prior groups."""
 return next((targets for _,targets in _upgrade_groups(initial,profile,focus=label)),[])

def _upgrade_groups(initial,profile,focus=None):
 if focus=='Current Journey tier prerequisites':
  from journeys import prerequisite_targets
  yield focus,prerequisite_targets(initial,profile)
  return
 pending=[q for q in overview(initial,profile['serverTime'],include_daily=True) if not q['claimed'] and not q['ready'] and not q.get('passGated') and not q.get('claimBlocked')]
 groups=[('Daily quests',{'daily'}),('Journey quests',{'journey'}),('Character and Episode quests',{'character','episode'}),('Other quests',{'quests','returning','feats'}),('Achievements',{'achievements'}),('Journey Guide prerequisites',{'journey-guide','galactic-legends'})]
 assigned=set()
 for label,categories in groups:
  ids={q['id'] for q in pending if q['category'] in categories};assigned.update(ids)
  if focus is not None and focus!=label and not focus.startswith(label+' · '):continue
  # Keep a one-character training lesson's own target. Merging it with later
  # quests in this category can turn "train to 7" into "train to 50" before
  # the early reward is claimed. Native unit links still resolve the target.
  lessons=[];owned={u['definition']:u for u in profile.get('roster',[])}
  for q in pending:
   if q['id'] not in ids or len(q.get('tasks',[]))>1 or not re.fullmatch(r'Train .+? to Level \d+\.?',q['description'],re.I):continue
   lesson_label=label+' · '+q['description']+' ['+q['id']+']'
   if focus is not None and focus not in (label,lesson_label):continue
   targets=upgrade_targets(initial,profile,quest_ids={q['id']},include_journeys=False)
   if len(targets)!=1 or targets[0]['kind']!='level':continue
   row=targets[0];unit=owned.get(row['base'])
   if not unit or not unit.get('level',1)<row['target']<=profile.get('level',0):continue
   lessons.append((row['target']-unit.get('level',1),row['target'],q['id'],q,targets))
  for _,_,id,q,targets in sorted(lessons):
   ids.remove(id)
   lesson_label=label+' · '+q['description']+' ['+id+']'
   if focus is None or focus==lesson_label:yield lesson_label,targets
  if ids and focus in (None,label):yield label,upgrade_targets(initial,profile,quest_ids=ids,include_journeys=False)
 ids={q['id'] for q in pending}-assigned
 if ids and focus in (None,'Other quest prerequisites'):yield 'Other quest prerequisites',upgrade_targets(initial,profile,quest_ids=ids,include_journeys=False)
 if focus is None:
  from journeys import prerequisite_targets
  yield 'Current Journey tier prerequisites',prerequisite_targets(initial,profile)

def unlock_targets(initial,profile):
 targets={r['base'] for r in upgrade_targets(initial,profile)}
 # Some quest descriptions require several named units even though their
 # server action link only points to a campaign node. Include those parsed
 # battle prerequisites so Smart Complete can unlock them when the account
 # already has enough shards and credits.
 from questcombat import conditions as combat_conditions
 owned={u['definition'] for u in profile.get('roster',[])}
 for row in combat_conditions(initial,profile):
  if row['kind'] not in ('squad-win','full-squad','squad-minimum','kills','damage','ability-use','effect-attempt','buff-gain','enemy-and-squad'):continue
  if row.get('passGated'):continue
  for base in row.get('requiredBases') or ([row['base']] if row.get('base') else []):
   if base not in owned:targets.add(base)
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
 profile,result=claim_all_free(session,categories={'Completed objectives','Quest headline rewards'},enrich_result=enrich_result);rows=overview(session._initial,profile['serverTime']);result['objectives']=rows;result['pending']=sum(not r['claimed'] and not r.get('passGated') for r in rows)
 return profile,result

def promote_one_for_quest(session,payload,progress):
 """Bound one native promotion to a specific action-counter quest."""
 if set(payload)!={'questId'} or not isinstance(payload['questId'],str) or not 1<=len(payload['questId'])<=300:raise ValueError('Choose a valid promotion quest')
 from protocol import account_snapshot,finish_snapshot
 import upgrades
 profile=account_snapshot(session)
 rows=[r for r in upgrade_targets(session._initial,profile,quest_ids={payload['questId']},include_journeys=False) if r.get('questCounter')]
 if not rows:return finish_snapshot(session,profile),dict(results=[],creditsSpent=0,crystalsSpent=0,running=False,error=None,reason='No affordable new promotion is available for this action-counter quest')
 return upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=0),progress,requirements=rows[:1])
