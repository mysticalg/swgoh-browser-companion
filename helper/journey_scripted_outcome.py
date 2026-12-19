"""Native BattleResolutionModule leaf operation and immutable execution records.

Pinned Windows0.41.1 GameAssembly SHA256
be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.
ApplyToTargets13D5A20..13D5D37 sets each qualified target result to1.0,
ignores chanceRollFailures, writes BattleFsmController override88/star8C,
appends the result, then invokes onFinish. EffectParam native bits42/43/44
are DEFEAT/VICTORY/DRAW; precedence is VICTORY, DEFEAT, DRAW, none.
Victory's additive Single is CVTTSS2SI, with no star clamp. The setter
19BA370 merely writes its two fields: no status evaluation, frame request,
unit mutation, score, completion receipt or transport is performed here.

Common ApplyToValidTargets13DEBAC..13DECC7 consumes target chance draws
before the concrete module, including at chance0/100; those draws remain
required even though this concrete leaf ignores their failure set. Common
target qualification and contextual gates belong to the caller before this
leaf. Callback failure rollback belongs to
the enclosing disposable runtime transaction. Native defeat admission also
requires executed common scheduling, this sealed leaf record, and a later
actual terminal evaluation; the leaf itself never establishes completion.
"""
from dataclasses import dataclass
from collections.abc import Mapping
import hashlib
import json

from journey_encounter_recovery import cvttss2si


BUILD = '0.41.1'

if 'UnsupportedScriptedOutcome' not in globals():
    class UnsupportedScriptedOutcome(ValueError):pass

if 'NativeResolution' not in globals():
    @dataclass(frozen=True)
    class NativeResolution:
        override: int
        victory_star_override: int
        results: tuple

if 'NativeExecution' not in globals():
    @dataclass(frozen=True)
    class NativeExecution:
        effect_id: str
        owner: str
        native_build: str
        data_version: str
        effect_digest: str
        context_value: float
        qualified_targets: tuple
        chance_failures: frozenset
        resolution: NativeResolution
        record_ordinal: int | None
        record_token: tuple | None


def effect_digest(effect):
    if not isinstance(effect,Mapping) or effect.get('type') != 27:
        raise UnsupportedScriptedOutcome('Actual native BattleResolution definition is required')
    try:
        return hashlib.sha256(json.dumps(effect,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    except (ValueError,TypeError) as error:
        raise UnsupportedScriptedOutcome('Native resolution definition cannot be bound') from error


def resolve(*, victory, defeat, draw, additive_amount, qualified_targets,
            chance_failures, native_build):
    """Plan the exact concrete module after genuine common qualification.

    A resolution is not a battle outcome supplied by an automation policy;
    flags and additive amount must come from the actually executing effect.
    Existing override values are intentionally irrelevant: native stores
    unconditionally and can replace or clear a previous override.
    """
    if native_build != BUILD:
        raise UnsupportedScriptedOutcome('Native scripted resolution build is unqualified')
    if any(type(value) is not bool for value in (victory,defeat,draw)):
        raise UnsupportedScriptedOutcome('Explicit executing native resolution flags are required')
    if type(additive_amount) not in (int,float):
        raise UnsupportedScriptedOutcome('Executing native additive Single is required')
    if (type(qualified_targets) is not tuple
            or any(type(identity) is not str or not identity for identity in qualified_targets)
            or len(qualified_targets) != len(set(qualified_targets))):
        raise UnsupportedScriptedOutcome('Actual ordered distinct qualified target controllers are required')
    if type(chance_failures) is not frozenset or not chance_failures <= set(qualified_targets):
        raise UnsupportedScriptedOutcome('Actual qualified target chance-failure set is required')
    try:
        stars = cvttss2si(additive_amount) if victory else 0
    except (ValueError,TypeError,OverflowError) as error:
        raise UnsupportedScriptedOutcome('Native additive value cannot be represented as Single') from error
    status = 2 if victory else 3 if defeat else 4 if draw else 0
    return NativeResolution(status,stars,tuple((identity,1.0) for identity in qualified_targets))


def execute(resolution, *, write_override, append_result, on_finish=None):
    """Invoke only the source-proven leaf callbacks in their native order."""
    if not isinstance(resolution,NativeResolution):
        raise UnsupportedScriptedOutcome('Concrete source-derived native resolution is required')
    if (type(resolution.override) is not int or resolution.override not in (0,2,3,4)
            or type(resolution.victory_star_override) is not int
            or not -(1<<31) <= resolution.victory_star_override < (1<<31)
            or resolution.override != 2 and resolution.victory_star_override != 0
            or type(resolution.results) is not tuple):
        raise UnsupportedScriptedOutcome('Native scripted resolution fields are invalid')
    seen = set()
    for row in resolution.results:
        if (type(row) is not tuple or len(row) != 2 or type(row[0]) is not str or not row[0]
                or row[0] in seen or type(row[1]) is not float or row[1] != 1.0):
            raise UnsupportedScriptedOutcome('Native scripted target result is invalid')
        seen.add(row[0])
    if not callable(write_override) or not callable(append_result) or on_finish is not None and not callable(on_finish):
        raise UnsupportedScriptedOutcome('Functional native override/result callbacks are required')
    write_override(resolution.override,resolution.victory_star_override)
    append_result(dict(resolution.results))
    if on_finish is not None:on_finish()
    return resolution
