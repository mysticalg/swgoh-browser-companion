"""Compile per-provider/tier common native grant tags; no account/game access."""
import argparse
import gzip
import hashlib
import json
from collections import deque
from pathlib import Path

COUNTERS = ('featcounter_shield_buff', 'featcounter_retribution')


def explicit_references(row):
    found = []
    for field in ('effectReference', 'effectDefinition', 'summonEffect', 'infiniteCycleEffect'):
        for value in row.get(field, []):
            identity = value.get('id') if isinstance(value, dict) else value
            if isinstance(identity, str) and identity and identity not in found:
                found.append(identity)
    return found


def references(row, effects):
    """Include all possible referenced branches; never infer an executed branch."""
    found = [identity for identity in explicit_references(row) if identity in effects]
    # Some native effect modules name another effect in a parameter rather than
    # effectReference. Following every exact effect-ID parameter is conservative.
    for identity in row.get('param', []):
        if isinstance(identity, str) and identity in effects and identity not in found:
            found.append(identity)
    return found


def analyse_tier(ability, effects, counter, tier):
    root = ability if tier == 0 else ability['tier'][tier - 1]
    roots = references(root, effects)
    queue = deque((identity, [ability['id'], identity]) for identity in roots)
    seen, grants = set(), []
    unresolved = {identity for identity in explicit_references(root) if identity not in effects}
    while queue:
        identity, path = queue.popleft()
        if identity in seen:
            continue
        seen.add(identity)
        row = effects[identity]
        unresolved.update(identity for identity in explicit_references(row) if identity not in effects)
        tags = {tag['tag'] for tag in row.get('descriptiveTag', []) if not tag.get('exclude')}
        if counter in tags:
            grants.append(dict(id=identity, type=row.get('type'), tags=sorted(tags), sourcePath=path,
                               params=row.get('param', []), targets=row.get('target', []),
                               triggerConditions=row.get('triggerCondition', []),
                               expirationConditions=row.get('expirationCondition', [])))
        queue.extend((child, path + [child]) for child in references(row, effects) if child not in seen)
    common = set.intersection(*(set(row['tags']) for row in grants)) if grants and not unresolved else set()
    return dict(tier=tier, commonTags=sorted(common), rootEffects=roots,
                reachableEffects=len(seen), unresolvedReferences=sorted(unresolved),
                grants=sorted(grants, key=lambda row: row['id']))


def build(source, helper):
    tables, hashes, versions = {}, {}, set()
    for name in ('ability', 'effect', 'skill'):
        raw = (source / (name + '.json')).read_bytes()
        data = json.loads(raw)
        versions.add(data['version'])
        hashes[name + '.json'] = hashlib.sha256(raw).hexdigest()
        tables[name] = {row['id']: row for row in data['data']}
    if len(versions) != 1 or not next(iter(versions)).startswith('0.41.1:'):
        raise ValueError('Native counter sources must share the pinned 0.41.1 version')
    compiled = {}
    for name in ('quest-combat-catalogue.json.gz', 'questcombat-effect-abilities.json.gz'):
        raw = (helper / name).read_bytes()
        hashes[name] = hashlib.sha256(raw).hexdigest()
        compiled[name] = json.loads(gzip.decompress(raw))
    owners = {}
    for rows in compiled['quest-combat-catalogue.json.gz']['abilities'].values():
        for row in rows:
            if row.get('skill'):
                owners.setdefault((row['unit'], row['ability']), set()).add(row['skill'])
    providers = {}
    for counter in COUNTERS:
        result = []
        identities = set()
        for row in sorted(compiled['questcombat-effect-abilities.json.gz'][counter],
                          key=lambda row: (row['unit'], row['ability'], row['kind'])):
            identity = (row['unit'], row['ability'])
            if identity in identities:
                raise ValueError('Duplicate compiled provider: ' + str(identity))
            identities.add(identity)
            ability = tables['ability'].get(row['ability'])
            if ability is None:
                raise ValueError('Compiled provider has no native ability: ' + row['ability'])
            skills = owners.get(identity, set())
            skill_id = next(iter(skills)) if len(skills) == 1 else None
            skill = tables['skill'].get(skill_id)
            bound = bool(skill and skill.get('abilityReference') == row['ability']
                         and len(skill.get('tier', [])) == len(ability.get('tier', [])))
            tiers = [analyse_tier(ability, tables['effect'], counter, tier)
                     for tier in range(len(ability.get('tier', [])) + 1)]
            result.append(dict(row, counter=counter, skill=skill_id if bound else None,
                               supportedTiers=[tier['tier'] for tier in tiers if counter in tier['commonTags']] if bound else [],
                               admissionReason=None if bound else 'No exact pinned native player-skill ownership/tier layout for this ability',
                               abilityTriggerConditions=ability.get('triggerCondition', []), tierEvidence=tiers))
        providers[counter] = result
    return dict(schema=1, version=next(iter(versions)), sourceSha256=hashes, providers=providers,
                qualification='Common co-reported tags conditional on an execution contributing the requested native counter. This proves neither branch execution nor target counts, battle outcome, server achievement aggregation or saved quest progress. Frozen-roster availability, active ability kind and context/role admission remain caller-owned.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    repo = Path(__file__).resolve().parents[1]
    parser.add_argument('--helper', type=Path, default=repo / 'helper')
    parser.add_argument('--output', type=Path, default=repo / 'helper/gac-buff-counter-tags.json.gz')
    args = parser.parse_args()
    data = build(args.source, args.helper)
    args.output.write_bytes(gzip.compress(json.dumps(data, sort_keys=True, separators=(',', ':')).encode(), mtime=0))
    print(json.dumps(dict(version=data['version'], providers={key: len(rows) for key, rows in data['providers'].items()},
                          blocked=sum(not row['supportedTiers'] for rows in data['providers'].values() for row in rows),
                          bytes=args.output.stat().st_size)))


if __name__ == '__main__':
    main()
