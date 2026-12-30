"""Bounded account transport for executed, qualified Coliseum encounters.

Only the outer Smart snapshot owner reads accounts. Every attempt has a
durable start journal, and uncertain writes stop the loop without retries.
The normal Coliseum activity uses this route after its combat preflight.
"""
from copy import deepcopy
import hashlib
import uuid
import smart_reset_periods

import coliseum_combat_capture as capture
import coliseum_combat_inputs as input_archive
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


def _closed_entry(session, pending, *, identity, report, row, before, journal, token,
                  upgrade_state, owner, job, accepted):
    """Retain every confirmed close, including a score-free supported retreat."""
    if pending is None:
        pending = dict(context=identity, report=report, rows=[], tokens=[], closedRows=[], closedTokens=[],
            before=before, journal=journal, upgradeDone=upgrade_state['checked'], upgradeState=upgrade_state,
            snapshotOwner=owner, snapshotRevision=getattr(owner, 'revision', None), jobToken=job)
        session._coliseum_proper_pending = pending
    pending.setdefault('closedRows', [])
    pending.setdefault('closedTokens', [])
    pending['tokens' if accepted else 'closedTokens'].append(token)
    pending['rows' if accepted else 'closedRows'].append(row)
    # BattleStart already consumed a native attempt. A later accepted retreat
    # must advance the expected cap even though it submitted no earned score.
    pending['expected'] = deepcopy(roster.status(session._initial, int(session.server_time)))
    report['verificationPending'] = True
    return pending


def _upgrade_checkpoint(session, profile, plan, report, progress, state, pending, journal, run_id):
    """Requote only changed native resources within this live Smart owner."""
    owner = getattr(session, '_smart_snapshot', None)
    if (not isinstance(owner, smart_snapshot.LocalSnapshot) or not owner.end_only
            or not owner.valid or owner.profile is None or owner.stop_reason):
        raise ValueError('Owned Era upgrades require the valid local account snapshot')
    reason = journal.blocked(_context(session, plan, run_id),
        acknowledged=tuple(pending['tokens']) if pending is not None else (), account_wide=True)
    if reason:
        raise ValueError(reason)
    resources = upgrades.resource_fingerprint(session._initial)
    if state['checked'] and state['resources'] == resources:
        return profile, False
    profile, result = upgrades.run(session, profile, plan['upgradeBases'], progress)
    report['results'].extend(result['results'])
    report['upgraded'] = report.get('upgraded', 0) + result['upgraded']
    spent = dict(report.get('spent', {}))
    for kind, amount in result['spent'].items():
        spent[kind] = spent.get(kind, 0) + amount
    report['spent'] = spent
    if result['error']:
        raise ValueError(result['error'])
    if result['upgraded']:
        import era_overcharge
        profile,overcharge=era_overcharge.run(session,dict(apply=True),progress)
        report.setdefault('eraOvercharge',[]).append(overcharge)
        if overcharge.get('error'):raise ValueError(overcharge['error'])
    # Record the post-spend fingerprint. Our own debit is not newly earned
    # inventory and must not cause a second assessment on the next iteration.
    state.update(checked=True, resources=upgrades.resource_fingerprint(session._initial))
    if pending is not None:
        pending['upgradeDone'] = True
    return profile, bool(result['upgraded'])


def _rebuild_after_upgrade(session):
    now = live_clocks.session_timestamp(session)
    plan = plans.plan(session._initial, now)
    if plan is None:
        raise ValueError('The Coliseum plan is no longer available after the owned Era upgrade')
    context = environment.read(session, plan)
    return plan, context, capture.providers(context, plan, session._initial)


def _entry_rejection(failure, entry_submitted):
    """Unwrap an actual typed native entry rejection, never infer from text."""
    current, seen = failure, set()
    for _ in range(6):
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        if isinstance(current, RpcError):
            endpoint = (getattr(current, 'rpc_service', None), getattr(current, 'rpc_method', None))
            if endpoint == ('BattleRpc', 'BattleStart') or current is failure and entry_submitted and endpoint == (None, None):
                return current
        current = current.__cause__ if current.__cause__ is not None else current.__context__
    return None


def _saved_progress_matches(pending, current, initial, now):
    """Require explicit receipt/fresh progress, never zero-init defaults.

    Native CurrentTier indexes node.Missions. Winning a nonfinal tier moves
    to the next tier and may reset its best score to zero. Repeated losses
    need not improve the saved best, but that best must cover every accepted
    score played in the final current tier. Daily leaderboard totals cannot
    replace this per-boss evidence.
    """
    expected, before = pending.get('expected', {}), pending.get('before', {})
    if (current.get('bossStatusKnown') is not True or expected.get('bossStatusKnown') is not True
            or not current.get('bossStatusId') or current.get('bossStatusId') != expected.get('bossStatusId')
            or any(current.get(key) != expected.get(key)
                   for key in ('nativeTierIndex', 'tier', 'bestScore', 'used'))):
        return False
    accepted, closed = pending.get('rows', []), pending.get('closedRows', [])
    if (type(accepted) is not list or type(closed) is not list or not accepted and not closed
            or len(accepted) != len(pending.get('tokens', []))
            or len(closed) != len(pending.get('closedTokens', []))):
        return False
    if (any(type(value) is not int or value < 0 for value in
            (before.get('used'), before.get('bestScore'), current.get('used'), current.get('bestScore')))
            or type(before.get('tier')) is not int or type(current.get('tier')) is not int
            or current['tier'] < before['tier']
            or current['tier'] == before['tier'] and current['bestScore'] < before['bestScore']):
        return False
    missions = sorted(row['mission'] for row in roster.MISSIONS.values()
        if row.get('campaign') == 'ERA' and row.get('map') == 'COLISEUM'
        and row.get('difficulty') == 4 and row.get('node') == current.get('boss'))
    if not missions or missions != [f'DIFF{index:02d}' for index in range(1, len(missions) + 1)]:
        return False
    entered = {}
    for row in [*accepted, *closed]:
        tier = row.get('tier')
        if type(tier) is not int or not before['tier'] <= tier <= current['tier']:
            return False
        entered[tier] = entered.get(tier, 0) + 1
    # Attempts belong to mission permissions, so promotion opens another cap.
    # Its absent zero is valid until entered; already-entered tiers require
    # explicit native counters, including the completed tier after a win.
    for tier in {before['tier'], current['tier'], *entered}:
        count = (before['used'] if tier == before['tier'] else 0) + entered.get(tier, 0)
        mission = roster.MISSIONS.get(f"ERA:COLISEUM:{current['boss']}:4:DIFF{tier:02d}")
        usage = roster.attempts(initial, mission, now) if mission else {}
        if usage.get('used') != count or count > 0 and usage.get('counterKnown') is not True:
            return False
        if tier == current['tier'] and (current['used'] != count
                or count > 0 and (current.get('counterKnown') is not True or expected.get('counterKnown') is not True)):
            return False
    expected_tier = before['tier']
    for row in accepted:
        tier, score, outcome = row.get('tier'), row.get('rawEarnedScore'), row.get('outcome')
        if (type(tier) is not int or tier != expected_tier or not 1 <= tier <= current['tier'] <= len(missions)
                or type(score) is not int or score < 0 or outcome not in ('victory', 'defeat', 'draw')
                or outcome == 'victory' and tier < len(missions) and current['tier'] <= tier
                or tier == current['tier'] and current['bestScore'] < score):
            return False
        if outcome == 'victory' and tier < len(missions):
            expected_tier += 1
    if expected_tier != current['tier'] or any(row['tier'] != expected_tier for row in closed):
        return False
    return True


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
    planned = plans.status(session._initial, now)
    reason = planned.get('reason') or current.get('reason') or 'No qualified battle plan'
    used, maximum, remaining = current.get('used'), current.get('maxAttempts'), current.get('remaining')
    known = bool(current.get('eraId') and current.get('boss'))
    exhausted = (known and type(used) is int and type(maximum) is int and maximum > 0
                 and used >= maximum and type(remaining) is int and remaining == 0)
    cooldown = (known and current.get('reason') == 'Coliseum is on cooldown'
                and type(current.get('resetAt')) in (int, float) and current['resetAt'] > now)
    unavailable = cooldown or _known_closed(session._initial, now, reason)
    ineligible = planned.get('eligibilityBlocked') is True and report['battles']==0
    kind = 'exhausted' if exhausted else 'unavailable' if unavailable else 'ineligible' if ineligible else 'unsupported'
    report.update(availability=kind, stoppedEarly=not ineligible and not exhausted and (not unavailable or report['battles'] > 0))
    if ineligible and planned.get('nativeEntryFallback') is True:
        report['nativeEntryFallback']=True
        report['nativeEntryFallbackReason']=planned.get('nativeEntryFallbackReason')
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
            and type(pending.get('upgradeState')) is dict
            and type(pending['upgradeState'].get('checked')) is bool
            and all(any(item is row for item in report.get('results', [])) for row in rows)):
        raise ValueError(message)
    identity, expected = pending['context'], pending['expected']
    current = roster.status(session._initial, now)
    if (text(session._initial, 1) != identity['player'] or any(current.get(key) != expected.get(key)
            for key in ('eraId', 'boss', 'dayIndex', 'closesAt', 'tier', 'bestScore', 'used'))
            or not _saved_progress_matches(pending, current, session._initial, now)):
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
        # A saved, closed entry is a known availability block. No RPC or
        # upgrade was attempted here, so it cannot create uncertain spending.
        # Pending/lost replies retain their existing error and quarantine.
        if reason in ('This Coliseum entry was accepted and closed; identical unverified criteria will not be repeated.',
                      'This Coliseum squad and battle plan already failed to advance today. No repeat sent.'):
            report.update(availability='blocked', blockedReason=reason)
        else:
            report['error'] = reason
        return profile, report
    upgrade_state = pending['upgradeState'] if pending is not None else dict(checked=False, resources=None)
    if upgrade:
        try:
            profile, _ = _upgrade_checkpoint(session, profile, plan, report, progress,
                upgrade_state, pending, journal, run_id)
        except (ValueError, TypeError, KeyError, ArithmeticError) as failure:
            report['error'] = 'Coliseum owned Era upgrades: ' + str(failure)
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
            if upgrade:
                profile, changed = _upgrade_checkpoint(session, profile, plan, report, progress,
                    upgrade_state, pending, journal, run_id)
                if changed:
                    plan, context, providers = _rebuild_after_upgrade(session)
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
        data, finish_sent, entry_submitted = None, False, False
        try:
            emit(f"Coliseum: {row['boss']} tier {row['tier']} · {row['attemptsRemaining']}/{row['attemptsMaximum']} free attempts · playing battle")
            progress(dict(report, current='Coliseum battle', running=True))
            entry_submitted = True
            reply = session.rpc('BattleRpc', 'BattleStart', plan['request'])
            data = first(reply, 1, b'')
            if not data:
                raise ValueError('The native battle entry data was missing')
            report['battles'] += 1
            journal.update(token, 'started', receiptHash=hashlib.sha256(data).hexdigest())
            start_timestamp = live_clocks.session_timestamp(session)
            clock = live_clocks.RealtimeClock(start_timestamp)
            try:
                archive_profile = dict(profile, serverTime=start_timestamp)
                if type(archive_profile.get('level')) is not int:
                    archive_profile['level'] = first(decode(first(session._initial, 2, b'')), 3, None)
                if type(archive_profile['level']) is not int:
                    raise ValueError('Native player level is unavailable for the private battle archive')
                path = input_archive.save_inputs(session._initial, archive_profile, plan, data)
                row.update(captureFile=str(path), captureFingerprint=hashlib.sha256(data).hexdigest())
            except (OSError, ValueError):
                row['captureUnavailable'] = True
                emit('Coliseum: original battle inputs could not be archived; combat continues', 'warning')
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
                row.update(status='retreated', reason=reason, rawEarnedScore=result.get('score'), scoreSubmitted=False)
                pending = _closed_entry(session, pending, identity=identity, report=report, row=row,
                    before=first_status, journal=journal, token=token, upgrade_state=upgrade_state,
                    owner=owner, job=job, accepted=False)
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
            journal.update(token, 'acknowledged', finishAcknowledged=True)
            row.update(status='result accepted; awaiting final account update', rawEarnedScore=prepared.score,
                       outcome={0: 'victory', 1: 'defeat', 3: 'draw'}[prepared.native_outcome],
                       turns=result['turns'], actions=result['actions'])
            report.update(earnedScore=report['earnedScore'] + prepared.score, verificationPending=True,
                          **totals.snapshot())
            pending = _closed_entry(session, pending, identity=identity, report=report, row=row,
                before=first_status, journal=journal, token=token, upgrade_state=upgrade_state,
                owner=owner, job=job, accepted=True)
            expected = pending['expected']
            profile = account_snapshot(session)
            emit(f"Coliseum: {row['outcome']} · {prepared.score:,} points from played combat")
            if expected.get('eraId') != identity['eraId'] or expected.get('dayIndex') != identity['dayIndex']:
                report['error'] = 'The Coliseum day changed after the result; stopped before another entry'
                break
            if not _saved_progress_matches(pending, expected, session._initial, int(session.server_time)):
                report['error'] = 'Accepted Coliseum result lacks verifiable boss progress; stopped before another entry'
                break
        except smart_reset_periods.DailyResetReached as failure:
            if (data is None and getattr(failure,'rpc_request_sent',None) is False
                    and (getattr(failure,'rpc_service',None),getattr(failure,'rpc_method',None))==('BattleRpc','BattleStart')):
                journal.update(token,'not-sent',dispatchCancelled=True)
            raise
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
                    row.update(status='retreated', reason=str(failure), scoreSubmitted=False)
                    pending = _closed_entry(session, pending, identity=identity, report=report, row=row,
                        before=first_status, journal=journal, token=token, upgrade_state=upgrade_state,
                        owner=owner, job=job, accepted=False)
                    report['error'] = 'Coliseum local result stopped: ' + str(failure)
                    break
                except job_control.JobCancelled:raise
                except Exception:pass
            rejection = _entry_rejection(failure, entry_submitted) if data is None else None
            rejected = rejection is not None
            try:journal.update(token, 'rejected' if rejected else 'uncertain',
                               **({'responseCode': rejection.code} if rejected else {'responseCode': failure.code} if isinstance(failure, RpcError) else {}))
            except ValueError:pass
            row.update(status='blocked' if rejected else 'unverified',
                       reason=f'Coliseum server code {rejection.code}; no retry' if rejected else str(failure))
            report['error'] = 'Coliseum battle or result could not be confirmed; stopped without retrying: ' + str(failure)
            break
    # A bounded successful stage may end immediately after earning inputs.
    # Spend those only while its next plan is still supported and preflighted;
    # an unsupported retreat/error/closed window never authorizes more writes.
    if upgrade and report['error'] is None and pending is not None and report['battles'] >= maximum:
        try:
            now = live_clocks.session_timestamp(session)
            plan = plans.plan(session._initial, now)
            if plan is not None:
                context = environment.read(session, plan)
                capture.providers(context, plan, session._initial)
                context.at_time(live_clocks.session_timestamp(session))
                profile, changed = _upgrade_checkpoint(session, profile, plan, report, progress,
                    upgrade_state, pending, journal, run_id)
                if changed:
                    _rebuild_after_upgrade(session)
        except (ValueError, TypeError, KeyError, ArithmeticError) as failure:
            report['error'] = 'Coliseum owned Era upgrades: ' + str(failure)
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
    matched = same and _saved_progress_matches(pending, current, session._initial, int(profile['serverTime']))
    standing = scores.lookup(session, identity, profile['serverTime']) if matched else dict(verified=False)
    scored = matched and standing.get('verified') is True and standing.get('score', 0) > 0 and report['earnedScore'] > 0
    for row in pending['rows']:
        row.update(status='played result verified' if scored else 'result accepted; account update verified' if matched else 'unverified',
                   savedAccountConfirmed=bool(matched), dailyScore=standing.get('score'), rank=standing.get('rank'))
    for row in pending.get('closedRows', []):
        row.update(status='retreat and account update verified' if matched else 'unverified',
                   savedAccountConfirmed=bool(matched), scoreSubmitted=False)
    report.update(verificationPending=False, savedAccountConfirmed=bool(matched),
                  scoreEntryVerified=bool(scored), dailyScore=standing.get('score'), rank=standing.get('rank'))
    def update_reports(value):
        if isinstance(value, dict):
            if value.get('results') is report['results'] or any(
                    child is row for child in value.get('results', [])
                    for row in [*pending['rows'], *pending.get('closedRows', [])]):
                value.update({key: report[key] for key in ('verificationPending', 'savedAccountConfirmed',
                                                          'scoreEntryVerified', 'dailyScore', 'rank')})
            for child in list(value.values()):
                if isinstance(child, (dict, list)):update_reports(child)
        elif isinstance(value, list):
            for child in value:update_reports(child)
    update_reports(getattr(getattr(session, '_smart_snapshot', None), 'run_report', None))
    for token in pending['tokens']:
        pending['journal'].update(token, 'verified' if matched else 'uncertain',
                                  **({'bestScore': current['bestScore'], 'savedAccountConfirmed': True} if matched else {}))
    if matched:
        for token in pending.get('closedTokens', []):
            pending['journal'].confirm_finished(token, bestScore=current['bestScore'])
    session._coliseum_proper_pending = None
    if not matched:
        report['error'] = 'The final Coliseum state did not match accepted battle replies; no repeat sent'
        raise RuntimeError(report['error'])
