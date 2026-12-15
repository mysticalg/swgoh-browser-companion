"""Bounded account transport for executed, qualified Coliseum encounters.

Only the outer Smart snapshot owner reads accounts. Every attempt has a
durable start journal, and uncertain writes stop the loop without retries.
This module is not enabled by the normal activity until live verification.
"""
from copy import deepcopy
import hashlib
import uuid

import coliseum_combat_capture as capture
import coliseum_combat_environment as environment
import coliseum_combat_plan as plans
import coliseum_combat_runtime as runtime
import coliseum_finish as finish
import coliseum_journal as journals
import coliseum_live_clock as live_clocks
import coliseum_roster as roster
import coliseum_scores as scores
import coliseum_upgrades as upgrades
import job_control
import smart_snapshot
from battles import retreat_payload
from operation_log import emit
from protocol import RpcError, account_snapshot, decode, first, text
from rewards import RewardTotals


def _context(session, plan, run_id):
    return dict(player=text(session._initial, 1), eraId=plan['eraId'], boss=plan['status']['boss'],
        tier=plan['status']['tier'], dayIndex=plan['dayIndex'], closesAt=plan['closesAt'],
        runId=run_id,
        fingerprint=hashlib.sha256(plan['request'] + b'proper-coliseum-combat-v1').hexdigest())


def _known_closed(initial, now, reason):
    """Recognize a known schedule closure, never unknown/ambiguous data."""
    try:
        values = initial.get(84, [])
        if len(values) != 1:
            return False
        state = decode(values[0])
        era = roster.ERAS.get(text(state, 1))
        if era is None:
            return False
        active = roster._seconds(era['start']) <= now < roster._seconds(era['end'])
        if reason == 'No active Era':
            return not active
        windows = [row for row in era['schedule']
                   if roster._seconds(row['startTime']) <= now < roster._seconds(row['reviewTime'])]
        return reason == 'No current Coliseum boss battle window' and active and not windows
    except (ValueError, TypeError, KeyError, IndexError):
        return False


def _plan_stopped(session, now, report):
    """Make an unsupported requested battle visible at the Smart task level."""
    current = roster.status(session._initial, now)
    reason = plans.status(session._initial, now).get('reason') or current.get('reason') or 'No qualified battle plan'
    used, maximum, remaining = current.get('used'), current.get('maxAttempts'), current.get('remaining')
    known = bool(current.get('eraId') and current.get('boss'))
    exhausted = (known and type(used) is int and type(maximum) is int and maximum > 0
                 and used >= maximum and type(remaining) is int and remaining == 0)
    cooldown = (known and current.get('reason') == 'Coliseum is on cooldown'
                and type(current.get('resetAt')) in (int, float) and current['resetAt'] > now)
    unavailable = cooldown or _known_closed(session._initial, now, reason)
    kind = 'exhausted' if exhausted else 'unavailable' if unavailable else 'unsupported'
    report.update(availability=kind, stoppedEarly=not exhausted and (not unavailable or report['battles'] > 0))
    report['results'].append(dict(activity='Coliseum battles',
        status='finished' if exhausted else 'unavailable' if unavailable else 'blocked',
        reason=reason, attemptsRemaining=remaining if known else None, properCombat=True,
        availability=kind))
    if kind == 'unsupported' or report['battles'] > 0 and unavailable:
        report['error'] = ('Proper Coliseum combat stopped after '
            + str(report['battles']) + ' entered battles: ' + reason)


def _resume_pending(session, pending, owner, job, run_id, now):
    """Admit acknowledged siblings only inside the identical live Smart scope."""
    message = 'An earlier Coliseum attempt awaits confirmation; this batch cannot continue in another job.'
    if not (isinstance(pending, dict) and isinstance(owner, smart_snapshot.LocalSnapshot)
            and owner.end_only and owner.valid and pending.get('snapshotOwner') is owner
            and pending.get('snapshotRevision') == owner.revision and pending.get('jobToken') is job
            and pending.get('context', {}).get('runId') == run_id):
        raise ValueError(message)
    report, tokens, rows = pending.get('report'), pending.get('tokens'), pending.get('rows')
    if not (isinstance(report, dict) and report.get('error') is None and report.get('verificationPending') is True
            and type(tokens) is list and 0 < len(tokens) <= 15 and type(rows) is list
            and type(report.get('battles')) is int and len(rows) == len(tokens) == report['battles']
            and type(pending.get('upgradeDone')) is bool
            and all(any(item is row for item in report.get('results', [])) for row in rows)):
        raise ValueError(message)
    identity, expected = pending['context'], pending['expected']
    current = roster.status(session._initial, now)
    if (text(session._initial, 1) != identity['player'] or any(current.get(key) != expected.get(key)
            for key in ('eraId', 'boss', 'dayIndex', 'closesAt', 'tier', 'bestScore', 'used'))):
        raise ValueError('The held Coliseum state changed after accepted results; use the final account update before continuing.')
    journal = pending['journal']
    if not isinstance(journal, journals.Journal):
        raise ValueError(message)
    journal.validate_batch(identity, tuple(tokens))
    reason = journal.blocked(identity, acknowledged=tuple(tokens), account_wide=True)
    if reason:
        raise ValueError(reason)
    return report


def run(session, profile, *, maximum, upgrade, progress):
    """Use actual free limits and native local updates; never buy attempts."""
    if type(maximum) is not int or not 1 <= maximum <= 15 or type(upgrade) is not bool:
        raise ValueError('Choose 1–15 free Coliseum attempts and a valid upgrade setting')
    rows, totals = [], RewardTotals()
    owner, job = getattr(session, '_smart_snapshot', None), job_control.current()
    run_id = (job or {}).get('id') or ('smart-' + owner.revision
        if isinstance(owner, smart_snapshot.LocalSnapshot) else uuid.uuid4().hex)
    report = dict(results=rows, running=False, error=None, battles=0, crystalsSpent=0,
                  properCombat=True, verificationPending=False, earnedScore=0,
                  requestedMaxBattles=maximum, stoppedEarly=False)
    try:current_time = live_clocks.session_timestamp(session)
    except ValueError as failure:
        report['error'] = str(failure)
        rows.append(dict(activity='Coliseum battles', status='blocked', reason=str(failure)))
        return profile, report
    pending = getattr(session, '_coliseum_proper_pending', None)
    if pending is not None:
        try:
            report = _resume_pending(session, pending, owner, job, run_id, current_time)
        except (ValueError, TypeError, KeyError, AttributeError) as failure:
            report['error'] = str(failure)
            rows.append(dict(activity='Coliseum battles', status='waiting', reason=str(failure)))
            return profile, report
        rows = report['results']
        report.update(requestedMaxBattles=max(maximum, report.get('requestedMaxBattles', 0)), **totals.snapshot())
        # Reward/resource summaries are invocation deltas; do not charge the
        # daily stage's already reported upgrade again in the later stage.
        if 'upgraded' in report:
            report.update(upgraded=0, spent={})
        if report['battles'] >= maximum:
            return profile, report
        job_control.checkpoint()
    plan = plans.plan(session._initial, current_time)
    if plan is None:
        _plan_stopped(session, current_time, report)
        return profile, report
    # The metadata/data/timer and prior progress branches are checked before
    # any resource mutation or free BattleStart can occur.
    try:
        context = environment.read(session, plan)
        capture.providers(context, plan, session._initial)
    except (ValueError, TypeError, KeyError, ArithmeticError) as failure:
        rows.append(dict(activity='Coliseum battles', status='blocked', reason=str(failure)))
        report['error'] = 'Coliseum combat preflight: ' + str(failure)
        return profile, report
    journal = pending['journal'] if pending is not None else journals.for_session(session)
    reason = journal.blocked(_context(session, plan, run_id),
        acknowledged=tuple(pending['tokens']) if pending is not None else (), account_wide=True)
    if reason:
        rows.append(dict(activity='Coliseum battles', status='blocked', reason=reason))
        report['error'] = reason
        return profile, report
    upgrade_done = pending['upgradeDone'] if pending is not None else False
    if upgrade and not upgrade_done:
        profile, result = upgrades.run(session, profile, plan['upgradeBases'], progress)
        rows.extend(result['results'])
        report.update(upgraded=result['upgraded'], spent=result['spent'])
        upgrade_done = True
        if pending is not None:
            pending['upgradeDone'] = True
        if result['error']:
            report['error'] = result['error']
            return profile, report
    first_status = pending['before'] if pending is not None else None
    for _ in range(maximum - report['battles']):
        job_control.checkpoint()
        try:now = live_clocks.session_timestamp(session)
        except ValueError as failure:
            report['error'] = str(failure)
            rows.append(dict(activity='Coliseum battles', status='blocked', reason=str(failure)))
            break
        plan = plans.plan(session._initial, now)
        if plan is None:
            _plan_stopped(session, now, report)
            break
        try:
            context = environment.read(session, plan)
            providers = capture.providers(context, plan, session._initial)
        except (ValueError, TypeError, KeyError, ArithmeticError) as failure:
            report['error'] = 'Coliseum combat preflight: ' + str(failure)
            rows.append(dict(activity='Coliseum battles', status='blocked', reason=str(failure)))
            break
        # Metadata, stat construction and earlier local turns consume real
        # time. Recheck the actual window immediately before the first write.
        try:context = context.at_time(live_clocks.session_timestamp(session))
        except ValueError as failure:
            report['error'] = 'Coliseum entry window changed during preflight: ' + str(failure)
            rows.append(dict(activity='Coliseum battles', status='blocked', reason=str(failure)))
            break
        identity = _context(session, plan, run_id)
        try:
            token = journal.begin(identity, plan['request'],
                acknowledged=tuple(pending['tokens']) if pending is not None else (), account_wide=True)
        except (ValueError, RuntimeError) as failure:
            report['error'] = str(failure)
            rows.append(dict(activity='Coliseum battles', status='blocked', reason=str(failure)))
            break
        if first_status is None:
            first_status = deepcopy(plan['status'])
        row = dict(activity='Coliseum battle', status='entering', boss=plan['status']['boss'],
                   tier=plan['status']['tier'], attemptsRemaining=plan['status']['remaining'],
                   attemptsMaximum=plan['status']['maxAttempts'], properCombat=True)
        rows.append(row)
        data, finish_sent = None, False
        try:
            emit(f"Coliseum: {row['boss']} tier {row['tier']} · {row['attemptsRemaining']}/{row['attemptsMaximum']} free attempts · playing battle")
            progress(dict(report, current='Coliseum battle', running=True))
            reply = session.rpc('BattleRpc', 'BattleStart', plan['request'])
            data = first(reply, 1, b'')
            if not data:
                raise ValueError('The native battle entry data was missing')
            report['battles'] += 1
            journal.update(token, 'started', receiptHash=hashlib.sha256(data).hexdigest())
            start_timestamp = live_clocks.session_timestamp(session)
            clock = live_clocks.RealtimeClock(start_timestamp)
            plan = dict(plan, server_time=start_timestamp,
                        eventWindow=dict(plan['eventWindow'], server_time=start_timestamp))
            context = context.at_time(start_timestamp)
            providers = capture.providers(context, plan, session._initial)
            row['status'] = 'playing locally'
            result = runtime.run(data, plan['squad'], session._initial, plan['server_time'],
                                 plan['mission'], clock=clock, **context.run_options())
            if not result['completedEncounter'] or result['blockers']:
                reason = '; '.join(result['blockers']) or 'The local battle did not complete'
                # A supported cancel closes the entered battle. No desired
                # outcome, partial score or invented unit state is submitted.
                journal.update(token, 'finishing')
                finish_sent = True
                session.rpc('BattleRpc', 'BattleFinish', retreat_payload(data, 11))
                journal.update(token, 'finished')
                row.update(status='retreated', reason=reason, rawEarnedScore=result.get('score'))
                report['error'] = 'Coliseum local battle stopped: ' + reason
                break
            binding = finish.bind_entry(result['runtime'], journal, token, identity, plan['request'], live_clock=clock,
                acknowledged=tuple(pending['tokens']) if pending is not None else ())
            prepared = finish.complete(result,
                combat_settings=context.combat,
                finish_settings=context.finish, event_window=context.window,
                entry=binding, **providers)
            payload = finish.validate_prepared(result['runtime'], prepared)
            if clock.current_timestamp() >= identity['closesAt']:
                raise ValueError('The current Coliseum boss window closed before result submission')
            journal.update(token, 'finishing')
            finish_sent = True
            reply = session.rpc('BattleRpc', 'BattleFinish', payload)
            totals.receive(reply)
            journal.update(token, 'acknowledged')
            row.update(status='result accepted; awaiting final account update', rawEarnedScore=prepared.score,
                       outcome={0: 'victory', 1: 'defeat', 3: 'draw'}[prepared.native_outcome],
                       turns=result['turns'], actions=result['actions'])
            report.update(earnedScore=report['earnedScore'] + prepared.score, verificationPending=True,
                          **totals.snapshot())
            expected = roster.status(session._initial, int(getattr(session, 'server_time', plan['server_time'])))
            if pending is None:
                pending = dict(context=identity, report=report, rows=[], before=first_status,
                               journal=journal, tokens=[], upgradeDone=upgrade_done,
                               snapshotOwner=owner, snapshotRevision=getattr(owner, 'revision', None), jobToken=job)
                session._coliseum_proper_pending = pending
            pending['tokens'].append(token)
            pending['rows'].append(row)
            pending['expected'] = deepcopy(expected)
            profile = account_snapshot(session)
            emit(f"Coliseum: {row['outcome']} · {prepared.score:,} points from played combat")
            if expected.get('eraId') != identity['eraId'] or expected.get('dayIndex') != identity['dayIndex']:
                report['error'] = 'The Coliseum day changed after the result; stopped before another entry'
                break
        except job_control.JobCancelled:
            try:journal.update(token, 'uncertain')
            except ValueError:pass
            raise
        except Exception as failure:
            local = getattr(session, '_smart_snapshot', None)
            if data and not finish_sent and (local is None or local.valid):
                try:
                    journal.update(token, 'finishing')
                    finish_sent = True
                    session.rpc('BattleRpc', 'BattleFinish', retreat_payload(data, 11))
                    journal.update(token, 'finished')
                    row.update(status='retreated', reason=str(failure))
                    report['error'] = 'Coliseum local result stopped: ' + str(failure)
                    break
                except job_control.JobCancelled:raise
                except Exception:pass
            rejected = data is None and isinstance(failure, RpcError)
            try:journal.update(token, 'rejected' if rejected else 'uncertain',
                               **({'responseCode': failure.code} if isinstance(failure, RpcError) else {}))
            except ValueError:pass
            row.update(status='blocked' if rejected else 'unverified',
                       reason=f'Coliseum server code {failure.code}; no retry' if rejected else str(failure))
            report['error'] = 'Coliseum battle or result could not be confirmed; stopped without retrying: ' + str(failure)
            break
    return profile, report


def reconcile(session, profile):
    """Confirm the run using Smart's existing second full account snapshot."""
    pending = getattr(session, '_coliseum_proper_pending', None)
    if pending is None:
        return
    identity, report = pending['context'], pending['report']
    current = roster.status(session._initial, int(profile['serverTime']))
    same = text(session._initial, 1) == identity['player'] and all(current.get(key) == identity[key]
        for key in ('eraId', 'boss', 'dayIndex', 'closesAt'))
    expected = pending['expected']
    matched = same and all(current.get(key) == expected.get(key) for key in ('tier', 'bestScore', 'used'))
    standing = scores.lookup(session, identity, profile['serverTime']) if same else dict(verified=False)
    scored = matched and standing.get('verified') is True and standing.get('score', 0) > 0 and report['earnedScore'] > 0
    for row in pending['rows']:
        row.update(status='played result verified' if scored else 'result accepted; account update verified' if matched else 'unverified',
                   savedAccountConfirmed=bool(matched), dailyScore=standing.get('score'), rank=standing.get('rank'))
    report.update(verificationPending=False, savedAccountConfirmed=bool(matched),
                  scoreEntryVerified=bool(scored), dailyScore=standing.get('score'), rank=standing.get('rank'))
    def update_reports(value):
        if isinstance(value, dict):
            if value.get('results') is report['results'] or any(
                    child is row for child in value.get('results', []) for row in pending['rows']):
                value.update({key: report[key] for key in ('verificationPending', 'savedAccountConfirmed',
                                                          'scoreEntryVerified', 'dailyScore', 'rank')})
            for child in list(value.values()):
                if isinstance(child, (dict, list)):update_reports(child)
        elif isinstance(value, list):
            for child in value:update_reports(child)
    update_reports(getattr(getattr(session, '_smart_snapshot', None), 'run_report', None))
    for token in pending['tokens']:
        pending['journal'].update(token, 'verified' if matched else 'uncertain',
                                  **({'bestScore': current['bestScore']} if matched else {}))
    session._coliseum_proper_pending = None
    if not matched:
        report['error'] = 'The final Coliseum state did not match accepted battle replies; no repeat sent'
        raise RuntimeError(report['error'])
