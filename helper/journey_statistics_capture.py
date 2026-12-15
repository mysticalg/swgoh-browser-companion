"""Read native runtime counters; never accept requested effect/ability totals."""
from dataclasses import dataclass
from journey_results import ScalarStatistics,UnsupportedResult,aggregate_categories,serialize_statistics

if 'CaptureInputs' not in globals():
 @dataclass(frozen=True)
 class CaptureInputs:
  original_player_squad: tuple
  maximum_squad_size: int
  duration_seconds: int
  reinforcements_deployed: int
  ultimate_charges: dict
  missing_operations: tuple

def capture_statistics(runtime,inputs):
 if not isinstance(inputs,CaptureInputs) or type(inputs.missing_operations) is not tuple or inputs.missing_operations:raise UnsupportedResult('Explicit complete statistics checkpoints are required')
 statistics=runtime.battle_statistics;tracking=runtime.battle_tracking;moves=runtime.move_statistics
 if statistics is None or tracking is None or moves is None:raise UnsupportedResult('Runtime statistics observers were not initialized')
 if runtime._active_tape is not None or runtime._event_depth or runtime._pending_death_lifecycle():raise UnsupportedResult('Statistics callbacks remain pending')
 tracking.validate()
 if tracking.current_enemy_deaths_per_turn:raise UnsupportedResult('Native tracking finalization has not completed')
 if type(inputs.original_player_squad) is not tuple or len(set(inputs.original_player_squad))!=len(inputs.original_player_squad):raise UnsupportedResult('Ordered original player squad is required')
 units={key:runtime._statistics_unit(key) for key in runtime.units}
 if any(key not in units or units[key].owner!=0 for key in inputs.original_player_squad):raise UnsupportedResult('Original player-squad identities are unavailable')
 scalars=ScalarStatistics(len(inputs.original_player_squad),inputs.maximum_squad_size,inputs.duration_seconds,statistics.player_turn_count,inputs.reinforcements_deployed,moves.successful_evasions,moves.out_of_turn_moves,moves.turn_meter_removed,tracking.most_enemy_deaths_per_turn,moves.special_abilities,tracking.longest_player_crit_streak,statistics.most_damage_per_hit)
 categories=aggregate_categories(statistics.unit_stats,units,[units[key] for key in inputs.original_player_squad])
 return serialize_statistics(effects=runtime.criteria.effects,abilities=runtime.criteria.abilities,categories=categories,scalars=scalars,unit_turns=statistics.turn_counts,category_turn_streaks=tracking.best_category_turn_streaks,category_streaks_before_enemy=tracking.best_category_streaks_before_enemy_turn,ultimate_charges=inputs.ultimate_charges,missing_operations=inputs.missing_operations)
