"""Per-tier Journey coverage; server state is not evidence of native turn mechanics."""
import gzip,json
from pathlib import Path
from protocol import decode,first,text,field,account_snapshot,finish_snapshot
import events
import journey_rules
import journey_state
import journey_stats
from activities import MISSIONS,mission_key
from free_rewards import active
from inbox import localize
from rewards import item_name
with gzip.open(Path(__file__).with_name('journey-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
TIERS={t['id'] for g in DATA['guides'] for t in g['tiers']}

def native_rules(tier):
 pending=[id for a in tier['handlers'] for id in a['effectRefs']];seen=set();rules=dict(resolution=[],healthLimits=[],buffPredicates=[],moveTriggers=[])
 while pending:
  id=pending.pop()
  if id in seen:continue
  seen.add(id);effect=DATA['effects'].get(id)
  if not effect:continue
  pending.extend(r['id'] for r in effect.get('effectReference',[]))
  if effect['type']==27:rules['resolution'].append(dict(id=id,parameters=effect.get('param',[])))
  if effect['type']==20:rules['healthLimits'].append(dict(id=id,parameters=effect.get('param',[]),targets=effect.get('target',[])))
  for target in effect.get('target',[]):
   tags=target.get('activeEffectTagCriteria',[])+target.get('requiredActiveEffectTagCriteria',[])
   if tags:rules['buffPredicates'].append(dict(id=id,tags=tags))
  triggers=[c for c in effect.get('triggerCondition',[]) if c['conditionType'] in (10,11,35,36,37)]
  if triggers:rules['moveTriggers'].append(dict(id=id,triggers=triggers))
 return rules

def instance_matches(instance,mission):
 parent=decode(first(instance,7,b''));parts=mission.split(':')
 return len(parts)==5 and (text(parent,1),text(parent,2),text(parent,3),first(parent,4))==(parts[0],parts[1],parts[2],int(parts[3]))

def gate(initial,id,states=None):
 if not id:return None
 definition=DATA['requirements'].get(id)
 if not definition:return 'Unknown native activation requirement: '+id
 if definition.get('evalType',1)!=1:return 'Unsupported native requirement evaluation: '+id
 if states is None:states={text(decode(r),1):decode(r) for r in initial.get(21,[])}
 for r in definition.get('requirementItem',[]):
  if r.get('negate') or r['type']!=105:return 'Unimplemented native requirement type: '+str(r['type'])
  state=states.get(r['id'],{})
  if not first(state,4):return 'Complete and claim prerequisite: '+r['id']
 return None

def coverage(initial,server_events,profile):
 states={mission_key(decode(first(decode(r),1,b''))):decode(r) for r in initial.get(62,[])}
 event_map={text(decode(r),1):decode(r) for r in server_events.get(1,[])};out=[]
 for g in DATA['guides']:
  event=event_map.get(g['event'],{});instances=[decode(r) for r in event.get(10,[]) if active(first(decode(r),2),first(decode(r),3),profile['serverTime'])]
  for t in g['tiers']:
   progress=first(states.get(t['id'],{}),2);mission=MISSIONS.get(t['id'],{});locks=[]
   if g['preview'] or not g['displayEnabled']:locks.append('Preview or disabled Journey entry')
   if not any(instance_matches(i,t['id']) for i in instances):locks.append('No active matching server event instance')
   if first(event,12)!=2:locks.append('Event not unlocked by server')
   if progress<3:locks.append('Tier not unlocked by server')
   for id in [g['activationRequirement']]+t['gates']:
    if id in t['gates'] and id not in DATA['requirements'] and progress>=3:continue # current server tier state verifies generated tier unlocks
    reason=gate(initial,id)
    if reason and reason not in locks:locks.append(reason)
   if mission:
    limit=events.entry_limit(initial,mission,profile['serverTime'])
    if limit:locks.append(limit['reason'])
   squad=events.event_squad(initial,t['entry'],first(event,14,4))
   if squad is None:locks.extend(events.squad_shortfalls(initial,t['entry']) or ['Squad eligibility cannot be verified'])
   costs=[];inventory=decode(first(initial,5,b''))
   for c in t['cost']:
    if c['type']==8:
     from activities import ENERGY_IDS
     kind=ENERGY_IDS.get(c['id']);owned=next((r['current'] for r in profile.get('energy',[]) if r['type']==kind),0)
    elif c['type']==7:owned=sum(first(decode(r),2) for r in inventory.get(5,[]) if text(decode(r),1)==c['id'])
    elif c['type']==3:
     from shop import currency_id
     kind=currency_id(c['id']);owned=next((r['quantity'] for r in profile.get('currencies',[]) if r['type']==kind),0)
    else:owned=None
    costs.append(dict(id=c['id'],type=c['type'],quantity=c['minQuantity'],owned=owned))
    if owned is None or c['minQuantity']!=c['maxQuantity']:locks.append('Entry cost cannot be verified: '+c['id'])
    elif owned<c['minQuantity']:locks.append(f"Entry resource {c['id']}: {owned}/{c['minQuantity']}")
   if t['conditionalCost']:locks.append('Conditional ticket/entry cost is not implemented')
   sim_ready=progress==7 and bool(mission.get('grind'))
   client_outcome=t['id'] in events.ENTRY and not t['conditionalCost'] and all(c['type']==8 for c in t['cost'])
   condition_ids=[a['id'] for a in t['handlers']]
   out.append(dict(guide=g['unit'],event=g['event'],name=g['name'],system=g['system'],tier=t['tier'],tierName=t['name'],mission=t['id'],conditions=dict(entryRules=t['entry'].get('requirements',[]),inheritedSources=t['inheritedSources'],stageCount=len(t['encounters']),handlers=t['handlers'],encounters=t['encounters']),implemented=['Native entry and squad planning','Owned-unit inheritance serialization','Server progress and reward receipt checks']+(['Native simulation'] if sim_ready else []),combatLogicImplemented=False,clientOutcomeSupported=client_outcome,accountLocks=locks,costs=costs,serverProgress=progress,serverCleared=progress>=4,simReady=sim_ready,automaticAction='Blocked by prerequisites' if locks else 'Native simulation available' if sim_ready else 'Tier already cleared' if progress>=4 else 'First clear with server verification available' if client_outcome else 'Entry method not yet supported',evidence='Fresh server tier/availability state; native combat mechanics unverified',handlerCount=len(condition_ids)))
 for row in out:
  tier=next(t for g in DATA['guides'] for t in g['tiers'] if t['id']==row['mission'])
  required={r['id'].split(':')[0]:r.get('slot',-1) for rule in tier['entry'].get('requirements',[]) for r in rule.get('mandatoryRosterUnit',[])}
  required.update({base:required.get(base,-1) for base in tier['inheritedSources']})
  row['requiredUnits']=[dict(base=base,name=item_name('character',base),slot=slot) for base,slot in required.items()]
  row['nativeRules']=native_rules(tier)
  row['ruleComponents']=[dict(id=h['id'],**journey_rules.handler_support(h,DATA['effects'])) for h in tier['handlers']]
  row['supportedRuleHandlers']=sum(r['supported'] for r in row['ruleComponents'])
 return out

def input_examples(session):
 examples={}
 for id,state in list(getattr(session,'_journey_native_inputs',{}).items())[-3:]:
  example=journey_state.example(state)
  example['currentStatPreview']=journey_stats.resolve(state,session._initial)
  example['currentStatPreview']['source']='Captured native input with current roster; preview only, no battle executed'
  from journey_combat import input_preview
  example['abilityComponentPreview']=input_preview(state,session._initial)
  examples[id]=example
 return examples

def scan(session,payload,progress):
 if payload:raise ValueError('Journey coverage scan takes no spending settings')
 profile=account_snapshot(session);server_events=session.rpc('BattleRpc','GetEvents');rows=coverage(session._initial,server_events,profile)
 return finish_snapshot(session,profile),dict(tiers=rows,guideCount=len(DATA['guides']),tierCount=len(rows),simReady=sum(r['simReady'] and not r['accountLocks'] for r in rows),firstClearReady=sum(r.get('clientOutcomeSupported',False) and not r['accountLocks'] and not r['serverCleared'] for r in rows),mechanicsImplemented=0,offlineRuleHandlers=sum(r['supportedRuleHandlers'] for r in rows),nativeDataVersion=DATA['version'],checkedAt=profile['serverTime'],entryProbes=getattr(session,'_journey_probes',{}),nativeInputExamples=input_examples(session),crystalsSpent=0,running=False,error=None,results=[])

def run_tiers(session,payload,progress):
 """Run eligible Journey first clears and SIMs with saved-progress checks."""
 maximum=payload.get('maxBattles',100);guide=payload.get('guide','')
 if set(payload)-{'maxBattles','guide'} or type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose 1-100 Journey tiers')
 if not isinstance(guide,str) or guide and guide not in {g['unit'] for g in DATA['guides']}:raise ValueError('Choose a supported Journey')
 selected={t['id'] for g in DATA['guides'] if not guide or g['unit']==guide for t in g['tiers']}
 profile,result,claims=events.run_events(session,progress,event_filter=lambda row:mission_key(decode(row['identifier'])) in selected,max_battles=maximum,authentic_only=False)
 result['rewardClaims']=claims;result['crystalsSpent']=0
 if not result.get('error'):
  import unlocks
  bases={g['unit'] for g in DATA['guides'] if not guide or g['unit']==guide}
  if unlocks.unlock_quote(session._initial,profile,bases)['count']:
   profile,activation=unlocks.unlock_available(session,progress,bases=bases)
   result['activation']=activation
   if activation.get('error'):result['error']=activation['error']
 return profile,result

def sim_cleared(session,payload,progress):
 maximum=payload.get('maxBattles',100)
 if set(payload)-{'maxBattles'} or type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose 1–100 cleared-tier simulations')
 profile,result,claims=events.run_events(session,progress,event_filter=lambda r:r['mode']=='sim' and mission_key(decode(r['identifier'])) in TIERS,max_battles=maximum,authentic_only=True)
 result['rewardClaims']=claims;return profile,result

def probe_entry(session,payload,progress):
 if set(payload)!={'mission'} or payload['mission'] not in TIERS:raise ValueError('Choose a catalogue Journey mission')
 profile=account_snapshot(session);server_events=session.rpc('BattleRpc','GetEvents');rows=coverage(session._initial,server_events,profile);row=next(r for r in rows if r['mission']==payload['mission'])
 if row['accountLocks'] or row['costs'] or MISSIONS.get(row['mission'],{}).get('cap'):return finish_snapshot(session,profile),dict(results=[dict(activity=row['name']+' '+row['tier'],status='blocked',reason='; '.join(row['accountLocks']) or 'Entry probe requires a zero-cost tier without a daily attempt cap')],error=None,running=False,crystalsSpent=0)
 entry=next(t['entry'] for g in DATA['guides'] for t in g['tiers'] if t['id']==row['mission'])
 event=next(decode(r) for r in server_events[1] if text(decode(r),1)==row['event']);instance=next(decode(r) for r in event.get(10,[]) if active(first(decode(r),2),first(decode(r),3),profile['serverTime']) and instance_matches(decode(r),row['mission']))
 identifier=next(first(decode(r),1) for r in session._initial[62] if mission_key(decode(first(decode(r),1)))==row['mission'])
 squad=events.event_squad(session._initial,entry,first(event,14,4));request=field(1,identifier)+field(5,row['event'])+field(6,text(instance,1))+field(7,1)
 if squad:request+=field(4,squad)
 from protocol import RpcError
 from battles import retreat_payload
 before=next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==2),0);before_currency={c['type']:c['quantity'] for c in profile.get('currencies',[])};before_energy={e['type']:e['current'] for e in profile.get('energy',[])}
 from traincraft import counts
 before_inventory=decode(first(session._initial,5,b''));before_materials=counts(before_inventory,5);before_gear=counts(before_inventory,10)
 error=None;data=None;evidence=dict(activity=row['name']+' '+row['tier'],mission=row['mission'],mechanicsVerified=False)
 try:
  response=session.rpc('BattleRpc','BattleStart',request);data=first(response,1,b'')
  if not data:raise RuntimeError('No native battle data returned')
  d=decode(data);evidence.update(status='entry accepted',nativeEncounters=[dict(id=text(decode(e),3),enemyDefinitions=[text(decode(c),2) for c in decode(first(decode(e),1,b'')).get(1,[])]) for e in d.get(4,[])],grantedAbilities=[text(decode(a),1) for a in d.get(12,[])])
 except RpcError as failure:evidence.update(status='server-declined',reason=f'Battle entry server code {failure.code}')
 except Exception:error='Native Journey entry could not be confirmed; stopped without retrying'
 if data:
  try:session.rpc('BattleRpc','BattleFinish',retreat_payload(data,1));evidence['retreatConfirmed']=True
  except Exception:error='Journey entry accepted but retreat could not be confirmed; stopped without retrying';evidence['retreatConfirmed']=False
  try:
   state=journey_state.adapt(data,squad or b'',battle_type=1);state['preCombat']=journey_stats.resolve(state,session._initial);session._journey_native_inputs=getattr(session,'_journey_native_inputs',{});session._journey_native_inputs[row['mission']]=state;evidence['nativeInput']=journey_state.summary(state);evidence['preCombat']=state['preCombat']
  except Exception:evidence['nativeInput']=dict(error='Native battle input adapter could not decode this response')
 profile=account_snapshot(session);after=next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==2),0)
 if after!=before:error='Unexpected crystal change during free Journey entry inspection; stopped'
 after_currency={c['type']:c['quantity'] for c in profile.get('currencies',[])};after_energy={e['type']:e['current'] for e in profile.get('energy',[])};after_inventory=decode(first(session._initial,5,b''));after_materials=counts(after_inventory,5);after_gear=counts(after_inventory,10)
 debits=dict(currencies={str(k):v-after_currency.get(k,0) for k,v in before_currency.items() if v>after_currency.get(k,0)},energy={str(k):v-after_energy.get(k,0) for k,v in before_energy.items() if v>after_energy.get(k,0)},materials={k:v-after_materials.get(k,0) for k,v in before_materials.items() if v>after_materials.get(k,0)},gear={k:v-after_gear.get(k,0) for k,v in before_gear.items() if v>after_gear.get(k,0)})
 evidence['resourceDebits']=debits
 if any(debits.values()):error='Unexpected resource debit during free Journey inspection; stopped without retrying'
 session._journey_probes=getattr(session,'_journey_probes',{});session._journey_probes[row['mission']]=evidence
 return finish_snapshot(session,profile),dict(results=[evidence],error=error,running=False,crystalsSpent=max(0,before-after))

def prerequisite_targets(initial,profile,guide_id=''):
 """Explicit/current-frontier entry requirements; never NPC unlock targets."""
 if not initial.get(62):return []
 import unlocks
 playable={u['base'] for u in unlocks.UNITS};inventory=decode(first(initial,5,b''));owned={text(decode(r),2).split(':')[0]:decode(r) for r in inventory.get(1,[])};states={mission_key(decode(first(decode(r),1,b''))):first(decode(r),2) for r in initial.get(62,[])};targets={}
 quest_states={text(p,1):p for p in (decode(raw) for raw in initial.get(21,[]))}
 def add(base,kind,target):
  if base not in playable or target<=0:return
  key=(base,kind)
  if target>targets.get(key,{}).get('target',0):targets[key]=dict(base=base,name=item_name('character',base),kind=kind,target=target)
 def matches(base,rule,commander=False):
  categories=set(events.UNITS.get(base,{}).get('categories',[]));wanted=set(rule.get('commanderCategoryId' if commander else 'categoryId',[]))
  return (not wanted or (wanted<=categories if rule.get('matchType',2)==1 else bool(wanted&categories))) and not set(rule.get('excludeCategoryId',[]))&categories
 def require(base,rule):
  stars=rule.get('minimumUnitRarity',8);add(base,'star',stars if stars not in (0,8) else 1)
  relic=rule.get('minimumRelicTier',1)
  if relic>=3:add(base,'relic',relic-2)
  elif rule.get('minimumUnitTier',1)>1:add(base,'gear',rule['minimumUnitTier'])
  if events.UNITS.get(base,{}).get('type')==1 and rule.get('minimumUnitLevel',0)>1:add(base,'level',rule['minimumUnitLevel'])
  for crew in events.UNITS.get(base,{}).get('crew',[]):add(crew,'star',1)
 for guide_index,guide in enumerate(DATA['guides']):
  if guide_id and guide['unit']!=guide_id:continue
  if guide_index%8==0:
   import job_control
   job_control.checkpoint()
  if guide['preview'] or not guide['displayEnabled'] or gate(initial,guide['activationRequirement'],quest_states):continue
  for tier in guide['tiers']:
   if states.get(tier['id'])!=3:continue
   entry=tier['entry'];cells=entry.get('forcedSquad',{}).get('cell',[]);provided={c.get('inheritFromDefinitionId') or c['unitDefId'].split(':')[0] for c in cells}
   for rule in entry.get('requirements',[]):
    for cell in cells:
     if cell.get('inheritFromDefinitionId'):require(cell['inheritFromDefinitionId'].split(':')[0],rule)
    mandatory={r['id'].split(':')[0] for r in rule.get('mandatoryRosterUnit',[])}-provided
    for base in mandatory:require(base,rule)
    minimum=rule.get('minimumRequiredUnitQuantity',0);required=max(0,minimum-len(cells))
    if entry.get('combat')==2:
     maximum=min(4,rule.get('maximumAllowedUnitQuantity') or 4);has_capital=any(c['cellIndex']==0 and c.get('squadUnitType')==3 for c in cells)
     required=max(0,minimum-sum(c['cellIndex']<maximum for c in cells)-(0 if has_capital else 1))+max(0,rule.get('minimumReinforcement',0)-sum(c['cellIndex']>=maximum for c in cells))
     if not has_capital:
      capitals=[base for base in playable if events.UNITS.get(base,{}).get('capital') and matches(base,rule,commander=True)]
      capitals.sort(key=lambda base:(base not in owned,-first(owned.get(base,{}),8),base))
      if capitals:require(capitals[0],rule)
    pool=[base for base in playable if events.UNITS.get(base,{}).get('type')==entry.get('combat') and not events.UNITS.get(base,{}).get('capital') and base not in provided and matches(base,rule)]
    # Existing, closest-to-eligible roster members take priority over new units.
    pool.sort(key=lambda base:(base not in mandatory,base not in owned,not events.eligible_unit(owned[base],[rule]) if base in owned else True,-first(owned.get(base,{}),8),-first(owned.get(base,{}),19),base))
    for base in pool[:required]:require(base,rule)
 return list(targets.values())

def prepare(session,payload,progress):
 if set(payload)-{'guide'}:raise ValueError('Choose a Journey guide for prerequisite preparation')
 guide=payload.get('guide','')
 if not isinstance(guide,str) or guide and guide not in {g['unit'] for g in DATA['guides']}:raise ValueError('Unknown Journey guide')
 import upgrades,modquests
 from farming import balance
 profile=account_snapshot(session);required=prerequisite_targets(session._initial,profile,guide);limit=max(0,balance(profile,1)-modquests.credit_reserve(session._initial,profile));before=balance(profile,2)
 profile,result=upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=limit),progress,requirements=required)
 if balance(profile,2)!=before:result['error']='Unexpected crystal change during Journey preparation; stopped without retrying'
 result.update(crystalsSpent=max(0,before-balance(profile,2)),plannedPrerequisites=required,guide=guide)
 return profile,result
