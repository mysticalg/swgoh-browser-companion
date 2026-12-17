"""Connected ordinary character PvE update; no transport or synthetic result.

Every native controller/configuration profile and player input provider remains
explicit. Opponent input and target acquisition use the actual runtime streams.
Unsupported stages stop atomically rather than being skipped or declared won.
"""
from journey_target_selection import TargetHooks, calculate_and_set
import journey_update_runtime as update
import importlib
import journey_speed_runtime as speed
speed=importlib.reload(speed)
import journey_opening_runtime as opening
import journey_encounter_end_runtime as ending
import journey_encounter_route_runtime as routing
import journey_battle_end_runtime as battle_end

class UnsupportedCombatUpdate(ValueError):pass


def calculate_opening_target(runtime, owner, *, weight_set=None, weight_queries=None):
    unit=runtime.units.get(owner)
    streams=getattr(runtime,'native_random_streams',None)
    layout=runtime.native_targeting
    targets=getattr(runtime,'native_opening_targets',None)
    if unit is None or unit.side not in ('player','opponent') or streams is None or layout is None or type(targets) is not dict or owner not in targets:
        raise UnsupportedCombatUpdate('Actual opening controller, current target and source streams are required')
    other='opponent' if unit.side=='player' else 'player'
    ids=layout.members.get(other)
    if type(ids) not in (tuple,list) or any(id not in runtime.units for id in ids):
        raise UnsupportedCombatUpdate('Actual opposing main-controller list is required')
    current=targets[owner]
    if current is not None and (current not in runtime.units or runtime.units[current].side!=other):
        raise UnsupportedCombatUpdate('Actual current target controller is unavailable')
    def set_current(value):
        if value is not None and runtime.units.get(value.id) is not value:
            raise UnsupportedCombatUpdate('Native target setter received a substituted controller')
        targets[owner]=None if value is None else value.id
    selected=calculate_and_set([runtime.units[id] for id in ids],tactic=layout.tactics[unit.side],
        hooks=TargetHooks(lambda actor,stat:actor.stat(stat),lambda:runtime.units.get(targets[owner]),set_current),
        targeting_rng=streams.player_target if unit.side=='player' else streams.opponent_target,
        weight_set=weight_set,weight_queries=weight_queries)
    return None if selected is None else selected.id


def advance_combat_update(runtime, *, speed_profile, opening_profile, round_profile,
                          boundary_profile, opening_options, evaluation,
                          player_move_provider, round_start_subscribers, round_end_observer,
                          loop_suspended, diagnostics_enabled,
                          npc_context_provider=None, npc_options=None,
                          weight_set=None, weight_queries=None, max_states=64,
                          encounter_finish_profile=None, stop_timer=None, stop_before_states=(),
                          post_encounter_observer=None, battle_end_profile=None,
                          player_objective_provider=None, player_context_provider=None,
                          allow_player_basic_fallback=None):
    """Dispatch admitted queued combat/encounter states with real providers.

    Player policy is mandatory, never an invented basic/enemy fallback. A
    single captured leader with an admitted direct start buff uses the native
    opening executor; unsupported/multiple leader graphs still stop atomically.
    Death waits, next-wave loading and unknown states remain explicit boundaries.
    """
    if not callable(round_end_observer) or type(round_start_subscribers) is not tuple:
        raise UnsupportedCombatUpdate('Actual round subscriber list and record observer are required')
    if type(opening_options) is not dict or not {'auto_status','encounter_start_leader_delay','suppress_death_by_unit','leader_contexts','spotlight_type'}<=set(opening_options) or set(opening_options)-{'auto_status','encounter_start_leader_delay','suppress_death_by_unit','leader_contexts','spotlight_type','perform_leader_phase'}:
        raise UnsupportedCombatUpdate('Complete actual opening configuration is required')
    if player_objective_provider is not None:
        if player_move_provider is not None:
            raise UnsupportedCombatUpdate('Supply either explicit player moves or objective-directed input, not both')
        from journey_player_policy import objective_player_provider
        player_move_provider=objective_player_provider(objective_provider=player_objective_provider,
            evaluation=evaluation,auto_status=opening_options['auto_status'],
            allow_basic_fallback=allow_player_basic_fallback,context_provider=player_context_provider)
    elif player_context_provider is not None or allow_player_basic_fallback is not None:
        raise UnsupportedCombatUpdate('Player objective options require the objective-directed input provider')
    if not callable(player_move_provider) or not callable(evaluation):
        raise UnsupportedCombatUpdate('Actual player move and evaluator providers are required')
    options={} if npc_options is None else dict(npc_options)
    if set(options)-{'tree','evaluate_rule','other_module','provider_constants','availability_queries'}:
        raise UnsupportedCombatUpdate('Unknown native NPC provider option')
    if npc_context_provider is not None and not callable(npc_context_provider):
        raise UnsupportedCombatUpdate('Actual NPC context capture provider is required')
    def choose(shadow,owner):
        return calculate_opening_target(shadow,owner,weight_set=weight_set,weight_queries=weight_queries)
    def move(shadow,owner,on_move_type):
        if shadow.units[owner].side=='player':
            return player_move_provider(shadow,owner,on_move_type)
        contexts={}
        if npc_context_provider is not None:
            captured=npc_context_provider(shadow,owner)
            if type(captured) is not tuple or len(captured)!=2:
                raise UnsupportedCombatUpdate('Complete actual NPC context capture is required')
            contexts=dict(primary=captured[0],specials=captured[1])
        before=len(shadow.trace)
        shadow.execute_seeded_native_opponent_move(owner,current_enemy_target=shadow.native_opening_targets[owner],
            evaluation=evaluation,weight_set=weight_set,weight_queries=weight_queries,**contexts,**options)
        selections=[row for row in shadow.trace[before:] if row.get('action')=='native opponent move selected' and row.get('unit')==owner]
        if len(selections)!=1:raise UnsupportedCombatUpdate('Exactly one real NPC selection must complete')
        on_move_type(selections[0]['moveType'])
    native_opening_options=dict(opening_options)
    if native_opening_options.get('perform_leader_phase') is None:
        def execute_supported_leader(shadow,contexts,delay,finished):
            shadow.execute_seeded_start_leader_phase(contexts,delay=delay)
            finished()
        native_opening_options['perform_leader_phase']=execute_supported_leader
    def dispatch(shadow,state):
        if state==29:
            speed.advance_round_start_state(shadow,speed_profile,subscribers=round_start_subscribers)
        elif state==30:
            speed.advance_speed_state(shadow,speed_profile,evaluation=evaluation)
        elif state in (31,32,33,34):
            opening.advance_opening_state(shadow,opening_profile,calculate_target=choose,move_provider=move,evaluation=evaluation,**native_opening_options)
        elif state==35:
            shadow.continue_seeded_native_counter_phase(evaluation=evaluation)
        elif state in (39,44):
            if state==44 and (encounter_finish_profile is None or (shadow.turn_machine.status not in (2,3,4) and shadow.turn_machine.override not in (2,3,4))):
                raise UnsupportedCombatUpdate('Native State44 requires actual terminal status and PvE finish configuration')
            observed=round_end_observer(shadow)
            if type(observed) is not dict or not {'record_index','recording'}<=set(observed) or set(observed)-{'record_index','recording','battle_start_time','read_timestamp','add_round_record'}:
                raise UnsupportedCombatUpdate('Actual round-record state/filter observations are required')
            ending.advance_character_round_end(shadow,round_profile,encounter_finish_profile if state==44 else None,stop_timer=stop_timer,**observed)
        elif state==47:
            if not callable(post_encounter_observer):raise UnsupportedCombatUpdate('Actual post-encounter controller observations/callbacks are required')
            observed=post_encounter_observer(shadow)
            required={'encounter_id','encounter_ids','number_of_encounters','encounter_over','callbacks'}
            if type(observed) is not dict or not required<=set(observed) or set(observed)-required-{'recently_summoned'}:
                raise UnsupportedCombatUpdate('Complete native post-encounter inputs are required')
            routing.advance_encounter_route(shadow,finish_profile=encounter_finish_profile,stop_timer=stop_timer,**observed)
        elif state in (134,135,90,108,114):
            battle_end.advance_battle_outcome(shadow,battle_end_profile)
        elif state in (48,49,50):
            routing.advance_terminal_outcome(shadow)
        elif state in (45,46):
            if encounter_finish_profile is None or (shadow.turn_machine.status not in (2,3,4) and shadow.turn_machine.override not in (2,3,4)):raise UnsupportedCombatUpdate('Actual terminal PvE encounter-end configuration is required')
            ending.advance_encounter_presentation(shadow,boundary_profile)
        elif state in (38,40,41):
            shadow.advance_native_turn_tail(native_rolls=True,boundary=boundary_profile)
        else:raise UnsupportedCombatUpdate('Native queued combat state is not implemented: '+str(state))
    shadow=runtime._copy();entered=None
    if shadow.turn_machine is not None and shadow.turn_machine.immediate_state==42:
        if loop_suspended is not False:raise UnsupportedCombatUpdate('Actual unsuspended immediate encounter-end dispatch is required')
        if encounter_finish_profile is None:raise UnsupportedCombatUpdate('Actual PvE encounter-end configuration is required')
        update.enter_encounter_end(shadow);entered=42
    result=update.advance_update(shadow,loop_suspended=loop_suspended,diagnostics_enabled=diagnostics_enabled,process_state=dispatch,max_states=max_states,stop_before_states=stop_before_states)
    if entered is not None:result['immediateStateExecuted']=entered
    runtime.__dict__.update(shadow.__dict__)
    return result
