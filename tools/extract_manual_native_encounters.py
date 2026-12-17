"""Bounded, read-only local investigation/import. Never imports helper runtime.

Default --check is reproducible from the committed safe static archive.
--scan-installed reads all four static GameData shards serially and the exact
native metadata declarations, then audits referenced UnityFS cache bundles.
--capture accepts only the stripped offline contract documented in the handoff.
"""
import argparse
import base64
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'manual-battle/native-encounters'))
from extractor import (MAX_BYTES, read_bounded, wire, values, text, sha, record,
                       native_metadata, scope, mission_records, scan_squad_shapes,
                       definition_projection, capture_projection, canonical)
from unity_cache import audit_bundle, audit_serialized_file

OUT = ROOT / 'assets/manual-battle/native-encounters'
SHARDS = ('00000000001FFFFF', '0000003000000000', '0004000FFFE00000', '001BFFC000000000')
# Inventory these tables, but do not inspect multiplayer content.
MULTIPLAYER = {26, 27, 36, 37, 45, 49, 60, 61, 62, 2004, 2005, 2006, 2007}
SINGLE_PLAYER_CAMPAIGNS = {'C00', 'C01L', 'C01D', 'C01H', 'C01MB', 'C01SP', 'EVENTS', 'SHIP_EVENTS', 'ERA'}


def generate(archive):
    prior = scope()
    if archive['schema'] != 1 or archive['priorCatalogueCanonicalSha256'] != sha(canonical(prior).encode()):
        raise ValueError('Prior scope fingerprint differs')
    if len(archive['shards']) != 4 or len({s['version'] for s in archive['shards']}) != 1:
        raise ValueError('Expected four version-matched static shards')
    wanted = {m['id'] for m in prior['missions']}
    campaigns = [r for r in archive['records'] if r['kind'] == 'campaign']
    if len(campaigns) != 1:
        raise ValueError('Ambiguous static campaign source')
    source = campaigns[0]
    chunk = base64.b64decode(source['record']['wireBase64'], validate=True)
    indices = source.get('campaignIndices')
    if not isinstance(indices, list) or len(indices) != 3 or any(type(i) is not int or not 0 <= i < 16 for i in indices) or indices != sorted(set(indices)):
        raise ValueError('Ambiguous original campaign index mapping')
    if len(values(chunk, 4001, 2)) != len(indices):
        raise ValueError('Campaign source/index count mismatch')
    if sha(chunk) != source['record']['sha256'] or len(chunk) != source['record']['bytes']:
        raise ValueError('Static campaign record hash differs')
    missions = mission_records(chunk, wanted, source['record']['source'], source['campaignIndices'])
    if set(missions) != wanted:
        raise ValueError('Missing/ambiguous exact mission paths')
    definitions = []
    seen = set()
    for r in archive['records']:
        raw = base64.b64decode(r['record']['wireBase64'], validate=True)
        if sha(raw) != r['record']['sha256'] or len(raw) != r['record']['bytes']:
            raise ValueError('Static dependency record integrity mismatch')
        if r['kind'] != 'unit':
            continue
        identity = text(raw, 1)
        if identity != r['id'] or identity in seen:
            raise ValueError('Ambiguous exact static unit definition')
        seen.add(identity)
        projected = definition_projection(raw)
        projected['recordSha256'] = sha(raw)
        projected['wirePath'] = r['record']['wirePath']
        projected['use'] = 'Preview definition dependency only; no inferred wave membership, level or count'
        definitions.append(projected)
    for previous in prior['missions']:
        current = missions[previous['id']]
        if [e['id'] for e in current['encounters']] != [e['id'] for e in previous['waves']]:
            raise ValueError('Prior encounter identity/order mismatch')
        if current['missionSha256'] != previous['provenance']['missionSha256']:
            raise ValueError('Prior native mission bytes differ')
        current['previewDefinitionReferences'] = [p['definitionId'] for p in previous['enemyPreviews']]
        current['unresolvedPreviewDefinitions'] = sorted(set(current['previewDefinitionReferences']) - seen)
    result = {'schema': 1, 'version': archive['shards'][0]['version'], 'nativePlayable': False,
              'provenance': {'archiveSha256': sha(canonical(archive).encode()), 'sources': archive['shards']},
              'scope': 'Existing 27 nodes only. Static metadata and dependencies; zero recovered runtime enemy squads.',
              'missions': [missions[k] for k in sorted(missions)],
              'previewDefinitionDependencies': sorted(definitions, key=lambda d: d['id']),
              'requiredNextInput': 'Existing mission-bound BattleData.4[].1.1[] SquadCell records and matching BattleData.11[] UnitDef records; no previews as substitutes.'}
    result['catalogueSha256'] = sha(canonical(result).encode())
    return result


def static_extract(cache, metadata_path, unity_cache):
    prior = scope()
    paths = []
    version = None
    for suffix in SHARDS:
        matches = sorted(cache.glob('0.41.1*_' + suffix))
        if len(matches) != 1 or matches[0].resolve().parent != cache.resolve():
            raise ValueError('Expected one explicit static shard per segment')
        current = matches[0].name.rsplit('_', 1)[0]
        if version is not None and current != version:
            raise ValueError('Static shard versions differ')
        version = current
        paths.append(matches[0])
    if len(list(cache.iterdir())) != 4:
        raise ValueError('GameData inventory changed; review additional shards explicitly')
    needed_units = {p['definitionId'] for m in prior['missions'] for p in m['enemyPreviews']}
    unit_raw = read_bounded(paths[1])
    known_units = set()
    unit_records = []
    ability_ids, skill_ids, progression_ids = set(), set(), set()
    for index, raw in enumerate(values(unit_raw, 1, 2)):
        identity = text(raw, 1)
        if identity in known_units:
            raise ValueError('Duplicate static unit definition ID')
        known_units.add(identity)
        if identity not in needed_units:
            continue
        unit_records.append({'kind': 'unit', 'id': identity, 'record': record(raw, paths[1].name, f'1[{index}]')})
        projected = definition_projection(raw)
        ability_ids.update(r['id'] for r in projected['abilityReferences'])
        skill_ids.update(r['id'] for r in projected['skillReferences'])
        if projected['statProgressionId']:
            progression_ids.add(projected['statProgressionId'])
    del unit_raw
    definition_count = len(unit_records)
    archive = {'schema': 1, 'priorCatalogueCanonicalSha256': sha(canonical(prior).encode()), 'shards': [], 'records': unit_records}
    audit = {'schema': 1, 'structuralScan': [], 'unityBundles': [], 'missingUnityBundles': [],
             'scanCaveat': 'Squad-shaped messages are candidates only. Static forced PLAYER squads are not enemy wave assignments. Byte-marker scans cannot prove absence of every Unity object encoding.'}
    found = {'ability': set(), 'skill': set(), 'statProgression': set()}
    campaign_source = None
    environment_records = {}
    all_candidates = []
    for path in paths:
        raw = read_bounded(path)
        parsed = wire(raw)
        distribution = {}
        for tag, _, _, _ in parsed:
            distribution[str(tag)] = distribution.get(str(tag), 0) + 1
        archive['shards'].append({'path': 'installed GameData/' + path.name, 'version': version,
                                  'sha256': sha(raw), 'bytes': len(raw), 'rootFieldCounts': distribution})
        # Structural search visits every non-multiplayer table, serially; this
        # does not mistake a positive match for an enemy or a mission binding.
        candidates = []
        root_counts = {}
        skipped_campaigns = []
        budget = [1500000]
        for tag, kind, value, _ in parsed:
            index = root_counts.get(tag, 0); root_counts[tag] = index + 1
            if tag in MULTIPLAYER or kind != 2:
                continue
            if tag == 4001 and text(value, 1) not in SINGLE_PLAYER_CAMPAIGNS:
                skipped_campaigns.append({'index': index, 'id': text(value, 1)})
                continue
            candidates.extend(scan_squad_shapes(value, known_units, f'/{tag}[{index}]', budget))
        if len(candidates) > 50000:
            raise ValueError('Unexpectedly large candidate set')
        all_candidates.append(candidates)
        counts = {}
        for candidate in candidates:
            tag = candidate['wirePath'].split('/')[1].split('[')[0]
            counts[tag] = counts.get(tag, 0) + 1
        audit['structuralScan'].append({'source': path.name, 'sourceSha256': sha(raw), 'candidateCellCount': len(candidates),
                                        'candidatesByRootTag': counts, 'sampleCells': candidates[:8],
                                        'skippedNonSinglePlayerCampaigns': skipped_campaigns,
                                        'messageVisits': 1500000 - budget[0],
                                        'excludedRootTags': sorted(set(int(k) for k in distribution) & MULTIPLAYER)})
        print(json.dumps({'scannedShard': path.name.rsplit('_', 1)[1], 'structuralCandidateCells': len(candidates)}), flush=True)
        for table, kind, wanted in [(20, 'ability', ability_ids), (14, 'skill', skill_ids), (9, 'statProgression', progression_ids)]:
            for index, data in enumerate(values(raw, table, 2)):
                identity = text(data, 1)
                if identity in wanted:
                    if identity in found[kind]:
                        raise ValueError('Ambiguous native dependency identity')
                    found[kind].add(identity)
                    archive['records'].append({'kind': kind, 'id': identity, 'record': record(data, path.name, f'{table}[{index}]')})
        if values(raw, 4001, 2):
            # Retain only the three selected campaigns. Their original root
            # indices are retained separately for exact source wire provenance.
            chosen = [(index, encoded) for index, (tag, kind, value, encoded) in enumerate(
                row for row in parsed if row[0] == 4001) if text(value, 1) in {'C01L', 'C01D', 'C01H'}]
            campaign_source = b''.join(encoded for _, encoded in chosen)
            archive['records'].append({'kind': 'campaign', 'id': 'campaign-root-table',
                                      'campaignIndices': [index for index, _ in chosen],
                                      'record': record(campaign_source, path.name, '4001[*]')})
        for index, data in enumerate(values(raw, 38, 2)):
            environment_records[text(data, 1)] = (data, path.name, index)
        del raw, parsed
    audit['nativeMetadata'] = native_metadata(read_bounded(metadata_path))
    schema_raw = read_bounded(ROOT / 'helper/battle-wire-schema.json.gz')
    schema = json.loads(gzip.decompress(schema_raw))
    audit['runtimeSchemaSource'] = {'path': 'helper/battle-wire-schema.json.gz', 'sha256': sha(schema_raw), 'build': schema['build']}
    audited_types = audit['nativeMetadata']['types']
    audit['runtimeSchema'] = {name: fields for name, fields in schema['messages'].items() if name in audited_types or name in {'StatDef', 'Stat', 'Skill', 'MissionGrantedAbility'}}
    audit['missingStaticDependencies'] = {kind: sorted(needed - found[kind]) for kind, needed in [('ability', ability_ids), ('skill', skill_ids), ('statProgression', progression_ids)]}
    audit['dependencyResolution'] = {'installedUnitDefinitions': len(known_units),
        'installedPveUnitDefinitions': sum(identity.startswith('PVE_') for identity in known_units),
        'blockedByMissingPreviewDefinitions': not bool(definition_count),
        'caveat': 'Empty missing-reference lists do not establish ability/stat readiness: references cannot be resolved without the exact PVE UnitDef records.'}
    audit['definitionCoverage'] = {'previewReferences': len(needed_units), 'foundExactStaticDefinitions': definition_count,
                                   'missingExactStaticDefinitions': sorted(needed_units - known_units)}
    catalogue = generate(archive)
    prefixes = tuple('/' + mission['wirePath'] + '/' for mission in catalogue['missions'])
    for summary, candidates in zip(audit['structuralScan'], all_candidates):
        summary['supportedMissionCandidateCells'] = [row for row in candidates if row['wirePath'].startswith(prefixes)]
    prefabs = set()
    collections = set()
    for mission in catalogue['missions']:
        for encounter in mission['encounters']:
            if encounter['environmentCollectionId']:
                collections.add(encounter['environmentCollectionId'])
            for rec in encounter['environmentRecords']:
                prefabs.add(text(base64.b64decode(rec['wireBase64']), 1))
    audit['environmentCollections'] = []
    for identity in sorted(collections):
        if identity not in environment_records:
            raise ValueError('Missing referenced environment collection')
        data, source, index = environment_records[identity]
        for environment in values(data, 2, 2):
            prefabs.add(text(environment, 1))
        audit['environmentCollections'].append({'id': identity, 'record': record(data, source, f'38[{index}]')})
    names = {p.split('.', 1)[1] for p in prefabs if p.startswith('env.')}
    names.update(p['prefab'].split('.', 1)[1] for m in prior['missions'] for p in m['enemyPreviews'] if p['prefab'].startswith('unit.'))
    names.update({'campaign_camera_rig', 'campaignui_missionsview', 'missiondetailsui_view'})
    if len(names) > 128:
        raise ValueError('Referenced asset-name count exceeds audit bound')
    for name in sorted(names):
        if '/' in name or '\\' in name or '..' in name:
            raise ValueError('Invalid referenced cache asset name')
        files = sorted((unity_cache / name).glob('*/__data'))
        if not files:
            audit['missingUnityBundles'].append(name)
        if len(files) > 8:
            raise ValueError('Cache revision count exceeds bound')
        for path in files:
            if not path.resolve().is_relative_to(unity_cache.resolve()):
                raise ValueError('Cache asset escaped root')
            audit['unityBundles'].append(audit_bundle(path, path.relative_to(unity_cache).as_posix()))
            if len(audit['unityBundles']) > 256:
                raise ValueError('Referenced bundle revision count exceeds audit bound')
    installed_data = metadata_path.parent.parent.parent
    audit['installedSerializedAssets'] = [audit_serialized_file(installed_data / name, 'SWGoH_Data/' + name)
                                          for name in ('resources.assets', 'level2')]
    # Safe local capture discovery: names/types only in this isolated checkout;
    # no cookies, preferences, account snapshots or helper HTTP endpoints read.
    candidates = []
    for directory in (ROOT / 'work', ROOT / 'tests/fixtures'):
        for path in directory.rglob('*'):
            if path.is_file() and any(word in path.name.lower() for word in ('capture', 'packet', 'battledata', 'battle-data')) and path.suffix in {'.json', '.bin', '.dat'}:
                candidates.append(path.relative_to(ROOT).as_posix())
    audit['localCaptureDiscovery'] = {'scope': ['isolated checkout work/', 'isolated checkout tests/fixtures/'],
                                      'candidatePaths': sorted(candidates), 'payloadsRead': 0,
                                      'caveat': 'No claim about primary helper in-memory caches; no helper process, HTTP endpoint or other checkout was accessed.'}
    audit['helperEvidence'] = [{'path': name, 'sha256': sha(read_bounded(ROOT / name))} for name in
                              ('helper/journey_state.py', 'helper/quest_battle_inputs.py', 'helper/campaigns.py')]
    audit['helperDefinitionSearch'] = []
    for name, key in [('ability-catalogue', 'unit'), ('stat-catalogue', 'unitData'), ('quest-combat-catalogue', 'units')]:
        compressed = read_bounded(ROOT / 'helper' / (name + '.json.gz'))
        data = json.loads(gzip.decompress(compressed))
        units = data[key]
        ids = set(units) if isinstance(units, dict) else {u['id'] for u in units}
        audit['helperDefinitionSearch'].append({'path': 'helper/' + name + '.json.gz', 'sha256': sha(compressed),
            'version': data.get('version'), 'unitIds': len(ids), 'pveUnitIds': sum(u.startswith('PVE_') for u in ids),
            'exactPreviewDefinitionMatches': sorted(ids & needed_units),
            'versionPolicy': 'Separately fingerprinted; never combined as current installed UnitDef evidence.'})
    audit['httpCacheDiscovery'] = []
    for namespace in ('Heroes', 'SWGoH'):
        path = Path.home() / 'AppData/LocalLow/Electronic Arts' / namespace / 'HTTPCache'
        audit['httpCacheDiscovery'].append({'namespace': namespace, 'exists': path.is_dir(),
            'files': sum(p.is_file() for p in path.rglob('*')) if path.is_dir() else 0, 'contentsRead': False})
    audit['runtimeEnemySquadsRecovered'] = 0
    return archive, audit


def allowed_output(path):
    resolved = path.resolve()
    if not any(resolved.is_relative_to(root.resolve()) for root in (OUT, ROOT / 'work/manual-native-encounters')):
        raise ValueError('Output must remain in the owned native-encounters asset/work namespace')
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--scan-installed', action='store_true')
    p.add_argument('--cache', type=Path, default=Path.home() / 'AppData/Local/Temp/Electronic Arts/SWGoH/GameData')
    p.add_argument('--metadata', type=Path, default=Path('C:/Program Files/EA Games/SWGoH/SWGoH_Data/il2cpp_data/Metadata/global-metadata.dat'))
    p.add_argument('--unity-cache', type=Path, default=Path.home() / 'AppData/LocalLow/Unity/Electronic Arts_SWGoH')
    p.add_argument('--capture', type=Path)
    p.add_argument('--output', type=Path)
    p.add_argument('--check', action='store_true')
    args = p.parse_args()
    if args.capture:
        if args.scan_installed or args.check or args.output is None:
            raise ValueError('Capture projection needs --output and excludes scan/check')
        data = capture_projection(json.loads(read_bounded(args.capture)), scope())
        output = allowed_output(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(canonical(data), encoding='utf8')
        print(json.dumps({'missionId': data['missionId'], 'kind': data['kind'], 'encounters': len(data['encounters']), 'nativePlayable': False}))
        return
    if args.output:
        raise ValueError('--output is for capture projections only')
    if args.scan_installed:
        if args.check:
            raise ValueError('Choose either a fresh serial scan or archive-only check')
        archive, audit = static_extract(args.cache, args.metadata, args.unity_cache)
        outputs = {'static-records.json': archive, 'investigation.json': audit, 'catalogue.json': generate(archive)}
    else:
        archive = json.loads(read_bounded(OUT / 'static-records.json'))
        outputs = {'catalogue.json': generate(archive)}
    for name, data in outputs.items():
        output = OUT / name
        content = canonical(data)
        if args.check:
            if output.read_text(encoding='utf8') != content:
                raise ValueError('Stale native encounter output: ' + name)
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(content, encoding='utf8')
    print(json.dumps({'missions': 27, 'runtimeEnemySquadsRecovered': 0, 'nativePlayable': False, 'archiveCheck': args.check}))


if __name__ == '__main__':
    main()
