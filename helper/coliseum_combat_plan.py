"""Pure request planning for the narrowly qualified proper Coliseum party.

The native prebattle roster appends active loans after owned units, without
excluding owned bases (1BB7C8F..1BB7E4D, GetLoanedUnit1AB0750). This explicit
party can therefore use four loaned variants while preserving owned Moroff as
leader. Existing minimal participation planning is unchanged.
"""
from collections.abc import Mapping
from copy import deepcopy

import coliseum_data_qualification as qualification
import coliseum_loaned_inputs as loans
import coliseum_roster as roster
from protocol import decode, field, first, text


class UnsupportedCombatPlan(ValueError):
    pass


class RosterUnavailable(UnsupportedCombatPlan):
    pass


class LoanedLevelUnavailable(RosterUnavailable):
    pass


class BossUnavailable(RosterUnavailable):
    pass


_LOANS = ('PAO', 'SAWGERRERA', 'K2SO', 'BAZEMALBUS')


def _require(condition, message):
    if not condition:
        raise UnsupportedCombatPlan(message)


def _require_playable(mission):
    node, identity = mission.get('node'), mission.get('mission')
    reason = ('Terentatek DIFF12 uses the unsupported ENDLESS enemy; no battle entry was sent'
              if node == 'TERENTATEK' and identity == 'DIFF12'
              else 'The current boss tier has no playable native qualification')
    _require(identity in qualification.playable_missions(node), reason)


def _seconds(value):
    result = roster._seconds(value)
    _require(result == int(result) and 0 <= result < (1 << 63),
             'Exact native whole-second event time is required')
    return int(result)


def _identifier(mission):
    return b''.join(field(index + 1, mission[key]) for index, key in enumerate(
        ('campaign', 'map', 'node', 'difficulty', 'mission')))


def _squad(team, squad_type):
    # SquadCellDO ctor sets DeathRequiredForEncounter=true. Native Proto
    # ProgressItem (wire11, defaultfalse) is copied back at106AED3/106B025;
    # omission loses that constructor value for both loaned and owned cells.
    return b''.join(field(1, field(1, row['id']) + field(2, row['definition'])
                               + field(3, index) + field(11, 1)
                               + field(12, 2 if index == 0 else 1))
                    for index, row in enumerate(team)) + field(4, squad_type)


def _build(initial, now, *, preparation=False):
    _require(isinstance(initial, Mapping) and type(now) is int and 0 <= now < (1 << 63),
             'Held native account state and synchronized whole-second server time are required')
    era, state, window, boss, mission, key, public = roster._context(initial, now)
    if public['boss'] not in ('DRYAX','TERENTATEK','PIRATEATST'):
        raise BossUnavailable('Local combat support is unavailable for the current Coliseum boss')
    proof = qualification.boss_catalogue(public['boss'])
    _require_playable(mission)
    _require(public['eraId'] == 'ERA11_ROGUEONE'
             and public['boss'] in ('DRYAX', 'TERENTATEK', 'PIRATEATST') and mission['mission'] in proof['missionInputs'],
             'The current Coliseum boss or tier has no proper-combat qualification')
    _require(not public['reason'] and public['remaining'] > 0,
             public['reason'] or 'No free Coliseum attempt remains')
    _require(qualification._digest(era) == proof['eraChecks']['schedule'],
             'Current Era schedule or loan availability differs from the qualified source')
    source = proof['missionInputs'][mission['mission']]
    entry = roster.ENTRY.get(key)
    _require(isinstance(entry, Mapping) and entry.get('supplied') is False
             and type(entry.get('combat')) is int and entry['combat'] == 1
             and qualification._same(entry.get('requirements'), [source['entryCategoryAllowed']]),
             'Exact native proper-combat entry restrictions are unavailable')
    _require(mission.get('campaign') == 'ERA' and mission.get('map') == 'COLISEUM'
             and mission.get('node') == public['boss'] and type(mission.get('difficulty')) is int
             and mission['difficulty'] == 4 and mission.get('cost') == []
             and mission.get('conditionalCost') is False
             and mission.get('cap') == source['dailyBattleCapKey'],
             'The current proper-combat mission is not the qualified free mission')
    cap = roster.CAPS.get(source['dailyBattleCapKey'])
    _require(qualification._same(cap, proof['dailyActionCaps'][source['dailyBattleCapKey']])
             and public['maxAttempts'] == cap['maxActions'],
             'Native free attempt cap differs from the qualified source')
    _require(type(boss.get('squadType')) is int and boss['squadType'] > 0,
             'The actual current boss squad type is unavailable')
    candidates = roster._candidates(initial, state, era, now)
    owned = [row for row in candidates if row['owned'] and row['base'] == 'MOROFF']
    if not owned:
        raise RosterUnavailable('A released owned Moroff with a verified Era level is required')
    _require(len(owned) == 1 and owned[0]['definition'] in proof['ownedMetadata'],
             'The owned Moroff definition is not qualified for proper combat')
    if type(owned[0]['eraLevel']) is int and owned[0]['eraLevel']==0 and not preparation:
        raise RosterUnavailable('Moroff needs an owned Era level of at least 1 for proper Coliseum combat')
    _require(type(owned[0]['eraLevel']) is int and owned[0]['eraLevel'] >= (0 if preparation else 1),
             'A released owned Moroff with a verified Era level is required')
    moroff = dict(owned[0], categories=set(proof['ownedMetadata'][owned[0]['definition']]['categories']))
    loan_level = first(state, 5)
    if type(loan_level) is int and loan_level==0 and not preparation:
        raise LoanedLevelUnavailable('Shared loaned Era level is zero; proper combat stats are unavailable')
    _require(type(loan_level) is int and loan_level >= (0 if preparation else 1),
             'An actual positive shared loaned Era level is required')
    current_loans = {}
    for row in era.get('loaned', []):
        _require(row['id'] not in current_loans, 'Current Era loan definitions repeat a base')
        current_loans[row['id']] = row
    loan_catalogue = loans.catalogue()
    team = [moroff]
    for base in _LOANS:
        identity = base + ':LOANED'
        available = current_loans.get(base)
        definition = loan_catalogue['units'].get(identity)
        _require(available is not None and _seconds(available['expireTime']) > now
                 and definition is not None
                 and qualification._digest(definition) == proof['loanedChecks']['units'][identity],
                 'A required unexpired qualified native loan is unavailable: ' + base)
        # Standard legacy characters have no Era release timestamp. Native
        # loans use active-Era/expiry checks and retain LoanedUnit=true; they do
        # not inherit the owned newly-released-character gate.
        team.append(dict(base=base, id=identity, definition=identity, eraLevel=loan_level,
                         owned=False, wire={}, categories=set(definition['categories'])))
    rules = entry['requirements']
    _require(roster._valid_team(team, rules),
             'The exact Moroff and four-loan party does not satisfy current native restrictions')
    if preparation:
        # Return actual prerequisites only. No executable battle request or
        # fabricated upgraded unit can escape this preparation-only path.
        return dict(base='MOROFF',beforeLevel=moroff['eraLevel'],requiredLevel=1,
                    eraId=public['eraId'],loanedEraLevel=loan_level,status=deepcopy(public))
    squad = _squad(team, boss['squadType'])
    identifier = _identifier(mission)
    event = dict(event_id=public['eraId'], era_start=_seconds(era['start']),
                 era_end=_seconds(era['end']), start=_seconds(window['startTime']),
                 review_time=_seconds(window['reviewTime']), end=_seconds(window['endTime']),
                 server_time=now)
    _require(event['era_start'] <= now < event['era_end']
             and event['start'] <= now < event['review_time'] <= event['end'],
             'Held event source times do not describe an open Coliseum window')
    return dict(request=field(1, identifier) + field(4, squad) + field(7, 11),
                squad=squad, identifier=identifier, mission=deepcopy(mission),
                status=deepcopy(public), eraId=public['eraId'], properCombat=True,
                combatReady=False, requiresDataQualification=True,
                ownedBases=['MOROFF'], upgradeBases=['MOROFF'],
                roster=[dict(base=row['base'], id=row['id'], definition=row['definition'],
                             eraLevel=row['eraLevel'], owned=row['owned'],
                             slot=index, role=2 if index == 0 else 1)
                        for index, row in enumerate(team)],
                sourceMission=deepcopy(source), dailyActionCap=deepcopy(cap),
                squadType=boss['squadType'], closesAt=event['review_time'],
                dayIndex=window['eraDayIndex'], eventWindow=event,
                era_start=event['era_start'], era_end=event['era_end'],
                start=event['start'], review_time=event['review_time'],
                end=event['end'], server_time=now)


def plan(initial, now):
    """Return a free current-party request, or None before any mutation."""
    try:
        return _build(initial, now)
    except (ValueError, TypeError, KeyError, IndexError, ArithmeticError):
        return None


def preparation(initial, now):
    """Qualify the open free mode and native roster before level-zero farming."""
    try:
        row = _build(initial, now, preparation=True)
        return row if row['beforeLevel']==0 else None
    except (ValueError, TypeError, KeyError, IndexError, ArithmeticError):
        return None


def status(initial, now):
    """Explain narrow planning eligibility without making a readiness claim."""
    try:
        result = _build(initial, now)
        return dict(supported=True, combatReady=False, reason=None,
                    status=result['status'], eventWindow=result['eventWindow'])
    except (ValueError, TypeError, KeyError, IndexError, ArithmeticError) as error:
        fallback=False
        if isinstance(error,LoanedLevelUnavailable):
            try:
                held=_build(initial,now,preparation=True)
                fallback=held['beforeLevel']>=1 and held['loanedEraLevel']==0
            except (ValueError,TypeError,KeyError,IndexError,ArithmeticError):pass
        elif isinstance(error,BossUnavailable):
            held=roster.plan(initial,now)
            fallback=bool(held and held['status'].get('remaining',0)>0 and not held['status'].get('reason'))
        return dict(supported=False, combatReady=False, reason=str(error),
                    eligibilityBlocked=isinstance(error,RosterUnavailable),nativeEntryFallback=fallback,
                    nativeEntryFallbackReason='boss-unavailable' if isinstance(error,BossUnavailable) else 'loaned-level-zero')


def preflight_data(planned, data, *, metadata_version, segmented_content_version,
                   configuration, **inputs):
    """Bind actual metadata and loaded combat data before future live entry."""
    _require(isinstance(planned, Mapping) and planned.get('properCombat') is True
             and planned.get('combatReady') is False,
             'An unexecuted proper Coliseum plan is required')
    mission, squad = planned.get('mission'), planned.get('squad')
    _require(isinstance(mission, Mapping) and isinstance(squad, bytes),
             'Actual planned mission and squad bytes are required')
    _require_playable(mission)
    identifier = _identifier(mission)
    _require(planned.get('identifier') == identifier
             and planned.get('request') == field(1, identifier) + field(4, squad) + field(7, 11),
             'The native request differs from the retained proper-combat plan')
    proof = qualification.boss_catalogue(mission.get('node'))
    era = roster.ERAS.get('ERA11_ROGUEONE')
    _require(qualification._digest(era) == proof['eraChecks']['schedule'],
             'Qualified proper-combat squad-type source changed')
    source_types = [boss['squadType'] for boss in era['bosses']
                    if boss['identifier']['campaignNodeId'] == mission['node']]
    _require(len(source_types) == 1 and type(planned.get('squadType')) is int
             and planned['squadType'] == source_types[0],
             'Retained proper-combat squad type differs from the native boss')
    raw = decode(squad)
    _require(set(raw) == {1, 4} and raw[4] == [planned.get('squadType')],
             'The proper-combat squad has unqualified native fields')
    party = []
    for cell in raw[1]:
        row = decode(cell)
        _require(set(row) == {1, 2, 3, 11, 12} and row[11] == [1]
                 and all(len(values) == 1 for values in row.values()),
                 'The proper-combat actor request has unqualified native fields')
        party.append(dict(definition=text(row, 2), role=first(row, 12), slot=first(row, 3)))
    return qualification.qualify(data, mission, metadata_version=metadata_version,
        segmented_content_version=segmented_content_version, configuration=configuration,
        party=party, mission_data=planned.get('sourceMission'),
        daily_action_cap=planned.get('dailyActionCap'), **inputs)
