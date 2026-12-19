"""Transactional copies preserve mutable trace and gameplay alias semantics."""
import sys
import unittest
from copy import deepcopy
import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
from journey_observations import ObservationTrace,copy_observations
import journey_combat as combat


class ObservationCopies(unittest.TestCase):
    def test_nested_shared_and_cyclic_values_match_deepcopy(self):
        shared = dict(values=[1, 'a', True, None, b'bytes'])
        source = [dict(action='test', payload=shared), dict(payload=shared)]
        shared['cycle'] = source
        clone = copy_observations(source, {})
        self.assertIs(clone[0]['payload'], clone[1]['payload'])
        self.assertIs(clone[0]['payload']['cycle'], clone)
        self.assertIsNot(clone[0]['payload'], shared)
        clone[0]['payload']['values'].append(2)
        self.assertEqual(shared['values'], [1, 'a', True, None, b'bytes'])

    def test_unknown_object_uses_its_original_deepcopy_protocol(self):
        class Custom:
            def __deepcopy__(self, memo):
                return dict(native_protocol=True)
        self.assertEqual(copy_observations([Custom()], {}), [dict(native_protocol=True)])

    def test_runtime_trace_aliases_and_gameplay_are_isolated_on_failed_shadow(self):
        data = dict(version='test', effect={})
        stats = dict.fromkeys(map(str, range(1, 63)), 0)
        stats['1'] = 100
        unit = combat.CombatUnit('a', 'player', health=100, stats=stats)
        runtime = combat.CombatRuntime([unit], data)
        runtime.trace.append(dict(action='diagnostic', live_stats=unit.stats, nested=[dict(value=4)]))
        runtime.trace.append(dict(action='other', same_nested=runtime.trace[0]['nested']))
        runtime._active_tape = combat.SeededAbilityDecisions(None, runtime.trace)
        shadow = runtime._copy()
        self.assertIs(shadow.data, runtime.data)
        self.assertIs(shadow._active_tape.trace, shadow.trace)
        self.assertEqual(shadow.trace[0]['live_stats'], shadow.units['a'].stats)
        with self.assertRaises(TypeError):
            shadow.trace[0]['nested'][0]['value'] = 99
        shadow.units['a'].stats['1'] = 5
        shadow.trace.append(dict(action='failed attempt'))
        self.assertEqual(runtime.trace[0]['nested'][0]['value'], 4)
        self.assertEqual(runtime.units['a'].stats['1'], 100)
        self.assertEqual(len(runtime.trace), 2)

    def test_append_snapshots_values_once_and_forks_json_compatible_history(self):
        current = {'targets': ['a'], 'state': {'health': 100}}
        trace = ObservationTrace()
        trace.append(current)
        current['targets'].append('b')
        current['state']['health'] = 3
        shadow = deepcopy(trace)
        shadow.append({'next': True})
        self.assertEqual(json.loads(json.dumps(trace)), [{'targets': ['a'], 'state': {'health': 100}}])
        self.assertEqual(len(shadow), 2)
        self.assertEqual(len(trace), 1)
        self.assertIs(shadow[0], trace[0])
        with self.assertRaises(TypeError):
            shadow[0]['targets'].append('changed history')

    def test_unknown_nested_mutable_diagnostic_objects_are_still_isolated(self):
        class Unknown:
            def __init__(self):self.values = [1]
        trace = ObservationTrace()
        trace.append({'object': Unknown()})
        shadow = deepcopy(trace)
        shadow[0]['object'].values.append(2)
        self.assertEqual(trace[0]['object'].values, [1])

    def test_shared_memo_preserves_existing_immutable_catalogue_alias(self):
        catalogue = {'definition': ['unchanged']}
        source = [dict(data=catalogue)]
        clone = copy_observations(source, {id(catalogue): catalogue})
        self.assertIs(clone[0]['data'], catalogue)


if __name__ == '__main__':
    unittest.main()
