"""Private, append-only confirmed telemetry files. No RPC or runtime singleton.

Callers must supply a private directory outside every served web root. Input is
the already-sanitized flat event shape returned by TelemetryHistory.history(),
never a raw account/RPC envelope. Ordinary writes append; recovery may remove
only an invalid, unterminated final write after validating every earlier row.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import threading
import time
import weakref

MAX_RECORD_BYTES = 1_048_576
MAX_BATCH = 2000
MAX_NUMBER = 2**53 - 1
_IDENTITY = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.:+/\-]{0,299}\Z")
_REGISTRY_LOCK = threading.Lock()
_DIRECTORY_LOCKS = weakref.WeakValueDictionary()
_METRICS = frozenset((
    'battlesCompleted', 'wins', 'losses', 'kills', 'damageDealt', 'damageTaken',
    'healing', 'debuffsApplied', 'buffsApplied', 'assists', 'revives',
    'criticalHits', 'turns',
))


class JournalCorruptionError(ValueError):
    """A complete/interior record is invalid; no automatic repair was made."""


class JournalConflictError(ValueError):
    """A stable event/receipt/revision identity was reused with different data."""


def _object(value, allowed, required=()):
    if not isinstance(value, dict) or set(value) - set(allowed) or set(required) - set(value):
        raise ValueError('Unsupported or missing telemetry fields')
    return value


def _text(value, maximum=240):
    if not isinstance(value, str) or not value or len(value) > maximum or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError('Invalid bounded telemetry text')
    return value


def _identity(value):
    if not isinstance(value, str) or not _IDENTITY.fullmatch(value):
        raise ValueError('Invalid stable telemetry identity')
    return value


def _account(value):
    if not isinstance(value, str):
        raise ValueError('Stable ally code required')
    value = value.replace('-', '')
    if not re.fullmatch(r'[0-9]{9}', value):
        raise ValueError('Stable ally code required')
    return value


def _number(value, integer=False):
    if type(value) not in (int, float) or not 0 <= value <= MAX_NUMBER or not math.isfinite(value) or integer and type(value) is not int:
        raise ValueError('Invalid finite nonnegative telemetry number')
    return value


def _boolean(value):
    if type(value) is not bool:
        raise ValueError('Boolean telemetry flag required')
    return value


def _list(value, maximum):
    if not isinstance(value, list) or len(value) > maximum:
        raise ValueError('Telemetry list exceeds bound or has invalid type')
    return value


def _utc(timestamp):
    _number(timestamp)
    try:
        return datetime.fromtimestamp(timestamp, timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')
    except (ValueError, OverflowError, OSError):
        raise ValueError('Timestamp outside supported UTC range') from None


def _utc_text(value):
    if not isinstance(value, str) or len(value) > 40 or not value.endswith('Z'):
        raise ValueError('UTC timestamp required')
    try:
        parsed = datetime.fromisoformat(value[:-1] + '+00:00')
        if parsed.tzinfo != timezone.utc or parsed.timestamp() < 0:
            raise ValueError
    except (ValueError, OverflowError, OSError):
        raise ValueError('Invalid UTC timestamp') from None
    return parsed.isoformat(timespec='microseconds').replace('+00:00', 'Z')


def _item(value):
    row = _object(value, ('id', 'category', 'quantity', 'name', 'bonus'), ('id', 'category', 'quantity'))
    item_id = str(_number(row['id'], integer=True)) if type(row['id']) is int else _identity(row['id'])
    clean = dict(id=item_id, category=_text(row['category'], 60), quantity=_number(row['quantity']))
    if 'name' in row:
        clean['name'] = _text(row['name'])
    if 'bonus' in row:
        clean['bonus'] = _number(row['bonus'])
    return clean


def _task(value):
    row = _object(value, ('id', 'current', 'target'), ('id',))
    return {key: _identity(v) if key == 'id' else _number(v) for key, v in row.items()}


def _objective(value):
    row = _object(value, ('id', 'claimed', 'ready', 'tasks'), ('id',))
    clean = dict(id=_identity(row['id']))
    for flag in ('claimed', 'ready'):
        if flag in row:
            clean[flag] = _boolean(row[flag])
    if 'tasks' in row:
        clean['tasks'] = [_task(task) for task in _list(row['tasks'], 40)]
    return clean


def _profile(value, account, revision):
    fields = ('level', 'highestGalacticPower', 'rosterCount', 'syncedAt', 'allyCode', 'name',
              'snapshotRevision', 'currencies', 'energy', 'inventoryItems', 'objectives')
    row = _object(value, fields)
    clean = {}
    for key in ('level', 'highestGalacticPower', 'rosterCount', 'syncedAt'):
        if key in row:
            clean[key] = _number(row[key], integer=key != 'syncedAt')
    if 'syncedAt' in clean:
        _utc(clean['syncedAt'])
    if 'allyCode' in row:
        clean['allyCode'] = _account(row['allyCode'])
        if clean['allyCode'] != account:
            raise ValueError('Cross-account profile rejected')
    if 'name' in row:
        clean['name'] = _text(row['name'])
    if 'snapshotRevision' in row:
        clean['snapshotRevision'] = _identity(row['snapshotRevision'])
        if clean['snapshotRevision'] != revision:
            raise ValueError('Snapshot revision mismatch')
    for key, fields in (('currencies', ('type', 'quantity')), ('energy', ('type', 'current', 'maximum'))):
        if key in row:
            clean[key] = []
            for item in _list(row[key], 100):
                item = _object(item, fields, fields[:2])
                clean[key].append({k: _number(v, integer=k == 'type') for k, v in item.items()})
    if 'inventoryItems' in row:
        clean['inventoryItems'] = [_item(item) for item in _list(row['inventoryItems'], 6000)]
    if 'objectives' in row:
        clean['objectives'] = [_objective(item) for item in _list(row['objectives'], 2000)]
    return clean


def _delta_key(value):
    value = _text(value, 400)
    prefix, separator, rest = value.partition(':')
    if not separator:
        raise ValueError('Invalid resource delta identity')
    if prefix in ('currency', 'energy'):
        if not re.fullmatch(r'[0-9]+', rest):
            raise ValueError('Invalid resource type')
        _number(int(rest), integer=True)
    elif prefix == 'item':
        try:
            parts = json.loads(rest)
        except (ValueError, TypeError):
            raise ValueError('Invalid item delta identity') from None
        if not isinstance(parts, list) or len(parts) != 2:
            raise ValueError('Invalid item delta identity')
        _text(parts[0], 60)
        _identity(parts[1])
    else:
        raise ValueError('Unsupported resource delta')
    return value


def _delta(value):
    row = _object(value, ('key', 'before', 'after', 'gained', 'spent', 'source'), ('key', 'before', 'after', 'gained', 'spent', 'source'))
    clean = dict(key=_delta_key(row['key']), **{k: _number(row[k]) for k in ('before', 'after', 'gained', 'spent')})
    if row['source'] != 'confirmed-snapshot-delta' or clean['gained'] != max(0, clean['after'] - clean['before']) or clean['spent'] != max(0, clean['before'] - clean['after']):
        raise ValueError('Resource delta provenance or arithmetic mismatch')
    clean['source'] = row['source']
    return clean


def _progress(value):
    row = _object(value, ('id', 'before', 'after', 'gained'), ('id', 'before', 'after', 'gained'))
    clean = dict(id=_identity(row['id']), **{k: _number(row[k]) for k in ('before', 'after', 'gained')})
    if clean['gained'] != max(0, clean['after'] - clean['before']):
        raise ValueError('Quest progress arithmetic mismatch')
    return clean


def _event(value, now):
    common = ('schema', 'sequence', 'eventId', 'allyCode', 'occurredAt', 'occurredAtUtc',
              'recordedAtUtc', 'kind', 'source', 'provenance')
    kinds = {
        'snapshot': ('revision', 'baseline', 'incomplete', 'profile', 'deltas', 'questProgress', 'claims'),
        'item-grant': ('receiptId', 'verifiedRevision', 'items'),
        'battle': ('confirmed', 'metrics'),
    }
    if not isinstance(value, dict) or not isinstance(value.get('kind'), str) or value['kind'] not in kinds:
        raise ValueError('Unsupported confirmed telemetry kind')
    kind = value['kind']
    row = _object(value, common + kinds[kind], ('eventId', 'allyCode', 'occurredAt', 'kind', 'source'))
    if 'schema' in row and (type(row['schema']) is not int or row['schema'] != 1):
        raise ValueError('Unsupported journal schema')
    if 'sequence' in row:
        _number(row['sequence'], integer=True)  # Source cursor is not a durable identity.
    clean = dict(schema=1, eventId=_identity(row['eventId']), allyCode=_account(row['allyCode']),
                 occurredAt=_number(row['occurredAt']), kind=kind, source=row['source'])
    clean['occurredAtUtc'] = _utc(clean['occurredAt'])
    if 'occurredAtUtc' in row and _utc_text(row['occurredAtUtc']) != clean['occurredAtUtc']:
        raise ValueError('Event timestamp mismatch')
    clean['recordedAtUtc'] = _utc_text(row['recordedAtUtc']) if 'recordedAtUtc' in row else _utc(now)
    if kind == 'snapshot':
        _object(row, common + kinds[kind], kinds[kind])
        if clean['source'] != 'confirmed-snapshot':
            raise ValueError('Confirmed snapshot source required')
        clean.update(revision=_identity(row['revision']), baseline=_boolean(row['baseline']), incomplete=_boolean(row['incomplete']))
        clean['profile'] = _profile(row['profile'], clean['allyCode'], clean['revision'])
        clean['deltas'] = [_delta(item) for item in _list(row['deltas'], 7000)]
        clean['questProgress'] = [_progress(item) for item in _list(row['questProgress'], 80000)]
        clean['claims'] = [_identity(item) for item in _list(row['claims'], 2000)]
        if clean['baseline'] and (clean['deltas'] or clean['questProgress'] or clean['claims']):
            raise ValueError('A baseline cannot fabricate historical gains or transitions')
        provenance = dict(source=clean['source'], revision=clean['revision'])
    elif kind == 'item-grant':
        if clean['source'] != 'verified-receipt':
            raise ValueError('Verified reward receipt source required')
        clean['receiptId'] = _identity(row.get('receiptId'))
        revision = row.get('verifiedRevision')
        clean['verifiedRevision'] = None if revision is None else _identity(revision)
        clean['items'] = [_item(item) for item in _list(row.get('items'), 6000)]
        if not clean['items']:
            raise ValueError('A verified grant needs identified items')
        provenance = dict(source=clean['source'], receiptId=clean['receiptId'], verifiedRevision=clean['verifiedRevision'])
    else:
        if clean['source'] != 'confirmed-battle-result' or row.get('confirmed') is not True:
            raise ValueError('Authoritative confirmed battle result required')
        metrics = _object(row.get('metrics'), _METRICS)
        if not metrics:
            raise ValueError('Confirmed battle metrics required')
        clean.update(confirmed=True, metrics={k: _number(v, integer=k not in ('damageDealt', 'damageTaken', 'healing')) for k, v in metrics.items()})
        provenance = dict(source=clean['source'])
    if 'provenance' in row and row['provenance'] != provenance:
        raise ValueError('Unsupported or inconsistent provenance')
    clean['provenance'] = provenance
    if len(_encode(clean)) > MAX_RECORD_BYTES:
        raise ValueError('Telemetry record exceeds byte bound')
    return clean


def _encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')


def _identities(event):
    kind = event['kind']
    if kind == 'snapshot':
        detailed = 'objectives' in event['profile'] or 'inventoryItems' in event['profile']
        semantic = (kind, event['revision'], detailed)
        # Baseline/deltas describe the producer's prior history, which may differ
        # when importing the same authoritative snapshot from another archive.
        payload = {key: event[key] for key in ('kind', 'source', 'revision', 'profile')}
    else:
        semantic = (kind, event['receiptId']) if kind == 'item-grant' else (kind, event['eventId'])
        payload = {k: v for k, v in event.items() if k not in ('eventId', 'occurredAt', 'occurredAtUtc', 'recordedAtUtc')}
    return semantic, hashlib.sha256(_encode(payload)).hexdigest()


def _private_open(path):
    if path.is_symlink():
        raise ValueError('Journal symlinks are not supported')
    flags = os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError('Journal must be a private regular file')
        if os.name != 'nt':
            os.fchmod(descriptor, 0o600)
        return os.fdopen(descriptor, 'r+b')
    except BaseException:
        os.close(descriptor)
        raise


@contextmanager
def _process_lock(path):
    with _private_open(path) as handle:
        if os.fstat(handle.fileno()).st_size == 0:
            handle.write(b'\0'); handle.flush()
        handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                handle.seek(0); msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class PrivateJournal:
    """Per-account JSONL archive with stable replay identity and strict schemas.

    fsync=True durably flushes each append/recovery before returning. Retention
    is intentionally unlimited: this module never rotates or deletes valid rows.
    Caller must declare any served roots outside the default project root.
    """

    def __init__(self, private_dir, *, web_roots=(), fsync=True, clock=time.time):
        supplied = Path(private_dir).expanduser()
        if not supplied.is_absolute() or supplied.is_symlink():
            raise ValueError('An absolute private data directory is required')
        self.directory = supplied.resolve()
        roots = (Path(__file__).resolve().parents[1], *(Path(root).resolve() for root in web_roots))
        if any(self.directory == root or self.directory.is_relative_to(root) or root.is_relative_to(self.directory) for root in roots):
            raise ValueError('Private history cannot be stored under a web/project root')
        if type(fsync) is not bool or not callable(clock):
            raise ValueError('Invalid journal configuration')
        self.fsync = fsync
        self.clock = clock
        with _REGISTRY_LOCK:
            key = os.path.normcase(str(self.directory))
            lock = _DIRECTORY_LOCKS.get(key)
            if lock is None:
                lock = threading.RLock(); _DIRECTORY_LOCKS[key] = lock
            self._lock = lock
        self._states = {}

    def _sync(self, handle):
        handle.flush()
        if self.fsync:
            os.fsync(handle.fileno())

    def _sync_directory(self):
        if self.fsync and os.name != 'nt':
            descriptor = os.open(self.directory, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)

    @contextmanager
    def _file(self, account):
        with self._lock:
            if self.directory.is_symlink():
                raise ValueError('Private data directory must not be a symlink')
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            if os.name != 'nt':
                self.directory.chmod(0o700)
            with _process_lock(self.directory / f'{account}.lock'):
                path = self.directory / f'{account}.jsonl'
                created = not path.exists()
                with _private_open(path) as handle:
                    if created:
                        self._sync_directory()
                    yield handle

    def _scan(self, handle, account, *, after=0, limit=0):
        handle.seek(0)
        seen, semantic_seen, selected = {}, {}, []
        count = 0
        recovery = dict(truncatedBytes=0, repairedNewline=False)
        while True:
            offset = handle.tell()
            line = handle.readline(MAX_RECORD_BYTES + 1)
            if not line:
                break
            if len(line) > MAX_RECORD_BYTES:
                raise JournalCorruptionError('Journal line exceeds byte bound; file preserved')
            terminated = line.endswith(b'\n')
            try:
                decoded = json.loads(line.decode('utf-8'))
            except RecursionError:
                raise JournalCorruptionError('Excessive journal JSON nesting; file preserved') from None
            except (ValueError, UnicodeError):
                if terminated:
                    raise JournalCorruptionError('Invalid complete journal record; file preserved') from None
                # All prior rows have already validated. An invalid EOF fragment
                # is the only content that recovery is permitted to discard.
                handle.truncate(offset)
                self._sync(handle)
                recovery['truncatedBytes'] = len(line)
                break
            try:
                event = _event(decoded, self.clock())
                if event['allyCode'] != account:
                    raise ValueError('Account mismatch')
            except (ValueError, TypeError, RecursionError):
                raise JournalCorruptionError('Invalid journal schema/account; file preserved') from None
            semantic, digest = _identities(event)
            event_id = event['eventId']
            if event_id in seen or semantic in semantic_seen:
                raise JournalCorruptionError('Duplicate or conflicting journal identity; file preserved')
            seen[event_id] = digest
            semantic_seen[semantic] = (event_id, digest)
            count += 1
            if after < count <= after + limit:
                selected.append(event)
            if not terminated:
                handle.seek(0, os.SEEK_END); handle.write(b'\n'); self._sync(handle)
                recovery['repairedNewline'] = True
                break
        info = os.fstat(handle.fileno())
        state = dict(signature=(info.st_size, info.st_mtime_ns), seen=seen, semantic=semantic_seen,
                     count=count, recovery=recovery)
        self._states[account] = state
        return state, selected

    def _state(self, handle, account):
        info = os.fstat(handle.fileno())
        state = self._states.get(account)
        if state is None or state['signature'] != (info.st_size, info.st_mtime_ns):
            state, _ = self._scan(handle, account)
        return state

    def _append(self, event):
        account = event['allyCode']
        semantic, digest = _identities(event)
        with self._file(account) as handle:
            state = self._state(handle, account)
            existing = state['seen'].get(event['eventId'])
            other = state['semantic'].get(semantic)
            if existing is not None or other is not None:
                if existing is not None and existing != digest or other is not None and other[1] != digest:
                    raise JournalConflictError('Stable telemetry identity conflicts with the retained record')
                return False
            try:
                handle.seek(0, os.SEEK_END)
                encoded = _encode(event)
                if handle.write(encoded) != len(encoded):
                    raise OSError('Incomplete journal write')
                self._sync(handle)
            except BaseException:
                self._states.pop(account, None)
                raise
            state['seen'][event['eventId']] = digest
            state['semantic'][semantic] = (event['eventId'], digest)
            state['count'] += 1
            info = os.fstat(handle.fileno())
            state['signature'] = (info.st_size, info.st_mtime_ns)
            return True

    def append(self, event):
        """Return True only after a new valid event is flushed; False on replay."""
        return self._append(_event(event, self.clock()))

    def import_events(self, events):
        """Validate a bounded batch first, then append each event independently."""
        if not isinstance(events, (list, tuple)) or len(events) > MAX_BATCH:
            raise ValueError('Import requires at most 2000 event objects')
        clean = [_event(event, self.clock()) for event in events]
        appended = sum(self._append(event) for event in clean)
        return dict(appended=appended, duplicates=len(clean) - appended)

    def recover(self, account):
        """Validate/recover one account and report only counts, never raw data."""
        account = _account(account)
        with self._file(account) as handle:
            state, _ = self._scan(handle, account)
            return dict(records=state['count'], **state['recovery'])

    def read_events(self, account, *, after=0, limit=1000):
        """Read one private account page; after/cursor count durable file rows."""
        account = _account(account)
        if type(after) is not int or after < 0 or type(limit) is not int or not 1 <= limit <= MAX_BATCH:
            raise ValueError('Invalid private journal cursor')
        with self._file(account) as handle:
            state, rows = self._scan(handle, account, after=after, limit=limit)
            cursor = min(state['count'], after + len(rows)) if rows else after
            return dict(schema=1, allyCode=account, events=rows, cursor=cursor,
                        hasMore=cursor < state['count'], recovery=dict(state['recovery']))
