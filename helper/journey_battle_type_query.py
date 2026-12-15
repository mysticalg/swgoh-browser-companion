"""Concrete native QUERY_BATTLE_TYPE32 module, with explicit context inputs.

GameAssembly 0.41.1 SHA-256
be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.
ApplyToTargets13E3540..13E3FA6 span SHA-256
db81f02e1a51896914c8b25c9d6044bbe78fc3ecfa01c1c403a66f5d58ef5a86.
BattleTypeEnumHelper.TranslateF99630 maps protocol values to native names.

The caller owns common context gates, native qualification, chance draws and
the actual ordered targets. This module only calculates their result values.
Each matching affected-tag entry adds one. Native does not read Exclude in
this module. GAC suffixes use GetMaxDeployedBattleSquadSize. Galactic
Challenge checks compare the exact ReturnToStateType handle at native slot
58EA770 before using that same maximum. EVENT suffixes compare EventId.
Those optional inputs must be supplied whenever the native branch reads them.
"""
from journey_damage import f32


class UnsupportedBattleTypeQuery(ValueError):
    pass


# Native enum names, not protobuf enum ordinals. Native PVP=0/PVE=1 differs
# from protocol PVE=1/PVP=2 and protocol Coliseum11 maps to native Coliseum9.
PROTOCOL_TO_NATIVE = {
    1: 'PVE_BATTLE', 2: 'PVP_BATTLE', 3: 'WAR_BATTLE', 4: 'GUILD_RAID_BATTLE',
    5: 'TERRITORY_STRIKE_BATTLE', 6: 'TERRITORY_COVERT_BATTLE',
    7: 'TERRITORY_WAR_BATTLE', 9: 'TERRITORY_TOURNAMENT_BATTLE',
    10: 'CONQUEST_BATTLE', 11: 'COLISEUM_BATTLE', 12: 'ERA_ARENA', 13: 'PRACTICE_MODE',
}
NATIVE_NAMES = frozenset(PROTOCOL_TO_NATIVE.values()) | {'UNDEFINED'}
_GATES = frozenset(('CONTEXTUAL_EXECUTE', 'CONTEXTUAL_SKIP'))
_SUFFIXES = frozenset(('GALACTIC_CHALLENGE', 'GALACTIC_CHALLENGE:3', 'GALACTIC_CHALLENGE:5',
                       'TERRITORY_TOURNAMENT_BATTLE:3', 'TERRITORY_TOURNAMENT_BATTLE:5'))


def native_name(protocol_type):
    """Translate known protocol values using the actual F99630 switch.

    Protocol ARCADE_RAID8 takes the original error/log fallback branch. It is
    rejected here rather than silently substituting an ordinary PvE context.
    """
    if type(protocol_type) is not int or protocol_type not in PROTOCOL_TO_NATIVE:
        raise UnsupportedBattleTypeQuery('The actual supported protocol battle type is required')
    return PROTOCOL_TO_NATIVE[protocol_type]


def _tag(tag):
    return (isinstance(tag, str) and bool(tag)
            and (tag in NATIVE_NAMES or tag in _SUFFIXES
                 or tag.startswith('EVENT:') and len(tag.split(':')) == 2 and bool(tag.split(':')[1])))


def validate_effect(effect):
    if not isinstance(effect, dict) or type(effect.get('type')) is not int or effect['type'] != 32:
        raise UnsupportedBattleTypeQuery('An actual QUERY_BATTLE_TYPE definition is required')
    if not isinstance(effect.get('id'), str) or not effect['id']:
        raise UnsupportedBattleTypeQuery('Native battle-type query identity is absent')
    flags = effect.get('param')
    if (not isinstance(flags, (tuple, list)) or any(not isinstance(v, str) for v in flags)
            or len(set(flags)) != len(flags) or set(flags) - _GATES or _GATES <= set(flags)):
        raise UnsupportedBattleTypeQuery('Unsupported native battle-type query parameters')
    if type(effect.get('applyType')) is not int or effect['applyType'] != 1:
        raise UnsupportedBattleTypeQuery('Only the native unavoidable battle-type query is admitted')
    for key in ('additiveAmountDecimal', 'multiplierAmountDecimal', 'contextMultiplierDecimal', 'resultVarianceDecimal'):
        value = effect.get(key)
        if type(value) is str and value in ('0', '-0'):
            value = 0
        if type(value) is not int or value != 0:
            raise UnsupportedBattleTypeQuery('Unexpected battle-type query numeric coefficient')
    criteria = effect.get('effectedTag')
    if not isinstance(criteria, (tuple, list)):
        raise UnsupportedBattleTypeQuery('The actual native battle-type query criteria are required')
    seen = set()
    for row in criteria:
        if (not isinstance(row, dict) or not _tag(row.get('tag')) or type(row.get('exclude')) is not bool
                or row['tag'] in seen):
            raise UnsupportedBattleTypeQuery('Unrecognized or repeated native battle-type query criterion')
        seen.add(row['tag'])


def _maximum(value):
    if type(value) is not int or not 0 <= value <= 0x7fffffff:
        raise UnsupportedBattleTypeQuery('Actual GetMaxDeployedBattleSquadSize output is required')
    return str(value)


def _matches(tag, mode, *, max_deployed_squad_size, galactic_challenge_return_state_matches, event_id):
    if tag in NATIVE_NAMES:
        return tag == mode
    if mode == 'TERRITORY_TOURNAMENT_BATTLE':
        if tag.startswith('TERRITORY_TOURNAMENT_BATTLE'):
            return tag.split(':')[1] == _maximum(max_deployed_squad_size)
        return False
    if mode != 'PVE_BATTLE':
        return False
    if tag.startswith('GALACTIC_CHALLENGE'):
        if type(galactic_challenge_return_state_matches) is not bool:
            raise UnsupportedBattleTypeQuery('The actual Galactic Challenge ReturnToStateType comparison is required')
        if not galactic_challenge_return_state_matches:
            return False
        maximum = _maximum(max_deployed_squad_size)
        # Native evaluates the size suffix after the plain GC increment, too.
        return tag == 'GALACTIC_CHALLENGE' or tag.split(':')[1] == maximum
    if tag.startswith('EVENT:'):
        if not isinstance(event_id, str):
            raise UnsupportedBattleTypeQuery('The actual native BattleController.EventId is required')
        return tag.split(':')[1] == event_id
    return False


def query(effect, battle_type, targets, chance_failures, *, max_deployed_squad_size=None,
          galactic_challenge_return_state_matches=None, event_id=None):
    """Return the original per-target dictionary after common module gates.

    Optional inputs are only required when the original branch reads them.
    A verified Coliseum context therefore needs no guessed GAC/GC flags.
    chance_failures is the actual complete per-target bool dictionary, or an
    explicit set of failed target IDs. An empty target list produces {}.
    """
    validate_effect(effect)
    mode = native_name(battle_type)
    if (not isinstance(targets, (tuple, list)) or any(not isinstance(v, str) or not v for v in targets)
            or len(set(targets)) != len(targets)):
        raise UnsupportedBattleTypeQuery('Actual ordered unique native query targets are required')
    if isinstance(chance_failures, dict) and set(chance_failures) == set(targets) and all(type(v) is bool for v in chance_failures.values()):
        failed = {target for target, value in chance_failures.items() if value}
    elif isinstance(chance_failures, (set, frozenset)) and chance_failures.issubset(targets):
        failed = chance_failures
    else:
        raise UnsupportedBattleTypeQuery('Actual complete native per-target chance results are required')
    value = f32(0)
    if any(target not in failed for target in targets):
        for criterion in effect['effectedTag']:
            # Native reads Tag(+10) but never Exclude(+18) in this module.
            if _matches(criterion['tag'], mode, max_deployed_squad_size=max_deployed_squad_size,
                        galactic_challenge_return_state_matches=galactic_challenge_return_state_matches,
                        event_id=event_id):
                value = f32(value + f32(1))
    return {target: f32(0) if target in failed else value for target in targets}
