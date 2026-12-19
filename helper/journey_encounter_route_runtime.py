"""Actual runtime State47 recovery/carryover/routing; no result transport.

Common controller operations and external audio/event/record subscribers must
be real transactional model callbacks. No unimplemented hook defaults to done.
"""
from dataclasses import replace
import journey_stages as stages
from journey_lifecycle import pending_state,consume_state
from journey_encounter_end_runtime import PveFinishProfile,pve_encounter_finish

class UnsupportedEncounterRoute(ValueError):pass

COMMON=('reset_time_scale','turn_off_manual_targeting','pause_controller_encounter_end_shutdown','hide_current_unit_messaging')
ALLOWED=set(COMMON)|{'play_encounter_victory_audio','encounter_ended','play_defeat_audio','play_draw_audio','record_encounter_result','dispatch_encounter_end_event'}


def advance_encounter_route(runtime, *, encounter_id, encounter_ids, number_of_encounters,
                            encounter_over, finish_profile, callbacks,
                            recently_summoned=None, stop_timer=None):
    """Read effective status AFTER native common operations, then route.

    Encounter IDs/count are actual mode/bucket observations, not the number of
    cells returned in a partial BattleStart packet. Victory recovery is real;
    an empty/unimplemented recovery path is never treated as success.
    """
    machine=runtime.turn_machine
    if runtime.data.get('version')!='0.41.1:e3_sd4ruRxmH3SwIiNsItA' or machine is None or pending_state(machine)!=47 or machine.immediate_state is not None or machine.has_quit:
        raise UnsupportedEncounterRoute('Actual pending version-matched native State47 is required')
    if runtime._pending_death_lifecycle():raise UnsupportedEncounterRoute('Complete native death callbacks before routing')
    if type(encounter_over) is not bool or type(encounter_ids) is not tuple or type(number_of_encounters) is not int:
        raise UnsupportedEncounterRoute('Actual encounter-over flag and complete native bucket metadata are required')
    counts=stages.encounter_counts(encounter_ids);bucket,_=stages.encounter_parts(encounter_id)
    if encounter_id not in encounter_ids or counts.get(bucket)!=number_of_encounters:
        raise UnsupportedEncounterRoute('Native mode count and complete bucket metadata disagree')
    if not isinstance(finish_profile,PveFinishProfile):raise UnsupportedEncounterRoute('Actual PvE finish profile is required')
    finish_profile.validate()
    if type(callbacks) is not dict or set(callbacks)-ALLOWED or any(not callable(callbacks.get(name)) for name in COMMON):
        raise UnsupportedEncounterRoute('All actual common controller operations are required')
    shadow=runtime._copy();consume_state(shadow.turn_machine)
    shadow.native_encounter_over=True;shadow.native_current_encounter_id=encounter_id;shadow.native_number_of_encounters=number_of_encounters
    shadow.trace.append(dict(action='native encounter over set',before=encounter_over,after=True))
    def call(name):
        fn=callbacks.get(name)
        if not callable(fn):raise UnsupportedEncounterRoute('Actual native route callback is unavailable: '+name)
        if fn(shadow) is not True:raise UnsupportedEncounterRoute('Native route callback did not synchronously complete: '+name)
        shadow.trace.append(dict(action='native encounter route callback executed',operation=name))
    for name in COMMON:call(name)
    # Original module finish runs again at47, independently of State44.
    pve_encounter_finish(shadow,finish_profile,stop_timer=stop_timer)
    def mode_metadata():
        current=shadow.native_current_encounter_id;bucket,_=stages.encounter_parts(current)
        if current not in encounter_ids or counts.get(bucket)!=shadow.native_number_of_encounters:raise UnsupportedEncounterRoute('Native mode metadata changed to an unsupported bucket/count')
        return current,shadow.native_number_of_encounters
    current,count=mode_metadata()
    decision=stages.end_decision(shadow.turn_machine.status,shadow.turn_machine.override,current,count)
    shadow.native_encounter_route_status=decision.status
    if decision.process_recovery:
        shadow.process_native_encounter_recovery(native_rolls=True)
        current,count=mode_metadata()
        decision=stages.end_decision(decision.status,0,current,count)
        shadow.native_current_encounter_id=decision.encounter_id
    if decision.continuing:
        players=tuple(shadow.native_targeting.members['player'])
        queues=getattr(shadow,'native_opening_queues',None)
        if type(recently_summoned) is not dict or set(recently_summoned)!=set(players) or type(queues) is not dict or any(id not in queues for id in players):
            raise UnsupportedEncounterRoute('Actual player lifecycle and move queues are required for carryover')
        rows=[]
        for id in players:
            unit=shadow.units[id];action=shadow.action_states[id]
            if type(recently_summoned[id]) is not bool or unit.recently_summoned!=recently_summoned[id] or type(queues[id]) is not list or type(action.queued) is not int or action.queued!=len(queues[id]):
                raise UnsupportedEncounterRoute('Captured player carryover fields disagree with runtime')
            rows.append(stages.PlayerCarryover(id,recently_summoned[id],action.actions,action.maximum,action.move_state,unit.bonus_moves_given,queues[id]))
        for row in stages.clean_player_carryover(rows):
            action=shadow.action_states[row.id]
            shadow.action_states[row.id]=replace(action,actions=row.actions,maximum=row.maximum_actions,move_state=row.move_state,queued=len(row.queued_moves))
            shadow.units[row.id].bonus_moves_given=dict(row.bonus_moves);shadow.native_opening_queues[row.id]=list(row.queued_moves)
        shadow.round_state.turn_count=0;shadow.round_state.move_started=False;shadow.turn_machine.current_unit=None
        call('play_encounter_victory_audio');call('encounter_ended')
    elif decision.status==3:call('play_defeat_audio')
    elif decision.status==4:call('play_draw_audio')
    call('record_encounter_result')
    if decision.process_recovery:call('dispatch_encounter_end_event')
    shadow.turn_machine.next_state=int(decision.state)
    shadow.trace.append(dict(action='native encounter State47 routed',effectiveStatus=decision.status,nextState=int(decision.state),encounterId=shadow.native_current_encounter_id,continuing=decision.continuing,wholeBattleComplete=False))
    runtime.__dict__.update(shadow.__dict__)
    return dict(state=47,nextState=int(decision.state),encounterId=shadow.native_current_encounter_id,continuing=decision.continuing)


def advance_terminal_outcome(runtime):
    """Native queued48/49/50 ->134, without results or transport.

    State50 writes core VICTORY before its second real encounter recovery.
    The route must already have been selected at an admitted State47; no
    caller-supplied desired win/status argument is accepted here.
    """
    machine=runtime.turn_machine
    if runtime.data.get('version')!='0.41.1:e3_sd4ruRxmH3SwIiNsItA' or machine is None or machine.immediate_state is not None or machine.has_quit:
        raise UnsupportedEncounterRoute('Actual version-matched native terminal dispatch is required')
    phase=pending_state(machine)
    expected={48:4,49:3,50:2}
    route_status=getattr(runtime,'native_encounter_route_status',None)
    if phase not in expected or type(route_status) is not int or route_status!=expected[phase]:
        raise UnsupportedEncounterRoute('Actual native State47 outcome route is required')
    if runtime._pending_death_lifecycle():raise UnsupportedEncounterRoute('Complete native death work before terminal dispatch')
    if type(machine.core_status) is not int or machine.core_status not in (0,1,2,3):
        raise UnsupportedEncounterRoute('Actual native core battle status is required')
    if phase==50:
        current=getattr(runtime,'native_current_encounter_id',None)
        count=getattr(runtime,'native_number_of_encounters',None)
        _,index=stages.encounter_parts(current)
        if type(count) is not int or not 1<=count<=(1<<31)-1 or index<=count:
            raise UnsupportedEncounterRoute('Native final encounter boundary has not been reached')
    shadow=runtime._copy();consume_state(shadow.turn_machine)
    shadow.turn_machine.core_status={48:3,49:2,50:1}[phase]
    shadow.trace.append(dict(action='native terminal core status set',state=phase,coreStatus=shadow.turn_machine.core_status))
    if phase==50:shadow.process_native_encounter_recovery(native_rolls=True)
    shadow.turn_machine.next_state=134
    shadow.trace.append(dict(action='native terminal outcome stage executed',state=phase,nextState=134,coreStatus=shadow.turn_machine.core_status,resultSubmitted=False,wholeBattleComplete=False))
    runtime.__dict__.update(shadow.__dict__)
    return dict(state=phase,nextState=134,coreStatus=shadow.turn_machine.core_status,resultSubmitted=False)
