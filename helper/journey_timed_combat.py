"""Bounded orchestration of existing death waits and combat update components.

This is helper scheduling, not a claim of Unity component order. Callers supply
observed phase/controller order and a fresh evaluator; no outcome is requested.
"""
import math
from journey_damage import f32
from journey_combat_update import advance_combat_update

class UnsupportedTimedCombat(ValueError):pass


def advance_timed_combat(runtime,*,frame_index,now,scaled_delta,phase_order,character_order,combat_options):
    if type(frame_index) is not int or frame_index<0:raise UnsupportedTimedCombat('Explicit monotonic combat frame index is required')
    if runtime.turn_machine is None or runtime.turn_machine.has_quit:raise UnsupportedTimedCombat('An active initialized combat state machine is required')
    previous=getattr(runtime,'native_timed_combat_frame',None)
    if previous is not None and frame_index<=previous:raise UnsupportedTimedCombat('This combat frame was already processed or is older than the current frame')
    if type(phase_order) is not tuple or phase_order not in (('characters','combat'),('combat','characters')):raise UnsupportedTimedCombat('Explicit observed character/combat update order is required')
    if type(character_order) is not tuple or any(type(id) is not str for id in character_order) or len(character_order)!=len(set(character_order)) or set(character_order)!=set(runtime.units):raise UnsupportedTimedCombat('Complete unique observed character-controller update order is required')
    if type(combat_options) is not dict or not callable(combat_options.get('evaluation')):raise UnsupportedTimedCombat('Combat configuration and fresh runtime evaluator are required')
    for value in (now,scaled_delta):
        if type(value) not in (int,float) or not math.isfinite(value) or value<0:raise UnsupportedTimedCombat('Finite nonnegative observed time and scaled delta are required')
    try:now=f32(now);scaled_delta=f32(scaled_delta)
    except OverflowError as error:raise UnsupportedTimedCombat('Native SINGLE frame time is out of range') from error
    if not math.isfinite(now) or not math.isfinite(scaled_delta):raise UnsupportedTimedCombat('Native SINGLE frame time is out of range')
    last=getattr(runtime,'native_timed_combat_time',None)
    if last is not None and now<last:raise UnsupportedTimedCombat('Observed native frame time moved backwards')
    shadow=runtime._copy();shadow.configure_native_death_frame(now=now)
    updated=[];receipt=None
    for phase in phase_order:
        if set(character_order)!=set(shadow.units):raise UnsupportedTimedCombat('Controller membership changed without a new observed update order')
        if phase=='characters':
            for id in character_order:
                state=shadow.native_character_schedulers.get(id)
                if state is None or state.finished:continue
                shadow.advance_native_character_death(id,now=now,scaled_delta=scaled_delta,evaluation=combat_options['evaluation'],native_rolls=True)
                updated.append(id)
        else:
            # Helper inspection boundary: keep the genuine queued/immediate
            # state intact until its required death callbacks have completed.
            # Do not fabricate a finish callback or catch unrelated errors.
            if shadow._pending_death_lifecycle():
                receipt=dict(states=[],yieldedFrame=False,nextState=shadow.turn_machine.next_state,waitingForDeaths=True)
            else:receipt=advance_combat_update(shadow,**combat_options)
    pending=[id for id in character_order if id in shadow.native_character_schedulers and not shadow.native_character_schedulers[id].finished]
    shadow.native_timed_combat_frame=frame_index;shadow.native_timed_combat_time=now
    result=dict(frameIndex=frame_index,characterUpdates=updated,pendingDeaths=pending,combat=receipt,nextState=shadow.turn_machine.next_state,fullCombatReady=False)
    shadow.trace.append(dict(action='timed combat helper step completed',frameIndex=frame_index,now=now,scaledDelta=scaled_delta,phaseOrder=list(phase_order),characterUpdates=updated,pendingDeaths=pending,wholeBattleComplete=False))
    runtime.__dict__.update(shadow.__dict__)
    return result
