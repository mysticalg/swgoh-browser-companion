"""Native ProcessSourceDamage13DAB60, before context, critical and mitigation.

GameAssembly0.41.1 SHA-256
be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.
UnitController.IsEraUnit22D selects the branch. Initialize1C42625 copies the
controller-wide IBattleController.IsEraBattle flag, not CurrentEraLevel>0.
Ordinary units receive level plus relic-table factors. Era units receive one
Era factor, from the enabled table or linear settings. All inputs are explicit.

GetRelicLevelDeltaMod1D86500/GetEraLevelDeltaMod1D868F0 read cached controller
enabled flags separately from GameConstants.EraLevelDeltaTableEnabledCC0.
Same owner/disabled returns0. Otherwise they search the actual delta, then
one key toward0 until found; key0 is never queried. Unknown tables are not a
native null-table observation and are rejected when reached. No transport.
"""
from collections.abc import Mapping
from dataclasses import dataclass

from journey_damage import f32
from journey_unit_values import relic_level


VERSION = '0.41.1:e3_sd4ruRxmH3SwIiNsItA'


if 'UnsupportedSourceDamage' not in globals():
    class UnsupportedSourceDamage(ValueError):
        pass


_previous_types = {name: globals().get(name) for name in
                   ('SourceDamageSettings', 'UnitInputs', 'DeltaTable', 'ControllerDeltas')}


@dataclass(frozen=True)
class SourceDamageSettings:
    version: str
    metadata_version: str
    level_delta_max: float
    level_delta_min: float
    per_level_delta: float
    era_level_delta_max: float
    era_level_delta_min: float
    per_era_level_delta: float
    era_level_delta_table_enabled: bool
    era_level_delta_table_id: str
    relic_level_delta_enabled: bool
    relic_level_delta_table_id: str
    segmented_content_version: str | None = None


@dataclass(frozen=True)
class UnitInputs:
    is_era_unit: bool
    level: int | None
    era_level: int | None
    relic_tier: int | None
    owner: int | None


@dataclass(frozen=True)
class DeltaTable:
    table_id: str
    metadata_version: str
    values: Mapping
    segmented_content_version: str | None = None


@dataclass(frozen=True)
class ControllerDeltas:
    """Actual BattleUnitsController C0/D0 fields and loaded table objects."""
    relic_enabled: bool
    relic_table: DeltaTable | None
    era_enabled: bool
    era_table: DeltaTable | None


# Fixed-schema immutable inputs may survive an idle feature reload. Retain
# concrete identities, while refreshing the pure module functions below.
for _name, _previous in _previous_types.items():
    if _previous is not None:
        globals()[_name] = _previous
del _name, _previous, _previous_types


def _number(value):
    if type(value) not in (int, float):
        raise UnsupportedSourceDamage('An explicit finite native float32 input is required')
    try:
        return f32(value)
    except (ValueError, OverflowError) as error:
        raise UnsupportedSourceDamage('Native source damage scalar is not finite float32') from error


def _integer(value):
    if type(value) is not int or not -(1 << 31) <= value < 1 << 31:
        raise UnsupportedSourceDamage('An actual native signed unit-level value is required')
    return value


def _boolean(value, name):
    if type(value) is not bool:
        raise UnsupportedSourceDamage('Actual native ' + name + ' flag is required')
    return value


def _delta(left, right):
    return (_integer(left) - _integer(right) + (1 << 31)) % (1 << 32) - (1 << 31)


def validate_settings(settings):
    if not isinstance(settings, SourceDamageSettings) or settings.version != VERSION:
        raise UnsupportedSourceDamage('The resolved native source-damage settings are required')
    if not isinstance(settings.metadata_version, str) or not settings.metadata_version:
        raise UnsupportedSourceDamage('Actual metadata version provenance is required')
    for name in ('level_delta_max', 'level_delta_min', 'per_level_delta',
                 'era_level_delta_max', 'era_level_delta_min', 'per_era_level_delta'):
        _number(getattr(settings, name))
    if settings.level_delta_min > settings.level_delta_max or settings.era_level_delta_min > settings.era_level_delta_max:
        raise UnsupportedSourceDamage('Native source-damage clamp bounds are invalid')
    _boolean(settings.era_level_delta_table_enabled, 'GameConstants Era table')
    _boolean(settings.relic_level_delta_enabled, 'GameConstants relic table')
    for enabled, value in ((settings.era_level_delta_table_enabled, settings.era_level_delta_table_id),
                           (settings.relic_level_delta_enabled, settings.relic_level_delta_table_id)):
        if not isinstance(value, str) or enabled and not value:
            raise UnsupportedSourceDamage('Actual native source-damage table identity is required')
    if settings.segmented_content_version is not None and not isinstance(settings.segmented_content_version, str):
        raise UnsupportedSourceDamage('Native segmented-content provenance is invalid')


def _linear(delta, minimum, maximum, per_delta):
    value = _number(_number(delta) * _number(per_delta))
    return min(_number(maximum), max(_number(minimum), value))


def _table_modifier(attacker, target, *, enabled, table, settings, era):
    if not _boolean(enabled, 'controller Era/relic table'):
        return _number(0)
    if type(attacker.owner) is not int or attacker.owner not in (0, 1) or type(target.owner) is not int or target.owner not in (0, 1):
        raise UnsupportedSourceDamage('Actual IBattleUnit.Owner values are required')
    if attacker.owner == target.owner:
        return _number(0)
    identity = settings.era_level_delta_table_id if era else settings.relic_level_delta_table_id
    if (not isinstance(table, DeltaTable) or table.table_id != identity
            or table.metadata_version != settings.metadata_version
            or table.segmented_content_version != settings.segmented_content_version
            or not isinstance(table.values, Mapping)):
        raise UnsupportedSourceDamage('The actual enabled Era/relic delta table is unavailable or unqualified')
    rows = {}
    for key, value in table.values.items():
        rows[_integer(key)] = _number(value)
    if era:
        delta = _delta(attacker.era_level, target.era_level)
    else:
        try:
            left, right = relic_level(attacker.relic_tier), relic_level(target.relic_tier)
        except ValueError as error:
            raise UnsupportedSourceDamage(str(error)) from error
        delta = _delta(max(0, left), max(0, right))
    if delta == 0:
        return _number(0)
    # Equivalent to the native one-step search toward0, avoiding an unbounded
    # loop for signed int32 Era levels. It never tests the table's key0.
    keys = [key for key in rows if 0 < key <= delta] if delta > 0 else [key for key in rows if delta <= key < 0]
    if not keys:
        return _number(0)
    return rows[max(keys) if delta > 0 else min(keys)]


def process_source_damage(source_stat, multiplier, additive, *, has_source_stat,
                          attacker, target, settings, controller_deltas=None):
    """Actual pre-context source factor, including level/relic/Era scaling.

    has_source_stat=False means verified native effect stat byte0; additive is
    then ignored. None is never interpreted as a missing stat's numeric0.
    Cached controller flags are explicit because overrides can otherwise make
    them differ from current GameConstants flags. Only reached tables are read.
    """
    validate_settings(settings)
    if not isinstance(attacker, UnitInputs) or not isinstance(target, UnitInputs):
        raise UnsupportedSourceDamage('Actual attacker and target source-damage unit inputs are required')
    if not _boolean(has_source_stat, 'effect source-stat'):
        value = _number(0)
    else:
        value = _number(_number(_number(source_stat) * _number(multiplier)) + _number(additive))
    if not _boolean(attacker.is_era_unit, 'BattleUnitController.IsEraUnit'):
        level = _linear(_delta(attacker.level, target.level), settings.level_delta_min,
                        settings.level_delta_max, settings.per_level_delta)
        value = _number(_number(_number(1) + level) * value)
        if not isinstance(controller_deltas, ControllerDeltas):
            raise UnsupportedSourceDamage('Actual cached controller relic-table state is required')
        relic = _table_modifier(attacker, target, enabled=controller_deltas.relic_enabled,
                               table=controller_deltas.relic_table, settings=settings, era=False)
        return _number(_number(relic + _number(1)) * value)
    if settings.era_level_delta_table_enabled:
        if not isinstance(controller_deltas, ControllerDeltas):
            raise UnsupportedSourceDamage('Actual cached controller Era-table state is required')
        era = _table_modifier(attacker, target, enabled=controller_deltas.era_enabled,
                             table=controller_deltas.era_table, settings=settings, era=True)
    else:
        era = _linear(_delta(attacker.era_level, target.era_level), settings.era_level_delta_min,
                      settings.era_level_delta_max, settings.per_era_level_delta)
    return _number(value * _number(era + _number(1)))
