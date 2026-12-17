"""One bounded campaign entry/retreat for genuine combat-executor inputs.

This internal diagnostic never purchases energy, invents effects or reports a
win. Inputs remain in the existing in-memory Journey cache, not in a public
account snapshot or on disk. Live counter advancement is not inferred.
"""
from protocol import account_snapshot,finish_snapshot,decode,first,text,field
from activities import MISSIONS,mission_key,ENERGY_IDS
from campaigns import ENTRY
from events import event_squad
from battles import retreat_payload
from farming import energy,balance
from copy import deepcopy
import journey_state,journey_stats
from objectives import overview

ROUTES={
 'ANNIVERSARY_QUEST_5B_1':('ZAMWESELL','C01D'),
 'ANNIVERSARY_QUEST_4B_1':('ANAKINKNIGHT','C01L'),
 'ANNIVERSARY_QUEST_4F_1':('CALKESTIS','C01L'),
}

def capture(session,payload,progress):
 if set(payload)-{'questId','energyLimit','missionId','unitId'}:raise ValueError('Unknown battle-input option')
 identifier=payload.get('questId');limit=payload.get('energyLimit',0)
 if identifier not in ROUTES or type(limit)!=int or not 0<=limit<=20:
  raise ValueError('Choose a supported combat quest and explicit 0–20 energy inspection limit')
 base,campaign=ROUTES[identifier];profile=account_snapshot(session);options=[]
 unit_override=payload.get('unitId')
 if unit_override is not None:
  owned={row.get('definition') for row in profile.get('roster',[]) if isinstance(row,dict)}
  if not isinstance(unit_override,str) or unit_override not in owned:
   raise ValueError('The probe character must be present in the current account roster')
  base=unit_override
 mission_filter=payload.get('missionId')
 if mission_filter is not None:
  if not isinstance(mission_filter,str) or mission_filter not in MISSIONS or mission_filter not in ENTRY:
   raise ValueError('Choose a known native campaign mission')
  selected=MISSIONS[mission_filter]
  if selected['campaign']!=campaign:
   raise ValueError('The chosen campaign mission must match the quest character alignment')
 for raw in session._initial.get(62,[]):
  state=decode(raw);key=mission_key(decode(first(state,1,b'')));m=MISSIONS.get(key);entry=ENTRY.get(key)
  if mission_filter is not None and key!=mission_filter:continue
  if first(state,2)!=7 or not m or not entry or m['campaign']!=campaign or m['conditionalCost'] or m['cap'] or m['cooldown'] or len(m['cost'])!=1:continue
  if entry['supplied'] or entry['combat']!=1:continue
  cost=m['cost'][0];kind=ENERGY_IDS.get(cost.get('id'));quantity=cost.get('minQuantity',0)
  if cost.get('type')!=8 or kind!=1 or not 0<quantity<=limit or quantity!=cost.get('maxQuantity') or energy(profile,kind)<quantity:continue
  rules=list(entry['requirements'])+[dict(maximumAllowedUnitQuantity=1,mandatoryRosterUnit=[dict(id=base,slot=0)])]
  squad=event_squad(session._initial,dict(requirements=rules,combat=1),3 if campaign=='C01D' else 2)
  if squad:options.append(dict(key=key,identifier=first(state,1),squad=squad,cost=quantity))
 if not options:return profile,dict(results=[dict(status='blocked',reason='No cleared single-character route fits the explicit available energy limit')],running=False,crystalsSpent=0,error=None)
 option=min(options,key=lambda row:(row['cost'],row['key']));before_crystals=balance(profile,2);before_energy=energy(profile,1)
 row=dict(activity='Inspect actual quest battle inputs',mission=option['key'],unit=base,quotedEnergy=option['cost'],crystalsSpent=0,status='entering')
 progress(dict(results=[dict(row)],current=f"Capture {base}: {option['key']} · {option['cost']} energy · 0 crystals",running=True))
 response=session.rpc('BattleRpc','BattleStart',field(1,option['identifier'])+field(4,option['squad'])+field(7,1))
 data=first(response,1,b'')
 if not data:raise RuntimeError('Battle entry returned no native input; stopped without retrying')
 # Preserve a recoverable input before the retreat boundary. No desired
 # counters or terminal result is supplied to this adapter.
 session._quest_battle_packets=getattr(session,'_quest_battle_packets',{})
 session._quest_battle_packets[identifier]=dict(data=data,squad=option['squad'],mission=option['key'],initial=deepcopy(session._initial))
 state=None;adapt_error=None
 try:
  state=journey_state.adapt(data,option['squad'],battle_type=1)
  session._journey_native_inputs=getattr(session,'_journey_native_inputs',{});session._journey_native_inputs[option['key']]=state
 except Exception:adapt_error='Native input adapter could not decode the captured battle'
 progress(dict(results=[dict(row,status='inputs captured')],current='Retreat from input inspection',running=True))
 session.rpc('BattleRpc','BattleFinish',retreat_payload(data,1))
 profile=account_snapshot(session)
 if state is not None:
  try:state['preCombat']=journey_stats.resolve(state,session._initial)
  except Exception:adapt_error='Captured native stat derivation could not be confirmed'
 derived=state.get('preCombat',{}) if state else {}
 before_debit=max(0,before_crystals-balance(profile,2));row.update(status='captured and retreated',crystalsSpent=before_debit,energyBefore=before_energy,energyAfter=energy(profile,1),retreatConfirmed=True,playerStatsReady=bool(derived.get('playerStatsReady')),enemyPoolsReady=bool(derived.get('enemyPoolsReady')),nativeEncounters=len(state['encounters']) if state else 0,questProgressVerified=False)
 if derived:
  row['playerInputIssues']=[dict(definition=item.get('definition'),reason=item.get('reason')) for item in derived.get('players',[]) if not item.get('supported')]
  row['enemyInputIssues']=[dict(definition=item.get('definition'),encounter=item.get('encounter'),reason=item.get('reason')) for item in derived.get('enemies',[]) if not item.get('poolsSupported')]
 if state is not None:
  try:
   from journey_combat import from_native_inputs
   runtime=from_native_inputs(state,session._initial)
   row['engineInputReady']=True;row['engineUnits']=len(runtime.units);row['engineInitializationBlockers']=list(runtime.initialization_blockers)
  except (ValueError,RuntimeError) as failure:
   row['engineInputReady']=False;row['engineInputReason']=str(failure)[:200]
 errors=[adapt_error] if adapt_error else []
 if balance(profile,2)!=before_crystals:errors.append('Unexpected crystal change during zero-crystal inspection')
 if before_energy-energy(profile,1)>option['cost']:errors.append('Observed energy debit exceeded the quote')
 return finish_snapshot(session,profile),dict(results=[row],crystalsSpent=before_debit,energyUsed=option['cost'],running=False,error='; '.join(errors) or None)

def _inspect_cached(session,payload,progress):
 """Inspect actual registered graphs without entering or finishing a battle."""
 if set(payload)!={'questId'} or payload['questId'] not in ROUTES:raise ValueError('Choose a supported captured combat quest')
 from account_updates import recent_profile
 profile=recent_profile(session) or account_snapshot(session);packet=getattr(session,'_quest_battle_packets',{}).get(payload['questId'])
 if not packet:return profile,dict(results=[],error='Capture a native quest battle input first',running=False,crystalsSpent=0)
 from journey_combat import from_native_inputs,ability_plan,leader_start_plan,UnsupportedCombat
 original=packet.get('initial',session._initial)
 try:
  state=journey_state.adapt(packet['data'],packet['squad'],battle_type=1)
  precombat=journey_stats.resolve(state,original)
 except Exception as failure:
  reason=str(failure)[:240] or 'Native stat and pool derivation failed'
  blockers=['Native starting stat/pool derivation is incomplete',reason]
  result=dict(results=[],openingPassives=dict(status='blocked',reason=reason),initializationBlockers=blockers,preCombat=None,inputSnapshot='captured entry inventory',crystalsSpent=0,energyUsed=0,running=False,error=None,combatExecutionReady=False)
  result['questProgress']=[dict(id=task['id'],current=task['current'],target=task['target'],rewardClaimed=quest['claimed']) for quest in overview(session._initial,profile['serverTime']) for task in quest['tasks'] if task['id'] in ROUTES]
  progress(dict(result,running=True,current='Reported native starting stat/pool blockers'))
  return profile,result
 try:runtime=from_native_inputs(state,original)
 except Exception as failure:
  blockers=[str(failure)]
  definitions={row['id']:row for row in state['definitions']}
  enemy_stat_evidence=[]
  enemy_state_evidence=[]
  ability_reference_evidence=[]
  for side,cells in (('player',state['playerCells']),('opponent',[cell for encounter in state['encounters'] for cell in encounter['cells']])):
   for cell in cells:
    definition=definitions.get(cell['definition'],{})
    inherited_source=cell.get('inheritedSource')
    source_definition=definitions.get(inherited_source,{}) if inherited_source else {}
    own_refs=definition.get('abilityReferences',[])
    source_refs=source_definition.get('abilityReferences',[])
    own_slots={ref.get('inheritMappingId') for ref in own_refs if ref.get('inheritMappingId')}
    matching_source_refs=[dict(id=ref.get('id'),kind=ref.get('kind'),inheritMappingId=ref.get('inheritMappingId')) for ref in source_refs if ref.get('inheritMappingId') in own_slots]
    ability_reference_evidence.append(dict(side=side,definition=cell['definition'],nativeUnitId=cell['id'],inheritedSource=inherited_source,inheritedSourceResolved=bool(source_definition),inheritedAbilitySlots=[dict(id=ref.get('id'),kind=ref.get('kind'),inheritMappingId=ref.get('inheritMappingId')) for ref in own_refs if ref.get('inheritMappingId')],matchingInheritedSourceAbilities=matching_source_refs,modelPrefab=definition.get('prefab'),base=definition.get('base'),abilityReferences=own_refs,skillReferences=definition.get('skillReferences')))
  model_prefabs={cell['definition']:definitions.get(cell['definition'],{}).get('prefab') for cell in state['playerCells']+state['encounters'][state.get('encounterIndex',0)]['cells']}
  for encounter in state['encounters']:
   for cell in encounter['cells']:
    definition=definitions.get(cell['definition'],{})
    enemy_stat_evidence.append(dict(definition=cell['definition'],base=definition.get('base'),combatType=definition.get('combatType'),rarity=definition.get('rarity'),encounter=encounter['id'],level=cell.get('level'),gear=cell.get('gear'),battleStats=cell.get('battleStats'),statControls=cell.get('statControls'),baseStats=definition.get('baseStats'),tierStats=definition.get('tierStats'),progression=definition.get('progression'),primaryStat=definition.get('primaryStat'),modelPrefab=definition.get('prefab'),skillReferences=definition.get('skillReferences'),abilityReferences=definition.get('abilityReferences')))
    enemy_state_evidence.append(dict(definition=cell['definition'],unitId=cell['id'],state=cell.get('state'),resumeStates=[row['state'] for row in encounter.get('unitStates',[]) if row['id']==cell['id']]))
  result=dict(results=[],modelPrefabs=model_prefabs,openingPassives=dict(status='blocked',reason='Combat runtime cannot initialize until native starting pools are supported'),initializationBlockers=blockers,preCombat=precombat,inputSnapshot='captured entry inventory',crystalsSpent=0,energyUsed=0,running=False,error=None,combatExecutionReady=False)
  result['enemyStatEvidence']=enemy_stat_evidence
  result['enemyStateEvidence']=enemy_state_evidence
  result['abilityReferenceEvidence']=ability_reference_evidence
  result['questProgress']=[dict(id=task['id'],current=task['current'],target=task['target'],rewardClaimed=quest['claimed']) for quest in overview(session._initial,profile['serverTime']) for task in quest['tasks'] if task['id'] in ROUTES]
  progress(dict(result,running=True,current='Reported native battle initialization blockers'))
  return profile,result
 unit_definitions={row['id']:row for row in state['definitions']}
 cell_definitions={c['id']:c['definition'] for c in state['playerCells']+state['encounters'][state.get('encounterIndex',0)]['cells']}
 rows=[]
 for unit in runtime.units.values():
  for id,available in unit.abilities.items():
   row=dict(activity=cell_definitions[unit.id]+' · '+id,unit=cell_definitions[unit.id],ability=id,kind=available['kind'],tier=available['tier'],graphSupported=False,executionVerified=False)
   try:
    plan=(leader_start_plan(id,available['tier'],runtime.data) if available['kind']=='leader'
          else ability_plan(id,available['tier'],runtime.data,passive=available['kind']=='unique'))
    row.update(graphSupported=True,status='graph supported',references=[r['id'] for r in plan['references']])
   except Exception as failure:row.update(status='unsupported graph',reason=str(failure)[:240])
   rows.append(row)
 passive_preview=dict(status='not run',reason='Native runtime inputs are incomplete')
 try:
  import journey_evasion,journey_resistance,journey_targeting
  layout=getattr(runtime,'native_targeting',None)
  if layout is None:raise UnsupportedCombat('Native main-squad targeting layout is absent')
  members=layout.members
  allies={id:list(members[unit.side]) for id,unit in runtime.units.items()}
  enemies={id:list(members['opponent' if unit.side=='player' else 'player']) for id,unit in runtime.units.items()}
  runtime.configure_native_resistance(journey_resistance.BUILD_0411,allow_chance_mechanics=True,allies_by_unit=allies)
  runtime.configure_native_character_ability_context(journey_evasion.BUILD_0411,allow_chance_mechanics=True,ally_pools=allies,enemy_pools=enemies,main_units=list(runtime.units),bypass_category='cannot_evade',counter_window_open=False)
  encounter=state['encounters'][state.get('encounterIndex',0)]
  controller_order=journey_targeting.creation_order(state['playerCells'])+journey_targeting.creation_order(encounter['cells'])
  pending={id for id,unit in runtime.units.items() if any(row['kind']=='unique' and (id,ability) not in runtime.opening_applied for ability,row in unit.abilities.items())}
  player_owner_order=[id for id in controller_order if id in pending and runtime.units[id].side=='player']
  opponent_owner_order=[id for id in controller_order if id in pending and runtime.units[id].side=='opponent']
  runtime.initialize_seeded_passive_phase('player',player_owner_order)
  runtime.initialize_seeded_passive_phase('opponent',opponent_owner_order)
  applied=[dict(owner=unit,ability=ability) for unit,ability in sorted(runtime.opening_applied)]
  applied_unique={(row['owner'],row['ability']) for row in applied}
  remaining=[]
  for blocker in runtime.initialization_blockers:
   marker=' pending opening unique: '
   if marker in blocker:
    definition,ability=blocker.split(marker,1)
    if any(cell_definitions.get(owner)==definition and active==ability for owner,active in applied_unique):continue
   remaining.append(blocker)
  runtime.initialization_blockers=remaining
  passive_preview=dict(status='simulated',phases=[dict(side='player',controllerState=12,owners=player_owner_order,opponentsLoaded=False),dict(side='opponent',controllerState=24,owners=opponent_owner_order,opponentsLoaded=True)],ownerOrder=player_owner_order+opponent_owner_order,orderBasis='Native FSM side phase; controller order follows sorted squad-cell slots and per-unit unique order follows captured ability references',applied=applied,randomDraws=sum(row.get('action')=='native random draw' for row in runtime.trace),encounterReady=False)
 except (UnsupportedCombat,ValueError,KeyError,AttributeError) as failure:
  passive_preview=dict(status='blocked',reason=str(failure)[:240],encounterReady=False)
 leader_rows=[(unit.id,id,row['tier']) for unit in runtime.units.values()
              for id,row in unit.abilities.items() if row['kind']=='leader']
 if not leader_rows:
  leader_preview=dict(status='not required',reason='No active native leader context was captured',encounterReady=False)
 elif len(leader_rows)!=1:
  leader_preview=dict(status='blocked',reason='Native ordering across multiple leader contexts is not implemented',leaders=len(leader_rows),encounterReady=False)
 else:
  owner,ability,tier=leader_rows[0]
  trace_start=len(runtime.trace)
  try:
   runtime.execute_seeded_start_leader_phase(((owner,ability,tier),))
   leader_trace=runtime.trace[trace_start:]
   runtime.initialization_blockers=[blocker for blocker in runtime.initialization_blockers
       if not blocker.endswith(' pending native leader execution: '+ability)]
   leader_preview=dict(status='simulated',owner=owner,ability=ability,tier=tier,
       applied=[dict(effect=row.get('effect'),target=row.get('target')) for row in leader_trace if row.get('action')=='persistent applied'],
       randomDraws=sum(row.get('action')=='native random draw' for row in leader_trace),
       encounterReady=False,executionVerified=False)
  except (UnsupportedCombat,ValueError,KeyError,AttributeError) as failure:
   leader_preview=dict(status='blocked',owner=owner,ability=ability,tier=tier,reason=str(failure)[:240],encounterReady=False)
 model_prefabs={cell['id']:unit_definitions.get(cell['definition'],{}).get('prefab') for cell in state['playerCells']+state['encounters'][state.get('encounterIndex',0)]['cells']}
 inherited_rows=[]
 for cell in state['playerCells']+state['encounters'][state.get('encounterIndex',0)]['cells']:
  definition=unit_definitions.get(cell['definition'],{});source_id=cell.get('inheritedSource');source=unit_definitions.get(source_id,{}) if source_id else {}
  own=[ref for ref in definition.get('abilityReferences',[]) if ref.get('inheritMappingId')]
  if not source_id and not own:continue
  slots={ref.get('inheritMappingId') for ref in own}
  inherited_rows.append(dict(unit=cell['definition'],source=source_id or None,sourceResolved=bool(source),slots=[dict(id=ref.get('id'),kind=ref.get('kind'),slot=ref.get('inheritMappingId')) for ref in own],matchingSourceAbilities=[dict(id=ref.get('id'),kind=ref.get('kind'),slot=ref.get('inheritMappingId')) for ref in source.get('abilityReferences',[]) if ref.get('inheritMappingId') in slots]))
 result=dict(results=rows,modelPrefabs=model_prefabs,inheritedAbilityEvidence=inherited_rows,openingPassives=passive_preview,openingLeader=leader_preview,initializationBlockers=list(runtime.initialization_blockers),inputSnapshot='captured entry inventory' if 'initial' in packet else 'captured definitions with current inventory; original inventory was not retained',crystalsSpent=0,energyUsed=0,running=False,error=None,combatExecutionReady=False)
 result['questProgress']=[dict(id=task['id'],current=task['current'],target=task['target'],rewardClaimed=quest['claimed']) for quest in overview(session._initial,profile['serverTime']) for task in quest['tasks'] if task['id'] in ROUTES]
 progress(dict(result,running=True,current=f"Checked {len(rows)} native graphs; {sum(not r['graphSupported'] for r in rows)} unsupported"))
 return profile,result

def inspect_cached(session,payload,progress):
 """Report diagnostic failures as blockers instead of a generic run failure."""
 try:return _inspect_cached(session,payload,progress)
 except Exception as failure:
  from account_updates import recent_profile
  profile=recent_profile(session) or account_snapshot(session)
  reason=f'{type(failure).__name__}: {str(failure)}'[:240]
  result=dict(results=[],openingPassives=dict(status='blocked',reason=reason),initializationBlockers=[reason],preCombat=None,diagnosticTrace=__import__('traceback').format_exc()[-2400:],inputSnapshot='captured entry inventory',crystalsSpent=0,energyUsed=0,running=False,error=None,combatExecutionReady=False)
  progress(dict(result,running=True,current='Reported diagnostic blocker: '+reason))
  return profile,result
