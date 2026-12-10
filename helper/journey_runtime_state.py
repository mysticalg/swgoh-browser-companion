"""Bind native character factory entries to actual current runtime controllers."""
from journey_final_state import FactoryEntry,build_character_state
from journey_results import UnsupportedResult

def capture_runtime_state(runtime,*,main_players,main_opponents,**factory_inputs):
 if runtime.native_targeting is None:raise UnsupportedResult('Native factory list membership is absent')
 if runtime._active_tape is not None or runtime._event_depth or runtime._pending_death_lifecycle():raise UnsupportedResult('Native factory callbacks remain pending')
 if factory_inputs.get('player_reinforcements') or factory_inputs.get('opponent_reinforcements'):raise UnsupportedResult('Runtime reinforcement membership capture is not implemented')
 for side,entries in (('player',main_players),('opponent',main_opponents)):
  if type(entries) is not tuple or any(not isinstance(entry,FactoryEntry) for entry in entries):raise UnsupportedResult('Ordered native factory entries required')
  expected=runtime.native_targeting.members[side]
  if tuple(entry.unit.id for entry in entries)!=tuple(expected):raise UnsupportedResult('Factory order disagrees with actual runtime membership')
  for entry in entries:
   if runtime.units.get(entry.unit.id) is not entry.unit:raise UnsupportedResult('Factory entry substituted a different controller')
   if not any(entry.shield_owner is unit for unit in runtime.units.values()):raise UnsupportedResult('Protection owner is not a current runtime controller')
   identity=runtime._statistics_unit(entry.unit.id)
   if entry.unit_id!=identity.unit_id:raise UnsupportedResult('Factory entry changed actual native unit identity')
   if runtime.native_unscathed_latches.get(entry.unit.id) is not entry.unscathed:raise UnsupportedResult('Factory requires the tracked native unscathed latch')
 return build_character_state(main_players=main_players,main_opponents=main_opponents,**factory_inputs)
