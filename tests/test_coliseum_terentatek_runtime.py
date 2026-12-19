"""Sanitized enemy wire and counterfactual held party; no live attempts."""
from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from test_coliseum_upgrades import setUpModule
import test_coliseum_combat_runtime as shared
import test_coliseum_runtime_inputs as wire_fixture
import coliseum_combat_capture as captures
import coliseum_combat_runtime as runner
import coliseum_data_qualification as qualification
import coliseum_finish as finish
import coliseum_records as records
import coliseum_settings as settings
import journey_combat as combat
import journey_lifecycle as lifecycle
from journey_damage import f32
from protocol import decode, field, first


MISSION = dict(campaign='ERA', map='COLISEUM', node='TERENTATEK', difficulty=4, mission='DIFF01')
ASSET_SHA = '8631188f83aabf210c38c081f88a5381f77887c53eb30736bf54ffe9adce6a6c'


def native_battle():
    source = json.loads((Path(__file__).parent / 'fixtures/coliseum-terentatek-tier1.json').read_text())
    encounter = source['enemyEncounters'][0]
    squad = b''
    for cell in encounter['cells']:
        controls = cell['statControls']
        supplied = field(7, wire_fixture.stats(cell['battleStats']))
        supplied += field(8, cell['level']) + field(9, cell['gear'])
        supplied += field(15, controls['relicTier']) + field(23, controls['eraLevel'])
        encoded = field(1, cell['id']) + field(2, cell['definition']) + field(3, cell['slot'])
        encoded += field(6, supplied) + field(11, int(cell['deathRequiredForEncounter'])) + field(12, cell['role'])
        squad += field(1, encoded)
    squad += field(3, encounter['targeting']['tactic']) + field(4, encounter['targeting']['squadType'])
    squad += field(5, encounter['targeting']['weightSet'])
    result = field(1, wire_fixture.SEED) + field(9, 7) + field(10, 0)
    result += field(4, field(1, squad) + field(3, encounter['id']))
    return result + b''.join(field(11, wire_fixture.definition(row)) for row in source['definitions'])


def party(era_level=None):
    initial, squad = shared.fixture(era_level=era_level)
    decoded = decode(squad)
    decoded[4] = [63]
    return initial, shared.encode_message(decoded)


def options():
    result = shared.ColiseumCombatRuntimeTests().options()
    result.update(settings=shared.current_settings(), finish_settings=shared.current_finish_settings())
    metadata = result['settings'].source_damage
    result['data'] = qualification.current_data(combat.catalogue(), MISSION,
        metadata_version=metadata.metadata_version,
        segmented_content_version=metadata.segmented_content_version)
    return result


class TerentatekRuntime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.executions = {}
        for label, level in (('counterfactual-era100', 100), ('counterfactual-era12-loans18', None)):
            initial, squad = party(level)
            supplied = options()
            result = runner.run(native_battle(), squad, initial, shared.NOW, MISSION, **supplied)
            cls.executions[label] = (initial, squad, supplied, result)
            print('Terentatek offline:', label, {key: result.get(key) for key in
                  ('prepared', 'completedEncounter', 'encounterStatus', 'score', 'turns', 'actions', 'frames', 'blockers')})

    def test_six_actual_factory_actors_use_source_qualified_headless_death_profile(self):
        for initial, squad, supplied, report in self.executions.values():
            with self.subTest(score=report.get('score')):
                self.assertTrue(report['prepared'], report['blockers'])
                runtime = report['runtime']
                self.assertEqual(len(runtime.units), 6)
                opponents = runtime.native_targeting.members['opponent']
                self.assertEqual(len(opponents), 1)
                boss = opponents[0]
                evidence = runtime.native_coliseum_death_evidence[boss]
                self.assertEqual(evidence['definitionPrefab'], 'unit.char_terentatek_col_pre')
                self.assertEqual(evidence['verifiedSourceHashes'], (ASSET_SHA,))
                self.assertTrue(runtime.native_death_wait_profiles[boss].play_sequence)
                self.assertEqual(runtime.native_death_wait_profiles[boss].wait_duration, f32(.15))

    def test_both_strengths_reach_executed_terminal_boundary_and_retained_records(self):
        for label, (initial, squad, supplied, report) in self.executions.items():
            with self.subTest(label=label):
                self.assertTrue(report['completedEncounter'], report['blockers'])
                self.assertIn(report['encounterStatus'], (2, 3))
                self.assertGreater(report['actions'], 0)
                self.assertGreater(report['turns'], 0)
                self.assertGreater(report['score'], 0)
                runtime = report['runtime']
                self.assertEqual(runtime.turn_machine.immediate_state, 42)
                self.assertFalse(runtime._pending_death_lifecycle())
                self.assertTrue(records.records(runtime))
                self.assertFalse(report['resultSubmitted'])

    def test_weak_party_proves_all_twenty_four_actual_simultaneous_death_orders(self):
        report = self.executions['counterfactual-era12-loans18'][3]
        self.assertTrue(report['completedEncounter'], report['blockers'])
        runtime = report['runtime']
        proofs = [row for row in runtime.trace
                  if row.get('action') == 'native simultaneous death frame commutativity verified'
                  and len(row['actors']) == 4]
        self.assertTrue(proofs)
        for proof in proofs:
            self.assertEqual(proof['orders'], 24)
            self.assertTrue(all(combat.death_callbacks.callbacks_complete(runtime.native_death_units[actor])
                                for actor in proof['actors']))

    def test_finish_serializes_executed_score_records_and_six_factory_states(self):
        for label, (initial, squad, supplied, report) in self.executions.items():
            with self.subTest(label=label):
                self.assertTrue(report['completedEncounter'], report['blockers'])
                report = dict(report, runtime=report['runtime']._copy())
                source = supplied['settings']
                values = dict(settings._COMBAT_DEFAULTS, **source.values)
                values = {key: f32(value) if type(settings._COMBAT_DEFAULTS[key]) is float else value
                          for key, value in values.items()}
                combat_settings = settings.CombatSettings(source.source_damage.version, source.metadata_version,
                    values, source.source_damage.segmented_content_version)
                environment = SimpleNamespace(runtime=replace(source, values=values), window=supplied['event_window'],
                    qualification=dict(qualified=True, sourceMission=qualification.qualified_missions('TERENTATEK')['DIFF01']))
                planned = dict(properCombat=True, combatReady=False, mission=dict(MISSION), squad=squad)
                value = finish.complete(report, combat_settings=combat_settings,
                    finish_settings=supplied['finish_settings'], event_window=environment.window,
                    **captures.providers(environment, planned, initial))
                payload = decode(value.payload)
                self.assertEqual(first(decode(first(payload, 12)), 2), report['score'])
                self.assertEqual(len(payload.get(8, [])), len(records.records(report['runtime'])))
                self.assertEqual(value.score, report['score'])
                self.assertFalse(value.can_submit)  # No actual entry or live-clock owner was created.
                self.assertEqual(report['runtime'].initialization_blockers, [])


if __name__ == '__main__':
    unittest.main()
