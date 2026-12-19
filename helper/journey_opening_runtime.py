"""Transactional State31..34 adapter over actual CombatRuntime state.

Native-source helpers remain in journey_opening_stage. This module binds their
queries and callbacks to real local units, RNG, statistics and effects. Target
and move providers are mandatory functional implementations, never guessed
enemy/basic choices. No battle transport, spending or success submission.
"""
from copy import deepcopy

import journey_opening_stage as stage
import journey_reactions as reactions
import journey_turns as turns
from journey_lifecycle import pending_state,consume_state,encounter_may_proceed
from journey_rng import JavaRandom


class UnsupportedOpeningRuntime(ValueError):
    pass


def configure_opening_runtime(runtime, *, targets, queues, all_unit_version):
    """Attach explicit actual fresh controller target/queue fields.

    ActionState's queued count must agree with each actual empty queue. This
    admission intentionally does not restore an unknown live/resumed queue.
    """
    keys = set(runtime.units)
    if type(targets) is not dict or set(targets) != keys:
        raise UnsupportedOpeningRuntime('Actual nullable target state is required for every controller')
    if type(queues) is not dict or set(queues) != keys:
        raise UnsupportedOpeningRuntime('Actual fresh move queues are required for every controller')
    if type(all_unit_version) is not int or not -(1 << 31) <= all_unit_version < 1 << 31:
        raise UnsupportedOpeningRuntime('Native all-controller list version is absent')
    for actor, target in targets.items():
        if target is not None and (target not in runtime.units or runtime.units[target].side == runtime.units[actor].side):
            raise UnsupportedOpeningRuntime('Actual nullable opposing target is invalid')
        if type(queues[actor]) is not list or queues[actor] or runtime.action_states[actor].queued != 0:
            raise UnsupportedOpeningRuntime('Only actual fresh empty move queues are admitted')
    runtime.native_opening_targets = dict(targets)
    runtime.native_opening_queues = deepcopy(queues)
    runtime.native_opening_all_version = all_unit_version


def advance_opening_state(runtime, profile, *, auto_status,
                          encounter_start_leader_delay, suppress_death_by_unit,
                          leader_contexts, calculate_target, move_provider,
                          evaluation, spotlight_type, perform_leader_phase=None):
    """Consume one genuinely pending State31/32/33/34 and commit on success.

    Providers receive the shadow CombatRuntime. calculate_target(runtime,id)
    executes genuine target selection; move_provider(runtime,id,on_move_type)
    executes an admitted actual move (for example the split normal-move API).
    A leader executor receives (runtime,contexts,delay,on_finished). Async or
    unimplemented leader graphs remain guarded; empty phase is permitted only
    when no active/ignored leader context exists. evaluation is the real
    evaluator input dict or a current-observation callable(runtime)->dict.
    """
    # Import lazily to avoid a combat/adaptor module cycle during helper reload.
    import journey_combat as combat

    if not isinstance(profile, stage.OpeningStageProfile):
        raise UnsupportedOpeningRuntime('Actual native opening-stage profile is absent')
    profile.validate()
    if spotlight_type != 'BattleSpotlightNoOpController':
        raise UnsupportedOpeningRuntime('Actual no-op spotlight profile is required')
    if type(auto_status) is not int or auto_status not in (1, 2):
        raise UnsupportedOpeningRuntime('Automatic full/basic-only mode is required; manual selection is separate')
    if any(not callable(value) for value in (calculate_target, move_provider)):
        raise UnsupportedOpeningRuntime('Functional native target and move providers are required')
    if type(leader_contexts) is not tuple:
        raise UnsupportedOpeningRuntime('Actual ordered active leader contexts are required')
    if type(suppress_death_by_unit) is not dict or set(suppress_death_by_unit) != set(runtime.units):
        raise UnsupportedOpeningRuntime('Actual per-controller death suppression state is required')
    if any(type(flag) is not bool for flag in suppress_death_by_unit.values()):
        raise UnsupportedOpeningRuntime('Actual per-controller death suppression flags are absent')
    machine = runtime.turn_machine
    if machine is None or machine.immediate_state is not None or machine.has_quit:
        raise UnsupportedOpeningRuntime('An ordinary pending native opening state is required')
    source = pending_state(machine)
    if source not in (31, 32, 33, 34, 36) or machine.current_unit not in runtime.units:
        raise UnsupportedOpeningRuntime('Native opening/wait state and current controller are not pending')
    for name in ('native_opening_targets', 'native_opening_queues', 'native_opening_all_version'):
        if not hasattr(runtime, name):
            raise UnsupportedOpeningRuntime('Configure actual opening target/queue fields first')

    shadow = runtime._copy()
    machine, round_state, actions = shadow.turn_machine, shadow.round_state, shadow.action_states
    members = tuple(shadow.units)
    consume_state(machine)
    shadow._event_budget = 4096
    if source == 34:
        if not isinstance(shadow.native_rng, JavaRandom):
            raise UnsupportedOpeningRuntime('Actual native battle RNG is required for the action draw')
        if shadow.battle_statistics is None or shadow.battle_tracking is None:
            raise UnsupportedOpeningRuntime('Complete native turn and tracking statistics are required')
        if type(shadow.native_ability_context) is not dict or type(shadow.native_ability_context.get('counterWindowOpen')) is not bool:
            raise UnsupportedOpeningRuntime('Actual native character-ability counter context is required')
        if shadow.native_targeting is None:
            raise UnsupportedOpeningRuntime('Actual native main-squad targeting layout is required')
        order = shadow.native_targeting.enemy_order(shadow.units, machine.current_unit)
        shadow._active_tape = combat.SeededAbilityDecisions(shadow.native_rng, shadow.trace)
        shadow._counter_frame = reactions.CounterFrame(machine.current_unit, {}, order,
            window=False, targeting=shadow.native_targeting)
    elif source == 36:
        if not isinstance(shadow.native_rng, JavaRandom) or shadow._counter_frame is None:
            raise UnsupportedOpeningRuntime('Retained native SOT counter frame and RNG are required for State36')
        shadow._active_tape = combat.SeededAbilityDecisions(shadow.native_rng, shadow.trace)

    views = {}
    for key, unit in shadow.units.items():
        views[key] = stage.OpeningUnit(key, 0 if unit.side == 'player' else 1,
            unit.unit_class, unit.health, unit.fled, unit.action_count_min,
            unit.action_count_max, suppress_death_by_unit[key], unit.bonus_moves_given,
            shadow.native_opening_queues[key], unit.speed_fill, unit.speed_overflow,
            shadow.native_opening_targets[key])
    context = stage.OpeningContext(views[machine.current_unit], list(views.values()), shadow.native_opening_all_version)

    def pull():
        # A real provider may use a transactional CombatRuntime API, replacing
        # dictionaries/objects on shadow. Keep the helper's owned references
        # attached, then refresh actual HP/targets after reactions and moves.
        if tuple(shadow.units) != members:
            raise UnsupportedOpeningRuntime('Opening-time controller creation/removal is not implemented')
        if shadow.turn_machine is not machine:
            machine.__dict__.update(shadow.turn_machine.__dict__); shadow.turn_machine = machine
        if shadow.round_state is not round_state:
            round_state.__dict__.update(shadow.round_state.__dict__); shadow.round_state = round_state
        if shadow.action_states is not actions:
            actions.clear(); actions.update(shadow.action_states); shadow.action_states = actions
        for key, view in views.items():
            unit = shadow.units[key]
            view.health, view.fled = unit.health, unit.fled
            view.speed_fill, view.speed_overflow = unit.speed_fill, unit.speed_overflow
            view.bonus_moves_given = unit.bonus_moves_given
            view.queued_moves = shadow.native_opening_queues[key]
            view.enemy_target = shadow.native_opening_targets[key]
        if machine.current_unit not in views:
            raise UnsupportedOpeningRuntime('Actual current controller disappeared during opening')
        context.current_unit = views[machine.current_unit]

    def push():
        for key, view in views.items():
            shadow.units[key].speed_fill, shadow.units[key].speed_overflow = view.speed_fill, view.speed_overflow
            shadow.native_opening_targets[key] = view.enemy_target

    def request(state, next_state):
        state.next_state = next_state
        shadow.trace.append(dict(action='native opening state requested', state=next_state))

    def event(number):
        shadow.trace.append(dict(action='native no-op game event', eventId=number))

    def leader(delay, finished):
        ignored = any('unverified leader selection' in value for value in getattr(shadow, 'initialization_blockers', ()))
        active = tuple((unit.id, key) for unit in shadow.units.values()
                       for key, row in unit.abilities.items() if row.get('kind') == 'leader')
        if not leader_contexts:
            if active or ignored:
                raise UnsupportedOpeningRuntime('An active or ignored native leader graph cannot be treated as an empty phase')
            finished(); return
        if not callable(perform_leader_phase):
            raise UnsupportedOpeningRuntime('Active native leader execution is not implemented')
        perform_leader_phase(shadow, leader_contexts, delay, finished)
        pull()

    if source in (31, 32, 33):
        continuation = stage.prelude_state(profile, machine, context, source, round_state.turn_count,
            encounter_start_leader_delay=encounter_start_leader_delay,
            perform_leader_phase=leader, send_game_event=event, request_state=request)
        if continuation.completion_count != 1:
            raise UnsupportedOpeningRuntime('Native asynchronous/repeated leader completion is not admitted')
        receipt = dict(state=source, boundary='completed prelude', nextState=machine.next_state)
    else:
        def auto():
            # StartUnitTurn19B12AB writes CounterAttacksPending(+A1) before
            # querying auto mode. ApplyAttackDamage1C497F3 reads that SAME
            # native field, so SOT effects participate in the actual window.
            # Preserve any counters they queue for the later State35 phase.
            shadow._counter_frame.window = round_state.counter_pending
            shadow.native_ability_context['counterWindowOpen'] = round_state.counter_pending
            return auto_status

        def stats(actor):
            round_state.turn_owner = actor.id
            if shadow.native_death_mode is not None:
                shadow.death_statistics.turn_started()
            identity = shadow._statistics_unit(actor.id)
            shadow.battle_statistics.turn_started(identity)
            shadow.battle_statistics.finalize_enemy_deaths()
            shadow.battle_tracking.turn_started(identity)

        def draw(bound):
            before = shadow.native_rng.seed
            value = shadow.native_rng.next_int(bound)
            shadow.trace.append(dict(action='native random draw', kind='actionBudget',
                bound=bound, roll=value, stateBefore=before, stateAfter=shadow.native_rng.seed))
            return value

        def condition(number, actor):
            shadow._emit(number, actor.id); pull()

        def target(actor):
            result = calculate_target(shadow, actor.id); pull()
            if result is not None and (result not in shadow.units or shadow.units[result].side == shadow.units[actor.id].side):
                raise UnsupportedOpeningRuntime('Target provider returned an invalid opposing controller')
            return result

        def evaluate():
            push()
            data = evaluation(shadow) if callable(evaluation) else evaluation
            if type(data) is not dict:
                raise UnsupportedOpeningRuntime('Actual native evaluator observations are required')
            result = shadow._evaluate_turn_conditions(**data); pull(); return result

        def do_move(actor, on_move_type):
            push()
            result = move_provider(shadow, actor.id, on_move_type)
            pull(); return result

        def opening_move():
            push()
            result = stage.start_player_opening_move(profile, machine, round_state, context, actions,
                hide_current_messaging=lambda: shadow.trace.append(dict(action='native no-op hide current messaging')),
                start_ability_view=lambda: shadow.trace.append(dict(action='native no-op start ability view')),
                is_stunned=lambda actor: reactions.stunned(shadow.units[actor.id]),
                do_move=do_move, send_game_event=event, evaluate_turn=evaluate)
            pull(); return result

        def trigger():
            # ManualTurnEligable1D880D0: null current=>true, else owner0.
            result = stage.trigger_opening_turn(profile, machine, context,
                read_auto_status=auto,
                manual_turn_eligible=lambda: machine.current_unit is None or shadow.units[machine.current_unit].side == 'player',
                is_stunned=lambda actor: reactions.stunned(shadow.units[actor.id]),
                start_ability_select=lambda: (_ for _ in ()).throw(UnsupportedOpeningRuntime('Manual input selection is not admitted')),
                notify_speed=lambda actor: shadow.trace.append(dict(action='native no-op speed notification', unit=actor.id)),
                start_player_move=opening_move)
            push(); return result

        def active(value):
            shadow.native_active_unit_stunned = value

        if source == 36:
            observed = evaluation(shadow) if callable(evaluation) else evaluation
            if type(observed) is not dict or not {'views', 'shutdown', 'portrait_animating'} <= set(observed):
                raise UnsupportedOpeningRuntime('Actual native State36 readiness observations are required')
            ready = encounter_may_proceed(
                [shadow.units[key] for key in shadow.native_targeting.members['player']],
                [shadow.units[key] for key in shadow.native_targeting.members['opponent']],
                observed['views'], shutdown=observed['shutdown'], current_status=machine.status,
                current_unit=machine.current_unit, portrait_animating=observed['portrait_animating'])
            receipt = stage.resume_waiting_for_revive(profile, machine, context, source, may_proceed=ready,
                trigger_turn_started=trigger, request_state=request)
        else:
            receipt = stage.start_unit_turn(profile, machine, round_state, context, actions,
                set_active_unit_stunned=active, read_auto_status=auto,
                show_actor_turn=lambda actor, manual: shadow.trace.append(dict(action='native no-op actor turn view', unit=actor.id, manual=manual)),
                record_turn_statistics=stats, next_int=draw, dispatch_condition=condition,
                calculate_current_target=target, trigger_turn_started=trigger, request_state=request)
        push()
        receipt = dict(state=source, **receipt, nextState=machine.next_state)
    shadow.trace.append(dict(action='native opening state executed', **receipt, wholeBattleComplete=False))
    shadow._active_tape = None
    if source in (31, 32, 33) or not round_state.move_started and machine.next_state != 36:
        shadow._counter_frame = None
    runtime.__dict__.update(shadow.__dict__)
    return receipt
