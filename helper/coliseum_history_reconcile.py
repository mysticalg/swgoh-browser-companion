"""Repair only source-proven closed batches using two owned account reads.

No battle/reward RPC, supplied score, or generic quarantine reset exists here.
Legacy accepted-prefix evidence comes only from this server's own retained
multiRun result before a later selected-account action replaces that result.
"""
from copy import deepcopy
from snapshot_policy import expected_final_snapshots
from hashlib import sha256
from pathlib import Path
import sys
import threading

import coliseum_journal as journals
import coliseum_roster as roster
import smart_snapshot
from protocol import text,decode,first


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
    _require(stats.get('remoteSnapshots') == expected_final_snapshots(stats) and stats.get('fallbacks') == 0,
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
    pending=[(token,row) for token,row in rows.items() if row['state'] in journals._PENDING]
    # These flags are written only AFTER an accepted BattleFinish reply.
    # Close acknowledged results without inventing their missing scores or
    # quest-counter deltas. Require the same event and explicit native caps.
    if (pending and current.get('bestScore',0)>0 and all((token,row) in relevant and row['state'] in ('acknowledged','uncertain')
            and row.get('finishAcknowledged') is True
            and journals._valid_hash(row.get('receiptHash')) and journals._valid_hash(row.get('fingerprint'))
            and 'responseCode' not in row and row['tier']<=current['tier'] for token,row in pending)):
        tiers={row['tier'] for _,row in pending};closed=True
        for tier in tiers:
            mission=roster.MISSIONS.get('ERA:COLISEUM:'+current['boss']+':4:DIFF%02d'%tier)
            usage=roster.attempts(initial,mission,now) if mission else {}
            count=sum(row['tier']==tier for _,row in pending)
            if usage.get('counterKnown') is not True or usage.get('used',0)<count:closed=False
        if closed:
            candidates.append(dict(mode='acknowledged-result-close',accepted=[],closed=[],rejected=[],
                                   submitted=[token for token,_ in pending],best=current['bestScore']))
    # An older accepted submission is still confirmed by its historical
    # native boss row after the window closes. It cannot prove quest deltas.
    historical={};historical_best={}
    if pending and all(row['state']=='submitted' and row['playerHash']==event['playerHash']
            and row['eraId']==event['eraId'] and row['closesAt']<=now
            and journals._valid_hash(row.get('receiptHash')) and journals._valid_hash(row.get('fingerprint'))
            and 'responseCode' not in row for _,row in pending):
        era=roster.ERAS.get(current['eraId'],{});status=decode(first(initial,84,b''))
        bosses=decode(first(status,2,b''))
        for token,row in pending:
            window=next((w for w in era.get('schedule',[]) if w['eraDayIndex']==row['dayIndex']
                and roster._seconds(w['reviewTime'])==row['closesAt']
                and era['bosses'][w['bossIndex']]['identifier']['campaignNodeId']==row['boss']),None)
            identity='ERA:COLISEUM:NORMAL_DIFF:'+row['boss']
            matches=[decode(raw) for raw in bosses.get(1,[]) if text(decode(raw),1)==identity]
            if window is None or len(matches)!=1:break
            boss=matches[0];index=first(boss,2);best=first(boss,6)
            if type(index) is not int or index+1<row['tier'] or type(best) is not int or best<=0:break
            historical[identity]=dict(index=index,best=best)
            historical_best[token]=best
        else:
            candidates.append(dict(mode='historical-accepted-submission-close',accepted=[],closed=[],rejected=[],
                                   submitted=[token for token,_ in pending],best=current['bestScore'],historical=historical,historicalBest=historical_best))
    # Entry and capture writers persist 'submitted' only after BattleFinish
    # returns successfully. A crash/final-snapshot error can leave that accepted
    # close pending. Confirm participation with both owned reads; this proves
    # closure, never the missing before/after character-quest counters.
    submitted = [(token, row) for token, row in relevant if row['state'] == 'submitted']
    if (len(submitted) == 1 and current.get('counterKnown') is True
            and current['used'] > 0 and current.get('participatedToday') is True):
        token, row = submitted[0]
        if (row['tier'] == current['tier'] and journals._valid_hash(row.get('receiptHash'))
                and journals._valid_hash(row.get('fingerprint')) and 'responseCode' not in row):
            candidates.append(dict(mode='accepted-submission-close', accepted=[], closed=[], rejected=[],
                                   submitted=[token], best=current['bestScore']))
    # A single entered T1 followed by a rejected stale T1 request. Native
    # index1 plus exactly one T1 entry proves that sole entered battle won.
    if current.get('nativeTierIndex') == 1 and current['used'] == current['bestScore'] == 0:
        mission = roster.MISSIONS.get('ERA:COLISEUM:' + current['boss'] + ':4:DIFF01')
        usage = roster.attempts(initial, mission, now) if mission else {}
        if usage.get('counterKnown') is True and usage.get('used') == 1:
            for group in groups.values():
                if len(group) != 2:
                    continue
                (first_token, first_row), (last_token, last) = group
                if (first_row['tier'] == 1 and first_row['state'] in ('acknowledged', 'uncertain', 'verified')
                        and journals._valid_hash(first_row.get('receiptHash')) and 'responseCode' not in first_row
                        and last['state'] in ('uncertain', 'rejected') and last.get('responseCode') == 9
                        and 'receiptHash' not in last and first_row.get('fingerprint')):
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
    proof.setdefault('submitted', [])
    selected = set(proof['accepted'] + proof['closed'] + proof['rejected'] + proof['submitted'])
    _require(not any(row['state'] in journals._PENDING and token not in selected for token, row in rows.items()),
             'Another uncertain Coliseum entry remains outside the proven batch')
    proof['snapshot'] = dict(event, **{key:current[key] for key in
        ('tier', 'nativeTierIndex', 'used', 'maxAttempts', 'bestScore', 'bossStatusKnown', 'bossStatusId',
         'counterKnown', 'participatedToday')})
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
        _require(not getattr(session, '_coliseum_proper_pending', None)
                 and not getattr(session, '_coliseum_pending', None)
                 and not getattr(session, '_coliseum_capture_pending', None),
                 'A live Coliseum run must finish its own snapshot before history reconciliation')
        journal = journals.for_session(session)
        rows = journal._read()
        report['pendingAttempts'] = [dict(state=row['state'], boss=row['boss'], tier=row['tier'],
            dayIndex=row['dayIndex'], receiptAvailable=bool(row.get('receiptHash')))
            for row in rows.values() if row['state'] in journals._PENDING]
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
                 and owner.stats['remoteSnapshots'] == expected_final_snapshots(owner.stats),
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
            for token in before['submitted']:
                rows[token].update(state='finished', finishAcknowledged=True,
                                   savedAccountConfirmed=True, participatedToday=True, bestScore=before.get('historicalBest',{}).get(token,before['best']))
            journal._write(rows)
        report.update(verificationPending=False, savedAccountConfirmed=True,
            acceptedResultsRecovered=len(before['accepted']), retreatsConfirmed=len(before['closed']),
            entryRejectionsConfirmed=len(before['rejected']),
            acceptedSubmissionsRecovered=len(before['submitted']))
        if before['submitted']:
            report['characterQuestProgressVerified'] = False
        report['results'][0].update(status='closed battle history verified', savedAccountConfirmed=True)
    except (ValueError, KeyError, TypeError, IndexError) as failure:
        report.update(error=str(failure), verificationPending=False, savedAccountConfirmed=False)
        report['results'][0].update(status='blocked', reason=str(failure))
    finally:
        session._coliseum_history_pending = None


# Module import during the idle feature refresh occurs before account
# selection replaces multiRun. Read only the verified server-owned state.
capture_server_reports()
