"""Pure native Coliseum window, free-attempt and Era-squad planning."""
import gzip
import json
from pathlib import Path

from protocol import decode, field, first, text


def _read(name):
    with gzip.open(Path(__file__).with_name(name + '.json.gz'), 'rt', encoding='utf8') as source:
        return json.load(source)


ERAS = _read('era-catalogue')
MISSIONS = {':'.join(str(row[k]) for k in ('campaign', 'map', 'node', 'difficulty', 'mission')): row
            for row in _read('activity-catalogue')['missions']}
CAPS = _read('free-catalogue')['dailyCaps']
ENTRY = _read('event-missions')
UNITS = _read('unit-entry-catalogue')
_DIFFICULTIES = {4: 'NORMAL_DIFF', 5: 'HARD_DIFF', 6: 'NIGHTMARE_DIFF', 7: 'SPECIAL_DIFF'}


def _boss_status_id(identifier):
    """Native Identifier.ToString1428920, called before status lookup1AB3567."""
    difficulty = _DIFFICULTIES.get(identifier.get('campaignNodeDifficulty'))
    values = [identifier.get(key) for key in ('campaignId', 'campaignMapId', 'campaignNodeId')]
    if (difficulty is None or identifier.get('campaignMissionId') not in (None, '')
            or any(type(value) is not str or not value or ':' in value for value in values)):
        raise ValueError('The native Coliseum boss identifier is invalid')
    return ':'.join((values[0], values[1], difficulty, values[2]))


def _seconds(value):
    if type(value) not in (int, str):
        raise ValueError('Invalid native time')
    value = int(value)
    return value / 1000 if value > 10**12 else value


def _participated(initial):
    values = initial.get(86, [])
    if not values:
        return False
    if len(values) != 1 or type(values[0]) is not int or values[0] not in (0, 1):
        raise ValueError('Coliseum participation state is invalid')
    return bool(values[0])


def attempts(initial, mission, now):
    """Use the free limit without adding or purchasing any paid reset."""
    difficulty = _DIFFICULTIES.get(mission.get('difficulty'))
    scope = f"PVE:{mission.get('campaign')}:{mission.get('map')}:{difficulty}:{mission.get('node')}"
    cap_id = mission.get('cap')
    maximum = CAPS.get(cap_id, {}).get('maxActions')
    result = dict(used=0, maximum=maximum, maxAttempts=maximum, remaining=0, reason=None,
                  scope=scope + ':' + mission.get('mission', ''), capId=cap_id,
                  resetAt=None, counterKnown=False)
    if difficulty is None or type(maximum) is not int or maximum < 1:
        result['reason'] = 'The native free-attempt limit is unavailable'
        return result
    aliases = {cap_id, scope, result['scope']}
    active = []
    for raw in initial.get(33, []):
        row = decode(raw)
        if text(row, 1) not in aliases:
            continue
        if any(len(values) != 1 for values in row.values()):
            result['reason'] = 'Coliseum attempt counters are ambiguous'
            return result
        used, purchases, expires = first(row, 2), first(row, 3), first(row, 5, 1)
        expiry = _seconds(first(row, 4))
        if (type(used) is not int or used < 0 or type(purchases) is not int or purchases < 0
                or type(expires) is not int or expires not in (0, 1) or expiry < 0):
            result['reason'] = 'Coliseum attempt counters are invalid'
            return result
        if expires and expiry <= now:
            continue
        active.append((used, expiry if expires else None, purchases))
    if active:
        if len(set(active)) != 1:
            result['reason'] = 'Coliseum attempt counters disagree'
            return result
        result.update(used=active[0][0], resetAt=active[0][1], counterKnown=True)
    result['remaining'] = max(0, maximum - result['used'])
    if not result['remaining']:
        result['reason'] = 'All free Coliseum attempts are used'
    for raw in initial.get(31, []):
        cooldown = decode(raw)
        if text(cooldown, 1) in aliases | {mission.get('cooldown')} and _seconds(first(cooldown, 2)) > now:
            result.update(remaining=0, reason='Coliseum is on cooldown', resetAt=_seconds(first(cooldown, 2)))
            break
    return result


def _context(initial, now):
    if type(now) not in (int, float) or now < 0 or len(initial.get(84, [])) != 1:
        raise ValueError('The current Era could not be verified')
    state = decode(first(initial, 84))
    if any(len(state.get(tag, [])) > 1 for tag in (1, 2, 5)):
        raise ValueError('The current Era state is ambiguous')
    era_id = text(state, 1)
    era = ERAS.get(era_id)
    if not era or not _seconds(era['start']) <= now < _seconds(era['end']):
        raise ValueError('No active Era')
    windows = [row for row in era['schedule'] if _seconds(row['startTime']) <= now < _seconds(row['reviewTime'])]
    if len(windows) != 1:
        raise ValueError('No current Coliseum boss battle window')
    window = windows[0]
    boss = era['bosses'][window['bossIndex']]
    identifier = boss['identifier']
    node = identifier['campaignNodeId']
    status_id = _boss_status_id(identifier)
    known_ids = {_boss_status_id(item['identifier']) for item in era['bosses']}
    records = {}
    for raw in decode(first(state, 2, b'')).get(1, []):
        row = decode(raw)
        identity = text(row, 1)
        if (identity not in known_ids or identity in records or row.keys() - {1, 2, 6}
                or len(row.get(1, [])) != 1 or any(len(values) != 1 for values in row.values())
                or any(type(first(row, tag)) is not int or first(row, tag) < 0 for tag in (2, 6))):
            raise ValueError('The native Coliseum boss status is invalid or ambiguous')
        records[identity] = row
    record = records.get(status_id, {})
    # Native CurrentTier is the zero-based node.Missions index, not the
    # displayed DIFF number (render1AD48D3..48FA). Final-tier predicate
    # 1AB357A..82 compares it with rewardList.Count-1. Absent status is0.
    tier_index, score = first(record, 2), first(record, 6)
    prefix = ':'.join(str(identifier[k]) for k in ('campaignId', 'campaignMapId', 'campaignNodeId', 'campaignNodeDifficulty'))
    missions = sorted(row['mission'] for key, row in MISSIONS.items() if key.startswith(prefix + ':'))
    if (not missions or missions != [f'DIFF{index:02d}' for index in range(1, len(missions) + 1)]
            or type(tier_index) is not int or not 0 <= tier_index < len(missions)
            or type(score) is not int or score < 0):
        raise ValueError('The current Coliseum tier or best score is invalid')
    tier = tier_index + 1
    key = prefix + ':' + missions[tier_index]
    mission = MISSIONS.get(key)
    if not mission or mission['cost'] or mission['conditionalCost']:
        raise ValueError('The current Coliseum mission is not verified as free')
    usage = attempts(initial, mission, now)
    public = dict(eraId=era_id, boss=node, tier=tier, nativeTierIndex=tier_index, bestScore=score,
                  bossStatusKnown=status_id in records, bossStatusId=status_id,
                  participatedToday=_participated(initial),
                  remaining=usage['remaining'], maxAttempts=usage['maximum'], used=usage['used'],
                  resetAt=usage['resetAt'], counterKnown=usage['counterKnown'], reason=usage['reason'],
                  closesAt=_seconds(window['reviewTime']), dayIndex=window['eraDayIndex'])
    return era, state, window, boss, mission, key, public


def status(initial, now):
    try:
        return _context(initial, now)[-1]
    except (ValueError, TypeError, KeyError, IndexError):
        try:
            participated = _participated(initial)
        except ValueError:
            participated = None
        return dict(eraId='', boss='', tier=None, bestScore=None, bossStatusKnown=False, bossStatusId=None,
                    participatedToday=participated,
                    remaining=0, maxAttempts=None, used=None, resetAt=None,
                    counterKnown=False, closesAt=None, dayIndex=None,
                    reason='No current free Coliseum boss and attempt limit could be verified')


def _candidates(initial, state, era, now):
    levels = {}
    for raw in state.get(3, []):
        row = decode(raw)
        base, level = text(row, 1), first(row, 2)
        if (not base or base in levels or type(level) is not int or level < 0
                or len(row.get(1, [])) != 1 or len(row.get(2, [])) > 1):
            raise ValueError('Ambiguous owned Era levels')
        levels[base] = level
    loan_level = first(state, 5)
    if type(loan_level) is not int or loan_level < 0:
        raise ValueError('Invalid loaned Era level')
    owned, ids = {}, set()
    inventory = decode(first(initial, 5, b''))
    for raw in inventory.get(1, []):
        unit = decode(raw)
        base = text(unit, 2).split(':')[0]
        if base not in era.get('units', []):
            continue
        release = _seconds(era.get('unitRelease', {}).get(base, 0))
        if not 0 < release <= now:
            continue
        identity, definition = text(unit, 1), text(unit, 2)
        if (not identity or base in owned or identity in ids or definition.endswith(':LOANED')
                or not 1 <= first(unit, 8) <= 7 or UNITS.get(base, {}).get('type') != 1
                or any(len(unit.get(tag, [])) > 1 for tag in (1, 2, 8, 9, 19, 22))):
            raise ValueError('Ambiguous owned Era roster')
        ids.add(identity)
        owned[base] = dict(base=base, id=identity, definition=definition, eraLevel=levels.get(base, 0),
                           owned=True, wire=unit, categories=set(UNITS[base].get('categories', [])))
    candidates = list(owned.values())
    loans = set()
    for loan in era.get('loaned', []):
        base = loan['id']
        if _seconds(loan['expireTime']) <= now:
            continue
        if base in loans:
            raise ValueError('Ambiguous loaned Era roster')
        loans.add(base)
        if base in owned or UNITS.get(base, {}).get('type') != 1:
            continue
        definition = base + ':LOANED'
        candidates.append(dict(base=base, id=definition, definition=definition, eraLevel=loan_level,
                               owned=False, wire={}, categories=set(UNITS[base].get('categories', []))))
    return candidates


def _eligible(unit, rules):
    for rule in rules:
        if (rule.get('mandatoryDatacron') or rule.get('minimumGalacticPower', 0)
                or rule.get('minimumAbilityLevelAvg', 0) or rule.get('minimumAbilityLevelAll', 0)
                or rule.get('minimumModRarity', 8) not in (0, 8)):
            return False
        wanted, excluded = set(rule.get('categoryId', [])), set(rule.get('excludeCategoryId', []))
        if wanted and (not wanted <= unit['categories'] if rule.get('matchType', 2) == 1 else not wanted & unit['categories']):
            return False
        if excluded & unit['categories'] or unit['eraLevel'] < rule.get('minimumEraLevel', 0):
            return False
        # Era loans' normal gear/stars come from native Era scaling. The current
        # missions impose only the base level/tier defaults, which need no guess.
        if not unit['owned']:
            if (rule.get('minimumUnitRarity', 8) not in (0, 8) or rule.get('minimumUnitLevel', 0) > 1
                    or rule.get('minimumUnitTier', 1) > 1 or rule.get('minimumRelicTier', 1) > 1):
                return False
        else:
            wire = unit['wire']
            minimum = rule.get('minimumUnitRarity', 8)
            if (first(wire, 8) < (0 if minimum == 8 else minimum)
                    or first(wire, 9) < rule.get('minimumUnitLevel', 0)
                    or first(wire, 19, 1) < rule.get('minimumUnitTier', 0)
                    or first(decode(first(wire, 22, b'')), 1, 1) < rule.get('minimumRelicTier', 1)):
                return False
    return True


def _valid_team(team, rules):
    if len(team) != 5 or len({row['base'] for row in team}) != 5:
        return False
    if any(not _eligible(row, rules) for row in team):
        return False
    for rule in rules:
        if (rule.get('maximumAllowedUnitQuantity', 0) not in (0, 5)
                or rule.get('minimumRequiredUnitQuantity', 0) > 5
                or sum(row['owned'] for row in team) < rule.get('minimumOwnedUnitQuantity', 0)):
            return False
        for mandatory in rule.get('mandatoryRosterUnit', []):
            base, slot = mandatory['id'].split(':')[0], mandatory.get('slot', -1)
            if not any(row['base'] == base and (slot < 0 or index == slot) for index, row in enumerate(team)):
                return False
        legends = sum('galactic_legend' in row['categories'] for row in team)
        if rule.get('legendLimit', -1) >= 0 and legends > rule['legendLimit']:
            return False
    if team[0]['base'] == 'SAWGERRERA' and any('affiliation_rebelfighter' not in row['categories'] for row in team):
        return False
    return True


def _choose(initial, candidates, rules, squad_type):
    lookup = {(row['id'], row['definition']): row for row in candidates}
    saved = [decode(raw) for raw in decode(first(initial, 5, b'')).get(2, []) if first(decode(raw), 4) == squad_type]
    if len(saved) == 1:
        record = saved[0]
        cells = [decode(raw) for raw in record.get(1, [])]
        by_slot = {first(row, 3): row for row in cells}
        if (len(cells) == len(by_slot) == 5 and set(by_slot) == set(range(5))
                and not record.get(10) and not record.get(8)):
            team = [lookup.get((text(by_slot[i], 1), text(by_slot[i], 2))) for i in range(5)]
            if all(team) and _valid_team(team, rules):
                return team
    valid = [row for row in candidates if _eligible(row, rules)]
    minimum_owned = max([0] + [rule.get('minimumOwnedUnitQuantity', 0) for rule in rules])
    rank = lambda row: (-row['eraLevel'], -int(row['owned']), row['base'])
    leaders = sorted(valid, key=lambda row: (row['base'] not in ('SAWGERRERA', 'MONMOTHMA'),
                                             row['base'] != 'SAWGERRERA',
                                             'role_leader' not in row['categories'], *rank(row)))
    required = {row['id'].split(':')[0] for rule in rules for row in rule.get('mandatoryRosterUnit', [])}
    for leader in leaders:
        pool = [row for row in valid if row['base'] != leader['base']]
        if leader['base'] == 'SAWGERRERA':
            pool = [row for row in pool if 'affiliation_rebelfighter' in row['categories']]
        team = [leader]
        while pool and len(team) < 5:
            need_owned = max(0, minimum_owned - sum(row['owned'] for row in team))
            choices = [row for row in pool if row['owned']] if need_owned >= 5-len(team) else pool
            if not choices:
                break
            roles = {tag for row in team for tag in row['categories'] if tag.startswith('role_')}
            choice = min(choices, key=lambda row: (row['base'] not in required, -row['eraLevel'],
                         not bool({tag for tag in row['categories'] if tag.startswith('role_')} - roles),
                         -int(row['owned']), row['base']))
            team.append(choice)
            pool.remove(choice)
        if _valid_team(team, rules):
            return team
    return None


def plan(initial, now, *, required_bases=()):
    try:
        era, state, window, boss, mission, key, public = _context(initial, now)
        if public['reason']:
            return None
        entry = ENTRY.get(key)
        if entry is not None and (entry.get('supplied') or entry.get('combat') != 1):
            return None
        rules = entry.get('requirements', []) if entry is not None else []
        candidates = _candidates(initial, state, era, now)
        if (not isinstance(required_bases,(tuple,list)) or len(set(required_bases))!=len(required_bases)
                or len(required_bases)>5 or any(not any(row['base']==base and row['owned'] for row in candidates) for base in required_bases)):
            return None
        if required_bases:rules=list(rules)+[dict(mandatoryRosterUnit=[dict(id=base,slot=-1) for base in required_bases])]
        team = _choose(initial, candidates, rules, boss['squadType'])
        if team is None:
            return None
        squad = b''.join(field(1, field(1, row['id']) + field(2, row['definition']) + field(3, i)
                               + field(12, 2 if i == 0 else 1)) for i, row in enumerate(team)) + field(4, boss['squadType'])
        identifier = b''.join(field(i + 1, mission[k]) for i, k in enumerate(('campaign', 'map', 'node', 'difficulty', 'mission')))
        upgrade_bases = [row['base'] for row in sorted(candidates, key=lambda row: (row['eraLevel'], row['base'])) if row['owned']][:4]
        return dict(request=field(1, identifier) + field(4, squad) + field(7, 11), squad=squad,
                    identifier=identifier, mission=mission, status=public, eraId=public['eraId'],
                    ownedBases=[row['base'] for row in team if row['owned']], upgradeBases=upgrade_bases,
                    roster=[{k: row[k] for k in ('base', 'id', 'definition', 'eraLevel', 'owned')} for row in team],
                    closesAt=_seconds(window['reviewTime']), dayIndex=window['eraDayIndex'])
    except (ValueError, TypeError, KeyError, IndexError):
        return None
