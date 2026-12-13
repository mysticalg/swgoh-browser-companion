"""Read-only pinned UnitDef -> prefab export. No game/session imports or I/O."""
import argparse
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHARD = '0.41.1u2jN6QwBRbOQ6pG9gTnhpg_ZFUcTlojRiCT6tJj6d2c8w_0000003000000000'
SHA = '74acc1c9cbaf5a3310dae415282b5f4faf43a115bdd1debf7ba3bb2fcc5a12f8'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def export(path, root=ROOT):
    raw = Path(path).read_bytes()
    if digest(raw) != SHA or Path(path).name != SHARD:
        raise ValueError('Exact reviewed native GameData shard required')
    spec = importlib.util.spec_from_file_location('hangar_native_wire', root / 'manual-battle/native-encounters/extractor.py')
    wire = importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
    schema_bytes = (root / 'helper/battle-wire-schema.json.gz').read_bytes()
    schema = json.loads(gzip.decompress(schema_bytes))['messages']
    required = {'id': (1, 'string'), 'unit_prefab': (2, 'string'), 'rarity': (11, 'Rarity'),
                'combat_type': (19, 'CombatType'), 'base_id': (26, 'string'),
                'category_id': (34, 'string'), 'crew': (67, 'CrewMember')}
    actual = {r['name']: (r['tag'], r['type']) for r in schema['UnitDef']}
    if any(actual.get(k) != value for k, value in required.items()):
        raise ValueError('Native UnitDef schema drift')
    if not any(r['name'] == 'unit_id' and r['tag'] == 1 for r in schema['CrewMember']):
        raise ValueError('Native crew schema drift')
    names_bytes = (root / 'assets/roster/catalogue.json').read_bytes()
    names = json.loads(names_bytes)['units']
    grouped = {};seen = set()
    for index, record in enumerate(wire.values(raw, 1, 2)):
        fields = {}
        for tag, kind, value, _ in wire.wire(record):
            fields.setdefault(tag, []).append((kind, value))

        def one(tag, kind, optional=False):
            rows = fields.get(tag, [])
            if optional and not rows:
                return None
            if len(rows) != 1 or rows[0][0] != kind:
                raise ValueError('Ambiguous native UnitDef field')
            return rows[0][1]

        kind = one(19, 0, True)
        if kind not in (1, 2):
            continue
        base = one(26, 2).decode();identity = one(1, 2).decode();prefab = one(2, 2).decode()
        rarity = one(11, 0)
        if not base or not prefab or identity in seen or not 0 <= rarity <= 7:
            raise ValueError('Ambiguous UnitDef identity/rarity')
        seen.add(identity)
        categories = [v.decode() for k, v in fields.get(34, []) if k == 2]
        crew = [wire.text(v, 1) for k, v in fields.get(67, []) if k == 2]
        if len(categories) != len(fields.get(34, [])) or len(crew) != len(fields.get(67, [])):
            raise ValueError('Wrong native repeated field wire kind')
        grouped.setdefault(base, []).append(dict(definitionId=identity, rarity=rarity,
            unitPrefab=prefab, type=kind, categories=categories, crew=crew,
            recordSha256=digest(record), wirePath=f'1[{index}]'))
    definitions = {}
    for base, variants in sorted(grouped.items()):
        first = variants[0]
        for variant in variants:
            if any(variant[k] != first[k] for k in ('unitPrefab', 'type', 'crew')):
                raise ValueError('Rarity variants disagree on native prefab/type/crew')
            if first['type'] == 2 and variant['categories'] != first['categories']:
                raise ValueError('Ship rarity category disagreement')
        common = [c for c in first['categories'] if all(c in v['categories'] for v in variants)]
        definitions[base] = dict(id=base, type=first['type'], unitPrefab=first['unitPrefab'],
            name=names.get(base, {}).get('name', base), categories=common, crew=first['crew'],
            variants=sorted(variants, key=lambda row: row['definitionId']))
    return dict(schema='primary-native-ship-definitions/v1', verified=True, sourceSha256=SHA,
        sources=[dict(path='installed GameData/' + SHARD, sha256=SHA, bytes=len(raw)),
            dict(path='helper/battle-wire-schema.json.gz', sha256=digest(schema_bytes)),
            dict(path='assets/roster/catalogue.json', sha256=digest(names_bytes), role='names only; no prefab join')],
        counts=dict(definitions=len(definitions), characters=sum(d['type'] == 1 for d in definitions.values()),
            ships=sum(d['type'] == 2 for d in definitions.values())), byId=definitions)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(os.environ['LOCALAPPDATA']) / 'Temp/Electronic Arts/SWGoH/GameData' / SHARD)
    parser.add_argument('--output', type=Path, default=ROOT / 'assets/ship-hangar-primary-definitions.json')
    args = parser.parse_args()
    allowed = (ROOT / 'assets/ship-hangar-primary-definitions.json').resolve()
    if args.output.resolve() != allowed:
        raise SystemExit('Output restricted to owned definition asset')
    result = export(args.source)
    args.output.write_text(json.dumps(result, separators=(',', ':')), encoding='utf-8')
    print(json.dumps(result['counts']))
