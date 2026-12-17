"""Passive observer tests. Every battle packet below is SYNTHETIC.
No helpers, sessions, installed data, RPCs, polling or live captures are used.
"""
import ast
import base64
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
MODULES = ROOT / 'manual-battle/native-encounters'
sys.path.insert(0, str(MODULES))
import extractor as native
import observer

MISSION = 'C01D:M01:N01:4:Mi01'
SECOND_MISSION = 'C01L:M01:N01:4:Mi01'  # same numeric encounter ID; pairing still matters
ELITE = 'PVE_SYNTHETIC_DROID:ELITE'
BOSS = 'PVE_SYNTHETIC_DROID:BOSS'


def integer(value):
    value &= (1 << 64) - 1
    encoded = bytearray()
    while value > 127:
        encoded.append((value & 127) | 128); value >>= 7
    encoded.append(value)
    return bytes(encoded)


def field(tag, value):
    if isinstance(value, str):
        value = value.encode()
    if isinstance(value, int):
        return integer(tag * 8) + integer(value)
    return integer(tag * 8 + 2) + integer(len(value)) + value


def mission_bytes(mission=MISSION):
    campaign, map_id, node, difficulty, name = mission.split(':')
    return field(1, campaign) + field(2, map_id) + field(3, node) + field(4, int(difficulty)) + field(5, name)


def unit(identity=ELITE):
    return (field(1, identity) + field(2, 'unit.char_synthetic_pre') + field(26, 'PVE_SYNTHETIC_DROID')
            + field(33, 'synthetic_progression')
            + field(50, field(19, field(3, 1) + field(6, 12300000000)))
            + field(59, field(1, 'synthetic_basic') + field(4, -1))
            + field(61, field(1, 'synthetic_special')) + field(199, 'PRIVATE_UNKNOWN_DEFINITION'))


def cell(identity=ELITE, slot=0, health=0, stats=True, instance='PRIVATE_INSTANCE', percent=None):
    result = field(1, instance) + field(2, identity) + field(3, slot) + field(18, 'PRIVATE_OWNED_INHERITANCE')
    if stats:
        controls = (field(8, 19) + field(9, 3) + field(11, field(1, 'synthetic_skill') + field(2, 4))
                    + field(7, field(19, field(3, 1) + field(6, 0))) + field(14, 'PRIVATE_STAT_INSTANCE')
                    + field(19, 0) + field(22, 'synthetic_override') + field(200, 'PRIVATE_UNKNOWN_STAT'))
        result += field(6, controls)
    if health is not None or percent is not None:
        state = field(1, instance) + field(6, field(1, 'synthetic_special') + field(2, -1))
        if health is not None:
            state += field(8, health)
        if percent is not None:
            state += field(5, percent)
        result += field(15, state)
    return result + field(99, 'PRIVATE_UNKNOWN_CELL')


def packet(*, variant=ELITE, health=0, stats=True, cells=None, encounters=None, definitions=None,
           orphan=False, seed=123, reward='PRIVATE_REWARD', instance='PRIVATE_INSTANCE', percent=None):
    if cells is None:
        cells = [cell(variant, health=health, stats=stats, instance=instance, percent=percent)]
    if encounters is None:
        squad = b''.join(field(1, value) for value in cells) + field(3, 2) + field(5, 'synthetic_target_set')
        encounter = field(1, squad) + field(3, '1')
        if orphan:
            encounter += field(2, field(1, 'PRIVATE_UNMATCHED_OWNED_INSTANCE') + field(8, 987654321))
        encounters = [encounter]
    if definitions is None:
        definitions = [unit(variant)]
    return (field(1, seed) + field(9, seed + 1) + field(10, 0)
            + b''.join(field(4, e) for e in encounters) + b''.join(field(11, d) for d in definitions)
            + field(6, field(1, reward)) + field(12, field(1, 'synthetic_grant') + field(2, 'synthetic_grant_rule'))
            + field(999, 'PRIVATE_UNKNOWN_TOP'))


def provenance(identifier, data, kind='synthetic-test', source='synthetic-fixture'):
    marker = object()
    return {'schema': 1, 'kind': kind, 'source': source, 'pairedFromSameObservation': True,
            'requestMarker': marker, 'responseMarker': marker,
            'missionIdentifierSha256': hashlib.sha256(identifier).hexdigest(),
            'battleDataSha256': hashlib.sha256(data).hexdigest()}


def observe(buffer, *, identifier=None, data=None, marker=None, **options):
    identifier = mission_bytes() if identifier is None else identifier
    data = packet() if data is None else data
    marker = provenance(identifier, data) if marker is None else marker
    return buffer.observe(mission_identifier=identifier, battle_data=data,
                          successful=True, provenance=marker, **options)


class PassiveObserverTests(unittest.TestCase):
    def test_import_is_silent_passive_and_has_no_runtime_or_network_imports(self):
        source = (MODULES / 'observer.py').read_text(encoding='utf8')
        imports = []
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imports.append(node.module or '')
        self.assertTrue(set(imports) <= {'base64', 'collections', 'hashlib', 'json', 'pathlib', 're', '', 'extractor'})
        check = subprocess.run([sys.executable, '-B', '-c',
            "import sys,io,contextlib;from pathlib import Path;sys.dont_write_bytecode=True;"
            "sys.path.insert(0,sys.argv[1]);"
            "Path.read_bytes=lambda *a,**k:(_ for _ in ()).throw(AssertionError('data read at import'));"
            "Path.write_bytes=lambda *a,**k:(_ for _ in ()).throw(AssertionError('write at import'));"
            "capture=io.StringIO();"
            "exec('with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):\\n import observer'.replace('\\\\n','\\n'));"
            "assert capture.getvalue()==''", str(MODULES)], capture_output=True, text=True)
        self.assertEqual(0, check.returncode, check.stderr)
        public_import = subprocess.run([sys.executable, '-B', '-c',
            "from importlib import import_module; Observer=import_module('manual-battle.native-encounters.observer').PassiveBattleStartObserver;"
            "assert Observer().diagnostics()['retainedRecords']==0"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(0, public_import.returncode, public_import.stderr)
        self.assertEqual('', public_import.stdout)

    def test_labelled_synthetic_projection_retains_native_fields_but_never_playability(self):
        buffer = observer.PassiveBattleStartObserver()
        result = observe(buffer)
        self.assertEqual(('accepted', 'recorded'), (result['status'], result['code']))
        record = result['record']; projected = record['projection']
        self.assertEqual('synthetic-test', projected['kind'])
        self.assertEqual('synthetic-fixture', record['provenance']['source'])
        self.assertFalse(record['nativePlayable']); self.assertFalse(projected['nativePlayable'])
        self.assertEqual(MISSION, projected['missionId'])
        enemy = projected['encounters'][0]['cells'][0]
        self.assertEqual((ELITE, 19, 3), (enemy['definitionId'], enemy['level'], enemy['tier']))
        self.assertEqual(0, enemy['statControls']['skipStatsOverwrite'])
        self.assertEqual('synthetic_override', enemy['statControls']['overrideAllStatsTable'])
        self.assertEqual(-1, enemy['state']['abilityStates'][0]['cooldown'])
        content_id = projected.pop('projectionSha256')
        self.assertEqual(content_id, hashlib.sha256(native.canonical(projected).encode()).hexdigest())
        self.assertEqual(record['contentId'], content_id)

    def test_replay_is_unchanged_deduplicated_and_does_not_refresh_fifo_or_metadata(self):
        buffer = observer.PassiveBattleStartObserver(max_records=2)
        first = observe(buffer); before = buffer.diagnostics()
        data = packet(); marker = provenance(mission_bytes(), data)
        original_marker_values = dict(marker)
        replay = observe(buffer, data=data, marker=marker)
        self.assertEqual('duplicate', replay['status'])
        self.assertEqual(first['record'], replay['record'])
        self.assertEqual(before, buffer.diagnostics())
        self.assertEqual(original_marker_values, marker)
        replay['record']['projection']['missionId'] = 'PRIVATE_MUTATION'
        detached = buffer.records(); detached[0]['contentId'] = 'changed'
        self.assertEqual(first['record'], buffer.records()[0])
        observe(buffer, data=packet(variant=BOSS))
        observe(buffer)  # duplicate must not make the oldest record newest
        third = observe(buffer, data=packet(health=17))
        self.assertEqual(1, third['evicted'])
        self.assertNotIn(first['record']['contentId'], [r['contentId'] for r in buffer.records()])

    def test_seed_reward_and_instance_changes_do_not_create_durable_private_identities(self):
        buffer = observer.PassiveBattleStartObserver()
        first = observe(buffer)
        replay = observe(buffer, data=packet(seed=999, reward='PRIVATE_OTHER_REWARD', instance='PRIVATE_OTHER_INSTANCE'))
        self.assertEqual('duplicate', replay['status'])
        self.assertEqual(first['record'], replay['record'])

    def test_pairing_markers_digests_and_retained_cross_mission_binding_are_required(self):
        buffer = observer.PassiveBattleStartObserver()
        identifier = mission_bytes(); data = packet(); marker = provenance(identifier, data)
        mixed_marker = dict(marker); mixed_marker['responseMarker'] = object()
        self.assertEqual('unpaired_observation', observe(buffer, marker=mixed_marker)['code'])
        unrelated = mission_bytes(SECOND_MISSION)
        self.assertEqual('pair_digest_mismatch', observe(buffer, identifier=unrelated, marker=marker)['code'])
        self.assertEqual('accepted', observe(buffer)['status'])
        # Freshly recomputed hashes do not permit rebinding the same retained
        # runtime response to another mission with the same numeric wave ID.
        self.assertEqual('pairing_conflict', observe(buffer, identifier=unrelated)['code'])
        self.assertEqual(1, buffer.diagnostics()['retainedRecords'])

    def test_missing_unsuccessful_and_unsupported_inputs_return_safe_structured_reasons(self):
        buffer = observer.PassiveBattleStartObserver()
        self.assertEqual('missing_success_confirmation', buffer.observe()['code'])
        self.assertEqual('unsuccessful_observation', buffer.observe(successful=False)['code'])
        self.assertEqual('missing_native_bytes', buffer.observe(successful=True)['code'])
        self.assertEqual('missing_pairing', buffer.observe(successful=True, mission_identifier=mission_bytes(), battle_data=packet())['code'])
        unsupported = mission_bytes('C01SP:M01:N01:4:Mi01')
        self.assertEqual('unsupported_mission', observe(buffer, identifier=unsupported)['code'])
        self.assertEqual('missing_runtime_encounters', observe(buffer, data=packet(encounters=[]))['code'])
        self.assertEqual('missing_runtime_definitions', observe(buffer, data=packet(definitions=[]))['code'])
        self.assertEqual('invalid_input_type', buffer.observe(successful=True, mission_identifier='PRIVATE_TEXT', battle_data=b'data')['code'])
        marker = provenance(mission_bytes(), packet()); marker['account'] = 'PRIVATE_ACCOUNT'
        result = observe(buffer, marker=marker)
        self.assertEqual('invalid_provenance', result['code']); self.assertNotIn('PRIVATE_', json.dumps(result))
        marker = provenance(mission_bytes(), packet()); marker['source'] = 'enemy-preview-guess'
        self.assertEqual('unsupported_source', observe(buffer, marker=marker)['code'])
        marker = provenance(mission_bytes(), packet()); marker['kind'] = 'existing-local-observation'
        self.assertEqual('unsupported_source', observe(buffer, marker=marker)['code'])
        self.assertEqual(0, buffer.diagnostics()['retainedRecords'])
        with patch.object(native, 'scope', side_effect=OSError('PRIVATE_PATH_DETAIL')):
            unavailable = observer.PassiveBattleStartObserver()
        self.assertEqual('missing_catalogue', observe(unavailable)['code'])
        self.assertFalse(unavailable.diagnostics()['catalogueAvailable'])

    def test_strict_importer_guards_remain_in_force(self):
        for data in [packet(cells=[cell(), cell(slot=0, instance='PRIVATE_SECOND')]),
                     packet(definitions=[unit(), unit()]), b'\x00', packet(encounters=[field(3, '2')])]:
            buffer = observer.PassiveBattleStartObserver()
            result = observe(buffer, data=data)
            self.assertEqual('error', result['status'])
            self.assertEqual(0, buffer.diagnostics()['retainedRecords'])
        multi = mission_bytes('C01L:M01:N01:4:Mi03')
        self.assertEqual('invalid_native_input', observe(observer.PassiveBattleStartObserver(), identifier=multi)['code'])

    def test_input_field_record_and_configuration_limits_reject_without_eviction(self):
        for config in [{'max_records': 0}, {'max_records': True}, {'max_total_bytes': 1},
                       {'max_records': 65}, {'max_record_bytes': 2 ** 21}, {'max_wire_fields': 40001}]:
            with self.subTest(config=config), self.assertRaises(ValueError):
                observer.PassiveBattleStartObserver(**config)
        small_input = observer.PassiveBattleStartObserver(max_input_bytes=256)
        self.assertEqual('input_size_limit', observe(small_input)['code'])
        fields = observer.PassiveBattleStartObserver(max_wire_fields=16)
        self.assertEqual('field_limit', observe(fields)['code'])
        too_small = observer.PassiveBattleStartObserver(max_record_bytes=1024)
        self.assertEqual('record_size_limit', observe(too_small)['code'])
        self.assertEqual(0, too_small.diagnostics()['retainedBytes'])
        normal = observer.PassiveBattleStartObserver(); observed = observe(normal)
        size = observed['retainedBytes']
        buffer = observer.PassiveBattleStartObserver(max_record_bytes=size, max_total_bytes=size * 2)
        first = observe(buffer)
        before = buffer.records()
        oversize = packet(definitions=[unit() + field(99, 'PRIVATE_UNKNOWN')] )
        # Many distinct unknown descriptors enlarge the sanitized record while
        # their raw contents still cannot enter it.
        oversize += b''.join(field(1000 + i, 'PRIVATE_UNKNOWN') for i in range(20))
        self.assertEqual('record_size_limit', observe(buffer, data=oversize)['code'])
        self.assertEqual(before, buffer.records())
        self.assertEqual(first['retainedBytes'], buffer.diagnostics()['retainedBytes'])

    def test_total_byte_retention_and_clear_are_bounded(self):
        probe = observer.PassiveBattleStartObserver(); size = observe(probe)['retainedBytes']
        buffer = observer.PassiveBattleStartObserver(max_records=16, max_record_bytes=size + 128, max_total_bytes=size + 256)
        first = observe(buffer)
        second = observe(buffer, data=packet(health=1))
        self.assertEqual(1, second['evicted'])
        self.assertEqual(1, len(buffer.records()))
        self.assertLessEqual(buffer.diagnostics()['retainedBytes'], size + 256)
        self.assertNotEqual(first['record']['contentId'], second['record']['contentId'])
        buffer.clear(); buffer.clear()
        self.assertEqual((0, 0), (buffer.diagnostics()['retainedRecords'], buffer.diagnostics()['retainedBytes']))
        self.assertEqual('accepted', observe(buffer)['status'])

    def test_absent_zero_fields_and_unassigned_owned_states(self):
        zero = observe(observer.PassiveBattleStartObserver())['record']['projection']['encounters'][0]['cells'][0]
        absent = observe(observer.PassiveBattleStartObserver(), data=packet(health=None, stats=False))['record']['projection']['encounters'][0]['cells'][0]
        self.assertEqual('0', zero['state']['currentHealth'])
        self.assertEqual('0', zero['battleStats']['entries'][0]['unscaledDecimal'])
        self.assertIsNone(absent['state']); self.assertIsNone(absent['battleStats']); self.assertIsNone(absent['level'])
        result = observe(observer.PassiveBattleStartObserver(), data=packet(orphan=True))
        wave = result['record']['projection']['encounters'][0]
        self.assertEqual([], wave['unmatchedUnitStates']); self.assertEqual(1, wave['unmatchedUnitStatesOmitted'])
        self.assertNotIn('987654321', json.dumps(result))

    def test_private_unknown_values_never_survive_in_records_diagnostics_or_export(self):
        buffer = observer.PassiveBattleStartObserver()
        result = observe(buffer)
        self.assertNotIn('PRIVATE_', json.dumps([result, buffer.records(), buffer.diagnostics()]))
        self.assertNotIn(base64.b64encode(b'PRIVATE_UNKNOWN_CELL').decode(), json.dumps(result))
        enemy = result['record']['projection']['encounters'][0]['cells'][0]
        self.assertEqual(99, enemy['unknownFields'][0]['tag'])
        self.assertNotIn('wireBase64', json.dumps(result))
        with patch.object(native, 'capture_projection', side_effect=RuntimeError('PRIVATE_FAILURE_DETAIL')):
            error = observe(buffer)
        self.assertEqual('observer_error', error['code']); self.assertNotIn('PRIVATE_', json.dumps(error))
        malformed = observe(observer.PassiveBattleStartObserver(), data=packet(percent='PRIVATE_CREDENTIAL'))
        self.assertEqual('unsupported_numeric_state', malformed['code']); self.assertNotIn('PRIVATE_', json.dumps(malformed))

    def test_opt_in_workspace_export_is_bounded_exclusive_and_contains_only_safe_records(self):
        buffer = observer.PassiveBattleStartObserver(); observe(buffer)
        folder = ROOT / 'work/manual-native-observer'; folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as temporary:
            target = Path(temporary) / 'nested/records.json'
            self.assertFalse(target.exists())
            result = buffer.export(target)
            self.assertEqual('exported', result['status'])
            encoded = target.read_bytes(); document = json.loads(encoded)
            self.assertEqual(hashlib.sha256(encoded).hexdigest(), result['sha256'])
            self.assertEqual(buffer.records(), document['records'])
            self.assertFalse(document['nativePlayable'])
            self.assertNotIn(b'PRIVATE_', encoded)
            self.assertNotIn(b'missionIdentifierSha256', encoded); self.assertNotIn(b'battleDataSha256', encoded)
            self.assertLessEqual(result['bytes'], buffer.diagnostics()['limits']['max_total_bytes'] + 256)
            self.assertEqual('export_exists', buffer.export(target)['code'])
            self.assertEqual(encoded, target.read_bytes())
            for forbidden in [ROOT / 'engine.json', folder / '../elsewhere.json', Path(temporary) / 'records.txt', '//not-a-workspace/share/x.json']:
                self.assertEqual('export_path', buffer.export(forbidden)['code'])

    def test_export_rejects_links_and_cleans_its_own_partial_write(self):
        buffer = observer.PassiveBattleStartObserver(); observe(buffer)
        folder = ROOT / 'work/manual-native-observer'; folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as temporary:
            target = Path(temporary) / 'blocked.json'
            with patch.object(Path, 'is_symlink', return_value=True):
                self.assertEqual('export_path', buffer.export(target)['code'])
            self.assertFalse(target.exists())
            original_open = Path.open
            class BrokenWriter:
                def __enter__(self):
                    self.stream = original_open(target, 'xb')
                    return self
                def write(self, data):
                    self.stream.write(data[:10])
                    raise OSError('PRIVATE_FILESYSTEM_DETAIL')
                def __exit__(self, *args):
                    self.stream.close()
            with patch.object(Path, 'open', return_value=BrokenWriter()):
                result = buffer.export(target)
            self.assertEqual('export_failed', result['code']); self.assertNotIn('PRIVATE_', json.dumps(result))
            self.assertFalse(target.exists())


if __name__ == '__main__':
    unittest.main()
