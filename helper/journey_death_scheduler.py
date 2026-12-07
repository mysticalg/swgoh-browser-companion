"""CharacterFsm's verified Wait fallback with native frame transition timing.

Only a recorded zero-tween-job path is admitted. Fsm.UpdateState3D778C0 runs
old-state updates once, then drains pending transitions3D76E00. Wait's event
therefore queues the new state; its OnEnter cannot reuse this frame's delta.
This is not a general PlayMaker executor or an automatic clock source.
"""
from dataclasses import dataclass
import math

from journey_damage import f32
from journey_lifecycle import NativeWait


class UnsupportedDeathScheduler(ValueError):
    pass


NATIVE_DEATH_STATES = frozenset((
    'Start Death', 'Check Play Death', 'Play Death', 'Play Death Fade',
    'Death Shake', 'Death Selection', 'Death Spiral', 'Death Crash',
    'Death Crash Skid', 'Dead Idle',
))


def is_playing_death(state):
    """UnitFSMController.get_IsPlayingDeath1046690 exact state names."""
    if not isinstance(state, str):
        raise UnsupportedDeathScheduler('Native active FSM state name is absent')
    return state in NATIVE_DEATH_STATES


@dataclass(frozen=True)
class WaitProfile:
    wait_duration: float
    fade_duration: float
    play_sequence: bool
    successful_tween_jobs: int

    def validate(self):
        if type(self.play_sequence) is not bool:
            raise UnsupportedDeathScheduler('Native PlayDeathSequence binding is absent')
        if type(self.successful_tween_jobs) is not int or self.successful_tween_jobs != 0:
            raise UnsupportedDeathScheduler('Renderer/tween races require their actual scheduler')
        for value in (self.wait_duration, self.fade_duration):
            if type(value) not in (float, int) or not math.isfinite(value):
                raise UnsupportedDeathScheduler('Resolved native per-unit duration is absent')
            if not math.isfinite(f32(value)):
                raise UnsupportedDeathScheduler('Native duration exceeds finite float32')


def renderer_free_wait_profile(wait_duration, fade_duration, play_sequence, *,
                               owner_present, owner_native_loaded,
                               prior_particle_states, prior_line_states):
    """Admit an intentional fresh renderer-free engine owner configuration.

    Materialize.OnEnter1392E6E..1392E91 skips to action Finish for null owner or
    missing native object. Empty prior VFX dictionaries make restoration inert;
    no renderer launch or MaterializeFinished event occurs. The separate Wait
    remains responsible for that transition. This does not describe a live
    original actor unless its inputs were separately observed.
    """
    if type(owner_present) is not bool or type(owner_native_loaded) is not bool:
        raise UnsupportedDeathScheduler('Explicit renderer-free owner state is required')
    if owner_present and owner_native_loaded:
        raise UnsupportedDeathScheduler('Materialize requires actual renderer discovery for this owner')
    if any(type(count) is not int or count != 0 for count in (prior_particle_states, prior_line_states)):
        raise UnsupportedDeathScheduler('Previous materialize visual states require restoration')
    profile = WaitProfile(wait_duration, fade_duration, play_sequence, 0)
    profile.validate()
    return profile


@dataclass
class CharacterWaitScheduler:
    profile: WaitProfile
    state: str = 'Idle-Battle'
    pending: str | None = None
    wait: NativeWait | None = None
    started: bool = False
    finished: bool = False
    in_frame: bool = False

    def _event(self, event):
        destination = {('Play Death', 'FINISHED'): 'Play Death Fade',
                       ('Play Death Fade', 'MaterializeFinished'): 'Dead Idle'}.get((self.state, event))
        if destination is None:
            raise UnsupportedDeathScheduler('Unverified CharacterFsm transition')
        self.pending = destination

    def _drain(self, now, on_finished):
        # Native pendingState140 is a single slot, drained until null. All
        # admitted transitions move forward through this acyclic death path.
        while self.pending is not None:
            self.state, self.pending = self.pending, None
            self.wait = None
            if self.state == 'Dead Idle':
                on_finished()
                self.finished = True
                continue
            if self.state not in ('Play Death', 'Play Death Fade'):
                raise UnsupportedDeathScheduler('Unverified CharacterFsm destination')
            self.wait = NativeWait()
            self.wait.enter(self._duration(), f32(now), lambda: None,
                            lambda: self._event(self._finish_event()))

    def _duration(self):
        return self.profile.wait_duration if self.state == 'Play Death' else self.profile.fade_duration

    def _finish_event(self):
        return 'FINISHED' if self.state == 'Play Death' else 'MaterializeFinished'

    def start(self, now, *, on_started, on_finished):
        self.profile.validate()
        if self.started or self.state != 'Idle-Battle':
            raise UnsupportedDeathScheduler('Character death has already started')
        if not callable(on_started) or not callable(on_finished):
            raise UnsupportedDeathScheduler('Native functional callbacks are required')
        self.state = 'Start Death'
        self.started = True
        on_started()
        self.state = 'Check Play Death'
        self.pending = 'Play Death' if self.profile.play_sequence else 'Dead Idle'
        self._drain(now, on_finished)

    def request(self, now, *, on_started, on_finished):
        # PlayDeath1047970/1048AF0 checks the underlying real FSM predicate
        # before sending the global event. Dead Idle is included intentionally.
        if is_playing_death(self.state):
            return False
        self.start(now, on_started=on_started, on_finished=on_finished)
        return True

    def frame(self, now, delta, *, on_finished):
        self.profile.validate()
        if self.in_frame or not self.started or self.finished or self.wait is None:
            raise UnsupportedDeathScheduler('Character death frame is unavailable')
        if type(delta) not in (float, int) or not math.isfinite(delta) or delta < 0:
            raise UnsupportedDeathScheduler('Actual scaled frame delta is required')
        self.in_frame = True
        try:
            # Queue the event during old-state OnUpdate. Only after its full
            # update/check-finished phase does Fsm.UpdateState drain changes.
            self.wait.update(self._duration(), f32(now), f32(delta), lambda: None,
                             lambda: self._event(self._finish_event()))
            self._drain(now, on_finished)
        finally:
            self.in_frame = False
