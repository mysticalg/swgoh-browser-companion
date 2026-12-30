"""Smart Complete's local practice report. Pure reads of the held snapshot.

The report has its own result field and cache. It cannot start combat, record
a victory, consume energy, grant rewards or change the map's SIM eligibility.
"""
from collections import OrderedDict
import copy
from dataclasses import replace
import hashlib
from threading import Lock

import events
import fleet
import galactic_war_daily
import practice_battle
import practice_lineups
from protocol import decode, first
import war

STEPS = ('galacticWar', 'ships')
_cache = OrderedDict()
_lock = Lock()


def _summary(teams, enemies, **info):
    if not teams:
        return dict(info, mode='unavailable', reason='No eligible squad with complete practice stats.')
    # If no opponent was supplied, measure the alternatives against exactly
    # the normal squad, at full health. Never credit this as a mission result.
    benchmark = not enemies
    if benchmark:
        enemies = [replace(u, retained=None) for u in teams[0]]
    rows = practice_battle.compare(teams, enemies)
    return dict(info, mode='benchmark' if benchmark else 'opponent',
                opponents=[u.name for u in enemies], comparisons=rows,
                retained=rows[0]['retained'], reserves=rows[0]['reserves'])


def _galactic(initial, profile):
    quotes = war.war_quotes(initial, profile['serverTime'])
    if len(quotes) != 1:
        return
    q = quotes[0]
    if (not q['known'] or q['invalid'] or q['complete'] or q['simUnlocked']
            or not q['nextBattle'] or q['claimableChests']):
        return
    current = galactic_war_daily._war(initial, q['id'])
    nodes = [decode(raw) for raw in current.get(2, []) if first(decode(raw), 3, 1) == 3]
    if len(nodes) != 1 or len(nodes[0].get(6, [])) > 1:
        return
    teams = practice_lineups.lineups(initial, dict(combat=1, requirements=[]), 8, war_record=current)
    # Only the opponent on this exact unlocked node is trusted. No polling
    # other accounts or looking up earlier maps by a reusable node number.
    opp = decode(first(nodes[0], 6, b''))
    if len(opp.get(4, [])) > 1:
        return
    cells = decode(first(opp, 4, b'')).get(1, [])
    opponents = []
    if 1 <= len(cells) <= 5:
        try:
            opponents = [practice_lineups.opponent(r) for r in cells if practice_lineups.active_opponent(r)]
            if not opponents or len({f.base for f in opponents}) != len(opponents):
                return
        except (ValueError, KeyError, TypeError, IndexError, ArithmeticError):
            opponents = []
    return _summary(teams, opponents, step='galacticWar', label=f"Galactic War · battle {q['nextBattle']}",
                    nextBattle=q['nextBattle'], opponentsSupplied=len(cells))


def _ships(initial, profile):
    if profile.get('level', 0) < 60:
        return
    target = fleet.first_clear_target(initial)
    if not target:
        return
    label = ('Fleet Training' if target['training'] else 'Fleet Battles') + ' · ' + target['label']
    entry = events.ENTRY.get(target['key'])
    if not entry:
        return dict(step='ships', label=label, mode='unavailable', reason='Missing squad rules.')
    teams = practice_lineups.lineups(initial, entry, 4)
    ready = []
    if not teams and entry.get('combat') == 2:
        ready = [u for u in fleet.ready(initial, profile) if not u['costs']]
        if ready:
            teams = practice_lineups.lineups(initial, entry, 4, projected=ready)
    result = _summary(teams, None, step='ships', label=label)
    if not teams:
        blockers = events.squad_shortfalls(initial, entry)
        if blockers:
            result['reason'] = blockers[0]
    if ready and teams:
        result['projected'] = [u['name'] for u in ready if u['name'] in result['comparisons'][0]['lineup']]
    return result


def _key(initial, profile, step):
    digest = hashlib.sha256()
    for tag in ((5, 35) if step == 'galacticWar' else (5, 62)):
        digest.update(bytes([tag]))
        for raw in initial.get(tag, []):
            digest.update(len(raw).to_bytes(4, 'little'))
            digest.update(raw)
    return step, profile.get('level'), digest.digest()


def forecasts(initial, profile, steps=STEPS):
    """Bounded, copy-safe cache. Never retain raw accounts or unit IDs."""
    results = []
    for step, tag, build, title in [('galacticWar', 35, _galactic, 'Galactic War'), ('ships', 62, _ships, 'Fleet')]:
        if step not in steps or not initial.get(tag) or not initial.get(5):
            continue
        try:
            key = _key(initial, profile, step)
            with _lock:
                cached = key in _cache
                row = _cache.get(key)
            if not cached:
                row = build(initial, profile)
                with _lock:
                    _cache[key] = row
                    if len(_cache) > 32:
                        _cache.popitem(last=False)
            if row:
                results.append(copy.deepcopy(row))
        except Exception:
            # A damaged practice input must not interrupt Smart's independent
            # tasks, turn a verified account read into a failure, or expose IDs.
            results.append(dict(step=step, label=title, mode='unavailable',
                                reason='The current battle data could not be simulated.'))
    return results
