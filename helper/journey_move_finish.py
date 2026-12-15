"""Native immediate-move onFinish and optional source-bound FIFO continuation.

PerformMove closure1D7A260 writes moveState2, special module callback, then
1C48840 continues a queue/additional move or directly evaluates turn conditions.
Extra-action AI stays guarded; a supplied source-backed queue continuation
owns its dequeued request and actual move execution. Observers are fresh/empty.
"""
from dataclasses import dataclass, field
import journey_turns as turns


class UnsupportedMoveFinish(ValueError):
    pass


@dataclass(frozen=True)
class OrdinaryPveSpecialProfile:
    player_module: str
    opponent_module: str
    audio_system: str

    def validate(self):
        if (self.player_module, self.opponent_module, self.audio_system) != (
                'BattleUnitControllerPvePlayerModule',
                'BattleUnitControllerPveOpponentModule', 'NoOpAudioSystem'):
            raise UnsupportedMoveFinish('Actual ordinary PvE modules and NoOpAudioSystem are required')


@dataclass
class OrdinaryPveSpecials:
    """Real UnitsController limit-break registration under explicit no-op audio.

    Build0.41.1 Register1D80500 appends without deduplication. Deregister1D80610
    removes the FIRST matching controller and ignores Remove's bool result.
    The audio branches depend on resulting COUNT, so removing from an already
    empty list still takes the count-zero audio branch. An optional observer
    records execution of that NoOpAudioSystem boundary; it is not an invented
    combat subscriber or replacement for OnAbilityFinished.
    """

    profile: OrdinaryPveSpecialProfile
    performing: list = field(default_factory=list)
    version: int = 0
    audio_calls: list = field(default_factory=list)

    def _validate(self):
        if not isinstance(self.profile, OrdinaryPveSpecialProfile):
            raise UnsupportedMoveFinish('Actual ordinary PvE special profile is absent')
        self.profile.validate()
        if type(self.performing) is not list or any(type(actor) is not str or not actor for actor in self.performing):
            raise UnsupportedMoveFinish('Actual ordered special-registration list is required')
        if type(self.version) is not int or not -(1 << 31) <= self.version < 1 << 31:
            raise UnsupportedMoveFinish('Native special-registration list version is absent')
        if type(self.audio_calls) is not list:
            raise UnsupportedMoveFinish('No-op audio boundary trace is absent')

    def _actor(self, actor):
        if type(actor) is not str or not actor:
            raise UnsupportedMoveFinish('Actual controller identity is required')

    def _audio(self, operation, observer):
        if observer is not None and not callable(observer):
            raise UnsupportedMoveFinish('No-op audio observer is not callable')
        row = dict(operation=operation, actors=tuple(self.performing), version=self.version,
                   audioSystem='NoOpAudioSystem', returnValue=0)
        self.audio_calls.append(row)
        if observer is not None:
            observer(row)

    def register(self, actor, targets=None, ability=None, *, audio_observer=None):
        """RegisterPlayerUnitPerformingLimitBreak1D80500.

        Native targets/ability arguments are forwarded by the PvE module but
        unused in this body's admitted version. They must not be enumerated,
        interpreted as affected combat units, or used to fabricate a result.
        """
        self._validate(); self._actor(actor)
        if audio_observer is not None and not callable(audio_observer):
            raise UnsupportedMoveFinish('No-op audio observer is not callable')
        self.version = turns.int32(self.version + 1)
        self.performing.append(actor)
        if len(self.performing) == 1:
            self._audio('first special registration', audio_observer)

    def deregister(self, actor, *, audio_observer=None):
        """DeregisterPlayerUnitPerformingLimitBreak1D80610."""
        self._validate(); self._actor(actor)
        if audio_observer is not None and not callable(audio_observer):
            raise UnsupportedMoveFinish('No-op audio observer is not callable')
        removed = actor in self.performing
        if removed:
            self.performing.remove(actor)
            self.version = turns.int32(self.version + 1)
        if not self.performing:
            self._audio('zero special registrations', audio_observer)
        return removed

    def module_started(self, actor, owner, targets=None, ability=None, *,
                       context_present=True, audio_observer=None):
        """PvE player OnLimitBreak1D7AC10; opponent BBB6A0 is empty."""
        self._validate()
        if type(owner) is not int or owner not in (0, 1) or type(context_present) is not bool:
            raise UnsupportedMoveFinish('Actual native owner/context presence is required')
        if owner == 1:
            return
        if not context_present:
            raise UnsupportedMoveFinish('Player OnLimitBreak requires its actual battle context')
        self.register(actor, targets, ability, audio_observer=audio_observer)

    def module_finished(self, actor, owner, *, context_present=True, audio_observer=None):
        """Player OnLimitBreakFinished1D7AC50; null context returns early."""
        self._validate()
        if type(owner) is not int or owner not in (0, 1) or type(context_present) is not bool:
            raise UnsupportedMoveFinish('Actual native owner/context presence is required')
        if owner == 1 or not context_present:
            return
        return self.deregister(actor, audio_observer=audio_observer)


@dataclass(frozen=True)
class FreshAbilityObservers:
    """Intentional new-engine configuration, not a captured live delegate list."""

    fresh_actor: bool
    started_count: int
    finished_count: int

    def validate(self):
        if self.fresh_actor is not True:
            raise UnsupportedMoveFinish('Fresh actor observer configuration is required')
        if any(type(count) is not int or count != 0 for count in (self.started_count, self.finished_count)):
            raise UnsupportedMoveFinish('Nonempty ability observers require actual ordered dispatch')


def finish_empty_queue_move(actor, native_move_type, observers, *, set_move_state,
                            read_actions, special_finished, evaluate, continue_queue=None):
    """Execute the authentic source onFinish boundary after AttackFinished.

    Caller has already run end conditions, WillApplyEffects clear and the
    admitted empty OnAbilityFinished dispatch. It owns rollback on unsupported
    queue/reaction states and supplies the real evaluator/frame inputs.
    """
    if not isinstance(observers, FreshAbilityObservers):
        raise UnsupportedMoveFinish('Explicit fresh ability observers are absent')
    observers.validate()
    if not isinstance(actor, str) or not actor or type(native_move_type) is not int or native_move_type not in (0, 1):
        raise UnsupportedMoveFinish('Only native basic/special immediate moves are admitted')
    if any(not callable(callback) for callback in (set_move_state, read_actions, special_finished, evaluate)):
        raise UnsupportedMoveFinish('Native move-finish callbacks are required')
    set_move_state(actor, 2)
    if native_move_type == 1:
        special_finished(actor)
    row = read_actions(actor)
    if not isinstance(row, turns.ActionState) or row.id != actor or row.move_state != 2:
        raise UnsupportedMoveFinish('Current native action state is absent')
    if row.awaiting_opening:
        raise UnsupportedMoveFinish('Awaiting-opening debug gate is outside this admitted continuation')
    if row.queued != 0:
        if not callable(continue_queue):
            raise UnsupportedMoveFinish('Queued-move dequeue continuation is not implemented')
        return continue_queue(actor)
    if row.additional():
        raise UnsupportedMoveFinish('Additional-action move selection is not implemented')
    return evaluate()
