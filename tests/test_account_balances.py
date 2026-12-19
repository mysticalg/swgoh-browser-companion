import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import account_balances


class AccountBalanceTests(unittest.TestCase):
    def test_all_stale_accounts_refresh_together_without_a_four_account_queue(self):
        import threading
        accounts=[{'allyCode':f'{i:09d}','name':f'Alt {i}'} for i in range(1,7)]
        entered=threading.Barrier(len(accounts));threads=set();guard=threading.Lock()
        class FakeSession:
            def __init__(self,record):self.record=record
            def account(self,compact=True):
                with guard:threads.add(threading.get_ident())
                entered.wait(3)
                return {'allyCode':self.record['allyCode'],'name':'Alt','currencies':[],'energy':[]}
        with patch.object(account_balances.session_store,'load',side_effect=lambda code:{'allyCode':code}),patch.object(account_balances,'Session',FakeSession):
            result=account_balances.fetch(accounts)
        self.assertEqual(len(threads),6);self.assertEqual(len(result['accounts']),6)
        self.assertTrue(all('error' not in row for row in result['accounts']))
    def test_reuses_active_profile_and_fresh_cache(self):
        now = 1_900_000_000
        accounts = [{'allyCode': '111111111', 'name': 'One'}, {'allyCode': '222222222', 'name': 'Two'}]
        active = {'allyCode': '111111111', 'name': 'One', 'currencies': [{'type': 1, 'quantity': 10}],
                  'energy': [{'type': 1, 'current': 2, 'maximum': 100}], 'syncedAt': now}
        cached = {'222222222': {'allyCode': '222222222', 'name': 'Two', 'currencies': [], 'energy': [], 'syncedAt': now}}
        with patch.object(account_balances.time, 'time', return_value=now), \
             patch.object(account_balances.session_store, 'load') as load:
            result = account_balances.fetch(accounts, active, cached)
        load.assert_not_called()
        self.assertEqual([row['allyCode'] for row in result['accounts']], ['111111111', '222222222'])
        self.assertEqual(result['accounts'][0]['currencies'], [{'type': 1, 'quantity': 10}])

    def test_fetches_stale_account_and_validates_identity(self):
        accounts = [{'allyCode': '111111111', 'name': 'One'}, {'allyCode': '222222222', 'name': 'Two'}]
        class FakeSession:
            def __init__(self, record): self.record = record
            def account(self, compact=True):
                return {'allyCode': self.record['allyCode'], 'name': 'Two', 'level': 85,
                        'currencies': [{'type': 2, 'quantity': 12}], 'energy': [], 'syncedAt': 1_900_000_000}
        with patch.object(account_balances.session_store, 'load', return_value={'allyCode': '222222222'}), \
             patch.object(account_balances, 'Session', FakeSession), \
             patch.object(account_balances.time, 'time', return_value=1_900_000_000):
            result = account_balances.fetch(accounts, {'allyCode': '111111111', 'name': 'One'}, {})
        self.assertEqual(result['accounts'][1]['currencies'], [{'type': 2, 'quantity': 12}])
        self.assertEqual(result['accounts'][1]['name'], 'Two')

    def test_force_refreshes_active_and_saved_account_sessions(self):
        accounts = [{'allyCode': '111111111', 'name': 'One'}, {'allyCode': '222222222', 'name': 'Two'}]
        class FakeSession:
            def __init__(self, record=None): self.record = record or {'allyCode': '111111111'}
            def account(self, compact=True):
                return {'allyCode': self.record['allyCode'], 'name': 'Refreshed', 'currencies': [], 'energy': [], 'syncedAt': 1_900_000_000}
        with patch.object(account_balances.session_store, 'load', return_value={'allyCode': '222222222'}) as load, \
             patch.object(account_balances, 'Session', FakeSession), \
             patch.object(account_balances.time, 'time', return_value=1_900_000_000):
            result = account_balances.fetch(accounts, {'allyCode': '111111111'}, {}, active_session=FakeSession(), force=True)
        self.assertEqual(load.call_count, 1)
        self.assertEqual([row['name'] for row in result['accounts']], ['Refreshed', 'Refreshed'])

    def test_balance_worker_always_releases_busy_state(self):
        import threading
        import server
        state = {'busy': True, 'error': None, 'profile': {'allyCode': '111111111'}, 'session': object(),
                 'accountBalances': {'running': True, 'accounts': []}}
        result = {'accounts': [{'allyCode': '111111111'}], 'syncedAt': 1}
        with patch.object(server, 'state', state), patch.object(server, 'lock', threading.RLock()), \
             patch.object(server, 'saved_accounts', return_value=[{'allyCode': '111111111', 'name': 'One'}]), \
             patch.object(account_balances, 'fetch', return_value=result), \
             patch.object(server.operation_log, 'emit'):
            server.account_balances_worker()
        self.assertFalse(state['busy'])
        self.assertFalse(state['accountBalances']['running'])

    def test_balance_worker_error_also_releases_busy_state(self):
        import threading
        import server
        state = {'busy': True, 'error': None, 'profile': None, 'session': None,
                 'accountBalances': {'running': True, 'accounts': []}}
        with patch.object(server, 'state', state), patch.object(server, 'lock', threading.RLock()), \
             patch.object(server, 'saved_accounts', return_value=[]), \
             patch.object(account_balances, 'fetch', side_effect=RuntimeError('session expired')), \
             patch.object(server.operation_log, 'emit'):
            server.account_balances_worker()
        self.assertFalse(state['busy'])
        self.assertFalse(state['accountBalances']['running'])


if __name__ == '__main__':
    unittest.main()
