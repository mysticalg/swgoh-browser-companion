"""Source-backed Grand Arena enrollment and persistent defense setup.

The native client exposes two mutation methods for this flow:

* ``TerritoryRpc.JoinTerritoryEvent`` (canonical status id, game event type 10)
* ``TerritoryRpc.SaveTerritoryDefense`` (a complete ``TerritoryDefense``)

This module deliberately keeps the mutations behind an explicit ``autoSetup``
action.  It reads the active type-10 event, fresh tournament status, the locked
``UnitBattleStat`` roster and the saved 3v3/5v5 layouts before writing.  A
rejected or ambiguous mutation is journaled and never retried automatically.
The planner is a transparent heuristic: faction/role/leader tags improve
cohesion while a quality reserve is held back for offense.  It does not claim
to solve the game's hidden kit model or equate raw GP with effectiveness.
"""

import hashlib
import json
import os
import threading
import time
import uuid
import importlib

from events import UNITS
from free_rewards import seconds
from operation_log import emit
from protocol import ALLOWED_METHODS, RpcError, decode, field, first, text
import gac_enrollment_admission as enrollment
# The idle feature loader refreshes this owner via grand_arena. Refresh the
# existing dependency too before any job can assess the feature-level gate.
importlib.reload(enrollment)


ALLOWED_METHODS.update({
    ('BattleRpc', 'GetEvents'),
    ('TerritoryRpc', 'GetTerritoryMapStatuses'),
    ('TerritoryRpc', 'JoinTerritoryEvent'),
    ('TerritoryRpc', 'SaveTerritoryDefense'),
})

GAC_EVENT_TYPE = 10
MATCH_SETUP = 1
MATCH_ATTACK = 2
MATCH_CREATED = 4
CONFIG_SIZE = {'3v3': 3, '5v5': 5}
CONFIG_ORDER = ('3v3', '5v5')
_journal_lock = threading.RLock()


class SetupBlocked(RuntimeError):
    """A truthful prerequisite prevented a mutation."""


class SetupJournal:
    """Small atomic per-account ledger for enrollment/defense mutations."""

    def __init__(self, path=None):
        self.path = path
        self.memory = {}

    def read(self):
        if self.path is None:
            return self.memory
        try:
            value = json.loads(self.path.read_text(encoding='utf-8'))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError, TypeError):
            raise SetupBlocked('Grand Arena setup ledger needs reconciliation; no mutation was retried') from None
        if value.get('schema') != 1 or not isinstance(value.get('entries'), dict):
            raise SetupBlocked('Grand Arena setup ledger has an unsupported schema; no mutation was retried')
        return value['entries']

    def write(self, entries):
        if self.path is None:
            self.memory = entries
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_name(self.path.name + '.' + uuid.uuid4().hex + '.tmp')
        try:
            with temp.open('x', encoding='utf-8') as stream:
                json.dump({'schema': 1, 'entries': entries}, stream, separators=(',', ':'))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self.path)
        finally:
            if temp.exists():
                temp.unlink()

    def state(self, key):
        with _journal_lock:
            return dict(self.read().get(key, {}))

    def mark(self, key, state, **facts):
        with _journal_lock:
            entries = self.read()
            row = entries.setdefault(key, {})
            row.update(state=state, updatedAt=time.time(), **facts)
            self.write(entries)


def _journal_for(session):
    from protocol import native_session
    native = native_session(session)
    cached = getattr(session, '_gac_auto_setup_journal', None)
    if cached is not None:
        if native and cached.path is None:
            raise SetupBlocked('Native Grand Arena setup requires a durable attempt ledger')
        return cached
    # Native sessions expose the player id in InitialData field 1.  Hash it so
    # the durable ledger never becomes an account-identifier log.
    player_id = text(getattr(session, '_initial', {}), 1)
    if not player_id:
        if native:
            raise SetupBlocked('Native player identity is missing; no enrollment or defense save sent')
        return SetupJournal()
    try:
        from runtime_config import data_directory
        path = data_directory() / 'gac-auto-setup' / (hashlib.sha256(player_id.encode()).hexdigest() + '.json')
    except Exception:
        if native:
            raise SetupBlocked('Private Grand Arena attempt storage is unavailable; no mutation sent') from None
        path = None
    cached = SetupJournal(path)
    session._gac_auto_setup_journal = cached
    return cached


def _event_instances(events, now):
    """Return active type-10 event instances with native identity/timing."""
    rows = []
    for raw_event in events.get(1, []):
        event = decode(raw_event)
        if first(event, 7) != GAC_EVENT_TYPE:
            continue
        event_id = text(event, 1)
        for raw_instance in event.get(10, []):
            instance = decode(raw_instance)
            instance_id = text(instance, 1)
            start = seconds(first(instance, 2))
            end = seconds(first(instance, 3))
            if not instance_id or (start and now < start) or (end and now >= end):
                continue
            save_deadline = seconds(first(instance, 17))
            rows.append(dict(
                eventId=event_id,
               instanceId=instance_id,
               startAt=start,
               endAt=end,
               joined=bool(first(instance, 14)),
               saveDeadline=save_deadline,
               territoryMapId=text(event, 27),
               defensiveSquadSize=first(instance, 11),
               combatType=first(event, 24),
               defensiveSquadType=first(event, 23),
            ))
    return rows


def _status_for(response, instance_id):
    for raw in response.get(4, []):
        status = decode(raw)
        if text(status, 1) == instance_id:
            return status
    return None


# Native status keys are compound; enrollment still sends the raw child ID.
_event_instances = enrollment.event_instances


def _match_for(status):
    if not status:
        return None
    current = first(status, 3)
    for raw in status.get(2, []):
        match = decode(raw)
        if current and first(match, 8) == current:
            return match
    return None


def _phase_gate(event, status, now):
    if not status:
        return 'No current native tournament status returned; enrollment not attempted'
    # TerritoryTournamentEventStatus.joined is the fresh authoritative gate.
    # EventInstance.joined can be cached/global metadata and must not suppress
    # a needed join when the status response still says false.
    if bool(first(status, 5)):
        return None
    if event.get('saveDeadline') and now >= event['saveDeadline']:
        return 'Grand Arena enrollment/defense-save deadline has passed'
    match = _match_for(status)
    if not match:
        return 'No current native tournament match returned; enrollment not attempted'
    if first(match, 11, MATCH_SETUP) not in (MATCH_SETUP, MATCH_CREATED):
        return 'Grand Arena is no longer in the enrollment/setup state'
    return None


def _locked_roster(status):
    """Return unique locked UnitBattleStat rows and deployment exclusions."""
    player_status = decode(first(status, 8, b'')) if status else {}
    rows = []
    by_base = {}
    by_instance = {}
    for raw in player_status.get(3, []):
        unit = decode(raw)
        definition = text(unit, 13)
        instance_id = text(unit, 14)
        base = definition.split(':', 1)[0]
        if not base or not instance_id:
            continue
        if base in by_base or instance_id in by_instance:
            return None, None, 'Native locked roster contains duplicate unit identities'
        stars_name = definition.rsplit(':', 1)[-1]
        stars = {'ONE_STAR': 1, 'TWO_STAR': 2, 'THREE_STAR': 3, 'FOUR_STAR': 4,
                 'FIVE_STAR': 5, 'SIX_STAR': 6, 'SEVEN_STAR': 7}.get(stars_name, 0)
        row = dict(
            base=base,
           definition=definition,
           instanceId=instance_id,
           level=first(unit, 8),
           tier=first(unit, 9),
           relic=first(unit, 15),
           stars=stars,
        )
        rows.append(row)
        by_base[base] = row
        by_instance[instance_id] = row
    used = {
        text(decode(raw), 1)
        for raw in player_status.get(2, [])
        if text(decode(raw), 1) and text(decode(raw), 2)
    }
    return rows, used, None


def _saved_layouts(initial):
    """Decode InitialData field 76 without dropping raw existing squads."""
    layouts = {}
    for raw in initial.get(76, []):
        layout = decode(raw)
        config = text(layout, 1)
        if not config:
            continue
        zones = []
        for raw_zone in layout.get(2, []):
            zone = decode(raw_zone)
            squads = []
            for raw_squad in zone.get(2, []):
                squad = decode(raw_squad)
                units = []
                for raw_unit in squad.get(1, []):
                    unit = decode(raw_unit)
                    base = text(unit, 1)
                    if base:
                        units.append(dict(base=base, unitType=first(unit, 2, 1), cellIndex=first(unit, 3)))
                squads.append(dict(raw=raw_squad, units=units, action=first(squad, 3, 1), datacron=text(squad, 2)))
            zones.append(dict(raw=raw_zone, number=first(zone, 1), allowed=first(zone, 3), squads=squads))
        layouts[config] = dict(raw=raw, config=config, zones=zones)
    return layouts


def _quality(unit):
    return int(unit.get('level', 0)) * 3 + int(unit.get('tier', 0)) * 20 + int(unit.get('relic', 0)) * 60 + int(unit.get('stars', 0)) * 15


def _meta(base):
    value = UNITS.get(base, {})
    return value if isinstance(value, dict) else {}


def _tags(base):
    return set(_meta(base).get('categories', []))


def _leader_score(unit):
    tags = _tags(unit['base'])
    score = _quality(unit)
    if 'role_leader' in tags:
        score += 80
    if 'non_viable_leader' in tags:
        score -= 120
    return score


def _synergy_score(leader, candidate, selected):
    leader_tags = _tags(leader['base'])
    candidate_tags = _tags(candidate['base'])
    # These are native unit categories, not a guessed hard-coded team list.
    shared = {tag for tag in leader_tags & candidate_tags
              if tag.startswith(('affiliation_', 'profession_', 'teamup_'))}
    score = len(shared) * 70
    roles = [set(_meta(row['base']).get('categories', [])) for row in selected]
    candidate_roles = candidate_tags
    if 'role_tank' in candidate_roles and not any('role_tank' in r for r in roles):
        score += 25
    if 'role_support' in candidate_roles and not any('role_support' in r for r in roles):
        score += 20
    if 'role_attacker' in candidate_roles and not any('role_attacker' in r for r in roles):
        score += 10
    return score + _quality(candidate) // 10


def _offense_value(unit):
    tags = _tags(unit['base'])
    score = _quality(unit)
    if 'role_leader' in tags and 'non_viable_leader' not in tags:
        score += 100
    # GAC kit tags identify characters whose special rules are likely to be
    # strategically valuable; they are reserved rather than blindly spent.
    score += 8 * sum(tag.startswith('gac_') for tag in tags)
    return score

def _fits(selected,candidate,entry=None):
    entry=entry or {}
    tags=_tags(candidate['base'])
    for tag,key in (('galactic_legend','legendLimit'),('big_character','bigUnitLimit')):
        limit=entry.get(key,1)
        if tag in tags and sum(tag in _tags(row['base']) for row in selected)>=limit:return False
    return True


def _cohesive_selection(candidates, size):
    """Select a complete native-tag-aware squad for the offense reserve."""
    if size <= 0 or not candidates:
        return []
    leaders = [row for row in candidates
               if 'role_leader' in _tags(row['base']) and 'non_viable_leader' not in _tags(row['base'])]
    leader = max(leaders or candidates, key=_leader_score)
    selected = [leader]
    available = [row for row in candidates if row['instanceId'] != leader['instanceId']]
    while len(selected) < min(size, len(candidates)):
        eligible=[row for row in available if _fits(selected,row)]
        if not eligible:return selected
        candidate = max(eligible, key=lambda row: _synergy_score(leader, row, selected))
        selected.append(candidate)
        available.remove(candidate)
    return selected


def _existing_bases(layout):
    bases = []
    for zone in layout.get('zones', []):
        for squad in zone.get('squads', []):
            if squad.get('action', 1) == 4:
                continue
            for unit in squad.get('units', []):
                if unit.get('base'):
                    bases.append(unit['base'])
    return bases


def _new_squad(units):
    return dict(
        units=[dict(base=u['base'], instanceId=u['instanceId'], cellIndex=i, unitType=2 if i == 0 else 1) for i, u in enumerate(units)],
        raw=None,
        action=2,
        datacron='',
    )


def _plan_config(layout, locked, used, config):
    size = CONFIG_SIZE[config]
    from grand_arena import DATA as native_maps
    zone_rules = native_maps.get('configRules',{}).get(config,{})
    if not layout or not layout.get('zones'):
        return None, 'Native saved defense configuration was not returned; zone capacity is unknown'
    existing = _existing_bases(layout)
    if len(existing) != len(set(existing)):
        return None, f'Existing {config} defense repeats a unit base; refusing to rewrite it'
    locked_by_base = {row['base']: row for row in locked}
    missing_locked = [base for base in existing if base not in locked_by_base]
    if missing_locked:
        return None, f'Existing {config} defense contains units outside the locked roster; refusing to rewrite it'
    missing_squads = []
    unsupported_zones = []
    for zone in layout['zones']:
        rule=zone_rules.get(str(zone['number']))
        if not rule or rule.get('combatType') not in (1,2):
            return None, f'Original combat type for {config} zone {zone["number"]} is unavailable; no save sent'
        allowed = int(zone.get('allowed') or 0)
        active = [s for s in zone.get('squads', []) if s.get('action', 1) != 4 and s.get('units')]
        if rule['combatType']==2:
            if allowed<0 or len(active)>allowed:return None,'Native fleet defense capacity is inconsistent; existing layout preserved'
            if len(active)<allowed:unsupported_zones.append(dict(zoneNumber=zone['number'],missing=allowed-len(active),reason='Fleet defense composition is not yet supported; existing ship squads are preserved'))
            continue
        entry=rule.get('entry') or {}
        if any(entry.get(k) for k in ('categoryId','commanderCategoryId','mandatoryRosterUnit','excludeCategoryId','mandatoryDatacron','eraExclusive','minimumEraLevel','minimumAbilityLevelAvg','minimumAbilityLevelAll')):
            return None,'Original defense entry has additional unsupported restrictions; existing layout preserved'
        if entry.get('minimumRequiredUnitQuantity')!=size or entry.get('maximumAllowedUnitQuantity')!=size:
            return None, f'Original {config} character squad size differs from the supported preset; no save sent'
        malformed = [len(s.get('units', [])) for s in active if len(s.get('units', [])) != size]
        if malformed:
            return None, f'Existing {config} defense has a squad with {malformed[0]} units; expected {size}, refusing to rewrite it'
        if allowed <= 0:
            return None, f'Native {config} zone {zone.get("number")} has no confirmed squad capacity'
        if len(active) > allowed:
            return None, f'Native {config} zone {zone.get("number")} exceeds its confirmed squad capacity'
        missing_squads.extend([zone] * (allowed - len(active)))
    used_for_config = set(used) | set(existing)
    candidates = [row for row in locked if _meta(row['base']).get('type')==1 and row['instanceId'] not in used_for_config and row['base'] not in used_for_config]
    if any(row['base'] in used_for_config for row in locked if row['instanceId'] in used):
        # The explicit check keeps the report honest if a server returns a
        # deployed id whose base is not present in the roster payload.
        candidates = [row for row in candidates if row['instanceId'] not in used]
    required_units = len(missing_squads) * size
    if required_units == 0:
        return dict(config=config, size=size, zones=layout['zones'], additions=[], reserve=[],unsupportedZones=unsupported_zones), None
    if len(candidates) < required_units:
        return None, f'Locked roster has {len(candidates)} unused units but {required_units} are required for {config} defenses'
    # Prefer one complete offense squad when the roster has enough slack. If
    # it does not, reserve every remaining unit rather than pretending a
    # partial handful is a usable squad.
    reserve_count = min(size, max(0, len(candidates) - required_units))
    reserve = _cohesive_selection(candidates, reserve_count)
    if len(reserve)!=reserve_count:return None,'Cannot reserve a legal complete offense squad; no defense save sent'
    reserve_ids = {row['instanceId'] for row in reserve}
    available = [row for row in candidates if row['instanceId'] not in reserve_ids]
    additions = []
    for zone in missing_squads:
        if len(available) < size:
            return None, f'Faction/role-aware {config} defense planner could not fill a complete {size}-unit squad'
        entry=zone_rules[str(zone['number'])]['entry']
        eligible=[row for row in available if row.get('level',0)>=entry.get('minimumUnitLevel',1) and row.get('tier',0)>=entry.get('minimumUnitTier',1) and (entry.get('minimumUnitRarity',8)==8 or row.get('stars',0)>=entry['minimumUnitRarity']) and (entry.get('minimumRelicTier',1)<=1 or row.get('relic',0)>=entry['minimumRelicTier'])]
        if len(eligible)<size:return None,'Locked characters do not meet original zone entry restrictions; no save sent'
        leaders = [row for row in eligible if 'role_leader' in _tags(row['base']) and 'non_viable_leader' not in _tags(row['base'])]
        leader = max(leaders or eligible, key=_leader_score)
        selected = [leader]
        available.remove(leader)
        while len(selected) < size:
            choices=[row for row in eligible if row in available and _fits(selected,row,entry)]
            if not choices:return None,'No legal complete character defense meets the native legend/big-unit limits'
            candidate = max(choices, key=lambda row: _synergy_score(leader, row, selected))
            selected.append(candidate)
            available.remove(candidate)
        additions.append(dict(zoneNumber=zone['number'], squad=_new_squad(selected)))
    return dict(config=config, size=size, zones=layout['zones'], additions=additions, reserve=reserve,unsupportedZones=unsupported_zones), None


def _encode_squad(squad):
    if squad.get('raw') is not None:
        return squad['raw']
    units = b''.join(field(1, field(1, unit['base']) + field(2, unit.get('unitType', 1)) + field(3, unit['cellIndex'])) for unit in squad['units'])
    return units + field(3, 2)


def _encode_config(plan):
    body = field(1, plan['config'])
    additions_by_zone = {}
    for addition in plan.get('additions', []):
        additions_by_zone.setdefault(addition['zoneNumber'], []).append(addition['squad'])
    for zone in plan['zones']:
        zone_body = field(1, zone['number'])
        for squad in zone.get('squads', []):
            if squad.get('action', 1) != 4 and squad.get('units'):
                zone_body += field(2, _encode_squad(squad))
        for squad in additions_by_zone.get(zone['number'], []):
            zone_body += field(2, _encode_squad(squad))
        zone_body += field(3, int(zone.get('allowed') or 0))
        body += field(2, zone_body)
    return field(1, body)


def _layout_matches(initial, plan):
    """Require the complete planned config, including every zone and squad.

    The native server may normalize a squad action after saving, so the
    comparison intentionally ignores action values. It does compare zone
    numbers/capacities, squad order, datacron IDs, native base IDs, cell
    indexes, and leader/default unit types. A missing zone or a changed
    existing squad is therefore unverified rather than treated as success.
    """
    layouts = _saved_layouts(initial)
    actual = layouts.get(plan['config'])
    if not actual:
        return False

    def squad_signature(squad):
        units = tuple(
            (unit.get('base', ''), int(unit.get('unitType', 1)), int(unit.get('cellIndex', 0)))
            for unit in sorted(squad.get('units', []), key=lambda row: int(row.get('cellIndex', 0)))
        )
        return (squad.get('datacron', ''), units)

    def layout_signature(layout, additions=()):
        by_zone = {}
        for zone in layout.get('zones', []):
            number = int(zone.get('number', 0))
            if number in by_zone:
                return None
            squads = [squad for squad in zone.get('squads', []) if squad.get('action', 1) != 4]
            by_zone[number] = (int(zone.get('allowed') or 0), [squad_signature(squad) for squad in squads])
        for addition in additions:
            number = int(addition['zoneNumber'])
            if number not in by_zone:
                return None
            by_zone[number][1].append(squad_signature(addition['squad']))
        return {number: (allowed, tuple(squads)) for number, (allowed, squads) in by_zone.items()}

    expected = layout_signature(plan, plan.get('additions', ()))
    observed = layout_signature(actual)
    return expected is not None and expected == observed


def _fresh_initial(session):
    initial = session.rpc('PlayerRpc', 'GetInitialData')
    session._initial = initial
    return initial


def reconcile_smart_saves(session, initial):
    """Finalize provisional Smart saves only against the final server read."""
    pending = getattr(session, '_gac_pending_final_saves', [])
    session._gac_pending_final_saves = []
    verified = True
    for journal, key, plan, row in pending:
        matches = _layout_matches(initial, plan)
        journal.mark(key, 'verified' if matches else 'uncertain', pendingFinalSnapshot=False,
                     reason='Final account update confirmed saved defense' if matches else 'Final account update did not confirm saved defense')
        row.update(status='completed' if matches else 'unverified',
                   reason='Persistent native layout confirmed by final account update' if matches else 'Final account update did not confirm the planned defense units; no retry sent')
        verified = verified and matches
    return verified


def _refresh_status(session):
    return session.rpc('TerritoryRpc', 'GetTerritoryMapStatuses', field(1, GAC_EVENT_TYPE))


def _server_clock(session, profile):
    """Advance the last observed server time without using the host wall clock."""
    observed = max(profile.get('serverTime', 0), getattr(session, 'server_time', 0))
    sampled = time.monotonic()
    return lambda: max(profile.get('serverTime', 0), getattr(session, 'server_time', 0),
                       observed + max(0, time.monotonic() - sampled))


def _admission_at_clock(session, event, statuses, profile, clock):
    decision = enrollment.assess(event, statuses, getattr(session, '_initial', {}), profile, clock())
    cutoff = decision.get('enrollmentWindow', {}).get('optInEndAt')
    now = clock()
    # Criteria evaluation itself may have crossed the enrollment boundary.
    if decision['eligible'] and not decision['joined'] and cutoff is not None and now >= cutoff:
        decision = enrollment.assess(event, statuses, getattr(session, '_initial', {}), profile, now)
    return decision


def _status_diagnostic(status):
    """Expose enrollment facts without opponent/player identities or rosters."""
    matches = []
    for raw in status.get(2, []):
        match = decode(raw)
        matches.append(dict(
            mapDefinitionId=text(match, 1), matchId=first(match, 8),
            matchState=first(match, 11, MATCH_SETUP), currentRound=first(match, 5),
            currentRoundEndAt=seconds(first(match, 6)),
            matchStartAt=seconds(first(match, 15)), hasOpponent=bool(first(match, 16)),
        ))
    return dict(statusId=text(status, 1), joined=bool(first(status, 5)),
                currentMatchId=first(status, 3), matches=matches)


def preview(session):
    """Inspect enrollment using held account data and two read-only queries.

    This path does not call account(), touch an attempt journal, build defense
    plans, or enter the mutation path. It is also useful after a rejected join.
    """
    from protocol import profile_from_initial
    initial = getattr(session, '_initial', {})
    if not first(initial, 2):
        raise SetupBlocked('A held account snapshot is required for Grand Arena inspection')
    profile = profile_from_initial(session, initial)
    events = session.rpc('BattleRpc', 'GetEvents')
    statuses = _refresh_status(session)
    clock = _server_clock(session, profile)
    candidates = _event_instances(events)
    rows = [dict(event=candidate, admission=_admission_at_clock(
        session, candidate, statuses, profile, clock)) for candidate in candidates]
    return profile, dict(readOnly=True, results=[], plans=[], candidates=rows,
                         statuses=[_status_diagnostic(decode(raw)) for raw in statuses.get(4, [])],
                         featureUnlock=enrollment.feature_admission(initial, profile),
                         serverTime=clock(), running=False, error=None)


def _public_plan(plan):
    return dict(
        config=plan['config'],
        squadSize=plan['size'],
        additions=[dict(zoneNumber=a['zoneNumber'], units=[dict(base=u['base'], instanceId=u['instanceId'], cellIndex=u['cellIndex']) for u in a['squad']['units']]) for a in plan.get('additions', [])],
        offenseReserve=[dict(base=u['base'], instanceId=u['instanceId']) for u in plan.get('reserve', [])],
        unsupportedZones=plan.get('unsupportedZones',[]),
        heuristic='Native faction/role/leader category overlap plus quality reserve; not a raw-GP ranking or a guaranteed kit-optimal defense',
    )


def run(session, progress=lambda _value: None):
    """Enroll once if eligible, then fill confirmed 3v3/5v5 persistent layouts."""
    profile = session.account()
    feature = enrollment.feature_admission(getattr(session, '_initial', {}), profile)
    if not feature['eligible']:
        return profile, dict(results=[dict(activity='Grand Arena enrollment', status='blocked', reason=feature['reason'])],
                             admission=dict(eligible=False, action='blocked', featureUnlock=feature, reason=feature['reason']),
                             plans=[], running=False, error=None)
    events = session.rpc('BattleRpc', 'GetEvents')
    instances = _event_instances(events, _server_clock(session, profile)())
    if not instances:
        return profile, dict(results=[dict(activity='Grand Arena enrollment', status='skipped', reason='No current active type-10 tournament event instance')], plans=[], running=False, error=None)
    statuses = _refresh_status(session)
    clock = _server_clock(session, profile)
    decisions = [(row, _admission_at_clock(session, row, statuses, profile, clock)) for row in instances]
    eligible = [(row, decision) for row, decision in decisions if decision['eligible']]
    event, admission = eligible[0] if eligible else decisions[0]
    if not admission['eligible']:
        return profile, dict(results=[dict(activity='Grand Arena enrollment', status='blocked', reason=admission['reason'])], admission=admission, plans=[], running=False, error=None)
    status = enrollment.status_for(statuses, event)
    already_joined = admission['joined']
    gate = None
    try:
        journal = _journal_for(session)
    except SetupBlocked as failure:
        return profile, dict(results=[dict(activity='Grand Arena setup', status='blocked', reason=str(failure))], plans=[], running=False, error=None)
    results = []
    if already_joined:
        results.append(dict(activity='Grand Arena enrollment', status='complete', reason='Account is already enrolled; no join sent'))
    elif gate:
        results.append(dict(activity='Grand Arena enrollment', status='blocked', reason=gate))
        return profile, dict(results=results, plans=[], running=False, error=None)
    else:
        key = hashlib.sha256((event['statusId'] + ':join').encode()).hexdigest()
        legacy_key = hashlib.sha256((event['instanceId'] + ':join').encode()).hexdigest()
        # Old releases keyed only by the child ID. Preserve any unresolved
        # write there: a schema correction never authorizes a replay.
        legacy = journal.state(legacy_key)
        if legacy.get('state') in ('starting', 'accepted', 'uncertain', 'rejected'):
            return profile, dict(results=[dict(activity='Grand Arena enrollment', status='blocked', reason='Earlier enrollment mutation needs reconciliation; no join replayed')], plans=[], running=False, error=None)
        prior = journal.state(key)
        if prior.get('state') in ('starting', 'accepted', 'uncertain', 'rejected'):
            return profile, dict(results=[dict(activity='Grand Arena enrollment', status='blocked', reason='Earlier enrollment mutation needs reconciliation; no join replayed')], plans=[], running=False, error=None)
        request = enrollment.join_request(event)
        admission = _admission_at_clock(session, event, statuses, profile, clock)
        if not admission['eligible']:
            return profile, dict(results=[dict(activity='Grand Arena enrollment', status='blocked', reason=admission['reason'])], admission=admission, plans=[], running=False, error=None)
        journal.mark(key, 'starting', eventId=event['statusId'])
        # Durable storage may take time too. Recheck after it and directly
        # before dispatch; a known unsent request is not left uncertain.
        admission = _admission_at_clock(session, event, statuses, profile, clock)
        if not admission['eligible']:
            journal.mark(key, 'not-sent', nativeRequestSent=False, reason=admission['reason'])
            return profile, dict(results=[dict(activity='Grand Arena enrollment', status='blocked', reason=admission['reason'])], admission=admission, plans=[], running=False, error=None)
        try:
            session.rpc('TerritoryRpc', 'JoinTerritoryEvent', request)
        except RpcError as failure:
            journal.mark(key, 'rejected', nativeCode=failure.code)
            return profile, dict(results=[dict(activity='Grand Arena enrollment', status='blocked', reason=f'Enrollment rejected by native server (code {failure.code}); no retry sent')], plans=[], running=False, error=None)
        except Exception as failure:
            journal.mark(key, 'uncertain', exceptionType=type(failure).__name__)
            return profile, dict(results=[dict(activity='Grand Arena enrollment', status='blocked', reason='Enrollment result was ambiguous; reconcile before retry')], plans=[], running=False, error=None)
        statuses = _refresh_status(session)
        status = enrollment.status_for(statuses, event)
        if not status or not bool(first(status, 5)):
            journal.mark(key, 'uncertain', reason='Join response was not confirmed by fresh tournament status')
            return profile, dict(results=[dict(activity='Grand Arena enrollment', status='blocked', reason='Join response was not confirmed by fresh tournament status; no defense mutation sent')], plans=[], running=False, error=None)
        journal.mark(key, 'accepted')
        results.append(dict(activity='Grand Arena enrollment', status='completed', reason='Joined type-10 event and confirmed joined=true from fresh tournament status'))

    now = clock()
    current_match = _match_for(status)
    if not current_match or first(current_match, 11, MATCH_SETUP) not in (MATCH_SETUP, MATCH_CREATED) or event.get('saveDeadline') and now >= event['saveDeadline']:
        results.append(dict(activity='Grand Arena defenses',status='blocked',reason='Enrollment/setup phase is closed or its save deadline passed; existing defenses preserved'))
        return profile,dict(results=results,plans=[],running=False,error=None)
    locked, used, roster_error = _locked_roster(status)
    if roster_error:
        results.append(dict(activity='Grand Arena defenses', status='blocked', reason=roster_error))
        return profile, dict(results=results, plans=[], running=False, error=None)
    if not locked:
        results.append(dict(activity='Grand Arena defenses', status='blocked', reason='Joined event did not return a locked tournament roster; no defense mutation sent'))
        return profile, dict(results=results, plans=[], running=False, error=None)
    initial = getattr(session, '_initial', {})
    layouts = _saved_layouts(initial)
    plans = []
    for config in CONFIG_ORDER:
        # 3v3 and 5v5 are separate native saved-squad configuration presets;
        # unit uniqueness is enforced within each config and against current
        # deployed/used identities, but a unit may legitimately appear in both
        # alternative presets.
        plan, reason = _plan_config(layouts.get(config), locked, used, config)
        if reason:
            results.append(dict(activity=f'Grand Arena {config} defenses', status='blocked', reason=reason))
            continue
        plans.append(plan)
    public_plans = [_public_plan(plan) for plan in plans]
    for plan in plans:
        for zone in plan.get('unsupportedZones',[]):
            results.append(dict(activity=f'Grand Arena {plan["config"]} fleet defenses',status='blocked',reason=zone['reason'],missing=zone['missing']))
        if not plan.get('additions'):
            results.append(dict(activity=f'Grand Arena {plan["config"]} character defenses', status='complete', reason='Persistent native character layout already fills every supported slot', plan=_public_plan(plan)))
            continue
        key = hashlib.sha256((event['statusId'] + ':' + plan['config']).encode()).hexdigest()
        legacy_key = hashlib.sha256((event['instanceId'] + ':' + plan['config']).encode()).hexdigest()
        legacy = journal.state(legacy_key)
        if legacy.get('state') in ('starting', 'accepted', 'uncertain', 'rejected'):
            results.append(dict(activity=f'Grand Arena {plan["config"]} defenses', status='blocked', reason='Earlier defense mutation needs reconciliation; no save replayed', plan=_public_plan(plan)))
            break
        prior = journal.state(key)
        if prior.get('state') in ('starting', 'accepted', 'uncertain', 'rejected'):
            results.append(dict(activity=f'Grand Arena {plan["config"]} defenses', status='blocked', reason='Earlier defense mutation needs reconciliation; no save replayed', plan=_public_plan(plan)))
            break
        journal.mark(key, 'starting', eventId=event['statusId'], config=plan['config'], plan=_public_plan(plan))
        try:
            session.rpc('TerritoryRpc', 'SaveTerritoryDefense', _encode_config(plan))
        except RpcError as failure:
            journal.mark(key, 'rejected', nativeCode=failure.code)
            results.append(dict(activity=f'Grand Arena {plan["config"]} defenses', status='blocked', reason=f'Defense save rejected by native server (code {failure.code}); no retry sent', plan=_public_plan(plan)))
            break
        except Exception as failure:
            journal.mark(key, 'uncertain', exceptionType=type(failure).__name__)
            results.append(dict(activity=f'Grand Arena {plan["config"]} defenses', status='blocked', reason='Defense save result was ambiguous; reconcile before retry', plan=_public_plan(plan)))
            break
        local = getattr(session, '_smart_snapshot', None)
        if local is not None and getattr(local, 'end_only', False):
            journal.mark(key, 'accepted', pendingFinalSnapshot=True)
            row = dict(activity=f'Grand Arena {plan["config"]} defenses', status='pending-final-update',
                       reason='Native save accepted; projected layout awaits the final account update', plan=_public_plan(plan))
            results.append(row)
            pending = getattr(session, '_gac_pending_final_saves', [])
            pending.append((journal, key, plan, row))
            session._gac_pending_final_saves = pending
            progress(dict(current=f'Grand Arena {plan["config"]} defense setup', results=list(results), running=True))
            continue
        refreshed = _fresh_initial(session)
        if not _layout_matches(refreshed, plan):
            journal.mark(key, 'uncertain', reason='Fresh InitialData did not confirm the saved defense units')
            results.append(dict(activity=f'Grand Arena {plan["config"]} defenses', status='unverified', reason='Native save returned but refreshed persistent layout did not confirm the planned units; stopped without retry', plan=_public_plan(plan)))
            break
        journal.mark(key, 'verified')
        results.append(dict(activity=f'Grand Arena {plan["config"]} defenses', status='completed', reason='Persistent native layout confirmed from fresh InitialData', plan=_public_plan(plan)))
        progress(dict(current=f'Grand Arena {plan["config"]} defense setup', results=list(results), running=True))
    for row in results:
        emit(f"{row['activity']}: {row['status']} · {row['reason']}", 'warning' if row['status'] in ('blocked', 'unverified') else 'success' if row['status'] in ('complete', 'completed') else 'info')
    return profile, dict(results=results, plans=public_plans, running=False, error=None)
