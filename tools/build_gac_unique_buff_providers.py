"""Build a narrow native rare-buff provider catalogue; no account/game access."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

CLASSIFICATIONS = frozenset(('special_buff', 'countable_special_buff'))
SELECTIONS = (
    ('ADMIRALACKBAR', 'specialability_admiralackbar02', 'specialskill_ADMIRALACKBAR02'),
    ('VADER', 'specialability_vader03', 'specialskill_VADER03'),
)


def primary_effects(ability, effects, tier):
    """Only directly referenced friendly/self rare buffs, never guessed chains."""
    row = ability if tier == 0 else ability['tier'][tier - 1]
    result = []
    for reference in row.get('effectReference', []):
        effect = effects[reference['id']]
        tags = sorted({tag['tag'] for tag in effect.get('descriptiveTag', []) if not tag.get('exclude')})
        if not CLASSIFICATIONS.intersection(tags):
            continue
        if reference.get('contextIndex') or effect.get('type') not in (8, 9):
            raise ValueError('Conditional or unsupported rare-buff primary effect: ' + effect['id'])
        if 'FORCE_DEBUFF' in effect.get('param', []) or not ('buff' in tags or 'FORCE_BUFF' in effect.get('param', [])):
            raise ValueError('Rare-buff effect is not positively classified as a buff: ' + effect['id'])
        targets = effect.get('target', [])
        if not targets or any(target.get('battleSide') != 2 or target.get('unitSelect') not in (1, 4)
                              or target.get('category') or target.get('requiredCategory')
                              or target.get('activeEffectTagCriteria') or target.get('requiredActiveEffectTagCriteria')
                              for target in targets):
            raise ValueError('Rare-buff target is not an unconditional friendly/self selector: ' + effect['id'])
        if any(param in ('SOURCE_OVERRIDE_CREATOR', 'STAT_OVERRIDE_CREATOR', 'CONTEXTUAL_SKIP',
                         'CONTEXTUAL_EXECUTE', 'CONTEXTUAL_FILTER') for param in effect.get('param', [])):
            raise ValueError('Unsupported ownership/context gate: ' + effect['id'])
        result.append(dict(id=effect['id'], tags=tags, type=effect['type'], params=effect.get('param', []),
                           targets=targets, persistentLocKey=effect.get('persistentLocKey'),
                           triggerConditions=effect.get('triggerCondition', []),
                           expirationConditions=effect.get('expirationCondition', [])))
    if not result:
        raise ValueError('No primary rare-buff provider at native tier ' + str(tier))
    return result


def build(source, owner_catalogue):
    tables, provenance, versions = {}, {}, set()
    for name in ('ability', 'effect', 'skill'):
        raw = (source / (name + '.json')).read_bytes()
        table = json.loads(raw)
        versions.add(table['version'])
        provenance[name + '.json'] = hashlib.sha256(raw).hexdigest()
        tables[name] = {row['id']: row for row in table['data']}
    if len(versions) != 1 or not next(iter(versions)).startswith('0.41.1:'):
        raise ValueError('Native provider sources must share the pinned 0.41.1 version')
    raw = owner_catalogue.read_bytes()
    owners = json.loads(gzip.decompress(raw))
    provenance['quest-combat-catalogue.json.gz'] = hashlib.sha256(raw).hexdigest()
    owner_rows = [row for rows in owners['abilities'].values() for row in rows]
    providers = []
    for unit, ability_id, skill_id in SELECTIONS:
        ability, skill = tables['ability'][ability_id], tables['skill'][skill_id]
        if not any(row.get('unit') == unit and row.get('ability') == ability_id and row.get('skill') == skill_id
                   for row in owner_rows) or skill.get('abilityReference') != ability_id:
            raise ValueError('Native ability/skill ownership does not match: ' + ability_id)
        if ability.get('abilityType') != 7 or len(ability.get('tier', [])) != len(skill.get('tier', [])):
            raise ValueError('Selected active special ability has an unsupported native tier layout')
        tiers = []
        for tier in range(len(ability.get('tier', [])) + 1):
            effects = primary_effects(ability, tables['effect'], tier)
            tiers.append(dict(tier=tier, effects=effects,
                              tags=sorted({tag for effect in effects for tag in effect['tags']})))
        providers.append(dict(unit=unit, ability=ability_id, skill=skill_id, kind='special',
                              supportedTiers=[row['tier'] for row in tiers],
                              tags=sorted({tag for row in tiers for tag in row['tags']}),
                              classifications=sorted({tag for row in tiers for tag in row['tags']} & CLASSIFICATIONS),
                              abilityTriggerConditions=ability.get('triggerCondition', []),
                              tierEvidence=tiers))
    return dict(schema=1, version=next(iter(versions)), sourceSha256=provenance,
                classificationTags=sorted(CLASSIFICATIONS), providers=providers,
                qualification='Native rare-buff provider classification only. This does not establish the server Unique Buffs achievement criterion, an executed ability, a battle outcome or saved quest progress.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    repo = Path(__file__).resolve().parents[1]
    parser.add_argument('--owner-catalogue', type=Path, default=repo / 'helper/quest-combat-catalogue.json.gz')
    parser.add_argument('--output', type=Path, default=repo / 'helper/gac-unique-buff-providers.json.gz')
    args = parser.parse_args()
    data = build(args.source, args.owner_catalogue)
    raw = json.dumps(data, sort_keys=True, separators=(',', ':')).encode()
    args.output.write_bytes(gzip.compress(raw, mtime=0))
    print(json.dumps(dict(providers=len(data['providers']), version=data['version'], bytes=args.output.stat().st_size)))


if __name__ == '__main__':
    main()
