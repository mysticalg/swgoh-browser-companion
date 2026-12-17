"""All supplied battle bytes in this file are SYNTHETIC, never observations.
The archive tests inspect real static metadata without claiming runtime squads.
"""
import base64
import copy
import importlib.util
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'manual-battle/native-encounters'))
import extractor as native
import unity_cache

spec = importlib.util.spec_from_file_location('native_encounter_cli', ROOT / 'tools/extract_manual_native_encounters.py')
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def vint(value):
    raw = bytearray()
    value &= (1 << 64) - 1
    while value > 127:
        raw.append((value & 127) | 128); value >>= 7
    raw.append(value)
    return bytes(raw)


def field(tag, value):
    if isinstance(value, str):
        value = value.encode()
    if isinstance(value, int):
        return vint(tag * 8) + vint(value)
    return vint(tag * 8 + 2) + vint(len(value)) + value


def identifier(mission):
    campaign, map_id, node, difficulty, name = mission.split(':')
    return field(1, campaign) + field(2, map_id) + field(3, node) + field(4, int(difficulty)) + field(5, name)


DEFINITION = 'PVE_SYNTHETIC_DROID:ELITE'
VARIANT = 'PVE_SYNTHETIC_DROID:BOSS'


def definition(identity=DEFINITION):
    stat = field(3, 1) + field(5, -10000) + field(6, -100000000) + field(8, -1)
    return (field(1, identity) + field(2, 'unit.char_synthetic_pre') + field(26, 'PVE_SYNTHETIC_DROID')
            + field(33, 'synthetic_progression') + field(50, field(19, stat))
            + field(59, field(1, 'synthetic_basic') + field(4, -1)) + field(99, 'STATIC_UNKNOWN'))


def cell(slot=0, instance='PRIVATE_ENEMY_INSTANCE', identity=DEFINITION, stats=True, state=True):
    result = field(1, instance) + field(2, identity) + field(3, slot) + field(18, 'PRIVATE_INHERITED_SOURCE')
    if stats:
        result += field(6, field(8, 19) + field(9, 3) + field(11, field(1, 'synthetic_skill') + field(2, 4))
                        + field(7, field(19, field(3, 1) + field(6, 12300000000)))
                        + field(14, 'PRIVATE_STAT_INSTANCE') + field(22, 'synthetic_override_table')
                        + field(101, 'PRIVATE_UNKNOWN_STAT'))
    if state:
        result += field(15, field(1, instance) + field(8, 0) + field(11, 123)
                        + field(6, field(1, 'synthetic_basic') + field(2, -1)))
    return result + field(99, 'PRIVATE_UNKNOWN_CELL')


def encounter(identity='1', cells=None, extra_state=b''):
    cells = [cell()] if cells is None else cells
    squad = b''.join(field(1, value) for value in cells) + field(3, 2) + field(5, 'synthetic_target_set')
    return field(1, squad) + field(3, identity) + extra_state


def envelope(mission='C01D:M01:N01:4:Mi01', waves=None, definitions=None):
    waves = [encounter()] if waves is None else waves
    definitions = [definition()] if definitions is None else definitions
    data = (field(1, 100) + field(9, 200) + field(10, 0)
            + b''.join(field(4, value) for value in waves) + b''.join(field(11, value) for value in definitions)
            + field(6, field(1, 'PRIVATE_REWARD')) + field(12, field(1, 'synthetic_grant') + field(2, 'synthetic_target_rule'))
            + field(2000, 'PRIVATE_UNKNOWN_TOP'))
    return {'schema': 1, 'kind': 'synthetic-test', 'pairedFromSameObservation': True,
            'missionIdentifierBase64': base64.b64encode(identifier(mission)).decode(),
            'battleDataBase64': base64.b64encode(data).decode()}


class NativeEncounterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalogue = native.scope()
        cls.asset_dir = ROOT / 'assets/manual-battle/native-encounters'
        cls.archive = json.loads((cls.asset_dir / 'static-records.json').read_text())
        cls.audit = json.loads((cls.asset_dir / 'investigation.json').read_text())

    def test_archive_reproduces_exact_catalogue_without_installed_files(self):
        generated = cli.generate(self.archive)
        expected = json.loads((self.asset_dir / 'catalogue.json').read_text())
        self.assertEqual(generated, expected)
        fingerprint = generated.pop('catalogueSha256')
        self.assertEqual(fingerprint, native.sha(native.canonical(generated).encode()))
        self.assertEqual(27, len(generated['missions']))
        self.assertEqual(35, sum(len(m['encounters']) for m in generated['missions']))
        self.assertTrue(all(e['cells'] is None for m in generated['missions'] for e in m['encounters']))
        missing = {identity for m in generated['missions'] for identity in m['unresolvedPreviewDefinitions']}
        self.assertEqual(96, len(missing))
        self.assertEqual([], generated['previewDefinitionDependencies'])
        checked = subprocess.run([sys.executable, 'tools/extract_manual_native_encounters.py', '--check'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(0, checked.returncode, checked.stderr)

    def test_all_four_shards_positive_control_and_exact_scope_negative_evidence(self):
        self.assertEqual(4, len(self.archive['shards']))
        self.assertEqual(1, len({s['version'] for s in self.archive['shards']}))
        self.assertEqual([0, 0, 0, 3007], [r['candidateCellCount'] for r in self.audit['structuralScan']])
        self.assertTrue(all(r['supportedMissionCandidateCells'] == [] for r in self.audit['structuralScan']))
        self.assertEqual(96, self.audit['definitionCoverage']['previewReferences'])
        self.assertEqual(0, self.audit['definitionCoverage']['foundExactStaticDefinitions'])
        self.assertEqual(3736, self.audit['dependencyResolution']['installedUnitDefinitions'])
        self.assertEqual(0, self.audit['dependencyResolution']['installedPveUnitDefinitions'])
        self.assertTrue(all(not r['exactPreviewDefinitionMatches'] for r in self.audit['helperDefinitionSearch']))
        self.assertEqual(104, len(self.audit['unityBundles']))
        referenced_models = {p['prefab'].split('.', 1)[1] for m in self.catalogue['missions'] for p in m['enemyPreviews']}
        self.assertTrue(referenced_models <= {b['path'].split('/')[0] for b in self.audit['unityBundles']})
        self.assertTrue(all(not f['markerCounts'] for b in self.audit['unityBundles'] for f in b['files']))
        self.assertEqual('SET_GS_PVE_PREBATTLE', self.audit['installedSerializedAssets'][0]['markerExamples'][0]['asciiToken'])

    def test_native_metadata_distinguishes_static_encounters_runtime_squads_and_pve_request(self):
        types = self.audit['nativeMetadata']['types']
        static = {f['name'] for f in types['CampaignNodeEncounter']['fields']}
        runtime = {f['name'] for f in types['BattleEncounter']['fields']}
        self.assertIn('EncounterId', static)
        self.assertNotIn('Squad', static)
        self.assertIn('Squad', runtime)
        self.assertIn('IncludePveUnits', {f['name'] for f in types['GameDataRequest']['fields']})
        schema = self.audit['runtimeSchema']
        self.assertIn({'tag': 4, 'name': 'battle_encounter', 'type': 'BattleEncounter', 'repeated': True}, schema['BattleData'])
        self.assertIn({'tag': 2, 'name': 'unit_def_id', 'type': 'string', 'repeated': False}, schema['SquadCell'])
        with self.assertRaises(ValueError):
            native.native_metadata(b'wrong-build')

    def test_archive_rejects_hash_scope_identity_and_duplicate_mapping_changes(self):
        for kind in ('hash', 'scope', 'duplicate-source', 'duplicate-native-missions'):
            archive = copy.deepcopy(self.archive)
            if kind == 'hash':
                archive['records'][0]['record']['sha256'] = '0' * 64
            elif kind == 'scope':
                archive['priorCatalogueCanonicalSha256'] = '0' * 64
            elif kind == 'duplicate-source':
                archive['records'].append(copy.deepcopy(archive['records'][0]))
            else:
                r = archive['records'][0]
                raw = base64.b64decode(r['record']['wireBase64']) * 2
                r['record']['wireBase64'] = base64.b64encode(raw).decode()
                r['record']['sha256'] = native.sha(raw)
                r['record']['bytes'] = len(raw)
                r['campaignIndices'] *= 2
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                cli.generate(archive)
        campaign = self.archive['records'][0]['record']
        raw = base64.b64decode(campaign['wireBase64'])
        with self.assertRaisesRegex(ValueError, 'duplicate native mission'):
            native.mission_records(raw + raw, {m['id'] for m in self.catalogue['missions']}, 'synthetic-duplicate-source')

    def test_wire_bounds_and_singleton_ambiguity_fail_closed(self):
        for raw in (b'\x00', b'\x0a\x04x', b'\x80' * 11, b'\x08' + b'\xff' * 9 + b'\x02', b'\x0f'):
            with self.subTest(raw=raw.hex()), self.assertRaises(ValueError):
                native.wire(raw)
        with patch.object(native, 'MAX_BYTES', 3), self.assertRaises(ValueError):
            native.wire(b'four')
        with self.assertRaises(ValueError):
            native.single(field(1, 1) + field(1, 2), 1, 0)
        with self.assertRaises(ValueError):
            native.text(field(1, 1), 1)

    def test_synthetic_projection_preserves_zero_health_signed_stats_and_privacy(self):
        fixture = envelope()
        before = copy.deepcopy(fixture)
        result = native.capture_projection(fixture, self.catalogue)
        self.assertEqual(fixture, before)
        self.assertEqual('synthetic-test', result['kind'])
        self.assertFalse(result['nativePlayable'])
        row = result['encounters'][0]['cells'][0]
        self.assertEqual((0, DEFINITION, 19, 3), (row['slot'], row['definitionId'], row['level'], row['tier']))
        self.assertEqual('0', row['state']['currentHealth'])
        self.assertEqual(-1, row['state']['abilityStates'][0]['cooldown'])
        self.assertEqual('12300000000', row['battleStats']['entries'][0]['unscaledDecimal'])
        stat = result['definitions'][0]['baseStats']['entries'][0]
        self.assertEqual(('-10000', '-100000000', '-1'), (stat['legacyDecimal'], stat['unscaledDecimal'], stat['scalar']))
        rendered = native.canonical(result)
        self.assertNotIn('PRIVATE_', rendered)
        self.assertNotIn(base64.b64encode(b'PRIVATE_UNKNOWN_CELL').decode(), rendered)
        self.assertEqual(99, row['unknownFields'][0]['tag'])
        self.assertEqual([1, 18], row['knownExcludedFields'])
        self.assertEqual('synthetic_grant', result['grantedAbilityReferences'][0]['id'])
        fingerprint = result.pop('projectionSha256')
        self.assertEqual(fingerprint, native.sha(native.canonical(result).encode()))

    def test_wave_and_cell_order_counts_and_exact_pve_variants_are_retained(self):
        waves = [encounter('1', [cell(3), cell(0, 'PRIVATE_SECOND', VARIANT, False, False)]), encounter('2')]
        result = native.capture_projection(envelope('C01L:M01:N01:4:Mi03', waves, [definition(), definition(VARIANT)]), self.catalogue)
        self.assertEqual(['1', '2'], [e['id'] for e in result['encounters']])
        self.assertEqual([3, 0], [r['slot'] for r in result['encounters'][0]['cells']])
        self.assertEqual({DEFINITION: 1, VARIANT: 1}, result['encounters'][0]['countsByExactDefinition'])
        self.assertEqual(2, result['encounters'][0]['cellCount'])
        unknown = result['encounters'][0]['cells'][1]
        self.assertIsNone(unknown['level']); self.assertIsNone(unknown['state']); self.assertIsNone(unknown['battleStats'])

    def test_capture_rejects_ambiguous_or_incomplete_mission_wave_unit_mappings(self):
        bad = [envelope(waves=[encounter('wrong')]), envelope(waves=[]), envelope(definitions=[]),
               envelope(definitions=[definition(), definition()]), envelope(waves=[encounter(cells=[])]),
               envelope(waves=[encounter(cells=[cell(), cell(0, 'PRIVATE_SECOND')])]),
               envelope(waves=[encounter(cells=[cell(), cell(1)])]),
               envelope(waves=[encounter(cells=[cell(12)])]),
               envelope(waves=[encounter('1'), encounter('2')]),
               envelope('C01L:M01:N01:4:Mi03', [encounter('2'), encounter('1')]),
               envelope('C01SP:M01:N01:4:Mi01')]
        for fixture in bad:
            with self.subTest(index=bad.index(fixture)), self.assertRaises(ValueError):
                native.capture_projection(fixture, self.catalogue)
        fixture = envelope()
        fixture['missionIdentifierBase64'] = base64.b64encode(identifier('C01D:M01:N01:4:Mi01') + field(1, 'C01D')).decode()
        with self.assertRaises(ValueError):
            native.capture_projection(fixture, self.catalogue)

    def test_capture_refuses_full_rpc_account_envelopes_and_unpaired_or_invalid_inputs(self):
        for fixture in [None, [], {**envelope(), 'account': 'PRIVATE_ACCOUNT'},
                        {**envelope(), 'pairedFromSameObservation': False},
                        {**envelope(), 'battleDataBase64': '!invalid!'},
                        {**envelope(), 'kind': 'invented-encounter'}]:
            with self.assertRaises((ValueError, TypeError)):
                native.capture_projection(fixture, self.catalogue)

    def test_dual_state_sources_are_not_silently_prioritized_and_unmatched_state_retained_without_id(self):
        state = field(2, field(1, 'PRIVATE_ENEMY_INSTANCE') + field(8, 10))
        with self.assertRaises(ValueError):
            native.capture_projection(envelope(waves=[encounter(extra_state=state)]), self.catalogue)
        orphan = field(2, field(1, 'PRIVATE_ORPHAN') + field(8, 5))
        result = native.capture_projection(envelope(waves=[encounter(extra_state=orphan)]), self.catalogue)
        self.assertEqual('5', result['encounters'][0]['unmatchedUnitStates'][0]['currentHealth'])
        self.assertNotIn('PRIVATE_', native.canonical(result))

    def test_structural_scanner_positive_control_does_not_become_an_enemy_assignment(self):
        squad = field(1, cell(0, stats=False, state=False))
        found = native.scan_squad_shapes(squad, set())
        self.assertEqual(1, len(found))
        self.assertEqual(DEFINITION, found[0]['definitionId'])
        self.assertIn('side unknown', found[0]['classification'])
        self.assertNotIn('PRIVATE_', native.canonical(found))
        self.assertEqual([], native.scan_squad_shapes(field(24, field(1, DEFINITION)), set()))

    def test_unity_lz4_overlap_and_unityfs_directory_bounds(self):
        self.assertEqual(b'abc', unity_cache.lz4(b'\x30abc', 3))
        self.assertEqual(b'aaaaa', unity_cache.lz4(b'\x10a\x01\x00', 5))
        for raw, size in [(b'\x10a\0\0', 5), (b'\xf0', 0), (b'\x30ab', 3), (b'\x10a', 0)]:
            with self.assertRaises(ValueError):
                unity_cache.lz4(raw, size)
        data = b'PVE_SYNTHETIC'
        info = bytes(16) + struct.pack('>I', 1) + struct.pack('>IIH', len(data), len(data), 0)
        info += struct.pack('>I', 1) + struct.pack('>QQI', 0, len(data), 0) + b'CAB-synthetic\0'
        prefix = b'UnityFS\0' + struct.pack('>I', 6) + b'5.x.x\0test\0'
        length = len(prefix) + 20 + len(info) + len(data)
        raw = prefix + struct.pack('>QIII', length, len(info), len(info), 0) + info + data
        self.assertEqual([('CAB-synthetic', data)], unity_cache.bundle_files(raw))
        with self.assertRaises(ValueError):
            unity_cache.bundle_files(raw[:-1])

    def test_capture_cli_stays_in_owned_namespace_and_labels_synthetic_data(self):
        folder = ROOT / 'work/manual-native-encounters'
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as temporary:
            input_path = Path(temporary) / 'synthetic.json'
            output_path = Path(temporary) / 'projection.json'
            input_path.write_text(native.canonical(envelope()), encoding='utf8')
            result = subprocess.run([sys.executable, 'tools/extract_manual_native_encounters.py', '--capture', str(input_path), '--output', str(output_path)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual('synthetic-test', json.loads(output_path.read_text())['kind'])
            self.assertNotIn('PRIVATE_', output_path.read_text())
        with self.assertRaises(ValueError):
            cli.allowed_output(ROOT / 'engine.js')


if __name__ == '__main__':
    unittest.main()
