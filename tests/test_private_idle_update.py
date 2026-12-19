"""Deployment handoff tests use no actual server, accounts, sockets or RPCs."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

PATH = Path(__file__).resolve().parents[1] / 'deploy/private-service/idle_update.py'
SPEC = importlib.util.spec_from_file_location('private_idle_update', PATH)
guard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guard)


def idle(**changes):
    return {'busy': False, 'connected': False, 'savedAccounts': [{}] * 8, **changes}


class IdleUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.data = Path(self.temp.name)
        self.stop = Mock()
        self.quiet = Mock(return_value=True)

    def tearDown(self):
        self.temp.cleanup()

    def run_guard(self, *samples):
        return guard.freeze_and_stop(self.data, Mock(side_effect=samples), self.quiet, self.stop, expected_accounts=8)

    def test_active_jobs_or_connection_are_never_stopped(self):
        for status in (idle(busy=True), idle(connected=True), idle(multiRun={'running': True}), idle(linkStatus={'running': True}), idle(operationProgress={'running': True}), idle(liveControls={'commands': [{'status': 'queued'}]}), idle(savedAccounts=[]), {}):
            with self.subTest(status=status), self.assertRaises(guard.ActiveServiceError):
                self.run_guard(status)
            self.stop.assert_not_called()
            self.assertFalse((self.data / 'maintenance.json').exists())

    def test_already_owned_maintenance_is_not_overwritten(self):
        original = b'{"requested":true,"reason":"other owner"}'
        (self.data / 'maintenance.json').write_bytes(original)
        with self.assertRaises(guard.ActiveServiceError):
            self.run_guard(idle(maintenance={'requested': True}))
        self.assertEqual((self.data / 'maintenance.json').read_bytes(), original)
        self.stop.assert_not_called()

    def test_flag_must_be_visible_before_drain_and_second_idle_check(self):
        original = b'{"requested":false}'
        (self.data / 'maintenance.json').write_bytes(original)
        with self.assertRaises(guard.ActiveServiceError):
            self.run_guard(idle(), idle())
        self.assertEqual((self.data / 'maintenance.json').read_bytes(), original)
        self.quiet.assert_not_called()
        self.stop.assert_not_called()

    def test_no_stop_when_old_handler_does_not_drain_or_job_wins_race(self):
        for quiet, last in ((False, idle()), (True, idle(busy=True))):
            self.quiet.return_value = quiet
            with self.subTest(quiet=quiet), self.assertRaises(guard.ActiveServiceError):
                self.run_guard(idle(), idle(maintenance={'requested': True}), last)
            self.stop.assert_not_called()
            self.assertFalse((self.data / 'maintenance.json').exists())

    def test_success_keeps_service_owned_flag_until_explicit_restore(self):
        original = b'{"requested":false,"reason":"prior"}'
        (self.data / 'maintenance.json').write_bytes(original)
        previous = self.run_guard(idle(), idle(maintenance={'requested': True}), idle())
        self.assertEqual(previous, original)
        self.stop.assert_called_once_with()
        flag = self.data / 'maintenance.json'
        self.assertIn(b'"requested": true', flag.read_bytes())
        if hasattr(guard.os, 'fchown'):
            self.assertEqual((flag.stat().st_uid, flag.stat().st_gid), (self.data.stat().st_uid, self.data.stat().st_gid))
        guard.restore_flag(self.data, previous)
        self.assertEqual(flag.read_bytes(), original)
        self.assertEqual(list(self.data.glob('.idle-update-*')), [])

    def test_stop_error_restores_original_flag_without_retry(self):
        self.stop.side_effect = RuntimeError('fixture stop error')
        with self.assertRaises(RuntimeError):
            self.run_guard(idle(), idle(maintenance={'requested': True}), idle())
        self.stop.assert_called_once_with()
        self.assertFalse((self.data / 'maintenance.json').exists())

    def test_parse_only_established_helper_handlers_not_time_wait_or_other_port(self):
        table = 'header\n0: 0100007F:49B1 0100007F:C001 01 rest\n1: 0100007F:49B1 0100007F:C001 06 rest\n2: 0100007F:0050 0100007F:C001 01 rest\n'
        self.assertEqual(guard.established_connections(table, 18865), 1)
        with self.assertRaises(guard.ActiveServiceError):
            guard.established_connections('header\nmalformed', 18865)


if __name__ == '__main__':
    unittest.main()
