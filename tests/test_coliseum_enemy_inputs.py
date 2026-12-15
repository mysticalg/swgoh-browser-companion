"""Captured replacement stats and Era metadata, with no account requests."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

import coliseum_enemy_inputs as inputs


def fixture():
    captured = json.loads((Path(__file__).parent / 'fixtures' / 'coliseum-dryax-tier1.json').read_text(encoding='utf8'))
    return dict(battleType=11, definitions=captured['definitions'], encounters=captured['enemyEncounters'])


class EnemyInputs(unittest.TestCase):
    def terentatek(self):
        captured=json.loads((Path(__file__).parent/'fixtures/coliseum-terentatek-tier1.json').read_text())
        return dict(battleType=11,definitions=captured['definitions'],encounters=captured['enemyEncounters'])

    def test_actual_single_terentatek_uses_only_supplied_replacement_stats(self):
        state=self.terentatek();before=deepcopy(state);report=inputs.resolve(state)
        self.assertTrue(report['nativeKnown'],report)
        self.assertEqual(len(report['units']),1)
        row=report['units'][0]
        self.assertEqual(row['definition'],'PVE_TERENTATEK:COLISEUM_NORMAL')
        self.assertEqual((row['nativeEraLevel'],row['unitInput']['level'],row['unitInput']['gear']),(10,7,2))
        self.assertEqual(len(row['computed']['nativeStats']),62)
        self.assertEqual(tuple(row['computed']['nativeStats'][key] for key in ('1','5','6','7','8','9')),
                         (14000,150,530,530,35,35))
        self.assertEqual(state,before)
        state['definitions'][0]['baseStats']=[dict(id=1,value='999999')]
        state['encounters'][0]['cells'][0]['statControls']['eraLevel']=42
        changed=inputs.resolve(state)
        self.assertTrue(changed['nativeKnown'],changed)
        self.assertEqual(changed['units'][0]['computed'],row['computed'])

    def test_complete_boss_sets_reject_duplicates_mixtures_and_unknown_variants(self):
        original=self.terentatek()
        for change in ('duplicate','mixed','unknown'):
            state=deepcopy(original);cells=state['encounters'][0]['cells']
            if change=='duplicate':cells.append(deepcopy(cells[0]));cells[-1]['id']='another-cell'
            elif change=='mixed':cells.append(deepcopy(fixture()['encounters'][0]['cells'][0]))
            else:cells[0]['definition']='PVE_TERENTATEK:UNQUALIFIED'
            with self.subTest(change=change):self.assertFalse(inputs.resolve(state)['nativeKnown'])

    def test_runtime_membership_guard_requires_exact_original_enemy_and_input_owners(self):
        definition='PVE_TERENTATEK:COLISEUM_NORMAL'
        unit=SimpleNamespace(id='enemy',side='opponent',squad_role=2,unit_class=6,combat_type=1)
        player=SimpleNamespace(id='player',side='player',squad_role=2,unit_class=0,combat_type=1)
        runtime=SimpleNamespace(native_targeting=SimpleNamespace(members=dict(player=['player'],opponent=['enemy'])),
            units=dict(player=player,enemy=unit),native_input_units={
                'player':dict(definition='MOROFF',side='player',role=2,unitClass=0,combatType=1),
                'enemy':dict(definition=definition,side='opponent',role=2,unitClass=6,combatType=1)})
        self.assertTrue(inputs.matches_runtime(runtime,'TERENTATEK'))
        self.assertFalse(inputs.matches_runtime(runtime,'DRYAX'))
        unit.side='player';self.assertFalse(inputs.matches_runtime(runtime,'TERENTATEK'));unit.side='opponent'
        runtime.native_input_units['enemy']['definition']='UNKNOWN'
        self.assertFalse(inputs.matches_runtime(runtime,'TERENTATEK'))

    def test_captured_two_enemies_keep_era_ten_and_exact_sixty_two_queries(self):
        state = fixture()
        before = deepcopy(state)
        report = inputs.resolve(state)
        self.assertTrue(report['nativeKnown'], report)
        self.assertFalse(report['combatReady'])
        expected = {str(key): 0.0 for key in range(1, 63)}
        expected.update({'1': 10500.0, '5': 140.0, '6': 270.0, '7': 270.0,
                         '8': 15.0, '9': 15.0, '10': 30.0, '11': 30.0,
                         '17': inputs.journey_native_stats.f32(.4), '18': .25,
                         '35': .25, '36': .25, '19': inputs.journey_native_stats.f32(-.02),
                         '20': inputs.journey_native_stats.f32(-.02), '51': inputs.journey_native_stats.f32(-.02)})
        self.assertEqual(len(report['units']), 2)
        for row in report['units']:
            self.assertEqual((row['nativeEraLevel'], row['unitInput']['level'], row['unitInput']['gear']), (10, 7, 2))
            self.assertEqual(row['computed']['nativeStats'], expected)
            self.assertEqual((row['initialState']['currentHealth'], row['initialState']['currentProtection']), (10500.0, 0.0))
        self.assertEqual(state, before)

    def test_era_metadata_does_not_change_replacement_queries(self):
        state = fixture()
        original = inputs.resolve(state)
        state['encounters'][0]['cells'][0]['statControls']['eraLevel'] = 42
        changed = inputs.resolve(state)
        self.assertTrue(changed['nativeKnown'], changed)
        self.assertEqual(changed['units'][0]['nativeEraLevel'], 42)
        self.assertEqual(changed['units'][0]['computed'], original['units'][0]['computed'])

    def test_original_definition_base_speed_does_not_leak_into_replacement(self):
        state = fixture()
        for definition in state['definitions']:
            definition['baseStats'] = [dict(id=5, value='999999')]
        report = inputs.resolve(state)
        self.assertTrue(report['nativeKnown'], report)
        self.assertTrue(all(row['computed']['nativeStats']['5'] == 140 for row in report['units']))

    def test_unknown_scaling_and_overwrite_inputs_are_not_silently_dropped(self):
        changes = [dict(multiplier=1.5), dict(multiplierStats=[dict(id=1)]), dict(table='scale'),
                   dict(skipOverwrite=True), dict(statGroups=True), dict(equipment=True),
                   dict(mods=True), dict(relicTier=3), dict(eraLevel=-1), dict(eraLevel=True), dict(extra=1)]
        for change in changes:
            with self.subTest(change=change):
                state = fixture()
                state['encounters'][0]['cells'][0]['statControls'].update(change)
                self.assertFalse(inputs.resolve(state)['nativeKnown'])

    def test_absent_duplicate_and_unknown_stat_encodings_are_rejected(self):
        for change in ('missing', 'duplicate', 'scalar', 'mismatch'):
            with self.subTest(change=change):
                state = fixture();stats = state['encounters'][0]['cells'][0]['battleStats']
                if change == 'missing':stats.clear()
                elif change == 'duplicate':stats.append(deepcopy(stats[0]))
                elif change == 'scalar':stats[0]['scalar'] = 2
                else:stats[0]['legacyDecimal'] += 10000
                self.assertFalse(inputs.resolve(state)['nativeKnown'])

    def test_resume_wrong_boss_and_nonempty_progression_remain_blocked(self):
        for change in ('resume', 'source', 'boss', 'progression', 'missing-definition', 'duplicate-definition'):
            with self.subTest(change=change):
                state = fixture();encounter = state['encounters'][0]
                if change == 'resume':encounter['unitStates'] = [dict(id='enemy-0')]
                elif change == 'source':encounter['cells'][0]['inheritedSource'] = 'other'
                elif change == 'boss':encounter['cells'][0]['definition'] = 'OTHER'
                elif change == 'progression':state['definitions'][0]['progression'] = 'nonempty'
                elif change == 'missing-definition':state['definitions'].clear()
                else:state['definitions'].append(deepcopy(state['definitions'][0]))
                self.assertFalse(inputs.resolve(state)['nativeKnown'])


if __name__ == '__main__':
    unittest.main()
