"""Per-account Coliseum admission. Keep only safe facts and SHA-256 digests.

The account worker owns exclusive session access. An unconfirmed entry stays
blocked across reloads, even if the displayed boss tier changes in the meantime.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import threading
import uuid


_lock = globals().get('_lock') or threading.RLock()
_PENDING = {'starting', 'started', 'finishing', 'submitted', 'acknowledged', 'uncertain'}
_FINAL = {'verified', 'finished', 'no-progress', 'rejected', 'not-sent'}
_KEYS = {'playerHash', 'eraId', 'boss', 'tier', 'dayIndex', 'closesAt', 'runId', 'state', 'requestHash'}
_OPTIONAL = {'fingerprint', 'responseCode', 'receiptHash', 'bestScore', 'participatedToday', 'questProgress',
             'finishAcknowledged', 'savedAccountConfirmed', 'recoveryAttempted', 'recoveryClosed', 'dispatchCancelled'}
_INVALID = 'Coliseum attempt history needs reconciliation. No battle sent.'


def _require(condition):
    if not condition:
        raise ValueError(_INVALID)


def _number(value):
    return type(value) is int and 0 <= value < 2**63


def _identifier(value):
    return isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_.:/-]{1,300}', value)


def _hash(value):
    _require(isinstance(value, str) and value and '\ufffd' not in value)
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def _valid_hash(value):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value)


def _validate(rows, player_hash):
    _require(isinstance(rows, dict))
    for token, row in rows.items():
        _require(isinstance(token, str) and re.fullmatch('[a-f0-9]{32}', token))
        _require(isinstance(row, dict) and _KEYS <= row.keys() <= _KEYS | _OPTIONAL)
        _require(type(row['state']) is str and row['state'] in _PENDING | _FINAL)
        _require(player_hash is None or row['playerHash'] == player_hash)
        for key in ('playerHash', 'requestHash', 'receiptHash', 'fingerprint'):
            _require(key not in row or _valid_hash(row[key]))
        _require(row['state'] != 'acknowledged' or _valid_hash(row.get('receiptHash')))
        for key in ('eraId', 'boss', 'runId'):
            _require(_identifier(row[key]))
        for key in ('dayIndex', 'tier', 'closesAt', 'responseCode', 'bestScore'):
            _require(key not in row or _number(row[key]))
        _require(row['tier'] > 0 and row['closesAt'] > 0)
        for key in ('participatedToday', 'finishAcknowledged', 'savedAccountConfirmed', 'recoveryAttempted', 'recoveryClosed', 'dispatchCancelled'):
            _require(key not in row or type(row[key]) is bool)
        _require(not row.get('recoveryClosed') or row.get('recoveryAttempted') is True
                 and row.get('finishAcknowledged') is True and row['state'] == 'finished')
        _require(row['state']!='not-sent' or row.get('dispatchCancelled') is True and 'receiptHash' not in row)
        quests = row.get('questProgress', [])
        _require(isinstance(quests, list))
        for quest in quests:
            _require(isinstance(quest, dict) and quest.keys() == {'id', 'before', 'current', 'target'})
            _require(_identifier(quest['id']) and all(_number(quest[k]) for k in ('before', 'current', 'target')))


def _unique(pairs):
    row = dict(pairs)
    _require(len(row) == len(pairs))
    return row


def _acknowledged(rows, context, tokens):
    _require(type(tokens) is tuple and len(tokens) <= 15 and all(type(token) is str for token in tokens))
    _require(len(set(tokens)) == len(tokens))
    for token in tokens:
        _require(type(token) is str and token in rows)
        row = rows[token]
        _require(row['state'] == 'acknowledged' and _valid_hash(row.get('receiptHash')) and all(row[key] == context[key]
            for key in ('playerHash', 'eraId', 'boss', 'dayIndex', 'closesAt', 'runId')))
    return frozenset(tokens)


def _reason(rows, context, acknowledged=(), account_wide=False):
    _require(type(account_wide) is bool)
    admitted = _acknowledged(rows, context, acknowledged)
    for token, row in rows.items():
        if row['playerHash'] != context['playerHash']:
            continue
        if token in admitted:
            continue
        if account_wide and row['state'] in _PENDING:
            return 'An earlier Coliseum attempt awaits confirmation. No repeat sent.'
        if any(row[k] != context[k] for k in ('playerHash', 'eraId', 'boss', 'dayIndex')):
            continue
        if row['state'] in _PENDING:
            return 'An earlier Coliseum attempt awaits confirmation. No repeat sent.'
        if (row['state'] == 'finished' and row.get('finishAcknowledged') is True
                and row.get('recoveryClosed') is not True
                and row.get('savedAccountConfirmed') is True
                and row.get('fingerprint') == context.get('fingerprint')):
            return 'This Coliseum entry was accepted and closed; identical unverified criteria will not be repeated.'
        if row['state'] in ('no-progress', 'rejected'):
            if not (row.get('fingerprint') and context.get('fingerprint')) or row['fingerprint'] == context['fingerprint']:
                return 'This Coliseum squad and battle plan already failed to advance today. No repeat sent.'
    return None


class Journal:
    def __init__(self, path=None, player_hash=None):
        self.path = Path(path) if path else None
        self.player_hash = player_hash
        self.memory = {}

    def _read(self):
        if self.path is None:
            return copy.deepcopy(self.memory)
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'), object_pairs_hook=_unique)
        except FileNotFoundError:
            return {}
        except (OSError, ValueError, RecursionError):
            raise ValueError(_INVALID) from None
        _require(isinstance(data, dict) and data.keys() == {'schema', 'attempts'}
                 and type(data['schema']) is int and data['schema'] == 1)
        _validate(data['attempts'], self.player_hash)
        return data['attempts']

    def _write(self, rows):
        _validate(rows, self.player_hash)
        if self.path is None:
            self.memory.clear()
            self.memory.update(rows)
            return
        temp = self.path.with_suffix('.' + uuid.uuid4().hex + '.tmp')
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with temp.open('x', encoding='utf-8') as stream:
                json.dump(dict(schema=1, attempts=rows), stream, separators=(',', ':'))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self.path)
        except OSError:
            raise ValueError('Coliseum attempt history could not be saved. Stopped before continuing.') from None
        finally:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                # Preserve the original admission error when the OS still
                # holds the abandoned temporary file.
                pass

    def _context(self, context):
        _require(isinstance(context, dict))
        row = {k: context.get(k) for k in ('eraId', 'boss', 'tier', 'dayIndex', 'closesAt', 'runId')}
        row['playerHash'] = _hash(context.get('player'))
        _require(self.player_hash is None or row['playerHash'] == self.player_hash)
        if row['runId'] in ('', None):
            row['runId'] = uuid.uuid4().hex
        _require(all(_identifier(row[key]) for key in ('eraId', 'boss', 'runId')))
        if type(row['closesAt']) is float and row['closesAt'].is_integer():
            row['closesAt'] = int(row['closesAt'])
        _require(all(_number(row[key]) for key in ('dayIndex', 'tier', 'closesAt'))
                 and row['closesAt'] > 0 and row['tier'] > 0)
        fingerprint = context.get('fingerprint')
        if fingerprint is not None:
            row['fingerprint'] = fingerprint if _valid_hash(fingerprint) else _hash(fingerprint)
        return row

    def blocked(self, context, *, acknowledged=(), account_wide=False):
        with _lock:
            try:
                return _reason(self._read(), self._context(context), acknowledged, account_wide)
            except ValueError:
                return _INVALID

    def begin(self, context, request_bytes, *, acknowledged=(), account_wide=False):
        with _lock:
            rows, row = self._read(), self._context(context)
            reason = _reason(rows, row, acknowledged, account_wide)
            if reason:
                raise ValueError(reason)
            _require(isinstance(request_bytes, bytes) and request_bytes)
            token = uuid.uuid4().hex
            rows[token] = dict(row, state='starting', requestHash=hashlib.sha256(request_bytes).hexdigest())
            self._write(rows)
            return token

    def validate_batch(self, context, acknowledged):
        """Only explicit accepted receipts from this same job may precede it."""
        with _lock:
            return _acknowledged(self._read(), self._context(context), acknowledged)

    def update(self, token, state, **facts):
        with _lock:
            rows = self._read()
            _require(token in rows and rows[token]['state'] in _PENDING)
            _require(facts.keys() <= (_OPTIONAL - {'fingerprint'}) | {'requestHash'})
            if 'questProgress' in facts:
                quests = facts['questProgress']
                _require(isinstance(quests, list) and all(isinstance(q, dict) for q in quests))
                facts['questProgress'] = [{key: q.get(key) for key in ('id', 'before', 'current', 'target')}
                                          for q in quests]
            rows[token].update(state=state, **facts)
            self._write(rows)

    def confirm_finished(self, token, *, bestScore):
        """The final owned snapshot confirms an already accepted native close."""
        with _lock:
            rows = self._read()
            _require(token in rows and rows[token]['state'] == 'finished'
                     and _valid_hash(rows[token].get('receiptHash')) and _number(bestScore))
            rows[token].update(savedAccountConfirmed=True, bestScore=bestScore)
            self._write(rows)


def for_session(session):
    from protocol import native_session, text
    if native_session(session) and getattr(session,'endpoint',None):
        from runtime_config import data_directory
        player_hash = _hash(text(getattr(session, '_initial', {}), 1))
        return Journal(data_directory() / 'coliseum-attempts' / (player_hash + '.json'), player_hash)
    with _lock:
        current = getattr(session, '_coliseum_journal', None)
        if not isinstance(current, Journal):
            journal = Journal()
            if current is not None:
                journal.memory = current.memory
            session._coliseum_journal = journal
        return session._coliseum_journal
