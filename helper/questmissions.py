"""Exact-node and counted campaign quests through native SIMs and counter checks."""
import re
from urllib.parse import urlsplit,parse_qs
import farming,objectives,job_control,campaigns
from protocol import account_snapshot,finish_snapshot,decode,first
from operation_log import emit
from rewards import RewardTotals

NAMED_NODE=re.compile(r'(?:Complete|Win) (Light Side|Dark Side|Cantina|Fleet|Mod) Battles? (\d+)-([A-Z])( Hard)?\.?',re.I)
COUNTED_BATTLES=re.compile(r'(?:Win|Complete|Finish) (?:\d+|an?) (Light Side|Dark Side|Cantina|Fleet|Mod|Campaign) Battles?\.?',re.I)
COUNTED_HARD_BATTLES=re.compile(r'(?:Win|Complete|Finish) (?:\d+|an?) (Light Side|Dark Side) Hard Battles?\.?',re.I)
SIM_BATTLE=re.compile(r'Sim \d+ Battles?\.?',re.I)
HARD_BATTLES=re.compile(r'(?:Win|Complete|Finish) \d+ battles on Hard difficulty\.?',re.I)
CAMPAIGNS={'light side':'C01L','dark side':'C01D','cantina':'C01H','fleet':'C01SP','mod':'C01MB'}
DIFFICULTIES={'NORMAL_DIFF':4,'HARD_DIFF':5,'NIGHTMARE_DIFF':6,'SPECIAL_DIFF':7}
FLEET_STAGE=re.compile(r'Complete Fleet Battles Stage (\d+) \((Normal|Hard)\)')
CAMPAIGN_STAGE=re.compile(r'(?:Finish (Light Side|Dark Side) stage (\d+) \((Normal|Hard)\)|Finish Cantina Battles stage (\d+)|Finish Mod Battles stage (\d+)|Complete Fleet Battles Stage (\d+) \((Normal|Hard)\))\.?',re.I)

def stage_scope(description,link):
 """Resolve a native whole-stage lesson to its exact campaign mission set.

 Whole-stage objectives are first-clear work: every mission in the linked map
 must be completed by the campaign battle path before the server can advance
 the lesson.  The link is validated against the native map/difficulty so a
 similarly worded quest can never spend energy in another campaign.
 """
 match=CAMPAIGN_STAGE.fullmatch(description.strip())
 if not match:return None
 if match[1]:campaign='C01L' if match[1].lower()=='light side' else 'C01D';stage=int(match[2]);difficulty=match[3]
 elif match[4]:campaign='C01H';stage=int(match[4]);difficulty='Normal'
 elif match[5]:campaign='C01MB';stage=int(match[5]);difficulty='Hard'
 else:campaign='C01SP';stage=int(match[6]);difficulty=match[7]
 map_id=f'M{stage:02}';difficulty_id=DIFFICULTIES.get((difficulty+'_DIFF').upper())
 if not link:return dict(campaign=campaign,map=map_id,difficulty=difficulty_id,nodeIds=set(),blocked='No native campaign navigation scope is available for this quest')
 parsed=urlsplit(link);values=parse_qs(parsed.query).get('element_id',[])
 if parsed.scheme or parsed.netloc or parsed.path!='CAMPAIGN' or len(values)!=1:return dict(campaign=campaign,map=map_id,difficulty=difficulty_id,nodeIds=set(),blocked='Quest navigation is not a supported native campaign scope')
 parts=values[0].split(':')
 if len(parts)<3 or parts[0]!=campaign or parts[1]!=map_id or DIFFICULTIES.get(parts[2])!=difficulty_id:return dict(campaign=campaign,map=map_id,difficulty=difficulty_id,nodeIds=set(),blocked='Quest navigation does not match the requested stage')
 if any(part not in ('N01','SHP01') and not part.startswith('Mi') for part in parts[3:]):return dict(campaign=campaign,map=map_id,difficulty=difficulty_id,nodeIds=set(),blocked='Quest navigation contains an unsupported stage selector')
 ids={key for key,mission in farming.MISSIONS.items() if mission['campaign']==campaign and mission['map']==map_id and mission['difficulty']==difficulty_id}
 return dict(campaign=campaign,map=map_id,difficulty=difficulty_id,nodeIds=ids,blocked=None if ids else 'The native campaign catalogue has no missions for this stage')

def clear_plans(initial,profile):
 """Exact mission lessons and native whole-stage lessons; never arbitrary counts."""
 rows=[]
 for parent in objectives.overview(initial,profile['serverTime']):
  if parent.get('claimed') or parent.get('ready') or parent.get('passGated') or parent.get('claimBlocked') or parent.get('shardRequirements'):continue
  tasks=parent.get('tasks') or [dict(parent,link=(objectives.DATA.get(parent['id'],{}).get('actionLinkDef') or {}).get('link',''))]
  for task in tasks:
   if task.get('claimed') or task.get('target',0)<=0 or task.get('current',0)>=task['target']:continue
   description=task.get('description','');link=task.get('link','');node=linked_node(description,link)
   if node:ids={node};blocked=None
   else:
    stage=stage_scope(description,link)
    if not stage:continue
    ids=stage['nodeIds'];blocked=stage['blocked']
   if ids or blocked:rows.append(dict(parentId=parent['id'],id=task['id'],activity=description,nodeIds=ids,current=task.get('current',0),target=task['target'],blocked=blocked))
 return rows

def clear_required(session,payload,progress):
 """First clears using the authorized campaign outcome path and server checks."""
 if set(payload)-{'crystalLimit','maxBattles'}:raise ValueError('Unknown quest first-clear option')
 budget=payload.get('crystalLimit',0);maximum=payload.get('maxBattles',100)
 if type(budget)!=int or not 0<=budget<=100000 or type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Set valid quest first-clear limits')
 profile=account_snapshot(session);results=[];spent=battles=0;totals=RewardTotals();error=None;seen=set()
 for row in clear_plans(session._initial,profile):
  job_control.checkpoint()
  ids=row['nodeIds']-seen
  if not ids or battles>=maximum:continue
  seen.update(ids)
  options=[r for r in campaigns.options(session,profile) if r['id'] in ids]
  if not any(not r['reason'] for r in options):continue
  before=farming.balance(profile,2);emit('Quest campaign first clear: '+row['activity'])
  profile,receipt=campaigns.run(session,dict(crystalLimit=max(0,budget-spent),maxBattles=maximum-battles),progress,included=ids)
  spent+=max(0,before-farming.balance(profile,2),receipt.get('crystalsSpent',0));battles+=receipt.get('battlesStarted',0)
  previous=totals.receipts;totals.restore(receipt);totals.receipts+=previous
  results.extend(receipt.get('results',[]))
  if receipt.get('error') or spent>budget:
   error=receipt.get('error') or 'Quest first-clear spending exceeded the allowance; stopped for review';break
  after=counter(session._initial,profile,row)
  verified=after.get('claimed') or after.get('current',0)>=row['target']
  ratings={farming.mission_key(decode(first(decode(raw),1,b''))):first(decode(raw),2) for raw in session._initial.get(62,[])}
  complete=all(ratings.get(key)==7 for key in row['nodeIds'])
  if complete and not verified:
   reason='Required mission stars are saved but the quest counter did not advance; further attempts paused'
   results.append(dict(activity=row['activity'],questId=row['id'],status='blocked',reason=reason))
   emit(row['activity']+': '+reason,'warning')
  elif verified:
   results.append(dict(activity=row['activity'],questId=row['id'],status='progress verified',before=row['current'],current=after.get('current'),target=row['target']))
   emit(f"{row['activity']}: {row['current']} → {after.get('current',0)}/{row['target']} · quest first clear verified",'success')
  progress(dict(results=list(results),battlesStarted=battles,crystalsSpent=spent,running=True,**totals.snapshot()))
 return profile,dict(results=results,battlesStarted=battles,crystalsSpent=spent,crystalLimit=budget,error=error,running=False,**totals.snapshot())

def counted_scope(description,link):
 """Preserve the native navigation scope instead of substituting another mode."""
 match=COUNTED_BATTLES.fullmatch(description);hard_match=COUNTED_HARD_BATTLES.fullmatch(description);hard=bool(HARD_BATTLES.fullmatch(description));sim=SIM_BATTLE.fullmatch(description)
 if not match and not hard_match and not hard and not sim:return None
 if hard_match:
  label=hard_match[1];campaign=CAMPAIGNS.get(label.lower());difficulty=5
 elif match:
  label=match[1];campaign=CAMPAIGNS.get(label.lower());difficulty=5 if hard else None
 elif hard:
  label='Hard difficulty';campaign=None;difficulty=5
 else:
  # Generic SIM lessons still carry a native campaign link.  They are
  # allowed to choose an eligible cleared node only inside that linked scope;
  # without the link we refuse to spend energy on an arbitrary battle.
  label='SIM battle';campaign=None;difficulty=None
 scope=dict(label=label,campaign=campaign,difficulty=difficulty,map=None,node=None,mission=None,blocked=None)
 if not link:
  if campaign and not sim:return scope
  return dict(scope,blocked='No native campaign navigation scope is available for this quest')
 if link=='SHIP_PVE' and campaign=='C01SP':return scope
 parsed=urlsplit(link);query=parse_qs(parsed.query);values=query.get('element_id',[])
 if parsed.scheme or parsed.netloc or parsed.path!='CAMPAIGN' or set(query)!={'element_id'} or len(values)!=1:
  return dict(scope,blocked='Quest navigation is not a supported native campaign scope')
 parts=values[0].split(':')
 if not 1<=len(parts)<=5 or parts[0] not in CAMPAIGNS.values() or campaign and parts[0]!=campaign:
  return dict(scope,blocked='Quest navigation does not match the requested campaign type')
 scope['campaign']=parts[0]
 if len(parts)>1:
  if not re.fullmatch(r'M\d+',parts[1]):return dict(scope,blocked='Unrecognized native quest map')
  scope['map']=parts[1]
 if len(parts)>2:
  difficulty=DIFFICULTIES.get(parts[2])
  if difficulty not in (4,5) or hard and difficulty!=5 or hard_match and difficulty!=5:return dict(scope,blocked='Unrecognized or mismatched native quest difficulty')
  scope['difficulty']=difficulty
 if len(parts)>3:
  if not re.fullmatch(r'(?:N|SHP)\d+',parts[3]):return dict(scope,blocked='Unrecognized native quest node')
  scope['node']=parts[3]
 if len(parts)>4:
  if not re.fullmatch(r'Mi\d+',parts[4]):return dict(scope,blocked='Unrecognized native quest mission')
  scope['mission']=parts[4]
 return scope

def linked_node(description,link):
 match=NAMED_NODE.fullmatch(description.strip())
 if not match:return None
 parsed=urlsplit(link)
 if parsed.scheme or parsed.netloc or parsed.path!='CAMPAIGN':return None
 values=parse_qs(parsed.query).get('element_id',[])
 if len(values)!=1:return None
 parts=values[0].split(':')
 label=f'{int(match[2])}-{match[3].upper()}'
 allowed_difficulties=(5,) if match[4] else (4,5) if CAMPAIGNS[match[1].lower()]=='C01MB' else (4,)
 if len(parts)==4:
  campaign,map_id,difficulty,node=parts;difficulty_id=DIFFICULTIES.get(difficulty)
  # Early Journey links predate the grouped-node layout: N05 denotes 1-E,
  # whereas current definitions put 1-E at N01/Mi05. Resolve by the native
  # localized mission label, never by inventing a BattleStart identifier.
  letter=match[3].upper();ordinal=ord(letter)-ord('A')+1
  if campaign!=CAMPAIGNS[match[1].lower()] or map_id!=f'M{int(match[2]):02}' or node!=f'N{ordinal:02}' or difficulty_id not in allowed_difficulties:return None
  candidates=[key for key,m in farming.MISSIONS.items() if m['campaign']==campaign and m['map']==map_id and m['difficulty']==difficulty_id and objectives.localize(m['nameKey']).strip().upper()==label]
  return candidates[0] if len(candidates)==1 else None
 if len(parts)!=5:return None
 campaign,map_id,difficulty,node,mission=parts
 # Mod Battle 2-A..F links use HARD_DIFF in the current native catalogue.
 # Keep the exact native difficulty; never substitute a similarly named node.
 difficulty_id=DIFFICULTIES.get(difficulty)
 if campaign!=CAMPAIGNS[match[1].lower()] or map_id!=f'M{int(match[2]):02}' or difficulty_id not in allowed_difficulties:return None
 key=f'{campaign}:{map_id}:{node}:{difficulty_id}:{mission}'
 definition=farming.MISSIONS.get(key)
 return key if definition and objectives.localize(definition['nameKey']).strip().upper()==label else None

def plans(initial,profile):
 rows=[];available=None
 def sim_nodes():
  nonlocal available
  # Most accounts have only combat/upgrade quests left. Avoid decoding every
  # mission and cooldown unless an actual pending SIM quest needs that work.
  if available is None:available={n['id']:n for n in farming.nodes(initial,profile)}
  return available
 for parent in objectives.overview(initial,profile['serverTime']):
  if parent.get('claimed') or parent.get('ready') or parent.get('passGated') or parent.get('claimBlocked') or parent.get('shardRequirements'):continue
  tasks=parent.get('tasks') or [dict(parent,link=(objectives.DATA.get(parent['id'],{}).get('actionLinkDef') or {}).get('link',''))]
  for task in tasks:
   if task.get('claimed') or task.get('target',0)<=0 or task.get('current',0)>=task['target']:continue
   description=task.get('description','')
   scope=counted_scope(description,task.get('link',''))
   if scope is not None:
    options=[]
    if not scope['blocked']:
     for n in sim_nodes().values():
      m=farming.MISSIONS[n['id']]
      if n.get('blocked') or any(scope[key] is not None and m[key]!=scope[key] for key in ('campaign','difficulty','map','node','mission')):continue
      options.append(n)
    option=min(options,key=lambda n:(n['cost'],n['id']),default=None)
    rows.append(dict(parentId=parent['id'],id=task['id'],activity=description,nodeId=option['id'] if option else None,current=task.get('current',0),target=task['target'],batchable=True,blocked=scope['blocked'] or (None if option else f"No currently eligible three-star {scope['label']} Battle SIM node")))
    continue
   node=linked_node(description,task.get('link',''))
   if node is None:continue
   option=sim_nodes().get(node)
   rows.append(dict(parentId=parent['id'],id=task['id'],activity=task['description'],nodeId=node,current=task.get('current',0),target=task['target'],blocked=option.get('blocked') if option else 'The exact quest node is not currently eligible for SIM; it needs an unlocked three-star clear'))
 return rows

def counter(initial,profile,row):
 parent=next((q for q in objectives.overview(initial,profile['serverTime']) if q['id']==row['parentId']),{})
 return next((t for t in parent.get('tasks',[]) if t['id']==row['id']),{}) if parent.get('tasks') else parent

def run(session,payload,progress):
 if set(payload)-{'crystalLimit','maxSims','questId'}:raise ValueError('Unknown campaign quest option')
 budget=payload.get('crystalLimit',0);maximum=payload.get('maxSims',20)
 if type(budget)!=int or not 0<=budget<=100000 or type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Set a valid crystal limit and 1–100 quest simulations')
 quest_id=payload.get('questId')
 if quest_id is not None and (not isinstance(quest_id,str) or not 1<=len(quest_id)<=300):raise ValueError('Choose a valid campaign quest')
 profile=account_snapshot(session);results=[];spent=sims=0;error=None;totals=RewardTotals();seen=set();verified_sim=set()
 paused=getattr(session,'_quest_mission_sim_paused',set());session._quest_mission_sim_paused=paused
 for _ in range(maximum):
  if sims>=maximum:break
  job_control.checkpoint()
  candidates=plans(session._initial,profile)
  if quest_id is not None:candidates=[r for r in candidates if quest_id in (r['id'],r['parentId'])]
  row=next((r for r in candidates if r['id'] not in seen and not r['blocked'] and (r['id'],r['nodeId'],r['current']) not in paused),None)
  if row is None:
   for r in candidates:
    if r['id'] in seen:continue
    reason=r['blocked'] or 'A previous SIM did not advance this quest; an actual battle is required'
    results.append(dict(activity=r['activity'],questId=r['id'],nodeId=r['nodeId'],status='blocked',reason=reason))
   break
  before=farming.balance(profile,2);seen.add(row['id'])
  emit('Exact campaign quest: '+row['activity'])
  # Prove that this exact quest/node counts with one SIM first. Only then
  # batch simple counted battles; ability/squad/first-clear rules never enter
  # this parser. Keep one shared SIM ceiling across all quest batches.
  key=(row['id'],row['nodeId']);count=min(20,maximum-sims,row['target']-row['current']) if row.get('batchable') and key in verified_sim else 1
  profile,receipt=farming.run(session,dict(nodeId=row['nodeId'],maxSims=count,crystalLimit=max(0,budget-spent)),progress,enrich_result=False)
  spent+=max(0,before-farming.balance(profile,2),receipt.get('spent',0));sims+=receipt.get('sims',0)
  previous=totals.receipts;totals.restore(receipt);totals.receipts+=previous
  if receipt.get('error') or spent>budget:
   error='Exact campaign quest could not be confirmed: '+receipt['error'] if receipt.get('error') else 'Observed crystal spending exceeded the quest allowance; stopped for review'
   results.append(dict(activity=row['activity'],questId=row['id'],status='unverified',reason=error));break
  after=counter(session._initial,profile,row)
  advanced=after.get('current',0)>row['current'] or after.get('claimed',False)
  if advanced:
   results.append(dict(activity=row['activity'],questId=row['id'],nodeId=row['nodeId'],status='progress verified',before=row['current'],current=after.get('current'),target=after.get('target'),sims=receipt.get('sims',0)))
   emit(f"{row['activity']}: {row['current']} → {after.get('current',0)}/{after.get('target',0)} · exact-node quest progress verified",'success')
   expected=min(receipt.get('sims',0),row['target']-row['current']);observed=after.get('current',0)-row['current']
   if expected>0 and observed==expected:
    verified_sim.add(key);seen.discard(row['id'])
   else:
    paused.add((row['id'],row['nodeId'],after.get('current',0)))
    reason='SIM quest progress did not match the batch count; further repeats paused'
    results.append(dict(activity=row['activity'],questId=row['id'],status='blocked',reason=reason,expected=expected,observed=observed))
    emit(row['activity']+': '+reason,'warning')
  else:
   reason=receipt.get('reason') if not receipt.get('sims') else 'Exact-node SIM completed but the quest counter did not increase; an actual battle is required'
   results.append(dict(activity=row['activity'],questId=row['id'],nodeId=row['nodeId'],status='blocked',reason=reason))
   if receipt.get('sims'):paused.add((row['id'],row['nodeId'],row['current']))
   emit(row['activity']+': '+reason,'warning')
  progress(dict(results=list(results),sims=sims,crystalsSpent=spent,running=True,**totals.snapshot()))
 return finish_snapshot(session,profile),dict(results=results,sims=sims,crystalsSpent=spent,crystalLimit=budget,error=error,running=False,**totals.snapshot())
