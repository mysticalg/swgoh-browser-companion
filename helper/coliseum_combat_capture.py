"""Final capture providers bound to a qualified fresh Coliseum request.

Read executed runtime state and observers. These providers do not complete a
battle, assign a score/outcome, admit a finish, or perform any transport.
"""
from copy import deepcopy

import coliseum_records as records
import coliseum_enemy_inputs as enemy_inputs
import coliseum_data_qualification as qualification
import journey_final_state as final_state
import journey_runtime_state as state_capture
import journey_statistics_capture as statistics
from journey_results import duration_seconds
from protocol import decode, first, text


class UnsupportedCapture(ValueError):
    pass


def _require(condition, reason):
    if not condition:
        raise UnsupportedCapture(reason)


def _prior_stars(initial, mission):
    """Read the existing qualified mission's native initial-load progress.

    InitialData62 -> PlayerService.InitializeCampaignProgress19830B0 visits
    every ordinary GameData campaign mission, including ERA. Its exact-key
    lookup UpdateCampaignProgress1983C60 uses HIDDEN0 when no status exists.
    GetCampaignElement1425F10 returns that existing mission before considering
    a parent fallback, so another tier or completed parent cannot supply stars.
    Translate1429260 maps proto5/6/7 to internal3/4/5; FinishBattle19AD5DA..622
    maps only those internal values to one/two/three prior stars (COMPLETE6
    supplies zero). This path requires the already source-qualified boss tree.
    """
    node = mission.get('node') if type(mission) is dict else None
    known = qualification.playable_missions(node) if node in enemy_inputs.ENCOUNTERS else {}
    _require(type(mission) is dict and {'campaign', 'map', 'node', 'difficulty', 'mission'} <= set(mission)
             and mission['campaign'] == 'ERA' and mission['map'] == 'COLISEUM'
             and type(mission['difficulty']) is int
             and mission['difficulty'] == 4 and mission['mission'] in known,
             'Prior stars require the exact qualified current Coliseum mission')
    expected = (mission['campaign'], mission['map'], mission['node'], mission['difficulty'], mission['mission'])
    selected = None
    for raw in initial.get(62, []):
        row = decode(raw)
        identifier = decode(first(row, 1, b''))
        actual = (text(identifier, 1), text(identifier, 2), text(identifier, 3),
                  first(identifier, 4, 0), text(identifier, 5))
        if actual != expected:
            continue
        _require(selected is None and len(row.get(1, [])) == 1 and len(row.get(2, [])) <= 1
                 and all(len(identifier.get(tag, [])) == 1 for tag in range(1, 6)),
                 'Saved current Coliseum mission progress is ambiguous')
        progress = first(row, 2, 1)
        _require(type(progress) is int and 1 <= progress <= 7,
                 'Saved current Coliseum mission progress is unknown')
        selected = progress
    return {5: 1, 6: 2, 7: 3}.get(selected, 0)


def providers(environment, planned, held_initial):
    """Return the three explicit providers expected by coliseum_finish.complete."""
    _require(environment.qualification.get('qualified') is True,
             'Final capture requires a qualified current-data environment')
    _require(planned.get('properCombat') is True and planned.get('combatReady') is False,
             'Final capture requires the actual proper-combat request')
    expected_mission = deepcopy(planned['mission'])
    player_cells = tuple(sorted((dict(id=text(decode(raw), 1), definition=text(decode(raw), 2),
        slot=first(decode(raw), 3), role=first(decode(raw), 12)) for raw in decode(planned['squad'])[1]),
        key=lambda row: row['slot']))
    players = tuple(row['id'] for row in player_cells)
    maximum = environment.qualification['sourceMission']['entryCategoryAllowed']['maximumAllowedUnitQuantity']
    _require(type(maximum) is int and maximum == 5 and len(players) == 5,
             'Actual first entry restriction maximum is unavailable')
    _require(environment.qualification['sourceMission']['id'] == expected_mission['mission'],
             'Prior stars require this qualified existing mission')
    star_override = _prior_stars(held_initial, expected_mission)

    def bound(runtime):
        _require(getattr(runtime, 'native_input_connected', False) is True
                 and runtime.native_input_battle_type == 11
                 and runtime.native_input_mission == expected_mission,
                 'Capture substituted another native battle or mission')
        _require(runtime.native_coliseum_settings == environment.runtime
                 and runtime.native_coliseum_event_window == environment.window,
                 'Capture settings or active event window changed')
        _require(tuple(runtime.native_targeting.members['player']) == players
                 and enemy_inputs.matches_runtime(runtime, expected_mission['node']),
                 'Current native controller membership differs from this fresh request')
        for cell in player_cells:
            metadata = runtime.native_input_units[cell['id']]
            _require(metadata['definition'] == cell['definition'] and metadata['slot'] == cell['slot']
                     and metadata['role'] == cell['role'], 'A requested native actor changed')
        _require(runtime.native_initial_reinforcements == dict(player=(), opponent=()),
                 'Fresh empty native reinforcement membership changed')
        _require(not runtime._pending_death_lifecycle() and runtime._active_tape is None
                 and not runtime._event_depth, 'Native final-capture callbacks remain pending')
        return runtime

    def capture_state_inputs(runtime):
        bound(runtime)

        def entries(side):
            result = []
            for identity in runtime.native_targeting.members[side]:
                unit = runtime.units[identity]
                _require(unit.side == side and unit.summoned is False and unit.transformed is False,
                         'A native factory actor changed owner, summon or transform state')
                result.append(final_state.FactoryEntry(unit=unit,
                    unit_id=runtime._statistics_unit(identity).unit_id, combat_type=unit.combat_type,
                    unit_class=unit.unit_class, summoned=unit.summoned, transformed=unit.transformed,
                    temporary_ownership=False, original_unit_id=None, shield_owner=unit,
                    unscathed=runtime.native_unscathed_latches[identity]))
            return tuple(result)

        return dict(main_players=entries('player'), main_opponents=entries('opponent'),
            encounter_id=runtime.native_current_encounter_id,
            battle_data_encounter_id=runtime.native_battle_data_encounter_id,
            battle_seed=runtime.native_battle_seed, player_reinforcements=(),
            opponent_reinforcements=(), prior_opponent_states=(),
            queries=state_capture.queries_from_native_inputs(runtime,
                unit_speed_fill_max=environment.runtime.values['UnitSpeedFillMax']), pending_operations=())

    def capture_statistics_inputs(runtime):
        bound(runtime)
        _require(all(row.get('kind') != 'ultimate' and not runtime.data['ability'][identity].get('ultimateChargeRequired')
                     for unit in runtime.units.values() for identity, row in unit.abilities.items()),
                 'Ultimate charge statistics require their actual native tracker')
        start, current = runtime.native_coliseum_start_timestamp, runtime.native_coliseum_current_timestamp
        _require(type(start) is int and type(current) is int and start == environment.window.server_time
                 and current >= start, 'Actual synchronized native simulation clock is unavailable')
        # This runner's TimeInfo provider is synchronized server seconds; its
        # clock has no independent server drift/debug offset. Duration is read
        # from that executed clock, independently of score and outcomes.
        duration = duration_seconds(current, start, 0, 0)
        return statistics.CaptureInputs(players, maximum, duration, 0, {}, ())

    def capture_metadata(runtime):
        bound(runtime)
        return dict(star_override_count=star_override, is_editor=False, crash_recovery=False,
                    timed_out=False, pending_operations=(), rounds=(), records=records.records(runtime))

    return dict(capture_state_inputs=capture_state_inputs,
                capture_statistics_inputs=capture_statistics_inputs, capture_metadata=capture_metadata)
