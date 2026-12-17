"""Actual enemy-only tier4 inputs with a synthetic party; no live result claim."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from dataclasses import replace
import json
import unittest

from test_coliseum_upgrades import setUpModule
from test_coliseum_combat_runtime import fixture
from test_coliseum_combat_environment import actual
import test_coliseum_runtime_inputs as wire
import coliseum_combat_environment as environment
import coliseum_combat_plan as plans
import coliseum_combat_runtime as runner
import coliseum_data_qualification as qualification
import coliseum_roster as roster
from protocol import decode, field

SOURCE = json.loads((Path(__file__).parent/'fixtures/coliseum-pirateatst-tier4.json').read_text())


def enemy_battle():
    encounter = SOURCE['enemyEncounters'][0]
    squad = b''
    for cell in encounter['cells']:
        controls = cell['statControls']
        stats = field(7, wire.stats(cell['battleStats']))
        stats += field(8, cell['level']) + field(9, cell['gear'])
        stats += field(15, controls['relicTier']) + field(23, controls['eraLevel'])
        squad += field(1, field(1, cell['id']) + field(2, cell['definition'])
            + field(3, cell['slot']) + field(6, stats)
            + field(11, int(cell['deathRequiredForEncounter'])) + field(12, cell['role']))
    for tag, key in ((3,'tactic'),(4,'squadType'),(5,'weightSet')):
        squad += field(tag, encounter['targeting'][key])
    return (field(1, wire.SEED) + field(9, 7) + field(10, 0)
        + field(4, field(1, squad) + field(3, encounter['id']))
        + b''.join(field(11, wire.definition(row)) for row in SOURCE['definitions']))


class PirateRuntimeTests(unittest.TestCase):
    def test_real_enemy_constructor_and_native_death_timing_finish_a_synthetic_encounter(self):
        era = 'ERA11_ROGUEONE'
        schedule = roster.ERAS[era]
        window = next(row for row in schedule['schedule']
            if schedule['bosses'][row['bossIndex']]['identifier']['campaignNodeId'] == 'PIRATEATST'
            and int(row['startTime']) >= int(schedule['unitRelease']['MOROFF']))
        now = int(window['startTime']) // 1000 + 60
        initial, _ = fixture(era_level=30)
        held = decode(initial[84][0])
        held[2] = [field(1, field(1, 'ERA:COLISEUM:NORMAL_DIFF:PIRATEATST')
            + field(2, 3) + field(6, window['eraDayIndex']))]
        initial[84] = [b''.join(field(tag, value) for tag, rows in held.items() for value in rows)]
        planned = plans.plan(initial, now)
        self.assertIsNotNone(planned, plans.status(initial, now))
        proof = qualification.boss_catalogue('PIRATEATST')
        metadata, segment = proof['metadataVersion'], next(iter(proof['segments']))
        values = actual()
        values['source'] = replace(values['source'], metadata_version=metadata, segmented_content_version=segment)
        for key in ('combat_settings','finish'):
            row = values[key]
            values[key] = type(row)(row.version,metadata,row.values,segment)
        configured = environment.bind(planned, **values)
        result = runner.run(enemy_battle(),planned['squad'],initial,now,planned['mission'],
                            **configured.run_options(),max_turns=150,max_actions=2000)
        self.assertTrue(result['prepared'], result['blockers'])
        self.assertTrue(result['completedEncounter'], result['blockers'])
        self.assertEqual(result['blockers'], [])
        self.assertIn(result['encounterStatus'], (2,3))
        self.assertGreater(result['score'], 0)
        self.assertLessEqual(result['score'], 120000)
        self.assertFalse(result['resultSubmitted'])
        runtime = result['runtime']
        self.assertEqual(len(runtime.units), 6)
        self.assertEqual(runtime.native_death_wait_profiles['pirate-atst'].wait_duration, 1.5)
        self.assertEqual(runtime.native_coliseum_death_evidence['pirate-atst']['assetPrefab'], 'char_atst_boss_pre')


if __name__ == '__main__':
    unittest.main()
