"""Bind native character factory entries to actual current runtime controllers."""
from copy import deepcopy
import math
from journey_final_state import FactoryEntry,StateQueries,build_character_state
from journey_results import UnsupportedResult

CAPTURE_FIELDS=frozenset(('main_players','main_opponents','encounter_id','battle_data_encounter_id','battle_seed','player_reinforcements','opponent_reinforcements','prior_opponent_states','queries','pending_operations'))

def runtime_queries(runtime,*,unit_do_stats,ability_order,unit_speed_fill_max):
 """Read current pools/cooldowns, with explicit UnitDO maxima/context order.

 Retained base maxima must come from the native UnitDO calculator and context
 order from its real special/unique lists. Dictionary order or current battle
 modifiers must not be substituted for those independent inputs.
 """
 if type(unit_do_stats) is not dict or set(unit_do_stats)!=set(runtime.units) or type(ability_order) is not dict or set(ability_order)!=set(runtime.units):raise UnsupportedResult('UnitDO maxima and ability context order are required for every controller')
 baseline=deepcopy(unit_do_stats);order=deepcopy(ability_order)
 for id,unit in runtime.units.items():
  if type(baseline[id]) is not dict or set(baseline[id])!={1,28}:raise UnsupportedResult('Explicit UnitDO health/protection maxima are required')
  if any(type(value) not in (int,float) or not math.isfinite(value) for value in baseline[id].values()) or baseline[id][1]<=0 or baseline[id][28]<0:raise UnsupportedResult('Finite positive/nonnegative UnitDO maxima are required')
  if type(order[id]) is not dict or set(order[id])!={'special','unique'}:raise UnsupportedResult('Explicit special and unique context lists are required')
  for kind,ids in order[id].items():
   expected={key for key,row in unit.abilities.items() if row.get('kind')==kind}
   if type(ids) is not tuple or any(type(key) is not str or not key for key in ids) or len(ids)!=len(set(ids)) or set(ids)!=expected:raise UnsupportedResult('Ordered ability contexts omit, duplicate or invent a current context')
 def current(unit):
  if runtime.units.get(unit.id) is not unit:raise UnsupportedResult('State query substituted another runtime controller')
  return unit
 def modified(unit,stat):return current(unit).stat(str(stat))
 def base(entry,stat):
  current(entry.unit);return baseline[entry.unit.id][stat]
 def contexts(entry,kind):
  unit=current(entry.unit);ids=order[unit.id][kind]
  expected={key for key,row in unit.abilities.items() if row.get('kind')==kind}
  if set(ids)!=expected:raise UnsupportedResult('Ability context membership changed since native capture')
  if any(key not in unit.cooldowns or type(unit.cooldowns[key]) is not int for key in ids):raise UnsupportedResult('Actual current native cooldown counter is unavailable')
  return tuple((id,unit.cooldowns[id]) for id in ids)
 queries=StateQueries(modified,base,contexts,unit_speed_fill_max);queries.validate();return queries

def queries_from_native_inputs(runtime,*,unit_speed_fill_max,ability_order=None):
 """Bind retained input maxima and proven constructor order, or explicit capture."""
 if not getattr(runtime,'native_input_connected',False):raise UnsupportedResult('Actual native input derivation is required')
 if ability_order is None:ability_order=getattr(runtime,'native_ability_context_order',None)
 return runtime_queries(runtime,unit_do_stats=getattr(runtime,'native_unit_do_stats',None),ability_order=ability_order,unit_speed_fill_max=unit_speed_fill_max)

def input_summary(runtime):
 units=set(runtime.units);baseline=getattr(runtime,'native_unit_do_stats',{});latches=getattr(runtime,'native_unscathed_latches',{})
 return dict(nativeRelicTierCount=sum(type(getattr(u,'native_relic_tier',None)) is int for u in runtime.units.values()),nativeEraLevelCount=sum(type(getattr(u,'native_era_level',None)) is int for u in runtime.units.values()),unitDoMaximaCount=len(units.intersection(baseline)),unscathedLatchCount=len(units.intersection(latches)),controllers=len(units),lifecycleFlagsCaptured=all(type(u.summoned) is bool and type(u.transformed) is bool for u in runtime.units.values()),abilityContextOrderCaptured=set(getattr(runtime,'native_ability_context_order',{}))==units and bool(units),abilityContextOrderCount=len(units.intersection(getattr(runtime,'native_ability_context_order',{}))),abilityContextOrderSource='Verified native fresh constructor path; unsupported additions remain guarded',fullCombatReady=False)

def capture_runtime_state(runtime,*,main_players,main_opponents,**factory_inputs):
 if set(factory_inputs)!=CAPTURE_FIELDS-{'main_players','main_opponents'}:raise UnsupportedResult('Every native factory input must be captured explicitly')
 if runtime.native_targeting is None:raise UnsupportedResult('Native factory list membership is absent')
 if runtime._active_tape is not None or runtime._event_depth or runtime._pending_death_lifecycle():raise UnsupportedResult('Native factory callbacks remain pending')
 if factory_inputs.get('player_reinforcements') or factory_inputs.get('opponent_reinforcements'):raise UnsupportedResult('Runtime reinforcement membership capture is not implemented')
 for side,entries in (('player',main_players),('opponent',main_opponents)):
  if type(entries) is not tuple or any(not isinstance(entry,FactoryEntry) for entry in entries):raise UnsupportedResult('Ordered native factory entries required')
  expected=runtime.native_targeting.members[side]
  if tuple(entry.unit.id for entry in entries)!=tuple(expected):raise UnsupportedResult('Factory order disagrees with actual runtime membership')
  for entry in entries:
   if runtime.units.get(entry.unit.id) is not entry.unit:raise UnsupportedResult('Factory entry substituted a different controller')
   if entry.combat_type!=getattr(entry.unit,'combat_type',None) or entry.unit_class!=getattr(entry.unit,'unit_class',None):raise UnsupportedResult('Factory combat type or unit class disagrees with the runtime')
   if entry.summoned!=getattr(entry.unit,'summoned',None) or entry.transformed!=getattr(entry.unit,'transformed',None):raise UnsupportedResult('Factory lifecycle flags disagree with the runtime')
   if entry.temporary_ownership or entry.unit.side!=side:raise UnsupportedResult('Runtime temporary-ownership capture is not implemented')
   if entry.shield_owner is not entry.unit:raise UnsupportedResult('Runtime cross-controller protection ownership is not implemented')
   identity=runtime._statistics_unit(entry.unit.id)
   if entry.unit_id!=identity.unit_id:raise UnsupportedResult('Factory entry changed actual native unit identity')
   if runtime.native_unscathed_latches.get(entry.unit.id) is not entry.unscathed:raise UnsupportedResult('Factory requires the tracked native unscathed latch')
 return build_character_state(main_players=main_players,main_opponents=main_opponents,**factory_inputs)
