"""Passive, bounded adapter for already-successful paired BattleStart inputs.

No registration, Session/helper imports, network, jobs, polling or import-time
I/O/output. Export is explicit and confined to work/manual-native-observer/.
Pairing is a caller attestation: native BattleData has no mission identity.
"""
import base64
from collections import OrderedDict
import hashlib
import json
from pathlib import Path
import re

if __package__:
    from . import extractor as native
else:
    import extractor as native


_ROOT = Path(__file__).absolute().parents[2]
_EXPORT_ROOT = _ROOT / 'work/manual-native-observer'
_ID = re.compile(r'[A-Za-z0-9_.:-]{1,192}\Z')
_DECIMAL = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?\Z')
_HEX = re.compile(r'[a-f0-9]{64}\Z')
_SOURCES = {'existing-local-observation': {'existing-success-hook', 'existing-held-packet'},
            'synthetic-test': {'synthetic-fixture'}}
_PROVENANCE_KEYS = {'schema', 'kind', 'source', 'pairedFromSameObservation',
                    'requestMarker', 'responseMarker', 'missionIdentifierSha256', 'battleDataSha256'}

# Only recurse through structures that the strict existing projector reads.
# Unknown runtime values are opaque; they are never recursively interpreted.
_CHILDREN = {
    'BattleData': {4: 'BattleEncounter', 11: 'UnitDef', 12: 'GrantedAbility'},
    'BattleEncounter': {1: 'Squad', 2: 'UnitState'},
    'Squad': {1: 'SquadCell'},
    'SquadCell': {6: 'UnitBattleStat', 15: 'UnitState'},
    'UnitBattleStat': {7: 'StatDef', 11: 'Skill'},
    'UnitDef': {42: 'SkillReference', 50: 'StatDef', 52: 'UnitTier',
                59: 'AbilityReference', 60: 'AbilityReference', 61: 'AbilityReference', 62: 'AbilityReference'},
    'UnitTier': {3: 'StatDef'}, 'StatDef': {19: 'Stat'}, 'UnitState': {6: 'AbilityState'},
}


class _Rejected(Exception):
    def __init__(self, status, code, reason):
        self.result = {'status': status, 'code': code, 'reason': reason, 'nativePlayable': False}


def _reject(status, code, reason):
    raise _Rejected(status, code, reason)


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _encode(value):
    return native.canonical(value).encode('utf8')


def _fields(raw, budget):
    """Streaming preflight: reject the global field budget BEFORE allocating
    the projector's tuple lists. Views avoid copying nested input values.
    """
    raw = memoryview(raw)
    pos = 0

    def integer():
        nonlocal pos
        value = 0
        for shift in range(0, 70, 7):
            if pos >= len(raw):
                raise ValueError('Truncated native input')
            byte = raw[pos]; pos += 1
            if shift == 63 and byte > 1:
                raise ValueError('Native integer overflow')
            value |= (byte & 127) << shift
            if byte < 128:
                return value
        raise ValueError('Native integer overflow')

    while pos < len(raw):
        budget[0] -= 1
        if budget[0] < 0:
            _reject('unsupported', 'field_limit', 'Observation exceeds the bounded native field budget.')
        key = integer(); tag, kind = key >> 3, key & 7
        if not 0 < tag < 1 << 29:
            raise ValueError('Invalid native tag')
        if kind == 0:
            value = integer()
        elif kind in (1, 2, 5):
            length = integer() if kind == 2 else 8 if kind == 1 else 4
            if length > len(raw) - pos:
                raise ValueError('Truncated native field')
            value = raw[pos:pos + length]; pos += length
        else:
            raise ValueError('Unsupported native wire kind')
        yield tag, kind, value


def _preflight(raw, name, budget, depth=0):
    if depth > 12:
        _reject('unsupported', 'depth_limit', 'Observation exceeds the native structure depth bound.')
    counts = {}
    for tag, kind, value in _fields(raw, budget):
        counts[tag] = counts.get(tag, 0) + 1
        limit = 8 if name == 'BattleData' and tag == 4 else 12 if name == 'Squad' and tag == 1 else 512 if name == 'BattleData' and tag == 11 else 128
        if counts[tag] > limit:
            _reject('unsupported', 'repetition_limit', 'Observation exceeds a bounded native repetition limit.')
        if name == 'MissionIdentifier' and (tag not in {1, 2, 3, 4, 5} or kind != (0 if tag == 4 else 2)):
            raise ValueError('Not a stripped native identifier')
        if name == 'BattleData' and tag in {1, 9, 10, 4, 6, 11, 12} and kind != (0 if tag in {1, 9, 10} else 2):
            raise ValueError('Not stripped native BattleData')
        child = _CHILDREN.get(name, {}).get(tag)
        if child:
            if kind != 2:
                raise ValueError('Unexpected native structure wire kind')
            _preflight(value, child, budget, depth + 1)


def _safe_projection(projected):
    # Unmatched states have no proven enemy cell association. Keep no such
    # health/cooldown data even though the older projector removes their IDs.
    for encounter in projected['encounters']:
        encounter['unmatchedUnitStatesOmitted'] = len(encounter['unmatchedUnitStates'])
        encounter['unmatchedUnitStates'] = []

    def validate(value, key=''):
        if isinstance(value, dict):
            for child_key, child in value.items():
                validate(child, child_key)
        elif isinstance(value, list):
            for child in value:
                validate(child, key)
        elif isinstance(value, str):
            if key in {'id', 'definitionId', 'baseId', 'prefab', 'statProgressionId',
                       'unitDefinitionOverride', 'overrideAllStatsTable', 'targetingSetId', 'targetRuleId'}:
                if value and not _ID.fullmatch(value):
                    _reject('unsupported', 'unsupported_identifier', 'An enemy identity/reference is outside the supported native token format.')
            elif key in {'healthPercent', 'protectionPercent', 'turnPercent'}:
                if len(value) > 64 or not _DECIMAL.fullmatch(value):
                    _reject('unsupported', 'unsupported_numeric_state', 'A native pool/meter string is not a supported finite numeric encoding.')
    validate(projected)
    # Only regenerate the content fingerprint; numeric/stat/target/cooldown
    # interpretation and mission validation remain the existing strict adapter.
    projected.pop('projectionSha256')
    projected['projectionSha256'] = _digest(_encode(projected))
    return projected


class PassiveBattleStartObserver:
    """Synchronous FIFO buffer of validated enemy-only JSON records.

    Limits cover canonical retained bytes (not Python allocator overhead).
    Raw input size and a streaming field budget bound temporary parsing work.
    No raw input, marker objects or caller provenance dictionaries are retained.
    Calls are synchronous; the owner should invoke from one serialized context.
    """
    def __init__(self, *, max_records=16, max_total_bytes=2 * 1024 * 1024,
                 max_record_bytes=256 * 1024, max_input_bytes=4 * 1024 * 1024,
                 max_wire_fields=20000):
        limits = {'max_records': (max_records, 1, 64),
                  'max_total_bytes': (max_total_bytes, 1024, 16 * 1024 * 1024),
                  'max_record_bytes': (max_record_bytes, 1024, 1024 * 1024),
                  'max_input_bytes': (max_input_bytes, 256, native.MAX_BYTES),
                  'max_wire_fields': (max_wire_fields, 16, 40000)}
        if any(type(value) is not int or not low <= value <= high for value, low, high in limits.values()) or max_record_bytes > max_total_bytes:
            raise ValueError('Invalid bounded observer configuration')
        self._limits = {key: value for key, (value, _, _) in limits.items()}
        self._records = OrderedDict()
        self._bytes = 0
        try:
            self._catalogue = native.scope()  # static read once on construction, never import
        except (OSError, ValueError, KeyError, TypeError):
            self._catalogue = None  # no fetch, retry or unverified scope fallback

    def observe(self, *, mission_identifier=None, battle_data=None, successful=None, provenance=None):
        """Return accepted/duplicate, or a fixed structured missing/ignored/
        unsupported/error reason. Never echo input bytes, metadata or exceptions.
        """
        try:
            return self._observe(mission_identifier, battle_data, successful, provenance)
        except _Rejected as error:
            return error.result
        except (ValueError, TypeError, UnicodeError, KeyError, OverflowError):
            return {'status': 'error', 'code': 'invalid_native_input',
                    'reason': 'Native input is malformed, incomplete or ambiguously mapped; nothing was retained.', 'nativePlayable': False}
        except Exception:
            return {'status': 'error', 'code': 'observer_error',
                    'reason': 'The passive observer could not validate this input; no diagnostic input values were exposed.', 'nativePlayable': False}

    def _observe(self, identifier, data, successful, provenance):
        if successful is False:
            _reject('ignored', 'unsuccessful_observation', 'Only an already-successful BattleStart observation is eligible.')
        if successful is None:
            _reject('missing', 'missing_success_confirmation', 'An explicit successful-observation confirmation is required.')
        if successful is not True:
            _reject('unsupported', 'invalid_success_confirmation', 'Success confirmation must be an explicit boolean.')
        if identifier is None or data is None:
            _reject('missing', 'missing_native_bytes', 'Both native MissionIdentifier and BattleData bytes are required.')
        if type(identifier) is not bytes or type(data) is not bytes:
            _reject('unsupported', 'invalid_input_type', 'Provide immutable native bytes only, not RPC/account envelopes or text.')
        if not identifier or not data:
            _reject('missing', 'missing_native_bytes', 'Both native MissionIdentifier and BattleData bytes are required.')
        if len(identifier) > 256 or len(data) > self._limits['max_input_bytes']:
            _reject('unsupported', 'input_size_limit', 'Native observation exceeds the configured input byte bound.')
        if self._catalogue is None:
            _reject('missing', 'missing_catalogue', 'The local exact-mission catalogue is unavailable; no observation can be admitted.')
        if provenance is None:
            _reject('missing', 'missing_pairing', 'Explicit successful-observation provenance and pairing are required.')
        if type(provenance) is not dict or set(provenance) != _PROVENANCE_KEYS:
            _reject('unsupported', 'invalid_provenance', 'Provide only the exact passive pairing-marker contract.')
        kind, source = provenance['kind'], provenance['source']
        if type(kind) is not str or type(source) is not str or kind not in _SOURCES or source not in _SOURCES[kind]:
            _reject('unsupported', 'unsupported_source', 'Only existing successful observations or explicitly labelled synthetic fixtures are supported.')
        request_marker, response_marker = provenance['requestMarker'], provenance['responseMarker']
        if type(provenance['schema']) is not int or provenance['schema'] != 1 or provenance['pairedFromSameObservation'] is not True or type(request_marker) is not object or request_marker is not response_marker:
            _reject('unsupported', 'unpaired_observation', 'Request and response must carry the same opaque observation marker and explicit pairing attestation.')
        for key in ('missionIdentifierSha256', 'battleDataSha256'):
            if type(provenance[key]) is not str or not _HEX.fullmatch(provenance[key]):
                _reject('unsupported', 'invalid_pair_digest', 'Pairing requires bounded SHA-256 identities for both supplied native records.')
        identifier_hash, data_hash = _digest(identifier), _digest(data)
        if identifier_hash != provenance['missionIdentifierSha256'] or data_hash != provenance['battleDataSha256']:
            _reject('unsupported', 'pair_digest_mismatch', 'The supplied bytes do not match the attested request/response pair.')
        if any(row[1] == data_hash and row[2] != identifier_hash for row in self._records.values()):
            _reject('unsupported', 'pairing_conflict', 'This retained BattleData observation was already bound to a different native identifier.')
        budget = [self._limits['max_wire_fields']]
        _preflight(identifier, 'MissionIdentifier', budget)
        _preflight(data, 'BattleData', budget)
        mission = ':'.join([native.text(identifier, 1), native.text(identifier, 2), native.text(identifier, 3),
                            str(native.single(identifier, 4, 0)), native.text(identifier, 5)])
        if not any(m['id'] == mission for m in self._catalogue['missions']):
            _reject('unsupported', 'unsupported_mission', 'The native identifier is outside the exact supported 27-node scope.')
        if not native.values(data, 4, 2):
            _reject('missing', 'missing_runtime_encounters', 'Successful observation lacks native runtime encounters; previews cannot supply them.')
        if not native.values(data, 11, 2):
            _reject('missing', 'missing_runtime_definitions', 'Successful observation lacks returned native UnitDef records.')
        projected = _safe_projection(native.capture_projection({
            'schema': 1, 'kind': kind, 'pairedFromSameObservation': True,
            'missionIdentifierBase64': base64.b64encode(identifier).decode('ascii'),
            'battleDataBase64': base64.b64encode(data).decode('ascii'),
        }, self._catalogue))
        content_id = projected['projectionSha256']
        if content_id in self._records:
            return self._result('duplicate', 'unchanged', content_id, 0)
        record = {'schema': 1, 'contentId': content_id,
                  'provenance': {'kind': kind, 'source': source, 'pairedFromSameObservation': True,
                                 'binding': 'Caller-attested successful pair; native byte digests verified transiently.'},
                  'projection': projected, 'nativePlayable': False}
        encoded = _encode(record)
        if len(encoded) > self._limits['max_record_bytes'] or len(encoded) > self._limits['max_total_bytes']:
            _reject('unsupported', 'record_size_limit', 'Enemy projection exceeds the configured retained-record byte bound.')
        evicted = 0
        while self._records and (len(self._records) >= self._limits['max_records'] or self._bytes + len(encoded) > self._limits['max_total_bytes']):
            _, old = self._records.popitem(last=False)
            self._bytes -= len(old[0]); evicted += 1
        # Raw input digests are bounded first-pair conflict metadata only, never
        # exported. There is no unbounded replay history after FIFO eviction.
        self._records[content_id] = (encoded, data_hash, identifier_hash)
        self._bytes += len(encoded)
        return self._result('accepted', 'recorded', content_id, evicted)

    def _result(self, status, code, content_id, evicted):
        return {'status': status, 'code': code, 'record': json.loads(self._records[content_id][0]),
                'evicted': evicted, 'retainedRecords': len(self._records), 'retainedBytes': self._bytes, 'nativePlayable': False}

    def records(self):
        """Detached safe records, oldest first; no caller objects or raw inputs."""
        return [json.loads(row[0]) for row in self._records.values()]

    def diagnostics(self):
        return {'retainedRecords': len(self._records), 'retainedBytes': self._bytes,
                'limits': dict(self._limits), 'catalogueAvailable': self._catalogue is not None, 'nativePlayable': False}

    def clear(self):
        self._records.clear(); self._bytes = 0

    def export(self, path):
        """Opt-in exclusive-create JSON export. Never overwrite an existing file.
        Only explicit workspace work/manual-native-observer/*.json descendants.
        """
        created = False
        target = None
        try:
            target = self._export_path(path)
            payload = (b'{"schema":1,"kind":"manual-native-observer-export","nativePlayable":false,"records":['
                       + b','.join(row[0].rstrip(b'\n') for row in self._records.values()) + b']}\n')
            if len(payload) > self._limits['max_total_bytes'] + self._limits['max_records'] + 128:
                _reject('unsupported', 'export_size_limit', 'Export exceeds the bounded record envelope size.')
            target.parent.mkdir(parents=True, exist_ok=True)
            target = self._export_path(path)
            with target.open('xb') as stream:
                created = True
                if stream.write(payload) != len(payload):
                    raise OSError('Incomplete export')
            return {'status': 'exported', 'code': 'written', 'records': len(self._records),
                    'bytes': len(payload), 'sha256': _digest(payload), 'nativePlayable': False}
        except _Rejected as error:
            return error.result
        except FileExistsError:
            return {'status': 'error', 'code': 'export_exists', 'reason': 'Export destination already exists; no file was overwritten.', 'nativePlayable': False}
        except (OSError, ValueError, TypeError):
            if created and target is not None:
                try:
                    target.unlink()
                except OSError:
                    pass
            return {'status': 'error', 'code': 'export_failed', 'reason': 'The explicit workspace export could not be completed.', 'nativePlayable': False}

    @staticmethod
    def _export_path(path):
        if not isinstance(path, (str, Path)) or len(str(path)) > 4096:
            _reject('unsupported', 'export_path', 'Supply an explicit bounded workspace JSON path.')
        requested = Path(path)
        target = requested if requested.is_absolute() else _ROOT / requested
        if '..' in requested.parts or target.suffix != '.json' or not target.is_relative_to(_EXPORT_ROOT):
            _reject('unsupported', 'export_path', 'Exports must stay inside workspace work/manual-native-observer/ and use .json.')
        # Reject links/junctions before resolving any descendant through them.
        current = _ROOT
        for part in target.relative_to(_ROOT).parts:
            current = current / part
            if current.is_symlink() or (hasattr(current, 'is_junction') and current.is_junction()):
                _reject('unsupported', 'export_path', 'Export paths cannot traverse symbolic links or junctions.')
        resolved = target.resolve()
        if not resolved.is_relative_to(_EXPORT_ROOT) or not resolved.is_relative_to(_ROOT):
            _reject('unsupported', 'export_path', 'Export path escaped the owned workspace namespace.')
        return resolved
