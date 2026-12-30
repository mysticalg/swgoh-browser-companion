"""Read-only conversion of owned roster, War and fleet data to practice inputs."""
from dataclasses import replace
from decimal import Decimal
import math

import events
import fleet
import galactic_war_daily
from galactic_power import RARITIES
import journey_native_stats
import journey_state
import journey_stats
from practice_battle import Fighter, moves
from practice_ship_stats import ship_stats
from protocol import decode, field, first, text

STARS = {name:i for i, name in RARITIES.items()}


def _pool_state(state, stats):
    if not state:
        return None
    # A War can retain absolute HP without the maximum HP of the original
    # battle. Apply its retained fraction to today's pre-effect max in that
    # case (gear, level, mods or the original leader may have changed).
    resume = dict(state)
    for current, maximum, pct, stat in [('currentHealth','maxHealth','healthPercent','1'),
                                         ('currentProtection','maxProtection','protectionPercent','28')]:
        if resume.get(pct) is not None:
            value = Decimal(str(resume[pct]))
            if not value.is_finite() or not 0 <= value <= 100:
                raise ValueError('Invalid retained pool')
            # Fresh native states explicitly send current_health=0 with
            # no maximum and 100.0 percent. The percent is authoritative.
            if not resume.get(maximum):
                resume[current] = None
        if not resume.get(maximum):
            resume[maximum] = stats[stat]
        if not resume[maximum] and resume.get(current) is None:
            resume[current] = 0
    pools = journey_stats.initialize(dict(stats=stats), resume)
    if not pools['alive'] or pools.get('fled') or pools['turnPercent'] > 1000:
        raise ValueError('Unit cannot take a turn')
    for maximum, stat in (('maxHealth','1'), ('maxProtection','28')):
        stats[stat] = int(pools[maximum])
    cooldowns = {row['id']:row['cooldown'] for row in state['abilityStates']}
    if len(cooldowns) != len(state['abilityStates']) or any(n < 0 for n in cooldowns.values()):
        raise ValueError('Unresolved retained cooldown')
    pools['cooldowns'] = cooldowns
    pools['currentHealth'] = max(1, int(pools['currentHealth']))
    return pools


def _skills(rows):
    return {text(decode(r), 1):journey_state.signed32(first(decode(r), 2)) for r in rows}


def _fighter(definition, stats, level, abilities, role, state=None):
    base = definition.split(':')[0]
    if (not 1 <= level <= 85 or len(stats) != 62 or stats['1'] < 1 or stats['5'] <= 0
            or not all(math.isfinite(v) for v in stats.values())):
        raise ValueError('Incomplete fighter stats')
    return Fighter(base, fleet.NAMES.get(base, base), level, stats, abilities, events.UNITS[base]['type'],
                   role, _pool_state(state, stats))


def _owned(raw, by_base, role, state):
    row = decode(raw)
    base = text(row, 2).split(':')[0]
    rarity = first(row, 8)
    definition = base + ':' + RARITIES[rarity]
    if base in fleet.SHIPS:
        stats = ship_stats(row, by_base)
    else:
        inputs = journey_stats.owned_input(raw)
        stats = journey_native_stats.character(inputs, journey_stats.DATA)['stats']
    abilities = moves(definition, first(row, 19, 1), first(decode(first(row, 22, b'')), 1, 1),
                      rarity, _skills(row.get(16, [])), tuple(b.decode('utf8') for b in row.get(23, [])))
    return _fighter(definition, stats, first(row, 9), abilities, role, state)


def active_opponent(raw):
    """A previously defeated or withdrawn defender stays out of the next attempt."""
    state = journey_state.unit_state(first(decode(raw), 15, b''))
    if not state:
        return True
    if state.get('fled') or state.get('maxHealth') and state.get('currentHealth') == 0:
        return False
    pct = state.get('healthPercent')
    return pct is None or Decimal(pct) != 0


def opponent(raw):
    """Decode the current WarOpponent squad cell. Never fetch a player profile."""
    cell = journey_state.cell(raw)
    row = decode(first(decode(raw), 6, b''))
    definition = cell['definition'] or text(row, 13)
    base, stars = definition.split(':')
    rarity, gear, level = STARS[stars], cell['gear'] or 1, cell['level']
    table = journey_stats.DATA['unitData'][base]
    if (table['combatType'] != 1 or not level or any(row.get(tag) for tag in (17, 18, 22, 24))
            or first(row, 19) or first(row, 23) or (text(row, 13) and text(row, 13) != definition)):
        raise ValueError('Opponent uses unsupported overrides')
    if cell['battleStats']:
        actual = {str(s['id']):int(Decimal(s['value']) * journey_stats.SCALE) for s in cell['battleStats']}
        if actual != table['gearLvl'][str(gear)]['stats'] or len(actual) != len(cell['battleStats']):
            raise ValueError('Opponent progression differs from the local catalogue')
    relic = first(row, 15, 1)
    unit = dict(base=base, level=level, gear=gear, rarity=rarity, relic=relic,
                equipment=[text(decode(r), 1) for r in row.get(10, [])],
                mods=[journey_stats.mod_input(r) for r in row.get(12, [])])
    stats = journey_native_stats.character(unit, journey_stats.DATA)['stats']
    abilities = moves(definition, gear, relic, rarity, _skills(row.get(11, [])),
                      tuple(b.decode('utf8') for b in row.get(16, [])))
    return _fighter(definition, stats, level, abilities, cell['role'], cell['state'])


def _local_inventory(units):
    return {5:[b''.join(field(1, raw) for raw in units)]}


def _rank(fighter):
    hp = (fighter.retained or {}).get('currentHealth', fighter.stats['1'])
    shield = (fighter.retained or {}).get('currentProtection', fighter.stats['28'])
    offence = max(fighter.stats[str(m['stat'])] * m['factor'] for m in fighter.moves.values())
    return offence * fighter.stats['5'] * math.sqrt(hp + shield)


def lineups(initial, entry, squad_type, *, war_record=None, projected=()):
    """Select the normal squad plus a stat-ranked alternative under the same rules."""
    retained = {}
    if war_record is not None:
        initial = galactic_war_daily.living_roster(initial, galactic_war_daily._roster(war_record))
        retained = {text(decode(r), 1):journey_state.unit_state(r) for r in war_record.get(3, [])}
    units = list(decode(first(initial, 5, b'')).get(1, []))
    # Local copies only. Project free, currently affordable blueprint
    # activations at their recipe rarity and level one when no squad exists.
    for item in projected:
        units.append(field(1, 'practice-' + item['base']) + field(2, item['base'] + ':' + RARITIES[item['stars']])
                     + field(8, item['stars']) + field(9, 1))
    by_base = {text(decode(r), 2).split(':')[0]:decode(r) for r in units}
    if len(by_base) != len(units):
        raise ValueError('Ambiguous roster')
    roster = _local_inventory(units)
    squad = events.event_squad(roster, entry, squad_type)
    if not squad:
        return []
    pool = {}
    rules = entry.get('requirements', [])
    for raw in units:
        unit = decode(raw)
        base = text(unit, 2).split(':')[0]
        meta = events.UNITS.get(base, {})
        if meta.get('type') != entry['combat'] or not events.eligible_unit(unit, rules, meta.get('capital', False)):
            continue
        identity = text(unit, 1)
        if not identity or identity in pool:
            raise ValueError('Ambiguous unit identity')
        try:
            pool[identity] = _owned(raw, by_base, 1, retained.get(identity))
        except (ValueError, KeyError, IndexError, TypeError, ArithmeticError):
            continue

    def unpack(payload):
        cells = [decode(c) for c in decode(payload).get(1, [])]
        if not cells or any(text(c, 1) not in pool for c in cells):
            return []
        return [replace(pool[text(c, 1)], role=first(c, 12, 1)) for c in cells]

    baseline = unpack(squad)
    teams = [baseline] if baseline else []
    if entry.get('forcedSquad') or any(r.get('mandatoryRosterUnit') for r in rules):
        return teams
    ordered = sorted(pool.values(), key=_rank, reverse=True)
    if entry['combat'] == 2:
        capitals = [f for f in ordered if fleet.SHIPS[f.base].get('capital')]
        if not capitals:
            return teams
        fighters = [f for f in ordered if not fleet.SHIPS[f.base].get('capital')]
        chosen = {capitals[0].base, *(u.base for u in fighters)}
        chosen.update(b for b in by_base if b not in fleet.SHIPS)
    else:
        chosen = {f.base for f in ordered[:len(decode(squad).get(1, []))]}
    ranked = _local_inventory(raw for raw in units if text(decode(raw), 2).split(':')[0] in chosen)
    candidate = events.event_squad(ranked, entry, squad_type)
    if candidate:
        team = unpack(candidate)
        if team and entry['combat'] == 2:
            # Flexible slots only. Keep the selected capital and respect its
            # actual reserve allowance while choosing the strongest starters.
            team = [team[0]] + [replace(f, role=slot.role) for f, slot in zip(fighters, team[1:])]
        if team and (not baseline or {(f.base, f.role == 5) for f in team} != {(f.base, f.role == 5) for f in baseline}):
            teams.append(team)
    return teams
