"""Offline-only static protobuf evidence and paired-input encounter importer.

No helper imports, transport, process access or account discovery. Unknown static
fields remain in fingerprinted raw records. Captured input is allowlist-projected:
unit instance IDs, player/account data, seeds and rewards are never exported.
"""
import base64
import hashlib
import json
import struct
from pathlib import Path

MAX_BYTES = 32 * 1024 * 1024
MAX_FIELDS = 400000
MAX_DEPTH = 24
ROOT = Path(__file__).resolve().parents[2]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_bounded(path):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError('Missing or oversized bounded input')
    return path.read_bytes()


def wire(raw):
    """Strict bounded protobuf reader retaining order, wire kind and exact bytes."""
    if len(raw) > MAX_BYTES:
        raise ValueError('Input exceeds size bound')
    pos = 0
    out = []

    def vint():
        nonlocal pos
        value = 0
        for shift in range(0, 70, 7):
            if pos == len(raw):
                raise ValueError('Truncated varint')
            byte = raw[pos]
            pos += 1
            if shift == 63 and byte > 1:
                raise ValueError('Overflowing uint64')
            value |= (byte & 127) << shift
            if byte < 128:
                return value
        raise ValueError('Overflowing varint')

    while pos < len(raw):
        start = pos
        key = vint()
        tag, kind = key >> 3, key & 7
        if not 0 < tag < (1 << 29):
            raise ValueError('Invalid protobuf field')
        if kind == 0:
            value = vint()
        elif kind in (1, 2, 5):
            length = vint() if kind == 2 else 8 if kind == 1 else 4
            if length > len(raw) - pos:
                raise ValueError('Truncated field')
            value = raw[pos:pos + length]
            pos += length
        else:
            raise ValueError('Unsupported wire kind')
        out.append((tag, kind, value, raw[start:pos]))
        if len(out) > MAX_FIELDS:
            raise ValueError('Field count exceeds bound')
    return out


def values(raw, tag, kind=None):
    result = [v for t, k, v, _ in wire(raw) if t == tag and (kind is None or k == kind)]
    if kind is not None and any(t == tag and k != kind for t, k, _, _ in wire(raw)):
        raise ValueError('Unexpected field wire kind')
    return result


def single(raw, tag, kind=2, required=True):
    rows = values(raw, tag, kind)
    if len(rows) > 1 or (required and len(rows) != 1):
        raise ValueError('Missing or duplicate singleton field')
    return rows[0] if rows else None


def text(raw, tag, required=True):
    value = single(raw, tag, 2, required)
    return value.decode('utf8') if value is not None else None


def record(raw, source, path):
    return {'sha256': sha(raw), 'bytes': len(raw), 'source': source,
            'wirePath': path, 'wireBase64': base64.b64encode(raw).decode('ascii')}


def field_inventory(raw):
    result = {}
    for tag, kind, _, encoded in wire(raw):
        row = result.setdefault(str(tag), {'count': 0, 'wireKinds': [], 'encodedBytes': 0})
        row['count'] += 1
        row['encodedBytes'] += len(encoded)
        if kind not in row['wireKinds']:
            row['wireKinds'].append(kind)
    return result


def native_metadata(raw):
    """Pinned v39 layout; fail closed rather than guess another metadata ABI.

    Header entries are offset/byte-size/count triples. TypeDef stride 82;
    fieldStart at 26, field_count at 62. FieldDef stride 12, nameIndex at 0.
    These names are declarations, NOT protobuf tag attributes or code bodies.
    """
    expected = '9218503a79be217b31f544fc04a100470f6656f67348a9b85f775280c331a2fb'
    if sha(raw) != expected:
        raise ValueError('Installed metadata differs from verified v39 build')
    header = struct.unpack_from('<95I', raw)
    if header[:2] != (0xFAB11BAF, 39):
        raise ValueError('Unsupported native metadata header')
    for offset, size, count, stride in [(header[35], header[36], header[37], 12),
                                        (header[59], header[60], header[61], 82)]:
        if size != count * stride or offset + size > len(raw):
            raise ValueError('Invalid metadata table bounds')
    string_start, string_size = header[8:10]

    def string(index):
        start = string_start + index
        end = raw.find(b'\0', start, string_start + string_size)
        if not string_start <= start < string_start + string_size or end < 0:
            raise ValueError('Invalid native string index')
        return raw[start:end].decode('utf8')

    wanted = {'CampaignNodeEncounter', 'CampaignNodeMission', 'GameDataResponse', 'GameDataRequest',
              'BattleStartRequest', 'BattleStartResponse', 'BattleData',
              'BattleEncounter', 'Squad', 'SquadCell', 'UnitBattleStat',
              'BattleUnitState', 'BattleUnitAbilityState', 'UnitDef', 'AbilityReference'}
    result = {}
    for index in range(header[61]):
        offset = header[59] + index * 82
        name_index, namespace_index = struct.unpack_from('<II', raw, offset)
        name = string(name_index)
        if name not in wanted or string(namespace_index) != 'Protos':
            continue
        if name in result:
            raise ValueError('Ambiguous native type')
        first = struct.unpack_from('<I', raw, offset + 26)[0]
        count = struct.unpack_from('<H', raw, offset + 62)[0]
        if first + count > header[37]:
            raise ValueError('Invalid native field range')
        result[name] = {'typeIndex': index, 'typeDefinitionOffset': offset,
                        'typeDefinitionSha256': sha(raw[offset:offset + 82]),
                        'fields': [{'index': i, 'name': string(struct.unpack_from('<I', raw, header[35] + i * 12)[0])}
                                   for i in range(first, first + count)]}
    if set(result) != wanted:
        raise ValueError('Required native declarations absent')
    return {'sha256': sha(raw), 'version': 39, 'types': result,
            'scope': 'Native declaration names/field order only; not ProtoMember tag recovery or executable combat.'}


def scope():
    data = json.loads(read_bounded(ROOT / 'assets/manual-battle/campaign-catalogue.json'))
    ids = [m['id'] for m in data['missions']]
    if len(ids) != 27 or len(set(ids)) != 27:
        raise ValueError('Expected exactly the prior 27 unique mission IDs')
    return data


def mission_records(chunk, wanted, source, campaign_indices=None):
    result = {}
    for ci, campaign in enumerate(values(chunk, 4001, 2)):
        original_ci = campaign_indices[ci] if campaign_indices is not None else ci
        campaign_id = text(campaign, 1)
        if campaign_id not in {'C01L', 'C01D', 'C01H'}:
            continue
        for mi, map_raw in enumerate(values(campaign, 6, 2)):
            if text(map_raw, 1) != 'M01':
                continue
            for di, difficulty in enumerate(values(map_raw, 6, 2)):
                level = single(difficulty, 1, 0)
                for ni, node in enumerate(values(difficulty, 2, 2)):
                    for index, raw in enumerate(values(node, 4, 2)):
                        identifier = ':'.join([campaign_id, 'M01', text(node, 1), str(level), text(raw, 1)])
                        if identifier not in wanted:
                            continue
                        if identifier in result:
                            raise ValueError('Ambiguous duplicate native mission path')
                        path = f'4001[{original_ci}]/6[{mi}]/6[{di}]/2[{ni}]/4[{index}]'
                        encounters = []
                        for ei, encounter in enumerate(values(raw, 9, 2)):
                            encounters.append({'id': text(encounter, 19), 'order': ei,
                                'record': record(encounter, source, path + f'/9[{ei}]'),
                                'fieldInventory': field_inventory(encounter), 'cells': None,
                                'environmentCollectionId': text(encounter, 18, False),
                                'environmentRecords': [record(v, source, path + f'/9[{ei}]/4[{j}]')
                                                       for j, v in enumerate(values(encounter, 4, 2))]})
                        if not encounters or len(encounters) > 8 or len({e['id'] for e in encounters}) != len(encounters):
                            raise ValueError('Missing or ambiguous native encounter sequence')
                        result[identifier] = {'id': identifier, 'missionSha256': sha(raw), 'wirePath': path,
                                              'encounters': encounters, 'enemyAssignmentsKnown': False}
    return result


def scan_squad_shapes(raw, known_definitions, root_path='', budget=None, depth=0):
    """Evidence search, not a semantic importer. Static forced PLAYER squads
    should match too. No candidate is assigned to a mission/enemy implicitly.
    """
    if budget is None:
        budget = [1500000]
    budget[0] -= 1
    if budget[0] < 0 or depth > MAX_DEPTH:
        raise ValueError('Structural scan bound exceeded')
    try:
        fields = wire(raw)
    except ValueError:
        return []
    candidates = []
    # A SquadCell needs exact definition identity and explicit numeric slot.
    # Unknown PVE definitions are included so the known-definition set cannot
    # silently hide a server-specific PVE cell.
    try:
        selected = {tag: [(kind, value) for t, kind, value, _ in fields if t == tag] for tag in (1, 2, 3)}
        if len(selected[2]) != 1 or len(selected[3]) != 1 or len(selected[1]) > 1 or (selected[1] and selected[1][0][0] != 2) or selected[2][0][0] != 2 or selected[3][0][0] != 0:
            raise ValueError('Not a squad cell candidate')
        definition = selected[2][0][1].decode('utf8')
        slot = selected[3][0][1]
        if definition in known_definitions or definition.startswith('PVE_'):
            candidates.append({'wirePath': root_path, 'definitionId': definition, 'slot': slot,
                               'sha256': sha(raw), 'classification': 'structural candidate only; side unknown'})
    except (ValueError, UnicodeError):
        pass
    counts = {}
    for tag, kind, value, _ in fields:
        index = counts.get(tag, 0)
        counts[tag] = index + 1
        if kind != 2 or not value:
            continue
        # Valid strings are leaves; none of the supported protobuf messages
        # consists entirely of printable text. Avoid treating unit IDs as wire.
        try:
            if value.decode('utf8').isprintable():
                continue
        except UnicodeError:
            pass
        candidates.extend(scan_squad_shapes(value, known_definitions, root_path + f'/{tag}[{index}]', budget, depth + 1))
    return candidates


def opaque_fields(raw, known, include_bytes=False):
    result = []
    for tag, kind, value, encoded in wire(raw):
        if tag in known:
            continue
        row = {'tag': tag, 'wireKind': kind, 'bytes': len(encoded), 'sha256': sha(encoded)}
        if include_bytes:
            row['wireBase64'] = base64.b64encode(encoded).decode()
        result.append(row)
    return result


def signed(value, bits):
    if value is None:
        return None
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >= (1 << (bits - 1)) else value


def capture_projection(envelope, catalogue):
    """Import a paired OFFLINE request identifier and response BattleData only.

    No full RPC/account envelope is accepted. Pairing is an explicit owner
    assertion: BattleData itself does not include a mission identifier.
    Unknown capture fields retain fingerprints, never unreviewed raw contents.
    """
    allowed = {'schema', 'kind', 'pairedFromSameObservation', 'missionIdentifierBase64', 'battleDataBase64'}
    if not isinstance(envelope, dict) or set(envelope) != allowed or envelope['schema'] != 1 or envelope['kind'] not in {'existing-local-observation', 'synthetic-test'} or envelope['pairedFromSameObservation'] is not True:
        raise ValueError('Only an explicit paired, stripped offline input contract is accepted')
    identifier = base64.b64decode(envelope['missionIdentifierBase64'], validate=True)
    data = base64.b64decode(envelope['battleDataBase64'], validate=True)
    if len(data) > MAX_BYTES or len(identifier) > 256 or any(t not in {1, 2, 3, 4, 5} for t, _, _, _ in wire(identifier)):
        raise ValueError('Invalid bounded native mission identifier')
    mission = ':'.join([text(identifier, 1), text(identifier, 2), text(identifier, 3), str(single(identifier, 4, 0)), text(identifier, 5)])
    expected = next((m for m in catalogue['missions'] if m['id'] == mission), None)
    if expected is None:
        raise ValueError('Capture mission is outside the exact 27-node scope')
    definitions = {}
    for raw in values(data, 11, 2):
        identity = text(raw, 1)
        if identity in definitions:
            raise ValueError('Ambiguous duplicate returned definition')
        definitions[identity] = raw
    encounters = []
    used = set()
    for order, raw in enumerate(values(data, 4, 2)):
        if order >= 8:
            raise ValueError('Encounter count exceeds bound')
        encounter_id = text(raw, 3)
        squad = single(raw, 1)
        cells = []
        slots = set()
        instances = set()
        for cell_order, cell in enumerate(values(squad, 1, 2)):
            definition = text(cell, 2)
            slot = single(cell, 3, 0)
            instance = text(cell, 1, False)
            if len(cells) >= 12 or slot > 11 or slot in slots or (instance is not None and instance in instances) or definition not in definitions:
                raise ValueError('Missing definition, duplicate/invalid slot or instance')
            slots.add(slot)
            if instance is not None:
                instances.add(instance)
            used.add(definition)
            stats = single(cell, 6, required=False)
            skills = []
            if stats is not None:
                for skill in values(stats, 11, 2):
                    skills.append({'id': text(skill, 1), 'tier': signed(single(skill, 2, 0, False), 32)})
                if len({s['id'] for s in skills}) != len(skills):
                    raise ValueError('Ambiguous duplicate skill identity')
            # State rows are joined internally by instance ID, which is removed
            # before any output. A missing state is unknown, not full health.
            states = [s for s in values(raw, 2, 2) if instance is not None and text(s, 1) == instance]
            if len(states) > 1:
                raise ValueError('Ambiguous encounter unit state')
            state = single(cell, 15, required=False)
            if states and state is not None:
                raise ValueError('Two state sources require native precedence resolution')
            state = states[0] if states else state
            cells.append({'order': cell_order, 'slot': slot, 'definitionId': definition,
                          'unitInstancePresent': instance is not None,
                          'level': single(stats, 8, 0, False) if stats is not None else None,
                          'tier': single(stats, 9, 0, False) if stats is not None else None,
                          'skills': skills, 'battleStats': stat_values(single(stats, 7, required=False)) if stats is not None else None,
                          'statControls': stat_controls(stats) if stats is not None else None,
                          'state': state_projection(state) if state is not None else None,
                          'unknownFields': opaque_fields(cell, {1, 2, 3, 6, 15, 18}),
                          'knownExcludedFields': [t for t in (1, 18) if values(cell, t)]})
        if not cells:
            raise ValueError('Missing enemy squad cells; previews are not a fallback')
        counts = {}
        for cell in cells:
            counts[cell['definitionId']] = counts.get(cell['definitionId'], 0) + 1
        unmatched_states = [s for s in values(raw, 2, 2) if text(s, 1) not in instances]
        encounters.append({'order': order, 'id': encounter_id, 'cells': cells,
                           'cellCount': len(cells), 'countsByExactDefinition': counts,
                           'unmatchedUnitStates': [state_projection(s) for s in unmatched_states],
                           'targetingTactic': single(squad, 3, 0, False),
                           'targetingSetId': text(squad, 5, False),
                           'unknownSquadFields': opaque_fields(squad, {1, 3, 5, 6, 7, 8}),
                           'unknownEncounterFields': opaque_fields(raw, {1, 2, 3})})
    if [e['id'] for e in encounters] != [w['id'] for w in expected['waves']]:
        raise ValueError('Runtime encounter order/IDs do not exactly match static mission')
    result = {'schema': 1, 'kind': envelope['kind'], 'missionId': mission,
              'pairing': 'Caller-attested offline pair; BattleData cannot independently prove mission identity',
              'observedEncounterIndex': signed(single(data, 10, 0, False), 32),
              'grantedAbilityReferences': [{'id': text(v, 1), 'targetRuleId': text(v, 2, False),
                  'unknownFields': opaque_fields(v, {1, 2})} for v in values(data, 12, 2)],
              'unknownBattleDataFields': opaque_fields(data, {1, 4, 6, 9, 10, 11, 12}),
              'encounters': encounters, 'definitions': [definition_projection(definitions[k]) for k in sorted(used)],
              'nativePlayable': False, 'exclusions': ['unit instance IDs', 'inherited owned IDs', 'seeds', 'rewards', 'RPC/player/account/session/credential fields']}
    result['projectionSha256'] = sha(canonical(result).encode())
    return result


def stat_values(raw):
    if raw is None:
        return None
    rows = []
    ids = set()
    for value in values(raw, 19, 2):
        identity = single(value, 3, 0, False)
        if identity in ids:
            raise ValueError('Ambiguous duplicate explicit stat ID')
        ids.add(identity)
        rows.append({'id': identity, 'legacyDecimal': str(signed(single(value, 5, 0, False), 64)) if values(value, 5) else None,
                     'unscaledDecimal': str(signed(single(value, 6, 0, False), 64)) if values(value, 6) else None,
                     'scalar': str(signed(single(value, 8, 0, False), 64)) if values(value, 8) else None, 'unknownFields': opaque_fields(value, {3, 5, 6, 8})})
    return {'entries': rows, 'unknownFields': opaque_fields(raw, {19}), 'computedStats': False}


def stat_controls(raw):
    multiplier = single(raw, 17, 1, False)
    # Retain IEEE bits, rather than exporting NaN or silently rounding doubles.
    return {'multiplierIEEE754Hex': multiplier.hex() if multiplier is not None else None,
            'actionCountMin': signed(single(raw, 4, 0, False), 32),
            'actionCountMax': signed(single(raw, 5, 0, False), 32),
            'unitDefinitionOverride': text(raw, 13, False),
            'overrideAllStatsTable': text(raw, 22, False),
            'skipStatsOverwrite': single(raw, 19, 0, False), 'eraLevel': single(raw, 23, 0, False),
            'unknownFields': opaque_fields(raw, {4, 5, 7, 8, 9, 11, 13, 14, 17, 19, 22, 23}),
            'knownExcludedFields': [14] if values(raw, 14) else []}


def state_projection(raw):
    def number(tag):
        value = signed(single(raw, tag, 0, False), 64)
        return str(value) if value is not None else None
    return {'currentHealth': number(8), 'maxHealth': number(11),
            'currentProtection': number(16), 'maxProtection': number(13),
            'healthPercent': text(raw, 5, False), 'protectionPercent': text(raw, 9, False),
            'turnPercent': text(raw, 10, False),
            'abilityStates': [{'id': text(v, 1), 'cooldown': signed(single(v, 2, 0, False), 32)} for v in values(raw, 6, 2)],
            'unknownFields': opaque_fields(raw, {1, 5, 6, 8, 9, 10, 11, 13, 16})}


def definition_projection(raw):
    references = []
    for tag, kind in [(59, 'basic'), (60, 'leader'), (61, 'special'), (62, 'unique')]:
        for value in values(raw, tag, 2):
            references.append({'kind': kind, 'id': text(value, 1),
                               'requiredTier': signed(single(value, 2, 0, False), 32),
                               'requiredRarity': signed(single(value, 3, 0, False), 32),
                               'requiredSkillTier': signed(single(value, 4, 0, False), 32),
                               'unknownFields': opaque_fields(value, {1, 2, 3, 4})})
    return {'id': text(raw, 1), 'baseId': text(raw, 26, False), 'prefab': text(raw, 2, False),
            'statProgressionId': text(raw, 33, False), 'baseStats': stat_values(single(raw, 50, required=False)),
            'tierStats': [{'tier': single(v, 1, 0, False), 'stats': stat_values(single(v, 3, required=False))} for v in values(raw, 52, 2)],
            'abilityReferences': references,
            'skillReferences': [{'id': text(v, 1), 'requiredTier': single(v, 3, 0, False),
                                 'requiredRarity': single(v, 4, 0, False)} for v in values(raw, 42, 2)],
            'unknownFields': opaque_fields(raw, {1, 2, 26, 33, 42, 50, 52, 59, 60, 61, 62})}


def canonical(data):
    return json.dumps(data, indent=2, ensure_ascii=True) + '\n'
