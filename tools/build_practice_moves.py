"""Build the small direct-hit practice index from the existing local catalogue.

Avoid loading the complete effect graph for every Smart Complete worker.
Only stat-based, enemy-facing hits with unqualified targets are represented.
Buffs, passives, conditional hits and other modules stay out of the estimate.
"""
import gzip
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'helper'))
import journey_combat
import journey_turns


def hit(effect):
    if effect.get('type') != 1 or effect.get('damageType') not in (2, 3):
        return None
    params = set(effect.get('param', []))
    if len(params & {'ATTACK_DAMAGE', 'ABILITY_POWER'}) != 1:
        return None
    if params - {'ATTACK_DAMAGE', 'ABILITY_POWER', 'NO_COUNTER_ATTACK', 'NO_HEALTH_STEAL', 'NO_KILL'}:
        return None
    if (effect.get('triggerCondition') or effect.get('contextMultiplierDecimal')
            or int(effect.get('additiveAmountDecimal', 0)) or effect.get('chance') != 100
            or not 0 < effect.get('multiplierAmountDecimal', 0) <= 100000):
        return None
    targets = effect.get('target', [])
    if len(targets) != 1:
        return None
    t = targets[0]
    if (t.get('unitSelect') not in (1, 2) or t.get('battleSide') != 3
            or any(t.get(k) for k in ('category', 'requiredCategory', 'activeEffectTagCriteria',
                                      'requiredActiveEffectTagCriteria', 'forceAlignment', 'unitClass',
                                      'statValue', 'excludeSelectedTarget', 'id'))):
        return None
    return dict(stat=6 if 'ATTACK_DAMAGE' in params else 7, damage=effect['damageType'],
                apply=effect.get('applyType', 1), factor=effect['multiplierAmountDecimal'],
                area=t['unitSelect'] == 1, noSteal='NO_HEALTH_STEAL' in params,
                noKill='NO_KILL' in params)


def build(data):
    units = {}
    attacks = {}
    for definition, meta in data['unit'].items():
        refs = []
        mapped = {data['skill'][r['id']]['abilityReference']: r['id']
                  for r in meta['skillReferences'] if r['id'] in data['skill']}
        for ref in meta['abilityReferences']:
            key = ref['id']
            if ref['kind'] not in ('basic', 'special') or key not in data['ability']:
                continue
            if key not in attacks:
                ability = data['ability'][key]
                values = []
                for tier, row in enumerate(ability.get('tier') or [ability]):
                    candidates = [hit(data['effect'].get(x['id'], {})) for x in row.get('effectReference', [])]
                    move = next((v for v in candidates if v), None)
                    if move:
                        cooldown, kind = journey_turns.cooldown_definition(ability, tier if ability.get('tier') else -1)
                        move = dict(move, cooldown=cooldown) if kind == 1 else None
                    values.append(move)
                attacks[key] = values
            if any(attacks[key]):
                refs.append([mapped.get(key), ref])
        if refs:
            units[definition] = refs
    return dict(version=data['version'], units=units, attacks={k:v for k,v in attacks.items() if any(v)})


if __name__ == '__main__':
    result = build(journey_combat.catalogue())
    target = ROOT/'helper'/'practice-moves.json.gz'
    target.write_bytes(gzip.compress(json.dumps(result, sort_keys=True, separators=(',', ':')).encode(), mtime=0))
    print(len(result['units']), 'definitions,', len(result['attacks']), 'attacks,', target.stat().st_size, 'bytes')
