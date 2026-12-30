"""Opt-in one-shot owner-thread phase timings for account previews.

The fixed repository work flag is consumed atomically. Its contents are never
read. Fixed phase labels and aggregate clocks are the only reported data.
No global profiling hooks, arguments, results, exceptions or session data.
"""
import os
import threading
import time
from contextvars import ContextVar
from pathlib import Path

_WORK = Path(__file__).resolve().parent.parent / 'work'
_FLAG = 'profile-next-enrich.flag'
_REPORT = 'preview-profile.json'
_CLAIM_LOCK = threading.Lock()
_ACTIVE = ContextVar('account_preview_phase_timer', default=None)
_PHASES = frozenset(('galacticPower', 'portraitId', 'freeUnavailable', 'eraArena',
                     'modStorage', 'fleet', 'shipBlueprintOffers', 'fleetProgress', 'battleSimulations', 'wars', 'guildActivities',
                     'farming', 'shopOffers', 'conquest', 'conquestRefill',
                     'relicFarming', 'legendGoals', 'legendUpgrades',
                     'objectives', 'questCombat', 'questUpgradePreview'))


def _claim():
    # Rename consumes the source flag in one filesystem operation; the lock
    # also serializes Windows workers while the claimed file is cleaned up.
    # A later explicitly created flag arms a later build.
    with _CLAIM_LOCK:
        try:
            flag = _WORK / _FLAG
            if not flag.is_file():
                return False
            import uuid
            claimed = _WORK / ('.profile-next-enrich.' + uuid.uuid4().hex + '.claimed')
            os.rename(flag, claimed)
        except OSError:
            return False
        try:
            claimed.unlink()
        except OSError:
            pass
        return True


def _clock():
    return time.perf_counter(), time.thread_time()


class _Collector:
    def __init__(self):
        self.owner = threading.current_thread()
        self.phases = {}
        self.depth = 0
        self.closed = False


def _timing(name, calls, wall, cpu):
    return dict(name=name, calls=calls, wallSeconds=round(max(0, wall), 6),
                threadCPUSeconds=round(max(0, cpu), 6))


def _report(collector, started, finished):
    wall, cpu = finished[0] - started[0], finished[1] - started[1]
    rows = [_timing(name, *values) for name, values in collector.phases.items()]
    rows.sort(key=lambda row: (-row['wallSeconds'], row['name']))
    measured_wall = sum(values[1] for values in collector.phases.values())
    measured_cpu = sum(values[2] for values in collector.phases.values())
    return dict(callback=_timing('enrichProfile', 1, wall, cpu), phases=rows,
                outsidePhases=_timing('outsideNamedPhases', 1, wall - measured_wall, cpu - measured_cpu))


def _write_report(report):
    import json
    import uuid
    temporary = _WORK / ('.preview-profile.' + uuid.uuid4().hex + '.tmp')
    try:
        with temporary.open('x', encoding='utf-8') as stream:
            json.dump(report, stream, allow_nan=False, separators=(',', ':'))
            stream.write('\n')
        os.replace(temporary, _WORK / _REPORT)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def measure(name, callback, *args, **kwargs):
    collector = _ACTIVE.get()
    if (collector is None or collector.closed or collector.owner is not threading.current_thread()
            or collector.depth or type(name) is not str or name not in _PHASES):
        return callback(*args, **kwargs)
    try:
        started = _clock()
    except Exception:
        return callback(*args, **kwargs)
    # Count only outer named fields; nested measurements must not double-count
    # their time in the callback-minus-fields remainder.
    collector.depth += 1
    try:
        return callback(*args, **kwargs)
    finally:
        collector.depth -= 1
        try:
            finished = _clock()
            row = collector.phases.setdefault(name, [0, 0.0, 0.0])
            row[0] += 1
            row[1] += max(0, finished[0] - started[0])
            row[2] += max(0, finished[1] - started[1])
        except BaseException:
            pass  # Timing must not replace the callback's result/exception.


def _finish(collector, token, started):
    collector.closed = True
    try:
        report = _report(collector, started, _clock())
    except BaseException:
        report = None
    finally:
        try:
            _ACTIVE.reset(token)
        except BaseException:
            pass
    if report is not None:
        try:
            _write_report(report)
        except BaseException:
            pass  # Diagnostic failures never change account-job behavior.


def run(callback, *args, **kwargs):
    if not _claim():
        return callback(*args, **kwargs)
    try:
        collector = _Collector()
        started = _clock()
        token = _ACTIVE.set(collector)
    except Exception:
        return callback(*args, **kwargs)
    try:
        return callback(*args, **kwargs)
    finally:
        _finish(collector, token, started)
