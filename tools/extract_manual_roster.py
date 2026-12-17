"""Bounded offline native character/entry/ability metadata for manual roster UI.

Reads four exact installed static GameData shards serially. No helper imports,
account data, requests, process access, ability execution or inferred ownership.
Existing helper files provide separately fingerprinted schema/code evidence.
"""
import argparse
import gzip
import json
import struct
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'manual-battle/native-encounters'))
import extractor as native

OUTPUT = ROOT / 'assets/manual-battle/roster-native.json'
DEFAULT_CACHE = Path.home() / 'AppData/Local/Temp/Electronic Arts/SWGoH/GameData'
ALIGNMENTS = {1: 'neutral', 2: 'light', 3: 'dark'}
MODEL_PREFABS = {'ANAKINKNIGHT': ('unit.char_anakinknight_pre', 'anakin'),
                 'AHSOKATANO': ('unit.char_ahsoka_pre', 'ahsoka'),
                 'ASAJVENTRESS': ('unit.char_ventress_pre', 'ventress'),
                 'DROIDEKA': ('unit.char_droideka_pre', 'droideka')}


def source(path, label):
    raw = native.read_bounded(path)
    return raw, {'path': label, 'sha256': native.sha(raw), 'bytes': len(raw)}


def encode(data):
    return json.dumps(data, separators=(',', ':'), ensure_ascii=True) + '\n'


def scalar(raw, tag, default=None):
    value = native.single(raw, tag, 0, False)
    return native.signed(value, 32) if value is not None else default


def token(raw, tag, default=None):
    value = native.text(raw, tag, False)
    return value if value is not None else default


def strings(raw, tag):
    return [value.decode('utf8') for value in native.values(raw, tag, 2)]


def local_portrait(key):
    if not key or '/' in key or '\\' in key or '..' in key:
        return None
    path = ROOT / 'assets/roster' / (key + '.webp')
    return '/' + path.relative_to(ROOT).as_posix() if path.is_file() else None


def local_icon(key):
    if not key or '/' in key or '\\' in key or '..' in key:
        return None
    path = ROOT / 'assets/icons' / (key.removeprefix('tex.') + '.webp')
    return '/' + path.relative_to(ROOT).as_posix() if path.is_file() else None


def schema_message(raw, name, schema, depth=0):
    """Named, presence-preserving projection of a bounded static schema record."""
    if depth > 12:
        raise ValueError('Static schema depth exceeds bound')
    declarations = {field['tag']: field for field in schema['messages'][name]}
    out = {}
    unknown = []
    for tag, kind, value, encoded in native.wire(raw):
        declaration = declarations.get(tag)
        if declaration is None:
            unknown.append({'tag': tag, 'wireKind': kind, 'sha256': native.sha(encoded), 'bytes': len(encoded)})
            continue
        field_name, typ = declaration['name'], declaration['type']
        if typ in schema['messages']:
            if kind != 2:
                raise ValueError('Static nested schema wire mismatch')
            parsed = schema_message(value, typ, schema, depth + 1)
        elif typ == 'string':
            if kind != 2:
                raise ValueError('Static text schema wire mismatch')
            parsed = value.decode('utf8')
        elif typ in ('float', 'double'):
            if kind != (5 if typ == 'float' else 1):
                raise ValueError('Static numeric schema wire mismatch')
            parsed = {'ieee754Hex': value.hex()}
        else:
            if kind != 0:
                raise ValueError('Static scalar schema wire mismatch')
            if typ == 'bool':
                if value not in (0, 1):
                    raise ValueError('Invalid static boolean')
                parsed = bool(value)
            elif typ in ('long', 'ulong'):
                parsed = str(native.signed(value, 64)) if typ == 'long' else str(value)
            else:
                parsed = native.signed(value, 32)
        if declaration['repeated']:
            out.setdefault(field_name, []).append(parsed)
        elif field_name in out:
            raise ValueError('Duplicate static singleton field')
        else:
            out[field_name] = parsed
    if unknown:
        out['unknownFields'] = unknown
    return out


def ability_reference(raw, kind):
    return {'id': native.text(raw, 1), 'kind': kind,
            'requiredTier': scalar(raw, 2, 1), 'requiredRarity': scalar(raw, 3, 1),
            'requiredSkillTier': scalar(raw, 4, 0), 'requiredRelicTier': scalar(raw, 5, 1),
            'unlockRecipeId': token(raw, 11, ''), 'inheritMappingId': token(raw, 12, ''),
            'sha256': native.sha(raw)}


def skill_reference(raw):
    return {'id': native.text(raw, 1), 'requiredTier': scalar(raw, 3, 1),
            'requiredRarity': scalar(raw, 4, 8), 'requiredRelicTier': scalar(raw, 5, 1),
            'sha256': native.sha(raw)}


def decode_entry(raw):
    # Native EntryCategoryAllowed declaration order and existing read-only entry
    # adapters independently establish these wire members. All values below
    # come from current installed bytes, never the older helper entry values.
    numeric = {2: 'maximumAllowedUnitQuantity', 3: 'matchType', 4: 'minimumRequiredUnitQuantity',
               5: 'minimumUnitRarity', 6: 'minimumOwnedUnitQuantity', 7: 'minimumUnitLevel',
               8: 'minimumUnitTier', 9: 'maximumReinforcement', 11: 'minimumReinforcement',
               12: 'minimumGalacticPower', 15: 'minimumRelicTier', 16: 'minimumModRarity',
               17: 'minimumAbilityLevelAvg', 18: 'minimumAbilityLevelAll', 19: 'legendLimit',
               20: 'unitGuideMinimumRequiredUnitQuantity', 21: 'bigUnitLimit', 24: 'minimumEraLevel'}
    out = {name: scalar(raw, tag) for tag, name in numeric.items() if native.values(raw, tag)}
    out.update({'categoryId': strings(raw, 1), 'commanderCategoryId': strings(raw, 10),
                'excludeCategoryId': strings(raw, 14),
                'mandatoryRosterUnit': [{'id': native.text(row, 1), 'slot': scalar(row, 2)} for row in native.values(raw, 13, 2)],
                'mandatoryDatacron': None if not native.values(raw, 22) else {'unsupported': True, 'sha256': native.sha(native.single(raw, 22))},
                'eraExclusive': bool(scalar(raw, 23, 0)), 'minimumEraLevel': scalar(raw, 24, 0)})
    out['unknownFields'] = native.opaque_fields(raw, set(numeric) | {1, 10, 13, 14, 22, 23})
    return out


def metadata_declarations(path):
    raw = native.read_bounded(path)
    digest = native.sha(raw)
    if digest != '9218503a79be217b31f544fc04a100470f6656f67348a9b85f775280c331a2fb':
        raise ValueError('Native metadata build differs from verified v39 layout')
    header = struct.unpack_from('<95I', raw)
    if header[0:2] != (0xFAB11BAF, 39) or header[60] != header[61] * 82 or header[36] != header[37] * 12:
        raise ValueError('Native metadata bounds/layout differ')
    def string(index):
        start = header[8] + index
        end = raw.find(b'\0', start, header[8] + header[9])
        if not header[8] <= start < header[8] + header[9] or end < 0:
            raise ValueError('Invalid metadata string index')
        return raw[start:end].decode('utf8')
    result = {}
    wanted = {'EntryCategoryAllowed', 'CampaignNode', 'CampaignNodeMission', 'Ability', 'AbilityTier'}
    for index in range(header[61]):
        offset = header[59] + 82 * index
        name = string(struct.unpack_from('<I', raw, offset)[0])
        if name not in wanted or string(struct.unpack_from('<I', raw, offset + 4)[0]) != 'Protos':
            continue
        if name in result:
            raise ValueError('Ambiguous native declaration')
        first = struct.unpack_from('<I', raw, offset + 26)[0]
        count = struct.unpack_from('<H', raw, offset + 62)[0]
        if first + count > header[37]:
            raise ValueError('Invalid metadata field range')
        result[name] = {'typeIndex': index, 'typeDefinitionSha256': native.sha(raw[offset:offset + 82]),
                        'fields': [string(struct.unpack_from('<I', raw, header[35] + field * 12)[0]) for field in range(first, first + count)]}
    if set(result) != wanted:
        raise ValueError('Required native declarations are absent')
    return {'path': 'installed SWGoH_Data/il2cpp_data/Metadata/global-metadata.dat', 'sha256': digest,
            'types': result, 'scope': 'Native declarations/field order only; no new ProtoMember attribute recovery.'}


def extract(cache, metadata):
    schema_raw, schema_source = source(ROOT / 'helper/battle-wire-schema.json.gz', 'helper/battle-wire-schema.json.gz')
    schema = json.loads(gzip.decompress(schema_raw))
    loc_raw, loc_source = source(ROOT / 'helper/localization.json.gz', 'helper/localization.json.gz')
    localization = json.loads(gzip.decompress(loc_raw))
    verified = json.loads((ROOT / 'manual-battle/verified-assets.json').read_text())
    verified_models = {row['kind']: row for row in verified['assets']}
    prior = json.loads((ROOT / 'assets/manual-battle/campaign-catalogue.json').read_text())
    wanted_missions = {row['id'] for row in prior['missions']}
    out = {'schema': 1, 'version': None, 'sources': [schema_source, loc_source], 'units': {}, 'missions': {}, 'abilities': {}, 'skills': {},
           'statProtocolIds': {'maxHealth': 1, 'protection': 28, 'speed': 5, 'physicalDamage': 6, 'specialDamage': 7},
           'notice': 'Static native character/entry/reference metadata only. No ownership, current stats, ability unlocks, campaign access or native combat execution is established.',
           'nativePlayable': False}
    shard_paths = {}
    for suffix in ('0000003000000000', '00000000001FFFFF', '0004000FFFE00000', '001BFFC000000000'):
        matches = sorted(cache.glob('0.41.1*_' + suffix))
        if len(matches) != 1 or matches[0].resolve().parent != cache.resolve():
            raise ValueError('Expected one explicit bounded static shard per suffix')
        path = matches[0]
        version = path.name.rsplit('_', 1)[0]
        if out['version'] is not None and out['version'] != version:
            raise ValueError('Installed static data versions disagree')
        out['version'] = version; shard_paths[suffix] = path
    unit_path = shard_paths['0000003000000000']
    unit_raw, unit_source = source(unit_path, 'installed GameData/' + unit_path.name); out['sources'].append(unit_source)
    grouped = {}
    seen = set()
    for index, raw in enumerate(native.values(unit_raw, 1, 2)):
        identity = native.text(raw, 1)
        if identity in seen:
            raise ValueError('Duplicate native UnitDef identity')
        seen.add(identity)
        if scalar(raw, 19, 1) != 1:
            continue
        base = native.text(raw, 26)
        grouped.setdefault(base, []).append((raw, index))
    if not 1 <= len(grouped) <= 512:
        raise ValueError('Character base count exceeds bounded scope')
    ability_ids, skill_ids = set(), set()
    for base in sorted(grouped):
        variants = sorted(grouped[base], key=lambda row: (0 if native.text(row[0], 1) == base + ':ONE_STAR' else 1, scalar(row[0], 11, 8), native.text(row[0], 1)))
        raw, index = variants[0]
        # Current native rarity variants share the same ability/skill reference
        # records. Refuse a future differing variant instead of silently using
        # a low-rarity ability list for an explicitly different owner definition.
        for tag in (42, 59, 60, 61, 62):
            reference_bytes = native.values(raw, tag, 2)
            if any(native.values(other, tag, 2) != reference_bytes for other, _ in variants[1:]):
                raise ValueError('Rarity-variant ability/skill references need explicit support')
        prefab, portrait_key, name_key = token(raw, 2), token(raw, 3), token(raw, 4)
        categories = strings(raw, 34)
        force_alignment = scalar(raw, 13, 1)
        differences = []
        for key, tag in [('prefab', 2), ('portrait', 3), ('nameKey', 4), ('forceAlignment', 13), ('categories', 34)]:
            baseline = categories if tag == 34 else force_alignment if tag == 13 else token(raw, tag)
            if any((strings(other, tag) if tag == 34 else scalar(other, tag, 1) if tag == 13 else token(other, tag)) != baseline for other, _ in variants[1:]):
                differences.append(key)
        model = MODEL_PREFABS.get(base)
        model_kind = model[1] if model and model[0] == prefab and 'prefab' not in differences else None
        if model_kind:
            audited = verified_models[model_kind]
            if native.sha(native.read_bounded(ROOT / audited['path'])) != audited['sha256']:
                raise ValueError('Audited exact local model changed')
        references = [ability_reference(value, kind) for tag, kind in [(59, 'basic'), (60, 'leader'), (61, 'special'), (62, 'unique')] for value in native.values(raw, tag, 2)]
        skills = [skill_reference(value) for value in native.values(raw, 42, 2)]
        common_categories = [category for category in categories if all(category in strings(other, 34) for other, _ in variants)]
        category_variants = {native.text(other, 1): strings(other, 34) for other, _ in variants} if 'categories' in differences else {}
        ability_ids.update(row['id'] for row in references); skill_ids.update(row['id'] for row in skills)
        out['units'][base] = {'baseId': base, 'definitionId': native.text(raw, 1), 'definitionIds': [native.text(v, 1) for v, _ in variants],
            'name': localization.get(name_key, base), 'nameKey': name_key, 'nameLocalized': name_key in localization,
            'categories': categories, 'commonCategories': common_categories, 'categoryVariants': category_variants,
            'forceAlignment': force_alignment, 'alignment': ALIGNMENTS.get(force_alignment, 'unknown'),
            'combatType': 1, 'prefab': prefab, 'portraitKey': portrait_key, 'portrait': local_portrait(portrait_key),
            'modelKind': model_kind, 'abilityReferences': references, 'skillReferences': skills,
            'variantDifferences': differences, 'definitionSha256': native.sha(raw), 'wirePath': f'1[{index}]'}
    del unit_raw
    # Skills link owner-supplied original Skill.tier values to ability IDs. They
    # do not assert that a skill/ability is unlocked for any owner unit.
    path = shard_paths['00000000001FFFFF']; raw, row_source = source(path, 'installed GameData/' + path.name); out['sources'].append(row_source)
    for index, value in enumerate(native.values(raw, 14, 2)):
        identity = native.text(value, 1)
        if identity not in skill_ids:
            continue
        if identity in out['skills']:
            raise ValueError('Duplicate native skill identity')
        ability_id = token(value, 6)
        if ability_id:
            ability_ids.add(ability_id)
        out['skills'][identity] = {'id': identity, 'abilityId': ability_id, 'abilityReference': ability_id,
                                  'tierCount': len(native.values(value, 5, 2)), 'skillType': scalar(value, 7),
                                  'sha256': native.sha(value), 'wirePath': f'14[{index}]'}
    del raw
    path = shard_paths['0004000FFFE00000']; raw, row_source = source(path, 'installed GameData/' + path.name); out['sources'].append(row_source)
    for index, value in enumerate(native.values(raw, 20, 2)):
        identity = native.text(value, 1)
        if identity not in ability_ids:
            continue
        if identity in out['abilities']:
            raise ValueError('Duplicate native ability identity')
        name_key, desc_key, icon = token(value, 2), token(value, 3), token(value, 13)
        tiers = []
        for tier in native.values(value, 9, 2):
            tiers.append({'cooldownMaxOverride': scalar(tier, 5, 0), 'cooldownOverridePresent': bool(native.values(tier, 5)),
                          'blockingEffectId': token(tier, 8)})
        visual = native.single(value, 40, required=False)
        out['abilities'][identity] = {'id': identity, 'name': localization.get(name_key, identity), 'nameKey': name_key,
            'description': localization.get(desc_key, ''), 'descriptionKey': desc_key, 'icon': icon, 'iconPath': local_icon(icon),
            'cooldown': scalar(value, 11, 0), 'cooldownPresent': bool(native.values(value, 11)),
            'cooldownType': scalar(value, 31, 1), 'cooldownTypePresent': bool(native.values(value, 31)),
            'tier': tiers, 'allyTargetingRuleId': token(value, 24),
            'visualTarget': schema_message(visual, 'EffectTarget', schema) if visual is not None else None,
            'effectReferenceCount': len(native.values(value, 17, 2)),
            'executionSupported': False, 'sha256': native.sha(value), 'wirePath': f'20[{index}]'}
    del raw
    path = shard_paths['001BFFC000000000']; raw, row_source = source(path, 'installed GameData/' + path.name); out['sources'].append(row_source)
    for ci, campaign in enumerate(native.values(raw, 4001, 2)):
        campaign_id = native.text(campaign, 1)
        if campaign_id not in {'C01L', 'C01D', 'C01H'}:
            continue
        for map_index, map_raw in enumerate(native.values(campaign, 6, 2)):
            if native.text(map_raw, 1) != 'M01':
                continue
            for difficulty_index, difficulty_raw in enumerate(native.values(map_raw, 6, 2)):
                difficulty = scalar(difficulty_raw, 1)
                for node_index, node in enumerate(native.values(difficulty_raw, 2, 2)):
                    node_id = native.text(node, 1); alignment = scalar(node, 6)
                    for mission_index, mission in enumerate(native.values(node, 4, 2)):
                        identity = ':'.join([campaign_id, 'M01', node_id, str(difficulty), native.text(mission, 1)])
                        if identity not in wanted_missions:
                            continue
                        if identity in out['missions']:
                            raise ValueError('Duplicate native mission identity')
                        requirements = [decode_entry(v) for v in native.values(mission, 15, 2)]
                        if alignment in (2, 3):
                            requirements.append({'categoryId': ['alignment_light' if alignment == 2 else 'alignment_dark'], 'matchType': 2,
                                                 'inheritedFrom': 'CampaignNode.forceAlignment6'})
                        out['missions'][identity] = {'id': identity, 'combatType': scalar(mission, 6, scalar(node, 8)),
                            'requirements': requirements, 'forceAlignment': alignment, 'alignment': ALIGNMENTS.get(alignment, 'unknown'),
                            'supplied': bool(native.values(mission, 40)), 'nativePlayable': False,
                            'missionSha256': native.sha(mission), 'nodeSha256': native.sha(node),
                            'wirePath': f'4001[{ci}]/6[{map_index}]/6[{difficulty_index}]/2[{node_index}]/4[{mission_index}]',
                            'accountEligibilityKnown': False}
    del raw
    if set(out['missions']) != wanted_missions:
        raise ValueError('Missing native first-map mission rules')
    out['missingAbilityIds'] = sorted(ability_ids - set(out['abilities']))
    out['missingSkillIds'] = sorted(skill_ids - set(out['skills']))
    out['nativeDeclarations'] = metadata_declarations(metadata)
    out['codeEvidence'] = []
    for name in ('journey_combat.py', 'journey_timed_combat.py', 'journey_native_stats.py', 'journey_turns.py', 'journey_ability_unlocks.py', 'events.py'):
        value, evidence = source(ROOT / 'helper' / name, 'helper/' + name)
        out['codeEvidence'].append(evidence)
    out['limitations'] = ['No ownership or shards interpreted; owner must explicitly supply confirmed unit instances.',
        'Static side/category/minimum restrictions do not establish account mission unlocks, Era restrictions, attempts or server eligibility.',
        'Ability names, references and cooldown metadata do not establish native attack/effect/target execution.',
        'Protocol cooldownType2 is speed based; native maximum1000/rate semantics cannot be treated as turn countdown.',
        'Helper combat scheduling still requires observed phase/controller order and reports fullCombatReady=false.',
        'Native stats require actual gear/mod/relic inputs and matching version; no current owned stats are calculated here.',
        'Missing exact models/portraits remain null; playable B1BATTLEDROIDV2 is not opening/NPC b1.']
    content = encode(out)
    if len(content.encode('utf8')) > 8 * 1024 * 1024:
        raise ValueError('Roster metadata exceeds bounded asset size: ' + json.dumps({key: len(encode(value).encode()) for key, value in out.items()}))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache', type=Path, default=DEFAULT_CACHE)
    p.add_argument('--metadata', type=Path, default=Path('C:/Program Files/EA Games/SWGoH/SWGoH_Data/il2cpp_data/Metadata/global-metadata.dat'))
    p.add_argument('--check', action='store_true')
    args = p.parse_args()
    data = extract(args.cache, args.metadata)
    content = encode(data)
    if args.check:
        if OUTPUT.read_text(encoding='utf8') != content:
            raise ValueError('Native roster metadata is stale')
    else:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(content, encoding='utf8')
    print(json.dumps({'characters': len(data['units']), 'missions': len(data['missions']), 'abilities': len(data['abilities']),
                      'skills': len(data['skills']), 'nativePlayable': False}))


if __name__ == '__main__':
    main()
