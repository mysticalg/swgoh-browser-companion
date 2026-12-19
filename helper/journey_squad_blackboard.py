"""Headless BattleEffectControllerSquadBlackboard modules, client 0.41.1.

GameAssembly SHA-256 be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6
Modify 13EBD80, Query 13EC570, Compare 13EB0A0, Limit 13EB690.
BattleBlackboardController SetBlackboardValue 171DF10, GetValue 171E190,
SetBlackboardLimit 171E300 / SetLimit 171E480, RemoveBlackboardLimit 171E670.

This is the concrete ApplyToTargets stage. The caller owns the common
context, RNG, ordering, persistence, callback dispatch and rollback boundaries.
"""
from journey_damage import f32
from journey_health_limits import _approximately, _epsilon


if 'UnsupportedSquadBlackboard' not in globals():
    class UnsupportedSquadBlackboard(ValueError):
        pass


_COMPARISONS = {'EQUAL', 'GREATER_THAN', 'LESS_THAN', 'GREATER_THAN_OR_EQUAL',
                'LESS_THAN_OR_EQUAL', 'NOT_EQUAL'}
PARAMS = {35: {'BLACKBOARD_OVERRIDE'}, 36: _COMPARISONS | {'ODD', 'EVEN'},
          41: _COMPARISONS, 43: {'MIN_STAT_LIMIT', 'MAX_STAT_LIMIT'}}
_GATES = {'CONTEXTUAL_EXECUTE', 'CONTEXTUAL_SKIP'}
_OTHER = {'player': 'opponent', 'opponent': 'player'}
_MAX = f32(3.4028234663852886e38)

# Native ConditionTypeEnum 99..102 maps to Protos.ConditionType 102..105.
MIN_REACHED, MAX_REACHED, INCREASED, DECREASED = 102, 103, 104, 105


def _number(value):
    if type(value) in (int, float):
        try:
            return f32(value)
        except (ValueError, OverflowError):
            pass
    raise UnsupportedSquadBlackboard('A finite native float32 input is required')


def _amount(effect, key):
    raw = effect.get(key, 0)
    if type(raw) is str and raw.removeprefix('-').isascii() and raw.removeprefix('-').isdigit() and len(raw) <= 20:
        raw = int(raw)
    if type(raw) is not int or not -(2**63) <= raw < 2**63:
        raise UnsupportedSquadBlackboard('Invalid fixed-point effect coefficient')
    return _number(raw / 10000)


def validate_effect(effect):
    """Check the concrete module fields, independently of target qualification."""
    if not isinstance(effect, dict) or type(effect.get('type')) is not int or effect['type'] not in PARAMS:
        raise UnsupportedSquadBlackboard('Unknown squad blackboard operation')
    kind = effect['type']
    for key in ('id', 'blackboardName') + (('blackboardCompareName',) if kind == 41 else ()):
        if not isinstance(effect.get(key), str) or not effect[key]:
            raise UnsupportedSquadBlackboard('Missing native ' + key)
    if kind != 41 and effect.get('blackboardCompareName'):
        raise UnsupportedSquadBlackboard('Unexpected squad blackboard comparison key')
    rules = effect.get('target')
    if (not isinstance(rules, (tuple, list)) or not rules or not isinstance(rules[0], dict)
            or type(rules[0].get('battleSide')) is not int or rules[0]['battleSide'] not in range(1, 6)):
        raise UnsupportedSquadBlackboard('First native squad target side is required')
    flags = effect.get('param', [])
    if (not isinstance(flags, (tuple, list)) or any(not isinstance(flag, str) for flag in flags)
            or len(flags) != len(set(flags)) or set(flags) - PARAMS[kind] - _GATES
            or len(set(flags) & _GATES) > 1):
        raise UnsupportedSquadBlackboard('Unsupported squad blackboard parameters')
    operations = set(flags) & PARAMS[kind]
    if len(operations) > 1 or kind in (41, 43) and not operations:
        raise UnsupportedSquadBlackboard('Expected one unambiguous squad operation')
    if type(effect.get('applyType', 1)) is not int or effect.get('applyType', 1) != 1:
        raise UnsupportedSquadBlackboard('Resistible squad blackboard effects are not verified')
    for key in ('additiveAmountDecimal', 'multiplierAmountDecimal', 'contextMultiplierDecimal'):
        _amount(effect, key)


def _query(operation, left, right, epsilon):
    if operation is None:
        return left
    if operation in ('ODD', 'EVEN'):
        # 13EC8F4 and 13EC851 truncate before taking integer absolute value.
        if not -(2**31) < left < 2**31:
            raise UnsupportedSquadBlackboard('Parity query is outside the verified int32 range')
        return float(abs(int(left)) % 2 == (operation == 'ODD'))
    if operation in ('EQUAL', 'NOT_EQUAL'):
        return float(_approximately(left, right, epsilon) == (operation == 'EQUAL'))
    return float({'GREATER_THAN': left > right, 'LESS_THAN': left < right,
                  'GREATER_THAN_OR_EQUAL': left >= right, 'LESS_THAN_OR_EQUAL': left <= right}[operation])


def _failures(targets, failures):
    if (not isinstance(targets, (list, tuple)) or any(not isinstance(t, str) or not t for t in targets)
            or len(set(targets)) != len(targets)):
        raise UnsupportedSquadBlackboard('Ordered, unique native target IDs are required')
    if isinstance(failures, dict) and set(failures) == set(targets) and all(type(v) is bool for v in failures.values()):
        return {key for key, failed in failures.items() if failed}
    if isinstance(failures, (set, frozenset)) and failures.issubset(targets):
        return failures
    raise UnsupportedSquadBlackboard('Provide the actual per-target chance results')


_previous_squad_blackboards = globals().get('SquadBlackboards')


class SquadBlackboards:
    """Fresh player and opponent boards, scoped to one battle runtime."""

    def __init__(self, *, epsilon):
        try:
            self.epsilon = _epsilon(_number(epsilon))
        except ValueError as error:
            raise UnsupportedSquadBlackboard('An explicit native Mathf.Epsilon is required') from error
        self.values = {side: {} for side in _OTHER}
        self.sources = {side: {} for side in _OTHER}
        self.limits = {side: {} for side in _OTHER}

    def bounds(self, side, name):
        trackers = self.limits[side].get(name, {})
        lower = max((v for key, v in trackers.values() if key == 'MIN_STAT_LIMIT'), default=-_MAX)
        upper = min((v for key, v in trackers.values() if key == 'MAX_STAT_LIMIT'), default=_MAX)
        return lower, upper

    def remove_limit(self, side, name, effect_id):
        """Expiration removes only the named bound and does not restore old values."""
        trackers = self.limits[side].get(name)
        if trackers:
            trackers.pop(effect_id, None)
            if not trackers:
                del self.limits[side][name]

    def apply(self, effect, *, owner_id, owner_side, targets, scalar, chance_failures,
              emit=None, on_change=None, install_limit=None):
        """Return native effect context keyed by target, never sum it here.

        scalar is the common GetAmount result, with authored context indices
        already resolved. targets are the final ordered ApplyToTargets IDs.
        emit follows Combat._emit. on_change() dispatches the battle module's
        OnSquadBlackboardChange once, even if the stored value did not change.
        install_limit(owner_id, effect, side, amount, scalar) must register
        the owner's persistent effect and arrange its remove_limit callback.
        """
        validate_effect(effect)
        if not isinstance(owner_id, str) or not owner_id or owner_side not in _OTHER:
            raise UnsupportedSquadBlackboard('A native owner and player/opponent side are required')
        failures = _failures(targets, chance_failures)
        scalar = _number(scalar)
        kind, name = effect['type'], effect['blackboardName']
        params = set(effect.get('param', ()))
        if ('CONTEXTUAL_EXECUTE' in params and abs(scalar) < f32(.000001)
                or 'CONTEXTUAL_SKIP' in params and scalar > 0):
            return {}
        op = next(iter(params & PARAMS[kind]), None)
        # Target[0].battleSide, not the identity of the first qualified unit.
        # BOTH follows the native default player branch at 13EBF38.
        side = {1: 'player', 2: owner_side, 3: _OTHER[owner_side], 4: 'player',
                5: 'opponent'}[effect['target'][0]['battleSide']]
        board = self.values[side]
        old = _number(board.get(name, 0))
        additive = _amount(effect, 'additiveAmountDecimal')
        term = _number(scalar * _amount(effect, 'contextMultiplierDecimal'))
        if kind in (36, 41):
            other = (_number(board.get(effect['blackboardCompareName'], 0)) if kind == 41
                     else _number(term + additive))
            result = _query(op, old, other, self.epsilon)
            return {t: 0.0 if t in failures else result for t in targets}

        if not callable(emit) or not callable(on_change):
            raise UnsupportedSquadBlackboard('Native condition and board-change dispatchers are required')
        # 13EC00F..022: separate float32 operations, no fused multiply-add.
        delta = _number(_number(_number(old * _amount(effect, 'multiplierAmountDecimal')) + additive) + term)

        def notify(event, target):
            emit(event, target, name, associated=owner_id, event_tags=(name,))

        if kind == 43:
            if not callable(install_limit):
                raise UnsupportedSquadBlackboard('Native owner persistence for squad limits is required')
            install_limit(owner_id, effect, side, delta, scalar)
            current = board.setdefault(name, 0.0)
            self.sources[side].setdefault(name, effect['id'])
            self.limits[side].setdefault(name, {})[effect['id']] = (op, delta)
            lower, upper = self.bounds(side, name)
            maximum = op == 'MAX_STAT_LIMIT'
            stored = min(upper, current) if maximum else max(lower, current)
            board[name] = stored
            # Limit calls the module callback BEFORE iterating the targets.
            on_change()
            if stored != current:
                for target in targets:
                    notify(DECREASED if maximum else INCREASED, target)
                    notify(MAX_REACHED if maximum else MIN_REACHED, target)
        else:
            requested = _number(old + delta)
            stored = delta if op == 'BLACKBOARD_OVERRIDE' else requested
            if name in board:
                lower, upper = self.bounds(side, name)
                stored = lower if stored < lower else min(upper, stored)
            board[name] = stored
            self.sources[side][name] = effect['id']
            # 13EC1F9..396 compares stored vs old for Approximately, but
            # direction uses XMM9 (delta) vs XMM8 (old), even for AddValue.
            # Both limit checks use old + delta, even in override mode.
            if not _approximately(old, stored, self.epsilon):
                for target in targets:
                    if delta != old:
                        notify(INCREASED if delta > old else DECREASED, target)
                    lower, upper = self.bounds(side, name)
                    if requested >= upper:
                        notify(MAX_REACHED, target)
                    if requested <= lower:
                        notify(MIN_REACHED, target)
            on_change()
        # Unlike the query modules, both writers use 1 for every target.
        return {target: 1.0 for target in targets}


if _previous_squad_blackboards is not None:
    # Retained runtime controllers and point bindings keep their identity
    # through idle feature reloads while receiving the current implementation.
    for _name,_descriptor in vars(SquadBlackboards).items():
        if _name not in ('__dict__','__weakref__'):
            setattr(_previous_squad_blackboards,_name,_descriptor)
    SquadBlackboards = _previous_squad_blackboards
del _previous_squad_blackboards
