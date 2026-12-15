"""Native Coliseum point initialization and in-progress encounter status.

GameAssembly 0.41.1 SHA-256
be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.
InitializePoints1855570 stores CampaignNodeMissionDO.MaxPointsPerAttempt(D8)
into target64 and resets current68 to0. GetEncounterStatus1855780 first calls
CalculateEarnedPoints1855180, returns victory when positive target is reached,
then uses the same opponent timeout predicate as PvE/Conquest.

CalculateEarnedPoints reads each point source through the ACTUAL full player
squad blackboard's GetValue171E190. Its missing-key path171E1FC..171E20D
returns float0. This is a verified controller lookup, not a fallback for an
unknown/partial capture. The binding requires the concrete runtime controller.
These leaves do not advance stages, finish battles or send account requests.
"""
from dataclasses import dataclass
import hashlib

import coliseum_battle_score as scoring
import journey_squad_blackboard as squad_blackboard
import journey_lifecycle as lifecycle
from journey_damage import f32


if 'UnsupportedEncounter' not in globals():
    class UnsupportedEncounter(ValueError):
        pass


_previous_initialization = globals().get('InitializedPoints')


@dataclass(frozen=True)
class InitializedPoints:
    """One native InitializePoints checkpoint, bound to the actual entry."""
    score: scoring.ScoreAccumulator
    squad_blackboards: squad_blackboard.SquadBlackboards
    target_points: int
    initial_current_points: int
    entry_digest: str
    mission_key: tuple
    source_names: tuple
    encounter_id: str


if _previous_initialization is not None:
    InitializedPoints = _previous_initialization
del _previous_initialization


def _rule_key(rule):
    return (rule.node, rule.mission, rule.max_points_per_attempt, tuple(rule.sources), rule.encounter_id)


def _actual_board(boards):
    if not isinstance(boards, squad_blackboard.SquadBlackboards):
        raise UnsupportedEncounter('The actual runtime squad-blackboard controller is required')
    if (type(boards.values) is not dict or set(boards.values) != {'player', 'opponent'}
            or type(boards.values['player']) is not dict):
        raise UnsupportedEncounter('The complete current player-squad blackboard is unavailable')
    values = boards.values['player']
    for key, value in values.items():
        if not isinstance(key, str) or not key or type(value) not in (int, float):
            raise UnsupportedEncounter('Current player-squad blackboard contains unknown values')
        try:
            f32(value)
        except (ValueError, TypeError, OverflowError) as error:
            raise UnsupportedEncounter('Current player-squad blackboard contains invalid values') from error
    return values


def initialize_points(mission, score, battle_data, *, squad_blackboards):
    """Initialize actual target/counter state before any observed point source.

    A cap is taken only from the verified actual mission binding. The returned
    explicit0 records the native initialization and is not an earned-score
    report. A later calculation still needs the actual full controller state.
    """
    if not isinstance(score, scoring.ScoreAccumulator) or getattr(score, '_failed', True):
        raise UnsupportedEncounter('An actual valid entry-bound score accumulator is required')
    if score.points is not None:
        raise UnsupportedEncounter('Point initialization cannot reset an already observed attempt')
    try:
        rule = scoring.preflight(mission, battle_data)
    except (ValueError, TypeError) as error:
        raise UnsupportedEncounter(str(error)) from error
    if (not isinstance(battle_data, bytes) or score._battle_data != battle_data
            or _rule_key(score.rule) != _rule_key(rule)):
        raise UnsupportedEncounter('Coliseum point initialization does not match the actual mission and entry')
    if ('maxPointsPerAttempt' in mission and type(mission['maxPointsPerAttempt']) is not int
            or type(rule.max_points_per_attempt) is not int or not 0 <= rule.max_points_per_attempt < 1 << 31):
        raise UnsupportedEncounter('Actual native mission point target is unavailable')
    _actual_board(squad_blackboards)
    return InitializedPoints(score, squad_blackboards, rule.max_points_per_attempt, 0,
                             hashlib.sha256(battle_data).hexdigest(), _rule_key(rule),
                             tuple(rule.sources), rule.encounter_id)


def _bound(initialization, score):
    if not isinstance(initialization, InitializedPoints) or score is not initialization.score:
        raise UnsupportedEncounter('The actual initialized Coliseum point binding is required')
    if (not isinstance(score, scoring.ScoreAccumulator) or getattr(score, '_failed', True)
            or not isinstance(getattr(score, '_battle_data', None), bytes)
            or hashlib.sha256(score._battle_data).hexdigest() != initialization.entry_digest
            or _rule_key(score.rule) != initialization.mission_key
            or score.rule.max_points_per_attempt != initialization.target_points
            or tuple(score.rule.sources) != initialization.source_names
            or score.rule.encounter_id != initialization.encounter_id
            or type(initialization.initial_current_points) is not int or initialization.initial_current_points != 0):
        raise UnsupportedEncounter('Coliseum initialized target, entry or score provenance is invalid')
    return _actual_board(initialization.squad_blackboards)


def calculate_status(current, score, opponent, *, time_ran_out, initialization):
    """Actual in-progress module hook, before generic unit status predicates.

    BattleFsmController.UpdateEncounterStatus calls its module only while
    current status is IN_PROGRESS. Other statuses remain the owner's concern.
    The actual score is refreshed before checking target or timer. Known empty
    controller boards can legitimately remain0 across many pre-hit checks.
    Unknown board state never becomes0. A verified missing native key uses
    GetValue's source-proven0 semantics, including after an earlier value.
    """
    try:
        current = lifecycle.status(current)
    except lifecycle.UnsupportedLifecycle as error:
        raise UnsupportedEncounter(str(error)) from error
    if current != lifecycle.EncounterStatus.IN_PROGRESS:
        raise UnsupportedEncounter('The Coliseum module hook requires an actual in-progress owner checkpoint')
    values = _bound(initialization, score)
    # CalculateEarnedPoints1855344 reads these exact source-name lookups. Do
    # not call a snapshot/defaulting path or assume that None means no damage.
    source_values = {name: values.get(name, 0.0) for name in initialization.source_names}
    try:
        points = score.observe(initialization.encounter_id, source_values, encounter_status=int(current))
    except (ValueError, TypeError, OverflowError) as error:
        raise UnsupportedEncounter(str(error)) from error
    if type(points) is not int:
        raise UnsupportedEncounter('The actual native score calculation did not produce a current attempt value')
    if initialization.target_points > 0 and points >= initialization.target_points:
        return lifecycle.EncounterStatus.VICTORY
    try:
        # Exact loop185583B uses BattleUnitsController.OpponentUnits90, not
        # player units. HP, summon/transformation and native UnitClass are the
        # existing source-proven PvE/Conquest predicate with identical order.
        return lifecycle.pve_timeout_status(current, opponent, time_ran_out=time_ran_out)
    except lifecycle.UnsupportedLifecycle as error:
        raise UnsupportedEncounter(str(error)) from error
