"""Repair only source-proven closed batches using two owned account reads.

No battle/reward RPC, supplied score, or generic quarantine reset exists here.
Legacy accepted-prefix evidence comes only from this server's own retained
multiRun result before a later selected-account action replaces that result.
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
import threading

import coliseum_journal as journals
import coliseum_roster as roster
import smart_snapshot
from protocol import text


_SOURCE_HISTORY = globals().get('_SOURCE_HISTORY', {})
_SOURCE_LOCK = globals().get('_SOURCE_LOCK', threading.RLock())
_STAGE = 'Coliseum free battles and Era upgrades'
_EVENT = ('playerHash', 'eraId', 'boss', 'dayIndex', 'closesAt')
_BATCH = (*_EVENT, 'runId', 'tier', 'requestHash', 'fingerprint')


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _prefix_evidence(entry):
    """Called only for a result owned by the verified running server module."""
    result = entry.get('result') if type(entry) is dict else None
    _require(type(result) is dict, 'No retained source account result')
    stats = result.get('snapshotStats', {})
    _require(stats.get('remoteSnapshots') == 2 + stats.get('questCounterSnapshots', 0) + stats.get('campaignFrontierSnapshots', 0) + stats.get('dailyUnlockSnapshots', 0) and stats.get('fallbacks') == 0,
             'The source result did not complete its existing two-read scope')
    details = result.get('details')
    _require(type(details) is dict, 'No retained source stage details')
    report = details.get(_STAGE)
    _require(type(report) is dict and report.get('properCombat') is True,
             'No retained proper-combat report')
    rows = report.get('results')
    _require(type(rows) is list and 2 <= len(rows) <= 15 and all(type(row) is dict for row in rows)
             and report.get('battles') == len(rows),
             'The source prefix is not the bounded accepted-results/one-retreat batch')
    accepted, closed = rows[:-1], rows[-1]
    boss, tier, maximum, remaining = (rows[0].get(key) for key in
        ('boss', 'tier', 'attemptsMaximum', 'attemptsRemaining'))
    _require(type(boss) is str and type(tier) is int and tier > 0
             and type(maximum) is int and type(remaining) is int and len(rows) <= remaining <= maximum,
             'The source attempt counters are unavailable')
    scores = []
    for index, row in enumerate(rows):
        _require(type(row) is dict and row.get('activity') == 'Coliseum battle'
                 and row.get('properCombat') is True and row.get('boss') == boss
                 and row.get('tier') == tier and row.get('attemptsMaximum') == maximum
                 and row.get('attemptsRemaining') == remaining - index,
                 'The retained source batch changes identity or attempt order')
        if index < len(accepted):
            _require(row.get('outcome') in ('victory', 'defeat', 'draw')
                     and type(row.get('rawEarnedScore')) is int and row['rawEarnedScore'] >= 0
                     and type(row.get('turns')) is int and row['turns'] > 0
                     and type(row.get('actions')) is int and row['actions'] > 0,
                     'A retained row lacks the fields written after accepted BattleFinish')
            scores.append(row['rawEarnedScore'])
    _require(closed.get('status') == 'retreated' and 'outcome' not in closed
             and closed.get('reason') == 'Native queued combat state is not implemented: 36'
             and report.get('earnedScore') == sum(scores),
             'The retained close is not an accepted score-free native retreat')
    return dict(boss=boss, tier=tier, maximum=maximum, usedBefore=maximum - remaining,
                scores=tuple(scores), count=len(rows), earnedScore=sum(scores), best=max(scores))


def capture_server_reports(server=None):
    """Retain safe source-owned evidence before account selection clears it."""
    server = sys.modules.get('__main__') if server is None else server
    if (server is None or Path(getattr(server, '__file__', '')).resolve()
            != Path(__file__).with_name('server.py').resolve()
            or not hasattr(server, 'lock') or type(getattr(server, 'state', None)) is not dict):
        return 0
    with server.lock:
        batch = server.state.get('multiRun')
        entries = deepcopy(batch.get('accounts', [])) if type(batch) is dict else []
    captured = 0
    for entry in entries:
        code = entry.get('allyCode') if type(entry) is dict else None
        if type(code) is not str or len(code) != 9 or not code.isdigit():
            continue
        try:evidence = _prefix_evidence(entry)
        except (ValueError, KeyError, TypeError, IndexError):continue
        with _SOURCE_LOCK:
            _SOURCE_HISTORY[code] = evidence
        captured += 1
    return captured


def _proof(initial, now, rows, evidence=None):
    current = roster.status(initial, now)
    player = text(initial, 1)
    _require(bool(player) and current.get('eraId') and current.get('boss')
             and current.get('reason') in (None, 'All free Coliseum attempts are used'),
             'The fresh account has no verifiable open Coliseum context')
    _require(current.get('bossStatusKnown') is True,
             'The fresh account has no explicit current Coliseum boss status')
    event = dict(playerHash=sha256(player.encode()).hexdigest(), **{key: current[key]
                 for key in ('eraId', 'boss', 'dayIndex', 'closesAt')})
    relevant = [(token, row) for token, row in rows.items()
                if all(row.get(key) == value for key, value in event.items())]
    candidates = []
    groups = {}
    for token, row in relevant:
        groups.setdefault(tuple(row.get(key) for key in _BATCH), []).append((token, row))
    # A single entered T1 followed by a rejected stale T1 request. Native
    # index1 plus exactly one T1 entry proves that sole entered battle won.
    if current.get('nativeTierIndex') == 1 and current['used'] == current['bestScore'] == 0:
        mission = roster.MISSIONS.get('ERA:COLISEUM:' + current['boss'] + ':4:DIFF01')
        usage = roster.attempts(initial, mission, now) if mission else {}
        if usage.get('counterKnown') is True and usage.get('used') == 1:
            for group in groups.values():
                if len(group) != 2:
                    continue
                (first_token, first), (last_token, last) = group
                if (first['tier'] == 1 and first['state'] in ('acknowledged', 'uncertain', 'verified')
                        and journals._valid_hash(first.get('receiptHash')) and 'responseCode' not in first
                        and last['state'] in ('uncertain', 'rejected') and last.get('responseCode') == 9
                        and 'receiptHash' not in last and first.get('fingerprint')):
                    candidates.append(dict(mode='advanced-tier-entry-rejection', accepted=[first_token],
                        closed=[], rejected=[last_token], best=current['bestScore']))
    # Legacy partial-score prefix whose final retreat was omitted from the
    # old expected cap. Source-owned report fields were written only after
    # each accepted Finish, independently of the final leaderboard lookup.
    if (type(evidence) is dict and current['boss'] == evidence.get('boss')
            and current['tier'] == evidence.get('tier') and current.get('counterKnown') is True
            and current['maxAttempts'] == evidence.get('maximum')
            and current['used'] == evidence.get('usedBefore', -99) + evidence.get('count', -99)
            and current['bestScore'] == evidence.get('best')):
        for group in groups.values():
            if len(group) != evidence['count']:
                continue
            accepted, closed = group[:-1], group[-1]
            if (all(row['state'] in ('acknowledged', 'uncertain', 'verified')
                    and row['tier'] == evidence['tier']
                    and journals._valid_hash(row.get('receiptHash')) and 'responseCode' not in row
                    for _, row in accepted)
                    and closed[1]['state'] == 'finished' and closed[1]['tier'] == evidence['tier']
                    and journals._valid_hash(closed[1].get('receiptHash'))
                    and closed[1].get('fingerprint')):
                candidates.append(dict(mode='accepted-prefix-and-retreat', accepted=[key for key, _ in accepted],
                    closed=[closed[0]], rejected=[], best=current['bestScore'], earnedScore=evidence['earnedScore']))
    _require(len(candidates) == 1, 'No unique source-proven closed Coliseum batch can be reconciled')
    proof = candidates[0]
    selected = set(proof['accepted'] + proof['closed'] + proof['rejected'])
    _require(not any(row['state'] in journals._PENDING and token not in selected for token, row in rows.items()),
             'Another uncertain Coliseum entry remains outside the proven batch')
    proof['snapshot'] = dict(event, **{key:current[key] for key in
        ('tier', 'nativeTierIndex', 'used', 'maxAttempts', 'bestScore', 'bossStatusKnown', 'bossStatusId')})
    proof['rows'] = deepcopy(rows)
    return proof


def begin(session, profile):
    capture_server_reports()
    report = dict(results=[], running=False, error=None, historyOnly=True,
                  verificationPending=False, battles=0, crystalsSpent=0)
    current = roster.status(session._initial, profile['serverTime'])
    report['nativeState'] = {key: current.get(key) for key in
        ('boss', 'tier', 'nativeTierIndex', 'used', 'maxAttempts', 'bestScore', 'counterKnown',
         'bossStatusKnown', 'bossStatusId')}
    try:
        owner = getattr(session, '_smart_snapshot', None)
        _require(isinstance(owner, smart_snapshot.LocalSnapshot) and owner.end_only,
                 'History reconciliation needs its existing owned account snapshots')
        _require(not getattr(session, '_coliseum_proper_pending', None),
                 'A live Coliseum run must finish its own snapshot before history reconciliation')
        journal = journals.for_session(session)
        rows = journal._read()
        if not any(row['state'] in journals._PENDING for row in rows.values()):
            report['results'].append(dict(activity='Coliseum history', status='no pending entries'))
            return profile, report
        with _SOURCE_LOCK:evidence = deepcopy(_SOURCE_HISTORY.get(str(profile.get('allyCode', ''))))
        proof = _proof(session._initial, profile['serverTime'], rows, evidence)
        session._coliseum_history_pending = dict(owner=owner, revision=owner.revision,
            journal=journal, proof=proof, evidence=evidence, report=report)
        report.update(verificationPending=True)
        report['results'].append(dict(activity='Coliseum history', status='awaiting final account snapshot',
                                     reason=proof['mode']))
    except (ValueError, KeyError, TypeError, IndexError) as failure:
        report['error'] = str(failure)
        report['results'].append(dict(activity='Coliseum history', status='blocked', reason=str(failure)))
    return profile, report


def finalize(session, profile):
    pending = getattr(session, '_coliseum_history_pending', None)
    if pending is None:
        return
    report = pending['report']
    try:
        owner = getattr(session, '_smart_snapshot', None)
        _require(owner is pending['owner'] and owner.revision == pending['revision']
                 and owner.stats['remoteSnapshots'] == 2 + owner.stats.get('questCounterSnapshots', 0) + owner.stats.get('campaignFrontierSnapshots', 0) + owner.stats.get('dailyUnlockSnapshots', 0),
                 'The two owned account snapshots were not completed')
        journal, before = pending['journal'], pending['proof']
        with journals._lock:
            rows = journal._read()
            after = _proof(session._initial, profile['serverTime'], rows, pending['evidence'])
            _require(rows == before['rows'] and after == before,
                     'The fresh native history proof changed between account snapshots')
            for token in before['accepted']:
                rows[token].update(state='verified', savedAccountConfirmed=True, bestScore=before['best'])
            for token in before['closed']:
                rows[token].update(savedAccountConfirmed=True, bestScore=before['best'])
            for token in before['rejected']:
                rows[token].update(state='rejected', savedAccountConfirmed=True)
            journal._write(rows)
        report.update(verificationPending=False, savedAccountConfirmed=True,
            acceptedResultsRecovered=len(before['accepted']), retreatsConfirmed=len(before['closed']),
            entryRejectionsConfirmed=len(before['rejected']))
        report['results'][0].update(status='closed battle history verified', savedAccountConfirmed=True)
    except (ValueError, KeyError, TypeError, IndexError) as failure:
        report.update(error=str(failure), verificationPending=False, savedAccountConfirmed=False)
        report['results'][0].update(status='blocked', reason=str(failure))
    finally:
        session._coliseum_history_pending = None


# Module import during the idle feature refresh occurs before account
# selection replaces multiRun. Read only the verified server-owned state.
capture_server_reports()
