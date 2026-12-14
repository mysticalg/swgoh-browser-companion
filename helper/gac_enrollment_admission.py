"""Source-backed Grand Arena enrollment admission and identity helpers.

The child ``GameEventInstance.id`` is not the enrollment request identity.
The join button passes ``TerritoryTournamentEventStatusDO.EventInstanceID``
unchanged into the service, which uses the canonical ``eventId:instanceId``
status key. The service translates player-event enum 9 to game-event enum 10
before storing the request's field 5. See the pinned native audit.

This module is intentionally pure. It builds a verified join request and an
admission decision, but never sends an RPC or mutates account state. The owner
queue may use the decision to perform one idempotent join, then refresh native
status before defense setup.
"""

import gzip
import json
import time
from pathlib import Path

from events import UNITS, eligible_unit
from free_rewards import seconds
from protocol import decode, field, first, text


GAC_EVENT_TYPE = 10
GAC_UNLOCK_LEVEL = 85
GAC_UNLOCK_REQUIREMENT = 'feature-unlock-territorytournament-table'
MATCH_SETUP = 1
MATCH_CREATED = 4

with gzip.open(Path(__file__).with_name('grand-arena-catalogue.json.gz'), 'rt', encoding='utf-8') as _source:
    _catalogue = json.load(_source)
_NO_JOIN_DURATIONS = {
    key: row.get('noJoinDuration')
    for key, row in _catalogue.get('maps', {}).items()
}


def _string(value):
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value if isinstance(value, str) else ""


def _strings(message, number):
    return [value for value in (_string(raw) for raw in message.get(number, [])) if value]


def canonical_status_id(event_id, instance_id):
    """Return the native territory-map status identity for an event instance."""
    if not isinstance(event_id, str) or not event_id:
        raise ValueError("Grand Arena event ID is missing")
    if not isinstance(instance_id, str) or not instance_id:
        raise ValueError("Grand Arena event-instance ID is missing")
    return f"{event_id}:{instance_id}"


def _entry_rule(raw):
    value = decode(raw) if isinstance(raw, (bytes, bytearray)) else dict(raw or {})
    mandatory = []
    for item in value.get(13, []):
        row = decode(item)
        unit_id = text(row, 1)
        if unit_id:
            mandatory.append(dict(id=unit_id, slot=first(row, 2, -1)))
    return dict(
        categoryId=_strings(value, 1),
        maximumAllowedUnitQuantity=first(value, 2),
        matchType=first(value, 3, 2),
        minimumRequiredUnitQuantity=first(value, 4),
        minimumUnitRarity=first(value, 5, 8),
        minimumOwnedUnitQuantity=first(value, 6),
        minimumUnitLevel=first(value, 7),
        minimumUnitTier=first(value, 8, 1),
        commanderCategoryId=_strings(value, 10),
        minimumReinforcement=first(value, 11),
        minimumGalacticPower=first(value, 12),
        mandatoryRosterUnit=mandatory,
        excludeCategoryId=_strings(value, 14),
        minimumRelicTier=first(value, 15, 1),
        minimumModRarity=first(value, 16, 8),
        minimumAbilityLevelAvg=first(value, 17),
        minimumAbilityLevelAll=first(value, 18),
        legendLimit=first(value, 19),
        unitGuideMinimumRequiredUnitQuantity=first(value, 20),
        bigUnitLimit=first(value, 21),
        mandatoryDatacron=bool(first(value, 22, b"")),
        eraExclusive=bool(first(value, 23)),
        minimumEraLevel=first(value, 24),
    )


def _rules(instance):
    return [_entry_rule(raw) for raw in instance.get(10, []) if raw]


def event_instances(events, now=None):
    """Parse type-10 events while preserving raw join and canonical IDs.

    ``now`` is optional so callers can inspect retained responses without
    silently applying the host clock. When supplied, only currently active
    instances are returned.
    """
    rows = []
    for raw_event in events.get(1, []):
        event = decode(raw_event)
        if first(event, 7) != GAC_EVENT_TYPE:
            continue
        event_id = text(event, 1)
        if not event_id:
            continue
        for raw_instance in event.get(10, []):
            instance = decode(raw_instance)
            instance_id = text(instance, 1)
            if not instance_id:
                continue
            start = seconds(first(instance, 2))
            end = seconds(first(instance, 3))
            display_start = seconds(first(instance, 4))
            display_end = seconds(first(instance, 5))
            visible_start = display_start or start
            if now is not None and ((visible_start and now < visible_start) or (end and now >= end)):
                continue
            status_id = canonical_status_id(event_id, instance_id)
            rows.append(dict(
                eventId=event_id,
                instanceId=instance_id,
                joinId=status_id,
                statusId=status_id,
                statusExpected=status_id,
                eventStatus=first(event, 12, 1),
                startAt=start,
                endAt=end,
                displayStartAt=display_start,
                displayEndAt=display_end,
                joined=bool(first(instance, 14)),
                saveDeadline=seconds(first(instance, 17)),
                territoryMapId=text(event, 27),
                defensiveSquadSize=first(instance, 11),
                combatType=first(event, 24),
                defensiveSquadType=first(event, 23),
                criteria=_rules(instance),
            ))
    return rows


# Alias named for callers that already use the native terminology.
event_instance_candidates = event_instances


def status_for(response, candidate):
    """Match a status only by its canonical ``eventId:instanceId`` identity."""
    if response is None:
        return None
    expected = candidate
    if isinstance(candidate, dict):
        expected = candidate.get("statusId") or canonical_status_id(candidate["eventId"], candidate["instanceId"])
    if not isinstance(expected, str) or not expected:
        return None
    for raw in response.get(4, []):
        status = decode(raw)
        if text(status, 1) == expected:
            return status
    return None


def _current_match(status):
    current = first(status, 3)
    if not current:
        return None
    for raw in status.get(2, []):
        match = decode(raw)
        if first(match, 8) == current:
            return match
    return None


def _roster(initial):
    if not initial:
        return []
    inventory = decode(first(initial, 5, b""))
    return [decode(raw) for raw in inventory.get(1, [])]


def _unit_matches(unit, rule):
    base = text(unit, 2).split(":", 1)[0]
    if not base:
        return False
    meta = UNITS.get(base, {})
    try:
        return bool(eligible_unit(unit, [rule], commander=bool(meta.get("capital"))))
    except (KeyError, TypeError, ValueError):
        return False


def _unsupported_rule(rule):
    if rule.get("minimumModRarity", 8) not in (0, 8):
        return "minimum mod rarity is not in the authoritative enrollment roster"
    if rule.get("minimumAbilityLevelAvg", 0) or rule.get("minimumAbilityLevelAll", 0):
        return "minimum ability levels are not in the authoritative enrollment roster"
    if rule.get("mandatoryDatacron"):
        return "mandatory datacron eligibility is not in the authoritative enrollment roster"
    if rule.get("eraExclusive") or rule.get("minimumEraLevel", 0):
        return "era roster eligibility is not in the authoritative enrollment roster"
    if rule.get("legendLimit", 0) or rule.get("bigUnitLimit", 0):
        return "legend/big-unit enrollment limits are not independently verified"
    return None


def _criteria_decision(rules, initial, profile):
    if not rules:
        return True, "default entry criteria", dict(ruleCount=0)
    roster = _roster(initial)
    if not roster:
        return False, "authoritative roster is unavailable for entry criteria", dict(ruleCount=len(rules))
    profile = profile or {}
    for rule in rules:
        unsupported = _unsupported_rule(rule)
        if unsupported:
            return False, unsupported, dict(ruleCount=len(rules))
        minimum_gp = rule.get("minimumGalacticPower", 0)
        if minimum_gp:
            account_gp = profile.get("highestGalacticPower")
            if account_gp is None and initial is not None:
                account_gp = first(initial, 67, None)
            if not isinstance(account_gp, int):
                return False, "minimum Galactic Power cannot be verified from fresh account data", dict(ruleCount=len(rules))
            if account_gp < minimum_gp:
                return False, "account Galactic Power is below the native entry requirement", dict(ruleCount=len(rules))
        matching = [unit for unit in roster if _unit_matches(unit, rule)]
        minimum_owned = max(rule.get("minimumOwnedUnitQuantity", 0), rule.get("minimumRequiredUnitQuantity", 0))
        if len(matching) < minimum_owned:
            return False, "owned roster does not meet the native entry category quantity", dict(ruleCount=len(rules), matchingUnits=len(matching), requiredUnits=minimum_owned)
        for required in rule.get("mandatoryRosterUnit", []):
            wanted = required["id"].split(":", 1)[0]
            if not any(text(unit, 2).split(":", 1)[0] == wanted for unit in roster):
                return False, "a mandatory native roster unit is unavailable", dict(ruleCount=len(rules), requiredUnit=wanted)
    return True, "authoritative entry criteria satisfied", dict(ruleCount=len(rules))


def feature_admission(initial=None, profile=None):
    """Apply the native table unlock separately from global event visibility.

    Recovered requirement `feature-unlock-territorytournament-table` contains
    PLAYERLEVELMINREQUIREMENT (20) = 85. Its separate `-show` requirement is
    GRANDARENAEVENTACTIVE (69), so a visible/unlocked event is not admission.
    """
    level = (profile or {}).get('level')
    if level is None:
        level = first(decode(first(initial or {}, 2, b'')), 3, None)
    valid = type(level) is int and level >= GAC_UNLOCK_LEVEL
    reason = None if valid else (
        f'Grand Arena unlocks at player level {GAC_UNLOCK_LEVEL}; current player level is {level}'
        if type(level) is int and level > 0 else 'Grand Arena player-level prerequisite could not be verified')
    return dict(eligible=valid, playerLevel=level, requiredLevel=GAC_UNLOCK_LEVEL,
                requirementId=GAC_UNLOCK_REQUIREMENT, reason=reason)


def assess(candidate, status_response=None, initial=None, profile=None, now=None):
    """Return a conservative, redacted admission decision.

    Joining requires a canonical native status and a verified visible opt-in
    window. Event activity/setup state alone does not establish enrollment.
    A present joined status stays authoritative for existing enrollment.
    """
    if now is None:
        now = (profile or {}).get("serverTime", time.time())
    result = dict(
        eligible=False,
        action="blocked",
        reason=None,
        eventId=candidate.get("eventId"),
        joinId=candidate.get("statusId"),
        instanceId=candidate.get("instanceId"),
        statusId=candidate.get("statusId"),
        statusExpected=candidate.get("statusExpected") or candidate.get("statusId"),
        statusPresent=False,
        joined=False,
        startAt=candidate.get("startAt", 0),
        endAt=candidate.get("endAt", 0),
        displayStartAt=candidate.get("displayStartAt", 0),
        displayEndAt=candidate.get("displayEndAt", 0),
        saveDeadline=candidate.get("saveDeadline", 0),
    )
    start, end, deadline = result["startAt"], result["endAt"], result["saveDeadline"]
    visible_start = result['displayStartAt'] or start
    if visible_start and now < visible_start:
        result["reason"] = "Grand Arena event has not started"
        return result
    if end and now >= end:
        result["reason"] = "Grand Arena event has ended"
        return result
    if deadline and now >= deadline:
        result["reason"] = "Grand Arena enrollment/defense-save deadline has passed"
        return result
    if candidate.get("eventStatus") != 2:
        result["reason"] = "Grand Arena event is not unlocked by the native event response"
        return result
    status = status_for(status_response, candidate)
    result["statusPresent"] = status is not None
    if status is None and candidate.get("joined"):
        result["reason"] = "Event instance says joined but canonical tournament status is absent; reconcile before joining"
        return result
    if status is not None:
        result["joined"] = bool(first(status, 5))
        if result["joined"]:
            result["eligible"] = True
            result["action"] = "already-joined"
            result["reason"] = "Canonical tournament status confirms enrollment"
            return result
        match = _current_match(status)
        if not match:
            result["reason"] = "Canonical tournament status has no current match"
            return result
        state = first(match, 11, MATCH_SETUP)
        if state not in (MATCH_SETUP, MATCH_CREATED):
            result["reason"] = "Grand Arena is no longer in the native enrollment/setup state"
            return result
        if text(decode(first(match, 16, b'')), 1):
            result["reason"] = "Grand Arena matchmaking has already assigned an opponent; opt-in is closed"
            return result
        match_end = seconds(first(match, 6))
        if match_end and now >= match_end:
            result["reason"] = "Current Grand Arena match setup window has ended"
            return result
    feature = feature_admission(initial, profile)
    result['featureUnlock'] = feature
    if not feature['eligible']:
        result['reason'] = feature['reason']
        return result
    ok, reason, summary = _criteria_decision(candidate.get("criteria", []), initial, profile)
    result["criteria"] = summary
    if not ok:
        result["reason"] = reason
        return result
    # Native Factory.Get: OptInPhaseEndTime = EventInstanceDO.StartTime -
    # TerritoryTournamentDefinitionDO.NoJoinDuration (RVA 0x1EA915B-916B,
    # copied into offset 0xA8 at 0x1EA9A31-9A39). The Join button is exposed
    # only by SetupOptInPhase, never by the later setup/attack phases.
    duration = _NO_JOIN_DURATIONS.get(candidate.get('territoryMapId'))
    known = type(duration) is int and duration >= 0 and start > 0
    opt_in_end = start - duration if known else None
    result['enrollmentWindow'] = dict(verified=False, optInEndAt=opt_in_end,
                                     noJoinDuration=duration, displayStartAt=result['displayStartAt'])
    if known and now >= opt_in_end:
        result['reason'] = 'Grand Arena enrollment opt-in window has closed'
        return result
    if status is None:
        result['reason'] = 'Grand Arena enrollment window could not be verified: canonical native tournament status is absent'
        return result
    if not known:
        result['reason'] = 'Grand Arena enrollment window could not be verified: native no-join duration is unavailable'
        return result
    if not result['displayStartAt']:
        result['reason'] = 'Grand Arena enrollment window could not be verified: native display start is unavailable'
        return result
    result['enrollmentWindow']['verified'] = True
    result["eligible"] = True
    result["action"] = "join-after-status-refresh"
    result["reason"] = "Active event is eligible for one native enrollment request"
    return result


# Short alias for queue adapters and tests.
admission = assess


def join_request(candidate):
    """Build the exact native request; the caller owns the RPC boundary."""
    if not isinstance(candidate, dict):
        raise ValueError("Grand Arena join requires the parent and child event identities")
    join_id = canonical_status_id(candidate.get('eventId'), candidate.get('instanceId'))
    if candidate.get('statusId') != join_id or candidate.get('joinId') != join_id:
        raise ValueError("Grand Arena join identity differs from the canonical tournament status")
    return field(1, join_id) + field(5, GAC_EVENT_TYPE)

