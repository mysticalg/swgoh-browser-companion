"""Ship inputs for local practice only. No account calls or writes.

Uses the existing stat catalogue and the MIT swgoh-utils/swgoh-stat-calc
reference (revision in DATA['sources'], see third_party/swgoh-stat-calc.LICENSE).
These are pre-combat estimates. The crewless factors are empirical.
"""
import math

from journey_state import signed32
from journey_stats import DATA, SCALE, UnsupportedStats
from protocol import decode, first, text


def _rating(table, key):
    return DATA['crTables'][table][str(key)]


def _skills(unit):
    for raw in unit.get(16, []):
        skill = decode(raw)
        yield text(skill, 1), _rating('abilityLevelCR', signed32(first(skill, 2)) + 2)


def _pilot_rating(unit):
    level, gear = first(unit, 9), first(unit, 19, 1)
    result = (_rating('unitLevelCR', level) + _rating('crewRarityCR', first(unit, 8))
              + _rating('gearLevelCR', gear) + sum(value for _, value in _skills(unit)))
    if unit.get(18):
        result += _rating('gearPieceCR', gear) * len(unit[18])
    for raw in unit.get(21, []):
        mod = decode(raw)
        result += _rating('modRarityLevelCR', text(mod, 2)[1])[str(first(mod, 4))]
    relic = first(decode(first(unit, 22, b'')), 1, 1)
    if relic > 2:
        result += _rating('relicTierCR', relic) + level * _rating('relicTierLevelFactor', relic)
    return result


def ship_stats(unit, owned):
    """Use only this account's actual pilots, keyed by base definition."""
    base = text(unit, 2).split(':')[0]
    row = DATA['unitData'][base]
    level, rarity = first(unit, 9), first(unit, 8)
    if row['combatType'] != 2 or not 1 <= level <= 85 or not 1 <= rarity <= 7:
        raise UnsupportedStats('Missing ship progression')
    crew = row['crew']
    if crew:
        if not all(pilot in owned for pilot in crew):
            raise UnsupportedStats('Missing pilot')
        rating = sum(_pilot_rating(owned[pilot]) for pilot in crew)
    else:
        rating = math.floor(_rating('crewRarityCR', rarity) + 3.5 * _rating('unitLevelCR', level)
                            + sum((.696 if skill.startswith('hardware') else 2.46) * value
                                  for skill, value in _skills(unit)))
    factor = rating * _rating('shipRarityFactor', rarity)
    stats = {str(i): row['stats'].get(str(i), 0) / SCALE for i in range(1, 63)}
    growth = row['growthModifiers'][str(rarity)]
    for key in ('2', '3', '4'):
        stats[key] += growth[key] * level // SCALE
    strength, agility, tactics = (stats[key] for key in ('2', '3', '4'))
    for key, value in {'1': strength * 18, '6': stats[str(row['primaryStat'])] * 1.4,
                       '7': tactics * 2.4, '8': strength * .14 + agility * .07,
                       '9': tactics * .1, '14': agility * .4}.items():
        stats[key] = math.floor(stats[key] + value)
    for key, value in row['crewStats'].items():
        scale = SCALE if int(key) < 16 or key == '28' else 1
        stats[key] += math.floor(value * factor / scale) * scale / SCALE
    # CombatRuntime applies its own base critical multiplier and evasion.
    return stats
