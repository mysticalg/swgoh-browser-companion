"""Real elapsed battle time anchored to the accepted entry's server clock."""
import math
import time
import uuid

import job_control
from journey_damage import f32


class UnsupportedLiveClock(ValueError):
    pass

_previous_clock = globals().get('RealtimeClock')


class RealtimeClock:
    provenance = 'synchronized-server-monotonic-v1'

    def __init__(self, start_timestamp):
        if type(start_timestamp) is not int or not 0 <= start_timestamp < (1 << 63):
            raise UnsupportedLiveClock('The accepted entry needs an actual synchronized server timestamp')
        self.start_timestamp = start_timestamp
        self.identity = uuid.uuid4().hex
        self._origin = time.monotonic()
        self.last_frame = -1
        self.last_sample = None

    def elapsed_seconds(self):
        elapsed = time.monotonic() - self._origin
        if not math.isfinite(elapsed) or elapsed < 0:
            raise UnsupportedLiveClock('The real elapsed battle clock moved backwards or became invalid')
        return elapsed

    def current_timestamp(self):
        return self.start_timestamp + math.floor(self.elapsed_seconds())

    def sample(self, frame):
        if type(frame) is not int or frame != self.last_frame + 1:
            raise UnsupportedLiveClock('Live frame samples must follow their actual execution order')
        job_control.checkpoint()
        elapsed = self.elapsed_seconds()
        previous = 0.0 if self.last_sample is None else self.last_sample[0]
        # This bounds idle headless frame polling. Expensive actual callbacks
        # are never compressed into fixed counterfactual time. No sleep is
        # longer than one display frame, and cancellation is checked around it.
        remaining = previous + 1 / 60 - elapsed if self.last_sample is not None else 0
        if remaining > 0:
            time.sleep(remaining)
            job_control.checkpoint()
            elapsed = self.elapsed_seconds()
        if elapsed < previous:
            raise UnsupportedLiveClock('Real battle frames cannot move backwards')
        delta = f32(elapsed - previous)
        sample = (elapsed, delta, self.start_timestamp + math.floor(elapsed))
        self.last_frame = frame
        self.last_sample = sample
        return sample


if _previous_clock is not None:
    for _name, _value in RealtimeClock.__dict__.items():
        if _name not in ('__dict__', '__weakref__', '__module__', '__doc__'):
            setattr(_previous_clock, _name, _value)
    RealtimeClock = _previous_clock
    del _name, _value
del _previous_clock


def validate_runtime(clock, runtime):
    """Retained marker strings alone never establish a live clock binding."""
    if not isinstance(clock, RealtimeClock) or clock.last_sample is None:
        raise UnsupportedLiveClock('The actual live clock instance and executed samples are required')
    if (getattr(runtime, 'native_coliseum_clock_provenance', None) != clock.provenance
            or getattr(runtime, 'native_coliseum_clock_identity', None) != clock.identity
            or getattr(runtime, 'native_coliseum_clock_frame', None) != clock.last_frame
            or getattr(runtime, 'native_coliseum_clock_sample', None) != clock.last_sample
            or runtime.native_coliseum_start_timestamp != clock.start_timestamp
            or runtime.native_coliseum_current_timestamp != clock.last_sample[2]
            or runtime.native_coliseum_elapsed_seconds != clock.last_sample[0]):
        raise UnsupportedLiveClock('The executed runtime differs from the real battle clock')
    current = clock.current_timestamp()
    if current < runtime.native_coliseum_current_timestamp:
        raise UnsupportedLiveClock('The live clock is older than the last executed frame')
    if current >= runtime.native_coliseum_event_window.review_time:
        raise UnsupportedLiveClock('The Coliseum boss window has closed')
    return current


def session_timestamp(session):
    """Advance an actual RPC response timestamp through local preflight work."""
    anchor = getattr(session, '_server_clock_anchor', None)
    if (type(anchor) is not tuple or len(anchor) != 2
            or any(type(value) not in (int, float) or not math.isfinite(value) for value in anchor)
            or anchor[0] <= 0):
        raise UnsupportedLiveClock('A current observed server-clock anchor is required')
    elapsed = time.monotonic() - anchor[1]
    if not math.isfinite(elapsed) or elapsed < 0:
        raise UnsupportedLiveClock('The observed server clock moved backwards')
    return math.floor(anchor[0] + elapsed)
