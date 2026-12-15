"""Opt-in one-shot function timings for local account preview construction.

The fixed repository work flag is consumed atomically. Its contents are never
read. Reports contain only bounded function metadata, never arguments, return
values, exceptions, locals, profiles or session records.
"""
import os
import threading
from pathlib import Path

_WORK = Path(__file__).resolve().parent.parent / 'work'
_FLAG = 'profile-next-enrich.flag'
_REPORT = 'preview-profile.json'
_LIMIT = 80
_CLAIM_LOCK = threading.Lock()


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


def _new_profiler():
    # Unarmed builds do not import or initialize the profiler.
    import cProfile
    return cProfile.Profile()


def _rows(profiler):
    rows = []
    for entry in profiler.getstats():
        code = entry.code
        if isinstance(code, str):
            filename, function, line = '~', code, 0
        else:
            filename = code.co_filename.replace('\\', '/').rsplit('/', 1)[-1]
            function, line = code.co_name, code.co_firstlineno
        rows.append(dict(filename=filename[:240], function=function[:240], line=line,
                         calls=entry.callcount, selfSeconds=entry.inlinetime,
                         cumulativeSeconds=entry.totaltime))
    rows.sort(key=lambda row: (-row['cumulativeSeconds'], -row['selfSeconds'],
                               row['filename'], row['line'], row['function']))
    for row in rows[:_LIMIT]:
        row['selfSeconds'] = round(row['selfSeconds'], 6)
        row['cumulativeSeconds'] = round(row['cumulativeSeconds'], 6)
    return rows[:_LIMIT]


def _write_report(profiler):
    import json
    import uuid
    temporary = _WORK / ('.preview-profile.' + uuid.uuid4().hex + '.tmp')
    try:
        with temporary.open('x', encoding='utf-8') as stream:
            json.dump(dict(functions=_rows(profiler)), stream, allow_nan=False,
                      separators=(',', ':'))
            stream.write('\n')
        os.replace(temporary, _WORK / _REPORT)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def _finish(profiler):
    try:
        profiler.disable()
        _write_report(profiler)
    except BaseException:
        # Diagnostics must never replace the callback's result or exception,
        # including the helper's BaseException-based controlled boundaries.
        pass


def run(callback, *args, **kwargs):
    if not _claim():
        return callback(*args, **kwargs)
    try:
        profiler = _new_profiler()
        profiler.enable()
    except Exception:
        return callback(*args, **kwargs)
    try:
        return callback(*args, **kwargs)
    finally:
        _finish(profiler)
