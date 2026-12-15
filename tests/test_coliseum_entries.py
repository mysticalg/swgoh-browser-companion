"""Explicit legacy entry fixtures; ordinary activities now use real combat."""
import unittest
from unittest.mock import patch
from test_coliseum_upgrades import Squad, ERA, setUpModule
from protocol import decode, field, first, text
import coliseum
import coliseum_journal
import coliseum_roster
import smart
import smart_snapshot

BOSS = 'KRAYTDRAGON'
QUEST = 'daily_coliseum_battle_85'


class BattleSession(Squad):
    def __init__(self):
        super().__init__(funds=0, materials=0)
        self.participated = False
        self.entered = 0
        self.quest_count = 0
        self.finish_request = None
        self.failure = None

    def initial(self):
        initial = super().initial()
        inv=decode(initial[5][0]);inv[1]=[raw+field(9,1) for raw in inv.get(1,[])];initial[5]=[b''.join(field(tag,v) for tag,values in inv.items() for v in values)]
        initial[84][0] += field(2, field(1, field(1, 'ERA:COLISEUM:NORMAL_DIFF:' + BOSS) + field(2, 0) + field(6, 0)))
        initial[86] = [int(self.participated)]
        initial[21] = [field(1, QUEST) + field(2, self.quest_count) + field(3, 1)]
        if self.entered:
            initial.setdefault(33, []).append(field(1, 'COLISEUM_KRAYTDRAGON_TIER_1_BATTLE_CAP') + field(2, self.entered) + field(5, 0))
        return initial

    def rpc(self, service, method, payload=b''):
        if method not in ('BattleStart', 'BattleFinish'):
            return super().rpc(service, method, payload)
        self.calls.append(method)
        self._last_rpc_updates = []
        if method == 'BattleStart':
            self.entered += 1
            data = field(1, 42) + field(10, 1) + field(4, field(3, 'COLISEUM_ENCOUNTER_1'))
            return {1: [data]}
        self.finish_request = decode(payload)
        if self.failure == 'currency':self.wallet -= 1
        if self.failure == 'lost':
            raise TimeoutError('fixture')
        if self.failure != 'no-entry':
            self.participated = True
            self.quest_count += 1
        return {26: [field(1, 'ERA:COLISEUM:NORMAL_DIFF:' + BOSS) + field(2, 0) + field(6, 0)]}


class ColiseumEntries(unittest.TestCase):
    def setUp(self):
        self.stack = __import__('contextlib').ExitStack()
        self.addCleanup(self.stack.close)
        ordinary_run = coliseum.run
        self.stack.enter_context(patch.object(coliseum, 'run', side_effect=lambda session, payload, progress:
            ordinary_run(session, dict(properCombat=False, **payload), progress)))
        self.stack.enter_context(patch.object(coliseum_journal, 'for_session',
                                             side_effect=lambda s: self.journal(s)))
        self.stack.enter_context(patch.object(coliseum.coliseum_scores, 'lookup',
                                             return_value=dict(verified=True, currentDay=True, rank=10, score=1)))
        self.journals = {}

    def journal(self, session):
        return self.journals.setdefault(id(session), coliseum_journal.Journal())

    def test_one_client_reported_point_and_two_account_snapshots(self):
        session = BattleSession()
        _, report = coliseum.run(session, {}, lambda _: None)
        self.assertIsNone(report['error'], report)
        self.assertTrue(report['scoreEntryVerified'])
        self.assertFalse(report['verificationPending'])
        self.assertEqual(session.calls, ['GetInitialData', 'BattleStart', 'BattleFinish', 'GetInitialData'])
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)
        self.assertEqual(report['snapshotStats']['fallbacks'], 0)
        self.assertEqual(first(session.finish_request, 3), 2)
        self.assertEqual(first(session.finish_request, 13), 1)
        scores = [decode(raw) for raw in session.finish_request[12]]
        self.assertEqual([(text(r, 1), first(r, 2)) for r in scores], [('COLISEUM_ENCOUNTER_1', 1)])

    def test_native_default_zero_seed_and_sequence_are_preserved(self):
        payload=decode(coliseum.entry_payload(field(4,field(3,'ENCOUNTER_1'))))
        state=decode(first(payload,2))
        self.assertEqual(first(state,3),0)
        self.assertEqual(first(state,4),field(4,field(3,'ENCOUNTER_1')))

    def test_missing_encounter_identity_sends_no_finish(self):
        session = BattleSession()
        original = session.rpc
        def rpc(service, method, payload=b''):
            response = original(service, method, payload)
            if method == 'BattleStart':
                return {1: [field(1, 42) + field(10, 1) + field(4, b'')]}
            return response
        session.rpc = rpc
        _, report = coliseum.run(session, {}, lambda _: None)
        self.assertIsNotNone(report['error'])
        self.assertNotIn('BattleFinish', session.calls)
        self.assertTrue(any(r['state'] == 'uncertain' for r in self.journal(session).memory.values()))

    def test_positive_board_is_required_before_calling_result_a_score(self):
        session = BattleSession()
        with patch.object(coliseum.coliseum_scores, 'lookup', return_value=dict(verified=False, score=None)):
            _, report = coliseum.run(session, {}, lambda _: None)
        self.assertIsNone(report['error'])
        self.assertFalse(report['scoreEntryVerified'])
        self.assertEqual(report['results'][-1]['status'], 'participation verified')

    def test_no_saved_progress_does_not_repeat_and_preserves_other_attempts(self):
        session = BattleSession()
        session.failure = 'no-entry'
        with patch.object(coliseum.coliseum_scores, 'lookup', return_value=dict(verified=False, score=None)):
            _, report = coliseum.run(session, dict(maxBattles=15), lambda _: None)
            self.assertIsNotNone(report['error'])
            self.assertEqual(session.calls.count('BattleStart'), 1)
            _, again = coliseum.run(session, dict(maxBattles=15), lambda _: None)
        self.assertEqual(session.calls.count('BattleStart'), 1)
        self.assertEqual(again['results'][0]['status'], 'blocked')

    def test_lost_finish_is_not_replayed_and_session_pending_is_cleared(self):
        session = BattleSession()
        session.failure = 'lost'
        _, result = coliseum.run(session, {}, lambda _: None)
        self.assertIsNotNone(result['error'])
        self.assertFalse(getattr(session, '_coliseum_pending', None))
        _, result = coliseum.run(session, {}, lambda _: None)
        self.assertEqual(session.calls.count('BattleStart'), 1)

    def test_nested_constituents_share_the_same_two_snapshots_and_one_entry(self):
        session = BattleSession()
        @smart_snapshot.tracked(end_only=True)
        def nested(session):
            first_profile, first_report = coliseum.run(session, {}, lambda _: None)
            _, second_report = coliseum.run(session, {}, lambda _: None)
            return first_profile, dict(results=first_report['results'], second=second_report)
        _, report = nested(session)
        self.assertIsNone(report['error'] if 'error' in report else None)
        self.assertEqual(session.calls.count('BattleStart'), 1)
        self.assertEqual(session.calls.count('GetInitialData'), 2)
        self.assertEqual(report['results'][-1]['status'], 'score entry verified')

    def test_zero_score_participation_still_attempts_a_positive_entry(self):
        session = BattleSession()
        session.participated, session.quest_count = True, 1
        with patch.object(coliseum.coliseum_scores, 'lookup', side_effect=[dict(verified=True, score=0), dict(verified=True, score=1, rank=10)]):
            _, report = coliseum.run(session, {}, lambda _: None)
        self.assertTrue(report['scoreEntryVerified'])
        self.assertEqual(session.calls.count('BattleStart'), 1)

    def test_already_scored_account_still_prepares_roster_when_upgrades_enabled(self):
        session = BattleSession()
        session.participated, session.quest_count = True, 1
        def prepared(session, profile, bases, progress):
            return profile, dict(results=[], upgraded=0, spent={}, error=None)
        with patch.object(coliseum.coliseum_upgrades, 'run', side_effect=prepared) as upgrade:
            _, report = coliseum.run(session, dict(autoUpgrades=True), lambda _: None)
        upgrade.assert_called_once()
        self.assertEqual(report['results'][-1]['status'], 'already entered')
        self.assertNotIn('BattleStart', session.calls)

    def test_expired_cap_and_native_alias_updates_replace_local_prediction(self):
        from protocol import profile_from_initial
        session=BattleSession()
        initial=session.initial()
        mission=coliseum_roster.plan(initial,session.server_time)['mission']
        old=field(1,mission['cap'])+field(2,14)+field(4,session.server_time-1)+field(5,1)
        initial.setdefault(33,[]).append(old)
        session._initial=initial
        snapshot=smart_snapshot.LocalSnapshot(session,end_only=True)
        snapshot.observe(profile_from_initial(session,initial))
        plan=coliseum_roster.plan(initial,session.server_time)
        returned=field(1,mission['cap'])+field(2,2)+field(4,session.server_time+3600)+field(5,1)
        session._last_rpc_updates=[field(2,9)+field(3,field(1,returned))]
        snapshot.apply('BattleRpc','BattleStart',plan['request'],{1:[field(1,1)+field(10,1)]})
        self.assertTrue(snapshot.valid,snapshot.stop_reason)
        usage=coliseum_roster.attempts(session._initial,mission,session.server_time)
        self.assertIsNone(usage['reason'])
        self.assertEqual(usage['used'],2)
        self.assertEqual(usage['remaining'],13)

    def test_final_resource_failure_preserves_independent_score_proof(self):
        session=BattleSession()
        session.failure='currency'
        _, report=coliseum.run(session,{},lambda _:None)
        self.assertIsNotNone(report['error'])
        self.assertTrue(report['scoreEntryVerified'])
        self.assertEqual(report['results'][-1]['status'],'score entry verified')
        self.assertEqual(session.calls.count('GetInitialData'),2)
        self.assertFalse(getattr(session,'_coliseum_pending',None))
        self.assertTrue(any(row['state']=='verified' for row in self.journal(session).memory.values()))

    def test_no_free_attempts_never_enters_or_buys_a_reset(self):
        session = BattleSession()
        session.entered = 15
        _, result = coliseum.run(session, {}, lambda _: None)
        self.assertEqual(session.calls, ['GetInitialData', 'GetInitialData'])
        self.assertEqual(result['results'][0]['status'], 'blocked')

    def test_full_smart_coliseum_scope_runs_with_two_snapshots(self):
        session = BattleSession()
        _, result = smart.run(session, dict(steps=['coliseum'], autoResources=False), lambda _: None)
        self.assertIsNone(result['error'], result)
        self.assertEqual(session.calls.count('GetInitialData'), 2)
        detail = result['details']['Coliseum free battles and Era upgrades']
        self.assertEqual(detail['results'][-1]['status'], 'score entry verified')
        self.assertFalse(detail['verificationPending'])


if __name__ == '__main__':
    unittest.main()

