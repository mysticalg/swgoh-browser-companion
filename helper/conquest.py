import refill_policy,credit_policy
"""Conquest entry and forward progression using installed map connections and fresh status."""
import gzip,json,re
from functools import lru_cache
from pathlib import Path
from protocol import decode,first,text,field,RpcError,ALLOWED_METHODS
from free_rewards import active,seconds,numbers,action
from inbox import localize
from events import event_squad,legacy_entry
from rewards import RewardTotals
from farming import refill_quote,balance
import energy_refills
from operation_log import emit
import conquest_feats
import conquest_routes
import conquest_combat,conquest_loadout
import conquest_stamina
with gzip.open(Path(__file__).with_name('conquest-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
with gzip.open(Path(__file__).with_name('conquest-paths.json.gz'),'rt',encoding='utf8') as f:PATHS=json.load(f)
with gzip.open(Path(__file__).with_name('conquest-feats.json.gz'),'rt',encoding='utf8') as f:FEATS=json.load(f)
ALLOWED_METHODS.update({('ConquestRpc',method) for method in ('JoinConquest','GetConquestStatus','GetConquestDynamicPreview','SelectArtifact','SelectMerchantNode','ClaimImmediateReward','UpdateArtifact','UseConsumable')})
DIFFICULTY={8:'I_DIFF',9:'II_DIFF',10:'III_DIFF',11:'IV_DIFF',12:'V_DIFF',13:'VI_DIFF'}
TYPES={1:'Battle',2:'Data disk',3:'Merchant',4:'Start',5:'Boss',6:'Bonus battle'}

def status(initial):return decode(first(initial,71,b''))
def number(id):
 match=re.search(r'\d+',id);return int(match[0]) if match else -1
def compiled(definition,difficulty,sector,node=None):return f'CONQUEST:{definition}:{DIFFICULTY[difficulty]}:{sector}'+(':'+node if node else '')
def identifier(definition,difficulty,sector,node):return field(1,'CONQUEST')+field(2,definition)+field(3,sector)+field(4,difficulty)+field(5,node)

def node_progress(initial,sector,node):
 return max((first(decode(r),1,1) for r in status(initial).get(11,[]) if text(decode(r),3)==sector and text(decode(r),2)==node),default=1)

def progress_map(initial):
 rows={}
 for raw in status(initial).get(11,[]):
  p=decode(raw);key=(text(p,3),text(p,2));rows[key]=max(rows.get(key,1),first(p,1,1))
 return rows

def stars(progress):return min(3,max(0,progress-4))

def node_row(definition,difficulty,sector,meta,progress=1):
 mission=DATA['missions'].get(meta.get('conquestMissionId'),{});costs=mission.get('cost',[]);energy=None
 if len(costs)==1:
  cost=costs[0]
  if cost.get('type')==8 and cost.get('id')=='CONQUEST' and cost.get('minQuantity',0)>0 and cost.get('minQuantity')==cost.get('maxQuantity'):energy=cost['minQuantity']
 return dict(id=compiled(definition,difficulty,sector,meta['id']),sector=sector,node=meta['id'],type=meta['type'],style=meta.get('style',1),label=TYPES.get(meta['type'],'Unknown node'),energy=energy,requirement=meta.get('unlockRequirementId',''),stars=stars(progress),replay=progress>=4)

def feat_rows(initial):
 c=status(initial);definition=text(c,8);difficulty=first(c,7);event=text(c,6)
 if not event or difficulty not in DIFFICULTY:return []
 root=f'CONQUEST:{definition}:{DIFFICULTY[difficulty]}'
 d=DATA['definitions'].get(definition,{}).get('difficulties',{}).get(str(difficulty),{})
 bosses={compiled(definition,difficulty,s['id'],n['id']) for s in d.get('sectors',[]) for n in s['nodes'] if n['type']==5};rows={}
 for raw in initial.get(21,[]):
  p=decode(raw);id=text(p,1);scope=text(p,7);meta=FEATS.get(id,{})
  if not meta or text(p,6)!=event or not (scope==root or scope.startswith(root+':')):continue
  rewards=[r for r in meta.get('reward',[]) if r.get('type')==22]
  if not rewards or any(type(r.get('minQuantity'))!=int or r['minQuantity']<=0 or r['minQuantity']!=r.get('maxQuantity') for r in rewards):continue
  claimed=bool(first(p,4));target=first(p,3);current=first(p,2);ready=target>0 and current>=target and not claimed
  row=dict(id=id,name=localize(meta.get('nameKey',''),meta.get('name','')) or id,description=localize(meta.get('descKey',''),meta.get('description','')),scope=scope,kind='boss' if scope in bosses else 'global' if scope==root else 'sector' if len(scope.split(':'))==4 else 'node',keycards=sum(r['minQuantity'] for r in rewards),claimed=claimed,ready=ready,current=current,target=target)
  if id not in rows or (claimed,current)>(rows[id]['claimed'],rows[id]['current']):rows[id]=row
 return list(rows.values())

def feat_actions(initial):
 from quest_requirements import claim_block
 return [action('objective:'+r['id'],'Conquest bonus feats',r['name'],'ChallengeRpc','ClaimChallenge',field(1,r['id'])) for r in feat_rows(initial) if r['ready'] and FEATS[r['id']].get('claimType')==1 and not FEATS[r['id']].get('claimDisabled') and not claim_block(initial,FEATS[r['id']])]

def free_actions(initial):
 c=status(initial);definition=text(c,8);difficulty=first(c,7);d=DATA['definitions'].get(definition,{}).get('difficulties',{}).get(str(difficulty),{})
 combat={(s['id'],n['id']) for s in d.get('sectors',[]) for n in s['nodes'] if n['type'] in (1,5)}
 # Only claimed feats from this exact event instance/difficulty are credited.
 points=sum(stars(p) for key,p in progress_map(initial).items() if key in combat)+sum(r['keycards'] for r in feat_rows(initial) if r['claimed'])
 claimed=set(numbers(c.get(18,[])));rows=[]
 for reward in d.get('rewards',[]):
  rank=int(reward['rankStart'])
  if 0<rank<=points and rank not in claimed:rows.append(action('conquest:'+text(c,6)+':'+str(rank),'Conquest free rewards',f'Conquest reward at {rank} keycards','ConquestRpc','ClaimImmediateReward',field(2,rank)))
 return rows

@lru_cache(None)
def card_targets(definition,difficulty):
 metadata=DATA['definitions'].get(definition,{}).get('difficulties',{}).get(str(difficulty),{})
 battle=conquest_routes.battle_maximum(metadata.get('sectors',[]),PATHS);ids=metadata.get('featIds')
 bonus=0
 if ids is None:return battle,None,None
 for id in ids:
  rewards=[r for r in FEATS.get(id,{}).get('reward',[]) if r.get('type')==22]
  if not rewards or any(type(r.get('minQuantity'))!=int or r['minQuantity']<=0 or r['minQuantity']!=r.get('maxQuantity') for r in rewards):return battle,None,None
  bonus+=sum(r['minQuantity'] for r in rewards)
 return battle,bonus,max((r.get('rankStart',0) for r in metadata.get('rankRewards',[])),default=0) or None

def completion_metrics(initial):
 c=status(initial);definition=text(c,8);difficulty=first(c,7);metadata=DATA['definitions'].get(definition,{}).get('difficulties',{}).get(str(difficulty),{})
 sectors=metadata.get('sectors',[]);states=progress_map(initial);feats=feat_rows(initial)
 maximum_battle,maximum_bonus,crate=card_targets(definition,difficulty)
 maximum=maximum_battle+maximum_bonus if maximum_battle is not None and maximum_bonus is not None else None
 battle=sum(stars(states.get((s['id'],n['id']),1)) for s in sectors for n in s['nodes'] if n['type'] in (1,5))
 bonus=sum(f['keycards'] for f in feats if f['claimed']);expected=set(metadata.get('featIds',[]));observed={f['id'] for f in feats}
 finished=sum(any(n.get('finishSector') and states.get((s['id'],n['id']),1)>=4 for n in s['nodes']) for s in sectors)
 full=bool(maximum is not None and sectors and finished==len(sectors) and battle==maximum_battle and bonus==maximum_bonus and expected==observed and all(f['claimed'] for f in feats))
 return dict(maximumBattleKeycards=maximum_battle,maximumBonusKeycards=maximum_bonus,maximumKeycards=maximum,remainingKeycards=max(0,maximum-battle-bonus) if maximum is not None else None,completedSectors=finished,totalSectors=len(sectors),pathComplete=bool(sectors and finished==len(sectors)),fullKeycardsComplete=full,unobservedFeatIds=sorted(expected-observed),maxCrateThreshold=crate,maxCrateEarned=bool(crate and battle+bonus>=crate))

def overview(initial):
 c=status(initial);definition=text(c,8);difficulty=first(c,7);metadata=DATA['definitions'].get(definition,{}).get('difficulties',{}).get(str(difficulty),{})
 completed=progress_map(initial)
 sectors=sorted(metadata.get('sectors',[]),key=lambda s:number(s['id']));frontier=[];reason=None
 combat=[(s,n,completed.get((s['id'],n['id']),1)) for s in sectors for n in s['nodes'] if n['type'] in (1,5)]
 retries=[node_row(definition,difficulty,s['id'],n,p) for s,n,p in combat if 4<=p<7]
 retries.sort(key=lambda r:(number(r['sector']),number(r['node']),r['node']))
 feats=feat_rows(initial);bonus=sum(r['keycards'] for r in feats if r['claimed']);boss_bonus=sum(r['keycards'] for r in feats if r['claimed'] and r['kind']=='boss')
 current=next((s for s in reversed(sectors) if any(sec==s['id'] and progress>=4 for (sec,node),progress in completed.items())),None)
 # Selecting the sector's final disk unlocks the next map. Its Start marker
 # need not be included in that disk receipt; don't require an invented saved
 # marker or an intermediate whole-account download to follow its native links.
 if current and any(n.get('finishSector') and completed.get((current['id'],n['id']),1)>=4 for n in current['nodes']):
  index=sectors.index(current)
  if index+1<len(sectors):current=sectors[index+1]
 if current:
  graph=PATHS.get(current.get('prefab'));known={n['id']:n for n in current['nodes']};done={node for (sec,node),p in completed.items() if sec==current['id'] and p>=4}
  if graph is None:reason='This map layout is not supported yet'
  else:
   column=max(map(number,done),default=0);latest={n for n in done if number(n)==column} if done else {'N0A'}
   reachable={n for previous in latest for n in graph.get(previous,{}).get('next',[])}
   excluded={n for previous in done for n in graph.get(previous,{}).get('exclude',[])}
   for node in sorted(reachable):
    meta=known.get(node)
    if not meta or node in done or node in excluded or set(graph.get(node,{}).get('exclude',[]))&done:continue
    frontier.append(node_row(definition,difficulty,current['id'],meta))
   route=conquest_routes.route(current,graph,done)
   if route and route[1]:frontier.sort(key=lambda n:n['node']!=route[1][0])
   if not frontier:reason='All sectors finished; any remaining keycards require feats' if completion_metrics(initial)['pathComplete'] else 'No forward node is available in the supported map layout'
 return dict(joined=bool(text(c,6)),event=text(c,6),definition=definition,difficulty=difficulty,difficultyName={8:'Easy',9:'Normal',10:'Hard'}.get(difficulty,''),completedBattles=sum(p>=4 and n not in ('N0A',) and next((x.get('type') for s in sectors if s['id']==sec for x in s['nodes'] if x['id']==n),0) in (1,5,6) for (sec,n),p in completed.items()),completedNodes=sum(p>=4 for p in completed.values()),disks=len(c.get(9,[]))+len(c.get(10,[])),frontier=frontier,retries=retries,threeStarBattles=sum(p==7 for s,n,p in combat),keycardBattles=sum(p>=4 for s,n,p in combat),battleKeycards=sum(stars(p) for s,n,p in combat),bonusKeycards=bonus,bossBonusKeycards=boss_bonus,totalKeycards=sum(stars(p) for s,n,p in combat)+bonus,pendingBonusKeycards=sum(r['keycards'] for r in feats if r['ready']),feats=feats,missingBattleKeycards=sum(3-stars(p) for s,n,p in combat if p>=4),reason=reason,**completion_metrics(initial))

def entry_options(session,profile):
 events=session.rpc('BattleRpc','GetEvents');player=decode(first(session._initial,2,b''));rows=[]
 for raw in events.get(1,[]):
  event=decode(raw);definition=text(event,37) or text(event,1);metadata=DATA['definitions'].get(definition)
  if not metadata:continue
  for raw_instance in event.get(10,[]):
   instance=decode(raw_instance)
   if not active(first(instance,2),first(instance,3),profile['serverTime']):continue
   difficulties=[];lowest=min(map(int,metadata['difficulties']))
   for id,d in sorted(metadata['difficulties'].items(),key=lambda x:int(x[0])):
    id=int(id);gp=profile.get('highestGalacticPower',0);unlocked=id==lowest or id<=max(first(player,47),first(player,48)+1)
    reason='Requires player level 85' if profile.get('level',85)<85 else 'Complete the previous difficulty first' if not unlocked else f"Requires {d['minGp']:,} GP" if gp<d['minGp'] else 'Locked by the game' if first(event,12)!=2 else None
    difficulties.append(dict(id=id,name=localize(d['name']),minGp=d['minGp'],recommendedGp=d['recommendedGp'],available=reason is None,reason=reason))
   rows.append(dict(event=text(event,1)+':'+text(instance,1),definition=definition,endsAt=seconds(first(instance,3)),difficulties=difficulties))
 return rows

def smart_availability(session,profile):
 """Return whether Smart Complete may enter the currently active Conquest."""
 if profile.get('level',85)<85:return dict(available=False,reason='Conquest requires player level 85; skipped until this account is eligible')
 selected=overview(session._initial)
 try:entries=entry_options(session,profile)
 except RpcError as failure:
  # Code 5 is the game's current response when the Conquest activity is not
  # enabled. Treat it as a normal unavailable window, not a failed run.
  if failure.code==5:return dict(available=False,reason='Conquest is not open (server code 5); skipped until the next event')
  raise
 eligible=[entry for entry in entries if any(d['available'] for d in entry['difficulties'])]
 if selected['event']:
  current=next((entry for entry in eligible if entry['event']==selected['event']),None)
  if current:
   session._conquest_window=dict(event=current['event'],difficulty=selected['difficulty'],endsAt=current.get('endsAt'))
   return dict(available=True,event=current['event'],reason=None)
  return dict(available=False,reason='The selected Conquest is not currently active; skipped until it reopens')
 if eligible:return dict(available=True,event=eligible[0]['event'],reason=None)
 return dict(available=False,reason='No active Conquest event is available; skipped until one opens')

def refresh_previews(session,quote):
 for sector in sorted({r['sector'] for r in quote['frontier']}):
  rows=[r for r in quote['frontier'] if r['sector']==sector]
  session.rpc('ConquestRpc','GetConquestDynamicPreview',field(1,compiled(quote['definition'],quote['difficulty'],sector))+b''.join(field(2,r['node']) for r in rows))
 previews=getattr(session,'_conquest_previews',{})
 for row in quote['frontier']:
  node=previews.get(row['id'],{})
  row['choices']=[dict(index=i,id=text(decode(raw),1),name=text(decode(raw),1).removeprefix('artifact_').replace('_',' ')) for i,raw in enumerate(node.get(4,[]))]
 return quote

def squad(session,quote,row,extra_rules=()):
 d=DATA['definitions'][quote['definition']]['difficulties'][str(quote['difficulty'])]
 node=next(n for sector in d['sectors'] if sector['id']==row['sector'] for n in sector['nodes'] if n['id']==row['node'])
 battle=DATA['missions'].get(node.get('conquestMissionId'),{}).get('battle',{})
 if not battle:return None
 # Exhausted characters cannot be submitted again. Stamina costs are server enforced.
 initial=dict(session._initial);inventory=decode(first(initial,5,b''));now=getattr(session,'server_time',None)
 if now is None:now=getattr(session,'profile',{}).get('serverTime')
 stamina=conquest_stamina.current(initial,now)
 units=[raw for raw in inventory.get(1,[]) if stamina.get(text(decode(raw),1),stamina.get(text(decode(raw),2).split(':')[0],100))>=10]
 initial[5]=[b''.join(field(k,v) for k,values in inventory.items() for v in (units if k==1 else values))]
 rules=conquest_feats.merge_rules([battle.get('entryCategoryAllowed',{}),*extra_rules])
 return event_squad(initial,legacy_entry(initial,dict(combat=battle.get('combatType'),requirements=rules)),58) if rules is not None else None

def feat_team(session,profile,quote,row):
 selected=[];rules=[];team=None
 feats=[f for f in quote.get('feats',[]) if not f['claimed'] and not f['ready'] and conquest_feats.applies(f,row) and not conquest_feats.paused(session,quote,f,profile['serverTime'])]
 # Let repeated effect objectives accumulate during forward clears instead
 # of reserving every slot for a faction-win feat that can be replayed later.
 def priority(f):
  strategy=conquest_feats.condition(f)
  return (0 if f['kind'] in ('boss','node') else 1 if strategy['kind'] in ('effect-criteria','disk-assists','consumable-battle') else 2 if f['kind']=='sector' else 3,-f['keycards'],f['id'])
 for feat in sorted(feats,key=priority):
  strategy=conquest_feats.condition(feat)
  if strategy['reason'] or not conquest_loadout.plan(session._initial,strategy)['ready']:continue
  for additions in conquest_combat.rule_options(session._initial,strategy,victims=conquest_combat.blind.preview(session,row)):
   trial=squad(session,quote,row,extra_rules=rules+additions)
   if trial:team=trial;rules+=additions;selected.append(feat);break
 return (team if selected else squad(session,quote,row)),selected

def feat_plan(session,profile,quote):
 if not quote['joined']:return []
 d=DATA['definitions'].get(quote['definition'],{}).get('difficulties',{}).get(str(quote['difficulty']),{});states=progress_map(session._initial)
 cleared=[node_row(quote['definition'],quote['difficulty'],s['id'],n,states.get((s['id'],n['id']),1)) for s in d.get('sectors',[]) for n in s['nodes'] if n['type'] in (1,5,6) and states.get((s['id'],n['id']),1)>=4]
 plans=[]
 for feat in quote.get('feats',[]):
  if feat['claimed']:continue
  strategy=conquest_feats.condition(feat);reason=None;candidate=None
  if feat['ready']:
   from quest_requirements import claim_block
   reason='Claim disabled by the game' if FEATS.get(feat['id'],{}).get('claimDisabled') else claim_block(session._initial,FEATS.get(feat['id'],{})) or 'Earned; waiting for a confirmed claim'
  elif strategy['reason']:reason=strategy['reason']
  elif not (item_plan:=conquest_loadout.plan(session._initial,strategy))['ready']:reason=item_plan['reason']
  elif conquest_feats.paused(session,quote,feat,profile['serverTime']):reason='No feat progress was confirmed on the last attempt; automatic retries paused until progress changes or the next 15-minute server-time window'
  else:
   nodes=sorted([n for n in cleared if conquest_feats.applies(feat,n)],key=lambda n:(n['energy'] or 10**9,number(n['sector']),number(n['node']),n['node']))
   eligible=[n for n in nodes if not n['requirement'] and n['energy'] is not None]
   options=list(conquest_combat.rule_options(session._initial,strategy)) if not conquest_combat.blind.applies(strategy) else conquest_combat.providers(session._initial,strategy)
   candidate=next((n for n in eligible if any(squad(session,quote,n,extra_rules=rules) for rules in conquest_combat.rule_options(session._initial,strategy,victims=conquest_combat.blind.preview(session,n)))),None)
   if not nodes:reason='No matching boss/sector battle has been cleared yet'
   elif not eligible:reason='Matching battle has unsupported entry requirements or energy cost'
   elif not options:reason='The required character ability is missing or locked at its current tier'
   elif not candidate:
    reason=('No current owned Blind grant matches the native enemy previews; a qualifying enemy matchup or ability rank is required' if conquest_combat.blind.applies(strategy) else 'Required owned squad is unavailable with current stamina and entry restrictions')
   if not candidate and conquest_combat.blind.applies(strategy):
    required=conquest_combat.blind.preparation_quote(session,profile,quote,feat,balance(profile,1),requirements_only=True)
    if required:
     reason=f"Blind ability preparation: {required['name']} · {required['ability']} rank {required['rank']} · {required['credits']:,} credits"
     if required['creditsShortfall']:reason+=f" ({balance(profile,1):,} available; {required['creditsShortfall']:,} more needed)"
     if required['missingMaterials']:reason+='; missing owned ability materials'
  plans.append(dict(id=feat['id'],description=feat['description'],kind=feat['kind'],keycards=feat['keycards'],current=feat['current'],target=feat['target'],strategy=strategy['kind'],available=candidate is not None,reason=reason,node=candidate))
 return plans

def feat_replays(session,profile,quote,plans):
 out={}
 for plan in plans:
  if not plan['available']:continue
  row=plan['node'];out.setdefault(row['id'],dict(row,featReplay=True,featKind=plan['kind']))
  if plan['kind'] in ('boss','node'):out[row['id']]['featKind']=plan['kind']
 return sorted(out.values(),key=lambda n:(0 if n['featKind'] in ('boss','node') else 1,n['energy'],number(n['sector']),number(n['node']),n['node']))

def claim_rewards(session,profile,results,totals,progress):
 # Only claims independently ready in this snapshot enter a bounded batch.
 # Replan after verification so newly earned milestones wait for fresh state.
 seen=set()
 while len(seen)<512:
  claims=list({a['key']:a for a in feat_actions(session._initial)+free_actions(session._initial) if a['key'] not in seen}.values())[:min(20,512-len(seen))]
  if not claims:return profile,None
  before=status(session._initial);context=(text(before,6),text(before,8),first(before,7))
  before_feats={r['id']:r for r in feat_rows(session._initial)};attempted=[];error=None
  for claim in claims:
   seen.add(claim['key']);attempted.append(claim)
   try:
    emit('Conquest: claiming '+claim['title'])
    response=session.rpc(claim['service'],claim['method'],claim['payload'])
    if not isinstance(response,dict):raise ValueError('Missing claim response')
    totals.receive(response)
   except RpcError as failure:
    error=f'Conquest reward rejected by the server (code {failure.code})';break
   except Exception:
    error='Conquest reward could not be confirmed; stopped without retrying';break
  # Even an interrupted/missing response can have applied. Read once, never
  # resend, and require each saved flag in the same event/difficulty.
  saved_feats={};saved_ranks=set();same_context=False
  try:
   profile=session.account();fresh=status(session._initial)
   same_context=context==(text(fresh,6),text(fresh,8),first(fresh,7))
   saved_feats={(r['id'],r['scope']):r for r in feat_rows(session._initial)}
   saved_ranks=set(numbers(fresh.get(18,[])))
  except Exception:
   error=error or 'Conquest reward batch could not be confirmed; stopped without retrying'
  for claim in attempted:
   request=decode(claim['payload']);feat=before_feats.get(text(request,1)) if claim['service']=='ChallengeRpc' else None
   saved=saved_feats.get((feat['id'],feat['scope']),{}) if feat else {}
   verified=same_context and (bool(saved.get('claimed')) if claim['service']=='ChallengeRpc' else first(request,2) in saved_ranks)
   # A shared account delta must not be assigned to every claim in the batch.
   gain=feat['keycards'] if verified and feat and not feat['claimed'] else 0
   results.append(dict(activity=claim['title'],status='claimed' if verified else 'unverified',bonusKeycardsGained=gain))
   emit(claim['title']+(': claimed'+(f' · +{gain} bonus keycards' if gain else '') if verified else ': claim not confirmed'),'success' if verified else 'warning')
   if not verified:error=error or 'Conquest reward could not be confirmed'
  progress(dict(current='Claiming earned Conquest keycards and milestones',results=list(results),running=True,**totals.snapshot()))
  if error:return profile,error
 return profile,'More earned Conquest rewards remain after the claim safety limit' if feat_actions(session._initial)+free_actions(session._initial) else None

def inspect_feat(session,profile,identity):
 """Read-only owned party/graph audit; never enter or finish a battle."""
 import base64,hashlib,json,runtime_config
 from smart_snapshot import encode
 quote=overview(session._initial)
 matches=[f for f in quote.get('feats',[]) if f['id']==identity]
 if len(matches)!=1:raise ValueError('Choose one currently saved Conquest feat')
 feat=matches[0];strategy=conquest_feats.condition(feat)
 conquest_combat.blind.refresh(session,profile,quote)
 plan=next((p for p in feat_plan(session,profile,quote) if p['id']==identity),None)
 node=(plan or {}).get('node');team,selected=feat_team(session,profile,quote,node) if node else (None,[])
 inventory=decode(first(session._initial,5,b''));clean=[]
 for raw in inventory.get(1,[]):
  unit=decode(raw);clean.append(encode({tag:unit[tag] for tag in (1,2,8,9,16,19,22) if tag in unit}))
 providers=conquest_combat.providers(session._initial,strategy)
 preparation=conquest_combat.blind.preparation_quote(session,profile,quote,feat,balance(profile,1))
 audit=dict(schema=1,kind='read-only-conquest-feat',profile={k:profile.get(k) for k in ('name','allyCode','level','serverTime','currencies')},
  feat=feat,strategy=strategy,plan=plan,selectedFeats=[f['id'] for f in selected],providers=providers,
  inventory=base64.b64encode(b''.join(field(1,raw) for raw in clean)+b''.join(field(5,raw) for raw in inventory.get(5,[]))).decode(),preparation=preparation,
  conquest=base64.b64encode(first(session._initial,71,b'')).decode(),squad=base64.b64encode(team or b'').decode())
 audit['enemyPreviews']={key:base64.b64encode(encode(getattr(session,'_conquest_previews',{}).get(key,{}))).decode() for key in getattr(session,'_conquest_feat_enemies',{})}
 folder=runtime_config.data_directory()/'conquest-feat-audits';folder.mkdir(parents=True,exist_ok=True)
 key=hashlib.sha256((str(profile.get('allyCode'))+':'+identity).encode()).hexdigest()
 path=folder/(key+'.json');temp=path.with_suffix('.tmp');temp.write_text(json.dumps(audit,indent=2),encoding='utf8');temp.replace(path)
 return profile,dict(results=[],error=None,running=False,readOnly=True,featId=identity,captureFile=str(path),
  providers=[dict(unit=p['unit'],ability=p['ability'],kind=p['kind']) for p in providers],plan=plan,preparation=preparation,crystalsSpent=0)

def execute(session,payload,progress,mode):
 profile=session.account();results=[];totals=RewardTotals();error=None;spent=0;refills=0;budget=0;stop_reason=None;preparation_spent=0;preparation_failure={}
 report=progress
 def progress(value):report(dict(value,crystalsSpent=spent,crystalLimit=budget,refills=refills))
 if mode=='join':
  if set(payload)!={'event','difficulty'} or type(payload['difficulty'])!=int:raise ValueError('Choose an event and difficulty')
  if overview(session._initial)['joined']:raise ValueError('This account has already selected a Conquest difficulty')
  entry=next((e for e in entry_options(session,profile) if e['event']==payload['event']),None)
  choice=next((d for d in entry['difficulties'] if d['id']==payload['difficulty'] and d['available']),None) if entry else None
  if not choice:raise ValueError('This Conquest difficulty is unavailable')
  session.rpc('ConquestRpc','JoinConquest',field(1,choice['id'])+field(2,entry['event']));profile=session.account();q=overview(session._initial)
  verified=q['event']==entry['event'] and q['difficulty']==choice['id'];results.append(dict(activity='Join Conquest',status='completed' if verified else 'unverified'))
  if not verified:error='Conquest entry could not be confirmed'
 elif mode=='scan' and payload:
  if set(payload)!={'diagnoseFeatId'} or not isinstance(payload['diagnoseFeatId'],str):raise ValueError('Choose one currently saved Conquest feat')
  return inspect_feat(session,profile,payload['diagnoseFeatId'])
 elif mode in ('scan','claim'):
  if payload:raise ValueError('Scan does not accept options')
 elif mode in ('step','run'):
  if set(payload)-{'nodeId','choice','maxBattles','crystalLimit','autoPrepareFeats','autoFundCredits','prepareCreditLimit','featId'}:raise ValueError('Unknown Conquest option')
  auto_prepare=payload.get('autoPrepareFeats',False);prepare_limit=payload.get('prepareCreditLimit',0);focus=payload.get('featId')
  auto_fund=payload.get('autoFundCredits',False);credit_policy.validate(prepare_limit,1)
  if type(auto_prepare)!=bool or type(auto_fund)!=bool or focus is not None and not isinstance(focus,str):raise ValueError('Choose valid Conquest feat preparation options')
  budget=refill_policy.limit(payload.get('crystalLimit',refill_policy.AUTO))
  maximum=payload.get('maxBattles',1 if mode=='step' else 500)
  if type(maximum)!=int or not 1<=maximum<=500:raise ValueError('Choose 1–500 battles')
  if mode=='run' and not overview(session._initial)['joined']:
   entries=entry_options(session,profile)
   options=[(d['id'],e,d) for e in entries for d in e['difficulties'] if d['id'] in (8,9,10) and d['available']]
   if not options:raise ValueError('No active unlocked Conquest difficulty is available to join')
   _,entry,choice=max(options,key=lambda r:r[0])
   session.rpc('ConquestRpc','JoinConquest',field(1,choice['id'])+field(2,entry['event']));profile=session.account();joined=overview(session._initial)
   if joined['event']!=entry['event'] or joined['difficulty']!=choice['id']:raise RuntimeError('Conquest event/difficulty entry could not be confirmed; stopped without retrying')
   results.append(dict(activity='Join '+choice['name']+' Conquest',status='completed'))
  battles=0
  for _ in range(2000):
   if battles>=maximum:break
   profile,claim_error=claim_rewards(session,profile,results,totals,progress)
   if claim_error:error=claim_error;break
   q=overview(session._initial)
   if not q['joined']:raise ValueError('Join Conquest first')
   if focus is not None:
    selected=[f for f in q.get('feats',[]) if f['id']==focus]
    if len(selected)!=1:raise ValueError('Choose one currently saved Conquest feat')
    if selected[0]['claimed']:break
    q=dict(q,feats=selected)
   conquest_combat.blind.refresh(session,profile,q)
   plans=feat_plan(session,profile,q);jobs=feat_replays(session,profile,q,plans)
   if auto_prepare:
    profile,prepared=conquest_combat.blind.prepare(session,profile,credit_policy.after_spending(prepare_limit,preparation_spent),progress,quote=q,fund_credits=auto_fund)
    results.extend(prepared['results']);preparation_spent+=prepared['creditsSpent'];spent+=prepared['crystalsSpent']
    prior_receipts=totals.receipts;totals.restore(prepared);totals.receipts+=prior_receipts
    if prepared.get('error'):error=prepared['error'];preparation_failure={k:prepared[k] for k in ('reconciliationNeeded','spendingUncertain') if k in prepared};break
    if prepared['results']:
     q=overview(session._initial)
     if focus is not None:q=dict(q,feats=[f for f in q['feats'] if f['id']==focus])
     plans=feat_plan(session,profile,q);jobs=feat_replays(session,profile,q,plans)
   candidates=jobs if focus is not None else q.get('retries',[])+[r for r in jobs if r['featKind'] in ('boss','node')]+q['frontier']+[r for r in jobs if r['featKind'] not in ('boss','node')]
   row=next((r for r in candidates if r['id']==payload.get('nodeId')),None) if mode=='step' else next(iter(candidates),None)
   if not row:break
   if row['requirement']:error='This node has an entry requirement that is not supported yet';break
   before=q['completedNodes'];prior=node_progress(session._initial,row['sector'],row['node']);activity=row['sector']+' '+row['node'];target=3 if row['type'] in (1,5) else None
   progress(dict(results=list(results),current=activity+(' · target 3/3 battle keycards' if target else ''),crystalsSpent=spent,crystalLimit=budget,refills=refills,running=True,**totals.snapshot()))
   try:
    if row['type'] in (1,5,6):
     if battles>=maximum:break
     energy=next((e['current'] for e in profile.get('energy',[]) if e['type']==7),0)
     team,selected_feats=feat_team(session,profile,q,row)
     if not team:error='No eligible squad with sufficient stamina';break
     if row['energy'] is None:error='The Conquest energy cost is not supported';break
     if energy<row['energy']:
      quote=refill_quote(session._initial,7,profile['serverTime'])
      if not quote or not refill_policy.within(budget,spent,quote['price']) or quote['price']>balance(profile,2):
       error='Not enough available Conquest energy';stop_reason=energy_refills.reason(7,'No verified Conquest refill is available.') if not quote else f"Next refill costs {quote['price']} crystals; "+('only verified daily 50-crystal refills are enabled.' if budget==refill_policy.AUTO else f"{max(0,budget-spent)} remain in this run's limit.");break
      before_crystals=balance(profile,2);account=profile.get('allyCode')
      profile,source=energy_refills.confirmed_purchase(session,profile,7,quote);debit=before_crystals-balance(profile,2);spent+=max(0,debit);refills+=1
      if account and str(profile.get('allyCode'))!=str(account):error='Account identity changed after the Conquest refill; stopped without retrying';break
      after_energy=next((e['current'] for e in profile.get('energy',[]) if e['type']==7),0)
      if debit!=quote['price'] or after_energy<=energy:error='Conquest refill cost or energy did not match the quote; stopped without retrying';break
      results.append(dict(activity='Conquest energy refill',status='purchased',crystals=debit,confirmationSource=source))
     from battles import enter_and_report_win
     if selected_feats:
      emit(activity+' · targeting bonus feats: '+'; '.join(f['description'] for f in selected_feats))
      progress(dict(results=list(results),current=activity+' · bonus feats: '+'; '.join(f['description'] for f in selected_feats),crystalsSpent=spent,crystalLimit=budget,refills=refills,running=True,**totals.snapshot()))
     event,instance=q['event'].split(':',1)
     start=field(1,identifier(q['definition'],q['difficulty'],row['sector'],row['node']))+field(4,team)+field(5,event)+field(6,instance)+field(7,10)
     strategies=[conquest_feats.condition(f) for f in selected_feats]
     profile=conquest_loadout.prepare(session,profile,strategies,results)
     active_consumables=bool(status(session._initial).get(13));criteria_evidence=[]
     def build_criteria(packet):
      value,evidence=conquest_combat.criteria(session._initial,team,selected_feats,row,packet)
      criteria_evidence.extend(evidence);return value
     use_criteria=any(s['kind'] in ('effect-criteria','disk-assists','challenge-path','mixed-survive','unit-survive','consumable-battle') for s in strategies)
     survivor_states=conquest_combat.reported_survivors(session._initial,team) if any(s['kind'] in ('unit-survive','mixed-survive') for s in strategies) else ()
     if survivor_states:criteria_evidence.append(dict(kind='owned-party-survivors',unitIds=[text(decode(raw),1) for raw in survivor_states],qualification='Exact owned party in the client-reported three-star result; not simulated combat'))
     profile,response=enter_and_report_win(session,start,10,stars=3,**({'criteria':build_criteria} if use_criteria else {}),**({'player_states':survivor_states} if survivor_states else {}));totals.receive(response);battles+=1
     if active_consumables:profile=conquest_loadout.refresh(session)
    elif row['type']==2:
     refresh_previews(session,q);row=next(r for r in q['frontier'] if r['id']==row['id']);choices=row.get('choices',[])
     needs_voice=any(conquest_feats.condition(f)['kind']=='disk-assists' and not f['claimed'] for f in q.get('feats',[]))
     index=payload.get('choice',next((c['index'] for c in choices if needs_voice and c['id']==conquest_combat.VOICE),0))
     if type(index)!=int or not any(c['index']==index for c in choices):error='No verified data-disk choice is available';break
     session.rpc('ConquestRpc','SelectArtifact',field(1,row['id'])+field(2,index));profile=session.account();activity+=' data disk'
    elif row['type']==3:
     session.rpc('ConquestRpc','SelectMerchantNode',field(1,row['id']));profile=session.account();activity+=' merchant visit'
    else:error='This node type is not supported yet';break
    after=node_progress(session._initial,row['sector'],row['node']);verified=after>=4;rating=stars(after);feat_changes=[]
    if row['type'] in (1,5,6) and selected_feats:
     fresh=overview(session._initial)
     if fresh['event']!=q['event'] or fresh['difficulty']!=q['difficulty']:error='Conquest event changed during the battle; stopped';break
     feat_changes=conquest_feats.advances(selected_feats,fresh.get('feats',[]))
     for feat in selected_feats:
      change=next((f for f in feat_changes if f['id']==feat['id']),None)
      if change:emit(feat['description']+(': reward claimed (server confirmed)' if change['claimed'] else f": {change['before']} → {change['current']} (server confirmed)"),'success')
      else:
       conquest_feats.pause(session,q,feat,profile['serverTime']);emit(feat['description']+': no saved feat progress; further automatic attempts paused','warning')
    no_feat_progress=verified and row.get('featReplay') and not feat_changes and after<=prior
    results.append(dict(activity=activity,status='no feat progress' if no_feat_progress else 'completed' if verified and (target is None or rating==target) else 'partial' if verified else 'unverified',sector=row['sector'],node=row['node'],stars=rating if row['type'] in (1,5,6) else None,targetStars=target,keycardsGained=max(0,rating-stars(prior)) if target else 0,bonusKeycardsGained=max(0,overview(session._initial).get('bonusKeycards',0)-q.get('bonusKeycards',0)),featProgress=feat_changes,criteriaEvidence=criteria_evidence if row['type'] in (1,5,6) else [],mechanicsEvidence='server-persisted rating/counters after client outcome submission' if row['type'] in (1,5,6) else None))
    if no_feat_progress:
     if mode=='step':break
     continue
    if not verified or (after<=prior and overview(session._initial)['completedNodes']<=before and not feat_changes):error='Node progress was not confirmed; stopped without retrying';break
    if target and rating<target:error=f'Only {rating}/3 battle keycards were confirmed; stopped without repeating the battle';break
   except RpcError as failure:error=f'Conquest request rejected by the server (code {failure.code})';break
   except Exception:error='Conquest progress could not be confirmed; stopped without retrying';break
   progress(dict(results=list(results),crystalsSpent=spent,crystalLimit=budget,refills=refills,running=True,**totals.snapshot()))
   if mode=='step':break
 else:raise ValueError('Unknown Conquest activity')
 if mode in ('run','step','claim') and (not error or error=='Not enough available Conquest energy'):
  profile,claim_error=claim_rewards(session,profile,results,totals,progress)
  if claim_error:error=claim_error
 q=overview(session._initial)
 plans=feat_plan(session,profile,q);q['featPlan']=plans
 q['remainingBonusKeycards']=sum(f['keycards'] for f in q.get('feats',[]) if not f['claimed'])
 if mode in ('run','step') and plans:
  available=sum(p['available'] for p in plans);emit(f"Conquest bonus feats: {available} eligible squad plans · {len(plans)-available} waiting/blocked · {q['remainingBonusKeycards']} bonus keycards still unclaimed")
  results.extend(dict(activity=p['description'],status='bonus feat eligible' if p['available'] else 'bonus feat blocked',reason=p['reason'] or 'Matching cleared node and eligible squad; saved feat progress is checked after each attempt',keycards=p['keycards']) for p in plans)
 if q['joined']:
  try:q=refresh_previews(session,q)
  except Exception:error=error or 'The next-node preview could not be loaded. Scan before continuing.'
 entries=entry_options(session,profile) if not q['joined'] else []
 waiting_for='energy' if error=='Not enough available Conquest energy' else None
 if waiting_for:error=None
 if mode in ('run','step') and not error and not stop_reason and not q.get('fullKeycardsComplete'):
  stop_reason=(f"{q['totalKeycards']}/{q['maximumKeycards']} keycards confirmed; " if q.get('maximumKeycards') is not None else 'Full keycard total is not verified; ')+('battle limit reached; run again to resume.' if battles>=maximum else 'unfinished feats and route requirements are listed below.')
 return profile,dict(results=results,quote=q,entries=entries,complete=q.get('fullKeycardsComplete',False),waitingFor=waiting_for,crystalsSpent=spent,creditsSpent=preparation_spent,crystalLimit=budget,refills=refills,stopReason=stop_reason,running=False,error=error,**preparation_failure,**totals.snapshot())
