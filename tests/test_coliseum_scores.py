"""Offline, fixture-only verification of the current player's shard standing."""
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
_missing = object()
_previous = sys.modules.get('session_store', _missing)
sys.modules['session_store'] = types.ModuleType('session_store')
try:
    import coliseum_scores as scores
    from job_control import JobCancelled
    from protocol import RpcError, decode, field
finally:
    if _previous is _missing:
        sys.modules.pop('session_store', None)
    else:
        sys.modules['session_store'] = _previous


ERA = 'ERA11_ROGUEONE'
NOW, CLOSE = 1797274800, 1797360900
CONTEXT = dict(eraId=ERA, dayIndex=27, boss='DRYAX', tier=1, closesAt=CLOSE, player='fixture')
BOARD = f'COLISEUM_{ERA}_42_27'


def status(rank=9, score=127, tier=1):
    return field(1, rank) + field(3, score) + field(5, tier)


def board(identity=BOARD, standing=status()):
    # Field 2 is another player and must never serve as the current standing.
    return field(1, identity) + field(2, b'another player') + (
        field(3, standing) if standing is not None else b'')


class Session:
    def __init__(self, *boards):
        self.calls = []
        self.reply = {5: list(boards), 4: [status(rank=1, score=9999)]}
        self.server_time = NOW
        boss = field(1, 'ERA:COLISEUM:NORMAL_DIFF:DRYAX') + field(2, 0) + field(6, 9000)
        self._initial = {1: [b'fixture'], 84: [field(1, ERA) + field(2, field(1, boss))]}

    def rpc(self, service, method, payload):
        self.calls.append((service, method, decode(payload)))
        if isinstance(self.reply, BaseException):
            raise self.reply
        return self.reply


class ColiseumScoreTests(unittest.TestCase):
    def test_one_lookup_selects_own_status_from_current_board(self):
        session = Session(board(f'COLISEUM_{ERA}_42_26'), board(BOARD + ':current', status(55, 18, 2)),
                          board(f'COLISEUM_{ERA}_42_28'), board('COLISEUM_ERA10_OTHER_42_27'))
        row = scores.lookup(session, CONTEXT, NOW)
        self.assertEqual(session.calls, [('LeaderboardRpc', 'GetLeaderboard', {1: [1], 5: [12]})])
        self.assertTrue(row['verified'] and row['currentDay'] and row['positiveScore'])
        self.assertEqual((row['rank'], row['score'], row['tier']), (55, 18, 2))
        self.assertIsNone(row['reason'])

    def test_ranked_zero_never_becomes_positive_or_historical_best(self):
        for standing in (status(score=0), field(1, 8)):
            row = scores.lookup(Session(board(standing=standing)), CONTEXT, NOW)
            self.assertTrue(row['verified'])
            self.assertFalse(row['positiveScore'])
            self.assertEqual(row['score'], 0)

    def test_missing_unranked_or_ambiguous_standing_cannot_confirm_entry(self):
        for raw in (board(standing=None), board(standing=status(rank=0)),
                    board() + field(3, status()), board(standing=field(3, 15))):
            row = scores.lookup(Session(raw), CONTEXT, NOW)
            self.assertTrue(row['currentDay'])
            self.assertFalse(row['verified'])
            self.assertIsNone(row['score'])

    def test_legacy_global_old_malformed_and_conflicting_boards_never_count(self):
        for boards in ((), (board(f'COLISEUM_{ERA}_27'),), (board(f'COLISEUM_{ERA}_42_23'),),
                       (board('COLISEUM_ERA11_ROGUEONE2_42_27'),), (board(BOARD + ':wrong!'),),
                       (board(), board(f'COLISEUM_{ERA}_99_27')), (board() + field(1, BOARD),),
                       (b'\x80',), (17,)):
            row = scores.lookup(Session(*boards), CONTEXT, NOW)
            self.assertFalse(row['verified'] or row['currentDay'])
            self.assertIsNone(row['score'])

    def test_invalid_native_values_do_not_leak_through(self):
        for raw in (status(score=2**31), status(rank=2**64-1), status(tier=2**31),
                    status() + field(3, 77), status(score='42'), b'\x80'):
            row = scores.lookup(Session(board(standing=raw)), CONTEXT, NOW)
            self.assertFalse(row['verified'])
            self.assertIsNone(row['score'])

    def test_stale_identity_day_or_schedule_does_not_even_issue_a_lookup(self):
        for change in (dict(player='other'), dict(boss='JOTAZ'), dict(dayIndex=26),
                       dict(eraId='ERA10'), dict(closesAt=CLOSE+1)):
            session = Session(board())
            self.assertFalse(scores.lookup(session, dict(CONTEXT, **change), NOW)['verified'])
            self.assertEqual(session.calls, [])
        session = Session(board())
        self.assertFalse(scores.lookup(session, CONTEXT, CLOSE)['verified'])
        self.assertEqual(session.calls, [])

    def test_rollover_or_player_change_during_lookup_discards_result(self):
        for is_rollover in (True, False):
            session = Session(board())
            def reply(*args):
                if is_rollover:
                    session.server_time = CLOSE
                else:
                    session._initial[1] = [b'another player']
                return session.reply
            session.rpc = reply
            self.assertFalse(scores.lookup(session, CONTEXT, NOW)['verified'])

    def test_unavailable_no_retry_no_exception_text_and_cancellation_propagates(self):
        for error in (RpcError(3), TimeoutError('private diagnostic'), None):
            session = Session(board())
            session.reply = error
            result = scores.lookup(session, CONTEXT, NOW)
            self.assertFalse(result['verified'])
            self.assertNotIn('private diagnostic', str(result))
            self.assertEqual(len(session.calls), 1)
        session.reply = JobCancelled()
        with self.assertRaises(JobCancelled):
            scores.lookup(session, CONTEXT, NOW)


if __name__ == '__main__':
    unittest.main()
