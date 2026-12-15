"""Offline native final-unit/BattleState translation, build 0.41.1.

There is no transport, BattleFinish request or reward/quest count fabrication
here. Callers supply actual terminal state and native ordered controller lists.
The source-backed factory covers ordinary characters; summon/transform/
replacement/fleet state construction remains guarded.
"""
from dataclasses import dataclass
from decimal import Decimal, localcontext, ROUND_HALF_UP
from fractions import Fraction
import math

from journey_damage import f32
from journey_results import UnsupportedResult, _integer, _text, signed
from protocol import field


_retained_state_types = {name: globals().get(name) for name in (
    'NativeUnitState', 'NativeBattleState', 'UnscathedLatch', 'FactoryEntry', 'StateQueries')}


def _retain_state_type(current):
    """Keep concrete capture identities and refresh their fixed-schema methods."""
    previous = _retained_state_types[current.__name__]
    if previous is None:return current
    if tuple(previous.__dataclass_fields__) != tuple(current.__dataclass_fields__):
        raise RuntimeError('Retained native state schema changed: ' + current.__name__)
    for name, descriptor in vars(current).items():
        # Frozen dataclass setters retain a closure over the original class.
        if name not in ('__dict__', '__weakref__', '__setattr__', '__delattr__'):
            setattr(previous, name, descriptor)
    return previous


DECIMAL_MAX = (1 << 96) - 1


def _single(value):
    try:
        value = f32(value)
    except (ValueError, OverflowError, TypeError) as exc:
        raise UnsupportedResult('Native finite float32 state is required') from exc
    if not math.isfinite(value):
        raise UnsupportedResult('Nonfinite final-state arithmetic is not admitted')
    return value


def _decimal96(value):
    """Round a positive exact value to System.Decimal's 96-bit/scale28 domain.

    Native HP percentage performs Decimal.Divide followed by Decimal.Multiply,
    not float32 division. Return the represented coefficient/scale, retaining
    only a canonical exact value; this model is statically derived and has no
    new original-execution comparison.
    """
    if value < 0:
        raise UnsupportedResult('Negative HP percentage decimal is not admitted')
    for scale in range(28, -1, -1):
        quotient, remainder = divmod(value.numerator * 10 ** scale, value.denominator)
        twice = remainder * 2
        quotient += twice > value.denominator or (twice == value.denominator and quotient & 1)
        if quotient <= DECIMAL_MAX:
            while scale and quotient % 10 == 0:
                quotient //= 10; scale -= 1
            return quotient, scale
    raise UnsupportedResult('Native percentage decimal overflow')


def _decimal_single(coefficient, scale):
    # Decimal.ToSingle3BEBA7A -> ToDouble3BEFC60. Native double arithmetic:
    # (high32 * 2^64 + unsignedLow64) / DoublePowers10[scale], then CVTSD2SS.
    high = coefficient >> 64
    low = coefficient & ((1 << 64) - 1)
    value = (float(high) * 18446744073709551616.0 + float(low)) / float(10 ** scale)
    return _single(value)


def health_percent(raw_health, clamp_maximum, denominator_maximum):
    """CurrentHPPercent1C3D990, preserving its two stat-query inputs.

    Both maxima are actual modified native stat1, each truncated to int32.
    The caller must read them in native order. Positive maxima only here;
    absent/invalid health stats must not be replaced with an invented1.
    """
    _integer(raw_health)
    first = int(_single(clamp_maximum)); second = int(_single(denominator_maximum))
    if not 0 < first < 1 << 31 or not 0 < second < 1 << 31:
        raise UnsupportedResult('Positive native modified maximum health is required')
    current = min(max(0, raw_health), first)
    numerator, scale = _decimal96(Fraction(current, second))
    numerator, scale = _decimal96(Fraction(numerator * 100, 10 ** scale))
    return _decimal_single(numerator, scale)


def shield_percent(raw_shield, gate_maximum, denominator_maximum=None):
    """CurrentPermanentShieldPercent1C3DF80: float32 math, no upper clamp.

    A nonpositive first maximum returns0 without the second query. Maxima are
    actual shield-controller-owner modified native stat25 (protocol28).
    """
    _integer(raw_shield)
    maximum = int(_single(gate_maximum))
    if not -(1 << 31) <= maximum < 1 << 31:
        raise UnsupportedResult('Native maximum permanent protection is outside int32')
    if maximum <= 0:
        return 0.0
    if denominator_maximum is None:
        raise UnsupportedResult('Second native protection maximum query is absent')
    denominator = int(_single(denominator_maximum))
    if not 0 < denominator < 1 << 31:
        raise UnsupportedResult('Positive second protection maximum is required')
    return _single(_single(_single(max(0, raw_shield)) / _single(denominator)) * 100.0)


def turn_percent(native_fill, *, unit_speed_fill_max):
    """CurrentSpeedFillPercent1C3E150 for the verified nonzero1000 profile.

    The native overflow getter reads its separate20C field, not208+20C. Feed
    that field separately when capturing TurnPercentWithOverflow diagnostics.
    """
    if _single(unit_speed_fill_max) != 1000.0:
        raise UnsupportedResult('Only verified native UnitSpeedFillMax1000 is admitted')
    return _single(_single(_single(native_fill) / 1000.0) * 100.0)


def invariant_percent(value):
    """Native clamp0..100 then Single.ToString(null, invariant), default G7.

    Number.FormatSingle3B7B160 sets7 digits. Its ecvt path passes the legacy
    rounding flag0 to B928D0, whose discarded digit>=5 branch rounds upward;
    ties are away from zero, unlike Python's format(.7g). G uses fixed form
    for exponent>=-4 and <7, otherwise uppercase E with two exponent digits.
    """
    return invariant_single(max(0.0, min(100.0, _single(value))))


def invariant_single(value):
    """Unclamped native Single.ToString(null, invariant), default G7.

    BattleTranslator uses the same formatter through CB4750 for damage and
    recovery. Preserve sign, exponent spelling and legacy halfway rounding.
    """
    value = _single(value)
    if value == 0:
        return '0'
    exact = Decimal.from_float(value)
    with localcontext() as context:
        context.prec = 100
        rounded = exact.quantize(Decimal(1).scaleb(exact.adjusted() - 6), rounding=ROUND_HALF_UP)
        exponent = rounded.adjusted()
        if exponent < -4 or exponent >= 7:
            mantissa = format(rounded.scaleb(-exponent), 'f').rstrip('0').rstrip('.')
            return f'{mantissa}E{"+" if exponent >= 0 else "-"}{abs(exponent):02d}'
        text = format(rounded, 'f')
        return text.rstrip('0').rstrip('.') if '.' in text else text


def ceil_single_int64(value):
    """TranslateBattleUnitStateDO -> BAADC0 CEIL-single -> CVTTSS2SI64."""
    value = _single(value)
    rounded = _single(math.ceil(value))
    if not -(1 << 63) <= rounded < 1 << 63:
        raise UnsupportedResult('Native final-state int64 conversion overflow')
    return int(rounded)


@_retain_state_type
@dataclass(frozen=True)
class NativeUnitState:
    """Fields of actual BattleUnitStateDO consumed by its protocol converter.

    UnitDO/base-calculator maxima are deliberately distinct from the modified
    battle maxima used to compute percentage snapshots. Ability entries must
    already be deduplicated from native special-then-unique AbilityContext
    list order by actual AbilityDO.Definition.Id.
    """
    unit_id: str
    health_percent: float
    shield_percent: float
    turn_percent: float
    base_max_health: float
    base_max_shield: float
    battle_context_max_shield: int
    has_fled: bool
    is_commander: bool
    is_deployed: bool
    is_unscathed: bool
    ability_state: tuple

    def validate(self):
        _text(self.unit_id)
        for value in (self.health_percent, self.shield_percent, self.turn_percent,
                      self.base_max_health, self.base_max_shield):
            _single(value)
        if self.base_max_health <= 0 or self.base_max_shield < 0:
            raise UnsupportedResult('Actual positive/nonnegative UnitDO maxima are required')
        _integer(self.battle_context_max_shield, 64)
        for value in (self.has_fled, self.is_commander, self.is_deployed, self.is_unscathed):
            if type(value) is not bool:
                raise UnsupportedResult('Explicit native final-unit flags are required')
        if type(self.ability_state) is not tuple:
            raise UnsupportedResult('Native ordered ability-state entries are required')
        seen = set()
        for row in self.ability_state:
            if type(row) is not tuple or len(row) != 2:
                raise UnsupportedResult('Native ability identifier/cooldown entry is absent')
            ability, cooldown = row; _text(ability); _integer(cooldown)
            if ability in seen:
                raise UnsupportedResult('Native state factory keeps only first ability identifier')
            seen.add(ability)

    def translated(self):
        self.validate()
        health_ratio = max(0.0, _single(_single(self.health_percent) / 100.0))
        shield_ratio = max(0.0, _single(_single(self.shield_percent) / 100.0))
        return dict(unit_id=self.unit_id,
            health_percent=invariant_percent(self.health_percent),
            shield_percent=invariant_percent(self.shield_percent),
            turn_percent=invariant_percent(self.turn_percent),
            current_health=ceil_single_int64(_single(_single(self.base_max_health) * health_ratio)),
            current_shield=ceil_single_int64(_single(_single(self.base_max_shield) * shield_ratio)),
            max_health=ceil_single_int64(self.base_max_health),
            max_shield=ceil_single_int64(self.base_max_shield),
            battle_context_max_shield=self.battle_context_max_shield,
            has_fled=self.has_fled, is_commander=self.is_commander,
            is_deployed=self.is_deployed, is_unscathed=self.is_unscathed,
            ability_state=tuple(self.ability_state))

    def proto(self):
        """Plain BattleUnitState bytes; no outcome, statistics or transport."""
        data = self.translated()
        mapping = ((1, 'unit_id'), (5, 'health_percent'), (8, 'current_health'),
            (9, 'shield_percent'), (10, 'turn_percent'), (11, 'max_health'),
            (12, 'has_fled'), (13, 'max_shield'), (14, 'is_commander'),
            (15, 'is_deployed'), (16, 'current_shield'),
            (19, 'battle_context_max_shield'), (20, 'is_unscathed'))
        chunks = [_field(tag, data[key]) for tag, key in mapping]
        chunks.extend(field(6, field(1, ability) + _field(2, cooldown)) for ability, cooldown in self.ability_state)
        return b''.join(chunks)


def _field(tag, value):
    return field(tag, value & ((1 << 64) - 1) if isinstance(value, int) else value)


def encounter_index(encounter_id):
    """EncounterIdHelper.GetIndexF9C350, restricted to native numeric IDs."""
    if encounter_id is None or encounter_id == '':
        return 1
    _text(encounter_id)
    colon = encounter_id.find(':')
    if colon > 0:
        suffix = encounter_id[colon + 1:]
        if not suffix or any(c not in '0123456789' for c in suffix):
            raise UnsupportedResult('Native numeric encounter identifier is required')
        value = 0
        for digit in suffix:
            value = signed(value * 10 + ord(digit) - 48, 32)
        return value
    if any(c not in '0123456789' for c in encounter_id):
        raise UnsupportedResult('Native numeric encounter identifier is required')
    return _integer(int(encounter_id))


def encounter_sequence(encounter_id, battle_type, won):
    """TranslateBattleStateDOF93B69..F93BB9: current index minus type offset."""
    if type(battle_type) is not int or battle_type not in range(12) or type(won) is not bool:
        raise UnsupportedResult('Explicit native battle type and actual terminal win flag are required')
    offset = int(won) + 1 if battle_type == 3 else 1 if battle_type in (4, 5) else int(won)
    return signed(encounter_index(encounter_id) - offset, 32)


@_retain_state_type
@dataclass(frozen=True)
class NativeBattleState:
    """Actual post-factory ordered lists, not inferred from survivors/owner.

    The complex native factory handles summons, transforms and squad copies.
    This converter consumes its three output lists explicitly. A caller must
    reject unfinished factory/encounter/counter work via pending_operations.
    """
    encounter_id: str
    battle_data_encounter_id: str
    battle_seed: int
    opponents: tuple
    players: tuple
    player_squad: tuple

    def proto(self, *, battle_type, won, pending_operations):
        if type(pending_operations) is not tuple or pending_operations:
            raise UnsupportedResult('Final-state pending operations must be explicitly empty')
        _integer(self.battle_seed)
        sequence = encounter_sequence(self.encounter_id, battle_type, won)
        # F93BFB..F93C0C emits a fresh BattleData with ONLY BattleSeed and
        # EncounterIndex. Do not resend the original encounters/unit defs.
        battle_data = _field(1, self.battle_seed) + _field(10, encounter_index(self.battle_data_encounter_id))
        chunks = [_field(3, sequence), field(4, battle_data)]
        for tag, rows in ((5, self.opponents), (6, self.players), (7, self.player_squad)):
            if type(rows) is not tuple or any(not isinstance(row, NativeUnitState) for row in rows):
                raise UnsupportedResult('Actual ordered native unit-state lists are required')
            chunks.extend(field(tag, row.proto()) for row in rows)
        return b''.join(chunks)


@_retain_state_type
@dataclass
class UnscathedLatch:
    """Native1E9 lifecycle, separate from current HP and protection.

    Use ``initialized`` only when genuine unit initialization completed; use
    ``checkpoint`` for a continuation captured after that point. A miss that
    never enters ApplyAttackDamage must not call attack_damage_started.
    """
    value: bool

    def __post_init__(self):
        if type(self.value) is not bool:
            raise UnsupportedResult('Actual native unscathed latch is required')

    @classmethod
    def initialized(cls):
        # BattleUnitController.Initialize1C40A47.
        return cls(True)

    @classmethod
    def checkpoint(cls, value):
        return cls(value)

    def attack_damage_started(self):
        # ApplyAttackDamage1C494B2: after native PRE_DAMAGE condition dispatch,
        # before damage validation/pool application. Zero damage still clears.
        self.value = False


@_retain_state_type
@dataclass(frozen=True)
class FactoryEntry:
    """Explicit native controller metadata; no defaults inferred from a row.

    ``unit_id`` is UnitDO.Id, while unit.id may be an unrelated runtime key.
    ``shield_owner`` is the actual controller used by native protection stat
    queries. ``unscathed`` is the current lifecycle latch or captured value.
    """
    unit: object
    unit_id: str
    combat_type: int
    unit_class: int
    summoned: bool
    transformed: bool
    temporary_ownership: bool
    original_unit_id: str | None
    shield_owner: object
    unscathed: UnscathedLatch

    def validate(self):
        _text(self.unit_id)
        if type(self.combat_type) is not int or self.combat_type != 1:
            raise UnsupportedResult('Only ordinary character state factory is implemented')
        if type(self.unit_class) is not int or not 0 <= self.unit_class <= 255:
            raise UnsupportedResult('Actual native unit-class byte is required')
        for value in (self.summoned, self.transformed, self.temporary_ownership):
            if type(value) is not bool:
                raise UnsupportedResult('Explicit native factory membership flags are required')
        if self.summoned or self.transformed or self.original_unit_id is not None:
            raise UnsupportedResult('Summon, transform and replaced-UnitDO state factory is not implemented')
        if self.shield_owner is None:
            raise UnsupportedResult('Actual native shield-controller owner is required')
        if not isinstance(self.unscathed, UnscathedLatch):
            raise UnsupportedResult('Native unscathed lifecycle/captured latch is required')
        self.unscathed.__post_init__()
        for value in (self.unit.health, self.unit.protection):
            _integer(value)
        if type(self.unit.fled) is not bool:
            raise UnsupportedResult('Actual native fled state is required')


@_retain_state_type
@dataclass(frozen=True)
class StateQueries:
    """Real runtime stat and native ability-controller queries.

    modified_stat(controller, protocol_stat) reads the battle-controller stat;
    unit_do_stat(entry, protocol_stat) reads the actual UnitDO IStatCalculator
    after clearing its context, not battle modifiers. ability_contexts(entry,
    kind) returns actual ordered (AbilityDO.Definition.Id, CooldownCounter)
    tuples from kind='special' (+100), then kind='unique' (+110). Native state
    does not snapshot basic/leader/ultimate/granted contexts in this dictionary.
    The caller must provide a stable query
    interval with no queued/missing reactions; this helper creates no stats.
    """
    modified_stat: object
    unit_do_stat: object
    ability_contexts: object
    unit_speed_fill_max: float

    def validate(self):
        if any(not callable(callback) for callback in (self.modified_stat, self.unit_do_stat, self.ability_contexts)):
            raise UnsupportedResult('Functional native state queries are required')
        if _single(self.unit_speed_fill_max) != 1000:
            raise UnsupportedResult('Only verified native UnitSpeedFillMax1000 is admitted')


def _ability_snapshot(entries):
    if type(entries) is not tuple:
        raise UnsupportedResult('Native ordered special/unique AbilityContext snapshots are required')
    seen = set(); output = []
    for row in entries:
        if type(row) is not tuple or len(row) != 2:
            raise UnsupportedResult('Actual AbilityDO identifier/cooldown tuple is absent')
        ability, cooldown = row; _text(ability); _integer(cooldown)
        if ability not in seen:
            seen.add(ability); output.append(row)
    return tuple(output)


def capture_factory_entry(entry, deployed, *, queries):
    """Capture wire-consumed Factory.Get fields with authentic query inputs.

    Native factory also snapshots calculated stats/effects/shields/blackboard,
    which its protocol converter does not emit. Their gameplay callbacks must
    already have finished; this is not an execution shortcut for those effects.
    UnitDO queries must remain stable across the finish translation interval.
    """
    if not isinstance(entry, FactoryEntry) or not isinstance(queries, StateQueries):
        raise UnsupportedResult('Explicit native factory entry/queries are required')
    entry.validate(); queries.validate()
    if type(deployed) is not bool:
        raise UnsupportedResult('Native deployed flag must come from factory list membership')
    unit = entry.unit
    # Factory.GetF9ACE8..F9AD63. Preserve the two live maximum reads and actual
    # protection-controller owner, including the <=0 shield short circuit.
    raw_health = unit.health
    first_health_maximum = queries.modified_stat(unit, 1)
    second_health_maximum = queries.modified_stat(unit, 1)
    hp = health_percent(raw_health, first_health_maximum, second_health_maximum)
    first_shield_maximum = queries.modified_stat(entry.shield_owner, 28)
    if int(_single(first_shield_maximum)) <= 0:
        shield = shield_percent(unit.protection, first_shield_maximum)
    else:
        raw_shield = unit.protection
        second_shield_maximum = queries.modified_stat(entry.shield_owner, 28)
        shield = shield_percent(raw_shield, first_shield_maximum, second_shield_maximum)
    turn = turn_percent(unit.speed_fill, unit_speed_fill_max=queries.unit_speed_fill_max)
    fled = unit.fled
    # Native computes20C's percentage too; only28 (normal208) goes on the wire.
    turn_percent(unit.speed_overflow, unit_speed_fill_max=queries.unit_speed_fill_max)
    context_shield = int(_single(queries.modified_stat(entry.shield_owner, 28)))
    _integer(context_shield)
    unscathed = entry.unscathed.value
    special_contexts = queries.ability_contexts(entry, 'special')
    unique_contexts = queries.ability_contexts(entry, 'unique')
    if type(special_contexts) is not tuple or type(unique_contexts) is not tuple:
        raise UnsupportedResult('Explicit native special and unique AbilityContext lists are required')
    ability_state = _ability_snapshot(special_contexts + unique_contexts)
    # TranslateBattleUnitStateDO queries UnitDO health twice (current/max),
    # then shield twice (max/current). A changed calculator requires separate
    # translation-time state rather than silently substituting one snapshot.
    health_maximum = _single(queries.unit_do_stat(entry, 1))
    second_health = _single(queries.unit_do_stat(entry, 1))
    shield_maximum = _single(queries.unit_do_stat(entry, 28))
    second_shield = _single(queries.unit_do_stat(entry, 28))
    if health_maximum != second_health or shield_maximum != second_shield:
        raise UnsupportedResult('UnitDO calculator changed during final-state translation')
    result = NativeUnitState(entry.unit_id, hp, shield, turn, health_maximum,
        shield_maximum, context_shield, fled, entry.unit_class == 1,
        deployed, unscathed, ability_state)
    result.validate()
    return result


def build_character_state(*, encounter_id, battle_data_encounter_id, battle_seed,
                          main_players, main_opponents, player_reinforcements,
                          opponent_reinforcements, prior_opponent_states,
                          queries, pending_operations):
    """BuildCurrentBattleStateF972A0 restricted ordinary-character membership.

    All lists are actual native current controller/reinforcement/domain lists,
    explicitly ordered. HP/fled/owner is not used to guess membership or remove
    defeated units. Temporary ownership routes across the original list sides.
    Summons, transforms, replacement UnitDOs and fleet entries are guarded.
    Prior domain opponent snapshots are appended only if their actual UnitDO.Id
    is absent, exactly the native predicate F98400.
    """
    if type(pending_operations) is not tuple or pending_operations:
        raise UnsupportedResult('Native state capture requires explicitly empty pending operations')
    if not isinstance(queries, StateQueries):
        raise UnsupportedResult('Explicit native state query callbacks are required')
    queries.validate(); _integer(battle_seed)
    encounter_index(encounter_id); encounter_index(battle_data_encounter_id)
    for rows in (main_players, main_opponents, player_reinforcements, opponent_reinforcements):
        if type(rows) is not tuple or any(not isinstance(row, FactoryEntry) for row in rows):
            raise UnsupportedResult('Actual ordered native controller lists are required')
        # Admit the whole factory first; an unsupported later unit must not run
        # any earlier capture/query callbacks in a partial result operation.
        for row in rows:
            row.validate()
    if type(prior_opponent_states) is not tuple or any(not isinstance(row, NativeUnitState) for row in prior_opponent_states):
        raise UnsupportedResult('Actual native prior-opponent StateDO list is required')
    for row in prior_opponent_states:
        row.validate()
    players = []; opponents = []; player_squad = []
    for entry in main_players:
        snapshot = capture_factory_entry(entry, True, queries=queries)
        if entry.temporary_ownership:
            opponents.append(snapshot)
        else:
            players.append(snapshot); player_squad.append(snapshot)
    for entry in player_reinforcements:
        players.append(capture_factory_entry(entry, False, queries=queries))
    for entry in main_opponents:
        snapshot = capture_factory_entry(entry, True, queries=queries)
        (players if entry.temporary_ownership else opponents).append(snapshot)
    for entry in opponent_reinforcements:
        opponents.append(capture_factory_entry(entry, False, queries=queries))
    for snapshot in prior_opponent_states:
        if not any(row.unit_id == snapshot.unit_id for row in opponents):
            opponents.append(snapshot)
    return NativeBattleState(encounter_id, battle_data_encounter_id, battle_seed,
        tuple(opponents), tuple(players), tuple(player_squad))
