"""Native Coliseum scoring from executed player-squad blackboard changes.

The combat owner resolves the effects and owns battle admission and completion.
This module neither calculates damage nor sends or chooses an outcome.
"""
from collections.abc import Mapping
from dataclasses import dataclass
import math
import struct

from journey_wire import encode
from protocol import decode


if 'UnsupportedScore' not in globals():
    class UnsupportedScore(ValueError):
        """No verifiable native scoring rule or executed checkpoint."""


# Projection of campaign.json 0.41.1:e3_sd4ruRxmH3SwIiNsItA, SHA-256
# d0640cca53bca65db077c4fef0a7674e6cafcaafd35beb9045ed74f34990ee4b.
# ERA / COLISEUM / NORMAL_DIFF, indexed by node and DIFF01 onward.
# All 168 rows have one source and one encounter. The three NOLU series
# have identical point caps to each other, but differ from the normal rows.
_CAPS = {
    'DRYAX': (21000, 34000, 90000, 200000, 300000, 660000, 660000, 900000, 1000000, 1300000, 5200000, 2147483647),
    'PIRATEATST': (15000, 30000, 60000, 120000, 265000, 500000, 750000, 800000, 1000000, 1800000, 3000000, 2147483647),
    'KRAYTDRAGON': (11000, 30000, 65000, 230000, 300000, 600000, 900000, 1100000, 1450000, 1500000, 6500000, 2147483647),
    'TERENTATEK': (14000, 27000, 55000, 87000, 190000, 355000, 490000, 780000, 1150000, 1500000, 2000000, 2147483647),
    'JOTAZ': (11000, 16000, 48000, 52000, 80000, 180000, 260000, 325000, 380000, 450000, 740000, 2147483647),
    'ZEFFOTOMBGUARDIAN': (15000, 24000, 48000, 90000, 135000, 201000, 255000, 288000, 450000, 540000, 900000, 2147483647),
}
for _suffix in ('_NOLU', '_NOLU_ERA7', '_NOLU_ERA8'):
    _CAPS['DRYAX' + _suffix] = (6700, 16000, 55500, 135000, 200000, 400000, 700000, 2147483647)
    _CAPS['PIRATEATST' + _suffix] = (11000, 20500, 54000, 130000, 250000, 400000, 700000, 2147483647)
    _CAPS['JOTAZ' + _suffix] = (11000, 37000, 69000, 100000, 140000, 300000, 450000, 2147483647)
    _CAPS['ZEFFOTOMBGUARDIAN' + _suffix] = (8500, 22500, 44000, 90000, 225000, 390000, 900000, 2147483647)


@dataclass(frozen=True)
class MissionScore:
    node: str
    mission: str
    max_points_per_attempt: int
    sources: tuple = ('coliseum_point_source',)
    encounter_id: str = '1'


def _validate_entry(rule, battle_data):
    if not isinstance(battle_data, bytes):
        raise UnsupportedScore('The original BattleData bytes are required')
    try:
        encounters = decode(battle_data).get(4, [])
        if len(encounters) != 1 or not isinstance(encounters[0], bytes):
            raise UnsupportedScore('Expected one native Coliseum encounter')
        encounter = decode(encounters[0])
    except UnsupportedScore:
        raise
    except ValueError as error:
        raise UnsupportedScore('Missing or malformed native Coliseum encounter') from error
    if encounter.get(3) != [rule.encounter_id.encode()]:
        raise UnsupportedScore('Returned encounter ID does not match the Coliseum mission')
    # BattleEncounter.current_encounter_score is not the attempt’s earned score.


def preflight(mission, battle_data=None):
    """Resolve plan['mission'] before entry and optionally verify its BattleData."""
    if (not isinstance(mission, Mapping) or mission.get('campaign') != 'ERA'
            or mission.get('map') != 'COLISEUM' or type(mission.get('difficulty')) is not int
            or mission['difficulty'] != 4):
        raise UnsupportedScore('Expected an ERA / COLISEUM normal mission')
    node, identity = mission.get('node'), mission.get('mission')
    if not isinstance(node, str) or node not in _CAPS:
        raise UnsupportedScore('Unknown Coliseum boss scoring definition')
    cap = next((value for tier, value in enumerate(_CAPS[node], 1) if identity == f'DIFF{tier:02d}'), None)
    if cap is None:
        raise UnsupportedScore('Unknown Coliseum mission scoring tier')
    rule = MissionScore(node, identity, cap)
    if ('maxPointsPerAttempt' in mission and mission['maxPointsPerAttempt'] != cap
            or 'coliseumPointSource' in mission and mission['coliseumPointSource'] != list(rule.sources)):
        raise UnsupportedScore('Mission points or sources differ from the verified catalogue')
    if battle_data is not None:
        _validate_entry(rule, battle_data)
    return rule


def _truncate(value):
    if type(value) not in (float, int):
        raise UnsupportedScore('Expected a numeric player-squad point source')
    try:
        value = struct.unpack('<f', struct.pack('<f', value))[0]
    except (OverflowError, struct.error):
        raise UnsupportedScore('Point source is outside the native float range') from None
    if not math.isfinite(value) or not 0 <= value < 2**31:
        raise UnsupportedScore('Invalid player-squad point source for a signed score')
    return math.trunc(value)


_previous_score_accumulator = globals().get('ScoreAccumulator')


class ScoreAccumulator:
    """One attempt. Observe the runtime’s player squad after a board change.

    OnSquadBlackboardChange (0x1855140) only acts during IN_PROGRESS.
    CalculateEarnedPoints (0x1855180) truncates each float32 source, sums,
    caps, and replaces the keyed score. It never adds the previous observation.
    """

    def __init__(self, mission, battle_data):
        if battle_data is None:
            raise UnsupportedScore('An executed battle entry is required for scoring')
        self.rule = preflight(mission, battle_data)
        self._battle_data = battle_data
        self._points = None
        self._failed = False

    @property
    def points(self):
        """None until the squad has actually produced a scoring observation."""
        return None if self._failed else self._points

    def observe(self, encounter_id, player_squad_blackboard, *, encounter_status):
        if self._failed:
            raise UnsupportedScore('A previous scoring checkpoint was invalid')
        self._failed = True
        if encounter_id != self.rule.encounter_id:
            raise UnsupportedScore('Score checkpoint belongs to another encounter')
        if type(encounter_status) is not int or encounter_status not in range(6):
            raise UnsupportedScore('Invalid native encounter status')
        if encounter_status == 1:
            if not isinstance(player_squad_blackboard, Mapping):
                raise UnsupportedScore('Expected the runtime player-squad blackboard')
            if all(name in player_squad_blackboard for name in self.rule.sources):
                raw = sum(_truncate(player_squad_blackboard[name]) for name in self.rule.sources)
                self._points = min(raw, self.rule.max_points_per_attempt)
            elif self._points is not None:
                raise UnsupportedScore('An observed player-squad point source disappeared')
            # Unrelated board changes before the first scoring effect do not
            # provide evidence of an earned score, even though GetValue defaults to 0.
        self._failed = False
        return self._points

    def serialize(self, battle_data):
        """Only BattleFinishRequest.raid_score. Completion belongs to the caller."""
        if self._failed or self._points is None:
            raise UnsupportedScore('No valid executed Coliseum scoring checkpoint')
        if not isinstance(battle_data, bytes) or battle_data != self._battle_data:
            raise UnsupportedScore('Score does not belong to the supplied entry')
        return encode('BattleFinishRequest', dict(raidScore=[
            dict(encounterId=self.rule.encounter_id, rawEarnedScore=self._points)
        ]))


if _previous_score_accumulator is not None:
    # Idle feature reloads retain callers and current battle state. Refresh
    # methods on the existing class so those objects still pass the concrete
    # runtime type check and keep their accumulated points and entry binding.
    for _name, _descriptor in vars(ScoreAccumulator).items():
        if _name not in ('__dict__', '__weakref__'):
            setattr(_previous_score_accumulator, _name, _descriptor)
    ScoreAccumulator = _previous_score_accumulator
del _previous_score_accumulator
