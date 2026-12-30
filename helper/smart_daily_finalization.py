"""Ordinary daily claims from snapshot2 and accepted native receipts only."""
import copy
import time
from snapshot_policy import expected_final_snapshots
from protocol import decode, first, text
from receipt_state import has_unknown


def _rows(initial, now):
    import activities
    from free_rewards import active
    seen = set()
    for raw in initial.get(21, []):
        row = decode(raw); identity = text(row, 1)
        if activities.DATA['challenges'].get(identity, {}).get('type') != 1 or not active(0, first(row, 5), now):
            continue
        if (identity in seen or len(row.get(1, [])) != 1
                or any(len(row.get(tag, [])) > 1 for tag in (2, 3, 4, 5))
                or any(type(first(row, tag)) is not int or first(row, tag) < 0 for tag in (2, 3))
                or first(row, 4) not in (0, 1)):
            raise ValueError('Active native daily records are ambiguous')
        seen.add(identity)
    return activities.daily_tasks(initial, now)


def _claimed_push(messages, identity):
    """Native ChallengeUpdate7: updated1, reset2, removed3. Its repeated
    ChallengeProgress rows carry id1 and claimed4 (ProtoOutput0.41.1).
    """
    matched = []
    for raw in messages:
        message = decode(raw); kind = first(message, 2, 1)
        if isinstance(kind, bytes):
            kind = kind.decode('utf8').replace('_', '').upper()
        if kind not in (7, '7', 'CHALLENGEUPDATE'):
            continue
        if len(message.get(2, [])) != 1 or len(message.get(3, [])) != 1:
            raise ValueError('Ambiguous native challenge update')
        update = decode(message[3][0])
        if has_unknown(update, {1, 2, 3}) or len(update.get(2, [])) > 1:
            raise ValueError('Unknown native challenge update fields')
        for value in update.get(1, []):
            row = decode(value)
            if text(row, 1) == identity:
                matched.append(row)
    return len(matched) == 1 and matched[0].get(1) == [identity.encode()] and matched[0].get(4) == [1]


def ordinary_claim_push_receipt(initial, payload, messages, now):
    """Optional ClaimChallengeResponse fields may be empty; its native
    ChallengeUpdate still proves this exact already-ready ordinary claim.
    Called only inside the final daily scope, before deterministic flags.
    """
    request = decode(payload)
    if set(request) != {1} or len(request[1]) != 1:
        return False
    identity = text(request, 1)
    matches = [row for row in _rows(initial, now) if row['id'] == identity]
    return (len(matches) == 1 and not matches[0]['claimed'] and matches[0]['target'] > 0
        and matches[0]['current'] >= matches[0]['target'] and _claimed_push(messages, identity))


def pickup(session, local, profile):
    """No account read, activity, predicted aggregate readiness or retry."""
    import account_updates, free_rewards, smart_reset_periods, job_control
    from rewards import RewardTotals
    totals = RewardTotals(); results = []; seen = set(); error = None
    summary = dict(results=results, claimed=0, error=None)
    local.daily_final_pickup = summary
    if (not local.end_only or not local.valid or local.stats['remoteSnapshots'] != expected_final_snapshots(local.stats)
            or getattr(session, '_smart_snapshot', None) is not local
            or text(session._initial, 1) != text(local.confirmed_initial, 1)
            or local.daily_reset_reached or local.period_rollover
            or not profile.get('dailyResetVerified') or not profile.get('dailyResetAt')):
        summary['deferred'] = True
        return profile
    anchor = profile['serverTime'], time.monotonic()
    for _ in range(50):
        received = False; identity = None
        try:
            local.check_daily_boundary()
            now = max(getattr(session, 'server_time', 0), anchor[0] + time.monotonic() - anchor[1])
            if now >= profile['dailyResetAt']:
                local.daily_reset_reached = True
                summary['deferred'] = True
                break
            rows = _rows(session._initial, now)
            ready = {row['id'] for row in rows if not row['claimed'] and row['target'] > 0 and row['current'] >= row['target']}
            # Other readiness after this point can only come from actual native
            # pushes: ClaimChallenge predicts its own claimed bit, no counters.
            actions = [action for action in free_rewards.plan(session._initial, now)
                if action['key'] in {'objective:' + key for key in ready - seen}
                and action['service'] == 'ChallengeRpc' and action['method'] == 'ClaimChallenge']
            if not actions:
                break
            action = actions[0]; identity = action['key'].removeprefix('objective:'); seen.add(identity)
            receipt = session.rpc(action['service'], action['method'], action['payload']); received = True
            single = RewardTotals(); single.receive(free_rewards.reward_inventory_reply(action['service'], action['method'], receipt))
            # Retain actual granted items even if a later state check fails;
            # a grant receipt never turns an uncertain claim into completion.
            previous = totals.receipts; totals.restore(single.snapshot()); totals.receipts += previous
            pushed = _claimed_push(getattr(session, '_last_rpc_updates', []), identity)
            if not local.valid or not (single.rows or pushed):
                raise ValueError('The native daily grant or claimed status could not be confirmed')
            after = next((row for row in _rows(session._initial, now) if row['id'] == identity), None)
            if after is None or not after['claimed']:
                raise ValueError('The accepted daily claim did not establish its claimed state')
            results.append(dict(questId=identity, status='claimed',
                confirmation='native claimed-status push' if pushed else 'native inventory grant', rewards=single.snapshot()['rewards']))
        except smart_reset_periods.DailyResetReached:
            summary['deferred'] = True
            break
        except job_control.JobCancelled:
            raise
        except Exception:
            error = 'Final daily reward claim could not be confirmed; stopped without retrying'
            results.append(dict(questId=identity, status='unverified', receiptReceived=received, reason=error))
            break
    summary.update(claimed=sum(row['status'] == 'claimed' for row in results), error=error, **totals.snapshot())
    if summary['claimed'] and not error and local.valid:
        profile = copy.deepcopy(local.profile)
        profile.update(snapshotSource='final-account-and-accepted-daily-claims', pendingReconciliation=False,
                       balanceRevision=profile['snapshotRevision'])
        local.profile = copy.deepcopy(profile); local.confirmed_initial = copy.deepcopy(session._initial); local.dirty = False
        session._account_read_cache = (account_updates.operation_scope(), time.monotonic(), copy.deepcopy(profile))
        account_updates.publish_projection(session, profile)
    elif error:
        profile = copy.deepcopy(local.profile)
        profile.update(snapshotSource='final-account-with-unverified-daily-claim', pendingReconciliation=True)
    return profile


def report(session, local, profile, result, *, reconciled):
    """An explicit incomplete result is separate from reconciliation failure."""
    if not getattr(local, 'daily_completion_requested', False):
        return
    from rewards import RewardTotals
    pickup_result = getattr(local, 'daily_final_pickup', None)
    if pickup_result is not None:
        result['finalDailyRewardPickup'] = pickup_result
        merged = RewardTotals(); merged.restore(result); previous = merged.receipts
        merged.restore(pickup_result); merged.receipts += previous; result.update(merged.snapshot())
        if pickup_result.get('error'):
            result['error'] = result.get('error') or pickup_result['error']
            result['reconciliationNeeded'] = True
    verified = bool(reconciled and local.valid and not local.dirty and local.stats['remoteSnapshots'] == expected_final_snapshots(local.stats)
        and text(session._initial, 1) == text(local.confirmed_initial, 1)
        and profile.get('dailyResetVerified') is True and profile.get('pendingReconciliation') is not True
        and not local.daily_reset_reached and not local.period_rollover
        and not (pickup_result or {}).get('error'))
    try:
        rows = _rows(session._initial, profile['serverTime'])
    except (ValueError, TypeError, KeyError):
        rows = []; verified = False
    remaining = [dict(row, ready=row['target'] > 0 and row['current'] >= row['target']) for row in rows if not row['claimed']]
    complete = verified and bool(rows) and not remaining
    result['finalDailyProof'] = dict(schema=1, verified=verified, complete=complete,
        source=profile.get('snapshotSource'), serverTime=profile.get('serverTime'),
        periodVerified=profile.get('dailyResetVerified') is True,
        dailyResetAt=profile.get('dailyResetAt'), resetCrossed=bool(local.daily_reset_reached or local.period_rollover),
        total=len(rows), claimed=sum(row['claimed'] for row in rows), remaining=remaining,
        confirmation='second native account snapshot plus accepted final claim receipts' if (pickup_result or {}).get('claimed') else
        'second native account snapshot plus accepted native updates' if profile.get('snapshotSource')=='final-account-and-native-updates' else 'second native account snapshot')
    for row in result.get('results', []):
        if row.get('activity') == 'Remaining dailies':
            row.update(status='finished' if complete else 'incomplete',
                reason='All active daily rewards claimed; verified after the final account update' if complete
                else '; '.join(item['description'] for item in remaining) or 'Daily completion is unverified')
    if not complete:
        from smart_reset_periods import confirmed_reset_pause
        paused = confirmed_reset_pause(result) and reconciled and local.valid and not local.dirty
        if not paused:
            result['completedWithErrors'] = True
        result['dailyIncomplete'] = True
        if paused:
            result['pausedForDailyReset'] = True
        result.setdefault('results', []).append(dict(activity='Final daily verification', status='incomplete',
            reason='Daily reset confirmed; new-day objectives await the next Smart Complete run' if paused else
            '; '.join(row['description'] for row in remaining) or 'Current daily completion could not be established'))
