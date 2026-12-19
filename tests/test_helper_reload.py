"""Feature refresh keeps linked sessions and does not fetch account state."""
import threading
import types
import unittest
from unittest.mock import Mock, patch

import helper_reload


class HelperReloadTests(unittest.TestCase):
    def server(self):
        session = types.SimpleNamespace(_initial={'held': True}, account=Mock(side_effect=AssertionError('No account reads')))
        return types.SimpleNamespace(lock=threading.RLock(), state=dict(session=session, profile={'cached': True}, busy=True))

    def test_refresh_preserves_linked_class_and_rebuilds_cached_preview_only(self):
        class Previous:
            rpc = active = account = enrich_profile = lambda *args: None
        class Latest:
            rpc = active = account = enrich_profile = lambda *args: True
        protocol = types.SimpleNamespace(Session=Previous)
        actions = types.SimpleNamespace(enrich=Mock())
        server = self.server()
        def reload(module):
            if module is protocol:
                module.Session = Latest
            return module
        with patch.dict('sys.modules', protocol=protocol), patch.object(helper_reload.importlib, 'reload', side_effect=reload), \
                patch.object(helper_reload.importlib, 'import_module', return_value=actions):
            helper_reload.run(server)
        self.assertIs(protocol.Session, Previous)
        self.assertIs(Previous.rpc, Latest.rpc)
        actions.enrich.assert_called_once_with(server.state['session']._initial, server.state['profile'])
        server.state['session'].account.assert_not_called()
        self.assertFalse(server.state['busy'])
        self.assertIsNone(server.state['error'])

    def test_failure_reports_location_without_exception_values(self):
        server = self.server()
        log = types.SimpleNamespace(emit=Mock())
        with patch.dict('sys.modules', protocol=None, operation_log=log), \
                patch.object(helper_reload.importlib, 'import_module', side_effect=ValueError('private-account-value')):
            helper_reload.run(server)
        self.assertFalse(server.state['busy'])
        self.assertIn('actions: ValueError', server.state['error'])
        self.assertNotIn('private-account-value', server.state['error'])
        self.assertNotIn('private-account-value', str(log.emit.call_args))


if __name__ == '__main__':
    unittest.main()
