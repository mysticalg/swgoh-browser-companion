"""Native local encounter records and observed battle-stat serialization.

Build0.41.1. No request transport, reward handling or invented win/quest
counts. Statistics must be updated at genuine native combat checkpoints;
supplying a terminal outcome does not create any statistics or health state.
Complete battle-state serialization/finish lifecycle remain separate.
"""
from dataclasses import dataclass, field
from copy import deepcopy
import math
from journey_damage import f32


if 'UnsupportedResult' not in globals():
    class UnsupportedResult(ValueError):
        pass


_retained_result_types = {name: globals().get(name) for name in (
    'EncounterEndedRecord', 'RecordController', 'StatisticsUnit', 'UnitStatistics',
    'CategoryStatistics', 'BattleStatistics', 'FinalUnitObservation', 'ScalarStatistics')}


def _retain_result_type(current):
    """Refresh fixed-schema methods while retaining concrete reload identity.

    Dataclass frozen setters close over their original class. Keep those
    setters, and replace the other descriptors only after matching schemas;
    existing instances and earlier from-imports stay concretely valid.
    """
    previous = _retained_result_types[current.__name__]
    if previous is None:return current
    if tuple(previous.__dataclass_fields__) != tuple(current.__dataclass_fields__):
        raise RuntimeError('Retained native result schema changed: ' + current.__name__)
    for name, descriptor in vars(current).items():
        if name not in ('__dict__', '__weakref__', '__setattr__', '__delattr__'):
            setattr(previous, name, descriptor)
    return previous


def signed(value, bits):
    return (value + (1 << (bits - 1))) % (1 << bits) - (1 << (bits - 1))


def _integer(value, bits=32):
    if type(value) is not int or not -(1 << (bits - 1)) <= value < 1 << (bits - 1):
        raise UnsupportedResult('Explicit native signed integer is required')
    return value


def _text(value):
    if not isinstance(value, str) or not value:
        raise UnsupportedResult('Explicit native identifier is required')
    return value


def _cvtt(value, bits):
    if not math.isfinite(value) or value < -(1 << (bits - 1)) or value >= 1 << (bits - 1):
        return -(1 << (bits - 1))
    return int(value)


def _away(value):
    # System.Math.Round(value,0,MidpointRounding.AwayFromZero).
    # Above2^52 every finite double already represents an integer.
    if abs(value) >= 1 << 52:
        return value
    whole = math.floor(abs(value))
    result = whole + (abs(value) - whole >= .5)
    return math.copysign(result, value)


def native_outcome(status, override):
    """BattleFsmController.get_BattleOutcome19A9780, native enum result.

    A mapping of the actual FSM fields, not an inference from HP or a target.
    WIN0/LOSS1/RETREAT2/DRAW3 differ from protocol outcome1/2/3/4.
    """
    if any(type(value) is not int or value not in range(6) for value in (status, override)):
        raise UnsupportedResult('Native encounter status/override is absent')
    if override in (2, 3, 4, 5):
        return {2: 0, 3: 1, 4: 3, 5: 2}[override]
    if status == 2:
        return 0
    if status == 4:
        return 3
    if status in (0, 1) and override in (0, 1):
        return 2
    return 1


def duration_seconds(current_timestamp, start_timestamp, server_drift, debug_offset):
    """Stats factory1D8C2CE..1D8C302 uses native TimeInfo SECOND fields.

    This is intentionally not wall-clock time measured by the helper and is
    distinct from the unadjusted relative timestamp on diagnostic records.
    """
    for value in (current_timestamp, start_timestamp, server_drift, debug_offset):
        _integer(value, 64)
    adjusted = signed(current_timestamp + server_drift, 64)
    adjusted = signed(adjusted + signed(debug_offset - start_timestamp, 64), 64)
    return signed(max(0, adjusted), 32)


@_retain_result_type
@dataclass(frozen=True)
class EncounterEndedRecord:
    encounter_id: str
    result: str
    timestamp: int
    record_index: int
    from_cheat: bool = False


@_retain_result_type
@dataclass
class RecordController:
    """LogEncounterEndedRecord1C2B3F0, including disabled-log index changes.

    ``record_added`` is a synchronous native subscriber boundary. It follows
    domain ``record_battle_record`` and runs before RecordIndex increments.
    Native encounter-ended diagnostic records are not assumed serializable
    into Protos.BattleRecord; the service has a separate CLR-type whitelist.
    """
    start_timestamp: int
    record_index: int = 0
    local_records: list = field(default_factory=list)

    def encounter_ended(self, encounter_id, result, *, log_enabled,
                        current_timestamp, record_battle_record, record_added=None):
        _integer(self.start_timestamp, 64); _integer(self.record_index)
        _text(encounter_id); _text(result)
        if type(log_enabled) is not bool:
            raise UnsupportedResult('Native record-type logging decision is absent')
        record = None
        if log_enabled:
            if not callable(current_timestamp) or not callable(record_battle_record):
                raise UnsupportedResult('Native record clock/domain callback is absent')
            now = current_timestamp(); _integer(now, 64)
            record = EncounterEndedRecord(encounter_id, result,
                signed(now - self.start_timestamp, 64), self.record_index)
            record_battle_record(record)
            self.local_records.append(record)
            if record_added is not None:
                if not callable(record_added):
                    raise UnsupportedResult('Native RecordAdded subscriber is absent')
                record_added(record)
        self.record_index = signed(self.record_index + 1, 32)
        return record


@_retain_result_type
@dataclass(frozen=True)
class StatisticsUnit:
    key: str              # Runtime controller identity, not a base definition.
    unit_id: str          # Actual UnitDO.Id used by native per-unit turn stats.
    owner: int            # Native BattleTurnOwner: player0/opponent1.
    categories: tuple     # Current native category-set enumeration order.

    def validate(self):
        _text(self.key); _text(self.unit_id)
        if type(self.owner) is not int or self.owner not in (0, 1):
            raise UnsupportedResult('Native unit owner is absent')
        if type(self.categories) is not tuple or len(set(self.categories)) != len(self.categories):
            raise UnsupportedResult('Current unique native categories are required')
        for category in self.categories:
            _text(category)


@_retain_result_type
@dataclass
class UnitStatistics:
    damage_dealt: float = 0
    damage_received: float = 0
    healing_dealt: float = 0
    kills: int = 0
    deaths: int = 0
    criticals: int = 0

    def validate(self):
        for value in (self.damage_dealt, self.damage_received, self.healing_dealt):
            f32(value)
        for value in (self.kills, self.deaths, self.criticals):
            _integer(value)


@_retain_result_type
@dataclass
class CategoryStatistics(UnitStatistics):
    unit_count: int = 0


@_retain_result_type
@dataclass
class BattleStatistics:
    """Actual fresh BattleStatController bookkeeping at named checkpoints.

    Only native source-player damage/healing enters unit statistics.
    Native opponent death and player kill callbacks are separate; this class
    never infers either callback from an outcome or a requested quest total.
    """
    unit_stats: dict = field(default_factory=dict)
    turn_counts: dict = field(default_factory=dict)
    player_turn_count: int = 0
    most_damage_per_hit: float = 0
    current_enemy_deaths_per_turn: int = 0
    most_enemy_deaths_per_turn: int = 0

    def _unit(self, unit):
        if not isinstance(unit, StatisticsUnit):
            raise UnsupportedResult('Actual native statistics unit is required')
        unit.validate()
        return self.unit_stats.setdefault(unit.key, UnitStatistics())

    def damage_applied(self, owner, target, amount, is_critical):
        """Native DamageApplied1C302A0; call with its actual amount."""
        owner.validate(); target.validate(); amount = f32(amount)
        if type(is_critical) is not bool:
            raise UnsupportedResult('Native critical result is absent')
        if owner.owner != 0:
            return
        if target.owner == 1 and amount > self.most_damage_per_hit:
            self.most_damage_per_hit = amount
        victim = self._unit(target)
        victim.damage_received = f32(f32(victim.damage_received) + amount)
        attacker = self._unit(owner)
        attacker.damage_dealt = f32(f32(attacker.damage_dealt) + amount)
        if is_critical:
            attacker.criticals = signed(attacker.criticals + 1, 32)

    def healing_applied(self, healer, health_amount, shield_amount):
        """Native HealingApplied1C305A0; stage recovery does not call it."""
        healer.validate()
        if healer.owner != 0:
            return
        amount = f32(max(0, f32(health_amount)) + max(0, f32(shield_amount)))
        if amount > 0:
            row = self._unit(healer)
            row.healing_dealt = f32(f32(row.healing_dealt) + amount)

    def turn_started(self, owner):
        # BattleStatTrackingController.TurnStarted is a separate callback.
        owner.validate()
        if owner.owner == 0:
            self.player_turn_count = signed(self.player_turn_count + 1, 32)
            self.turn_counts[owner.unit_id] = signed(self.turn_counts.get(owner.unit_id, 0) + 1, 32)

    def unit_killed(self, killer):
        killer.validate()
        if killer.owner == 0:
            row = self._unit(killer); row.kills = signed(row.kills + 1, 32)

    def unit_died(self, victim):
        victim.validate()
        if victim.owner == 1:
            self.current_enemy_deaths_per_turn = signed(self.current_enemy_deaths_per_turn + 1, 32)
            row = self._unit(victim); row.deaths = signed(row.deaths + 1, 32)

    def finalize_enemy_deaths(self):
        # Tracking.FinalizeStats/RecordEnemyDeathsFromPreviousTurn1C31B80.
        # Also occurs in Tracking.TurnStarted; its other streak logic is not
        # replaced by this leaf. Integrators must not double-count UnitDied.
        self.most_enemy_deaths_per_turn = max(self.most_enemy_deaths_per_turn,
                                             self.current_enemy_deaths_per_turn)
        self.current_enemy_deaths_per_turn = 0


def aggregate_categories(unit_stats, current_units, original_player_squad):
    """Factory1D8B990..1D8BE35; float32 sums precede squad unit counts.

    Stats dictionary preserves first-insertion controller order. Native
    categories are current controller categories, not only initial tags.
    Unit counts come from the actual original player squad, including units
    without damage statistics. They are not counts of kills/survivors.
    """
    result = {}
    for key, row in unit_stats.items():
        if key not in current_units or not isinstance(row, UnitStatistics):
            raise UnsupportedResult('Statistics controller identity is missing')
        row.validate(); unit = current_units[key]; unit.validate()
        for category in unit.categories:
            if category not in result:
                result[category] = CategoryStatistics(*(f32(getattr(row, name)) for name in
                    ('damage_dealt', 'damage_received', 'healing_dealt')),
                    row.kills, row.deaths, row.criticals)
                continue
            out = result[category]
            for name in ('damage_dealt', 'damage_received', 'healing_dealt'):
                setattr(out, name, f32(f32(getattr(out, name)) + f32(getattr(row, name))))
            for name in ('kills', 'deaths', 'criticals'):
                setattr(out, name, signed(getattr(out, name) + getattr(row, name), 32))
    for unit in original_player_squad:
        unit.validate()
        for category in unit.categories:
            row = result.setdefault(category, CategoryStatistics())
            row.unit_count = signed(row.unit_count + 1, 32)
    return result


@_retain_result_type
@dataclass(frozen=True)
class FinalUnitObservation:
    """Actual local simulation state; deliberately not a wire BattleUnitState.

    Native BattleUnitStateDO construction/translation also needs decimal HP
    percentages, native cooldown representation and full state-list admission.
    These raw observations preserve actual damage/carryover without claiming
    that missing serialization has run or substituting full health on a win.
    """
    controller_key: str
    unit_id: str
    current_health: int
    current_permanent_shield: int
    maximum_health: int
    maximum_permanent_shield: int
    speed_fill: float
    speed_overflow: float
    cooldowns: dict
    has_fled: bool
    death_required: bool
    unscathed: bool


def capture_final_units(units, identities, *, stat, unscathed, pending_operations=()):
    """Capture live local state with native current-HP/permanent-shield clamps.

    ``identities`` maps controller keys to actual UnitDO.Id. ``unscathed``
    supplies the real native damage latch; it is not inferred from restored
    HP/protection. This is a reviewable local observation, not an RPC payload.
    """
    if pending_operations:
        raise UnsupportedResult('Final state callbacks are incomplete: ' + ', '.join(pending_operations))
    if not callable(stat) or not callable(unscathed):
        raise UnsupportedResult('Current native stat/damage-latch queries are absent')
    output = []
    for unit in units:
        if unit.id not in identities:
            raise UnsupportedResult('Actual native UnitDO.Id is absent')
        _text(unit.id); unit_id = _text(identities[unit.id])
        health = _integer(unit.health); shield = _integer(unit.protection)
        maximum_health = _cvtt(f32(stat(unit, 1)), 32)
        maximum_shield = _cvtt(f32(stat(unit, 28)), 32)
        native_unscathed = unscathed(unit)
        if any(type(value) is not bool for value in (unit.fled, unit.death_required_for_encounter, native_unscathed)):
            raise UnsupportedResult('Native fled/death-required/unscathed flags are absent')
        cooldowns = dict(unit.cooldowns)
        for key, value in cooldowns.items():
            _text(key); _integer(value)
        output.append(FinalUnitObservation(unit.id, unit_id, min(max(0, health), maximum_health),
            max(0, shield), maximum_health, maximum_shield, f32(unit.speed_fill),
            f32(unit.speed_overflow), deepcopy(cooldowns), unit.fled,
            unit.death_required_for_encounter, native_unscathed))
    return output


@_retain_result_type
@dataclass(frozen=True)
class ScalarStatistics:
    """Explicit actual factory inputs; zero is never substituted for unknown."""
    squad_size: int
    maximum_squad_size: int
    duration_seconds: int
    turn_count: int
    reinforcements_deployed: int
    successful_evasions: int
    out_of_turn_moves: int
    turn_meter_removal: float    # Native double accumulation.
    most_enemies_defeated_per_turn: int
    special_ability_count: int
    critical_streak: int
    most_damage_per_hit: float  # Native float accumulation.

    def proto(self):
        mapping = {'squadSize': self.squad_size, 'maxSquadSize': self.maximum_squad_size,
                   'battleDurationInSeconds': self.duration_seconds,
                   'battleTurnCount': self.turn_count,
                   'playerReinforcementsDeployed': self.reinforcements_deployed,
                   'playerSuccessfulEvasions': self.successful_evasions,
                   'playerOutOfTurnMoves': self.out_of_turn_moves,
                   'playerMostEnemiesDefeatedPerTurn': self.most_enemies_defeated_per_turn,
                   'playerSpecialAbilityCount': self.special_ability_count,
                   'playerCritStreak': self.critical_streak}
        for value in mapping.values():
            _integer(value)
        value = float(self.turn_meter_removal)
        if not math.isfinite(value):
            raise UnsupportedResult('Finite native turn-meter removal is required')
        mapping['playerTurnMeterRemoval'] = ((1 << 63) - 1 if value > float((1 << 63) - 1)
                                             else _cvtt(_away(value), 64))
        mapping['playerMostDamagePerHit'] = _cvtt(_away(f32(self.most_damage_per_hit)), 32)
        return mapping


def _counts(rows, name_key, count_key):
    result = []
    if type(rows) is not dict:
        raise UnsupportedResult('Actual native counter dictionary is required')
    for name, count in rows.items():
        _text(name); _integer(count)
        result.append({name_key: name, count_key: count})
    return result


def serialize_statistics(*, effects, abilities, categories, scalars, unit_turns,
                         category_turn_streaks, category_streaks_before_enemy,
                         ultimate_charges, missing_operations=()):
    """Build actual BattleCriteriaStats fields; never derives success counts.

    Runtime admission must name every unimplemented statistics checkpoint.
    A nonempty missing_operations list blocks complete serialization. This
    function does not claim the caller has a complete native battle engine,
    final state or an outcome suitable for submission.
    """
    if missing_operations:
        raise UnsupportedResult('Native result statistics are incomplete: ' + ', '.join(missing_operations))
    if not isinstance(scalars, ScalarStatistics):
        raise UnsupportedResult('Explicit complete native scalar statistics are required')
    if type(ultimate_charges) is not dict:
        raise UnsupportedResult('Actual native ultimate-charge dictionary is required')
    if ultimate_charges:
        raise UnsupportedResult('Ultimate ability charge tracker serialization is not admitted')
    output = scalars.proto()
    output['effectStat'] = _counts(effects, 'effectDescriptiveTag', 'executionCount')
    output['abilityStat'] = _counts(abilities, 'abilityDescriptiveTag', 'executionCount')
    output['unitTurnStat'] = _counts(unit_turns, 'unitId', 'turnCount')
    output['playerCategoryTurnStreak'] = _counts(category_turn_streaks, 'unitCategory', 'unitCount')
    output['playerCategoryTurnStreakBeforeEnemyTurn'] = _counts(category_streaks_before_enemy, 'unitCategory', 'unitCount')
    fields = [('damageFromStat', 'cumulativeDamageAmount', 'damage_dealt', True),
              ('damageToStat', 'cumulativeDamageAmount', 'damage_received', True),
              ('healingFromStat', 'cumulativeHealingAmount', 'healing_dealt', True),
              ('playerCritCountStat', 'critCount', 'criticals', False),
              ('killStat', 'killCount', 'kills', False),
              ('deathStat', 'deathCount', 'deaths', False),
              ('unitStat', 'unitCount', 'unit_count', False)]
    for key, count_key, attribute, floating in fields:
        rows = []
        for category, row in categories.items():
            _text(category)
            if not isinstance(row, CategoryStatistics):
                raise UnsupportedResult('Actual aggregated category statistics are required')
            row.validate(); _integer(row.unit_count)
            value = getattr(row, attribute)
            value = _cvtt(f32(value), 64) if floating else _integer(value)
            rows.append(dict(unitCategory=category, **{count_key: value}))
        output[key] = rows
    output['playerUltimateAbilityStat'] = []; output['enemyUltimateAbilityStat'] = []
    return deepcopy(output)
