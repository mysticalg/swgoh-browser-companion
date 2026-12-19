"""Version-bound type 11 module settings, with explicit resolved constants.

Build0.41.1 Coliseum getters18530F0/1853150 read GameConstants16D8/16E0.
AllowChanceMechanics1853660 reads the current campaign encounter's field10.
The opponent module uses getter1D7A9D0 and the actual ReduceColiseumRandom
setting. That setting can be overridden, so the caller must supply it after
resolving global metadata and account overrides. There is no implicit default.
This projection configures components; it does not admit or execute a battle.
"""
from collections.abc import Mapping
from dataclasses import dataclass

from journey_npc_moves import pve_opponent_node_chance
import journey_targeting as targeting


DATA_VERSION = '0.41.1:e3_sd4ruRxmH3SwIiNsItA'
CAMPAIGN_SHA256 = 'd0640cca53bca65db077c4fef0a7674e6cafcaafd35beb9045ed74f34990ee4b'
MISSION_PROJECTION_SHA256 = '1342fc3380ff0c9d3b747629a5612a7fabc4ef657ecef24844cf7cc44727a907'

# campaign.json, ERA / COLISEUM / NORMAL_DIFF. All 168 missions have the same
# encounter configuration. Keep explicit node/tier membership rather than
# assigning this profile to arbitrary future Coliseum missions.
_MISSION_COUNTS = dict.fromkeys(
    ('DRYAX', 'PIRATEATST', 'KRAYTDRAGON', 'TERENTATEK', 'JOTAZ', 'ZEFFOTOMBGUARDIAN'), 12)
for _suffix in ('_NOLU', '_NOLU_ERA7', '_NOLU_ERA8'):
    _MISSION_COUNTS.update(dict.fromkeys(
        (boss + _suffix for boss in ('DRYAX', 'PIRATEATST', 'JOTAZ', 'ZEFFOTOMBGUARDIAN')), 8))
del _suffix

_TACTICS = dict(TARGET_RANDOM=0, TARGET_RANDOM_SWITCH=1,
                TARGET_RANDOM_OVERKILL=2, TARGET_FIXED_SLOT=3,
                TARGET_RANDOM_WEIGHTED_SWITCH=4)


if 'UnsupportedConfiguration' not in globals():
    class UnsupportedConfiguration(ValueError):
        """An actual, supported version/mission/constant setting is unavailable."""


_previous_constants = globals().get('NativeConstants')
_previous_configuration = globals().get('ColiseumConfiguration')


@dataclass(frozen=True)
class NativeConstants:
    """Actual GameConstants fields after global and account configuration.

    Names retain the native fields. Values are not inferred from a battle type,
    a mission's AllowChanceMechanics, or the constructor's zero initialization.
    """
    version: str
    player_auto_targeting_tactic_type: str
    player_auto_targeting_weight_set_id: str
    reduce_coliseum_random: bool


@dataclass(frozen=True)
class ColiseumConfiguration:
    version: str
    battle_type: int
    campaign: str
    map: str
    difficulty: int
    node: str
    mission: str
    encounter_id: str
    allow_chance_mechanics: bool
    max_deployed_squad_size: int
    encounter_duration_limit: int
    auto_battle_enabled: bool
    battle_duration_limit: int
    player_tactic: int
    player_weight_set_id: str
    reduce_coliseum_random: bool
    opponent_node_chance: int


# Immutable configuration records can be retained by an idle helper or local
# caller. Their schema stays fixed while feature reloads refresh the resolver.
if _previous_constants is not None:NativeConstants = _previous_constants
if _previous_configuration is not None:ColiseumConfiguration = _previous_configuration
del _previous_constants,_previous_configuration


def _version(version):
    if type(version) is not str or version != DATA_VERSION:
        raise UnsupportedConfiguration('Native Coliseum configuration data version is not verified')


def mission_projection(version):
    """Minimal public campaign rows, retaining the original string durations.

    Tuple columns: node, mission, encounter ID, allow chance, squad size,
    encounter duration, auto battle enabled, battle duration. The independent
    source projection's sorted JSON SHA-256 is MISSION_PROJECTION_SHA256.
    """
    _version(version)
    return tuple((node, f'DIFF{tier:02d}', '1', True, 6, '0', True, '0')
                 for node, count in sorted(_MISSION_COUNTS.items())
                 for tier in range(1, count + 1))


def configuration(version, battle_type, mission, encounter_id, *, constants):
    """Resolve one verified current encounter, without guessing missing inputs.

    Native AllowChanceMechanics has a true fallback when lookup fails. Here a
    missing/mismatched mission or encounter is rejected before using settings,
    so a lookup failure cannot accidentally enable an unverified encounter.
    """
    _version(version)
    if type(battle_type) is not int or battle_type != 11:
        raise UnsupportedConfiguration('Expected native Coliseum battle type 11')
    if (not isinstance(mission, Mapping) or mission.get('campaign') != 'ERA'
            or mission.get('map') != 'COLISEUM' or type(mission.get('difficulty')) is not int
            or mission['difficulty'] != 4):
        raise UnsupportedConfiguration('Expected an ERA / COLISEUM normal mission')
    node, identity = mission.get('node'), mission.get('mission')
    if type(node) is not str or node not in _MISSION_COUNTS:
        raise UnsupportedConfiguration('Unknown Coliseum configuration node')
    if type(identity) is not str or identity not in {
            f'DIFF{tier:02d}' for tier in range(1, _MISSION_COUNTS[node] + 1)}:
        raise UnsupportedConfiguration('Unknown Coliseum configuration mission tier')
    if type(encounter_id) is not str or encounter_id != '1':
        raise UnsupportedConfiguration('Current encounter does not match the verified Coliseum mission')

    # Optional source fields must agree if the caller retained them. Do not
    # accept bool/int equivalence for the native boolean and integer fields.
    expected = dict(encounterId='1', allowChanceMechanics=True, maxDeployedSquadSize=6,
                    encounterDurationLimit='0', autoBattleEnabled=True, battleDurationLimit='0')
    if any(name in mission and (type(mission[name]) is not type(value) or mission[name] != value)
           for name, value in expected.items()):
        raise UnsupportedConfiguration('Mission settings differ from the verified campaign projection')

    if not isinstance(constants, NativeConstants):
        raise UnsupportedConfiguration('Explicit typed native Coliseum constants are required')
    _version(constants.version)
    if type(constants.reduce_coliseum_random) is not bool:
        raise UnsupportedConfiguration('Actual ReduceColiseumRandom boolean is required')
    name = constants.player_auto_targeting_tactic_type
    if type(name) is not str or name not in _TACTICS:
        raise UnsupportedConfiguration('Actual native automatic targeting tactic is required')
    try:
        player_tactic = targeting.tactic(_TACTICS[name])
    except targeting.UnsupportedTargeting as error:
        raise UnsupportedConfiguration(str(error)) from error
    weight_set = constants.player_auto_targeting_weight_set_id
    if type(weight_set) is not str or not weight_set:
        raise UnsupportedConfiguration('Actual native automatic targeting weight-set ID is required')

    return ColiseumConfiguration(
        version, battle_type, 'ERA', 'COLISEUM', 4, node, identity, encounter_id,
        True, 6, 0, True, 0, player_tactic, weight_set, constants.reduce_coliseum_random,
        pve_opponent_node_chance(version, reduce_coliseum_random=constants.reduce_coliseum_random,
                                 coliseum_module=True))


def validate_bound(value, version, battle_type, mission, encounter_id):
    """Recheck retained configuration against its actual runtime entry inputs."""
    if not isinstance(value, ColiseumConfiguration):
        raise UnsupportedConfiguration('A constructed Coliseum configuration is required')
    names = [name for name, number in _TACTICS.items() if number == value.player_tactic]
    if len(names) != 1:
        raise UnsupportedConfiguration('The retained native targeting tactic is invalid')
    expected = configuration(version,battle_type,mission,encounter_id,constants=NativeConstants(
        value.version,names[0],value.player_weight_set_id,value.reduce_coliseum_random))
    if value != expected:
        raise UnsupportedConfiguration('Coliseum configuration does not match the actual runtime entry')
    return value
