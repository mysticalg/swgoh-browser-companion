"""Native headless record controller, with shared index and executed callbacks.

Pinned0.41.1 BattleRecordController.Initialize1C29810 captures TimeInfo's
seconds field30 and initializes recordIndex0. Each Log* increments this index
after its filter/AddRecord, even if no record was created. ShouldLog1C2BEB0
returns domain.IsAnyoneListeningToRecordUpdates OR the actual GameConstants
concrete-type filter. HEADLESS flag1 alone uses the real domain, not the
SimulationController: Context.Factory1849244. BattleDomainController's
C96CB0 getter tests its OnRecordsUpdated+10 delegate, which is null on the
fresh owned domain (ctor1D91F70 never installs a subscriber). This adapter
explicitly admits that empty set only. AddRecord1C2BD20 calls domain.AddRecord then RecordAdded
before the caller increments. This headless owner admits no external record
subscribers; missing gameplay call sites must remain an admission blocker.

Records are collected at callbacks, never reconstructed from final HP/score.
Timestamp is signed64 relative SECONDS, not milliseconds or frame count.
"""
from copy import deepcopy
from dataclasses import dataclass, field

import coliseum_settings as settings
import journey_record_translation as translation
from journey_results import signed


if 'UnsupportedRecording' not in globals():
    class UnsupportedRecording(ValueError):pass


_previous = globals().get('NativeRecorder')


@dataclass
class NativeRecorder:
    version: str
    metadata_version: str
    segmented_content_version: str | None
    logging_flags: dict
    start_timestamp: int
    current_timestamp: int
    record_index: int = 0
    records: list = field(default_factory=list)
    invocations: list = field(default_factory=list)
    connected_callbacks: frozenset = frozenset()

    def __deepcopy__(self, memo):
        """Copy every mutable owner; share only immutable invocation rows.

        Invocation tuples are never changed after append and consist solely
        of exact str/int/int/bool scalars. Unknown rows retain normal deepcopy
        behavior and are rejected by full validation; they never gain an
        inferred immutable or valid status from this optimization.
        """
        previous = memo.get(id(self))
        if previous is not None:return previous
        result = object.__new__(type(self));memo[id(self)] = result
        for name, value in self.__dict__.items():
            if name == 'invocations' and type(value) is list:
                if id(value) in memo:
                    result.__dict__[name] = memo[id(value)]
                    continue
                rows = [];memo[id(value)] = rows
                for row in value:
                    immutable = (type(row) is tuple and len(row) == 4
                        and type(row[0]) is str and type(row[1]) is int
                        and type(row[2]) is int and type(row[3]) is bool)
                    rows.append(row if immutable else deepcopy(row, memo))
                result.__dict__[name] = rows
            else:result.__dict__[name] = deepcopy(value, memo)
        return result

    def validate(self, *, complete=True):
        if self.version != translation.VERSION or type(self.logging_flags) is not dict or set(self.logging_flags) != settings._FINISH_FIELDS or any(type(v) is not bool for v in self.logging_flags.values()):
            raise UnsupportedRecording('Actual complete native concrete-record filters are required')
        if not isinstance(self.metadata_version, str) or not self.metadata_version:
            raise UnsupportedRecording('Native recording metadata provenance is required')
        for value in (self.start_timestamp, self.current_timestamp):
            if type(value) is not int or not -(1 << 63) <= value < (1 << 63):
                raise UnsupportedRecording('Actual native TimeInfo timestamp seconds are required')
        if type(self.record_index) is not int or not -(1 << 31) <= self.record_index < (1 << 31):
            raise UnsupportedRecording('Native shared record index is unavailable')
        if type(self.records) is not list or type(self.invocations) is not list or type(self.connected_callbacks) is not frozenset:
            raise UnsupportedRecording('Native recording collections/callback provenance are unavailable')
        if not complete:return
        for row in self.invocations:
            if (type(row) is not tuple or len(row) != 4
                    or type(row[0]) is not str or row[0] not in translation.FLAGS
                    or type(row[1]) is not int or not -(1 << 31) <= row[1] < (1 << 31)
                    or type(row[2]) is not int or not -(1 << 63) <= row[2] < (1 << 63)
                    or type(row[3]) is not bool
                    or row[3] != self.logging_flags[translation.FLAGS[row[0]]]):
                raise UnsupportedRecording('Native executed record invocation is invalid')
        enabled = [row for row in self.invocations if row[3]]
        if len(enabled) != len(self.records):
            raise UnsupportedRecording('Native ordered record collection is incomplete')
        for record, (native_type, index, timestamp, _) in zip(self.records, enabled):
            descriptor = translation.TYPES.get(type(record))
            if descriptor is None or descriptor[0] != native_type or record.record_index != index or getattr(record, 'timestamp', getattr(record, 'elapsed_time', None)) != timestamp:
                raise UnsupportedRecording('Native record object differs from its executed callback')
        if self.invocations:
            start = self.invocations[0][1]
            if any(row[1] != signed(start + offset, 32) for offset, row in enumerate(self.invocations)) or self.record_index != signed(start + len(self.invocations), 32):
                raise UnsupportedRecording('Native shared record-call index sequence is incomplete')

    def invoke(self, native_type, create=None):
        """One actual Log* call; enabled creation completes before index++.

        create(timestamp,index) must consume the actual captured producer
        fields. Its existence is not proof that any native callback happened.
        Disabled types deliberately do not inspect unavailable record fields.
        """
        self.validate(complete=False)
        if native_type not in translation.FLAGS:
            raise UnsupportedRecording('Unknown native concrete record type: ' + str(native_type))
        flag = translation.FLAGS[native_type]
        enabled = self.logging_flags[flag]
        index = self.record_index
        timestamp = signed(self.current_timestamp - self.start_timestamp, 64)
        record = None
        if enabled:
            if not callable(create):
                raise UnsupportedRecording('Enabled record producer is not connected: ' + native_type)
            record = create(timestamp, index)
            descriptor = translation.TYPES.get(type(record))
            if descriptor is None or descriptor[0] != native_type:
                raise UnsupportedRecording('Record producer substituted another native concrete type')
            # The native domain's ordered list owns this exact record object.
            self.records.append(record)
        self.invocations.append((native_type, index, timestamp, enabled))
        self.record_index = signed(index + 1, 32)
        return record


if _previous is not None:
    for _name, _descriptor in vars(NativeRecorder).items():
        if _name not in ('__dict__', '__weakref__'):
            setattr(_previous, _name, _descriptor)
    NativeRecorder = _previous
del _previous


def configure_native_recording(runtime, finish_settings, *, start_timestamp, current_timestamp):
    """Initialize before opening; no request, subscriber, or clock is guessed."""
    if not isinstance(finish_settings, settings.FinishSettings):
        raise UnsupportedRecording('Resolved typed finish settings are required')
    if getattr(runtime, 'native_input_connected', False) is not True or getattr(runtime, 'native_input_battle_type', None) != 11:
        raise UnsupportedRecording('Actual connected native Coliseum runtime is required')
    if runtime.trace or runtime.opening_applied or getattr(runtime, 'native_recording', None) is not None:
        raise UnsupportedRecording('Native recording must begin before any bootstrap callbacks')
    if (getattr(runtime, 'native_coliseum_domain_type', None) != 'BattleDomainController'
            or getattr(runtime, 'native_coliseum_domain_record_subscribers', None) != ()):
        raise UnsupportedRecording('Fresh real native domain with no record subscribers is required')
    value = NativeRecorder(finish_settings.version, finish_settings.metadata_version,
        finish_settings.segmented_content_version, finish_settings.values, start_timestamp, current_timestamp)
    value.validate()
    unsupported = ('LogAbilityRecordsToServer', 'LogConditionRecordsToServer',
        'LogEffectAppliedRecordsToServer', 'LogEffectExpiredRecordsToServer',
        'LogEffectNotFiredRecordsToServer', 'LogEffectRecordsToServer',
        'LogEncounterEndedRecordsToServer', 'LogEfficiencyRecordsToServer',
        'LogEncounterStartedRecordsToServer', 'LogRoundIncrementedRecordsToServer')
    if any(value.logging_flags[name] for name in unsupported):
        raise UnsupportedRecording('Enabled additional concrete-record capture is not connected')
    value.connected_callbacks = frozenset(('ability', 'effect', 'condition', 'auto-trigger',
        'persistent-application', 'expiry-null-parent-gate', 'damage', 'recovery',
        'opening', 'round', 'encounter-start', 'encounter-end'))
    runtime.native_recording = value
    return value


def advance_record_clock(runtime, timestamp):
    recorder = getattr(runtime, 'native_recording', None)
    if not isinstance(recorder, NativeRecorder):
        raise UnsupportedRecording('Native record controller was not initialized before gameplay')
    recorder.validate(complete=False)
    if type(timestamp) is not int or not -(1 << 63) <= timestamp < (1 << 63) or timestamp < recorder.current_timestamp:
        raise UnsupportedRecording('Actual monotonic native record timestamp seconds are required')
    recorder.current_timestamp = timestamp


def invoke(runtime, native_type, **fields):
    """Runtime call-site adapter; legacy component execution remains unchanged."""
    recorder = getattr(runtime, 'native_recording', None)
    if recorder is None:return None
    if not isinstance(recorder, NativeRecorder):
        raise UnsupportedRecording('Native record controller identity is unavailable')
    descriptor = next((kind for kind, row in translation.TYPES.items() if row[0] == native_type), None)
    create = None if descriptor is None else lambda timestamp, index: descriptor(
        timestamp=timestamp, record_index=index, **fields)
    return recorder.invoke(native_type, create)


def unit_id(runtime, identity):
    """Read actual UnitDO.Id only for an initialized recording owner."""
    if getattr(runtime, 'native_recording', None) is None:return identity
    return runtime._statistics_unit(identity).unit_id


def records(runtime):
    """Return exact ordered callback objects; no missing-type defaults."""
    recorder = getattr(runtime, 'native_recording', None)
    if not isinstance(recorder, NativeRecorder):raise UnsupportedRecording('Actual native records are unavailable')
    recorder.validate()
    return tuple(recorder.records)
