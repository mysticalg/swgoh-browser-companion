"""Collect earned free and already-entitled premium Episode track rewards."""
import copy
from protocol import decode,first,text
from snapshot_policy import expected_final_snapshots


def state(session,profile):
 import free_rewards
 episode=decode(first(session._initial,83,b''));identity=text(episode,1)
 definition=next((row for row in free_rewards.CATALOGUE['episodes'] if row['id']==identity),None)
 ready=[row for row in free_rewards.plan(session._initial,profile['serverTime'])
  if row['category'] in free_rewards.EPISODE_TRACK_CATEGORIES and row['service']=='SagaRpc' and row['method']=='ClaimEpisodeTrackReward']
 return episode,identity,definition,ready


def finish(session,local,profile,result,*,reconciled):
 if not getattr(local,'episode_rewards_requested',False):return profile
 import free_rewards,job_control
 from rewards import RewardTotals
 from operation_log import emit
 totals=RewardTotals();rows=[];attempted=set();error=None
 summary=dict(claimed=0,results=rows,error=None)
 result['episodeRewardPickup']=summary
 safe=bool(reconciled and local.valid and not local.dirty and not local.daily_reset_reached and not local.period_rollover
  and not result.get('reconciliationNeeded') and not result.get('spendingUncertain') and not result.get('accountUnavailable'))
 if not safe:
  blocker=next((row for row in result.get('stageFailures',[]) if row.get('reconciliationNeeded') or row.get('spendingUncertain') or row.get('accountUnavailable')),None)
  cause=': '.join(str(blocker.get(key,'')) for key in ('activity','reason') if blocker.get(key)) if blocker else None
  summary.update(deferred=True,reason=(cause+'; account confirmation is required before further Episode claims') if cause else 'Account confirmation is required before further Episode claims')
  result['episodeRewardProof']=dict(verified=False,deferred=True,remaining=None)
  # A controlled daily-reset stop already has its own native-period notice.
  # Preserve that outcome without turning it into a new claim failure.
  if not result.get('stoppedForDailyReset'):
   result['completedWithErrors']=True
   result['error']=result.get('error') or cause or 'Episode reward completion is deferred until the account is confirmed'
   summary['error']=result['error']
  return profile
 try:
  for _ in range(3):
   job_control.checkpoint();local.check_daily_boundary()
   episode,identity,definition,ready=state(session,profile)
   if identity and definition is None:raise ValueError('The active Episode reward catalogue is unavailable; no ranks were guessed')
   if not ready:break
   keys={row['key'] for row in ready}
   if keys&attempted:raise ValueError('An Episode reward remains unconfirmed; no claim was repeated')
   attempted.update(keys)
   emit(f'Episode rewards: collecting {len(ready)} unlocked track rewards')
   profile,claims=free_rewards.claim_all_free(session,categories=free_rewards.EPISODE_TRACK_CATEGORIES,enrich_result=False)
   before=totals.receipts;totals.restore(claims);totals.receipts+=before
   rows.extend(claims.get('results',[]));summary['claimed']+=claims.get('claimed',0)
   if claims.get('error') or not local.valid:
    raise ValueError(claims.get('error') or 'Episode reward reply needs account reconciliation')
   if not claims.get('claimed') or any(row.get('status') not in ('claimed','skipped') for row in claims.get('results',[])):
    raise ValueError('An unlocked Episode reward was declined or unverified; no claim was repeated')
   expected=decode(first(session._initial,83,b''))
   claimed={tag:set(free_rewards.numbers(expected.get(tag,[]))) for tag in (3,6)}
   profile=local.reconcile(episode_rewards=True)
   actual=decode(first(session._initial,83,b''))
   if text(actual,1)!=identity or any(not ids.issubset(set(free_rewards.numbers(actual.get(tag,[])))) for tag,ids in claimed.items()):
    raise ValueError('Saved Episode claim IDs did not match the accepted claims; no claim was repeated')
  episode,identity,definition,ready=state(session,profile)
  if ready:raise ValueError('Unlocked Episode rewards remain after the bounded final check')
 except Exception as failure:
  error=str(failure) or 'Episode reward completion could not be verified'
  emit('Episode rewards: '+error,'warning')
  result.update(completedWithErrors=True)
  result['error']='; '.join(dict.fromkeys(filter(None,[result.get('error'),error])))
  if not local.valid or local.dirty:
   result['reconciliationNeeded']=True
   profile=copy.deepcopy(local.profile);profile['pendingReconciliation']=True
  episode,identity,definition,ready=state(session,profile)
 summary.update(error=error,**totals.snapshot())
 merged=RewardTotals();merged.restore(result);before=merged.receipts;merged.restore(summary);merged.receipts+=before;result.update(merged.snapshot())
 verified=bool(not error and local.valid and not local.dirty and not profile.get('pendingReconciliation')
  and local.stats['remoteSnapshots']==expected_final_snapshots(local.stats))
 if not verified:
  result['completedWithErrors']=True
  result['error']=result.get('error') or 'Episode reward completion could not be verified'
 result['episodeRewardProof']=dict(schema=1,verified=verified,episodeId=identity,points=first(episode,2),
  claimedRegularRanks=sorted(set(free_rewards.numbers(episode.get(3,[])))),
  passActive=first(episode,4)==1,claimedPremiumRanks=sorted(set(free_rewards.numbers(episode.get(6,[])))),
  remaining=[dict(key=row['key'],title=row['title']) for row in ready],
  confirmation='native account snapshot after Episode claims' if summary['claimed'] else 'final native account state')
 result.setdefault('results',[]).append(dict(activity='Episode rewards unlocked by points',status='finished' if verified else 'incomplete',
  reason=f"{summary['claimed']} Episode track rewards claimed; no unlocked rewards remain" if verified else error or 'Episode reward completion is unverified'))
 return profile
