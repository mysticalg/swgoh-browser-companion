"""Native preview limit fixtures; all durable session access is prohibited."""
import ast
import copy
import importlib
import inspect
import sys
import types
import unittest
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

store = types.ModuleType('session_store')
store.StoreError = type('StoreError', (RuntimeError,), {})
def prohibited(*args, **kwargs):
    raise AssertionError('Preview fixtures must not access saved sessions')
for name in ('load', 'save', 'save_if_absent', 'forget', 'list_accounts', 'available'):
    setattr(store, name, prohibited)
store.normalize_ally_code = lambda value: str(value).replace('-', '') if value is not None else None
sys.modules['session_store'] = store
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'helper'))

import events
import farming
import energy_refills
from protocol import decode, field

def mission(campaign, node, difficulty, energy, cost, cap=''):
    identifier = field(1, campaign) + field(2, 'M01') + field(3, node) + field(4, difficulty) + field(5, 'Mi01')
    key = f'{campaign}:M01:{node}:{difficulty}:Mi01'
    meta = dict(campaign=campaign, map='M01', node=node, difficulty=difficulty, mission='Mi01',
                nameKey='Fixture node', grind=True, conditionalCost=False, cap=cap, cooldown='',
                cost=[dict(type=8, id=energy, minQuantity=cost, maxQuantity=cost)])
    return key, meta, field(1, identifier) + field(2, 7)

def scope(meta):
    difficulty = {4: 'NORMAL_DIFF', 5: 'HARD_DIFF'}[meta['difficulty']]
    return f"PVE:{meta['campaign']}:{meta['map']}:{difficulty}:{meta['node']}"

def cap(identity, used=0, purchases=0, expiry=300, expires=1):
    return field(1, identity) + field(2, used) + field(3, purchases) + field(4, expiry) + field(5, expires)

def cooldown(identity, expiry):
    return field(1, identity) + field(2, expiry)


class FarmingPreviewLimits(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        enter = self.stack.enter_context
        self.entries = [mission('C01L', 'N01', 4, 'PVE', 6),
                        mission('C01L', 'N02', 5, 'PVE', 8, 'fixture-hard'),
                        mission('C01H', 'N01', 4, 'CANTINAPVE', 10)]
        self.missions = {key: meta for key, meta, _ in self.entries}
        self.drops = {key: ['Fixture drop'] for key, _, _ in self.entries}
        enter(patch.object(farming, 'MISSIONS', self.missions))
        enter(patch.object(farming, 'DROPS', self.drops))
        enter(patch.object(farming, 'localize', side_effect=lambda key: key))
        def prices(*amounts):
            return dict(purchaseCost=[dict(type=3, id='PREMIUM', minQuantity=n, maxQuantity=n) for n in amounts])
        enter(patch.dict(events.CATALOGUE, {'dailyCaps': {
            'fixture-hard': dict(maxActions=3),
            farming.REFILL_CAPS[1]: prices(50, 100, 150),
            farming.REFILL_CAPS[5]: prices(100, 200, 300),
        }}))

    def initial(self, used=3, purchases=0):
        return {
            33: [cap('unrelated', used=99), cap(scope(self.entries[1][1]), used=used),
                 cap(farming.REFILL_CAPS[1], purchases=purchases),
                 cap(farming.REFILL_CAPS[5], purchases=purchases)],
            31: [cooldown('unrelated', 1000), cooldown(scope(self.entries[2][1]), 200)],
            62: [raw for _, _, raw in self.entries],
        }

    def test_each_visited_immutable_limit_row_decodes_once_and_each_energy_quotes_once(self):
        initial = self.initial()
        before = copy.deepcopy(initial)
        original_decode, original_quote = events.decode, farming.refill_quote
        with patch.object(events, 'decode', wraps=original_decode) as decoded, patch.object(farming, 'refill_quote', wraps=original_quote) as quotes:
            rows = farming.nodes(initial, dict(serverTime=100))
        self.assertEqual(Counter(call.args[0] for call in decoded.call_args_list),
                         Counter({raw: 1 for raw in initial[33] + initial[31]}))
        self.assertEqual([call.args[1:] for call in quotes.call_args_list], [(1, 100), (5, 100)])
        self.assertEqual([row['cost'] for row in rows], [6, 8, 10])
        self.assertEqual([row['energyType'] for row in rows], [1, 1, 5])
        self.assertEqual([row['refill']['price'] for row in rows], [50, 50, 100])
        self.assertIsNone(rows[0]['blocked'])
        self.assertIn('Daily attempts used', rows[1]['blocked'])
        self.assertIn('cooldown', rows[2]['blocked'])
        self.assertEqual(initial, before)

    def test_same_snapshot_reprices_and_rechecks_time_on_each_new_call(self):
        initial = self.initial(purchases=1)
        profile = dict(serverTime=250)
        before = farming.nodes(initial, profile)
        self.assertEqual([row['refill']['price'] for row in before], [100, 100, 200])
        self.assertIn('Daily attempts used', before[1]['blocked'])
        self.assertIsNone(before[2]['blocked'])
        profile['serverTime'] = 400
        after = farming.nodes(initial, profile)
        self.assertEqual([row['refill']['price'] for row in after], [50, 50, 100])
        self.assertTrue(all(row['blocked'] is None for row in after))
        self.assertEqual([row['refill']['price'] for row in before], [100, 100, 200])
        initial[33][1] = cap(scope(self.entries[1][1]), used=2, expiry=800)
        initial[33][2] = cap(farming.REFILL_CAPS[1], purchases=2, expiry=800)
        changed = farming.nodes(initial, profile)
        self.assertIsNone(changed[1]['blocked'])
        self.assertEqual(changed[0]['refill']['price'], 150)

    def test_policy_and_unavailable_quotes_are_not_retained_between_calls(self):
        initial = self.initial(purchases=1)
        profile = dict(serverTime=250)
        with energy_refills.policy(dict(autoEnergyRefills=True, energyRefillMax=50, cantinaRefillMax=100)) as policy:
            original = farming.refill_quote
            with patch.object(farming, 'refill_quote', wraps=original) as quotes:
                rows = farming.nodes(initial, profile)
            self.assertEqual(quotes.call_count, 2)
            self.assertTrue(all(row['refill'] is None for row in rows))
            self.assertEqual(set(policy['blocked']), {1, 5})
        with energy_refills.policy(dict(autoEnergyRefills=True, energyRefillMax=100, cantinaRefillMax=200)):
            rows = farming.nodes(initial, profile)
        self.assertEqual([row['refill']['price'] for row in rows], [100, 100, 200])

    def test_returned_quotes_never_alias_each_other_or_cached_source(self):
        quote = dict(price=50, purchases=0, detail=dict(source='fixture'))
        with patch.object(farming, 'refill_quote', return_value=quote) as quotes:
            rows = farming.nodes(self.initial(), dict(serverTime=100))
        self.assertEqual(quotes.call_count, 2)
        rows[0]['refill']['price'] = 999
        rows[0]['refill']['detail']['source'] = 'changed'
        self.assertEqual(rows[1]['refill'], quote)
        self.assertEqual(rows[2]['refill'], quote)
        self.assertEqual(quote, dict(price=50, purchases=0, detail=dict(source='fixture')))

    def test_no_eligible_nodes_do_not_read_time_decode_limits_or_quote(self):
        initial = {33: [b'\x80'], 31: [b'\x80'], 62: []}
        with patch.object(events, 'decode', side_effect=AssertionError('Eager limit decode')), patch.object(farming, 'refill_quote', side_effect=AssertionError('Eager quote')):
            self.assertEqual(farming.nodes(initial, {}), [])
            initial[62] = [self.entries[0][2][:-1] + b'\x01']
            self.assertEqual(farming.nodes(initial, {}), [])

    def test_blocking_first_cap_does_not_decode_later_bad_caps_or_cooldowns(self):
        initial = self.initial()
        for _, meta, _ in self.entries[:2]:
            meta['cap'] = 'fixture-hard'
        initial[62] = initial[62][:2]
        first = cap('fixture-hard', used=3, expiry=500)
        initial[33] = [cap(farming.REFILL_CAPS[1]), first,
                       cap('fixture-hard', used=9, expiry=900), b'\x80']
        initial[31] = [b'\x80']
        original = events.decode
        with patch.object(events, 'decode', wraps=original) as decoded:
            rows = farming.nodes(initial, dict(serverTime=100))
        self.assertEqual(Counter(call.args[0] for call in decoded.call_args_list), Counter({initial[33][0]: 1, first: 1}))
        self.assertTrue(all('Daily attempts used' in row['blocked'] for row in rows))
        self.assertEqual(events.entry_limit(initial, self.entries[0][1], 100)['attemptsUsed'], 3)
        self.assertEqual(events.entry_limit(initial, self.entries[0][1], 100)['resetAt'], 500)

    def test_later_malformed_cooldown_is_visited_only_when_a_later_node_needs_it(self):
        initial = self.initial()
        initial[62] = initial[62][:2]
        initial[33] = [cap(farming.REFILL_CAPS[1])]
        initial[31] = [cooldown(scope(self.entries[0][1]), 500), b'\x80']
        original = farming.refill_quote
        with patch.object(farming, 'refill_quote', wraps=original) as quotes:
            with self.assertRaisesRegex(ValueError, 'Truncated protobuf varint'):
                farming.nodes(initial, dict(serverTime=100))
        self.assertEqual(quotes.call_count, 1)  # first node completed before the bad later row

    def test_bad_first_limit_and_name_failure_keep_original_exception_order(self):
        initial = self.initial()
        initial[33].insert(0, b'\x80')
        with patch.object(farming, 'refill_quote', side_effect=AssertionError('Quote before limit')):
            with self.assertRaisesRegex(ValueError, 'Truncated protobuf varint'):
                farming.nodes(initial, dict(serverTime=100))
        initial[33] = [cap('fixture-hard', used=3), b'\x80']
        self.entries[0][1]['cap'] = 'fixture-hard'
        initial[62] = initial[62][:1]
        failure = RuntimeError('fixture name failure')
        with patch.object(farming, 'localize', side_effect=failure), patch.object(farming, 'refill_quote', side_effect=AssertionError('Quote before name')) as quotes:
            with self.assertRaises(RuntimeError) as caught:
                farming.nodes(initial, dict(serverTime=100))
        self.assertIs(caught.exception, failure)
        quotes.assert_not_called()

    def test_mutable_offline_limit_rows_are_not_used_as_cache_keys(self):
        initial = self.initial()
        initial[33].insert(0, bytearray(field(2, 1)))
        original = events.decode
        with patch.object(events, 'decode', wraps=original) as decoded:
            farming.nodes(initial, dict(serverTime=100))
        self.assertEqual(sum(call.args[0] is initial[33][0] for call in decoded.call_args_list), 3)

    def test_real_idle_loader_refreshes_events_api_before_farming(self):
        statements = ast.parse((ROOT / 'helper' / 'actions.py').read_text(encoding='utf-8')).body
        def is_reload(node, name):
            return isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute) and node.value.func.attr == 'reload' and len(node.value.args) == 1 and isinstance(node.value.args[0], ast.Name) and node.value.args[0].id == name
        index = next(i for i, node in enumerate(statements) if is_reload(node, 'farming'))
        segment = statements[index - 2:index + 1]
        self.assertIsInstance(segment[0], ast.Import)
        self.assertEqual([alias.name for alias in segment[0].names], ['events'])
        self.assertTrue(is_reload(segment[1], 'events'))
        bound = events.entry_limit
        def old_api(initial, mission, now):
            return bound(initial, mission, now)
        with patch.object(events, 'entry_limit', old_api):
            self.assertNotIn('_decode_row', inspect.signature(events.entry_limit).parameters)
            exec(compile(ast.Module(body=segment, type_ignores=[]), 'idle-preview-reload', 'exec'),
                 dict(importlib=importlib, farming=farming))
            self.assertIn('_decode_row', inspect.signature(events.entry_limit).parameters)
            with patch.object(farming, 'MISSIONS', self.missions), patch.object(farming, 'DROPS', self.drops):
                self.assertEqual(len(farming.nodes(self.initial(), dict(serverTime=100))), 3)
            self.assertEqual(old_api(self.initial(), self.entries[1][1], 100)['attemptsUsed'], 3)


if __name__ == '__main__':
    unittest.main()
