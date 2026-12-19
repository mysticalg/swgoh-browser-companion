"""Source-backed ordinary PvE retreat after a genuinely completed ability.

HandleBattleQuit19ACC30 requests121 without rewriting encounter outcome,
health, counters or pending counter queues. State121 invokes the real finish
builder/send boundary and waits for its callback. No transport lives here.
"""
from dataclasses import dataclass

from journey_results import native_outcome


if 'UnsupportedQuit' not in globals():
    class UnsupportedQuit(ValueError):
        pass


_previous_quit_profile = globals().get('PveQuitProfile')
_previous_quit_submission = globals().get('QuitSubmission')


def is_quitting_state(state):
    """Native enum.ToString().StartsWith('BattleEnd'), exact0.41.1 enum."""
    if type(state) is not int or not -(1 << 31) <= state < 1 << 31:
        raise UnsupportedQuit('Actual signed native battle state is required')
    return 59 <= state <= 136


@dataclass(frozen=True)
class PveQuitProfile:
    battle_type_module: str
    pause_controller: str
    transition_controller: str
    tween_manager: str
    active_tween_count: int
    was_shutdown: bool
    state_guard_on_retreat: bool
    time_ran_out: bool

    def validate(self):
        if (self.battle_type_module, self.pause_controller,
                self.transition_controller, self.tween_manager) != (
                'BattleControllerPveModule', 'BattlePauseNoOpController',
                'NguiTransitionController', 'DG.Tweening.Core.TweenManager'):
            raise UnsupportedQuit('Actual ordinary PvE/no-op-pause/presentation profile is required')
        if type(self.active_tween_count) is not int or self.active_tween_count != 0:
            raise UnsupportedQuit('Actual empty active-tween state is required; tween kill callbacks are not skipped')
        if any(type(value) is not bool for value in (self.was_shutdown,
                self.state_guard_on_retreat, self.time_ran_out)):
            raise UnsupportedQuit('Actual native shutdown/retreat-guard/timer flags are required')
        if self.was_shutdown or self.time_ran_out:
            raise UnsupportedQuit('Only active untimed ordinary PvE retreat is admitted')


@dataclass
class QuitSubmission:
    native_outcome: int
    protocol_outcome: int
    prepared: object
    waiting: bool = True
    completed: bool = False
    error: str | None = None


if _previous_quit_profile is not None:
    _previous_quit_profile.validate = PveQuitProfile.validate
    PveQuitProfile = _previous_quit_profile
if _previous_quit_submission is not None:QuitSubmission = _previous_quit_submission
del _previous_quit_profile, _previous_quit_submission


def _profile(profile):
    if not isinstance(profile, PveQuitProfile):
        raise UnsupportedQuit('Actual native PvE retreat profile is absent')
    profile.validate()


def request_pve_quit(runtime, profile, *, despawn_all_tweens, show_fast_transition):
    """Run admitted HandleBattleQuit over a transactional runtime copy.

    Functional adapters receive the shadow runtime. DespawnAll253D1A0 must
    return the actual zero previous-active count under this restricted empty
    tween profile. Nonempty tween/OnKill dispatch is not inferred as a no-op.
    ShowFastTransition is a synchronous REQUEST;
    its UI loading/animation is not claimed to have completed or awaited.
    No-op pause.HidePauseScreen is a verified empty body. Actual early-quit
    routing preserves outstanding counter queues instead of executing them.
    """
    _profile(profile)
    if any(not callable(callback) for callback in (despawn_all_tweens, show_fast_transition)):
        raise UnsupportedQuit('Functional tween/transition request adapters are required')
    machine = runtime.turn_machine
    if machine is None or machine.has_quit or machine.immediate_state is not None:
        raise UnsupportedQuit('An active ordinary native battle is required')
    if machine.status != 1 or machine.override not in (0, 1) or machine.core_status != 0:
        raise UnsupportedQuit('This path admits actual in-progress retreat, not a requested terminal outcome')
    actor = machine.current_unit
    if actor not in runtime.units or runtime.action_states[actor].move_state != 2:
        raise UnsupportedQuit('Finish the actual current ability callbacks before this restricted retreat')
    if runtime._active_tape is not None or runtime._event_depth or runtime._pending_death_lifecycle():
        raise UnsupportedQuit('Actual effect/death callbacks remain pending')
    if not runtime.criteria.abilities:
        raise UnsupportedQuit('This restricted path requires a genuinely executed player ability')
    if any(runtime.attack_registrations.attacking_units.values()):
        raise UnsupportedQuit('Actual affected-target attack registrations remain pending')
    if runtime.native_move_callbacks is None or runtime.native_move_callbacks.performing:
        raise UnsupportedQuit('Actual special-finished module callbacks remain pending')
    # Reject a stale/invented IN_PROGRESS field when genuine HP progress has
    # already resolved this encounter. No requested WIN/LOSS can override it.
    current = runtime.encounter_checkpoint(current_status=1, module='pve', time_ran_out=False)
    if current['status'] != 1:
        raise UnsupportedQuit('Actual encounter progress is already terminal; use its native end path')
    shadow = runtime._copy(); machine = shadow.turn_machine
    machine.has_quit = True  #19ACC83 precedes the unit-move-started test.
    if shadow.round_state.move_started:
        count = despawn_all_tweens(shadow)
        if type(count) is not int or count != 0:
            raise UnsupportedQuit('Actual nonempty tween teardown requires its complete native kill callbacks')
    shadow.trace.append(dict(action='native no-op pause hide screen'))
    show_fast_transition(shadow)
    # PvE.get_IsPvP=C4F200=false; SetBattleState19A98B0 admits121 even
    # with EnableBattleFsmStateGuardOnRetreat, as its enum startsBattleEnd.
    if profile.state_guard_on_retreat and not is_quitting_state(121):
        raise UnsupportedQuit('Native retreat state was rejected')
    machine.next_state = 121
    outcome = native_outcome(machine.status, machine.override)
    if outcome != 2:
        raise UnsupportedQuit('Actual native state did not derive RETREAT')
    shadow.trace.append(dict(action='native PvE retreat requested', nextState=121,
        nativeOutcome=outcome, protocolOutcome=3, serverFinishSubmitted=False))
    runtime.__dict__.update(shadow.__dict__)
    return dict(nextState=121, nativeOutcome=outcome, protocolOutcome=3,
                hasQuit=True, serverFinishSubmitted=False)


def advance_pve_quit(runtime, profile, *, finish_builder, send_finish):
    """State121: build actual finish inputs, submit once, await real callback.

    finish_builder(runtime, native_outcome=2, protocol_outcome=3,
    submit_results=True, practice_mode=False) must construct the actual current
    state/statistics using the supported finish builder. Its non-null prepared
    value is passed to send_finish(prepared,on_finished,on_failure). Return
    values from send_finish do not establish success: only its real observed
    completion callback requests122. Waiting/repeated calls never resend.
    """
    _profile(profile)
    machine = runtime.turn_machine
    if machine is None or not machine.has_quit:
        raise UnsupportedQuit('A genuine native retreat request must precede State121')
    previous = getattr(runtime, 'native_quit_submission', None)
    if previous is not None:
        return previous
    if machine.next_state != 121 or machine.status != 1 or machine.override not in (0, 1):
        raise UnsupportedQuit('Actual native early-quit State121 is not pending')
    if any(not callable(callback) for callback in (finish_builder, send_finish)):
        raise UnsupportedQuit('Actual finish builder and send boundary are required')
    shadow = runtime._copy(); machine = shadow.turn_machine
    outcome = native_outcome(machine.status, machine.override)
    if outcome != 2:
        raise UnsupportedQuit('Native ongoing state did not derive retreat')
    # PvE.OnBattleFinishRequest1854BB0 calls FinishBattle with these flags.
    prepared = finish_builder(shadow, native_outcome=outcome, protocol_outcome=3,
                              submit_results=True, practice_mode=False)
    if prepared is None:
        raise UnsupportedQuit('Actual finish builder did not produce current state/statistics')
    submission = QuitSubmission(outcome, 3, prepared)
    shadow.native_quit_submission = submission

    def finished():
        if not submission.waiting or submission.completed:
            raise UnsupportedQuit('Duplicate native finish completion is not admitted')
        submission.waiting = False; submission.completed = True
        # Native closure captures121+1, not a later mutable current state.
        machine.next_state = 122
        shadow.trace.append(dict(action='native quit finish callback completed', nextState=122))

    def failed(error):
        if not submission.waiting:
            raise UnsupportedQuit('Duplicate native finish failure is not admitted')
        submission.waiting = False; submission.error = str(error)
        # Failure is exposed, never converted into the success callback.
        shadow.trace.append(dict(action='native quit finish failed', error=str(error)))

    shadow.trace.append(dict(action='native quit finish prepared', nativeOutcome=2,
        protocolOutcome=3, submitResults=True, practiceMode=False))
    # All admissions precede this boundary. No account transport is provided
    # by this module; an offline sender may deliberately keep it pending.
    # Commit the request identity before the send boundary. If the sender
    # raises after transmission, a repeated State121 must NOT create a second
    # request while the first server outcome remains unknown.
    runtime.__dict__.update(shadow.__dict__)
    try:
        send_finish(prepared, finished, failed)
    except Exception as error:
        submission.error = 'Finish send outcome is unknown: ' + str(error)
        shadow.trace.append(dict(action='native quit finish send outcome unknown', error=str(error)))
    return submission
