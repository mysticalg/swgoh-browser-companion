"""Qualify one narrow Coliseum input set against neutral native cache proof.

Run once before constructing an attempt, never once per effect or turn. This
does not alias data versions, execute combat, access accounts, or admit another
party. The live metadata version AND segmented content version are required.
"""
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import asdict, is_dataclass
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path
import struct


class UnsupportedQualification(ValueError):
    pass


def _require(condition, reason):
    if not condition:
        raise UnsupportedQualification(reason)


def _digest(value):
    try:
        encoded = json.dumps(value, sort_keys=True, separators=(',', ':'),
                             ensure_ascii=True, allow_nan=False).encode()
    except (TypeError, ValueError, OverflowError) as error:
        raise UnsupportedQualification('Noncanonical Coliseum data input') from error
    return hashlib.sha256(encoded).hexdigest()


@lru_cache(maxsize=6)
def _load(name):
    with gzip.open(Path(__file__).with_name(name), 'rt', encoding='utf8') as source:
        return json.load(source)


def catalogue():
    """Return independent public proof metadata; no account identity is stored."""
    return deepcopy(_load('coliseum-combat-qualification.json.gz'))


def _current_revision(base,node,metadata_version):
    if metadata_version is None:return base
    extension=_load('coliseum-'+node.lower()+'-current-qualification.json.gz')
    if metadata_version==extension['metadataVersion']:
        shared=_load('coliseum-pirateatst-qualification.json.gz')
        _require(extension['schema']==1 and extension['boss']==node
            and extension['baseProofSha256']==_digest(base)
            and extension['sharedProofSha256']==_digest(shared)
            and extension['compiledVersion']==base['compiledVersion']
            and extension['metadataVersion']==shared['metadataVersion']
            and extension['overchargeCatalogueSha256']==shared['overchargeCatalogueSha256']
            and extension['segments']==shared['segments']
            and extension['sharedSourceQualification']==shared['sharedSourceQualification']
            and all(shared['sharedSourceQualification'].get(key) is True for key in
                ('eraFullExact','loanedUnitFullExact','ownedMoroffFullExact','skillFullExact',
                 'loanRecipeThresholdsExact','statConstructionExact','deltaTablesExact','targetingExact','queryEnumsExact'))
            and all(set(extension['comparisons'][kind])==set(base['compiledChecks'][kind])
                for kind in ('ability','effect','skill')),
            'Current '+node+' source comparison is incomplete or differs from its shared inputs')
        result=dict(base)
        for key in ('metadataVersion','segments','targetingChecks','targetingSources','deltaTables',
                    'missionInputs','dailyActionCaps','requiredPolicyAbilityIds','compiledChecks'):
            result[key]=extension[key]
        result['currentEffects']=extension['effectOverrides'];result['currentSources']=extension['segments']
        result['overchargeCatalogueSha256']=extension['overchargeCatalogueSha256']
        return result
    return base


def _source_boss_proof(node,metadata_version=None):
    base = _load('coliseum-combat-qualification.json.gz')
    if node == 'DRYAX':
        return _current_revision(base,node,metadata_version)
    _require(node in ('TERENTATEK','PIRATEATST'), 'The current boss has no narrow native qualification')
    extension = _load('coliseum-' + node.lower() + '-qualification.json.gz')
    _require(extension['schema'] == 1 and extension['boss'] == node
             and extension['baseProofSha256'] == _digest(base)
             and extension['compiledVersion'] == base['compiledVersion']
             and (node == 'PIRATEATST' or extension['metadataVersion'] == base['metadataVersion']),
             'The current boss proof differs from its qualified shared inputs')
    result = dict(base)
    for name in ('compiledChecks', 'missionInputs', 'dailyActionCaps', 'requiredPolicyAbilityIds'):
        result[name] = extension[name]
    if node == 'PIRATEATST':
        # This source revision is independently compared, not a version alias.
        shared = extension.get('sharedSourceQualification', {})
        _require(all(shared.get(key) is True for key in ('eraFullExact','loanedUnitFullExact',
            'ownedMoroffFullExact','skillFullExact','loanRecipeThresholdsExact','statConstructionExact','deltaTablesExact',
            'targetingExact','queryEnumsExact')), 'Pirate shared native inputs are unqualified')
        for name in ('metadataVersion','segments','targetingChecks','targetingSources','deltaTables'):
            result[name] = extension[name]
        result['playableMissions'] = extension['playableMissions']
        result['enemyDefinitions'] = extension['enemyDefinitions']
        result['overchargeCatalogueSha256'] = extension['overchargeCatalogueSha256']
    result['currentEffects'] = extension['effectOverrides']
    result['currentSources'] = extension['segments']
    return _current_revision(result,node,metadata_version) if node=='TERENTATEK' else result


def _continuity_boss_proof(node,metadata_version=None):
    if metadata_version is None:return _source_boss_proof(node)
    extension=_load('coliseum-current-source-continuity.json.gz')
    if metadata_version!=extension.get('metadataVersion'):return _source_boss_proof(node,metadata_version)
    shared=_load('coliseum-pirateatst-qualification.json.gz')
    prior=_source_boss_proof(node,extension.get('priorMetadataVersion'))
    checked=extension.get('bosses',{}).get(node,{})
    tables=extension.get('sourceTables',{})
    expected_tables={str(k) for k in (2,3,8,9,10,14,19,20,33,35,56,63,4023,4024,4025,4026)}
    segment=extension.get('segment');segments=extension.get('segments',{})
    _require(extension.get('schema')==1 and extension.get('priorMetadataVersion')==prior['metadataVersion']
        and extension.get('priorSharedProofSha256')==_digest(shared)
        and checked.get('priorProofSha256')==_digest(prior)
        and segment in prior['segments'] and set(segments)=={segment}
        and set(tables)==expected_tables
        and all(row.get('equal') is True and type(row.get('rows')) is int and row['rows']>0
            and type(row.get('sha256')) is str and len(row['sha256'])==64 for row in tables.values())
        and segments[segment].get('sourceGameplaySha256')==_digest(dict(tables=tables,bosses=extension['bosses']))
        and len(segments[segment].get('sources',[]))==len(shared['segments'][segment]['sources']),
        'Current Coliseum source continuity differs from its independently compared inputs')
    comparisons=checked.get('comparisons',{})
    _require(set(comparisons)=={'units','gear','effects'}
        and set(comparisons['units'])==set(prior['compiledChecks']['unit'])|set(prior['loanedChecks']['units'])
        and set(comparisons['gear'])==set(prior['statChecks']['gearData'])
        and set(comparisons['effects'])==set(prior['compiledChecks']['effect'])
        and set(checked.get('fullMissions',{}))==set(prior['missionInputs'])-({'DIFF12'} if node in ('TERENTATEK','PIRATEATST') else set()),
        'Current Coliseum consumed-definition comparison is incomplete')
    result=dict(prior,metadataVersion=metadata_version,segments=deepcopy(segments),currentSources=deepcopy(segments))
    result['sourceContinuity']=dict(priorProofSha256=checked['priorProofSha256'],sourceTables=deepcopy(tables))
    return result


def _boss_proof(node,metadata_version=None):
    prior=_continuity_boss_proof(node,metadata_version)
    if node!='DRYAX':return prior
    extension=_load('coliseum-dryax-tier5-qualification.json.gz')
    if metadata_version not in (None,extension['metadataVersion']):return prior
    expected=extension['baseProofSha256'] if metadata_version is None else extension['currentProofSha256']
    _require(extension['schema']==1 and extension['boss']=='DRYAX'
        and extension['compiledVersion']==prior['compiledVersion'] and _digest(prior)==expected
        and set(extension['missionInputs'])=={f'DIFF{tier:02d}' for tier in range(5,12)}
        and set(extension['fullMissions'])==set(extension['missionInputs'])
        and extension['graphAudit']['issues']==0
        and set(extension['enemyDefinitions'])=={'PVE_DRYAX:COLISEUM_A_NORMAL_T5_T8','PVE_DRYAX:COLISEUM_B_NORMAL_T5_T8'},
        'Dryax tier-5 source proof differs from its qualified base')
    result=deepcopy(prior)
    result['missionInputs'].update(extension['missionInputs'])
    result['dailyActionCaps'].update(extension['dailyActionCaps'])
    for kind,checks in extension['compiledChecks'].items():
        for identity,digest in checks.items():
            previous=result['compiledChecks'][kind].get(identity)
            _require(previous is None or previous==digest,'Dryax tier-5 shared graph input changed: '+identity)
            result['compiledChecks'][kind][identity]=digest
    if metadata_version is not None:
        for identity,row in extension['currentEffects'].items():
            result.setdefault('currentEffects',{})[identity]=row
            result['compiledChecks']['effect'][identity]=row['currentSha256']
        for source in result.get('currentSources',{}).values():
            source['sourceGameplaySha256']=_digest(dict(base=source['sourceGameplaySha256'],dryaxTier5=_digest(extension)))
    result['tier5EnemyDefinitions']=deepcopy(extension['enemyDefinitions'])
    return result


def boss_catalogue(node,metadata_version=None):
    """Independent narrow proof; this never asserts executable battle support."""
    return deepcopy(_boss_proof(node,metadata_version))


def qualified_missions(node):
    """Exact source mission rows keyed by DIFFxx for this qualified boss."""
    return deepcopy(_boss_proof(node)['missionInputs'])


def playable_missions(node):
    """Source-qualified missions within the current constructor's boss scope.

    Current native Campaign4001 ERA/COLISEUM/NORMALDIFF/TERENTATEK
    DIFF12 advertises PVE_TERENTATEK:COLISEUM_ENDLESS. DIFF01..11
    advertise COLISEUM_NORMAL. The ENDLESS definition has no constructor
    admission; retaining its static data proof must not consume an entry.
    """
    result = qualified_missions(node)
    if node in ('TERENTATEK','PIRATEATST'):
        result.pop('DIFF12', None)
    return result


def _current_binding(proof, node, metadata_version, segment):
    return dict(schema=1, boss=node, metadataVersion=metadata_version,
        segmentedContentVersion=segment,
        effects={identity: row['currentSha256'] for identity, row in proof.get('currentEffects', {}).items()})


def current_data(data, mission, *, metadata_version, segmented_content_version):
    """Execute exact current boss overrides on a copy, never the global data.

    A source-proven gameplay tag change receives an actual definition override,
    not a hash exception. Both metadata and segment must match before applying
    it. The receipt binds the actual current rows used by qualification/runtime.
    """
    node = mission.get('node') if isinstance(mission, Mapping) else None
    proof = _boss_proof(node,metadata_version)
    _require(metadata_version == proof['metadataVersion']
             and segmented_content_version in proof['segments']
             and mission.get('campaign') == 'ERA' and mission.get('map') == 'COLISEUM'
             and type(mission.get('difficulty')) is int and mission['difficulty'] == 4
             and mission.get('mission') in proof['missionInputs'],
             'Current Coliseum override metadata, segment or mission is unqualified')
    _require(isinstance(data, Mapping) and data.get('version') == proof['compiledVersion'],
             'Current Coliseum override decoder version is unqualified')
    expected = _current_binding(proof, node, metadata_version, segmented_content_version)
    prior = data.get('coliseumCurrentData')
    if not proof.get('currentEffects'):
        _require(prior is None or proof.get('currentSources') and prior==expected, 'Another boss current-data binding cannot be reused')
        return dict(data,coliseumCurrentData=expected) if proof.get('currentSources') else data
    _require(prior is None or prior == expected, 'Current Coliseum override binding changed')
    effects = data.get('effect')
    _require(isinstance(effects, Mapping), 'Current Coliseum effect input is unavailable')
    for identity, row in proof['currentEffects'].items():
        wanted = row['currentSha256'] if prior is not None else row['compiledSha256']
        _require(_digest(effects.get(identity)) == wanted,
                 'Current Coliseum override base or executed definition changed: ' + identity)
        _require(_digest(row['currentDefinition']) == row['currentSha256'],
                 'Qualified current effect payload changed: ' + identity)
    if prior is not None:
        return data
    result = dict(data, effect=dict(effects), coliseumCurrentData=expected)
    for identity, row in proof['currentEffects'].items():
        result['effect'][identity] = deepcopy(row['currentDefinition'])
    return result


def owned_prefab(definition_id, data):
    """Exact native Moroff prefab omitted by the compact ability projection.

    Full native UnitDefs for all six compiled rarities were compared with the
    pinned full unit catalogue. This projects an input only; live metadata and
    segmented content must still pass qualify() for the constructed attempt.
    """
    proof = _load('coliseum-combat-qualification.json.gz')
    _require(type(definition_id) is str and definition_id in proof['ownedMetadata'],
             'The owned prefab has no native unit-definition qualification')
    _require(isinstance(data, Mapping) and data.get('version') == proof['compiledVersion']
             and isinstance(data.get('unit'), Mapping),
             'Owned prefab combat catalogue version is unqualified')
    row = proof['ownedMetadata'][definition_id]
    _require(_digest(data['unit'].get(definition_id)) == row['compiledUnitSha256'],
             'Owned prefab compact unit definition changed')
    return row['prefab']


def delta_table(identity, *, metadata_version, segmented_content_version, node='DRYAX'):
    """Exact native Int_Float_TableDO values; settings enablement is external."""
    proof = _boss_proof(node,metadata_version)
    _require(type(metadata_version) is str and metadata_version == proof['metadataVersion']
             and type(segmented_content_version) is str
             and segmented_content_version in proof['segments'],
             'Delta table metadata or segmented content version is unqualified')
    _require(type(identity) is str and identity in proof['deltaTables'],
             'Delta table ID has no native source qualification')
    result = {}
    for row in proof['deltaTables'][identity]['rows']:
        _require(type(row['key']) is int and row['key'] not in result
                 and struct.pack('<f', row['f32']).hex() == row['f32LittleEndianHex'],
                 'Qualified native delta table representation changed')
        result[row['key']] = struct.unpack('<f', bytes.fromhex(row['f32LittleEndianHex']))[0]
    return result


def _ability(identity, value, proof):
    # The sole current-cache drift is two exact display keys on a disabled
    # Moroff special. No other text or gameplay change receives an exception.
    exceptions = [row for row in proof['explicitTextOnlyDifferences']
                  if row['ability'] == identity]
    if not exceptions:
        return value, False
    value = deepcopy(value)
    changed = False
    for row in exceptions:
        try:
            tier = value['tier'][row['tier']]
            actual = tier[row['field']]
        except (KeyError, IndexError, TypeError) as error:
            raise UnsupportedQualification('Qualified ability text structure changed') from error
        _require(actual in (row['pinned'], row['native']),
                 'Qualified ability display key differs from both audited sources')
        changed |= actual != row['pinned']
        tier[row['field']] = row['pinned']
    return value, changed


def _check_rows(actual, expected, label, *, proof=None):
    _require(isinstance(actual, Mapping), label + ' catalogue is unavailable')
    changed = False
    for kind, rows in expected.items():
        source = actual.get(kind)
        _require(isinstance(source, Mapping), label + ' ' + kind + ' inputs are unavailable')
        for identity, expected_digest in rows.items():
            _require(identity in source, label + ' ' + kind + ' is absent: ' + identity)
            value = source[identity]
            if proof is not None and kind == 'ability':
                value, text_changed = _ability(identity, value, proof)
                changed |= text_changed
            _require(_digest(value) == expected_digest,
                     label + ' ' + kind + ' changed: ' + identity)
    return changed


def _same(actual, expected):
    # Campaign JSON represents long durations as strings while the native
    # protobuf decoder yields integers. Booleans remain strictly typed.
    if type(expected) is bool:
        return type(actual) is bool and actual == expected
    if type(expected) is int:
        return type(actual) is int and actual == expected or type(actual) is str and actual == str(expected)
    if isinstance(expected, dict):
        return (isinstance(actual, Mapping) and set(actual) == set(expected)
                and all(_same(actual[key], value) for key, value in expected.items()))
    if isinstance(expected, list):
        return (type(actual) is list and len(actual) == len(expected)
                and all(_same(a, b) for a, b in zip(actual, expected)))
    return type(actual) is type(expected) and actual == expected


def _party(party, proof):
    _require(type(party) in (list, tuple) and len(party) == 5,
             'The exact qualified five-unit Coliseum party is required')
    expected_loans = set(proof['party']['loanedDefinitions'])
    found_loans, found_owned, slots = set(), [], set()
    for cell in party:
        _require(isinstance(cell, Mapping), 'Qualified party cell is unavailable')
        definition, role, slot = cell.get('definition'), cell.get('role'), cell.get('slot')
        _require(type(definition) is str, 'Qualified party definition is unavailable')
        _require(type(slot) is int and slot in range(5) and slot not in slots,
                 'Qualified party creation slots are ambiguous')
        slots.add(slot)
        if definition in expected_loans:
            _require(type(role) is int and role == 1 and definition not in found_loans,
                     'Qualified loaned units must be distinct nonleader actors')
            found_loans.add(definition)
        else:
            _require(definition in proof['compiledChecks']['unit']
                     and definition.startswith('MOROFF:')
                     and type(role) is int and role == 2 and slot == 0,
                     'Only owned Moroff in the leader slot is qualified')
            found_owned.append(definition)
    _require(found_loans == expected_loans and len(found_owned) == 1,
             'The party differs from the qualified Moroff and four loans')
    return found_owned[0]


def _configuration(configuration, mission, source, compiled_version, node='DRYAX'):
    if is_dataclass(configuration) and not isinstance(configuration, type):
        configuration = asdict(configuration)
    _require(isinstance(configuration, Mapping),
             'An actual constructed Coliseum configuration is required')
    encounter = source['encounters'][0]
    expected = dict(version=compiled_version, battle_type=11, campaign='ERA',
                    map='COLISEUM', difficulty=4, node=node, mission=mission,
                    encounter_id=encounter['encounterId'],
                    allow_chance_mechanics=encounter['allowChanceMechanics'],
                    max_deployed_squad_size=encounter['maxDeployedSquadSize'],
                    encounter_duration_limit=encounter['encounterDurationLimit'],
                    auto_battle_enabled=source['autoBattleEnabled'],
                    battle_duration_limit=source['battleDurationLimit'])
    _require(all(key in configuration and _same(configuration[key], value)
                 for key, value in expected.items()),
             'Constructed configuration differs from the qualified mission')
    _require(type(configuration.get('reduce_coliseum_random')) is bool
             and type(configuration.get('player_tactic')) is int
             and configuration['player_tactic'] in range(5)
             and type(configuration.get('player_weight_set_id')) is str
             and bool(configuration['player_weight_set_id'])
             and type(configuration.get('opponent_node_chance')) is int
             and configuration['opponent_node_chance'] == (100 if configuration['reduce_coliseum_random'] else 70),
             'Constructed configuration lacks resolved native targeting settings')


def _targeting(configuration, proof, segment, *, targeting_data, query_data, query_map):
    """Bind used native35 criteria/native19 weights and fixed query enums.

    Current cached rows were compared with every external preferred-target
    reference across all29 qualified abilities/all ranks. Inline criteria are
    already covered by the complete630 effect payload hashes. The62 named
    queries were independently rebuilt from the pinned current IL2CPP metadata
    UnitStatEnum/Protos.UnitStat constants; they are not segmented GameData.
    """
    if targeting_data is None:
        from journey_targeting_data import catalogue
        targeting_data = catalogue()
    if query_data is None or query_map is None:
        # Validate the same already loaded objects used by CombatRuntime,
        # rather than a second disk copy that could conceal module-map drift.
        import journey_combat
        if query_data is None:
            query_data = journey_combat.STAT_QUERY_DATA
        if query_map is None:
            query_map = journey_combat.QUERY_STATS
    _require(isinstance(targeting_data, Mapping)
             and targeting_data.get('version') == proof['compiledVersion'],
             'Loaded native targeting catalogue version is unqualified')
    values = asdict(configuration) if is_dataclass(configuration) else configuration
    weight_id = values.get('player_weight_set_id')
    checks = proof['targetingChecks']
    _require(type(weight_id) is str and weight_id in checks['targetingSet'],
             'Resolved native player targeting weight set has no current source qualification')
    _check_rows(targeting_data, checks, 'Targeting')
    query = proof['queryChecks']
    _require(isinstance(query_data, Mapping) and _digest(query_data) == query['catalogueSha256'],
             'Native stat-query enum catalogue changed')
    _require(isinstance(query_map, Mapping) and _digest(query_map) == query['runtimeMapSha256'],
             'Loaded native stat-query name mapping changed')
    return dict(weightSet=weight_id, externalRuleIds=sorted(checks['battleTargetingRule']),
        sourceSha256=proof['targetingSources'][segment]['inputSha256'],
        queryCatalogueSha256=query['catalogueSha256'],
        nativeQueryMetadataSha256=query['metadataSha256'])


def qualify(data, mission, *, metadata_version, segmented_content_version,
            configuration, party, loaned_data=None, stat_data=None,
            era_data=None, schedule_data=None, mission_data=None,
            daily_action_cap=None, targeting_data=None, query_data=None, query_map=None):
    """Validate loaded inputs once; return a narrow input qualification receipt.

    ``mission_data`` is the exact public projection returned in sourceMission;
    ``daily_action_cap`` is the full public DailyActionCap row. When retained
    source rows are available, pass them to detect disagreement. Absent source
    rows use the version/segment-bound neutral records, never guessed settings.
    The configuration owner must still bind actual global/account overrides.
    """
    node = mission.get('node') if isinstance(mission, Mapping) else None
    proof = _boss_proof(node,metadata_version)
    _require(type(metadata_version) is str and metadata_version == proof['metadataVersion'],
             'Live Coliseum metadata version has no narrow native qualification')
    _require(type(segmented_content_version) is str and segmented_content_version in proof['segments'],
             'Live Coliseum segmented content version has no native qualification')
    _require(isinstance(data, Mapping) and data.get('version') == proof['compiledVersion'],
             'Loaded Coliseum combat catalogue version differs from the qualified input')
    _require(isinstance(mission, Mapping) and mission.get('campaign') == 'ERA'
             and mission.get('map') == 'COLISEUM' and type(mission.get('difficulty')) is int
             and mission['difficulty'] == 4 and mission.get('node') in ('DRYAX', 'TERENTATEK', 'PIRATEATST')
             and type(mission.get('mission')) is str
             and mission.get('mission') in proof['missionInputs'],
             'Only this boss\'s exact qualified missions are supported')
    identity = mission['mission']
    source = proof['missionInputs'][identity]
    for key, expected in source.items():
        if key != 'id' and key in mission:
            _require(_same(mission[key], expected), 'Retained mission input changed: ' + key)
    if mission_data is not None:
        _require(_same(mission_data, source), 'Retained source mission differs from the audited native cache')
    cap = proof['dailyActionCaps'][source['dailyBattleCapKey']]
    if daily_action_cap is not None:
        _require(_same(daily_action_cap, cap), 'Retained daily action cap differs from the audited native cache')
    owned = _party(party, proof)
    _configuration(configuration, identity, source, proof['compiledVersion'], node)
    if proof.get('currentEffects') or proof.get('currentSources'):
        _require(data.get('coliseumCurrentData') == _current_binding(proof, node, metadata_version, segmented_content_version),
                 'The current boss requires its executed source-bound effect override')
    cosmetic = _check_rows(data, proof['compiledChecks'], 'Combat', proof=proof)
    targeting = _targeting(configuration, proof, segmented_content_version,
        targeting_data=targeting_data, query_data=query_data, query_map=query_map)
    loaned_data = _load('coliseum-loaned-catalogue.json.gz') if loaned_data is None else loaned_data
    _require(isinstance(loaned_data, Mapping)
             and loaned_data.get('version') == proof['compiledVersion']
             and loaned_data.get('cacheVersion') == proof['loanedCacheVersion'],
             'Loaned catalogue provenance differs from the qualified source')
    _check_rows(loaned_data, proof['loanedChecks'], 'Loaned')
    stat_data = _load('stat-catalogue.json.gz') if stat_data is None else stat_data
    _require(isinstance(stat_data, Mapping) and stat_data.get('version') == proof['compiledVersion'],
             'Stat catalogue version differs from the qualified source')
    _check_rows(stat_data, {key: value for key, value in proof['statChecks'].items()
                           if isinstance(value, dict)}, 'Stat')
    for key, expected in proof['statChecks'].items():
        if type(expected) is str:
            _require(_digest(stat_data.get(key)) == expected, 'Stat constructor table changed: ' + key)
    era_data = _load('era-upgrade-catalogue.json.gz') if era_data is None else era_data
    schedule_data = _load('era-catalogue.json.gz') if schedule_data is None else schedule_data
    _require(isinstance(era_data, Mapping) and isinstance(schedule_data, Mapping),
             'Qualified Era inputs are unavailable')
    _require(isinstance(era_data.get('eras'), Mapping), 'Qualified Era definitions are unavailable')
    _require(_digest(era_data['eras'].get('ERA11_ROGUEONE')) == proof['eraChecks']['era']
             and _digest(schedule_data.get('ERA11_ROGUEONE')) == proof['eraChecks']['schedule'],
             'Era level or loan schedule inputs changed')
    _check_rows(era_data, {'recipes': proof['eraChecks']['recipes']}, 'Era')
    return dict(qualified=True, combatReady=False, compiledVersion=proof['compiledVersion'],
                metadataVersion=metadata_version, segmentedContentVersion=segmented_content_version,
                ownedDefinition=owned, loanedDefinitions=sorted(proof['party']['loanedDefinitions']),
                ownedPrefab=proof['ownedMetadata'][owned]['prefab'],
                node=node, mission=identity, explicitCosmeticDrift=cosmetic,
                nativeTargetingCriteriaQualified=True, targetingQualification=targeting,
                sourceGameplaySha256=(proof['currentSources'][segmented_content_version]['sourceGameplaySha256']
                    if proof.get('currentSources') else proof['segments'][segmented_content_version]['gameplayInputSha256']),
                sourceMission=deepcopy(source), dailyActionCap=deepcopy(cap),
                isEraBattle=source['entryCategoryAllowed']['eraExclusive'])
