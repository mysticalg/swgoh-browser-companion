"""Single-call native map handoff; never persisted or accepted from a payload."""
from time import monotonic
import job_control
from protocol import text

_IDENTITY=('eventId','mapId','matchId','round','opponentId','startsAt','endsAt')


def _server_clock(session,profile):
    observed=max(profile.get('serverTime',0),getattr(session,'server_time',0))
    sampled=monotonic()
    return lambda: max(getattr(session,'server_time',0),observed+max(0,monotonic()-sampled))


def _scope(session):
    local=getattr(session,'_smart_snapshot',None)
    job=job_control.current()
    initial=getattr(session,'_initial',None)
    if (local is None or getattr(local,'session',None) is not session
        or not getattr(local,'valid',False) or not getattr(local,'end_only',False)
        or not isinstance(initial,dict) or not isinstance(job,dict)
        or not isinstance(job.get('id'),str) or not job['id']):
        return None
    profile=getattr(local,'profile',None)
    revision=profile.get('snapshotRevision') if isinstance(profile,dict) else None
    if not revision or not text(initial,1):
        return None
    maps=tuple(initial.get(56,()))
    if not all(type(raw) is bytes for raw in maps):
        return None
    return (local,job,initial,job['id'],text(initial,1),local.revision,local.serial,
            local.stats['remoteSnapshots'],revision,maps)


class _FreshStatus:
    def __init__(self,session,scope,raw,match,clock):
        self._session=session
        self._scope=scope
        self._raw=raw
        self._identity=tuple(match.get(key) for key in _IDENTITY)
        self._clock=clock
        self._consumed=False

    def _current(self,session,profile,match=None):
        current=_scope(session)
        if (session is not self._session or current is None
            or any(current[i] is not self._scope[i] for i in (0,1,2))
            or current[3:]!=self._scope[3:]
            or profile.get('snapshotRevision')!=self._scope[8]
            or match is not None and tuple(match.get(key) for key in _IDENTITY)!=self._identity):
            return None
        import grand_arena as ga
        rows=ga.overview({4:self._raw},current[4],self._clock())
        selected=next((row for row in rows if row['active'] and row['phaseCode']==2),None)
        return selected if selected and tuple(selected.get(key) for key in _IDENTITY)==self._identity else None


def _capture(session,profile,response,match,clock):
    scope=_scope(session)
    raw=tuple(response.get(4,()))
    if scope is None or not match or not match.get('active') or match.get('phaseCode')!=2 or not raw or not all(type(row) is bytes for row in raw):
        return None
    return _FreshStatus(session,scope,raw,match,clock)


def _take(value,session,profile):
    if type(value) is not _FreshStatus or value._consumed:
        return None,None
    value._consumed=True
    match=value._current(session,profile)
    return (value,match) if match else (None,None)


def _still_current(value,session,profile,match):
    return type(value) is _FreshStatus and value._current(session,profile,match) is not None
