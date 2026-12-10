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

ROUTES={
 'ANNIVERSARY_QUEST_5B_1':('ZAMWESELL','C01D'),
 'ANNIVERSARY_QUEST_4B_1':('ANAKINKNIGHT','C01L'),
 'ANNIVERSARY_QUEST_4F_1':('CALKESTIS','C01L'),
}

def capture(session,payload,progress):
 if set(payload)-{'questId','energyLimit'}:raise ValueError('Unknown battle-input option')
 identifier=payload.get('questId');limit=payload.get('energyLimit',0)
 if identifier not in ROUTES or type(limit)!=int or not 0<=limit<=20:
  raise ValueError('Choose a supported combat quest and explicit 0–20 energy inspection limit')
 base,campaign=ROUTES[identifier];profile=account_snapshot(session);options=[]
 for raw in session._initial.get(62,[]):
  state=decode(raw);key=mission_key(decode(first(state,1,b'')));m=MISSIONS.get(key);entry=ENTRY.get(key)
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

def inspect_cached(session,payload,progress):
 """Inspect actual registered graphs without entering or finishing a battle."""
 if set(payload)!={'questId'} or payload['questId'] not in ROUTES:raise ValueError('Choose a supported captured combat quest')
 profile=account_snapshot(session);packet=getattr(session,'_quest_battle_packets',{}).get(payload['questId'])
 if not packet:return profile,dict(results=[],error='Capture a native quest battle input first',running=False,crystalsSpent=0)
 from journey_combat import from_native_inputs,ability_plan,UnsupportedCombat
 state=journey_state.adapt(packet['data'],packet['squad'],battle_type=1)
 original=packet.get('initial',session._initial)
 runtime=from_native_inputs(state,original)
 definitions={c['id']:c['definition'] for c in state['playerCells']+state['encounters'][state.get('encounterIndex',0)]['cells']}
 rows=[]
 for unit in runtime.units.values():
  for id,available in unit.abilities.items():
   row=dict(activity=definitions[unit.id]+' · '+id,unit=definitions[unit.id],ability=id,kind=available['kind'],tier=available['tier'],graphSupported=False,executionVerified=False)
   try:
    plan=ability_plan(id,available['tier'],runtime.data,passive=available['kind'] in ('unique','leader'))
    row.update(graphSupported=True,status='graph supported',references=[r['id'] for r in plan['references']])
   except UnsupportedCombat as failure:row.update(status='unsupported graph',reason=str(failure))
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
  owner_order=[id for id in controller_order if id in pending]
  runtime.initialize_seeded_passives(owner_order)
  applied=[dict(owner=unit,ability=ability) for unit,ability in sorted(runtime.opening_applied)]
  passive_preview=dict(status='simulated',ownerOrder=owner_order,orderBasis='BattleStart squad cells sorted by native controller slot; outer passive-owner traversal remains a candidate pending source comparison',applied=applied,randomDraws=sum(row.get('action')=='native random draw' for row in runtime.trace),encounterReady=False)
 except (UnsupportedCombat,ValueError,KeyError,AttributeError) as failure:
  passive_preview=dict(status='blocked',reason=str(failure)[:240],encounterReady=False)
 result=dict(results=rows,openingPassives=passive_preview,initializationBlockers=list(runtime.initialization_blockers),inputSnapshot='captured entry inventory' if 'initial' in packet else 'captured definitions with current inventory; original inventory was not retained',crystalsSpent=0,energyUsed=0,running=False,error=None,combatExecutionReady=False)
 from objectives import overview
 result['questProgress']=[dict(id=task['id'],current=task['current'],target=task['target'],rewardClaimed=quest['claimed']) for quest in overview(session._initial,profile['serverTime']) for task in quest['tasks'] if task['id'] in ROUTES]
 progress(dict(result,running=True,current=f"Checked {len(rows)} native graphs; {sum(not r['graphSupported'] for r in rows)} unsupported"))
 return finish_snapshot(session,profile),result
