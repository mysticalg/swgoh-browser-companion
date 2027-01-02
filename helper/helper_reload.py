"""Idle-only feature refresh with one owning registry and useful failure details."""
import importlib
import sys
from pathlib import Path


def run(server):
    """Refresh fixed project features and rebuild only the cached preview."""
    phase = 'protocol'
    try:
        protocol = sys.modules.get('protocol')
        if protocol is not None and hasattr(protocol, 'Session'):
            previous = protocol.Session
            importlib.reload(protocol)
            for method in ('rpc', 'active', 'account', 'enrich_profile'):
                setattr(previous, method, getattr(protocol.Session, method))
            if hasattr(protocol.Session, '_rpc'):
                previous._rpc = protocol.Session._rpc
            protocol.Session = previous
        # actions owns the dependency-ordered feature graph. Maintaining a
        # second independently ordered list in the long-lived server left
        # newly added modules stale and could fail before reaching actions.
        phase = 'actions'
        actions = importlib.import_module('actions')
        importlib.reload(actions)
        phase = 'cached preview'
        with server.lock:
            session, profile = server.state.get('session'), server.state.get('profile')
        if session is not None and profile is not None:
            actions.enrich(session._initial, profile)
        with server.lock:
            server.state.update(profile=profile, busy=False, error=None)
    except Exception as failure:
        # Names/locations help diagnose imports without logging account data
        # or arbitrary exception values from a cached account preview.
        locations = []
        trace = failure.__traceback__
        while trace is not None:
            locations.append(f'{Path(trace.tb_frame.f_code.co_filename).name}:{trace.tb_lineno}')
            trace = trace.tb_next
        detail = f'{phase}: {type(failure).__name__} at ' + ' > '.join(locations[-5:])
        operation_log = sys.modules.get('operation_log')
        if operation_log is not None:
            operation_log.emit('Feature update failed · ' + detail, 'warning')
        with server.lock:
            server.state.update(busy=False, error='Feature update failed · ' + detail)


def install():
    """Upgrade an already-running server on its next protocol refresh."""
    server = sys.modules.get('__main__')
    if (server is not None and Path(getattr(server, '__file__', '')).resolve()
            == Path(__file__).with_name('server.py').resolve()
            and callable(getattr(server, 'reload_features', None))):
        # Helpers launched before run-control became optional used a direct
        # dictionary lookup and an unbound exception in the action worker.
        from run_control import Cancelled
        server.Cancelled = Cancelled
        server.state.setdefault('runControl', None)
        server.reload_features = lambda: run(server)
        # The main Handler class survives an idle feature refresh. Adopt the
        # output-only transport fix there as well as on a fresh server start.
        local_http = importlib.import_module('local_http')
        importlib.reload(local_http)
        local_http.configure_running_companion()
