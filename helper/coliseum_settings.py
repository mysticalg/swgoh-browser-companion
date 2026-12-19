"""Resolve actual native Coliseum constants from metadata and account overrides.

Installed 0.41.1 GameAssembly SHA-256
be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.
ApplyOverrides1244680 uses ConfigBuilder<T>.Populate3347030 and
ProcessConfigEntry33471E0. GetFieldName33477D0 removes '-' and uppercases
the first/next character with Char.ToUpperInvariant3ABDD10, preserving all
other case. GetField uses BindingFlags0x34, without IgnoreCase. ConvertValue
3347570 uses Convert.ChangeType with InvariantCulture. Invalid known values
are rejected here rather than relying on its native logged-error fallback.

Constructor125DCB5 stores TARGET_FIXED_SLOT in16D8;125DCC3 stores default_pve
in16E0. ReduceColiseumRandom1B00 has no constructor assignment and retains
zero-allocation false. These defaults are used only after a valid complete
metadata reply. GetPlayerAutoTargetingTacticType1251A20 uses EnumUtil.Parse
2B9B0C0/IndexOf2B9A750, exact length with OrdinalIgnoreCase, without trimming.

Metadata version qualifies these self-describing constants only. It does not
establish compatibility of newer missions, abilities, stats or XP tables.
NativeConstants.version remains the pinned local decoder/projection version.
"""
from collections.abc import Mapping
from dataclasses import dataclass
import re
import time

import coliseum_configuration as configuration
from protocol import decode, field
from journey_damage import f32


class UnsupportedSettings(ValueError):
    pass


CLIENT_VERSION = '0.41.1'
CLIENT_BUILD = '0.41.2125546'
_CONSTANT_FIELDS = frozenset(('ReduceColiseumRandom', 'PlayerAutoTargetingTacticType', 'PlayerAutoTargetingWeightSetID'))
_DEFAULTS = dict(ReduceColiseumRandom=False, PlayerAutoTargetingTacticType='TARGET_FIXED_SLOT',
                 PlayerAutoTargetingWeightSetID='default_pve')
_SOURCE_DEFAULTS = dict(UnitDamageModLevelDeltaMax=1.0, UnitDamageModLevelDeltaMin=0.0,
    UnitDamageModPerLevelDelta=0.0, UnitDamageModEraLevelDeltaMax=1.0, UnitDamageModEraLevelDeltaMin=0.0,
    UnitDamageModPerEraLevelDelta=0.0, EraLevelDeltaTableEnabled=False, EraLevelDeltaTableId='era-level-delta',
    RelicLevelDeltaEnabled=False, RelicLevelDeltaTableId='relic-level-delta')
_SOURCE_FIELDS = frozenset(_SOURCE_DEFAULTS)
# Constructor1258150..1261A70; exact stores and original string-usage slots
# are retained in outputs/coliseum-combat-settings-source.json in the owner
# chat. Unassigned numeric fields below retain the CLR allocation zero. In
# particular these are NOT the values seen in a prior configured snapshot.
_COMBAT_DEFAULTS = dict(
    DecimalScale=0, StatDecimalScale=0, #+9E0/+1D5C: constructor allocation zero.
    UseUniqueAbilityStackingLine=False, #+25D9: no ctor store; adjacent125F64D writes only25D8.
    EraOverchargeEnabled=False, #+CE0: no overlapping1258150..1261A62 ctor store; allocation zero.
    OpponentPveAbilityAINodeChance=70, OpponentColiseumAbilityAINodeChance=100, #125DA7D/125DA87.
    ConditionPriorityDefaultExpirationValue=100000, ConditionPriorityDefaultTriggerValue=100000, #125BE10/125BE1A.
    UnitAbilityCritChanceLevelDeltaMax=1.0, UnitAbilityCritChanceLevelDeltaMin=0.0,
    UnitAbilityCritChancePerLevelDelta=0.0, UnitAbilityCritRatingMod=100.0, UnitBaseAbilityCritChance=0.0,
    UnitAttackCritChanceLevelDeltaMax=1.0, UnitAttackCritChanceLevelDeltaMin=0.0,
    UnitAttackCritChancePerLevelDelta=0.0, UnitAttackCritRatingMod=100.0, UnitBaseAttackCritChance=0.0,
    UnitDodgeChanceModLevelDeltaMax=1.0, UnitDodgeChanceModLevelDeltaMin=0.0,
    UnitDodgeChancePerLevelDelta=0.0, UnitDodgeRatingMod=100.0, UnitBaseDodgeChance=0.0,
    UnitDeflectionChanceModLevelDeltaMax=1.0, UnitDeflectionChanceModLevelDeltaMin=0.0,
    UnitDeflectionChancePerLevelDelta=0.0, UnitDeflectionRatingMod=100.0, UnitBaseDeflectionChance=0.0,
    UnitBaseResistChance=0.0, UnitResistChanceModLevelDeltaMax=1.0,
    UnitResistChanceModLevelDeltaMin=0.0, UnitResistChancePerLevelDelta=0.0,
    EncounterStartLeaderAbilityDelay=1.0, UnitSpeedFillMax=100.0,
    UnitArmorRatingMod=100.0, UnitSuppressionRatingMod=100.0, UnitMaxMitigation=1.0,
    UnitBaseCritDamage=0.0, UnitBaseCritDamageNegate=0.0, ColiseumTimerDisplaySeconds=900,
    FeatureUnlockLevelTurnOrderDisplay=4, #125CD9C -> GameConstants.EA8.
    BattleBypassEvasionCheckCategory='cannot_evade', HealthRecoveryImmunityTag='health_recovery',
    BlackboardRecentDamageContextValue='RECENT_DAMAGE_VALUE', BlackboardRecentRecoverContextValue='RECENT_RECOVER_VALUE',
    UnitHealthRecoveryPercentPerEncounter=f32(.1), UnitShieldRecoveryPercentPerEncounter=f32(.1),
    AbilityAiSelfDispelEffectTag='clearable_debuff', AbilityAiAllyDispelEffectTag='clearable_debuff',
    AbilityAiAOETargetThreshold=1, AbilityAiEnemyDispelEffectTag='clearable_buff',
    AbilityAiSelfHealingHealthThreshold=50, AbilityAiTargetLockEffectTag='target_lock',
    AbilityAiTauntNumAlliesThreshold=1, AbilityAiTeamHealingAlliesMedianHealthThreshold=70,
    AbilityAiTeamHealingAllyHealthThreshold=30, AbilityAiTeamIgnoreKillAbilityTargetHealthThreshold=50,
    AbilityAiTeamKillAbilityTargetHealthThreshold=10)
_COMBAT_FIELDS = frozenset(_COMBAT_DEFAULTS)
_FINISH_DEFAULTS = dict(LogAbilityRecordsToServer=False, LogConditionRecordsToServer=False,
    LogDamageRecordsToServer=True, LogDestroyRecordsToServer=True,
    LogEffectAppliedRecordsToServer=False, LogEffectExpiredRecordsToServer=False,
    LogEffectNotFiredRecordsToServer=False, LogEffectRecordsToServer=False,
    LogEncounterEndedRecordsToServer=False, LogEfficiencyRecordsToServer=False,
    LogEncounterStartedRecordsToServer=False, LogRoundIncrementedRecordsToServer=False,
    LogOpeningMoveRecordsToServer=True, LogSelectReinforcementRecordsToServer=True,
    LogSummonRecordsToServer=True, LogPlayerAutoToggleRecordsToServer=True,
    LogPlayerManualAbilityRecordsToServer=True, LogPlayerManualSelectRecordsToServer=True,
    LogRecoveryRecordsToServer=True)
_FINISH_FIELDS = frozenset(_FINISH_DEFAULTS)
_FLOAT_FIELDS = frozenset(name for name, value in {**_SOURCE_DEFAULTS, **_COMBAT_DEFAULTS}.items() if type(value) is float)
_INT_FIELDS = frozenset(name for name, value in _COMBAT_DEFAULTS.items() if type(value) is int)
_BOOLEAN_FIELDS = frozenset(('ReduceColiseumRandom', 'EraLevelDeltaTableEnabled', 'RelicLevelDeltaEnabled',
                            'UseUniqueAbilityStackingLine', 'EraOverchargeEnabled')) | _FINISH_FIELDS
_FIELDS = _CONSTANT_FIELDS | _SOURCE_FIELDS | _COMBAT_FIELDS | _FINISH_FIELDS
_TACTICS = frozenset(('TARGET_RANDOM', 'TARGET_RANDOM_SWITCH', 'TARGET_RANDOM_OVERKILL',
                      'TARGET_FIXED_SLOT', 'TARGET_RANDOM_WEIGHTED_SWITCH'))
_TRIM = frozenset('\0\t\n\v\f\r \x85\xa0\u1680\u2028\u2029\u202f\u205f\u3000') | frozenset(chr(x) for x in range(0x2000, 0x200b))
_KIND = 'coliseum-selected-settings'
_CACHE = '_coliseum_settings_metadata'
_SCHEMA = 7


_previous_combat_settings = globals().get('CombatSettings')
_previous_finish_settings = globals().get('FinishSettings')


def _init_settings_record(record, version, metadata_version, values, segmented_content_version, defaults):
    if not isinstance(values, Mapping) or set(values) != set(defaults):
        raise UnsupportedSettings('Complete selected native settings are required')
    for name, value in values.items():
        if type(value) is not type(defaults[name]):
            raise UnsupportedSettings('Native setting has the wrong type: ' + name)
        if type(value) is float:
            if value != f32(value):raise UnsupportedSettings('Native setting is not an actual Single: ' + name)
        elif type(value) is int and not -(1 << 31) <= value < (1 << 31):
            raise UnsupportedSettings('Native setting is outside Int32: ' + name)
        elif type(value) is str and (not value or not value.isascii() or any(ord(c) < 32 for c in value)):
            raise UnsupportedSettings('Native setting is unavailable: ' + name)
    for name, value in (('version', version), ('metadata_version', metadata_version),
                        ('segmented_content_version', segmented_content_version)):
        if (name != 'segmented_content_version' or value is not None) and (not isinstance(value, str) or not value or not value.isascii()):
            raise UnsupportedSettings('Native settings provenance is unavailable')
        object.__setattr__(record, name, value)
    object.__setattr__(record, '_entries', tuple((name, values[name]) for name in defaults))


@dataclass(frozen=True, init=False)
class CombatSettings:
    """Immutable selected native values, with actual content provenance.

    ``values`` returns a fresh flat dictionary for the runtime consumer. This
    record alone does not admit hard-coded primitive arithmetic: its consumer
    must compare every applicable primitive's supported constants explicitly.
    """
    version: str
    metadata_version: str
    segmented_content_version: str | None
    _entries: tuple

    def __init__(self, version, metadata_version, values, segmented_content_version=None):
        _init_settings_record(self, version, metadata_version, values, segmented_content_version, _COMBAT_DEFAULTS)

    @property
    def values(self):
        return dict(self._entries)


# A retained session/runtime may outlive the idle helper's feature reload.
if _previous_combat_settings is not None:CombatSettings = _previous_combat_settings
del _previous_combat_settings


@dataclass(frozen=True, init=False)
class FinishSettings(CombatSettings):
    """Actual nineteen native concrete-record server logging switches.

    Constructor125D5CC writes Damage/Destroy together as word0x0101;
    125D5FB writes OpeningMove/Reinforcement/Summon/AutoToggle as0x01010101;
    125D605 writes ManualAbility/ManualSelect as0x0101;125D60E sets Recovery.
    Remaining fields have no overlapping ctor store and retain false. The
    consumer must not assume that an omitted captured list is complete merely
    because some switches are false.
    """
    def __init__(self, version, metadata_version, values, segmented_content_version=None):
        _init_settings_record(self, version, metadata_version, values, segmented_content_version, _FINISH_DEFAULTS)


if _previous_finish_settings is not None:FinishSettings = _previous_finish_settings
del _previous_finish_settings


def field_name(key):
    """The exact native converter on admitted ASCII configuration keys.

    In particular, '-id' becomes 'Id', not 'ID'. Arbitrary casing/acronyms
    are not normalized. Unknown Unicode keys are outside this projection.
    """
    if not isinstance(key, str) or not key.isascii() or len(key) > 512:
        raise UnsupportedSettings('An admitted ASCII native configuration key is required')
    result = []; uppercase = True
    for character in key:
        if character == '-':
            uppercase = True
        else:
            result.append(character.upper() if uppercase else character)
            uppercase = False
    return ''.join(result)


def _string(values, tag, *, maximum):
    rows = values.get(tag)
    if not isinstance(rows, (tuple, list)) or len(rows) != 1 or not isinstance(rows[0], bytes) or len(rows[0]) > maximum:
        raise UnsupportedSettings('Native configuration string is absent, repeated or oversized')
    try:
        return rows[0].decode('utf8', 'strict')
    except UnicodeDecodeError as error:
        raise UnsupportedSettings('Native configuration string is not valid UTF-8') from error


def _entries(rows):
    if not isinstance(rows, (tuple, list)) or len(rows) > 20000:
        raise UnsupportedSettings('A bounded native configuration-entry list is required')
    result = []; size = 0
    for raw in rows:
        if not isinstance(raw, bytes) or len(raw) > 1024 * 1024:
            raise UnsupportedSettings('A bounded native configuration entry is required')
        size += len(raw)
        if size > 16 * 1024 * 1024:
            raise UnsupportedSettings('Native configuration entries exceed the admitted response size')
        try:
            entry = decode(raw)
        except ValueError as error:
            raise UnsupportedSettings('Native configuration entry is malformed') from error
        key = _string(entry, 1, maximum=512)
        value = _string(entry, 2, maximum=1024 * 1024)
        if not key.isascii():
            raise UnsupportedSettings('Native Unicode configuration-key mapping is not verified')
        if field_name(key) in _FIELDS:
            if len(value) > 256 or len(result) >= 256:
                raise UnsupportedSettings('Selected native configuration fields exceed the admitted bound')
            result.append((key, value))
    return tuple(result)


def project_metadata(metadata):
    """Retain only selected keys/values, version, and complete-reply count.

    The plain record survives idle feature reloads and contains no login,
    account identity or unrelated configuration. An empty selection is valid
    when a nonempty complete metadata reply omitted these constructor fields.
    """
    if not isinstance(metadata, Mapping):
        raise UnsupportedSettings('A complete native metadata reply is required')
    if metadata.get('kind') == _KIND:
        version = metadata.get('metadataVersion'); count = metadata.get('entryCount')
        entries = metadata.get('entries')
        if (metadata.get('schema') != _SCHEMA or type(count) is not int or not 0 < count <= 20000
                or not isinstance(version, str) or not version or not version.isascii() or len(version) > 256
                or not isinstance(entries, (tuple, list)) or len(entries) > min(count, 256)):
            raise UnsupportedSettings('Selected native metadata provenance is incomplete')
        for row in entries:
            if (not isinstance(row, (tuple, list)) or len(row) != 2 or not isinstance(row[0], str)
                    or not isinstance(row[1], str) or field_name(row[0]) not in _FIELDS or len(row[1]) > 256):
                raise UnsupportedSettings('Selected native metadata field is invalid')
        segment = metadata.get('segmentedContentVersion')
        if segment is not None and (not isinstance(segment, str) or not segment.isascii() or len(segment) > 256):
            raise UnsupportedSettings('Selected segmented-content provenance is invalid')
        return dict(schema=_SCHEMA, kind=_KIND, metadataVersion=version, entryCount=count,
                    entries=tuple(tuple(row) for row in entries), segmentedContentVersion=segment)
    rows = metadata.get(1)
    if not isinstance(rows, (tuple, list)) or not rows:
        raise UnsupportedSettings('Native metadata configuration entries were not returned')
    version = _string(metadata, 10, maximum=256)
    if not version or not version.isascii():
        raise UnsupportedSettings('Native metadata version was not returned')
    selected = _entries(rows)
    # MetadataResponse.LatestSegmentedContentVersion is proto23. It qualifies
    # neutral cache variants independently of the data-version string10.
    segment = _string(metadata, 23, maximum=256) if metadata.get(23) else None
    if segment is not None and not segment.isascii():
        raise UnsupportedSettings('Native segmented-content version is invalid')
    return dict(schema=_SCHEMA, kind=_KIND, metadataVersion=version, entryCount=len(rows),
                entries=selected, segmentedContentVersion=segment)


def _boolean(value, name='ReduceColiseumRandom'):
    # Boolean.TryParse3ABB820 and TrimWhiteSpaceAndNull3ABBD10 trim native
    # Char.IsWhiteSpace plus null at both ends, then compare True/False.
    start, end = 0, len(value)
    while start < end and value[start] in _TRIM:
        start += 1
    while end > start and value[end - 1] in _TRIM:
        end -= 1
    value = value[start:end]
    if value.isascii() and value.lower() in ('true', 'false'):
        return value.lower() == 'true'
    raise UnsupportedSettings(name + ' is not a valid native boolean')


def _single(value, name):
    # Selected conventional invariant numeric literals. Native also accepts
    # nonfinite/special forms; these are outside the finite combat admission.
    stripped = value.strip(' \t\n\r\v\f')
    if not value.isascii() or not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?', stripped):
        raise UnsupportedSettings(name + ' is not an admitted native Single literal')
    try:
        return f32(float(stripped))
    except (ValueError, OverflowError) as error:
        raise UnsupportedSettings(name + ' is not a finite native Single value') from error


def _int32(value, name):
    # Convert.ChangeType(..., Int32, InvariantCulture): this bounded admitted
    # conventional integer grammar rejects fractional, grouping and overflow.
    stripped = value.strip(' \t\n\r\v\f')
    if not value.isascii() or not re.fullmatch(r'[+-]?\d+', stripped):
        raise UnsupportedSettings(name + ' is not an admitted native Int32 literal')
    result = int(stripped)
    if not -(1 << 31) <= result < (1 << 31):
        raise UnsupportedSettings(name + ' exceeds native Int32')
    return result


def _apply(values, entries, *, fields):
    # Preserve source list order, including aliases/duplicate keys mapping to
    # one field. Deduplicating raw keys first would change A/B/A override order.
    for key, raw in entries:
        name = field_name(key)
        if name not in fields:
            continue
        if name in _BOOLEAN_FIELDS:
            value = _boolean(raw, name)
        elif name in _FLOAT_FIELDS:
            value = _single(raw, name)
        elif name in _INT_FIELDS:
            value = _int32(raw, name)
        elif name == 'PlayerAutoTargetingTacticType':
            if not raw.isascii() or raw.upper() not in _TACTICS:
                raise UnsupportedSettings('Native automatic targeting tactic name is not verified')
            value = raw.upper()  # Exact known EnumUtil ordinal-ignore-case match.
        else:
            if (not raw and name == 'PlayerAutoTargetingWeightSetID') or not raw.isascii() or any(ord(c) < 32 for c in raw):
                raise UnsupportedSettings('Native automatic targeting weight-set ID is unavailable')
            value = raw
        values[name] = value


def _resolved(metadata, initial, expected_metadata_version):
    selected = project_metadata(metadata); version = selected['metadataVersion']
    if not re.fullmatch(r'0\.41\.1(?::[A-Za-z0-9_.:+-]+)?', version):
        raise UnsupportedSettings('Native Coliseum settings client base version is not verified')
    if expected_metadata_version is not None and version != expected_metadata_version:
        raise UnsupportedSettings('Native Coliseum metadata version differs from the required version')
    if not isinstance(initial, Mapping):
        raise UnsupportedSettings('Held native initial account configuration is required')
    return selected, _entries(initial.get(4, []))


def resolve(metadata, initial, *, expected_metadata_version=None):
    """Resolve global metadata, then held InitialData4 account overrides.

    Decoder base must remain0.41.1. A different data hash under this base is
    accepted only for these named scalar fields. Callers can pin an exact
    metadata version independently when another projection requires it.
    """
    selected, overrides = _resolved(metadata, initial, expected_metadata_version)
    values = dict(_DEFAULTS)
    _apply(values, selected['entries'], fields=_CONSTANT_FIELDS)
    _apply(values, overrides, fields=_CONSTANT_FIELDS)
    return configuration.NativeConstants(configuration.DATA_VERSION,
        values['PlayerAutoTargetingTacticType'], values['PlayerAutoTargetingWeightSetID'],
        values['ReduceColiseumRandom'])


def resolve_source_damage_settings(metadata, initial, *, expected_metadata_version=None):
    """Resolve the ten additional scalar fields; this does not load tables."""
    import journey_source_damage as source_damage
    selected, overrides = _resolved(metadata, initial, expected_metadata_version)
    values = dict(_SOURCE_DEFAULTS)
    _apply(values, selected['entries'], fields=_SOURCE_FIELDS)
    _apply(values, overrides, fields=_SOURCE_FIELDS)
    result = source_damage.SourceDamageSettings(configuration.DATA_VERSION, selected['metadataVersion'],
        values['UnitDamageModLevelDeltaMax'], values['UnitDamageModLevelDeltaMin'], values['UnitDamageModPerLevelDelta'],
        values['UnitDamageModEraLevelDeltaMax'], values['UnitDamageModEraLevelDeltaMin'], values['UnitDamageModPerEraLevelDelta'],
        values['EraLevelDeltaTableEnabled'], values['EraLevelDeltaTableId'],
        values['RelicLevelDeltaEnabled'], values['RelicLevelDeltaTableId'], selected.get('segmentedContentVersion'))
    source_damage.validate_settings(result)
    return result


def resolve_combat_settings(metadata, initial, *, expected_metadata_version=None):
    """Resolve selected proven combat/AI fields after metadata/account overrides.

    Defaults are source-backed constructor or allocation values, conditioned
    on a valid complete metadata reply. No partial capture or unrelated field
    can establish that the corresponding complete metadata list was received.
    """
    selected, overrides = _resolved(metadata, initial, expected_metadata_version)
    values = dict(_COMBAT_DEFAULTS)
    _apply(values, selected['entries'], fields=_COMBAT_FIELDS)
    _apply(values, overrides, fields=_COMBAT_FIELDS)
    return CombatSettings(configuration.DATA_VERSION, selected['metadataVersion'], values,
                          selected.get('segmentedContentVersion'))


def resolve_finish_settings(metadata, initial, *, expected_metadata_version=None):
    """Resolve actual concrete-record filters without discarding enabled logs."""
    selected, overrides = _resolved(metadata, initial, expected_metadata_version)
    values = dict(_FINISH_DEFAULTS)
    _apply(values, selected['entries'], fields=_FINISH_FIELDS)
    _apply(values, overrides, fields=_FINISH_FIELDS)
    return FinishSettings(configuration.DATA_VERSION, selected['metadataVersion'], values,
                          selected.get('segmentedContentVersion'))


def _read_metadata(session):
    """One read-only metadata request per hour, with per-call account overrides.

    Request matches the existing native mod-level metadata owner. Cache only
    the selected projection, never the full metadata response or account data.
    """
    cached = getattr(session, _CACHE, None); now = time.monotonic()
    if (not isinstance(cached, dict) or not isinstance(cached.get('metadata'), dict)
            or cached['metadata'].get('schema') != _SCHEMA or type(cached.get('loadedAt')) not in (int, float)
            or not 0 <= now - cached['loadedAt'] < 3600):
        from protocol import ALLOWED_METHODS
        ALLOWED_METHODS.add(('ContentRpc', 'GetMetadata'))
        specs = field(2, 'StandaloneWindows64') + field(13, CLIENT_VERSION) + field(14, CLIENT_BUILD) + field(15, 'ROW')
        response = session.rpc('ContentRpc', 'GetMetadata', field(1, specs) + field(2, 1))
        cached = dict(loadedAt=now, metadata=project_metadata(response))
        setattr(session, _CACHE, cached)
    return cached.get('metadata')


def read(session, *, expected_metadata_version=None):
    """Preserve the three-field NativeConstants API and shared hourly read."""
    return resolve(_read_metadata(session), session._initial, expected_metadata_version=expected_metadata_version)


def read_source_damage_settings(session, *, expected_metadata_version=None):
    """Use the same selected metadata cache, with current account overrides."""
    return resolve_source_damage_settings(_read_metadata(session), session._initial,
                                          expected_metadata_version=expected_metadata_version)


def read_combat_settings(session, *, expected_metadata_version=None):
    """Read through the same hourly selected cache; never read InitialData."""
    return resolve_combat_settings(_read_metadata(session), session._initial,
                                  expected_metadata_version=expected_metadata_version)


def read_finish_settings(session, *, expected_metadata_version=None):
    """Reuse the consolidated selected metadata read and current overrides."""
    return resolve_finish_settings(_read_metadata(session), session._initial,
                                  expected_metadata_version=expected_metadata_version)
