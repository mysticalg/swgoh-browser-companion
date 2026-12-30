"""Bounded offline lineup comparisons using the Journey combat components.

No session, RPC, finish payload, progress flag or reward code belongs here.
This runner models direct hits, not full ability graphs, leaders or passives.
"""
from dataclasses import dataclass
import gzip
import json
from pathlib import Path

import journey_ability_unlocks as unlocks
import journey_clock as clock
import journey_combat as combat
import journey_damage as damage
import journey_evasion as evasion
import journey_rng
import journey_turns as turns

MOVES = json.loads(gzip.decompress(Path(__file__).with_name('practice-moves.json.gz').read_bytes()))
# Same sample parameters as the offline Journey damage tests. Practice uses
# repeatable trial seeds, never a claim to reproduce server or client RNG.
CRIT = dict(rating_mod=2400., level_min=0., level_max=.15, per_level=.01, base_chance=.1)
TRIALS = 8
MAX_TURNS = 250


@dataclass(frozen=True)
class Fighter:
    base: str
    name: str
    level: int
    stats: dict
    moves: dict
    combat_type: int = 1
    role: int = 1
    retained: dict | None = None

    def spawn(self, identity, side):
        state = self.retained or {}
        return combat.CombatUnit(
            id=identity, side=side, level=self.level, stats=self.stats, combat_type=self.combat_type,
            squad_role=self.role, deployed=self.role != 5,
            health=int(state.get('currentHealth', self.stats['1'])),
            protection=int(state.get('currentProtection', self.stats['28'])),
            speed_fill=state.get('turnPercent', 0) * 10,
            cooldowns={key:state.get('cooldowns', {}).get(key, 0) for key in self.moves},
            abilities=self.moves)


def moves(definition, gear, relic, rarity, skills, purchased=()):
    """Use the existing unlock gate and only the held tier's direct-hit part."""
    if MOVES['version'] != journey_rng.DATA_VERSION:
        raise ValueError('Practice data version mismatch')
    state = unlocks.UnitUnlockState(gear - 1, relic - 1, unlocks.rarity_from_protocol(rarity), skills, purchased)
    result = {}
    for skill, ref in MOVES['units'].get(definition, ()):
        if not unlocks.is_unlocked(unlocks.AbilityReference.from_protocol(ref), state, mapped_skill_id=skill):
            continue
        tiers = MOVES['attacks'][ref['id']]
        tier = skills.get(skill, 0)
        if 0 <= tier < len(tiers) and tiers[tier]:
            result[ref['id']] = tiers[tier]
    # Roster practice already has a 100% physical basic. Keep it available
    # for units whose basic only has conditional or non-damage modules.
    if not any(not m['cooldown'] for m in result.values()):
        result['practice-basic'] = dict(stat=6, damage=2, apply=2, factor=10000, area=False,
                                        cooldown=0, noKill=False, noSteal=False)
    return result


def _strike(runtime, rng, actor, target, key, move):
    hit = not evasion.evasion_decision(actor, target, move['apply'], rng, allied=False,
        bypass_category=False, alive=target.alive, stunned=False, fled=target.fled, constants=evasion.BUILD_0411)
    critical = hit and damage.critical_roll(damage.unit_critical_chance(actor, target, move['damage'], CRIT),
                                           rng.next_int(100))
    params = ['ATTACK_DAMAGE' if move['stat'] == 6 else 'ABILITY_POWER', 'NO_COUNTER_ATTACK']
    if move['noSteal']:
        params.append('NO_HEALTH_STEAL')
    if move['noKill']:
        params.append('NO_KILL')
    effect = dict(id=key, damageType=move['damage'], param=params, multiplierAmountDecimal=move['factor'])
    tape = combat.DecisionTape([dict(effect=key, target=target.id, hit=hit, critical=critical)])
    runtime._damage(effect, actor, target, tape)


def _threat(unit):
    return unit.stat(5) * max(unit.stat(m['stat']) * m['factor'] for m in unit.abilities.values())


def trial(allies, opponents, seed, *, max_turns=MAX_TURNS):
    """Run one isolated practice fight. Capital ships support the deployed line."""
    rng = journey_rng.JavaRandom(seed)
    sides = [[f.spawn(f'{side}{i}', side) for i, f in enumerate(team)]
             for side, team in [('player', allies), ('opponent', opponents)]]
    units = sides[0] + sides[1]
    if any(not any(u.squad_role not in (3, 5) for u in team) for team in sides):
        raise ValueError('Each side needs an active fighter')
    runtime = combat.CombatRuntime(units, data={'effect': {}})
    threats = {u.id:_threat(u) for u in units}
    totals = [sum(u.health + u.protection for u in team if u.squad_role != 3) for team in sides]
    opening = None
    reserves = 0
    fallback = 0
    for turn in range(max_turns + 1):
        active = [[u for u in team if u.alive and u.deployed and u.squad_role != 3] for team in sides]
        if not all(active) or turn == max_turns:
            remaining = [sum(u.health + u.protection for u in team if u.squad_role != 3)
                         for team in sides]
            return dict(outcome='draw' if all(active) else 'loss' if not active[0] else 'win',
                        turns=turn, survivors=len(active[0]), opening=opening,
                        remaining=remaining[0]/totals[0], enemyRemaining=remaining[1]/totals[1],
                        reserveCalls=reserves, practiceHits=fallback)
        selected = clock.choose_next(units, next_int=rng.next_int)
        clock.advance(units, selected)
        actor = runtime.units[selected['unit']]
        actor.speed_fill = actor.speed_overflow = 0
        own = int(actor.side == 'opponent')
        foes = active[1 - own]
        for key, move in actor.abilities.items():
            actor.cooldowns[key] = turns.cooldown(actor.cooldowns[key], move['cooldown'], decrement=True)
        if actor.squad_role == 3 and len(active[own]) < 3:
            reserve = next((u for u in sides[own] if u.alive and not u.deployed), None)
            if reserve:
                reserve.deployed = True
                reserves += 1
                continue
        available = [(key, m) for key, m in actor.abilities.items() if not actor.cooldowns[key]]
        key, move = max(available, key=lambda pair: actor.stat(pair[1]['stat']) * pair[1]['factor']
                        * (len(foes) if pair[1]['area'] else 1))
        target = min(foes, key=lambda u: (u.health + u.protection, -threats[u.id]))
        targets = foes if move['area'] else [target]
        if not own and opening is None:
            opening = 'All opponents' if move['area'] else opponents[sides[1].index(target)].name
        for victim in targets:
            _strike(runtime, rng, actor, victim, key, move)
        fallback += int(key == 'practice-basic')
        actor.cooldowns[key] = move['cooldown']


def compare(teams, opponents, *, trials=TRIALS):
    """Compare a few valid lineups against the same opponent and trial seeds."""
    rows = []
    for team in teams:
        runs = [trial(team, opponents, 41 + i * 7919) for i in range(trials)]
        openings = [r['opening'] for r in runs if r['opening']]
        rows.append(dict(lineup=[f.name for f in team], trials=trials,
                         reserves=[f.name for f in team if f.role == 5],
                         retained=sum(f.retained is not None for f in team),
                         wins=sum(r['outcome']=='win' for r in runs), draws=sum(r['outcome']=='draw' for r in runs),
                         turns=round(sum(r['turns'] for r in runs)/trials, 1),
                         standing=round(sum(r['survivors'] for r in runs)/trials, 1),
                         balance=round(100*sum(r['remaining'] - r['enemyRemaining'] for r in runs)/trials, 1),
                         firstTarget=max(openings, key=openings.count) if openings else None,
                         practiceHits=sum(r['practiceHits'] for r in runs),
                         reserveCalls=sum(r['reserveCalls'] for r in runs)))
    return sorted(rows, key=lambda row:(row['wins'], row['draws'], row['balance'], row['standing']), reverse=True)
