"""Read-only SSE over the existing bounded public log, independent of /api/status.

The owner installs at its safe-idle feature-load boundary. This module never
starts a listener, touches server.state, retains a Session, or calls the game.
"""
import json
import math
import re
import select
import socket
import sys
import time
import uuid
from urllib.parse import parse_qs, urlsplit

import operation_log
import operation_progress
from web_origin import trusted

PATH = '/api/operation-log/stream'
SCHEMA = 1
MAX_SEQUENCE = 9007199254740991  # Browser-safe integer cursor.
MAX_BATCH = 40
POLL_SECONDS = .1
PROGRESS_SECONDS = .4
KEEPALIVE_SECONDS = 10.
WRITE_TIMEOUT_SECONDS = 2.
_generation = globals().get('_generation') or uuid.uuid4().hex
_CREDENTIAL = re.compile(r'(?i)\b(authid|token|authorization|password|cookie)\s*[:=]\s*[^\s,;]+')


def capability():
    return dict(schema=SCHEMA, supported=True, path=PATH, generation=_generation)


def _text(value, limit=800):
    if not isinstance(value, str):
        return None
    value = re.sub(r'https?://[^\s]+', '[endpoint]', value[:limit])
    return _CREDENTIAL.sub(r'\1=[redacted]', value)


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _sequence(value):
    return type(value) is int and 0 <= value <= MAX_SEQUENCE


def _fields(value, texts=(), numbers=(), booleans=()):
    if not isinstance(value, dict):
        return {}
    out = {key: _text(value[key]) for key in texts if isinstance(value.get(key), str)}
    out.update({key: value[key] for key in numbers if _number(value.get(key))})
    out.update({key: value[key] for key in booleans if type(value.get(key)) is bool})
    return out


def public_progress(value):
    """Allowlist the compact public progress contract, never an arbitrary tree."""
    if not isinstance(value, dict):
        return None
    out = _fields(value, ('id', 'title', 'current', 'etaBasis', 'error'),
                  ('startedAt', 'sampledAt', 'elapsedSeconds', 'percent', 'etaSeconds', 'requests'),
                  ('running',))
    for key in ('current', 'error', 'percent', 'etaSeconds'):
        if key in value and value[key] is None:
            out[key] = None
    if isinstance(value.get('path'), list):
        out['path'] = [_text(item, 500) for item in value['path'][:32] if isinstance(item, str)]
    if isinstance(value.get('lastRequest'), dict):
        out['lastRequest'] = _fields(value['lastRequest'], ('method', 'purpose'),
                                     ('startedAt', 'durationSeconds'), ('inFlight',))
    if isinstance(value.get('stage'), dict):
        out['stage'] = _fields(value['stage'], numbers=('completed', 'total'))
    return out


def public_row(value):
    out = _fields(value, ('message', 'level', 'category', 'accountName', 'accountCode', 'receiptId'),
                  ('id', 'time'))
    if isinstance(value.get('rewardItems'), list):
        out['rewardItems'] = []
        for item in value['rewardItems'][:80]:
            if not isinstance(item, dict):
                continue
            reward = _fields(item, ('id', 'name', 'icon', 'category', 'direction', 'receiptId'),
                             ('quantity', 'bonus', 'balance', 'type'))
            if isinstance(item.get('loggedClaims'), list):
                reward['loggedClaims'] = [_fields(claim, ('id',), ('quantity', 'bonus'))
                                          for claim in item['loggedClaims'][:80] if isinstance(claim, dict)]
            out['rewardItems'].append(reward)
    if isinstance(value.get('progress'), dict):
        out['progress'] = public_progress(value['progress'])
    return out


def read_batch(snapshot, after=0, generation=None):
    """Pure bounded cursor projection. Reset precedes retained rows after a gap."""
    rows = sorted((row for row in snapshot[-400:] if isinstance(row, dict)
                   and _sequence(row.get('id')) and row['id'] > 0), key=lambda row: row['id'])
    oldest, latest = (rows[0]['id'], rows[-1]['id']) if rows else (0, 0)
    reason = ('generation-changed' if generation and generation != _generation else
              'sequence-reset' if after > latest else
              'history-missed' if after and oldest > after + 1 else None)
    reset = None
    if reason:
        after = max(0, oldest - 1)
        reset = dict(schema=SCHEMA, generation=_generation, reason=reason,
                     afterSequence=after, availableFrom=oldest, latestSequence=latest)
    fresh = [public_row(row) for row in rows if row['id'] > after][:MAX_BATCH]
    cursor = fresh[-1]['id'] if fresh else after
    return reset, dict(schema=SCHEMA, generation=_generation, rows=fresh,
                       afterSequence=cursor, latestSequence=latest, hasMore=cursor < latest)


def _cursor(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{1,16}', value):
        raise ValueError('Invalid stream cursor')
    result = int(value)
    if not _sequence(result):
        raise ValueError('Invalid stream cursor')
    return result


def request_cursor(handler, parsed):
    query = parse_qs(parsed.query, keep_blank_values=True, max_num_fields=3)
    if set(query) - {'after', 'generation'} or any(len(values) != 1 for values in query.values()):
        raise ValueError('Invalid stream query')
    after = _cursor(query.get('after', ['0'])[0])
    # EventSource's reconnect header wins over its original, now-stale URL.
    if handler.headers.get('Last-Event-ID'):
        after = _cursor(handler.headers['Last-Event-ID'])
    generation = query.get('generation', [None])[0]
    if generation is not None and not re.fullmatch(r'[a-f0-9]{32}', generation):
        raise ValueError('Invalid stream generation')
    return after, generation


def _write(handler, event, value, cursor=None):
    lines = ([f'id: {cursor}'] if cursor is not None else []) + [f'event: {event}',
            'data: ' + json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)]
    handler.wfile.write(('\n'.join(lines) + '\n\n').encode('utf-8'))
    handler.wfile.flush()


def _disconnected(connection):
    # Notice FIN/RST promptly even when the log is quiet. Never read requests or
    # retain their bytes; SSE dedicates this connection until it closes.
    ready, _, _ = select.select([connection], [], [], 0)
    if not ready:
        return False
    connection.recv(1, socket.MSG_PEEK)
    return True


def serve(handler, after=0, generation=None):
    handler.close_connection = True
    try:
        handler.connection.settimeout(WRITE_TIMEOUT_SECONDS)
        handler.send_response(200)
        handler.send_header('Content-Type', 'text/event-stream; charset=utf-8')
        handler.send_header('Cache-Control', 'no-store')
        handler.send_header('X-Accel-Buffering', 'no')
        handler.end_headers()
        handler.wfile.write(b': operation-log stream\n\n')
        handler.wfile.flush()
        last_write = time.monotonic()
        progress_due = 0.
        progress_key = object()
        while not _disconnected(handler.connection):
            # Each source releases its own short snapshot lock before returning.
            # There is no server.state access, lock, RPC, disk IO or full render.
            try:
                reset, batch = read_batch(operation_log.snapshot(), after, generation)
            except Exception:
                _write(handler, 'unavailable', dict(schema=SCHEMA, reason='snapshot-unavailable'))
                return
            generation = _generation
            if reset:
                _write(handler, 'reset', reset, reset['afterSequence'])
                after = reset['afterSequence']
                last_write = time.monotonic()
            if batch['rows']:
                _write(handler, 'rows', batch, batch['afterSequence'])
                after = batch['afterSequence']
                last_write = time.monotonic()
            now = time.monotonic()
            if now >= progress_due:
                try:
                    progress = public_progress(operation_progress.snapshot())
                except Exception:
                    _write(handler, 'unavailable', dict(schema=SCHEMA, reason='progress-unavailable'))
                    return
                # Elapsed/sampled timestamps alone do not need 400ms re-renders.
                key = json.dumps({k: v for k, v in (progress or {}).items()
                                  if k not in ('sampledAt', 'elapsedSeconds', 'etaSeconds')}, sort_keys=True)
                if key != progress_key:
                    _write(handler, 'progress', dict(schema=SCHEMA, generation=_generation,
                                                   operationProgress=progress))
                    progress_key = key
                    last_write = time.monotonic()
                progress_due = now + PROGRESS_SECONDS
            if now - last_write >= KEEPALIVE_SECONDS:
                handler.wfile.write(b': keepalive\n\n')
                handler.wfile.flush()
                last_write = now
            # Drain a retained backlog immediately in <=40-row frames. The next
            # fresh snapshot is still bounded to the producer's existing 400.
            if not batch['hasMore']:
                time.sleep(POLL_SECONDS)
    except (OSError, ValueError):
        # BrokenPipe, ConnectionReset, socket timeout and closed-socket select.
        # Account workers/listener lifecycle are deliberately untouched.
        return


def install(server=None):
    """Wrap existing Handler once. Call only at the owner's safe-idle boundary.

    Return True when installed, False if absent/already installed. No restart,
    worker, timer, listener, state binding or account action is created here.
    Install before status_transport (or reload that outer projection afterwards)
    so its optional compact-v1 route also receives the capability.
    """
    server = server or sys.modules.get('__main__')
    if not hasattr(server, 'Handler'):
        return False
    handler = server.Handler
    if handler.__dict__.get('_operation_log_stream_schema') == SCHEMA:
        return False
    original = handler.do_GET

    def do_GET(self):
        parsed = urlsplit(self.path)
        if parsed.path == PATH:
            if not self.allowed():
                return self.reply({'error': 'Invalid host'}, 403)
            if self.headers.get('Origin') and not trusted(self.headers['Origin']):
                return self.reply({'error': 'Untrusted origin'}, 403)
            try:
                after, generation = request_cursor(self, parsed)
            except ValueError:
                return self.reply({'error': 'Invalid operation log stream cursor'}, 400)
            return serve(self, after, generation)
        if parsed.path != '/api/status':
            return original(self)
        reply = self.reply

        def enriched(data, code=200):
            if code == 200 and isinstance(data, dict):
                data = dict(data, operationLogStream=capability())
            return reply(data, code)

        self.reply = enriched
        try:
            return original(self)
        finally:
            self.reply = reply

    handler.do_GET = do_GET
    handler._operation_log_stream_schema = SCHEMA
    return True
