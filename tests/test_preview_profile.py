"""Pure phase-timer fixtures: no native/session-store imports or requests."""
import ast
import copy
import json
import sys
import tempfile
import threading
import time
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'helper'))
import preview_profile as preview


class PreviewProfile(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.work = Path(self.directory.name)
        self.work_patch = patch.object(preview, '_WORK', self.work)
        self.work_patch.start()
        self.addCleanup(self.work_patch.stop)
        self.assertIsNone(preview._ACTIVE.get())

    def arm(self, contents=''):
        (self.work / preview._FLAG).write_text(contents, encoding='utf-8')

    def report(self):
        return json.loads((self.work / preview._REPORT).read_text(encoding='utf-8'))

    def test_inactive_run_and_measure_preserve_identity_and_read_no_clocks(self):
        value = object()
        calls = []
        def callback(argument, *, setting):
            calls.append((argument, setting))
            return value
        with patch.object(preview, '_clock', side_effect=AssertionError('Inactive clock')):
            self.assertIs(preview.run(callback, 'argument', setting=7), value)
            self.assertIs(preview.measure('farming', callback, 'argument', setting=7), value)
        self.assertEqual(calls, [('argument', 7)] * 2)
        self.assertEqual(list(self.work.iterdir()), [])

    def test_flag_is_consumed_once_and_contents_cannot_choose_report_path(self):
        unexpected = self.work / 'unexpected-output.json'
        self.arm(json.dumps(dict(output=str(unexpected), nonce='flag-secret-marker')))
        value = object()
        self.assertIs(preview.run(lambda: preview.measure('farming', lambda: value)), value)
        self.assertFalse((self.work / preview._FLAG).exists())
        self.assertFalse(unexpected.exists())
        report = (self.work / preview._REPORT).read_bytes()
        with patch.object(preview, '_clock', side_effect=AssertionError('Flag reused')):
            self.assertIs(preview.run(lambda: value), value)
        self.assertEqual((self.work / preview._REPORT).read_bytes(), report)

    def test_atomic_flag_allows_only_one_concurrent_worker_to_collect(self):
        self.arm()
        barrier = threading.Barrier(8)
        lock = threading.Lock()
        callback_count = 0
        def callback():
            nonlocal callback_count
            with lock:
                callback_count += 1
            return 17
        def worker(_):
            barrier.wait(timeout=10)
            return preview.run(lambda: preview.measure('farming', callback))
        writer = preview._write_report
        with patch.object(preview, '_write_report', wraps=writer) as writes, ThreadPoolExecutor(max_workers=8) as executor:
            self.assertEqual(list(executor.map(worker, range(8))), [17] * 8)
        self.assertEqual(writes.call_count, 1)
        self.assertEqual(callback_count, 8)
        self.assertEqual(self.report()['phases'][0]['calls'], 1)

    def test_phase_counts_wall_cpu_and_whole_callback_remainder(self):
        self.arm()
        clocks = [(0, 0), (1, .1), (3, 1.1), (4, 1.2), (5, 1.7),
                  (6, 1.8), (8, 2.8), (10, 3)]
        value = object()
        def callback():
            preview.measure('galacticPower', lambda: None)
            preview.measure('legendUpgrades', lambda: None)
            preview.measure('legendUpgrades', lambda: None)
            return value
        with patch.object(preview, '_clock', side_effect=clocks):
            self.assertIs(preview.run(callback), value)
        report = self.report()
        self.assertEqual(report['callback'], dict(name='enrichProfile', calls=1, wallSeconds=10, threadCPUSeconds=3))
        phases = {row['name']: row for row in report['phases']}
        self.assertEqual(phases['galacticPower'], dict(name='galacticPower', calls=1, wallSeconds=2, threadCPUSeconds=1))
        self.assertEqual(phases['legendUpgrades'], dict(name='legendUpgrades', calls=2, wallSeconds=3, threadCPUSeconds=1.5))
        self.assertEqual(report['outsidePhases'], dict(name='outsideNamedPhases', calls=1, wallSeconds=5, threadCPUSeconds=.5))

    def test_copied_context_in_another_thread_and_after_finish_is_excluded(self):
        self.arm()
        owner = threading.current_thread()
        clock_threads = []
        copied = []
        value = object()
        clock = preview._clock
        def observed_clock():
            clock_threads.append(threading.current_thread())
            return clock()
        def callback():
            context = copy_context()
            copied.append(context)
            with ThreadPoolExecutor(max_workers=1) as executor:
                result = executor.submit(context.run, lambda: preview.measure('questCombat', lambda: value)).result(timeout=10)
            self.assertIs(result, value)
            return preview.measure('farming', lambda: value)
        with patch.object(preview, '_clock', side_effect=observed_clock):
            self.assertIs(preview.run(callback), value)
        self.assertTrue(clock_threads)
        self.assertTrue(all(thread is owner for thread in clock_threads))
        self.assertEqual([row['name'] for row in self.report()['phases']], ['farming'])
        report = (self.work / preview._REPORT).read_bytes()
        with patch.object(preview, '_clock', side_effect=AssertionError('Closed context clock')):
            self.assertIs(copied[0].run(lambda: preview.measure('shopOffers', lambda: value)), value)
        self.assertEqual((self.work / preview._REPORT).read_bytes(), report)

    def test_nested_phases_do_not_double_count_callback_time(self):
        self.arm()
        value = object()
        def callback():
            return preview.measure('farming', lambda: preview.measure('shopOffers', lambda: value))
        with patch.object(preview, '_clock', side_effect=[(0, 0), (1, .1), (3, .9), (4, 1)]) as clock:
            self.assertIs(preview.run(callback), value)
        self.assertEqual(clock.call_count, 4)
        self.assertEqual([row['name'] for row in self.report()['phases']], ['farming'])
        self.assertEqual(self.report()['outsidePhases']['wallSeconds'], 2)

    def test_report_has_only_fixed_names_aggregate_times_and_no_values(self):
        secret = 'ARGUMENT_NONCE_SECRET_0123456789'
        value = dict(nonce=secret)
        self.arm(json.dumps(dict(nonce=secret)))
        def callback(argument):
            preview.measure(secret, lambda: None)  # dynamic labels are never reported
            return preview.measure('farming', lambda data: data, argument)
        self.assertIs(preview.run(callback, value), value)
        encoded = (self.work / preview._REPORT).read_text(encoding='utf-8')
        self.assertNotIn(secret, encoded)
        self.assertNotIn('nonce', encoded)
        report = self.report()
        self.assertEqual(set(report), {'callback', 'phases', 'outsidePhases'})
        self.assertEqual([row['name'] for row in report['phases']], ['farming'])
        self.assertLessEqual(len(report['phases']), len(preview._PHASES))
        for row in [report['callback'], report['outsidePhases'], *report['phases']]:
            self.assertEqual(set(row), {'name', 'calls', 'wallSeconds', 'threadCPUSeconds'})
            self.assertIs(type(row['calls']), int)
            self.assertGreaterEqual(row['calls'], 1)
            self.assertGreaterEqual(row['wallSeconds'], 0)
            self.assertGreaterEqual(row['threadCPUSeconds'], 0)

    def test_callback_base_exceptions_propagate_unchanged_and_context_resets(self):
        for failure in (ValueError('exception-secret'), KeyboardInterrupt('exception-secret'), SystemExit(7), BaseException('exception-secret')):
            with self.subTest(kind=type(failure).__name__):
                self.arm()
                def callback():
                    raise failure
                with self.assertRaises(type(failure)) as caught:
                    preview.run(lambda: preview.measure('questCombat', callback))
                self.assertIs(caught.exception, failure)
                self.assertIsNone(preview._ACTIVE.get())
                self.assertNotIn('exception-secret', (self.work / preview._REPORT).read_text(encoding='utf-8'))
                self.assertEqual(self.report()['phases'][0]['calls'], 1)

    def test_diagnostic_filesystem_failure_preserves_result_or_exception(self):
        value = object()
        self.arm()
        with patch.object(preview.os, 'replace', side_effect=PermissionError('diagnostic-secret')):
            self.assertIs(preview.run(lambda: value), value)
        self.assertFalse((self.work / preview._REPORT).exists())
        self.assertEqual(list(self.work.glob('.preview-profile.*.tmp')), [])
        self.arm()
        failure = BaseException('callback-secret')
        def callback():
            raise failure
        with patch.object(preview, '_write_report', side_effect=OSError('diagnostic-secret')):
            with self.assertRaises(BaseException) as caught:
                preview.run(callback)
        self.assertIs(caught.exception, failure)
        self.assertIsNone(preview._ACTIVE.get())

    def test_unclaimable_flag_and_clock_failures_leave_callback_behavior_intact(self):
        self.arm()
        value = object()
        with patch.object(preview.os, 'rename', side_effect=PermissionError('unreadable flag')), patch.object(preview, '_clock', side_effect=AssertionError('Unexpected clock')):
            self.assertIs(preview.run(lambda: value), value)
        with patch.object(preview, '_clock', side_effect=RuntimeError('clock unavailable')):
            self.assertIs(preview.run(lambda: value), value)
        self.arm()
        failure = BaseException('callback-secret')
        def callback():
            raise failure
        with patch.object(preview, '_clock', side_effect=[(0, 0), RuntimeError('final clock')]):
            with self.assertRaises(BaseException) as caught:
                preview.run(callback)
        self.assertIs(caught.exception, failure)
        self.assertIsNone(preview._ACTIVE.get())

    def test_real_enrichment_cache_hit_leaves_flag_for_next_actual_build(self):
        source = ast.parse((ROOT / 'helper' / 'account_updates.py').read_text(encoding='utf-8'))
        function = next(node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == 'enriched_snapshot')
        events = []
        namespace = dict(copy=copy, time=time, account_planning=types.SimpleNamespace(record=lambda *args: events.append(args[1])))
        exec(compile(ast.Module(body=[function], type_ignores=[]), 'account_updates.py', 'exec'), namespace)
        fake_history = types.ModuleType('telemetry_history')
        fake_history.record_snapshot = lambda _: None
        class Session:
            calls = 0
            def enrich_profile(self, profile):
                self.calls += 1
                return preview.measure('farming', lambda: dict(profile, rendered=True))
        session = Session()
        profile = dict(snapshotRevision='fixture', balanceRevision='fixture')
        session._account_enriched_cache = (('scope', 'fixture', 'fixture', '{}', '{}'), dict(profile, cached=True))
        self.arm()
        with patch.dict(sys.modules, telemetry_history=fake_history):
            self.assertTrue(namespace['enriched_snapshot'](session, profile, 'scope')['cached'])
            self.assertTrue((self.work / preview._FLAG).exists())
            self.assertEqual(session.calls, 0)
            session._account_enriched_cache = None
            self.assertTrue(namespace['enriched_snapshot'](session, profile, 'scope')['rendered'])
        self.assertEqual(session.calls, 1)
        self.assertFalse((self.work / preview._FLAG).exists())
        self.assertEqual(self.report()['phases'][0]['name'], 'farming')
        self.assertIn('previewCacheHits', events)
        self.assertIn('previewBuilds', events)

    def test_actions_field_instrumentation_keeps_values_arguments_and_fixed_stage_counts(self):
        # Use the exact owning function with fake pure builders, without
        # importing the registry or its native/session dependencies.
        source = ast.parse((ROOT / 'helper' / 'actions.py').read_text(encoding='utf-8'))
        function = next(node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == 'enrich')
        reloads = [node for node in source.body if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute) and node.value.func.attr == 'reload' and any(isinstance(arg, ast.Name) and arg.id == 'preview_profile' for arg in node.value.args)]
        self.assertEqual(len(reloads), 1)
        self.assertLess(reloads[0].lineno, function.lineno)
        calls = []
        def build(name, value):
            def callback(*args, **kwargs):
                calls.append((name, args, kwargs))
                return copy.deepcopy(value)
            return callback
        def relic(initial, profile, *, nodes, offers):
            self.assertIs(nodes, profile['farming']);self.assertIs(offers, profile['shopOffers'])
            return [dict(nodes=len(nodes), offers=len(offers))]
        def plans(initial, profile, *, nodes):
            self.assertIs(nodes, profile['farming'])
            return [dict(nodes=len(nodes))]
        namespace = dict(preview_profile=preview,
            smart=types.SimpleNamespace(SNAPSHOT_POLICY='fixture', relic_plan=relic),
            galactic_power=types.SimpleNamespace(attach=build('power', None)),
            protocol=types.SimpleNamespace(first=lambda *args: b'', decode=lambda _: {}, text=lambda *args: 'portrait'),
            free_rewards=types.SimpleNamespace(filter_unavailable=build('free', None)),
            era_arena=types.SimpleNamespace(status=build('era', {})),
            modmanage=types.SimpleNamespace(storage_summary=build('modStorage', {})),
            coliseum=types.SimpleNamespace(status=build('coliseum', {})),
            fleet=types.SimpleNamespace(overview=build('fleet', {}), blueprints=build('blueprints', []), readiness=build('fleetProgress', {})),
            war=types.SimpleNamespace(war_quotes=build('wars', [])),
            smart_battle_sim=types.SimpleNamespace(forecasts=build('battleSimulations', [])),
            guild=types.SimpleNamespace(overview=build('guild', {})),
            farming=types.SimpleNamespace(nodes=build('nodes', [{'id': 'node'}]), refill_quote=build('refill', dict(price=50))),
            shop=types.SimpleNamespace(offers=build('shop', [{'id': 'offer'}])),
            conquest=types.SimpleNamespace(overview=build('conquest', {})),
            legends=types.SimpleNamespace(plans=plans, GOALS=[dict(id='one'), dict(id='two'), dict(id='three')]),
            upgrades=types.SimpleNamespace(quotes=build('upgrades', [])),
            objectives=types.SimpleNamespace(overview=build('objectives', [])),
            questcombat=types.SimpleNamespace(conditions=build('combat', [])))
        exec(compile(ast.Module(body=[function], type_ignores=[]), 'actions.py', 'exec'), namespace)
        initial = dict(nonce='private-fixture-value')
        before = dict(serverTime=100)
        with patch.object(preview, '_clock', side_effect=AssertionError('Unarmed field clock')):
            self.assertIsNone(namespace['enrich'](initial, before))
        self.arm()
        after = dict(serverTime=100)
        self.assertIsNone(preview.run(namespace['enrich'], initial, after))
        self.assertEqual(after, before)
        self.assertEqual(after['portraitId'], 'portrait')
        self.assertEqual(after['relicFarming'], [dict(nodes=1, offers=1)])
        self.assertEqual(after['legendGoals'], [dict(nodes=1)])
        self.assertEqual(after['conquest']['refill'], dict(price=50))
        phases = {row['name']: row for row in self.report()['phases']}
        self.assertEqual(set(phases), preview._PHASES)
        self.assertEqual(phases['legendUpgrades']['calls'], 3)
        self.assertTrue(all(row['calls'] == 1 for name, row in phases.items() if name != 'legendUpgrades'))
        self.assertTrue(all(call[2] == dict(include_daily=True) for call in calls if call[0] == 'objectives'))
        self.assertNotIn('private-fixture-value', (self.work / preview._REPORT).read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
