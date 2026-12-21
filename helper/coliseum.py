"""Headless Coliseum battles and saved account verification."""
import hashlib
import job_control
import smart_snapshot
import coliseum_roster
import coliseum_upgrades
import coliseum_journal
import coliseum_scores
import coliseum_history_reconcile
import coliseum_daily_refill
from protocol import decode, first, text, field, account_snapshot, finish_snapshot, RpcError
from objectives import overview
from operation_log import emit
from rewards import RewardTotals


def quest_state(initial, now):
    rows = {}
    for quest in overview(initial, now, include_daily=True):
        for row in [quest, *quest.get('tasks', [])]:
            if 'coliseum' not in row.get('description', '').lower():
                continue
            identity = row.get('id')
            if identity:
                rows[identity] = dict(id=identity, current=row.get('current', 0),
                                      target=row.get('target', 0), claimed=bool(row.get('claimed')))
    return rows


def needed(initial, profile):
    return any(not r['claimed'] and r['current'] < r['target']
               for r in quest_state(initial, profile['serverTime']).values())


def quest_delta(before, after):
    return [dict(id=key, before=old['current'], current=after[key]['current'], target=after[key]['target'])
            for key, old in before.items() if key in after and after[key]['current'] > old['current']]


def entry_payload(battle_data):
    """Submit a minimal client-reported loss through the result interface used by GAC.

    This explicitly reports one point and simulates no turns or damage.
    Only the server leaderboard and final saved account establish an entry.
    """
    data = decode(battle_data)
    if len(data.get(1, [])) > 1 or type(first(data, 1)) is not int or first(data, 1) < 0:
        raise ValueError('Missing native Coliseum battle seed')
    if len(data.get(10, [])) > 1 or type(first(data, 10)) is not int or first(data, 10) < 0:
        raise ValueError('Missing native Coliseum encounter index')
    encounters = [decode(raw) for raw in data.get(4, [])]
    ids = [text(row, 3) for row in encounters]
    if not ids or any(not identity for identity in ids) or len(set(ids)) != len(ids):
        raise ValueError('Missing or ambiguous native Coliseum encounter identity')
    state = field(3, first(data, 10)) + field(4, battle_data)
    scores = b''.join(field(12, field(1, identity) + field(2, 1 if index == 0 else 0)) for index, identity in enumerate(ids))
    return field(2, state) + field(3, 2) + field(7, 11) + scores + field(13, 1)


def status(initial, now):
    import coliseum_combat_plan
    current = coliseum_roster.status(initial, now)
    proper = coliseum_combat_plan.status(initial, now)
    return dict(current, properCombatEligible=proper.get('supported') is True,
                properCombatReason=proper.get('reason'), properCombatReady=False)


@smart_snapshot.tracked(end_only=True)
def daily(session, *, auto_upgrades=False, progress=None, crystal_limit=0):
    """One pending Coliseum daily inside its owner's two-snapshot scope.

    Planning eligibility is separate from driver preflight and actual combat.
    Optional full-attempt runs continue under the same Smart snapshot owner.
    """
    import activities
    if type(auto_upgrades) is not bool or progress is not None and not callable(progress):
        raise ValueError('Choose a valid Coliseum daily upgrade setting and progress callback')
    profile = account_snapshot(session)
    if activities.remaining(profile, 'coliseum_battle') == 0:
        return profile, dict(results=[dict(activity='Coliseum daily', status='skipped',
            reason='No unfinished Coliseum daily objective')], running=False, error=None,
            battles=0, crystalsSpent=0, dailyObjective=True)
    profile, refill = coliseum_daily_refill.purchase(session, profile, crystal_limit)
    # Daily participation has its own proven native entry route. Optional
    # score combat remains available through run() after daily confirmation.
    profile, report = run(session, dict(properCombat=False, maxBattles=1, autoUpgrades=auto_upgrades),
                          progress if progress is not None else lambda row: None)
    # The pending journal retains its own report for final confirmation.
    # Daily-only costs must not leak into the later optional invocation.
    report = dict(report, results=list(report.get('results', [])))
    if refill:
        report['results'].insert(0, refill)
        report['crystalsSpent'] = report.get('crystalsSpent', 0) + refill['crystalsSpent']
    report['dailyObjective'] = True
    return profile, report


def attempt_context(session, plan):
    return dict(player=text(session._initial, 1), eraId=plan['eraId'], boss=plan['status']['boss'], tier=plan['status']['tier'],
                dayIndex=plan['dayIndex'], closesAt=plan['closesAt'], runId=(job_control.current() or {}).get('id', ''),
                fingerprint=hashlib.sha256(plan['request'] + b'coliseum-minimal-entry-v1').hexdigest())


def reconcile(session, profile):
    """Use Smart's existing second snapshot, never issue another account read."""
    coliseum_history_reconcile.finalize(session, profile)
    import coliseum_combat_inputs
    coliseum_combat_inputs.reconcile(session,profile)
    if getattr(session, '_coliseum_proper_pending', None):
        import coliseum_combat_driver
        coliseum_combat_driver.reconcile(session,profile)
    pending = getattr(session, '_coliseum_pending', [])
    if not pending:
        return
    errors = []
    for item in pending:
        context, report, row = item['context'], item['report'], item['row']
        current = status(session._initial, profile['serverTime'])
        same = (text(session._initial, 1) == context['player']
                and current.get('eraId') == context['eraId']
                and current.get('boss') == context['boss']
                and current.get('dayIndex') == context['dayIndex']
                and current.get('closesAt') == context['closesAt'])
        changes = quest_delta(item['beforeQuests'], quest_state(session._initial, profile['serverTime'])) if same else []
        entered = same and current.get('participatedToday') is True
        improved = same and (current.get('tier', 0) > item['beforeStatus'].get('tier', 0)
                             or current.get('tier') == item['beforeStatus'].get('tier')
                             and current.get('bestScore', 0) > item['beforeStatus'].get('bestScore', 0))
        score = item.get('score', {})
        scored = same and score.get('verified') is True and score.get('score', 0) > 0
        verified = same and (scored or entered and not item['beforeStatus'].get('participatedToday') or improved or bool(changes))
        facts = dict(participatedToday=bool(entered), questProgress=changes)
        if same: facts['bestScore'] = current.get('bestScore', 0)
        item['journal'].update(item['token'], 'verified' if verified else 'no-progress' if same else 'uncertain', **facts)
        row.update(status=('score entry verified' if scored else 'participation verified' if entered else 'quest progress verified') if verified else 'unverified', questProgress=changes,
                   participatedToday=bool(entered), bestScore=current.get('bestScore'),
                   scoreImproved=bool(improved), savedAccountConfirmed=True, dailyScore=score.get('score'), rank=score.get('rank'))
        report.update(participatedToday=bool(entered), scoreImproved=bool(improved), verificationPending=False, scoreEntryVerified=bool(scored))
        local = getattr(session, '_smart_snapshot', None)
        def update_reports(value):
            if isinstance(value, dict):
                if any(child is row for child in value.get('results', [])):
                    value.update(participatedToday=bool(entered), scoreImproved=bool(improved), verificationPending=False, scoreEntryVerified=bool(scored))
                for child in list(value.values()):
                    if isinstance(child, (dict, list)):update_reports(child)
            elif isinstance(value, list):
                for child in value:update_reports(child)
        update_reports(getattr(local, 'run_report', None))
        if not verified:
            reason = 'Coliseum submission did not establish new saved participation or quest progress; no repeat sent'
            row['reason'] = reason
            report['error'] = reason
            errors.append(reason)
        emit('Coliseum: ' + row['status'] + (' · current-day participation saved' if entered else ''),
             'success' if verified else 'warning')
    session._coliseum_pending = []
    if errors:
        raise RuntimeError(errors[0])


@smart_snapshot.tracked(end_only=True)
def run(session, payload, progress):
    if set(payload) - {'maxBattles', 'autoUpgrades', 'captureInputs', 'captureCatalogue', 'captureSettings', 'properCombat', 'reconcileHistory'}:
        raise ValueError('Unknown Coliseum option')
    maximum, upgrade = payload.get('maxBattles', 15), payload.get('autoUpgrades', False)
    if type(maximum) is not int or not 1 <= maximum <= 15 or type(upgrade) is not bool:
        raise ValueError('Choose 1–15 free Coliseum attempts and a valid upgrade setting')
    proper = payload.get('properCombat', True)
    if type(proper) is not bool:
        raise ValueError('Choose a valid Coliseum combat setting')
    diagnostics=[payload.get(key,False) for key in ('captureInputs','captureCatalogue','captureSettings','reconcileHistory')]
    if any(type(value) is not bool for value in diagnostics) or sum(diagnostics)>1:
        raise ValueError('Choose one valid Coliseum diagnostic at a time')
    profile = account_snapshot(session)
    if payload.get('reconcileHistory', False):
        return coliseum_history_reconcile.begin(session, profile)
    if payload.get('captureSettings',False):
        import coliseum_combat_inputs
        return coliseum_combat_inputs.capture_settings(session,profile,progress)
    capture_catalogue=payload.get('captureCatalogue',False)
    if type(capture_catalogue) is not bool:raise ValueError('Invalid unit catalogue capture setting')
    if capture_catalogue:
        import coliseum_combat_inputs
        return coliseum_combat_inputs.capture_catalogue(session,profile,progress)
    capture=payload.get('captureInputs',False)
    if type(capture) is not bool:raise ValueError('Invalid combat input capture setting')
    if capture:
        import coliseum_combat_inputs
        return coliseum_combat_inputs.capture(session,profile,progress)
    if proper:
        import coliseum_combat_driver
        return coliseum_combat_driver.run(session,profile,maximum=maximum,upgrade=upgrade,progress=progress)
    results, totals = [], RewardTotals()
    report = dict(results=results, running=False, error=None, battles=0, crystalsSpent=0,
                  clientReported=True, verificationPending=False)
    if getattr(session, '_coliseum_pending', None):
        results.append(dict(activity='Coliseum', status='waiting', reason='This run already submitted an entry; its final account update will confirm it'))
        return profile, report
    before = status(session._initial, profile['serverTime'])
    standing = {}
    if before.get('participatedToday') and before.get('eraId'):
        try:
            standing = coliseum_scores.lookup(session, dict(before, player=text(session._initial, 1)), profile['serverTime'])
        except job_control.JobCancelled:raise
        except Exception:pass
    plan = coliseum_roster.plan(session._initial, profile['serverTime'])
    if not plan or plan.get('status', {}).get('reason'):
        results.append(dict(activity='Coliseum', status='blocked', reason=(plan or {}).get('status', before).get('reason') or 'No active boss and eligible Coliseum squad'))
        return profile, report
    journal = coliseum_journal.for_session(session)
    blocked = journal.blocked(attempt_context(session, plan))
    if blocked:
        results.append(dict(activity='Coliseum', status='blocked', reason=blocked))
        return profile, report
    if upgrade:
        profile, upgrades = coliseum_upgrades.run(session, profile, plan.get('upgradeBases', plan['ownedBases']), progress)
        results.extend(upgrades['results'])
        report.update(upgraded=upgrades['upgraded'], spent=upgrades['spent'])
        if upgrades['error']:
            report['error'] = upgrades['error']
            return profile, report
        plan = coliseum_roster.plan(session._initial, profile['serverTime'])
        if not plan or plan['status'].get('reason'):
            report['error'] = 'Coliseum boss or squad changed during roster upgrades; no battle sent'
            return profile, report
    if standing.get('verified') and standing.get('score', 0) > 0 and not needed(session._initial, profile):
        results.append(dict(activity='Coliseum', status='already entered', dailyScore=standing['score'], rank=standing.get('rank'),
                            reason=f"Today's saved score {standing['score']} · rank {standing.get('rank')}"))
        report.update(scoreEntryVerified=True, participatedToday=True)
        return profile, report
    before = plan['status']
    # Repeating an identical minimal score report cannot improve a score.
    # Retain other free attempts for actual gameplay or supported future combat.
    if before.get('remaining', 0) <= 0:
        results.append(dict(activity='Coliseum', status='blocked', reason='No free Coliseum attempts remain'))
        return profile, report
    job_control.checkpoint()
    context = attempt_context(session, plan)
    try:
        token = journal.begin(context, plan['request'])
    except (RuntimeError, ValueError) as failure:
        results.append(dict(activity='Coliseum', status='blocked', reason=str(failure)))
        return profile, report
    before_quests = quest_state(session._initial, profile['serverTime'])
    row = dict(activity='Coliseum score entry', status='submitting', boss=before['boss'], tier=before['tier'],
               attemptsRemaining=before['remaining'], attemptsMaximum=before['maxAttempts'],
               clientReported=True, rawEarnedScore=1)
    results.append(row)
    started = False
    try:
        emit(f"Coliseum: {before['boss']} tier {before['tier']} · {before['remaining']}/{before['maxAttempts']} free attempts · client-reported participation entry")
        progress(dict(report, current='Coliseum score entry', running=True))
        response = session.rpc('BattleRpc', 'BattleStart', plan['request'])
        started = True
        data = first(response, 1, b'')
        finish = entry_payload(data)
        journal.update(token, 'finishing', receiptHash=hashlib.sha256(data).hexdigest())
        response = session.rpc('BattleRpc', 'BattleFinish', finish)
        totals.receive(response)
        journal.update(token, 'submitted')
        report.update(battles=1, verificationPending=True, **totals.snapshot())
        row['status'] = 'awaiting final account update'
        session._coliseum_pending = [dict(context=context, journal=journal, token=token, report=report, row=row,
                                         beforeQuests=before_quests, beforeStatus=before)]
        try:
            score = coliseum_scores.lookup(session, context, getattr(session, 'server_time', profile['serverTime']))
        except job_control.JobCancelled:raise
        except Exception:
            score = dict(verified=False, reason='Today\'s Coliseum leaderboard could not be read')
        session._coliseum_pending[0]['score'] = score
        row.update(dailyScore=score.get('score'), rank=score.get('rank'))
        profile = account_snapshot(session)
    except job_control.JobCancelled:
        try:journal.update(token, 'uncertain')
        except ValueError:pass
        raise
    except Exception as failure:
        if not started and isinstance(failure, RpcError):
            journal.update(token, 'rejected', responseCode=failure.code)
            row.update(status='blocked', reason=f'Coliseum entry declined (server code {failure.code}); no retry')
        else:
            journal.update(token, 'uncertain')
            row.update(status='unverified', reason='Coliseum entry or result could not be confirmed; no retry')
            report['error'] = row['reason']
    if getattr(session, '_smart_snapshot', None) is None and report['verificationPending']:
        try:reconcile(session, profile)
        except RuntimeError as failure:report['error'] = str(failure)
    return finish_snapshot(session, profile), report
